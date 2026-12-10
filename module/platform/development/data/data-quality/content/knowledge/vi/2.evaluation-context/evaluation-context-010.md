# Lập danh mục vấn đề và kế hoạch đánh giá ban đầu

**Chương:** Ngữ cảnh đánh giá  
**Module:** `DATA_QUALITY`

Một nhóm phân tích phát hiện báo cáo doanh thu thấp hơn số liệu từ hệ thống thanh toán; nhóm vận hành lại nhận được cảnh báo sự kiện đơn hàng đến muộn, còn bộ phận chăm sóc khách hàng thỉnh thoảng nhìn thấy đơn hàng thiếu mã khách hàng. Nếu chỉ xử lý từng lỗi rời rạc, các nhóm khó biết vấn đề nào ảnh hưởng lớn nhất, lỗi có chung nguyên nhân hay không và lúc nào dữ liệu đủ tin cậy để sử dụng.

Bước đầu của hoạt động **Data Quality** là xây dựng **danh mục vấn đề có bằng chứng** (*data quality issue register*) và **kế hoạch đánh giá ban đầu** (*initial assessment plan*). Danh mục trả lời “đang nghi ngờ hoặc đã biết những vấn đề nào?”; kế hoạch trả lời “đánh giá cái gì, theo quy tắc nào, bằng phương pháp nào, ai chịu trách nhiệm và khi nào có kết quả?”. Hai tài liệu này nối mục tiêu nghiệp vụ với data profiling, SQL/Java, phát hiện bất thường và hoạt động kiểm soát chất lượng trong pipeline.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thu thập và phân loại vấn đề chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; phân biệt phản ánh, dấu hiệu và lỗi đã được xác nhận.
2. Lập danh mục vấn đề có mã định danh, phạm vi ảnh hưởng, bằng chứng, mức ưu tiên, chủ sở hữu và hướng xử lý.
3. Chuyển mỗi vấn đề thành giả thuyết kiểm chứng được, quy tắc, chỉ số đo lường và ngưỡng theo mục đích sử dụng.
4. Thiết kế một kế hoạch đánh giá ngắn hạn có nguồn dữ liệu, mẫu số, phương pháp, lịch thực hiện, phụ thuộc, đầu ra và tiêu chí hoàn thành.
5. Thực hành truy vấn profiling bằng SQL, diễn đạt quy tắc bản ghi bằng Java và đề xuất xử lý, theo dõi vấn đề sau lần đánh giá đầu tiên.

## 1. Đánh giá ban đầu nhằm giải quyết điều gì?

Đánh giá ban đầu là hoạt động xác lập **đường cơ sở** (*baseline*) về chất lượng của một tập dữ liệu trong một ngữ cảnh sử dụng cụ thể. Nó giúp nhóm thực hiện:

- Thống nhất **vấn đề nghiệp vụ**: ai dùng dữ liệu, ra quyết định gì, hậu quả khi dữ liệu sai là gì.
- Xác nhận **phạm vi đo**: nguồn, bảng, mức chi tiết của một dòng, khóa nghiệp vụ, cửa sổ thời gian, thời điểm chốt và ngoại lệ.
- Lập danh sách **dấu hiệu và giả thuyết lỗi**, kèm mức độ tin cậy của bằng chứng.
- Lựa chọn các **quy tắc kiểm chứng** thay vì chỉ phỏng đoán từ vài ví dụ riêng lẻ.
- Đo tỷ lệ và phân bố lỗi, tìm nhóm bị ảnh hưởng, nhận diện bất thường và đề xuất mức ưu tiên xử lý.
- Tạo điểm xuất phát để so sánh ở những lần chạy sau khi đã giữ nguyên hoặc công bố thay đổi định nghĩa đo.

Một kết quả “99% dữ liệu đạt” không tự nó xác nhận bộ dữ liệu tốt. Cần biết **99% của tập nào, kiểm tra những quy tắc nào, dữ liệu nào chưa được kiểm tra và 1% còn lại ảnh hưởng đến quyết định gì**.

### Phân biệt ba trạng thái của một phát hiện

| Trạng thái | Ví dụ | Hành động phù hợp |
| --- | --- | --- |
| **Phản ánh hoặc dấu hiệu** (*signal*) | Nhân viên báo “một số khách hàng không thấy đơn hàng”. | Ghi nhận nguồn phản ánh, thời điểm, đối tượng và ví dụ; chưa kết luận lỗi do dữ liệu. |
| **Giả thuyết cần kiểm chứng** (*hypothesis*) | “Sự kiện cập nhật bị trễ hơn 5 phút nên giao diện chưa có trạng thái mới.” | Xác định hai timestamp cần so, ngưỡng, nguồn dữ liệu và cách kiểm tra. |
| **Vấn đề đã xác nhận** (*confirmed issue*) | Trong kỳ đo, 320/20.000 sự kiện đến quá 5 phút theo cùng định nghĩa. | Xác định tác động, nguyên nhân cần điều tra, người xử lý, cảnh báo và kế hoạch cải thiện. |

Không ghi một giả thuyết thành “lỗi đã xác nhận” chỉ vì nó có vẻ hợp lý. Đồng thời, không loại bỏ dấu hiệu chưa đủ bằng chứng: ghi vào danh mục với trạng thái **cần xác minh** để tránh thất lạc.

## 2. Chuẩn bị ngữ cảnh và bằng chứng đầu vào

Trước khi lập danh mục, tổ chức một buổi rà soát ngắn với người dùng dữ liệu, chủ sở hữu nghiệp vụ, nhóm quản trị dữ liệu và nhóm vận hành pipeline. Mỗi nhóm sẽ có những nguồn bằng chứng khác nhau:

| Nguồn thông tin | Có thể phát hiện | Cần kiểm tra thêm |
| --- | --- | --- |
| Phản hồi của người dùng, phiếu hỗ trợ | Quyết định hoặc màn hình bị ảnh hưởng. | Trường hợp cụ thể có thuộc phạm vi, có lặp lại không? |
| Log pipeline, batch failure, dead-letter queue | Bản ghi bị từ chối, job thất bại, retry, độ trễ. | Có ghi đầy đủ lỗi và số dòng bị mất không? |
| Data profiling trên nguồn/bảng đích | `NULL`, phân bố bất thường, khóa trùng, giá trị ngoài miền. | Mẫu số, grain, khóa và điều kiện lọc có đúng không? |
| Đối soát với nguồn có thẩm quyền | Chênh lệch tiền, số lượng đơn, trạng thái. | Hai hệ thống có cùng thời điểm chốt và phạm vi nghiệp vụ không? |
| Quy tắc nghiệp vụ, hợp đồng dữ liệu | Trường bắt buộc, miền giá trị, SLA, quy tắc chuyển trạng thái. | Quy tắc còn hiệu lực, có ngoại lệ và chủ sở hữu phê duyệt không? |
| Chỉ số lịch sử | Tỷ lệ lỗi hoặc phân bố thay đổi đột ngột. | Có đổi schema, cách đo, lịch giao dữ liệu hoặc quy mô kinh doanh không? |

**Ví dụ xuyên suốt:** nền tảng thương mại điện tử nhận dữ liệu từ `WEB` và `POS`. Đội phân tích dùng bảng `orders_current` để lập báo cáo doanh thu mỗi ngày; hệ thống chống gian lận dùng sự kiện `order_events` gần thời gian thực. Hệ thống thanh toán lưu bản ghi trong `payment_ledger` và là nguồn đối chiếu cho **khoản tiền đã thu thực tế**, còn trạng thái đơn hàng có nguồn có thẩm quyền riêng.

Đặt giả định để tránh nhầm phép đo:

| Thuộc tính | Phạm vi ví dụ |
| --- | --- |
| Đối tượng | Một đơn hàng ở bảng snapshot `orders_current`; một sự kiện logic ở `order_events`. |
| Khóa snapshot | `(tenant_id, source_system, order_id)`, theo hợp đồng ID chỉ duy nhất trong mỗi tenant/nguồn. |
| Khóa sự kiện | `(tenant_id, source_system, event_id)`. |
| Kỳ đo snapshot | Đơn phát sinh ngày 01/11/2026 theo UTC+07, dữ liệu quan sát đến 06:00 ngày 02/11/2026. |
| Kỳ đo luồng sự kiện | Sự kiện phát sinh trong các cửa sổ 15 phút; đo độc lập với báo cáo doanh thu. |
| Bản ghi bị loại trừ | Các giao dịch thử nghiệm **nếu có danh sách định danh được phê duyệt**; vẫn ghi riêng số bản ghi loại. |
| Mục đích | Đối soát doanh thu trước giờ chốt và phát hiện giao dịch bất thường trong thời gian yêu cầu. |

**Lưu ý:** một bảng nhận dữ liệu thô có thể chứa nhiều phiên bản hoặc nhiều bản sao do retry. Nếu chưa biết bảng có grain nào, phải xác định trước khi kiểm tra tính duy nhất. Các trường hợp thiếu `created_at` hay ID không được tự động biến mất chỉ vì một câu lệnh `WHERE`.

## 3. Lập danh mục vấn đề chất lượng dữ liệu

### 3.1. Mỗi dòng danh mục cần thông tin gì?

Một danh mục hữu ích nên đủ cụ thể để người khác **tái hiện phép kiểm tra** và **quyết định việc tiếp theo**, nhưng không nên ghi dữ liệu cá nhân thô vào nội dung báo cáo chung.

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `issue_id`, ngày phát hiện | Mã ổn định để liên kết ticket, phép đo và quyết định. | `DQ-ORD-001`, `2026-11-02`. |
| Tên vấn đề, trạng thái | Phát biểu ngắn gọn và cho biết mức xác nhận. | “Sự kiện đơn hàng đến muộn”; `NEEDS_VALIDATION`. |
| Nguồn, đối tượng, phạm vi | Bảng, hệ thống, tenant, thời gian, grain. | `order_events`, luồng `WEB`, sự kiện logic, 15 phút. |
| Chiều chất lượng | Lỗi thuộc loại nào; có thể liên quan nhiều chiều. | `Timeliness`; thêm `Completeness` nếu không nhận được sự kiện. |
| Bằng chứng và giả thuyết | Truy vấn, log, cửa sổ đo, số bản ghi; tách khỏi giả định. | Độ trễ p95 tăng; nghi do retry backlog. |
| Quy tắc, chỉ số và ngưỡng đề xuất | Điều kiện đạt, mẫu số, ngưỡng được phê duyệt hay chưa. | Tỷ lệ sự kiện đến trong 5 phút; mục tiêu 99%, **đang chờ duyệt**. |
| Tác động nghiệp vụ | Quyết định, quy trình, người dùng bị ảnh hưởng. | Cảnh báo chống gian lận mất tác dụng nếu đến muộn. |
| Mức ưu tiên, độ tin cậy | Dùng để sắp xếp điều tra; không nhầm với độ nghiêm trọng của từng dòng. | P1; bằng chứng sơ bộ. |
| Chủ sở hữu, hạn và bước tiếp theo | Ai làm gì, bằng chứng cần bổ sung, khi nào đánh giá lại. | Data Engineering đối soát log trước ngày chốt. |
| Liên kết kiểm chứng | Đường dẫn truy vấn, kết quả, dashboard, mã phiên bản quy tắc. | `rule_id=TIM-ORDER-01`, `run_id=...`. |

Nên có trạng thái như `NEW → VALIDATING → CONFIRMED → IN_REMEDIATION → MONITORING → CLOSED`; có thể thêm `NOT_REPRODUCED` hoặc `ACCEPTED_RISK` nếu đã có quyết định. **Đóng vấn đề** cần lý do và bằng chứng phép đo sau khắc phục, không chỉ vì đã sửa code.

### 3.2. Danh mục mẫu cho hệ thống đơn hàng

Các vấn đề dưới đây là **giả định phục vụ học tập**; số lượng, ngưỡng và mức ưu tiên phải được xác nhận trên dữ liệu thật:

| ID | Dấu hiệu/vấn đề cần đánh giá | Chiều | Tác động và bằng chứng cần thu thập | Ưu tiên ban đầu |
| --- | --- | --- | --- | --- |
| `DQ-ORD-001` | Một số đơn không có `customer_id`. | Đầy đủ | Không gắn được đơn với khách; đếm dòng thiếu trong phạm vi, chia theo nguồn và trạng thái. | P2 |
| `DQ-ORD-002` | `currency` ngoài danh mục, tổng tiền âm ở giao dịch bán thường. | Hợp lệ | Lỗi tính tiền hoặc chuyển đổi; kiểm tra danh mục tiền tệ và loại giao dịch hoàn tiền. | P1 |
| `DQ-ORD-003` | Tổng tiền đã thu ở báo cáo lệch `payment_ledger`. | Chính xác | Có thể báo sai doanh thu; đối soát theo giao dịch và thời điểm chốt, bao gồm hoàn/thu một phần. | P1 |
| `DQ-ORD-004` | Đơn ghi `PAID` nhưng thanh toán chưa được xác nhận. | Nhất quán | Sai quyết định giao hàng; đối chiếu quy tắc trạng thái và độ trễ đồng bộ cho phép. | P1 |
| `DQ-ORD-005` | Trùng khóa đơn hàng ở snapshot. | Duy nhất | Báo cáo có thể đếm hai lần; kiểm tra đúng khóa `(tenant_id, source_system, order_id)`. | P1 |
| `DQ-ORD-006` | Sự kiện đến sau giới hạn phục vụ chống gian lận. | Kịp thời | Phát hiện bất thường chậm; đo từ thời điểm phát sinh đến lúc có sẵn để ra quyết định. | P1 |
| `DQ-ORD-007` | Số đơn nhận được ít hơn số nguồn công bố. | Đầy đủ bản ghi | Thiếu dữ liệu dù mọi dòng còn lại đều hợp lệ; cần manifest/count từ nguồn. | P1 |

Một vấn đề có thể thuộc nhiều chiều. Ví dụ `DQ-ORD-004` liên quan **nhất quán** và cũng có thể biểu hiện **kịp thời** nếu hệ thống đích cập nhật chậm. Danh mục nên ghi *chiều chính để đo* và những liên hệ khác, tránh tạo nhiều ticket độc lập cho cùng một nguyên nhân nếu chưa cần.

### 3.3. Phân biệt mức độ nghiêm trọng, ưu tiên và độ tin cậy

- **Mức độ nghiêm trọng (severity):** hậu quả nếu vấn đề xảy ra, ví dụ đơn `PAID` sai có thể kích hoạt giao hàng nhầm.
- **Ưu tiên xử lý (priority):** thứ tự công việc dựa trên tác động, số người/số dòng bị ảnh hưởng, tần suất, khả năng phát hiện và tính cấp thiết.
- **Độ tin cậy của bằng chứng (confidence):** mức chắc chắn kết luận, ví dụ một phản ánh chưa tái hiện được sẽ có độ tin cậy thấp hơn đối soát toàn bộ giao dịch.

Có thể dùng bảng chấm điểm thống nhất để **hỗ trợ thảo luận**, chẳng hạn tác động nghiệp vụ 1–5, tần suất 1–5 và mức phơi nhiễm 1–5. Điểm minh họa `risk_score = impact × frequency × exposure` giúp xếp hàng điều tra, **không** phải xác suất định lượng hay ngưỡng ngành. Các vấn đề đe dọa tính đúng đắn của giao dịch, tính an toàn vận hành hoặc quy định có thể được nâng ưu tiên theo quyết định của người chịu trách nhiệm dù tần suất thấp.

Trường hợp chưa đo đủ, có thể ghi `UNKNOWN` cho tần suất và nêu nhiệm vụ thu thập bằng chứng; không điền `0` để vô tình xếp vấn đề về cuối. Mức ưu tiên ban đầu phải được xem xét lại sau lần profiling đầu tiên.

## 4. Chuyển vấn đề thành quy tắc và chỉ số đo

Danh mục cho biết *cần điều tra gì*. Kế hoạch đánh giá phải chỉ rõ *chứng minh bằng cách nào*. Mỗi quy tắc tối thiểu cần có **đối tượng, điều kiện đạt, mẫu số, cách tính, kỳ đo, ngưỡng, người duyệt và hành động khi vi phạm**.

| ID quy tắc | Định nghĩa kiểm tra | Chỉ số dự kiến | Nguồn/căn cứ |
| --- | --- | --- | --- |
| `COM-CUST-01` | Đơn cần liên hệ khách phải có `customer_id` khác `NULL`/rỗng. | Số đơn đạt / số đơn **thuộc diện bắt buộc**. | Hợp đồng dữ liệu và yêu cầu CSKH. |
| `VAL-MONEY-01` | Tiền tệ được hỗ trợ; số tiền đúng dấu theo loại giao dịch. | Số dòng hợp lệ / số dòng được đánh giá. | Danh mục currency, quy tắc đơn bán/hoàn. |
| `ACC-PAY-01` | Số tiền đã thu sau đối soát khớp giao dịch có thẩm quyền trong sai số cho phép. | Số giao dịch khớp / số giao dịch đủ điều kiện đối soát. | `payment_ledger`, điều kiện thu/hoàn, thời điểm chốt. |
| `CON-STATUS-01` | Trạng thái đơn không mâu thuẫn trạng thái thanh toán sau độ trễ đồng bộ cho phép. | Nhóm khóa nhất quán / nhóm khóa đủ điều kiện. | Hợp đồng chuyển trạng thái, nguồn nghiệp vụ. |
| `UNI-ORDER-01` | Một dòng cho mỗi khóa nghiệp vụ trong snapshot đã chốt. | Số dòng dư do trùng / tổng số dòng snapshot thuộc phạm vi. | Định nghĩa grain và khóa snapshot. |
| `TIM-EVENT-01` | Sự kiện sẵn sàng phục vụ chống gian lận trong 5 phút kể từ thời điểm phát sinh. | Sự kiện đạt SLA / tổng sự kiện logic đủ điều kiện. | SLA được nghiệp vụ xác nhận. |
| `COM-DELIVERY-01` | Đối soát số sự kiện đã nhận với danh sách/tổng sự kiện nguồn công bố. | Sự kiện logic nhận được / sự kiện dự kiến. | Manifest nguồn, cùng bộ lọc và thời điểm chốt. |

**Các ngưỡng ở ví dụ là giả định.** Nếu SLA chưa được xác nhận, ghi `PROPOSED` hoặc `PENDING_APPROVAL`; không thể lấy một ngưỡng chung cho cả báo cáo doanh thu theo ngày và luồng chống gian lận.

### Quy ước mẫu số và cách đọc số liệu

Giả sử trong ngày có **20.000 đơn thuộc phạm vi**, trong đó **300 đơn thiếu `customer_id`** và **40 dòng dư sau khi phân nhóm theo khóa snapshot**. Khi đó:

```text
Tỷ lệ đầy đủ customer_id = (20.000 - 300) / 20.000 × 100% = 98,5%
Tỷ lệ dòng dư do trùng   = 40 / 20.000 × 100% = 0,2%
```

Hai chỉ số này không cho biết chính xác bao nhiêu **đơn hàng phân biệt** bị ảnh hưởng: một dòng có thể vừa thiếu khách hàng vừa nằm trong nhóm trùng. Đồng thời, nếu có đơn khách vãng lai **được phép** không có `customer_id`, phải điều chỉnh điều kiện bắt buộc và mẫu số trước khi kết luận lỗi.

Chỉ số `COM-DELIVERY-01` không thể tính đúng nếu chỉ nhìn các dòng đã nạp: cần biết tập sự kiện **đáng lẽ** nguồn phải gửi. Tương tự, độ chính xác (`accuracy`) đòi hỏi nguồn đối chiếu đáng tin cậy; kiểm tra `total_amount >= 0` chỉ là **hợp lệ**, không chứng minh số tiền là đúng.

## 5. Lập kế hoạch đánh giá ban đầu có thể thực thi

Kế hoạch không nhất thiết phải bao phủ mọi bảng và mọi quy tắc ngay từ đầu. Ưu tiên **những tập dữ liệu phục vụ quyết định quan trọng, có dấu hiệu rủi ro hoặc có nguồn đối chiếu rõ ràng**. Nên chia thành một vòng đánh giá ngắn có kết quả quan sát được và một danh sách việc cần mở rộng.

### 5.1. Các thành phần bắt buộc của kế hoạch

| Thành phần | Câu hỏi phải trả lời | Ví dụ đầu ra |
| --- | --- | --- |
| **Mục tiêu và quyết định** | Kết quả đánh giá dùng để cho phép xuất bản, cảnh báo hay ưu tiên sửa lỗi? | Đánh giá mức tin cậy của báo cáo doanh thu ngày. |
| **Tập dữ liệu và phạm vi** | Bảng, nguồn, tenant, cửa sổ thời gian, grain, khóa, as-of, ngoại lệ? | `orders_current`, ngày 01/11, UTC+07, khóa ba cột. |
| **Các vấn đề/quy tắc ưu tiên** | Những `issue_id` nào, ánh xạ sang `rule_id` nào? | `DQ-ORD-003/005/007` với ba phép đối soát. |
| **Mẫu số và đo lường** | Đếm dòng hay sự kiện logic? Đơn vị, ngưỡng, phép tính, nhóm phân tích? | `matched_payments / eligible_payments`. |
| **Nguồn bằng chứng** | Có được log, schema, danh mục giá trị, manifest, quyền đọc nguồn đối soát? | Read-only SQL, bảng `payment_ledger`, log pipeline. |
| **Trách nhiệm** | Ai sở hữu dữ liệu, quy tắc, pipeline, phê duyệt ngưỡng và xử lý lỗi? | Data Owner, Data Engineer, Analyst, người duyệt nghiệp vụ. |
| **Lịch và phụ thuộc** | Bước nào phụ thuộc việc xác nhận grain hoặc mở quyền truy cập? | Chốt khóa trước khi tính duplicate. |
| **Phương pháp và công cụ** | Profiling toàn phần hay mẫu? SQL/Java, kiểm tra lịch sử, dashboard? | SQL cho baseline; Java cho lỗi bản ghi ngay khi tiếp nhận. |
| **Tiêu chí hoàn thành** | Cần những bằng chứng và quyết định gì để kết thúc vòng đầu? | Bộ chỉ số có mẫu số, ticket, người phụ trách và quyết định tiếp theo. |

### 5.2. Kế hoạch minh họa cho vòng đầu 10 ngày làm việc

Thời lượng dưới đây **chỉ là kế hoạch mẫu**, thay đổi theo khối lượng dữ liệu, quyền truy cập và độ phức tạp nguồn:

| Giai đoạn | Hoạt động và trách nhiệm chính | Đầu ra cần bàn giao |
| --- | --- | --- |
| **Ngày 1–2: Chốt ngữ cảnh** | Data Owner + Analyst xác nhận mục đích, scope, grain, khóa, thời điểm chốt và tác động nghiệp vụ. | Evaluation brief, data contract/giả định, danh sách nguồn và người duyệt. |
| **Ngày 3–4: Khảo sát và profiling** | Data Engineer + Analyst kiểm tra schema, tỷ lệ NULL, phân bố, trùng khóa, timestamp, số lượng theo nguồn. | Baseline có truy vấn, mẫu số, kết quả theo ngày/nguồn và bằng chứng bất thường. |
| **Ngày 5–6: Kiểm chứng rủi ro cao** | Data Owner + kỹ sư nguồn đối soát giao dịch, trạng thái và manifest; cập nhật trạng thái issue. | Danh mục đã phân biệt lỗi xác nhận/giả thuyết, quy tắc có ngưỡng hoặc cờ chờ duyệt. |
| **Ngày 7–8: Tìm nguyên nhân và đề xuất kiểm soát** | Kỹ sư pipeline phân tích retry, mapping, chuyển đổi dữ liệu; thiết kế cảnh báo, vùng cách ly. | Kế hoạch khắc phục và cơ chế nhận dạng bản ghi lỗi. |
| **Ngày 9–10: Đánh giá và chốt quyết định** | Chủ sở hữu nghiệp vụ xem kết quả, chấp nhận/không chấp nhận rủi ro, xác nhận ưu tiên. | Báo cáo vòng đầu, danh mục có owner/ETA, baseline lưu phiên bản, backlog lần đánh giá tiếp theo. |

Những công việc có thể tiến hành song song nếu không phụ thuộc kết quả của nhau. Tuy nhiên, phép đo trùng khóa phải **chờ xác nhận grain và business key**; phép đo accuracy phải **chờ thống nhất hệ thống nguồn có thẩm quyền và quy tắc đối soát**.

### 5.3. Tiêu chí hoàn thành vòng đầu

Một vòng đánh giá có thể coi là hoàn tất về mặt kỹ thuật khi:

1. Có phiên bản đã xác nhận của **scope, grain, key, cửa sổ thời gian, as-of và mục đích sử dụng**.
2. Mọi chỉ số được báo cáo kèm **rule_id, mẫu số, số đạt/lỗi, kỳ đo, nguồn dữ liệu, truy vấn hoặc chương trình và ngưỡng/trạng thái phê duyệt**.
3. Những vấn đề ưu tiên có **bằng chứng tái hiện**, mức tác động, người chịu trách nhiệm và bước tiếp theo; mục chưa đủ bằng chứng được ghi rõ.
4. Có quyết định với mỗi tập dữ liệu quan trọng: **tiếp tục sử dụng, tiếp tục kèm cảnh báo, hạn chế một phần hoặc dừng xuất bản**, theo quyền của nghiệp vụ.
5. Có cách giám sát sự tái phát và so sánh baseline với kỳ sau **theo cùng một định nghĩa**.

Hoàn tất đánh giá **không đồng nghĩa tất cả lỗi đã được sửa**. Đó là điểm khởi đầu có số liệu và cơ chế theo dõi để thực hiện cải thiện.

## 6. Thực hành SQL để tạo bằng chứng ban đầu

Giả sử dùng PostgreSQL, bảng `orders_current` chứa các trường:

```text
tenant_id TEXT
source_system TEXT
order_id TEXT
customer_id TEXT
total_amount NUMERIC(14,2)
currency TEXT
order_status TEXT
created_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
```

**Giả định** mỗi dòng **đáng lẽ** biểu diễn một đơn hàng ở snapshot đã chốt, và quy ước `total_amount >= 0` áp dụng cho **đơn bán thông thường**; nếu có đơn hoàn tiền phải tách phạm vi hoặc dùng quy tắc phù hợp. Truy vấn dưới đây dùng cửa sổ thời gian minh họa và coi dữ liệu nạp trước thời điểm chốt là tập quan sát được.

### 6.1. Profiling các lỗi có thể đo từ một bảng

```sql
WITH scoped AS (
    SELECT *
    FROM orders_current
    WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows,
        COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR source_system IS NULL OR BTRIM(source_system) = ''
               OR order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_business_key_rows,
        COUNT(*) FILTER (
            WHERE total_amount IS NULL OR total_amount < 0
               OR currency IS NULL OR currency NOT IN ('VND', 'USD')
        ) AS invalid_money_rows,
        COUNT(*) FILTER (
            WHERE ingested_at < created_at
               OR ingested_at > created_at + INTERVAL '5 minutes'
        ) AS outside_five_minutes_rows
    FROM scoped
), duplicate_groups AS (
    SELECT COALESCE(SUM(row_count - 1), 0) AS extra_duplicate_rows
    FROM (
        SELECT COUNT(*) AS row_count
        FROM scoped
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
          AND order_id IS NOT NULL AND BTRIM(order_id) <> ''
        GROUP BY tenant_id, source_system, order_id
        HAVING COUNT(*) > 1
    ) duplicated_keys
)
SELECT
    c.total_rows,
    c.missing_customer_rows,
    c.missing_business_key_rows,
    c.invalid_money_rows,
    c.outside_five_minutes_rows,
    d.extra_duplicate_rows,
    ROUND(100.0 * (c.total_rows - c.missing_customer_rows)
          / NULLIF(c.total_rows, 0), 2) AS customer_completeness_pct,
    ROUND(100.0 * d.extra_duplicate_rows
          / NULLIF(c.total_rows, 0), 2) AS duplicate_extra_row_pct
FROM counts c
CROSS JOIN duplicate_groups d;
```

Đọc kết quả theo đúng bản chất phép đo:

- `missing_customer_rows` là **dấu hiệu thiếu thuộc tính**, phải xem nhóm đơn nào thực sự bắt buộc có `customer_id`.
- `invalid_money_rows` đo **tập quy tắc hợp lệ đã chọn**, không đo số tiền chính xác so với nguồn thanh toán.
- `extra_duplicate_rows` đếm dòng dư theo **khóa snapshot đã giả định**; không tự áp dụng truy vấn tương tự cho bảng sự kiện hoặc bảng lịch sử phiên bản.
- `outside_five_minutes_rows` đo độ trễ nạp của bảng snapshot theo ngưỡng ví dụ, **không thay thế** SLA của sự kiện chống gian lận nếu điểm đến và thời gian sẵn sàng khác nhau.
- Kết quả phần trăm `NULL` khi `total_rows = 0` nghĩa là **không đủ dữ liệu để tính**, không phải tỷ lệ đạt 100%.

**Bẫy về phạm vi:** `created_at IS NULL` hoặc `ingested_at IS NULL` sẽ bị loại bởi điều kiện thời gian. Cần một truy vấn **riêng ở bảng tiếp nhận chưa lọc** để đếm các trường thời gian thiếu, timestamp sai và bản ghi chưa đến hạn chốt. Kết quả chỉ phản ánh các dòng đã quan sát; nếu nghi thất lạc dữ liệu, phải đối soát với hệ thống nguồn hoặc manifest.

### 6.2. Phân nhóm để tránh chỉ số tổng thể che khuất bất thường

```sql
SELECT
    source_system,
    DATE(created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') AS order_day,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) AS missing_customer_rows,
    ROUND(100.0 * COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) / NULLIF(COUNT(*), 0), 2) AS missing_customer_pct
FROM orders_current
WHERE created_at >= TIMESTAMPTZ '2026-10-25 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
GROUP BY source_system,
         DATE(created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY order_day, source_system;
```

Tỷ lệ thiếu `customer_id` có thể ổn định ở mức thấp trong nhiều ngày rồi tăng rõ rệt ở riêng nguồn `POS`. Đó là dấu hiệu cần tạo hoặc cập nhật một issue và kiểm tra thay đổi ứng dụng, schema, mapping hoặc batch. **Bất thường thống kê không tự chứng minh lỗi dữ liệu**: doanh nghiệp có thể vừa mở một loại giao dịch cho khách vãng lai. Kết hợp dữ liệu định lượng với thay đổi nghiệp vụ và đối chiếu nguồn trước khi gắn nhãn nguyên nhân.

Truy vấn này minh họa phân nhóm theo ngày sự kiện; khi triển khai thật cần bổ sung cùng một `as_of`, quy ước dữ liệu đến muộn và bộ lọc tenant/nguồn nếu muốn so sánh các kỳ. Tỷ lệ bị lệch nếu các ngày có mức độ hoàn tất nạp khác nhau.

## 7. Minh họa kiểm tra quy tắc bản ghi bằng Java

Ở tầng tiếp nhận, Java có thể gắn **mã quy tắc và bằng chứng** cho từng bản ghi để cung cấp đầu vào cho issue register và dashboard. Ví dụ dùng Java 17+:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record OrderRow(String tenantId, String sourceSystem, String orderId,
                String customerId, BigDecimal totalAmount,
                Instant createdAt, Instant ingestedAt) {}

record Violation(String ruleId, String reason) {}

class OrderQualityCheck {
    static List<Violation> check(OrderRow row) {
        List<Violation> violations = new ArrayList<>();

        if (row.orderId() == null || row.orderId().isBlank()) {
            violations.add(new Violation(
                    "COM-ORDER-ID-01", "Missing order_id"));
        }
        if (row.totalAmount() == null || row.totalAmount().signum() < 0) {
            violations.add(new Violation(
                    "VAL-MONEY-01", "Invalid amount for a sale"));
        }
        if (row.createdAt() == null || row.ingestedAt() == null) {
            violations.add(new Violation(
                    "TIM-ORDER-INGEST-01", "Missing order or ingestion time"));
        } else {
            Duration lag = Duration.between(row.createdAt(), row.ingestedAt());
            if (lag.isNegative() || lag.compareTo(Duration.ofMinutes(5)) > 0) {
                violations.add(new Violation(
                        "TIM-ORDER-INGEST-01", "Outside 5-minute example SLA"));
            }
        }
        return violations;
    }
}
```

Ví dụ tập trung vào **cách biểu diễn vi phạm ở mức bản ghi**. Mã `TIM-ORDER-INGEST-01` mô tả độ trễ nạp của đơn hàng trong ví dụ, khác `TIM-EVENT-01` dùng cho sự kiện chống gian lận ở phần lập kế hoạch. Trong hệ thống thực phải mở rộng để kiểm tra đầy đủ các trường khóa, điều kiện `customer_id` bắt buộc theo loại đơn, currency và loại giao dịch. **Uniqueness** phải kiểm trên nhiều dòng theo business key; **accuracy** cần đối soát nguồn có thẩm quyền; **consistency** có thể cần kiểm tra liên hệ giữa các bảng. Không kết luận đạt toàn bộ sáu chiều từ hàm `check()` này.

Nên lưu kết quả kiểm tra theo cấu trúc như `run_id`, `rule_id`, phiên bản quy tắc, khóa tham chiếu an toàn, thời gian, mã lỗi, nguồn, trạng thái cách ly và đường dẫn bằng chứng. Nếu việc dùng mã khóa trong log có rủi ro tiết lộ thông tin, áp dụng cơ chế che/mã hóa theo chính sách nội bộ.

## 8. Tổng hợp kết quả, quản lý lỗi và giám sát tiếp diễn

Kết quả vòng đánh giá nên xuất thành **hai loại hiện vật liên kết**:

1. **Bảng chỉ số theo lần chạy:** một dòng trên mỗi `(run_id, rule_id, phạm vi, cửa sổ thời gian)` với tổng quan sát, tổng đạt, tổng lỗi, tỷ lệ, ngưỡng, kết luận, phiên bản logic và thời điểm chốt.
2. **Danh mục vấn đề:** một dòng trên mỗi vấn đề theo nghiệp vụ, liên kết nhiều lần đo, nhiều mẫu lỗi và các quyết định xử lý. Một quy tắc có thể tạo nhiều vấn đề ở các nguồn khác nhau; một vấn đề cũng có thể được chứng minh bằng nhiều quy tắc.

Sơ đồ luồng triển khai:

```mermaid
flowchart LR
    A[Phản ánh / log / tín hiệu bất thường] --> B[Đăng ký dấu hiệu và giả thuyết]
    B --> C[Chốt phạm vi, grain, khóa và quy tắc]
    C --> D[Profiling và đối soát SQL / Java]
    D --> E{Bằng chứng đủ xác nhận?}
    E -->|Chưa| F[Bổ sung dữ liệu, điều tra nguồn]
    F --> D
    E -->|Có| G[Định lượng tác động, ưu tiên]
    G --> H[Xử lý lỗi / cách ly / sửa nguồn / nạp lại]
    H --> I[Đo lại, giám sát và quyết định đóng issue]
```

### Xử lý bản ghi lỗi và nguyên nhân gốc

- **Không xóa im lặng:** ghi mã quy tắc, nguồn và tham chiếu bản ghi lỗi để có thể tái hiện vấn đề. Với lỗi trọng yếu, cách ly hoặc chặn xuất bản theo quyết định của chủ sở hữu nghiệp vụ.
- **Sửa ở nơi sinh ra lỗi khi có thể:** lỗi định dạng do mapping, thiếu sự kiện do retry, xung đột trạng thái do đồng bộ đều cần tìm nguyên nhân thay vì sửa tùy tiện bản ghi ở bảng đích.
- **Nạp lại có kiểm soát:** đảm bảo idempotency theo khóa sự kiện và kiểm tra duy nhất theo business key, tránh nhân đôi dữ liệu sau backfill.
- **Đo hiệu quả sửa lỗi:** so sánh trước và sau với cùng phạm vi hoặc công bố thay đổi mẫu số; chỉ đóng issue khi quy tắc đạt theo tiêu chí được duyệt và có theo dõi tái phát.

### Dấu hiệu nên giám sát sau vòng đầu

Theo dõi tỷ lệ thiếu thuộc tính, tỷ lệ khóa trùng, bản ghi không khớp đối soát, độ trễ p95/p99, số bản ghi cách ly, số lần retry, số dòng nhận so với manifest nguồn, và xu hướng theo nguồn/tenant. Cảnh báo có thể dựa vào **ngưỡng tuyệt đối được phê duyệt** kết hợp **biến động bất thường so với baseline**; thay đổi lưu lượng hoặc mùa vụ cần được xem xét khi diễn giải.

Một KPI được cải thiện trong khi lượng dữ liệu được kiểm tra giảm mạnh có thể là tín hiệu lỗi ở pipeline hoặc điều kiện lọc. Vì thế dashboard nên hiển thị **mẫu số, tỷ lệ và số dòng lỗi**, không chỉ một điểm số tổng hợp.

## 9. Bài tập tình huống

Một nhóm bắt đầu đánh giá chất lượng `orders_current` cho báo cáo doanh thu. Trong kỳ chốt có **12.000 dòng snapshot** thuộc phạm vi, profiling phát hiện:

- **180 dòng** thiếu `customer_id`, nhưng **40 dòng** thuộc loại đơn khách vãng lai được phép không có mã khách.
- **36 dòng dư** sau khi phân nhóm theo business key đã được xác nhận.
- **72 dòng** có `total_amount < 0`; chưa biết đó là lỗi hay giao dịch hoàn tiền được trộn vào tập dữ liệu.
- Hệ thống nguồn công bố **11.950 đơn logic phải có**, còn bảng đích có **11.940 khóa đơn hợp lệ phân biệt**; chưa đối chiếu cụ thể danh sách ID, và phạm vi/thời điểm chốt cần xác nhận có khớp nhau không.

**Câu hỏi**

1. Vấn đề thiếu `customer_id` nên được ghi vào issue register thế nào? Tính tỷ lệ không đạt trên **nhóm bắt buộc có mã khách**, giả sử 40 dòng khách vãng lai là các dòng phân biệt và không có ngoại lệ khác.
2. Vì sao 72 dòng có `total_amount < 0` chỉ là **dấu hiệu** cần phân loại, chưa thể kết luận 72 lỗi?
3. Có thể lấy `11.950 - 11.940 = 10` để khẳng định đã mất chính xác 10 đơn không? Cần thông tin gì?
4. Chọn hai vấn đề cần đánh giá sớm và viết một dòng kế hoạch cho mỗi vấn đề: **quy tắc, nguồn, người phụ trách, đầu ra, điều kiện kết luận**.
5. Nếu sau sửa lỗi, tỷ lệ trùng bằng 0% nhưng tổng số dòng snapshot giảm còn 5.000, nhóm cần kiểm tra điều gì trước khi đóng vấn đề?

**Gợi ý trả lời**

1. Đăng ký `DQ-ORD-001` với trạng thái `VALIDATING`, ghi rõ phạm vi đơn cần mã khách. Mẫu số đủ điều kiện là `12.000 - 40 = 11.960` dòng; số thiếu trong nhóm bắt buộc là `180 - 40 = 140`, nên **tỷ lệ không đạt = 140 / 11.960 × 100% ≈ 1,17%**. Nếu 40 dòng khách vãng lai có `customer_id` đầy đủ hoặc trùng nhóm khác, phải đếm lại theo quy tắc thật.
2. Số tiền âm có thể là hoàn tiền hoặc được nguồn biểu diễn có chủ đích; phải xác định `transaction_type`, hợp đồng số tiền và mẫu đối chiếu trước khi phân loại lỗi validity/accuracy.
3. **Không.** Khác biệt số lượng không bảo đảm hai tập có cùng ID, cùng thời điểm chốt và cùng phạm vi; có thể vừa thiếu vừa thừa. Cần đối soát **danh sách khóa** hoặc manifest nguồn, kiểm tra định nghĩa “đơn logic”, trạng thái và dữ liệu đến muộn.
4. Ví dụ: `UNI-ORDER-01` do Data Engineer kiểm tra trùng khóa snapshot và bàn giao nhóm khóa vi phạm; `ACC-PAY-01` do Analyst và chủ sở hữu thanh toán đối soát giao dịch trong cùng thời điểm chốt, bàn giao danh sách giao dịch lệch và quy tắc loại trừ. Mỗi ngưỡng/điều kiện khớp phải được nghiệp vụ phê duyệt.
5. Kiểm tra **mẫu số, phạm vi, ngày chốt, điều kiện lọc, dữ liệu bị cách ly, sự kiện chưa nạp và số lượng nguồn công bố**. Tỷ lệ trùng 0% không có nghĩa pipeline đáng tin cậy nếu phần lớn dữ liệu đã bị bỏ sót.

## Ghi nhớ

- **Issue register** biến tín hiệu phân tán thành danh mục có bằng chứng, tác động, chủ sở hữu, ưu tiên và trạng thái. **Initial assessment plan** định nghĩa cách xác minh những vấn đề đó.
- Khởi đầu bằng **mục đích sử dụng**, rồi mới chốt **phạm vi, grain, business key, thời điểm chốt** và quy tắc đo phù hợp.
- Sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** cần các phép kiểm tra khác nhau; một số chiều cần đối soát nguồn, không thể chỉ kiểm tra định dạng.
- Giữ riêng **dấu hiệu, giả thuyết và vấn đề đã xác nhận**; không điền số hoặc ngưỡng giả định như thể đã được phê duyệt.
- Kết quả đánh giá có giá trị khi có **mẫu số, bằng chứng tái lập, người chịu trách nhiệm, quyết định xử lý và cơ chế giám sát**, tạo nền tảng cho SQL/Java profiling, xử lý bản ghi lỗi và kiểm soát chất lượng pipeline.
