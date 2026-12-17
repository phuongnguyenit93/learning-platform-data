# Lập hồ sơ nguồn dữ liệu, phương pháp và trách nhiệm của người phân tích

## 1. Một con số đúng vẫn có thể được sử dụng sai

Một nhóm sản phẩm công bố: “Tỷ lệ hoàn tất đặt thuê tăng 8% sau khi thay đổi quy trình xác nhận.” Dashboard có biểu đồ, SQL có thể chạy lại và notebook có confidence interval. Nhưng khi người quản lý hỏi:

- Dữ liệu đến từ bảng nào, ai sở hữu và ai cho phép sử dụng?
- “Hoàn tất” có nghĩa là trạng thái nào, tính trên booking hay người dùng?
- Có loại trừ booking bị hủy, giao dịch thử nghiệm và người dùng chưa đủ thời gian theo dõi không?
- Nhóm phân tích đã xem dữ liệu cá nhân nào?
- Ai phê duyệt cách dùng dữ liệu và ai chịu trách nhiệm nếu kết quả bị hiểu sai?

Nhóm không trả lời được đầy đủ. Khi đó, vấn đề không chỉ là thiếu tài liệu. Người đọc không thể đánh giá nguồn gốc, phương pháp, giới hạn hoặc trách nhiệm gắn với con số.

**Lập hồ sơ nguồn dữ liệu, phương pháp và trách nhiệm của người phân tích** giúp mỗi kết quả có thể được truy nguyên và đánh giá: dữ liệu đến từ đâu, được xử lý thế nào, dùng phương pháp nào, ai đã quyết định điều gì, kết luận áp dụng trong phạm vi nào và ai chịu trách nhiệm cho bước tiếp theo.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Trách nhiệm với dữ liệu** này tập trung vào hồ sơ và trách nhiệm trong toàn bộ vòng đời phân tích, từ yêu cầu ban đầu tới báo cáo, chia sẻ và lưu trữ.

**Tất cả tổ chức, bảng dữ liệu, con số, vai trò và quy trình trong bài là ví dụ tổng hợp phục vụ học tập.** Chúng không mô tả hệ thống hay chính sách thực tế của một công ty cụ thể.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một kết quả phân tích cần có hồ sơ nguồn dữ liệu và hồ sơ phương pháp.
2. Phân biệt data provenance, data lineage, data catalog, data dictionary và audit trail.
3. Lập hồ sơ cho từng nguồn: owner, purpose, collection, scope, access, quality, version và retention.
4. Truy nguyên dữ liệu từ nguồn ban đầu qua các bước biến đổi đến metric và báo cáo.
5. Ghi rõ population, unit of analysis, metric contract, estimand, assumptions và estimator.
6. Phân biệt dữ kiện, giả định, lựa chọn phân tích, kết quả và khuyến nghị.
7. Đánh giá quyền sử dụng, mục đích, tính cần thiết và mức độ nhạy cảm của dữ liệu.
8. Áp dụng nguyên tắc tối thiểu hóa dữ liệu, giới hạn truy cập và thời hạn lưu giữ.
9. Ghi nhận chất lượng, missingness, bias, uncertainty và giới hạn đại diện.
10. Xác định vai trò, người phê duyệt, reviewer và người chịu trách nhiệm quyết định.
11. Tạo decision log, change log, issue log và audit trail có thể kiểm tra.
12. Lập hồ sơ minh bạch khi dùng AI hỗ trợ truy vấn, phân tích hoặc viết báo cáo.
13. Viết một báo cáo có thể truy nguyên mà không tiết lộ dữ liệu cá nhân không cần thiết.

## 3. Hồ sơ phân tích có trách nhiệm gồm những gì?

Một hồ sơ phân tích đủ dùng thường có sáu nhóm:

| Nhóm | Câu hỏi phải trả lời | Ví dụ artifact |
| --- | --- | --- |
| **Nguồn dữ liệu** | Dữ liệu từ đâu, ai sở hữu, quyền sử dụng nào áp dụng? | Source register, data dictionary |
| **Provenance/lineage** | Dữ liệu được tạo, lấy, lọc, nối và tổng hợp ra sao? | Lineage graph, query version |
| **Phương pháp** | Câu hỏi, metric, population, estimand, model và assumptions là gì? | Analysis plan, methodology card |
| **Chất lượng và giới hạn** | Dữ liệu thiếu, sai, lệch hoặc chưa đủ maturity ở đâu? | QA report, limitation log |
| **Quản trị và trách nhiệm** | Ai được truy cập, ai review, ai phê duyệt và ai quyết định? | Access record, RACI, decision log |
| **Kết quả và thay đổi** | Kết quả nào được công bố, version nào, thay đổi gì sau đó? | Report, run manifest, change log |

Không phải mọi bài phân tích đều cần một bộ tài liệu dài. Mức độ chi tiết phải tương xứng với **độ nhạy cảm dữ liệu, tác động của quyết định, độ phức tạp phương pháp và khả năng tái sử dụng kết quả**. Nhưng các thông tin trọng yếu phải có nơi lưu và người sở hữu rõ ràng.

## 4. Data provenance, lineage, catalog và dictionary

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| **Data provenance** | Lịch sử nguồn gốc và các bước tạo ra dữ liệu/kết quả | Dữ liệu này xuất phát từ đâu và qua những xử lý nào? |
| **Data lineage** | Quan hệ luồng dữ liệu giữa source, transform, table, metric và output | Trường này được tạo từ bảng/cột nào? |
| **Data catalog** | Danh mục nguồn/tập dữ liệu, mô tả, owner, quyền và cách tìm | Có dataset nào và ai quản lý? |
| **Data dictionary** | Định nghĩa trường, kiểu dữ liệu, giá trị và quy tắc | booking_status có những giá trị nào? |
| **Audit trail** | Ghi lại ai truy cập/thay đổi/phê duyệt và khi nào | Ai đã xuất dữ liệu hoặc thay đổi định nghĩa? |
| **Methodology record** | Hồ sơ câu hỏi, thiết kế, metric, estimator, assumptions | Kết quả được tính và diễn giải thế nào? |

Một catalog có thể nói bảng tồn tại nhưng không giải thích query đã dùng để tạo metric. Một lineage graph có thể mô tả đường đi dữ liệu nhưng không cho biết phương pháp causal inference có hợp lệ hay không. Một audit trail có thể ghi ai truy cập nhưng không chứng minh họ có quyền dùng dữ liệu cho mục đích đó.

## 5. Vì sao phải ghi nguồn dữ liệu?

Nguồn dữ liệu ảnh hưởng trực tiếp tới ý nghĩa và độ tin cậy của kết quả:

- **Coverage:** nguồn có bao phủ toàn bộ population cần nghiên cứu không?
- **Accuracy:** giá trị có phản ánh đúng sự kiện cần đo không?
- **Timeliness:** dữ liệu có đủ mới và outcome đã mature chưa?
- **Consistency:** định nghĩa và cách ghi có ổn định theo thời gian không?
- **Granularity:** grain là event, booking, user, session hay market?
- **Selection:** ai bị thiếu hoặc không được ghi nhận?
- **Permission:** mục đích phân tích có nằm trong phạm vi được phép không?
- **Reproducibility:** có thể xác định đúng snapshot đã dùng không?

Ví dụ: một bảng event app có thể hữu ích để phân tích thao tác trên giao diện, nhưng không nhất thiết là source of truth cho booking đã xác nhận hoặc thanh toán. Chọn nguồn theo **câu hỏi và định nghĩa outcome**, không theo bảng dễ truy vấn nhất.

## 6. Source register: danh mục nguồn dữ liệu

Source register là bảng ghi nhận những nguồn được sử dụng hoặc cân nhắc trong phân tích.

| Trường | Nội dung cần ghi |
| --- | --- |
| **Source ID** | Mã nguồn ổn định |
| **Tên nguồn** | Tên bảng, API, file, survey hoặc hệ thống |
| **Owner/steward** | Người/nhóm chịu trách nhiệm nghiệp vụ và dữ liệu |
| **Producer** | Hệ thống hoặc quy trình tạo dữ liệu |
| **Purpose** | Mục đích thu thập ban đầu đã biết |
| **Permitted use** | Mục đích sử dụng được phê duyệt |
| **Population/coverage** | Đối tượng và phạm vi được ghi nhận |
| **Grain** | Một dòng đại diện cho điều gì |
| **Refresh/cadence** | Real-time, daily, monthly, one-off |
| **Schema/version** | Schema, contract hoặc version |
| **Sensitivity** | Public, internal, confidential, personal, sensitive |
| **Access path** | Cách truy cập được phê duyệt |
| **Quality status** | Known issues, validation, freshness |
| **Retention** | Thời hạn và quy tắc xóa/lưu |
| **Restrictions** | Không được tái định danh, chia sẻ hoặc dùng cho mục đích nào |

Nếu một nguồn không có owner, không rõ mục đích được phép hoặc không xác định được nơi lưu, đó là vấn đề cần xử lý trước khi đưa nguồn vào phân tích có tác động.

## 7. Mục đích thu thập và mục đích sử dụng

Một nguồn được thu thập cho một mục đích không có nghĩa có thể dùng tùy ý cho mọi mục đích khác.

Ví dụ:

- Thông tin liên hệ được thu thập để vận hành giao dịch không tự động phù hợp để xây mô hình quảng cáo.
- Vị trí chính xác cần cho điều phối dịch vụ không tự động cần thiết cho báo cáo hiệu suất tổng hợp.
- Nội dung support được thu thập để giải quyết yêu cầu không mặc nhiên được phép dùng làm dữ liệu huấn luyện.
- Dữ liệu khảo sát một lần không nhất thiết được tái sử dụng để đánh giá nhân sự hoặc xếp hạng khách hàng.

Trong hồ sơ cần ghi:

1. Mục đích thu thập ban đầu, nếu biết.
2. Mục đích phân tích hiện tại.
3. Cơ sở/phê duyệt sử dụng theo policy và yêu cầu áp dụng.
4. Các mục đích không được bao gồm.
5. Thời hạn và điều kiện sử dụng.
6. Người có quyền xác nhận khi mục đích thay đổi.

Nếu hoạt động dựa trên consent, ghi version/notice, mục đích, phạm vi, thời điểm thu thập và cách xử lý khi consent được rút lại. **Consent không phải lúc nào cũng là cơ sở duy nhất hoặc phù hợp cho mọi hoạt động**; xác định cơ sở sử dụng theo yêu cầu áp dụng và quy trình review của tổ chức. Không suy luận quyền dùng dữ liệu từ việc người dùng đã từng đồng ý cho một mục đích khác.

Không tự suy diễn rằng “đã có trong warehouse” đồng nghĩa “được phép dùng”. Nếu chưa rõ quyền sử dụng, dừng việc mở rộng xử lý và hỏi owner/privacy/legal theo quy trình của tổ chức.

## 8. Data dictionary: định nghĩa trường phải cụ thể

Ví dụ dictionary cho một bảng booking tổng hợp:

| Trường | Kiểu | Định nghĩa | Ví dụ/miền giá trị | Lưu ý |
| --- | --- | --- | --- | --- |
| booking_id | String | Mã booking nội bộ | BKG-... | Identifier, hạn chế truy cập |
| created_at | Timestamp | Thời điểm tạo booking | UTC timestamp | Ghi timezone |
| confirmed_at | Timestamp/null | Thời điểm chuyển trạng thái confirmed | Timestamp hoặc null | Có thể late update |
| booking_status | Enum | Trạng thái hiện tại | pending, confirmed, cancelled | Cần version lifecycle |
| market_code | String | Mã thị trường vận hành | Mã được chuẩn hóa | Có thể nhạy cảm theo quy mô nhỏ |
| source_channel | Enum | Kênh khởi tạo booking | app, web, partner | Cần định nghĩa attribution |
| is_test_record | Boolean | Bản ghi thuộc môi trường thử nghiệm | true/false | Quy tắc loại trừ rõ |

Dictionary tốt nêu rõ **grain, null semantics, timezone, allowed values, owner, source và cách thay đổi schema**. Đừng chỉ ghi “timestamp” mà không nói đó là event time hay ingestion time.

## 9. Grain và đơn vị phân tích

Grain là ý nghĩa của một dòng. Nối bảng sai grain có thể nhân bản dòng và làm méo metric.

Ví dụ:

- booking_events: một dòng cho mỗi event.
- bookings: một dòng cho mỗi booking hiện tại.
- booking_items: một dòng cho mỗi hạng mục trong booking.
- users: một dòng cho mỗi canonical user.
- sessions: một dòng cho mỗi session.

Nếu nối một user có 3 booking với bảng event có 5 event/booking, join có thể tạo 15 dòng. Đếm số dòng sau join không còn là số user hoặc số booking.

Trong source register và methodology card, phải ghi:

- Grain từng bảng.
- Join key và cardinality dự kiến.
- Quy tắc dedup/identity resolution.
- Đơn vị numerator/denominator.
- Unit of assignment nếu phân tích thử nghiệm.
- Unit of inference nếu dữ liệu có cluster/repeated measures.

## 10. Provenance: ghi dữ liệu đến từ đâu và được xử lý thế nào

Một provenance record nên mô tả:

1. Source system/table/file/API.
2. Snapshot hoặc thời điểm trích xuất.
3. Query/API version và tham số.
4. Bộ lọc eligibility/exclusion.
5. Join, dedup, identity mapping.
6. Quy tắc xử lý null, late events và status lifecycle.
7. Aggregation và metric formula.
8. Người hoặc pipeline tạo artifact.
9. Output location/version và checksum khi phù hợp.

Provenance phải cho phép người review trả lời: **nếu một booking bị thay đổi trạng thái sau ngày báo cáo, kết quả nào bị ảnh hưởng và có cần phát hành lại không?**

## 11. Lineage từ nguồn tới quyết định

Một luồng phân tích có thể biểu diễn:

~~~mermaid
flowchart TD
    A["Booking source"] --> B["Validated staging"]
    C["Assignment log"] --> D["Eligible cohort"]
    B --> E["Canonical outcome events"]
    D --> F["Analysis dataset"]
    E --> F
    F --> G["Metric + estimator"]
    G --> H["QA and sensitivity"]
    H --> I["Report / dashboard"]
    I --> J["Decision record"]
~~~

Mỗi mũi tên cần có một mô tả hoặc artifact đủ để truy nguyên: query version, transformation, owner, validation và output. Không phải sơ đồ trang trí; nó là bản đồ nơi reviewer có thể kiểm tra nguồn gốc và ảnh hưởng của thay đổi.

## 12. Hồ sơ snapshot và thời điểm dữ liệu

Đối với mỗi lần phân tích, ghi:

- Dataset ID và snapshot/version.
- data_as_of hoặc watermark.
- Thời gian trích xuất và timezone.
- Schema version.
- Row count/partition count.
- Checksum hoặc object version nếu phù hợp.
- Mức độ complete/mature.
- Backfill/restatement sau snapshot.

Phân biệt:

- **Event time:** khi sự kiện xảy ra.
- **Ingestion time:** khi dữ liệu vào hệ thống.
- **Processing time:** khi pipeline xử lý.
- **As-of time:** trạng thái dữ liệu được chốt cho phân tích.

Một báo cáo được chạy lại trên snapshot mới là một run mới. Nếu kết quả thay đổi vì backfill, cần lưu revision và nói rõ kết quả nào đã được thay thế.

## 13. Hồ sơ phương pháp: từ câu hỏi đến estimand

Methodology record bắt đầu bằng câu hỏi kinh doanh và định nghĩa phép đo:

| Thành phần | Cần ghi |
| --- | --- |
| **Business question** | Quyết định nào cần hỗ trợ? |
| **Analytical question** | Đại lượng nào cần ước lượng/mô tả/dự báo? |
| **Population** | Đối tượng nào thuộc phạm vi? |
| **Unit of analysis** | User, booking, event, market, day...? |
| **Treatment/comparator** | Nếu causal/experiment, so sánh điều gì? |
| **Outcome** | Metric nào, định nghĩa ra sao? |
| **Time window** | Từ mốc nào tới mốc nào? |
| **Estimand** | ATE, ATT, ITT, DiD, prediction target hay descriptive rate? |
| **Method** | SQL aggregation, regression, experiment estimator, forecast...? |
| **Assumptions** | Những điều kiện nào cần để diễn giải? |
| **Uncertainty** | CI, prediction interval, sensitivity hoặc giới hạn khác |
| **Decision threshold** | Điều gì có thể làm đổi quyết định? |

Không để tên phương pháp thay cho mô tả. Ghi “dùng regression” chưa đủ; cần outcome, covariates, functional form, time structure, estimator, standard errors và lý do chọn.

## 14. Phân biệt descriptive, predictive và causal

| Mục tiêu | Câu hỏi | Hồ sơ cần nhấn mạnh |
| --- | --- | --- |
| **Descriptive** | Điều gì đã xảy ra? | Metric contract, coverage, source, denominator |
| **Diagnostic** | Điều gì có liên hệ với kết quả? | Alternative explanations, selection, model limits |
| **Predictive** | Điều gì có thể xảy ra tiếp theo? | Target, feature cutoff, train/test split, leakage, calibration |
| **Causal** | Điều gì thay đổi vì can thiệp? | Treatment, counterfactual, design, assumptions, interference |
| **Prescriptive** | Nên làm gì dưới ràng buộc nào? | Objective, constraints, trade-offs, owner, safety gates |

Một mô hình dự báo tốt không tự chứng minh biến đầu vào gây ra outcome. Một tương quan mạnh không tự cho phép thay đổi policy. Hồ sơ phải ghi đúng mục tiêu để người đọc không dùng kết quả sai câu hỏi.

## 15. Metric contract và phiên bản định nghĩa

Metric contract là tài liệu chuẩn hóa cách tính một chỉ số.

Ví dụ:

| Trường | Giá trị giả định |
| --- | --- |
| **Metric ID** | confirmed_user_rate_d7 |
| **Version** | v1 |
| **Grain** | Canonical eligible user |
| **Numerator** | User có ít nhất một booking confirmed trong 7×24h sau assignment |
| **Denominator** | Eligible users được gán và đã đủ D7 |
| **Time origin** | assigned_at |
| **Window** | [assigned_at, assigned_at + 7 days) |
| **Source** | Assignment log + authoritative booking lifecycle |
| **Pending** | Không đủ D7 hoặc source chưa complete |
| **Timezone** | UTC-aware calculation; local display specified |
| **Owner** | Metric owner được chỉ định |

Nếu đổi numerator, denominator, status semantics hoặc time window, tạo version mới và mô tả tương thích. Không âm thầm thay metric trong dashboard đang được dùng cho quyết định.

## 16. Nguyên tắc sử dụng dữ liệu có trách nhiệm

Một bộ nguyên tắc thực hành:

| Nguyên tắc | Câu hỏi tự kiểm tra |
| --- | --- |
| **Mục đích rõ ràng** | Vì sao cần dữ liệu này và kết quả sẽ hỗ trợ quyết định nào? |
| **Sử dụng phù hợp** | Mục đích hiện tại có được phép theo policy, thỏa thuận và yêu cầu áp dụng không? |
| **Tối thiểu hóa** | Có thể trả lời câu hỏi bằng ít trường, ít dòng hoặc dữ liệu ít chi tiết hơn không? |
| **Chính xác** | Có kiểm tra nguồn, định nghĩa, sai sót và cách sửa không? |
| **Công bằng** | Nhóm nào có thể bị thiếu, đại diện kém hoặc chịu tác động bất lợi? |
| **Minh bạch** | Người bị ảnh hưởng có được thông tin phù hợp theo yêu cầu áp dụng không? |
| **Bảo mật** | Ai cần truy cập và dữ liệu được bảo vệ ở từng môi trường thế nào? |
| **Giới hạn lưu giữ** | Khi nào dữ liệu và bản sao phải được xóa hoặc xem xét lại? |
| **Trách nhiệm giải trình** | Ai quyết định, ai review và ai xử lý khi có sự cố? |

Đây là nguyên tắc quản trị chung, không thay thế tư vấn pháp lý hoặc chính sách của tổ chức. Quyền sử dụng phụ thuộc vào bối cảnh, mục đích, thỏa thuận, cơ sở xử lý và quy định áp dụng tại nơi hoạt động.

## 17. Mục đích cụ thể và giới hạn tái sử dụng

Mỗi phân tích nên có một purpose statement:

> “Dùng dữ liệu booking và assignment ở mức tổng hợp để ước lượng tỷ lệ hoàn tất D7 theo nhóm được gán trong đợt thử nghiệm, phục vụ quyết định có tiếp tục thử nghiệm hay điều chỉnh quy trình.”

Một purpose statement tốt nêu:

- Câu hỏi và quyết định cần hỗ trợ.
- Population và phạm vi thời gian.
- Loại dữ liệu cần dùng.
- Mức chi tiết cần thiết.
- Người/nhóm được nhận kết quả.
- Mục đích sử dụng kết quả.
- Các mục đích ngoài phạm vi.

Nếu dự án chuyển từ phân tích vận hành sang quảng cáo, chấm điểm cá nhân, đánh giá nhân viên hoặc huấn luyện mô hình, đó có thể là **mục đích mới** cần review riêng. Không coi sự tiện lợi kỹ thuật là sự cho phép.

## 18. Tối thiểu hóa dữ liệu: bắt đầu từ câu hỏi

Đừng lấy toàn bộ bảng rồi mới quyết định cột nào cần dùng. Hãy lập bảng need-to-have:

| Câu hỏi | Trường có thể cần | Trường thường không cần cho metric tổng hợp |
| --- | --- | --- |
| Conversion D7 theo arm | Assignment arm, canonical key tạm, assigned_at, confirmed outcome | Tên, email, số điện thoại |
| Hiệu suất theo market | Market code ở mức phù hợp, thời gian, outcome | GPS chính xác, địa chỉ nhà |
| Support rate | Support indicator, assigned user key, window | Toàn bộ nội dung hội thoại |
| Chi phí theo nhóm | Cost category, amount, currency, period | Thông tin thanh toán đầy đủ |
| Phân tích survey | Response, question version, segment cần thiết | Identifier trực tiếp nếu không cần follow-up |

Quy tắc:

1. Xác định trường bắt buộc cho estimand/metric.
2. Loại trường không cần trước khi export hoặc chia sẻ.
3. Dùng aggregate hoặc pseudonymous key khi phù hợp.
4. Giảm độ chính xác/chi tiết nếu không cần cho mục tiêu.
5. Ghi lý do nếu cần truy cập trường nhạy cảm.
6. Đặt ngày review và xóa bản tạm.

Tối thiểu hóa không chỉ là xóa cột sau khi tải. Nó bắt đầu từ quyền truy vấn, export, join và log.

## 19. Phân loại dữ liệu và xử lý theo mức nhạy cảm

Tên nhãn khác nhau giữa tổ chức. Ví dụ một scheme tổng quát:

| Mức | Ví dụ | Cách xử lý thường cần |
| --- | --- | --- |
| **Public** | Tài liệu công bố được phép | Kiểm tra license/source và tính toàn vẹn |
| **Internal** | Metric vận hành không nhạy cảm | Truy cập theo nhóm công việc |
| **Confidential** | Giá nội bộ, hiệu suất kinh doanh chi tiết | Giới hạn nhóm, ghi nhận chia sẻ |
| **Personal** | Email, số điện thoại, mã định danh | Purpose/access/retention controls |
| **Sensitive/high impact** | Dữ liệu đặc biệt nhạy cảm hoặc có thể ảnh hưởng quyền/lợi ích | Review tăng cường, kiểm soát chặt và phê duyệt phù hợp |

Phân loại dựa trên **nội dung, khả năng kết hợp và hậu quả nếu lộ**, không chỉ dựa vào tên bảng. Một mã giả danh vẫn có thể là dữ liệu cá nhân nếu có thể liên kết trở lại người cụ thể.

## 20. Pseudonymization không đồng nghĩa anonymization

| Cách xử lý | Ý nghĩa | Rủi ro còn lại |
| --- | --- | --- |
| **Direct identifier removal** | Bỏ tên/email/phone khỏi dataset | Có thể tái nhận diện từ thuộc tính khác |
| **Pseudonymization** | Thay identifier bằng token/key khác | Có thể nối lại nếu còn mapping hoặc key |
| **Aggregation** | Tổng hợp thành nhóm/count/rate | Cell nhỏ hoặc kết hợp nhiều bảng có thể lộ thông tin |
| **Anonymization** | Giảm khả năng nhận diện cá nhân theo tiêu chí phù hợp | Cần đánh giá rủi ro tái nhận diện trong bối cảnh |

Hash email hoặc số điện thoại không tự làm dữ liệu ẩn danh; không gian giá trị có thể đoán được và có thể bị dò. Nếu cần pseudonymous key, dùng cơ chế được quản lý, key riêng, access hạn chế và rotation theo policy. Không đưa mapping table vào cùng workspace phân tích.

## 21. Rủi ro tái nhận diện trong bảng tổng hợp

Một dashboard chỉ hiển thị số đếm vẫn có thể tiết lộ thông tin nếu:

- Cell chỉ có một hoặc vài người.
- Có thể lấy hiệu giữa hai bộ lọc gần giống nhau để suy ra một người.
- Segment hiếm kết hợp với market, ngày và loại dịch vụ.
- Nhiều bảng aggregate có thể nối chéo.
- Một người dùng có thể truy cập dashboard nhiều lần với filter khác nhau.

Biện pháp tùy bối cảnh:

- Áp dụng ngưỡng cell size và suppression.
- Gộp segment hiếm hoặc thời gian quá chi tiết.
- Kiểm soát query history và repeated differencing.
- Giới hạn export và quyền drill-down.
- Đánh giá disclosure risk trước khi chia sẻ ra ngoài.
- Cân nhắc differential privacy khi bài toán và năng lực triển khai phù hợp.

Không có một ngưỡng cell size cố định phù hợp mọi trường hợp. Chọn ngưỡng theo dữ liệu, khả năng liên kết, đối tượng nhận và hậu quả tiết lộ.

## 22. Differential privacy ở mức khái niệm

Differential privacy là một khung toán học giới hạn mức độ mà kết quả phân tích có thể tiết lộ sự hiện diện của một cá nhân trong dữ liệu, thông qua cơ chế thêm nhiễu được kiểm soát.

Các khái niệm cần hiểu:

- **Neighboring datasets:** hai bộ dữ liệu chỉ khác nhau ở sự tham gia của một đơn vị theo định nghĩa đã chọn.
- **Epsilon (ε):** tham số privacy loss; giá trị nhỏ hơn thường cho bảo vệ mạnh hơn nhưng utility có thể giảm.
- **Delta (δ):** xác suất ngoại lệ trong một số định nghĩa approximate DP.
- **Privacy budget:** ngân sách tích lũy qua nhiều truy vấn/release.
- **Contribution bounding:** giới hạn đóng góp tối đa của một đơn vị.

Differential privacy không phải chỉ thêm một lượng noise tùy ý vào chart. Cần xác định unit, adjacency, contribution bounds, composition, privacy budget, utility và threat model. Không tuyên bố một dashboard “đã differential private” nếu không có triển khai và review thực sự.

## 23. Access control: quyền truy cập theo nhiệm vụ

Nguyên tắc **least privilege**: mỗi người chỉ có quyền cần thiết để thực hiện nhiệm vụ được phê duyệt.

| Vai trò | Quyền ví dụ |
| --- | --- |
| **Data owner** | Phê duyệt mục đích, người nhận và điều kiện sử dụng |
| **Data steward** | Quản lý định nghĩa, quality, catalog và access workflow |
| **Analyst** | Truy vấn trường cần thiết trong môi trường được phép |
| **Reviewer** | Xem code, aggregate outputs và QA evidence |
| **Decision owner** | Nhận kết quả phù hợp để quyết định |
| **Platform/security admin** | Quản trị kỹ thuật theo quyền được phân công |

Các biện pháp:

- Role-based hoặc attribute-based access control.
- Row/column-level restrictions khi phù hợp.
- Read-only access cho phân tích không cần ghi nguồn.
- Tách production, staging và sandbox.
- Access expiry và periodic recertification.
- Log query/export và review bất thường.
- Thu hồi quyền khi dự án hoặc vai trò kết thúc.

Không chia sẻ chung tài khoản để “tiện làm việc”; khi đó audit trail không xác định được người thực hiện.

## 24. Môi trường phân tích an toàn

Một quy trình có thể tách:

1. **Raw zone:** dữ liệu nguồn, quyền rất hạn chế.
2. **Restricted staging:** dữ liệu đã chuẩn hóa, vẫn giữ kiểm soát cần thiết.
3. **Analysis zone:** dữ liệu tối thiểu/pseudonymous hoặc aggregate.
4. **Review zone:** code, logs và output được phép cho reviewer.
5. **Publication zone:** báo cáo tổng hợp đã qua disclosure review.

Không phải tổ chức nào cũng có đúng năm zone; điều quan trọng là xác định rõ dữ liệu nào đi qua đâu và ai có quyền ở mỗi bước. Không tải raw production data về laptop cá nhân hoặc môi trường AI công cộng khi chưa được phép.

## 25. Lưu giữ, xóa và bản sao

Retention plan phải bao gồm:

- Dữ liệu nguồn và snapshot.
- File export tạm, notebook cache và local copies.
- Pseudonymization mapping/key.
- Logs, temporary tables và intermediate datasets.
- Model artifacts và feature extracts.
- Báo cáo, aggregate output và bản chia sẻ.
- Backup/replica theo policy lưu trữ.

Một record nên ghi **retention owner, trigger, deadline, deletion method và evidence**. Khi dự án kết thúc, kiểm tra cả nơi lưu chính và bản sao nằm trong phạm vi quản lý. Nếu có nghĩa vụ giữ lại theo policy hoặc yêu cầu áp dụng, ghi rõ lý do và giới hạn access thay vì tự xóa.

Không giữ dữ liệu “phòng khi cần” vô thời hạn. Cũng không xóa log bắt buộc khiến tổ chức không thể điều tra sự cố.

## 26. Chia sẻ dữ liệu và báo cáo

Trước khi gửi file, dashboard hoặc link:

1. Xác định người nhận và mục đích.
2. Kiểm tra họ có quyền và need-to-know không.
3. Chọn mức chi tiết thấp nhất vẫn đáp ứng mục đích.
4. Loại identifier và trường không cần.
5. Kiểm tra cell nhỏ, filter và khả năng liên kết.
6. Kiểm tra file metadata, hidden sheets, comments và notebook outputs.
7. Dùng kênh chia sẻ được phê duyệt, có expiry nếu phù hợp.
8. Ghi recipient, artifact version, thời điểm và điều kiện sử dụng.

Một biểu đồ không có identifier vẫn cần review nếu phân khúc quá nhỏ hoặc có thể tiết lộ thông tin thương mại/confidential.

## 27. Dữ liệu công khai cũng cần hồ sơ

“Public” không đồng nghĩa không có điều kiện sử dụng. Hồ sơ nguồn công khai cần ghi:

- URL/source publisher và ngày truy cập.
- License/terms hoặc điều kiện sử dụng đã kiểm tra.
- Phạm vi địa lý/thời gian và coverage.
- Phương pháp thu thập và cập nhật.
- Attribution/citation requirements.
- Giới hạn chia sẻ, scraping hoặc tái phân phối nếu có.
- Khả năng dữ liệu thay đổi hoặc bị gỡ.

Nếu không rõ quyền tái sử dụng, không tự giả định có thể lưu toàn bộ dữ liệu hoặc phát hành lại. Có thể lưu metadata, reference và kết quả tổng hợp được phép.

## 28. Dữ liệu bên thứ ba và nhà cung cấp

Với vendor/API/provider, ghi:

- Provider và dataset/product name.
- Hợp đồng hoặc điều khoản liên quan đã được owner xác nhận.
- Mục đích được phép và nhóm người nhận.
- Data origin/collection method nếu provider công bố.
- Update cadence, coverage, known limitations.
- Subprocessors/transfer conditions khi liên quan.
- SLA, incident notification và deletion/return terms.
- Version, schema và change notification.

Không coi “đã mua dữ liệu” là quyền sử dụng vô hạn. Nếu provider không cung cấp provenance hoặc không rõ nguồn thu thập, đánh dấu limitation và escalte theo quy trình mua sắm/privacy.

## 29. Chất lượng dữ liệu là trách nhiệm có người sở hữu

Data quality không chỉ là một điểm số. Ghi theo chiều:

| Dimension | Câu hỏi | Ví dụ check |
| --- | --- | --- |
| **Completeness** | Trường/bản ghi cần thiết có đủ không? | Missing rate theo ngày/arm |
| **Validity** | Giá trị có đúng domain/range không? | Status thuộc enum hợp lệ |
| **Accuracy** | Có phản ánh đúng sự kiện ngoài đời không? | Reconcile với authoritative source |
| **Uniqueness** | Grain/key có bị trùng không? | Duplicate primary key |
| **Consistency** | Nhiều hệ thống/period có cùng nghĩa không? | Status mapping và schema diff |
| **Timeliness** | Dữ liệu có đúng hạn không? | Freshness/watermark |
| **Integrity** | Quan hệ tham chiếu có hợp lệ không? | Booking có user/assignment hợp lệ |

Mỗi issue cần severity, affected metrics, owner, resolution date và quyết định có tiếp tục dùng dữ liệu hay không. Analyst không tự biến một source FAIL thành PASS bằng cách xóa những dòng gây khó chịu.

## 30. Bias và giới hạn đại diện

Một nguồn có thể chính xác đối với người được ghi nhận nhưng không đại diện cho toàn bộ population.

Các câu hỏi:

- Ai không sử dụng app hoặc không có tài khoản?
- Ai không hoàn tất onboarding hoặc không cho phép một loại tracking?
- Nhóm nào có thiết bị/kết nối kém nên event bị thiếu?
- Market/segment nào ít dữ liệu hoặc chỉ xuất hiện trong một mùa?
- Survey response có khác với non-response không?
- Eligibility hoặc exclusion có loại bỏ nhóm khó phục vụ không?
- Model training labels có phản ánh quyết định lịch sử bị lệch không?

Ghi **target population**, **observed population**, coverage gap và giới hạn external validity. Không diễn giải “người dùng trong app” thành “tất cả khách hàng tiềm năng” nếu nguồn không bao phủ nhóm ngoài app.

## 31. Fairness: xem ai được lợi và ai chịu bất lợi

Nếu kết quả dùng để phân bổ ưu tiên, giá, hỗ trợ, fraud review hoặc quyền tiếp cận dịch vụ, hãy kiểm tra:

- Outcome và error rates theo nhóm liên quan, nếu được phép và có cơ sở.
- False positive/false negative và hậu quả không cân xứng.
- Coverage và missingness khác nhau.
- Proxy variables có thể đại diện cho thuộc tính nhạy cảm.
- Threshold có tạo khác biệt ngoài mục tiêu nghiệp vụ không?
- Có quy trình review/appeal hoặc human override không?

Không tự thu thập thuộc tính nhạy cảm chỉ để tạo bảng fairness. Việc dùng thuộc tính đó cũng cần purpose, access, safeguards và review phù hợp. Nếu không có dữ liệu cần thiết, ghi giới hạn đánh giá fairness thay vì khẳng định “không có bias”.

## 32. Ghi nhận missing data và cách xử lý

Không chỉ ghi “đã drop null”. Cần nêu:

- Trường nào thiếu, tỷ lệ thiếu và theo nhóm nào.
- Missing có nghĩa là không xảy ra, chưa cập nhật, không được thu thập hay không áp dụng?
- Missingness xảy ra trước hay sau treatment?
- Quy tắc exclusion/imputation và lý do.
- Kết quả có nhạy với các quy tắc khác không?
- Có thể tạo bias hoặc thay đổi denominator không?

Phân biệt **zero**, **unknown**, **not applicable**, **pending** và **not observed**. Chúng không thể thay thế lẫn nhau.

## 33. Hồ sơ ngoại lệ và quyết định xử lý dữ liệu

Mỗi exception nên có:

| Trường | Mô tả |
| --- | --- |
| **Issue ID** | Mã duy nhất |
| **Detected at** | Thời điểm phát hiện |
| **Source/field** | Nguồn và trường liên quan |
| **Description** | Vấn đề quan sát được |
| **Impact** | Metrics/populations bị ảnh hưởng |
| **Severity** | Critical/high/medium/low theo policy |
| **Workaround** | Cách xử lý tạm thời nếu được duyệt |
| **Owner** | Người xử lý |
| **Approval** | Ai chấp nhận workaround |
| **Resolution** | Fix, backfill, exclude hoặc remain open |
| **Reanalysis** | Có cần tính lại và phát hành lại không |

Nếu issue có thể đổi quyết định kinh doanh, phải đưa lên báo cáo và decision owner. Không giấu lỗi dữ liệu trong footnote chung.

## 34. Pre-analysis plan: ghi lựa chọn trước khi xem kết quả

Với thử nghiệm hoặc phân tích có rủi ro cherry-picking, lập kế hoạch trước khi xem outcome:

- Primary question và estimand.
- Population, eligibility, treatment/control.
- Primary outcome và metric contract/version.
- Time window, maturity và data cutoff.
- Estimator, standard errors và uncertainty method.
- Exclusions, missing-data rules và outlier handling.
- Guardrails và stopping rules.
- Subgroup/heterogeneity analyses đã định trước.
- Multiple-testing strategy.
- Sensitivity/falsification tests.
- Quy tắc thay đổi plan và người phê duyệt.

Không phải mọi phân tích khám phá đều cần pre-registration chính thức. Nhưng phải ghi thời điểm những lựa chọn quan trọng được đưa ra, đặc biệt khi lựa chọn có thể thay đổi kết luận.

## 35. Ghi lý do chọn phương pháp

Methodology record nên giải thích:

1. Vì sao phương pháp trả lời được câu hỏi.
2. Vì sao đơn vị phân tích và estimator phù hợp.
3. Assumptions cần thiết.
4. Những phương pháp thay thế đã cân nhắc.
5. Khi nào phương pháp không còn phù hợp.
6. Cách tính uncertainty và xử lý dependence.
7. Validation, diagnostics và sensitivity đã thực hiện.

Ví dụ: nếu rollout được randomize theo market, không nên dùng standard error độc lập ở cấp user mà bỏ qua clustering. Nếu mục tiêu là dự báo, phải ghi thời điểm feature availability để tránh leakage. Nếu chỉ mô tả before–after, không dùng ngôn ngữ causal.

## 36. Phân biệt fact, assumption, choice, result và recommendation

| Loại | Ví dụ | Cách ghi |
| --- | --- | --- |
| **Fact** | Assignment log có 8.000 users mỗi arm | Source, snapshot, query |
| **Assumption** | Outcome source đã complete sau D7 | Nêu lý do và cách kiểm tra |
| **Analytical choice** | Dùng ITT và Wald CI | Ghi phương pháp/version |
| **Result** | Effect point estimate +1,5 pp | Estimate, CI, units |
| **Interpretation** | Kết quả phù hợp với uplift dưới assumptions | Nêu giới hạn |
| **Recommendation** | Tiếp tục holdout thêm một kỳ | Owner, trigger, review date |

Không viết giả định thành sự thật. Không viết khuyến nghị như thể đó là kết quả thống kê. Người đọc phải phân biệt điều gì được quan sát, điều gì được giả định và điều gì là quyết định của con người.

## 37. Uncertainty và giới hạn phải được ghi cùng kết quả

Một kết quả có trách nhiệm không chỉ có point estimate:

- Sample size và unit.
- Effect size và đơn vị.
- Confidence interval hoặc prediction interval phù hợp.
- Phương pháp tạo khoảng.
- Maturity và data completeness.
- Missingness và sensitivity.
- Cluster/repeated-measures assumptions.
- Multiplicity và exploratory status.
- External validity/population scope.
- Economic assumptions nếu có projection.

Không dùng “không có ý nghĩa thống kê” như bằng chứng effect bằng 0. Không dùng point estimate làm dự báo tài chính chắc chắn. Nếu uncertainty có thể đổi quyết định, phải nói rõ.

## 38. Ghi nhận bias và sensitivity đã kiểm tra

Tạo limitation register:

| Limitation ID | Rủi ro | Kiểm tra | Kết quả | Còn lại |
| --- | --- | --- | --- | --- |
| L01 | Late booking events | Watermark/backfill audit | Complete trong toy | Có thể restate sau snapshot |
| L02 | Identity merge | Duplicate/crosswalk check | Một số merge chưa rõ | Ảnh hưởng nhỏ chưa định lượng |
| L03 | Concurrent campaign | Campaign calendar | Chưa có | Confounding chưa loại trừ |
| L04 | Small segments | Cell-size review | Một số cell bị suppression | Không báo subgroup chi tiết |

Ghi cả kiểm tra **không làm thay đổi kết quả**. Chỉ liệt kê những sensitivity test đã chạy và nguồn chứng minh; không đánh dấu “checked” nếu chỉ mới đề xuất.

## 39. Reproducibility và auditability

Một hồ sơ có thể tái lập cần liên kết:

- Source revision/commit.
- Query, notebook/script và version.
- Dataset snapshot/as-of/schema.
- Runtime và dependency lockfile.
- Config và parameters.
- Random seed/RNG nếu liên quan.
- Run ID, command và thời điểm chạy.
- QA outputs, logs và report version.
- Người thực hiện/reviewer.

Một hồ sơ có thể audit còn cần biết **ai có quyền**, **ai đã truy cập hoặc thay đổi**, **ai phê duyệt ngoại lệ** và **quyết định nào đã dựa trên output**. Tái chạy được không đồng nghĩa đã sử dụng dữ liệu đúng mục đích.

## 40. Trách nhiệm của người phân tích

Người phân tích có trách nhiệm:

1. Hiểu câu hỏi và không phóng đại khả năng dữ liệu.
2. Kiểm tra quyền sử dụng trước khi truy vấn/chia sẻ.
3. Giảm dữ liệu cá nhân và giới hạn quyền truy cập.
4. Chọn nguồn và phương pháp phù hợp.
5. Ghi assumptions, exclusions, limitations và uncertainty.
6. Kiểm tra code, query, joins, metric và kết quả.
7. Không che giấu issue làm đổi kết luận.
8. Không tự ý tái sử dụng hoặc công bố dữ liệu.
9. Báo cáo xung đột lợi ích hoặc áp lực chọn kết quả.
10. Chuyển vấn đề vượt thẩm quyền tới owner phù hợp.

Trách nhiệm không có nghĩa analyst phải tự quyết mọi vấn đề pháp lý, bảo mật hoặc sản phẩm. Trách nhiệm là **nhận ra giới hạn thẩm quyền, dừng khi cần và đưa đúng người vào quyết định**.

## 41. Vai trò và quyền quyết định

| Vai trò | Trách nhiệm chính | Không nên tự mặc định |
| --- | --- | --- |
| **Data owner** | Xác nhận mục đích, phạm vi và quyền sử dụng | Không thay reviewer phương pháp |
| **Data steward** | Định nghĩa, catalog, quality và lineage | Không tự quyết mọi use case mới |
| **Analyst** | Thiết kế, phân tích, QA và báo cáo giới hạn | Không tự phê duyệt mục đích xử lý |
| **Method reviewer** | Review design, estimator, assumptions và inference | Không chịu trách nhiệm thay decision owner |
| **Privacy/legal** | Hướng dẫn review theo policy/yêu cầu áp dụng | Không thay owner nghiệp vụ xác định mục đích |
| **Security/platform** | Kiểm soát hạ tầng, access và incident | Không xác nhận kết luận thống kê |
| **Decision owner** | Quyết định hành động và chấp nhận rủi ro trong thẩm quyền | Không thay đổi kết quả phân tích |
| **Publisher/communications** | Đảm bảo thông điệp công bố đúng phạm vi | Không làm mất limitation để thông điệp hấp dẫn |

Một người có thể đảm nhiệm nhiều vai trò ở dự án nhỏ, nhưng quyền phê duyệt và trách nhiệm phải được ghi rõ. Với quyết định có tác động lớn, cần review độc lập phù hợp.

## 42. RACI cho vòng đời phân tích

RACI là cách ghi ai thực hiện (R), ai chịu trách nhiệm cuối (A), ai được tham vấn (C) và ai được thông báo (I).

| Hoạt động | Analyst | Data owner | Steward | Privacy/security | Reviewer | Decision owner |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định câu hỏi | R | C | I | I | C | A |
| Xác nhận mục đích dữ liệu | C | A/R | C | C | I | I |
| Định nghĩa metric | R | C | A/C | I | C | I |
| Cấp quyền truy cập | I | A | C | R/C | I | I |
| Phân tích và QA | A/R | I | C | I | C | I |
| Review phương pháp | R | I | I | I | A | I |
| Phê duyệt công bố | R | C | I | C | C | A |
| Quyết định hành động | C | C | I | C | C | A/R |
| Xử lý data incident | C | C | R | A/R | I | I |

Đây là ví dụ phân vai. Tổ chức cần điều chỉnh theo policy, quy mô và quyền hạn thực tế; tránh để mọi ô A dồn vào analyst hoặc không có người A cho một hoạt động.

## 43. Decision log: ghi ai quyết định điều gì

Decision log khác với analysis log. Nó ghi lựa chọn quản trị và lý do:

| Trường | Nội dung |
| --- | --- |
| **Decision ID** | Mã quyết định |
| **Date/time** | Thời điểm |
| **Decision owner** | Người có thẩm quyền |
| **Question** | Vấn đề cần quyết |
| **Evidence version** | Report/run/data version |
| **Options considered** | Các lựa chọn |
| **Decision** | Chọn gì |
| **Rationale** | Lý do và trade-off |
| **Risk accepted** | Rủi ro nào được chấp nhận và bởi ai |
| **Conditions** | Điều kiện/guardrails |
| **Review trigger/date** | Khi nào xem xét lại |

Decision log bảo vệ tính toàn vẹn của phân tích: analyst ghi evidence; decision owner chịu trách nhiệm lựa chọn hành động. Nếu lãnh đạo yêu cầu đổi metric sau khi xem kết quả, ghi nhận yêu cầu và lý do, không sửa âm thầm lịch sử.

## 44. Change log và versioning

Thay đổi có thể ảnh hưởng kết quả:

- Source schema hoặc upstream logic.
- Query/filter/join.
- Metric contract.
- Population/eligibility.
- Method/estimator/standard error.
- Exclusion/missing-data handling.
- Data snapshot/backfill.
- Model/features/threshold.
- Dashboard calculation hoặc visualization.
- AI prompt/model/tool khi nó ảnh hưởng nội dung tạo ra.

Mỗi change record nên có before/after, lý do, người đề xuất, reviewer, ngày áp dụng, validation, impact assessment và report versions bị ảnh hưởng. Không ghi đè báo cáo cũ; tạo version mới và liên kết bản thay thế.

## 45. Audit trail và logging

Audit trail có thể ghi:

- User/service identity thực hiện truy vấn.
- Dataset/table và loại hành động.
- Thời điểm, môi trường và job/run ID.
- Export/download hoặc share events.
- Permission grant/revoke.
- Schema/metric changes.
- Approval và exception records.

Log cần được bảo vệ khỏi chỉnh sửa trái phép, có thời hạn lưu và quyền truy cập phù hợp. Tránh ghi raw personal data, query parameters chứa secrets hoặc nội dung nhạy cảm không cần thiết vào log.

Audit log chỉ là bằng chứng về sự kiện hệ thống ghi nhận; nó không chứng minh người truy cập đã hiểu đúng dữ liệu hoặc sử dụng đúng mục đích. Cần kết hợp với review và governance.

## 46. Xung đột lợi ích và áp lực kết quả

Người phân tích có thể chịu áp lực:

- Chọn metric có lợi cho một nhóm.
- Bỏ subgroup hoặc thời kỳ không thuận lợi.
- Thay đổi baseline sau khi xem kết quả.
- Dùng ngôn ngữ causal dù design chỉ mô tả.
- Công bố point estimate nhưng giấu uncertainty.
- Không ghi issue dữ liệu vì sắp tới deadline.

Thực hành:

1. Ghi trước metric/estimand chính khi phù hợp.
2. Lưu analysis history và các thay đổi.
3. Báo kết quả bất lợi như kết quả khác.
4. Nêu limitation ngay cạnh claim.
5. Dùng reviewer độc lập khi kết luận có tác động lớn.
6. Ghi yêu cầu thay đổi và người phê duyệt.
7. Escalate nếu bị yêu cầu làm sai lệch hoặc che giấu bằng chứng.

Tính chuyên nghiệp không phải là luôn có câu trả lời thuận lợi; đó là báo cáo điều dữ liệu thực sự hỗ trợ.

## 47. Ghi nhận việc sử dụng AI trong quy trình phân tích

Nếu AI được dùng để viết SQL, tạo code, giải thích kết quả, phân loại văn bản hoặc soạn báo cáo, hồ sơ cần ghi:

- Mục đích sử dụng AI và bước nào trong workflow.
- Tên công cụ/model và version nếu có thể xác định.
- Thời điểm hoặc run ID.
- Loại input được cung cấp, không cần lưu raw personal data vào log.
- Prompt/template version khi ảnh hưởng kết quả.
- Công cụ/connector được gọi và phạm vi quyền.
- Output nào được dùng, sửa hoặc loại bỏ.
- Kiểm tra độc lập nào đã thực hiện.
- Người review và người phê duyệt kết quả cuối.

Không cần lưu mọi trao đổi không liên quan. Cần lưu đủ provenance để giải thích phần AI đã tham gia và cách output được kiểm chứng.

## 48. AI output không phải nguồn dữ liệu có thẩm quyền

AI có thể:

- Tóm tắt tài liệu.
- Đề xuất query hoặc code.
- Tạo giả thuyết và phản ví dụ.
- Gợi ý metric hoặc phương pháp.
- Soạn phần diễn giải.

Nhưng AI có thể bịa nguồn, hiểu sai schema, tạo join sai grain, bỏ sót điều kiện hoặc diễn giải tương quan thành nhân quả. Vì vậy:

1. Truy ngược số liệu về source of truth.
2. Kiểm tra query, code và denominator.
3. Chạy tests trên dữ liệu được phép.
4. So sánh output với phép tính độc lập.
5. Xác minh citation/tài liệu gốc.
6. Ghi phần nào do AI đề xuất và phần nào đã được analyst xác nhận.

Không ghi “AI đã xác minh” như một hình thức assurance. Chỉ ghi **test cụ thể, người thực hiện và bằng chứng**.

## 49. Không đưa dữ liệu nhạy cảm vào prompt không được phép

Trước khi gửi input tới AI tool:

- Xác nhận công cụ và workspace được phê duyệt cho loại dữ liệu đó.
- Kiểm tra điều khoản xử lý, retention, training/use settings theo policy hiện hành.
- Loại tên, email, phone, địa chỉ, payment identifiers và nội dung riêng tư không cần thiết.
- Dùng dữ liệu tổng hợp hoặc synthetic fixture nếu đủ cho nhiệm vụ.
- Không gửi secrets, credentials, access tokens hoặc private keys.
- Không dán raw support conversations nếu chưa được phép và chưa tối thiểu hóa.
- Kiểm tra output có thể tiết lộ lại dữ liệu đầu vào không.

Không mặc định rằng việc thay tên bằng ID đã loại bỏ rủi ro nhận diện. Nếu chưa biết môi trường AI có được phép xử lý dữ liệu hay không, chỉ dùng ví dụ tổng hợp và hỏi data/privacy owner.

## 50. Human review và trách nhiệm khi dùng AI

| Công việc AI hỗ trợ | Kiểm tra của con người |
| --- | --- |
| Sinh SQL | Grain, join cardinality, filters, permission, query result |
| Sinh Python/R | Logic, dependencies, tests, numerical correctness |
| Đề xuất metric | Numerator, denominator, purpose và business meaning |
| Giải thích mô hình | Assumptions, diagnostics, alternatives, uncertainty |
| Tóm tắt văn bản | Sampling, source coverage, hallucination, privacy |
| Viết khuyến nghị | Evidence, trade-offs, affected groups, decision owner |
| Tạo nội dung báo cáo | Citation, disclosure, accuracy và limitation |

Người có thẩm quyền vẫn phải quyết định. Nếu AI tham gia một quyết định có ảnh hưởng đáng kể tới người dùng, cần review theo policy và quy trình áp dụng; không tự động hóa quyết định chỉ vì model trả lời tự tin.

## 51. Ghi provenance cho AI-generated code và analysis

Một AI-assisted artifact record có thể gồm:

| Trường | Nội dung |
| --- | --- |
| **Artifact ID** | Mã SQL/script/report |
| **AI role** | Draft, explanation, classification, code suggestion |
| **Tool/model** | Tên và version được ghi nhận |
| **Prompt version** | Template hoặc prompt ID |
| **Input class** | Synthetic, aggregate, internal, personal, confidential |
| **Output revision** | Commit hoặc artifact version |
| **Human edits** | Thay đổi quan trọng sau khi nhận output |
| **Validation** | Tests, reconciliation, source checks |
| **Reviewer** | Người kiểm tra |
| **Disposition** | Accepted, modified, rejected |

Không lưu raw prompt có chứa dữ liệu nhạy cảm chỉ để đáp ứng audit. Có thể lưu prompt đã redact, template version và metadata đủ dùng theo policy.

## 52. Quyền sở hữu và sử dụng mô hình/phân tích

Hồ sơ mô hình nên nêu:

- Mục đích và use cases được phép.
- Những quyết định không được dùng output để tự động hóa.
- Training/validation data sources và snapshot.
- Feature definitions, label definition và cutoff time.
- Performance theo population/segment phù hợp.
- Known limitations, drift indicators và monitoring owner.
- Human review/appeal path nếu có ảnh hưởng đến cá nhân.
- Version, deployment date, rollback trigger.

Nếu một mô hình được huấn luyện bằng dữ liệu cho mục đích khác, phải review quyền sử dụng và tính phù hợp trước khi triển khai. Không giả định dữ liệu có thể được dùng lại chỉ vì kỹ thuật cho phép.

## 53. Báo cáo kết quả có trách nhiệm

Một báo cáo nên trình bày theo thứ tự:

1. **Câu hỏi và quyết định:** tại sao phân tích được thực hiện?
2. **Phạm vi:** population, period, geography và exclusions.
3. **Nguồn:** source IDs, snapshot, owner và quality status.
4. **Phương pháp:** metric, estimand, model, assumptions và code version.
5. **Kết quả:** counts, rates, effect, uncertainty và units.
6. **Kiểm tra:** validation, sensitivity, bias, guardrails.
7. **Giới hạn:** điều gì chưa biết hoặc không thể kết luận?
8. **Khuyến nghị:** options, trade-offs, owner và conditions.
9. **Provenance:** report/run ID, data as-of và revision.
10. **Liên hệ:** người chịu trách nhiệm giải đáp và ngày review.

Đặt limitation cạnh claim mà nó giới hạn. Không đẩy mọi điều kiện quan trọng xuống một phụ lục mà người ra quyết định khó thấy.

## 54. Viết câu kết luận đúng mức bằng chứng

| Cách viết quá mức | Cách viết có trách nhiệm hơn |
| --- | --- |
| “Tính năng làm conversion tăng 4%.” | “Conversion quan sát tăng 4 pp sau rollout; thiết kế hiện tại chưa tách được tác động của tính năng khỏi thay đổi cùng kỳ.” |
| “Khách hàng thích tính năng.” | “Trong số người trả lời survey, 72% chọn mức hài lòng 4–5; response rate là 31% và có thể có nonresponse bias.” |
| “Mô hình phát hiện fraud chính xác 95%.” | “Accuracy là 95% trên test set theo threshold đã nêu; cần xem precision/recall, prevalence và performance theo nhóm.” |
| “Doanh thu sẽ tăng 10%.” | “Dự báo point estimate tăng 10%; prediction interval và giả định về supply/price được nêu trong phần forecast.” |
| “Không có bias.” | “Các kiểm tra đã thực hiện chưa phát hiện một số dạng disparity; những nhóm/biến chưa có dữ liệu vẫn chưa được đánh giá.” |

Tránh từ “chứng minh”, “đảm bảo”, “không có rủi ro” nếu bằng chứng không hỗ trợ mức khẳng định đó.

## 55. Data incident: khi phát hiện sử dụng sai hoặc lộ dữ liệu

Ví dụ incident:

- File export có email/phone được gửi nhầm người nhận.
- Notebook public chứa output có thể tái nhận diện.
- Query dùng dữ liệu vượt mục đích được phê duyệt.
- Credential xuất hiện trong log.
- Dataset được chia sẻ qua kênh không được phép.
- Một dashboard làm lộ cell hiếm sau khi thêm filter.

Phản ứng theo policy của tổ chức:

1. **Dừng hoặc giới hạn** hoạt động có thể làm sự cố lan rộng.
2. **Bảo vệ bằng chứng** cần thiết, không phát tán thêm dữ liệu.
3. **Báo đúng kênh/owner** security, privacy, data owner hoặc incident response.
4. **Ghi nhận phạm vi:** loại dữ liệu, hệ thống, người nhận, thời gian, bản sao đã biết.
5. **Thu hồi quyền/link/token** nếu được phân công và an toàn để thực hiện.
6. **Đánh giá tác động** cùng người có thẩm quyền.
7. **Thực hiện khắc phục** và lưu evidence theo quy trình.
8. **Review nguyên nhân gốc** và cải thiện kiểm soát.

Không tự ý xóa bằng chứng, liên hệ người bị ảnh hưởng hoặc công bố incident khi chưa theo quy trình. Nghĩa vụ thông báo và thời hạn xử lý phụ thuộc yêu cầu áp dụng và tổ chức có thẩm quyền.

## 56. Risk register cho một dự án phân tích

| Risk ID | Rủi ro | Khả năng/tác động | Kiểm soát | Owner |
| --- | --- | --- | --- | --- |
| R01 | Dùng nguồn sai mục đích | High impact | Purpose review, access approval | Data owner |
| R02 | Lộ identifier trong export | High impact | Minimization, DLP, restricted share | Analyst/security |
| R03 | Join làm nhân bản booking | High | Grain tests, uniqueness checks | Analyst/steward |
| R04 | Event chưa mature bị coi là zero | Medium/high | Watermark, pending status | Data Engineering |
| R05 | Nhóm nhỏ bị tái nhận diện | High impact | Suppression, disclosure review | Privacy owner |
| R06 | AI hallucinate metric/source | Medium/high | Source verification, human review | Analyst |
| R07 | Bias do coverage không đều | High | Coverage analysis, sensitivity | Analyst/domain owner |
| R08 | Báo cáo cũ tiếp tục được dùng | Medium | Versioning, superseded notice | Report owner |

Đánh giá khả năng/tác động theo risk framework của tổ chức. Bảng trên là ví dụ, không phải xếp hạng rủi ro thực tế.

## 57. Trách nhiệm khi kết quả ảnh hưởng đến cá nhân

Nếu phân tích được dùng để quyết định ưu tiên dịch vụ, giá, eligibility, fraud review, hỗ trợ hoặc quyền tiếp cận:

- Xác định quyết định nào có thể ảnh hưởng đến cá nhân.
- Đánh giá dữ liệu và biến proxy có phù hợp mục đích không.
- Kiểm tra chất lượng, fairness và error rates theo nhóm phù hợp.
- Có người review khi cần, đặc biệt với trường hợp bất thường.
- Ghi lý do quyết định và phiên bản model/policy.
- Xác định cách người bị ảnh hưởng có thể yêu cầu xem xét lại nếu quy trình áp dụng yêu cầu.
- Theo dõi tác động ngoài dự kiến sau triển khai.

Một metric tổng hợp có thể che giấu tác động khác nhau giữa các nhóm. Không suy từ average improvement sang “mọi người đều được lợi”.

## 58. Lưu trữ hồ sơ và khả năng truy cập sau khi dự án kết thúc

Hồ sơ phải có cấu trúc để người khác tìm được:

- Project/analysis ID.
- Source register và data dictionary version.
- Analysis plan/methodology card.
- Query/code revision.
- Dataset snapshot metadata.
- QA, limitation và risk register.
- Access/approval references.
- AI artifact record nếu có.
- Report/decision/change log.
- Retention/deletion record.

Chỉ người được phép mới có thể xem artifact nhạy cảm. Tài liệu mô tả nguồn có thể chia sẻ rộng hơn raw data; tách metadata công khai nội bộ khỏi nội dung hạn chế.

## 59. Khi nào cần cập nhật hồ sơ?

Hồ sơ không phải tài liệu viết một lần rồi bỏ quên. Cập nhật khi:

- Thêm nguồn hoặc mục đích sử dụng.
- Thay đổi schema, owner hoặc quyền truy cập.
- Metric/estimand/definition thay đổi.
- Data pipeline được backfill hoặc restate.
- Thay đổi sample, exclusions hoặc method.
- AI model/tool/prompt có ảnh hưởng output.
- Có incident hoặc phát hiện bias/quality issue mới.
- Báo cáo được dùng cho quyết định khác với mục đích ban đầu.
- Hết retention hoặc dự án kết thúc.

Mỗi lần cập nhật cần version, ngày, người thay đổi, lý do, reviewer và danh sách output bị ảnh hưởng.

## 60. Ví dụ xuyên suốt: đánh giá quy trình nhắc xác nhận booking

Một nhóm phân tích muốn đánh giá một quy trình nhắc xác nhận booking mới. Mục tiêu là cung cấp bằng chứng cho quyết định tiếp tục thử nghiệm, điều chỉnh hay mở rộng. Đây là **tình huống tổng hợp**, không phải hệ thống hay kết quả thực tế.

Thiết kế giả định:

- Eligible users được gán ngẫu nhiên 1:1.
- **Control C:** quy trình xác nhận hiện tại.
- **Treatment T:** quy trình nhắc xác nhận mới.
- Đơn vị assignment và phân tích chính: canonical eligible user.
- Primary outcome: có ít nhất một booking confirmed trong 7×24 giờ sau assignment.
- Guardrails: support contact D7 và refund/cancellation D30.
- Mục tiêu phân tích: ITT difference giữa nhóm được gán T và C.

### 60.1. Nguồn dữ liệu cần thiết

| Source ID | Nguồn | Grain | Mục đích | Owner giả định |
| --- | --- | --- | --- | --- |
| SRC-01 | Assignment log | Một dòng/user/experiment assignment | Population, arm, time origin | Experiment platform |
| SRC-02 | Booking lifecycle | Một dòng/booking state event | Xác định confirmed outcome | Booking operations |
| SRC-03 | Campaign calendar | Một dòng/campaign/market/time | Kiểm tra concurrent interventions | Marketing operations |
| SRC-04 | Support contact aggregate | Một dòng/user hoặc daily aggregate theo contract | Guardrail support | Customer operations |
| SRC-05 | Refund/cancellation aggregate | Một dòng/booking hoặc user theo contract | Guardrail D30 | Finance/operations |

Không lấy toàn bộ nội dung hội thoại support nếu chỉ cần biết user có phát sinh contact hay không. Không cần email, phone, địa chỉ hoặc GPS chính xác để tính primary rate ở cấp aggregate.

### 60.2. Source register rút gọn

| Source | Snapshot/as-of | Access/sensitivity | Known issue | Status giả định |
| --- | --- | --- | --- | --- |
| SRC-01 | Assignment snapshot v1 | Restricted, pseudonymous key | Cần audit duplicate/crossover | PASS sau QA |
| SRC-02 | Booking lifecycle v1 | Restricted staging | Late status updates | PASS có watermark |
| SRC-03 | Campaign calendar | Internal | Chưa nối đủ campaign theo market | OPEN |
| SRC-04 | Support aggregate D7 | Aggregate | Raw text không cần cho câu hỏi | PASS |
| SRC-05 | Refund/cancel D30 | Aggregate | Cần đủ maturity | PENDING rồi mới PASS |

Trạng thái trên là giả định của bài tập. Trong dự án thật, analyst phải có bằng chứng QA và approval; không sao chép chữ PASS từ ví dụ.

### 60.3. Methodology card

| Trường | Nội dung giả định |
| --- | --- |
| **Question** | Quy trình nhắc xác nhận có thay đổi confirmed-user rate D7 không? |
| **Population** | Eligible users được gán trong experiment |
| **Treatment** | Được gán quy trình mới |
| **Comparator** | Được gán quy trình hiện tại |
| **Estimand** | ITT risk difference, T−C |
| **Primary metric** | Confirmed users D7 / assigned eligible users đủ maturity |
| **Time origin** | Assignment timestamp |
| **Window** | 7×24h sau assignment |
| **Estimator** | Chênh lệch hai tỷ lệ |
| **Uncertainty** | Wald 95% CI trong toy, independent-user assumption |
| **Guardrails** | Support D7, refund/cancel D30 |
| **Key assumptions** | Assignment integrity, stable measurement, no material interference |
| **Data cutoff** | Sau khi cohort cuối cùng đủ D7/D30 và source watermark complete |

### 60.4. Kết quả tổng hợp giả định

| Metric | Control C | Treatment T |
| --- | ---: | ---: |
| Assigned eligible users | **8.000** | **8.000** |
| Confirmed users D7 | **1.600** | **1.720** |
| Confirmed rate D7 | **20,0%** | **21,5%** |
| Support users D7 | **320** | **360** |
| Support rate | **4,0%** | **4,5%** |
| Refund/cancel users D30 | **80** | **104** |
| Refund/cancel rate | **1,0%** | **1,3%** |

Primary effect:

\[
\widehat\Delta=21{,}5\%-20{,}0\%
=\boxed{+1{,}5\ \mathrm{pp}}.
\]

Với Wald 95% CI đơn giản:

\[
\boxed{CI\approx[+0{,}2435;\ +2{,}7565]\ \mathrm{pp}.}
\]

Khoảng này dựa trên giả định user độc lập và không thay thế inference nếu unit assignment thực tế có cluster/repeated measures. Support và refund/cancel là guardrails mô tả; cần đánh giá uncertainty và severity riêng.

### 60.5. Điều gì hồ sơ phải làm rõ trước khi ra quyết định?

- Campaign calendar chưa đầy đủ: chưa loại được concurrent campaign.
- Booking lifecycle có late status update: phải ghi watermark và restatement policy.
- Support transcript có thể chứa thông tin riêng tư: chỉ dùng aggregate contact indicator.
- Refund/cancel cần đủ D30: cohort chưa mature phải ở trạng thái pending.
- Assignment log phải kiểm tra duplicate, crossover, eligibility và SRM.
- Kết quả không tự nói tác động sẽ giữ nguyên khi mở rộng toàn thị trường.

Không thể chỉ nhìn +1,5 pp rồi bỏ qua các mục OPEN. Decision owner cần thấy rõ mức độ bằng chứng và rủi ro còn lại.

## 61. Lineage cụ thể cho tình huống

~~~mermaid
flowchart TD
    A["Experiment assignment log"] --> C["Eligible user cohort"]
    B["Booking lifecycle source"] --> D["Confirmed outcome D7"]
    C --> E["ITT analysis dataset"]
    D --> E
    F["Support aggregate"] --> G["Guardrail dataset"]
    H["Refund/cancel aggregate"] --> G
    I["Campaign calendar"] --> J["Concurrent intervention review"]
    E --> K["Primary estimate + CI"]
    G --> L["Guardrail assessment"]
    J --> M["Limitation / sensitivity review"]
    K --> N["Evidence report"]
    L --> N
    M --> N
    N --> O["Decision log"]
~~~

Mỗi node nên có source ID, version, owner và QA. Mỗi edge nên có query/transformation ID. Khi SRC-02 backfill, reviewer phải biết dataset E và estimate K có cần tạo version mới không.

## 62. Privacy review cho tình huống

| Trường | Cần dùng? | Lý do |
| --- | --- | --- |
| Pseudonymous assignment key | Có, trong môi trường hạn chế | Join assignment với outcome |
| Assignment arm/time | Có | Định nghĩa treatment và cửa sổ |
| Booking confirmed status/time | Có | Primary outcome |
| Email/phone | Không | Không cần cho metric |
| GPS chính xác | Không | Không cần cho câu hỏi |
| Support contact indicator | Có thể cần | Guardrail aggregate |
| Raw support transcript | Không trong phân tích này | Chỉ cần contact indicator |
| Refund/cancel status | Có | Guardrail D30 |
| Market code | Có điều kiện | Chỉ khi kiểm tra market/campaign; suppress cell nhỏ |

Hồ sơ cũng phải ghi access scope, retention, snapshot, người phê duyệt và điều kiện chia sẻ. Pseudonymous key vẫn cần bảo vệ như dữ liệu có khả năng liên kết lại.

## 63. Báo cáo một trang cho decision owner

> “Phân tích giả định dùng assignment log và booking lifecycle snapshot v1 để ước lượng ITT confirmed-user rate D7. Control đạt **20,0%** và treatment **21,5%**, chênh **+1,5 pp** với Wald CI **[+0,2435; +2,7565] pp** dưới giả định user độc lập. Support rate mô tả tăng từ **4,0% lên 4,5%**, refund/cancel D30 từ **1,0% lên 1,3%**; các guardrail cần đánh giá uncertainty và severity riêng. Campaign calendar chưa đầy đủ nên chưa loại được tác động đồng thời; booking source có late updates nên kết quả phụ thuộc watermark và snapshot. Phân tích chỉ dùng pseudonymous assignment key và aggregate support/refund indicators; raw support text, email, phone và GPS không cần cho mục tiêu này. Đề xuất chưa mở rộng chỉ dựa trên primary point estimate; hoàn tất campaign/source review, xác nhận D30 maturity và để decision owner ghi quyết định, điều kiện và ngày review.”

Đoạn này cho thấy kết quả, giới hạn nguồn, privacy choice và hành động tiếp theo cùng xuất hiện. Nó không khẳng định kết quả toy là bằng chứng thực tế.

## 64. Bài tập độc lập: lập hồ sơ cho phân tích hiệu quả hỗ trợ

Một nhóm muốn đánh giá việc thay đổi cách phân luồng yêu cầu hỗ trợ. Họ có các nguồn tổng hợp:

| Source | Nội dung | Grain | Tình trạng ban đầu |
| --- | --- | --- | --- |
| S1 | Support ticket events | Một dòng/event | Có thể trùng do retry |
| S2 | Ticket resolution table | Một dòng/ticket hiện tại | Status có thể thay đổi |
| S3 | Assignment log | Một dòng/user/assignment | Có arm và assigned_at |
| S4 | User profile | Một dòng/user | Có email, phone, region |
| S5 | Survey responses | Một dòng/response | Response rate thấp |
| S6 | Staffing schedule | Một dòng/agent/shift | Một số shift thiếu dữ liệu |

Dữ liệu giả định cho kỳ review:

| Metric | Control | Treatment |
| --- | ---: | ---: |
| Assigned users | **4.000** | **4.000** |
| Users có ticket | **600** | **520** |
| Tickets resolved trong 24h | **450** | **416** |
| Survey responses | **500** | **420** |
| Survey hài lòng 4–5 | **360** | **315** |

Giả định bổ sung:

- Treatment được gán ngẫu nhiên theo user.
- Outcome chính là có ít nhất một ticket được resolve trong 24h sau khi mở ticket đầu tiên trong 7 ngày sau assignment.
- Các số ticket và user trong bảng chỉ để thực hành; grain cần được xác minh trước khi dùng.
- Survey là optional và có thể có nonresponse bias.
- User profile chứa email/phone nhưng câu hỏi chính không cần hai trường này.

### 64.1. Câu hỏi tự giải

1. Viết purpose statement và business question.
2. Xác định nguồn nào cần thiết cho primary outcome và nguồn nào chỉ dùng cho diagnostics.
3. Lập source register tối thiểu cho S1–S6.
4. Xác định grain, join key và nguy cơ duplicate khi nối S1 với S2.
5. Đề xuất numerator, denominator và time origin cho metric.
6. Phân biệt rate theo assigned users với rate theo users có ticket.
7. Tính tỷ lệ survey response và satisfaction trong số respondents của từng arm.
8. Vì sao không được diễn giải satisfaction respondent như satisfaction của toàn bộ population?
9. Những trường nào trong S4 cần loại khỏi dataset phân tích?
10. Ghi ba rủi ro privacy/quality và owner chịu trách nhiệm.
11. Thiết kế lineage từ assignment tới report.
12. Viết một limitation statement và một decision log entry.

## 65. Đáp án bài tập: nguồn, metric và giới hạn

### 65.1. Purpose statement

> “Dùng assignment log, ticket lifecycle và event đã được chuẩn hóa ở mức tối thiểu để đánh giá liệu cách phân luồng mới có thay đổi tỷ lệ user có ticket được resolve trong 24 giờ hay không, phục vụ quyết định tiếp tục thử nghiệm hoặc điều chỉnh quy trình.”

Không đưa email/phone hoặc toàn bộ survey text vào mục đích này nếu không có nhu cầu và approval riêng.

### 65.2. Nguồn và grain

- **S3 assignment log:** cần cho population, arm và time origin.
- **S2 resolution table:** nguồn outcome hiện tại, cần status history nếu resolution có thể đổi.
- **S1 ticket events:** dùng để dựng first-ticket time, kiểm tra retry/duplicate và lifecycle; không đếm số dòng event như số ticket.
- **S6 staffing schedule:** diagnostics về capacity/shift, không nhất thiết là primary outcome.
- **S5 survey:** supplementary perception; phải báo response rate/nonresponse.
- **S4 profile:** chỉ dùng trường segment đã được phép và cần thiết; email/phone không cần cho metric chính.

Join S1–S2 phải xác định ticket ID, dedup event key và trạng thái cuối theo thời điểm. Join ticket events với user assignment cần đảm bảo mỗi ticket thuộc đúng user và cửa sổ sau assignment.

### 65.3. Hai loại tỷ lệ không được đánh đồng

Users có ticket / assigned:

\[
C=600/4000=15{,}0\%,\qquad
T=520/4000=13{,}0\%.
\]

Tickets resolved / users có ticket trong bảng aggregate:

\[
C=450/600=75{,}0\%,\qquad
T=416/520=80{,}0\%.
\]

Nhưng bảng có thể trộn **tickets** với **users**. Chỉ tính tỷ lệ thứ hai nếu numerator thực sự là số user có ít nhất một ticket resolved, không phải số ticket. Phải xác minh grain và metric contract trước khi gọi đây là user-level resolution rate.

Primary metric cần định nghĩa rõ, ví dụ:

\[
\frac{\text{Assigned users có ticket đầu tiên được resolve trong 24h}}
{\text{Assigned eligible users có đủ cửa sổ theo dõi}}.
\]

Nếu câu hỏi là thời gian xử lý sau ticket đầu tiên, denominator có thể là user có ticket; đó là estimand khác với tỷ lệ trên toàn bộ assigned users. Ghi rõ quyết định nào cần được hỗ trợ.

### 65.4. Survey response và satisfaction

Response rate:

\[
C=500/4000=12{,}5\%,\qquad
T=420/4000=10{,}5\%.
\]

Satisfaction trong respondents:

\[
C=360/500=72{,}0\%,\qquad
T=315/420=75{,}0\%.
\]

Không suy ra satisfaction toàn bộ population từ respondent-only rate. Response rate khác nhau có thể tạo nonresponse bias; cần kiểm tra respondent mix và báo giới hạn.

### 65.5. Privacy và quality risks

| Risk | Kiểm tra/kiểm soát | Owner |
| --- | --- | --- |
| Ticket event duplicate | Dedup theo event/ticket key, reconcile counts | Data steward/Engineering |
| Resolution status restated | Status history, snapshot/as-of, maturity | Support data owner |
| Email/phone bị export không cần thiết | Exclude columns, restrict source access | Analyst/data owner |
| Survey nonresponse | Response rates, respondent mix, limitation | Research/Analyst |
| Staffing shift missing | Coverage report, sensitivity | Operations |

### 65.6. Kết luận mẫu

> “Dữ liệu hiện tại cho thấy tỷ lệ user có ticket trên assigned là 15,0% ở control và 13,0% ở treatment. Trong nhóm có ticket, tỷ lệ tính từ các số đếm aggregate là 75,0% và 80,0%, nhưng cần xác minh numerator là user hay ticket trước khi diễn giải. Survey satisfaction trong respondents là 72,0% và 75,0%, với response rates lần lượt 12,5% và 10,5%, nên không đại diện chắc chắn cho toàn bộ assigned population. S1 có nguy cơ duplicate và S2 có thể restate status; cần hoàn tất lineage, dedup và maturity checks. Email/phone trong profile không cần cho câu hỏi chính và nên loại khỏi dataset phân tích. Chưa đưa ra kết luận rollout cho tới khi metric grain và source QA được xác nhận.”

## 66. Mẫu source register có thể tái sử dụng

Mẫu YAML dưới đây là skeleton. Thay placeholder bằng thông tin đã được owner xác nhận; không điền thông tin cá nhân hoặc credentials:

~~~yaml
source_id: SRC-001
name: "booking_lifecycle"
producer: "booking_platform"
owner: "assigned-data-owner"
steward: "assigned-data-steward"
purpose:
  original: "record booking lifecycle events"
  current_analysis: "measure confirmed booking D7"
  permitted_use_reference: "approved-purpose-record"
scope:
  population: "eligible booking users"
  grain: "one row per booking state event"
  coverage: "documented markets and dates"
schema:
  version: "v1"
  dictionary_reference: "booking-dictionary-v1"
refresh:
  cadence: "daily"
  event_time_field: "event_time"
  ingestion_time_field: "ingested_at"
quality:
  status: "REVIEW_REQUIRED"
  known_issues:
    - "late status updates"
access:
  classification: "RESTRICTED"
  approved_roles:
    - "authorized-analyst"
retention:
  policy_reference: "approved-retention-policy"
  review_date: "YYYY-MM-DD"
restrictions:
  - "do not export direct identifiers"
  - "do not reuse for a new purpose without review"
~~~

## 67. Mẫu methodology card

~~~yaml
analysis_id: "AN-001"
title: "confirmed booking D7"
business_question: "Should the new confirmation flow continue?"
analysis_type: "causal_experiment"
population: "eligible assigned users"
unit_of_analysis: "canonical_user"
treatment: "new confirmation flow"
comparator: "current confirmation flow"
outcome:
  metric_id: "confirmed_user_rate_d7"
  version: "v1"
  numerator: "users with at least one confirmed booking"
  denominator: "eligible assigned users with mature D7"
  time_origin: "assigned_at"
  window: "7x24h"
estimand: "ITT risk difference, treatment minus control"
estimator: "difference in two proportions"
uncertainty:
  method: "pre-specified confidence interval method"
  level: 0.95
assumptions:
  - "assignment integrity"
  - "stable outcome measurement"
  - "no material interference"
exclusions:
  - "documented test records under approved rule"
missing_data:
  rule: "pending is not counted as zero before maturity"
guardrails:
  - "support_contact_rate_d7"
  - "refund_cancel_rate_d30"
data:
  source_ids:
    - "SRC-001"
    - "SRC-002"
  snapshot_id: "approved-snapshot-id"
  as_of: "YYYY-MM-DDTHH:MM:SSZ"
analysis:
  code_revision: "commit-id"
  run_id: "run-id"
  reviewer: "assigned-reviewer"
limitations:
  - "describe unresolved risks"
~~~

## 68. Mẫu responsibility và approval record

~~~yaml
analysis_id: "AN-001"
roles:
  analyst: "person-or-team"
  data_owner: "person-or-team"
  data_steward: "person-or-team"
  method_reviewer: "person-or-team"
  privacy_contact: "approved-contact-route"
  security_contact: "approved-contact-route"
  decision_owner: "person-or-team"
approvals:
  data_use:
    status: "PENDING"
    reference: "approval-record-id"
  access:
    status: "PENDING"
    reference: "access-request-id"
  methodology:
    status: "PENDING"
    reference: "review-record-id"
  publication:
    status: "NOT_REQUESTED"
    reference: null
decision:
  status: "NOT_DECIDED"
  owner: "decision-owner"
  review_date: "YYYY-MM-DD"
  conditions: []
~~~

Không đặt email/phone riêng tư vào bản ghi nếu hệ thống directory hoặc approval workflow đã quản lý danh tính. Dùng ID tham chiếu và kênh liên hệ được phê duyệt.

## 69. Mẫu issue và decision log

~~~yaml
issue_id: "DQ-001"
analysis_id: "AN-001"
detected_at: "YYYY-MM-DDTHH:MM:SSZ"
source_id: "SRC-001"
description: "late status updates after initial snapshot"
affected_metrics:
  - "confirmed_user_rate_d7"
severity: "MEDIUM"
temporary_handling: "mark cohort provisional until watermark complete"
owner: "assigned-data-owner"
approval_reference: "approval-id-or-null"
resolution_status: "OPEN"
reanalysis_required: true

decision_id: "DEC-001"
decision_date: "YYYY-MM-DD"
decision_owner: "assigned-decision-owner"
evidence_version: "report-v1"
options:
  - "continue measurement"
  - "adjust flow"
  - "expand rollout"
decision: "CONTINUE_MEASUREMENT"
rationale: "describe evidence and limitations"
accepted_risks:
  - "state any accepted risk and authority"
conditions:
  - "complete campaign review"
review_date: "YYYY-MM-DD"
~~~

## 70. Checklist nghiệm thu hồ sơ phân tích có trách nhiệm

### Nguồn và quyền sử dụng

- [ ] Mỗi nguồn có ID, owner, steward và producer.
- [ ] Mục đích thu thập và mục đích phân tích hiện tại được ghi.
- [ ] Quyền sử dụng/phê duyệt được tham chiếu.
- [ ] Population, coverage, grain và schema được mô tả.
- [ ] Sensitivity, access, retention và restrictions được ghi.
- [ ] Nguồn bên thứ ba/public có source terms và attribution review.

### Provenance và phương pháp

- [ ] Có snapshot/as-of, watermark và schema version.
- [ ] Có query/code revision, filters, joins và transformations.
- [ ] Có metric contract, numerator, denominator, time origin và window.
- [ ] Có population, unit, estimand và estimator.
- [ ] Có assumptions, exclusions và missing-data rules.
- [ ] Có uncertainty, diagnostics, sensitivity và limitations.
- [ ] Phân biệt descriptive, predictive và causal.

### Privacy, security và fairness

- [ ] Chỉ lấy trường cần thiết.
- [ ] Identifier được loại/pseudonymize phù hợp.
- [ ] Access theo least privilege và có owner.
- [ ] Có review cell size, linkage và disclosure risk.
- [ ] Không gửi dữ liệu nhạy cảm vào AI tool chưa được phép.
- [ ] Có retention/deletion plan cho bản sao và artifacts.
- [ ] Coverage, missingness và fairness limitations được xem xét.

### Trách nhiệm và báo cáo

- [ ] Có analyst, data owner, steward, reviewer và decision owner.
- [ ] Có approval/access references.
- [ ] Có issue log, decision log và change log.
- [ ] AI-assisted artifacts được ghi và kiểm chứng khi có dùng.
- [ ] Báo cáo có data as-of, source, method, uncertainty và limitation.
- [ ] Có người nhận, mục đích chia sẻ và disclosure review.
- [ ] Có ngày review và điều kiện cập nhật.

## 71. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| **Chỉ ghi tên bảng** | Không biết owner, purpose, grain hoặc quality | Source register |
| **Warehouse có dữ liệu nên dùng được** | Bỏ qua purpose/permission | Use approval review |
| **Không ghi snapshot** | Không tái tạo được con số | Dataset ID/as-of/version |
| **Không ghi grain** | Join nhân bản và sai denominator | Grain/cardinality tests |
| **Dùng event log làm source of truth cho trạng thái cuối** | Event có thể duplicate/late | Authoritative lifecycle source |
| **Không phân biệt event và ingestion time** | Sai thứ tự/cửa sổ | Timestamp semantics |
| **Ghi “đã drop null”** | Che missingness và bias | Missingness profile/rule |
| **Coi no event là zero** | Unknown/pending bị tính sai | Tách status |
| **Chỉ báo aggregate** | Có thể che composition/fairness | Segment review có kiểm soát |
| **Xóa identifier nhưng giữ link key công khai** | Vẫn có thể tái nhận diện | Pseudonymization controls |
| **Hash identifier rồi gọi anonymous** | Có thể dò và liên kết | Threat-model assessment |
| **Chia dashboard cell nhỏ** | Disclosure qua differencing | Suppression/query controls |
| **Giữ export mãi mãi** | Bản sao ngoài kiểm soát | Retention/deletion |
| **Dùng AI tool không rõ policy** | Có thể chuyển dữ liệu ra môi trường không được phép | Approved-tool review |
| **Tin AI citation/code** | Hallucination hoặc logic sai | Source and code verification |
| **Không ghi assumptions** | Người đọc hiểu kết quả quá mức | Methodology card |
| **Không ghi uncertainty** | Point estimate bị hiểu như sự thật chắc chắn | CI/interval/limitations |
| **Không ghi người quyết định** | Không rõ ai chịu trách nhiệm hành động | RACI/decision log |
| **Sửa metric sau khi xem kết quả** | Cherry-picking | Version/change log |
| **Không cập nhật báo cáo sau backfill** | Kết quả cũ vẫn được dùng | Restatement/version notice |
| **Gọi “không thấy bias” là “không có bias”** | Chưa kiểm tra mọi nhóm/cơ chế | Scope và residual uncertainty |
| **Không có incident owner** | Chậm phản ứng khi lộ dữ liệu | Incident workflow |

## 72. Kết luận: hồ sơ là một phần của chất lượng phân tích

Một kết quả phân tích có trách nhiệm phải nối được:

\[
\boxed{
\text{Mục đích}
\rightarrow\text{Nguồn và quyền}
\rightarrow\text{Provenance}
\rightarrow\text{Phương pháp}
\rightarrow\text{QA và giới hạn}
\rightarrow\text{Trách nhiệm}
\rightarrow\text{Quyết định}.
}
\]

Trong ví dụ booking, effect **+1,5 pp** chỉ có ý nghĩa khi người đọc biết assignment và booking source nào tạo ra nó, metric D7 được định nghĩa thế nào, campaign calendar còn thiếu gì, guardrails ra sao, dữ liệu cá nhân nào đã bị loại và ai chịu trách nhiệm quyết định tiếp theo. Trong bài tập support, sự khác nhau giữa ticket và user, cùng nonresponse của survey, cho thấy một phép chia số học đúng vẫn có thể trả lời sai câu hỏi nếu grain và population không được ghi rõ.

**Ghi nhớ:** **Một báo cáo không chỉ cần nói con số là bao nhiêu. Nó phải cho biết con số đến từ đâu, được tạo ra bằng cách nào, dữ liệu được dùng có đúng mục đích không, giới hạn nào còn tồn tại và ai chịu trách nhiệm cho việc sử dụng kết quả.** Khi những điều đó được ghi rõ, người khác có thể kiểm tra, tái lập, phản biện và sử dụng phân tích một cách có trách nhiệm.
