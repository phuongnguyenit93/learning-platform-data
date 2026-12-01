# Phát hiện vấn đề về tính đúng đắn và độ mới dữ liệu

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Trọng tâm:** Nhận biết dữ liệu **sai, thiếu, không nhất quán hoặc quá hạn** ngay cả khi API trả HTTP 200, job báo `SUCCESS` và CPU/RAM bình thường; kết nối bằng chứng này với triage, phân cấp tác động, Incident Command, khôi phục và postmortem không đổ lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **correctness (tính đúng đắn)**, **freshness (độ mới)**, **completeness (tính đầy đủ)**, **consistency (tính nhất quán)** và **timeliness (đúng hạn)** trong các hệ thống dữ liệu và dịch vụ ứng dụng.
2. Xây dựng chỉ số chất lượng dữ liệu gắn với **hành trình người dùng**, thay vì chỉ kiểm tra tiến trình còn sống, API trả 2xx hoặc job kết thúc không lỗi.
3. Thiết kế các phép kiểm tra **bất biến nghiệp vụ**, đối soát nguồn–đích, watermark, độ trễ cập nhật, bản ghi bị thiếu/trùng và dữ liệu đến muộn.
4. Đặt ngưỡng cảnh báo theo mục tiêu chất lượng dịch vụ (SLI/SLO), theo từng vùng, partition hoặc nhóm khách hàng quan trọng; xử lý được trường hợp ít lưu lượng và **không có dữ liệu đo**.
5. Triage bằng metrics, logs, traces, synthetic kiểm tra nội dung và bằng chứng từ hỗ trợ/đối tác; tổ chức giảm thiểu dữ liệu lỗi an toàn, hạn chế tác động lan rộng.
6. Xác nhận hồi phục bằng kết quả nghiệp vụ và đối soát, rồi chuyển nguyên nhân hệ thống và khoảng mù phát hiện thành cải tiến runbook, kiểm thử và diễn tập.

## 2. Dịch vụ “xanh” nhưng dữ liệu người dùng nhận được đã sai

Giả sử một hệ thống báo cáo doanh thu có dashboard API trả 200 trong 120 ms, cơ sở dữ liệu trả lời bình thường và bộ lịch chạy ghi nhận job `SUCCESS`. Tuy nhiên, sau khi một consumer bỏ qua thông điệp cập nhật, doanh thu của một chi nhánh thiếu 15% giao dịch trong 40 phút. Tất cả tín hiệu kỹ thuật thông thường vẫn xanh; đối với người ra quyết định, báo cáo không đáng tin.

Tình huống tương tự xảy ra khi:

- Giá sản phẩm trên trang vẫn cập nhật nhanh nhưng **sai đơn vị tiền tệ** sau thay đổi quy tắc chuyển đổi.
- Hệ thống quyền truy cập hiển thị dữ liệu của tenant không đúng: **sai tính đúng đắn và có thể là sự cố bảo mật**.
- Tìm kiếm trả kết quả đúng cú pháp nhưng **thiếu tài liệu mới** do index cập nhật trễ.
- API đơn hàng trả `202 Accepted`, song một số order **không chuyển sang trạng thái hoàn tất**.
- Tính tổng trong báo cáo đúng với dữ liệu đang có nhưng **thiếu hẳn một partition**.
- Cache trả HTTP 200 rất nhanh với bản dữ liệu **đã lỗi thời**.

Đây là các kiểu suy giảm âm thầm: người dùng nhận kết quả có vẻ hợp lệ, nhưng giá trị hoặc thời điểm của dữ liệu không đáp ứng hợp đồng dịch vụ.

**Câu hỏi phát hiện cần chuyển từ “hệ thống có trả lời không?” sang “người dùng có nhận được dữ liệu đúng, đủ và kịp thời không?”** Metrics hạ tầng vẫn hữu ích để tìm nguyên nhân, nhưng không thay thế phép đo chất lượng ở đầu ra.

## 3. Phân biệt các khía cạnh chất lượng dữ liệu

| Khía cạnh | Câu hỏi kiểm tra | Ví dụ lỗi | Phép đo khả thi |
| --- | --- | --- | --- |
| **Correctness / accuracy** | Giá trị có phản ánh sự thật theo quy tắc nghiệp vụ không? | Tổng tiền sai, trạng thái thanh toán không đúng | Tỷ lệ bản ghi qua kiểm tra bất biến và đối soát với nguồn có thẩm quyền |
| **Freshness** | Dữ liệu có được cập nhật đủ gần với thay đổi mới nhất đáng lẽ phải xuất hiện không? | Báo cáo hiện dữ liệu của 50 phút trước | Tuổi snapshot, độ trễ giữa dữ liệu nguồn đủ điều kiện và dữ liệu đã xuất bản |
| **Completeness** | Có đầy đủ tập bản ghi, trường và partition mong đợi không? | Thiếu 200 order của một vùng | Tỷ lệ bản ghi/batch đã tới và có mặt ở đích, kiểm tra khóa/sequence/watermark |
| **Consistency** | Các bản sao hoặc góc nhìn có đồng thuận theo hợp đồng nhất quán không? | API order là `completed`, báo cáo là `pending` | Mức chênh giữa các read model sau khoảng đồng bộ cho phép |
| **Uniqueness / idempotency** | Một nghiệp vụ được tính đúng số lần không? | Retry gây hai dòng thanh toán | Số khóa nghiệp vụ trùng, số side effect lặp, kết quả đối soát |
| **Timeliness** | Công việc có tạo kết quả trước hạn nghiệp vụ không? | Báo cáo cuối ngày đến sau thời hạn quyết toán | Tỷ lệ batch/journey hoàn tất trước deadline |
| **Validity** | Dữ liệu có tuân thủ schema và miền giá trị không? | Số lượng hàng âm, timestamp không hợp lệ | Tỷ lệ bản ghi qua kiểm tra schema/range/constraint |

**Freshness không bảo đảm correctness:** một báo cáo vừa cập nhật vẫn có thể sai. **Correctness không bảo đảm freshness:** bản dữ liệu của hôm qua có thể đúng với hôm qua nhưng vô dụng cho quyết định hôm nay. **Completeness không tự chứng minh correctness:** đủ 1.000 dòng nhưng tổng tiền sai vẫn là sự cố.

Các thuộc tính không thay thế nhau; mỗi dịch vụ nên ưu tiên loại lỗi mà người dùng thực sự chịu hậu quả, rồi chọn SLI và ngưỡng tương ứng.

### 3.1. Eventual consistency không đồng nghĩa lỗi

Nhiều hệ phân tán cho phép bản sao, search index hoặc data warehouse cập nhật chậm hơn nguồn. Trạng thái khác nhau **trong một khoảng trễ được chấp nhận** có thể là hành vi thiết kế bình thường. Chỉ coi đó là suy giảm nếu:

- Độ trễ vượt mục tiêu người dùng cần hoặc cam kết vận hành.
- Kết quả sai đến mức vi phạm bất biến không được phép, ví dụ hai lần trừ tiền hoặc đọc chéo tenant.
- Hệ thống tuyên bố dữ liệu đã hoàn tất nhưng thực tế không đủ.
- Sự chậm trễ làm một hành trình thiết yếu không thể hoàn thành trước deadline.

Vì vậy, quy tắc kiểm tra phải biết **mô hình nhất quán và thời hạn** của hệ thống, không cảnh báo mọi thời điểm nguồn và đích chưa bằng nhau.

## 4. Xác định hợp đồng dữ liệu từ hành trình người dùng

Bước đầu không phải chọn công cụ giám sát, mà là mô tả **điều kiện kết quả chấp nhận được**.

| Hành trình | Dữ liệu nào phải đúng? | Dữ liệu phải mới đến mức nào? | Chủ thể xác nhận |
| --- | --- | --- | --- |
| Thanh toán | Số tiền, đơn vị tiền tệ, số lần thu, trạng thái cuối | Kết quả hiển thị trong thời hạn giao dịch | Hệ thống giao dịch và đối soát với nhà cung cấp thanh toán |
| Quản lý tồn kho | Số lượng còn có thể bán, trạng thái giữ hàng | Đủ mới để tránh bán vượt tồn | Kho giao dịch/ledger tồn kho có thẩm quyền |
| Báo cáo quản trị | Tập giao dịch, tổng tiền, ngày ghi nhận, đơn vị tính | Ví dụ cập nhật trong 10 phút | Hệ thống nguồn và bảng đối soát |
| Tìm kiếm | Nội dung hợp lệ, đúng quyền xem, không thiếu các bản ghi đã được xuất bản | Ví dụ tài liệu mới tìm được trong 5 phút | Nguồn tài liệu và kiểm tra search index |
| Danh tính và quyền | Quyền truy cập đúng theo trạng thái hiện hành | Thu hồi quyền có hiệu lực trong thời hạn yêu cầu | Hệ thống danh tính và chính sách quyền |

Những mốc thời gian trong bảng chỉ là **ví dụ học tập**. Hợp đồng thực tế phải thống nhất với product owner, data owner, kỹ thuật và các bên chịu rủi ro nghiệp vụ.

Một đặc tả chất lượng dữ liệu tối thiểu cần ghi:

1. **Đơn vị quan sát:** một order, bản ghi, sự kiện, batch hay snapshot.
2. **Nguồn có thẩm quyền:** bảng giao dịch, ledger, đối tác, raw event log hay hệ thống ghi nhận gốc.
3. **Điều kiện chấp nhận:** khóa và trạng thái nào phải khớp, sai số được phép, quy tắc ngoại lệ.
4. **Giới hạn thời gian:** dữ liệu đến hạn lúc nào, khoảng đồng bộ và độ trễ event time có thể chấp nhận.
5. **Phạm vi:** vùng, partition, tenant group, pipeline, phiên bản hoặc nguồn đầu vào.
6. **Chủ sở hữu và phản ứng:** ai nhận cảnh báo, ai có quyền tạm dừng xuất bản hoặc phục hồi.
7. **Bằng chứng kiểm chứng:** phép đo ở đích và phép đối chiếu độc lập để xác nhận đã khắc phục.

Tránh một chỉ số “data quality = 99%” chung chung vì không cho biết 1% sai nằm ở đâu, có thể dẫn đến hậu quả gì hoặc đã được kiểm tra trên tập dữ liệu nào.

## 5. Định nghĩa SLI cho tính đúng đắn

### 5.1. SLI kiểu tỷ lệ bản ghi hợp lệ

Giả sử với tập \(N\) bản ghi **đủ điều kiện kiểm tra và đã đến hạn**, kiểm tra được \(G\) bản ghi có giá trị, trạng thái và quan hệ nghiệp vụ đúng:

\[
\mathrm{Correctness\ SLI}=\frac{G}{N}
\]

Tỷ lệ lỗi tương ứng:

\[
\mathrm{Incorrect\ ratio}=\frac{N-G}{N}
\]

**Điều kiện bắt buộc:** phải có cách xác định \(N\) không bị phụ thuộc hoàn toàn vào chính hệ thống có thể đang làm mất bản ghi. Nếu chỉ kiểm tra những dòng đã tới warehouse, một partition bị thiếu toàn bộ có thể làm tỷ lệ correctness trông 100%. Vì vậy phải có **completeness SLI** hoặc đối chiếu số sự kiện nguồn.

Ví dụ:

- Nguồn xác nhận **10.000 giao dịch** thuộc một kỳ đã kết thúc.
- Đích có **9.800 giao dịch**; trong 9.800 đó, **50** dòng sai giá trị.
- Không thể kết luận “99,49% dữ liệu đúng” chỉ bằng \(9.750/9.800\) và bỏ qua 200 dòng thiếu.
- Có thể báo cáo riêng: **completeness = 9.800/10.000 = 98%**, **correctness trên các dòng hiện hữu = 9.750/9.800 ≈ 99,49%**; đồng thời nêu rõ tổng **250 giao dịch nguồn chưa có bản ghi đích đúng** nếu 200 thiếu và 50 sai là các tập không giao nhau.

### 5.2. Bất biến nghiệp vụ (business invariants)

**Bất biến** là quy tắc phải đúng với dữ liệu hoặc các bước chuyển trạng thái, ví dụ:

- Một `payment_id` chỉ có **một kết quả thu tiền có hiệu lực**; retry không tạo charge thứ hai ngoài hành vi được phép.
- Tổng tiền order phải bằng tổng dòng hàng, phụ phí và thuế sau khi áp dụng đúng quy tắc làm tròn.
- Một order `completed` không thể có dòng hàng thuộc về tenant khác.
- Số lượng tồn khả dụng không âm nếu nghiệp vụ không cho phép bán âm.
- Bản ghi thanh toán `refunded` phải tham chiếu giao dịch có thật và được phân loại trạng thái đúng.
- Mọi bản ghi đã xuất bản phải có phiên bản schema được hệ thống hỗ trợ.
- Kết quả báo cáo ở thời điểm \(T\) phải dùng cùng một mốc chốt sổ và chính sách loại trừ.

Bất biến có thể kiểm tra ngay khi ghi, khi đọc hoặc qua job đối soát độc lập. Những quy tắc an toàn quan trọng nên được bảo vệ **gần nơi ghi dữ liệu** bằng constraint, transaction, kiểm tra quyền và idempotency; kiểm tra giám sát sau đó không thay thế biện pháp ngăn lỗi.

### 5.3. Kiểm tra schema, domain và tính nhất quán

| Kiểm tra | Ví dụ | Giới hạn |
| --- | --- | --- |
| **Schema/contract** | Trường `currency` bắt buộc, kiểu `amount_minor` nguyên | Bản ghi hợp schema vẫn có thể sai giá |
| **Range/domain** | `quantity >= 0`, trạng thái thuộc tập cho phép | Không tìm được sai giá trị nhưng vẫn nằm trong miền hợp lệ |
| **Uniqueness** | Không trùng khóa nghiệp vụ theo quy tắc nguồn | Cần hiểu update, refund và bản ghi lịch sử |
| **Referential integrity** | Mọi `order_item` tham chiếu `order` tồn tại | Hệ eventual consistency có thể chưa đồng bộ tức thì |
| **Cross-system reconciliation** | Tổng tiền/khoá giao dịch trong ledger và báo cáo trùng theo kỳ chốt | Cần thống nhất cutoff, currency, timezone, xử lý giao dịch đảo |
| **Sample audit** | Đối chiếu bộ mẫu ngẫu nhiên với nguồn thứ hai | Có thể bỏ sót lỗi hiếm; kết quả cần nêu cỡ mẫu và độ phủ |

Đối soát hai bản sao dùng **cùng logic xử lý lỗi** có thể cho kết quả “khớp” dù cả hai cùng sai. Nên chọn nguồn chứng cứ có mức **độc lập phù hợp**, ví dụ ledger giao dịch, dữ liệu gốc ký nhận hoặc đối soát bên thứ ba, và kiểm tra cả tính đúng đắn của phép đo.

## 6. Độ mới dữ liệu: phân biệt các mốc thời gian

Trong pipeline nhận sự kiện bất đồng bộ, có thể gặp nhiều timestamp:

```text
10:00:00  event_time            Thời điểm nghiệp vụ xảy ra ở nguồn
10:00:02  ingested_at           Hệ thống nhận sự kiện
10:00:10  processed_at          Worker tính toán xong
10:00:12  published_at          Bản ghi/báo cáo đã sẵn sàng ở đích
10:00:20  visible_at            Người dùng có thể thấy kết quả
10:04:00  checked_at            Bộ giám sát chạy kiểm chứng
```

Các mốc có mục đích khác nhau:

| Thước đo | Phép tính minh họa | Câu hỏi trả lời |
| --- | --- | --- |
| **Ingestion delay** | `ingested_at - event_time` | Sự kiện đến pipeline chậm bao nhiêu? |
| **Processing delay** | `processed_at - ingested_at` | Hàng đợi và xử lý mất bao lâu? |
| **Publication delay** | `published_at - processed_at` | Bao lâu mới xuất bản dữ liệu? |
| **End-to-end visibility delay** | `visible_at - event_time` | Người dùng nhìn thấy cập nhật sau bao lâu? |
| **Snapshot age** | `checked_at - snapshot_as_of` | Snapshot đang được sử dụng được chốt tại mốc bao xa? |
| **Source-to-target lag** | `source_watermark - target_watermark` | Đích theo sau tiến độ nguồn đã xác nhận bao nhiêu? |

**Cẩn trọng:** `event_time` do phía nguồn phát, có thể sai múi giờ, lệch đồng hồ, đến muộn hoặc bị sửa. Không lấy phép trừ timestamp thô làm bằng chứng tuyệt đối nếu hệ thống không có quy ước đồng hồ và semantics rõ. Với nguồn có event time sai, có thể cần kiểm tra bằng sequence, commit offset hoặc timestamp được xác nhận bởi phía server.

### 6.1. Watermark và dữ liệu đến muộn

Trong stream processing, **watermark** thể hiện ước lượng mốc event time mà hệ thống tin rằng dữ liệu đến trễ hơn mốc đó đã phần lớn được nhận, theo cấu hình xử lý sự kiện đến muộn. Watermark **không bảo đảm tuyệt đối không còn late event**. Nó giúp hệ thống xác định thời điểm có thể chốt window và cách xử lý phần dữ liệu bổ sung về sau.

Ví dụ:

- Đơn hàng phát sinh lúc 10:00 nhưng tới stream lúc 10:03.
- Báo cáo cửa sổ 10:00–10:01 dùng cấu hình cho phép đến muộn 5 phút.
- Nếu chốt quá sớm ở 10:01, báo cáo có thể thiếu dữ liệu; nếu giữ cửa sổ quá lâu, người dùng nhận báo cáo trễ.
- Hợp đồng chất lượng phải xác định **thời hạn công bố**, **cách xử lý sự kiện đến muộn**, **điều kiện sửa số liệu đã xuất bản** và **mức chấp nhận thay đổi lịch sử**.

Khi kiểm tra completeness, chỉ so sánh những cohort đã **đến hạn đối soát** theo watermark/cutoff thống nhất. Không đánh dấu sự kiện đang hợp lệ chờ xử lý là mất dữ liệu.

### 6.2. Khi nguồn không có sự kiện mới

Một cảnh báo kiểu “đã 15 phút không xuất bản bản ghi mới” có thể sai nếu nguồn hợp lệ **không phát sinh sự kiện** trong 15 phút. Phải phân biệt:

- **Dữ liệu thật sự chậm:** nguồn đã có sự kiện hoặc kỳ batch cần công bố nhưng đích chưa phản ánh.
- **Nguồn nhàn rỗi hợp lệ:** không có giao dịch mới; không thể bắt đích tạo dữ liệu giả.
- **Nguồn đang hỏng:** producer mất heartbeat, không phát event dù nghiệp vụ lẽ ra đang hoạt động.
- **Bộ đo bị hỏng:** exporter/collector ngừng gửi metric; dashboard không còn quan sát.
- **Bản snapshot có TTL nghiệp vụ:** dù nguồn nhàn rỗi, người dùng vẫn có thể cần chứng thực bản chốt/snapshot được kiểm tra định kỳ.

Muốn cảnh báo đúng, cần biết **lịch cập nhật kỳ vọng**, heartbeat độc lập, số sự kiện nguồn đã ghi nhận hoặc watermark nguồn. Một phép tính “hiện tại trừ thời điểm event cuối” không đủ cho mọi pipeline.

## 7. SLI cho độ mới, đúng hạn và đầy đủ

### 7.1. Freshness SLI dựa trên event

Nếu mỗi sự kiện nguồn hợp lệ phải xuất hiện ở đích trước hạn \(D\), định nghĩa:

\[
\mathrm{Freshness\ SLI}=
\frac{\text{số sự kiện đủ điều kiện hiển thị ở đích trong }D}
{\text{tổng số sự kiện nguồn đủ điều kiện đã đến hạn đánh giá}}
\]

Đây là SLI **theo event**. Với stream có retry, update và late event, phải gắn ID nghiệp vụ hoặc version để một sự kiện logic không được đếm hai lần. Cần lưu trạng thái cuối của từng event, đánh dấu trễ khi quá hạn, và xác định cách xử lý sửa đổi kết quả sau đó.

### 7.2. Freshness dựa trên snapshot

Với báo cáo phát hành theo batch, có thể định nghĩa:

- `expected_publish_at`: giờ dự kiến xuất bản.
- `published_at`: giờ hệ thống xác nhận bản snapshot mới đã sẵn sàng.
- `snapshot_as_of`: mốc dữ liệu nguồn đã được phản ánh và chốt.
- `checked_at`: thời điểm giám sát kiểm tra.

Một snapshot mới xuất bản lúc 10:05 nhưng chỉ chứa dữ liệu đến 09:00 thì **vừa được publish nhưng không fresh về nội dung**. Cần kiểm tra cả **giờ xuất bản** lẫn **mốc nguồn mà snapshot thực sự bao phủ**.

Ví dụ SLO theo snapshot: *“99,5% kỳ báo cáo hợp lệ được xuất bản trước 10 phút sau cutoff, với dữ liệu đầy đủ tới cutoff đã định.”* SLO này có hai điều kiện đi cùng: **đúng hạn** và **đủ nội dung**. Nếu chỉ theo dõi thành công của lệnh chạy job, một báo cáo rỗng vẫn có thể trông đạt.

### 7.3. Completeness và reconciliation SLI

Cho mỗi batch/cohort đã chốt:

\[
\mathrm{Completeness}=
\frac{\text{số sự kiện nguồn hợp lệ có mặt đúng một lần ở đích}}
{\text{số sự kiện nguồn hợp lệ đáng lẽ phải có ở đích}}
\]

Có thể bổ sung **tỷ lệ đối soát đạt** theo batch, cùng chênh lệch tổng tiền/số lượng:

\[
\Delta_{\mathrm{count}}=N_{\mathrm{source}}-N_{\mathrm{target}}
\]

\[
\Delta_{\mathrm{amount}}=
\mathrm{SUM}_{\mathrm{source}}-\mathrm{SUM}_{\mathrm{target}}
\]

Phải dùng chung cutoff, định nghĩa trạng thái, đơn vị tiền tệ và chính sách xử lý refund/cancel; hai tổng bằng nhau **không chứng minh dữ liệu đúng ở từng giao dịch** vì sai lệch có thể bù trừ. Với giao dịch rủi ro cao, cần đối chiếu theo khóa, version hoặc danh sách sai biệt có phân quyền.

## 8. Thực hành đối soát bằng SQL

Ví dụ hai bảng giả định:

- `source_orders`: dữ liệu giao dịch đã chốt từ nguồn có thẩm quyền.
- `report_orders`: bản ghi tương ứng được công bố ở read model.
- Cả hai lưu `region`, `batch_id`, `order_id`, `amount_minor_units`, `status`.

Với những batch **đã đến hạn** và có cùng mốc chốt, truy vấn PostgreSQL minh họa:

```sql
WITH src AS (
    SELECT region, batch_id,
           COUNT(*) AS n,
           SUM(amount_minor_units) AS total_amount
    FROM source_orders
    WHERE status = 'confirmed'
      AND batch_id IN ('batch-001', 'batch-002')
    GROUP BY region, batch_id
),
dst AS (
    SELECT region, batch_id,
           COUNT(*) AS n,
           SUM(amount_minor_units) AS total_amount
    FROM report_orders
    WHERE status = 'confirmed'
      AND batch_id IN ('batch-001', 'batch-002')
    GROUP BY region, batch_id
)
SELECT
    COALESCE(src.region, dst.region) AS region,
    COALESCE(src.batch_id, dst.batch_id) AS batch_id,
    COALESCE(src.n, 0) AS source_count,
    COALESCE(dst.n, 0) AS report_count,
    COALESCE(src.n, 0) - COALESCE(dst.n, 0) AS count_delta,
    COALESCE(src.total_amount, 0) AS source_total,
    COALESCE(dst.total_amount, 0) AS report_total,
    COALESCE(src.total_amount, 0)
      - COALESCE(dst.total_amount, 0) AS amount_delta
FROM src
FULL OUTER JOIN dst
    ON src.region = dst.region
   AND src.batch_id = dst.batch_id;
```

**Giới hạn của truy vấn này:**

1. Nó so sánh tổng theo batch/region, không phát hiện **mọi** lỗi từng order nếu hai sai lệch bù trừ.
2. `COUNT(*)` có thể tăng giả khi đích có duplicate; phải có bước kiểm tra **uniqueness theo `order_id`**.
3. Chỉ lọc `confirmed` theo hai bảng có thể che giao dịch có status khác nhau; cần truy vấn trạng thái bất đồng nhất ở mức khóa.
4. `batch_id` ở ví dụ là danh sách minh họa; production cần chọn từ bảng batch đã **đủ hạn đối soát**, không chọn các batch đang xử lý.
5. Nếu dữ liệu sửa sau chốt hoặc có refund, phải thống nhất phiên bản/commit boundary và quy tắc điều chỉnh.
6. Cần kiểm soát quyền truy cập và tải query trên nguồn sản xuất; với tập lớn nên dùng bảng tổng hợp theo batch và kiểm tra chi tiết có giới hạn.

Một truy vấn phát hiện order trùng ở read model:

```sql
SELECT region, batch_id, order_id, COUNT(*) AS copies
FROM report_orders
WHERE batch_id IN ('batch-001', 'batch-002')
GROUP BY region, batch_id, order_id
HAVING COUNT(*) > 1;
```

Kết quả chênh lệch nên được phát thành **metric tổng hợp** theo pipeline/region/batch type và liên kết tới báo cáo kiểm tra được phân quyền. Không đưa `order_id` hoặc thông tin khách hàng thành label metric.

## 9. Metrics và cảnh báo về độ mới dữ liệu

### 9.1. Mô hình instrumentation đề xuất

| Metric minh họa | Loại | Ý nghĩa | Nhãn hợp lý |
| --- | --- | --- | --- |
| `data_last_successful_publish_timestamp_seconds` | Gauge | Thời điểm công bố bản dữ liệu hợp lệ cuối cùng | `pipeline`, `region` |
| `data_published_source_watermark_seconds` | Gauge | Mốc dữ liệu nguồn đã phản ánh đầy đủ ở đích | `pipeline`, `region` |
| `data_source_watermark_seconds` | Gauge | Mốc nguồn đã có thể đối soát | `pipeline`, `region` |
| `data_validation_outcomes_total` | Counter | Số kiểm tra/bản ghi đạt và không đạt | `pipeline`, `region`, `result` |
| `data_reconciliation_mismatch_total` | Counter | Số mismatch đã xác minh | `pipeline`, `region`, `category` |
| `data_expected_records` và `data_observed_records` | Gauge | Quy mô nguồn–đích của batch đã chốt | `pipeline`, `region`, `batch_type` |
| `data_pipeline_heartbeat_timestamp_seconds` | Gauge | Timestamp lần heartbeat cuối của pipeline | `pipeline`, `region` |

**Tên metric chỉ là ví dụ**, cần quyết định điểm phát, thời điểm cập nhật và semantics trước khi áp dụng. Không nên đặt `batch_id` có giá trị vô hạn trên metric dài hạn; dùng job metadata và log có quyền để drill down.

### 9.2. Cảnh báo snapshot lâu chưa được cập nhật

Nếu pipeline được **thiết kế phải công bố snapshot hợp lệ ít nhất mỗi 5 phút**, có thể đo tuổi lần xuất bản cuối:

```promql
time() -
data_last_successful_publish_timestamp_seconds{
  pipeline="orders-report"
}
```

Ví dụ điều kiện cảnh báo **quá 10 phút**:

```promql
(
  time() -
  data_last_successful_publish_timestamp_seconds{
    pipeline="orders-report"
  }
) > 600
```

Cảnh báo trên đo **thời gian từ lần publish cuối**. Nó chỉ có ý nghĩa nếu snapshot dự kiến được làm mới theo lịch như trên; không chứng minh dữ liệu bên trong snapshot đã đúng và đủ.

### 9.3. Cảnh báo tiến độ nguồn nhanh hơn tiến độ đích

Khi có watermark tương ứng ở nguồn và đích, phân nhóm cùng pipeline/region:

```promql
(
  data_source_watermark_seconds{pipeline="orders-report"}
  -
  data_published_source_watermark_seconds{pipeline="orders-report"}
) > 300
```

Biểu thức này minh họa cảnh báo **độ chênh watermark trên 5 phút**, không tự đo latency từ phía người dùng. Nó cần bảo đảm hai watermark cùng định nghĩa và cùng label; giá trị âm có thể phản ánh đồng hồ sai hoặc semantics không thống nhất. Trong hệ stream, watermark có thể đứng yên lúc không có event mà vẫn bình thường.

### 9.4. Tỷ lệ dữ liệu không đạt kiểm tra

Với counter kết quả kiểm tra theo `result="good|bad"`:

```promql
sum by (pipeline, region) (
  rate(data_validation_outcomes_total{result="bad"}[15m])
)
/
sum by (pipeline, region) (
  rate(data_validation_outcomes_total[15m])
)
```

Để dùng làm SLI/cảnh báo, phải đảm bảo phép kiểm tra có **mẫu số đại diện**, mỗi đơn vị được phân loại nhất quán và không vô tình đếm cùng lỗi nhiều lần. Tỷ lệ lỗi kiểm tra chỉ trên dữ liệu **đã tới** cần kết hợp completeness từ nguồn độc lập.

### 9.5. Trạng thái mất dữ liệu đo

Nếu exporter ngừng gửi, biểu thức tuổi snapshot hoặc tỷ lệ lỗi có thể **không trả chuỗi nào**. Vì vậy phải có kiểm tra riêng:

```promql
absent_over_time(
  data_last_successful_publish_timestamp_seconds{
    pipeline="orders-report",
    region="region-c"
  }[15m]
)
```

Biểu thức minh họa trên kiểm tra **một chuỗi được kỳ vọng tồn tại**. Nếu có nhiều vùng, cần xác định danh sách vùng dự kiến; truy vấn vắng mặt trên toàn pipeline không phát hiện khi chỉ một vùng ngừng xuất metric. Bổ sung kiểm tra `up`, scrape, collector, tuổi heartbeat và synthetic từ ngoài vào.

**Không tự kết luận “không có mẫu = 0 lỗi”.** Khi telemetry mất, phải chỉ rõ khoảng mù và dùng nguồn xác minh độc lập.

## 10. Thiết kế cảnh báo theo mức tác động và rủi ro

Một lỗi tính đúng đắn có thể nghiêm trọng ngay cả khi số bản ghi ít; ngược lại, dữ liệu chậm vài giây có thể nằm trong SLO được thiết kế. Cần tách các loại tín hiệu:

| Tín hiệu | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Correctness nghiêm trọng** | Lỗi tính tiền, ghi chéo tenant, charge trùng | Escalate khẩn theo quy trình phù hợp; cô lập rủi ro, bảo toàn bằng chứng |
| **Freshness vượt SLO diện rộng** | Báo cáo đúng hạn thất bại nhiều lần ở nhiều vùng | Page/on-call khi ảnh hưởng hành trình thiết yếu; triển khai giảm thiểu |
| **Staleness cục bộ** | Một partition phục vụ nhóm nhỏ quá hạn 20 phút | Kiểm tra cohort và mức quan trọng; mở incident nếu rủi ro đáng kể |
| **Completeness giảm** | Một batch đã chốt thiếu 5% bản ghi | Khởi tạo đối soát, giới hạn công bố dữ liệu chưa đủ, xác định người dùng ảnh hưởng |
| **Suy giảm chậm** | Tỷ lệ mismatch tăng nhẹ nhưng liên tục | Ticket/điều tra có owner; đánh giá error budget và xu hướng |
| **Quá tải/lag dự báo** | Queue age tiến gần deadline dù chưa vượt SLI | Cảnh báo sớm và chuẩn bị giảm tải, không phải mọi trường hợp đều page |
| **Mất telemetry** | Metric kiểm tra/heartbeat biến mất | Xử lý độ phủ giám sát, kiểm chứng từ nguồn độc lập |

### 10.1. Liên hệ SLI/SLO và error budget

Nếu SLO đặt mục tiêu **99,9% các bản cập nhật hợp lệ xuất bản đúng hạn** trong 30 ngày, phần không đạt cho phép là 0,1%. Với tỷ lệ cập nhật sai hạn quan sát 2%:

\[
\mathrm{burn\ rate}=\frac{0.02}{0.001}=20\times
\]

Burn rate đo mức **tiêu hao ngân sách lỗi của SLO đã định nghĩa**, nhưng chỉ đáng tin nếu numerator và denominator mô tả đầy đủ bản cập nhật dự kiến, kể cả cập nhật chưa bao giờ tới đích. Có thể dùng alert theo cửa sổ ngắn–dài để tránh nhiễu. Không dùng burn rate để tự động phân cấp severity nếu đó là lỗi sai số tiền, chéo tenant hoặc mất dữ liệu khó đảo ngược: những lỗi này cần tuyến escalation riêng, có thể chỉ sau **một dấu hiệu đáng tin**.

### 10.2. Đặt ngưỡng theo lịch vận hành và thời gian kỳ vọng

Với batch chạy 00:00 UTC mỗi ngày:

- “Không xuất bản trong 10 phút” có thể tạo cảnh báo suốt ngày nếu batch chỉ chạy 24 giờ một lần.
- Cảnh báo đúng hơn là **batch được kỳ vọng hoàn thành trước 00:30 UTC** nhưng chưa có bản chốt hợp lệ.
- Với ngày nghỉ, lịch gián đoạn có chủ đích hoặc nguồn không hoạt động, cần lịch vận hành/chính sách đặc biệt được công bố.
- Một bản publish đúng giờ nhưng không đạt checksum/completeness **không được tính là thành công**.

Đừng thiết kế threshold dựa trên một timestamp mà không hiểu lịch công bố và điều kiện dữ liệu nguồn.

## 11. Kết hợp metrics, logs, traces và kiểm thử từ góc nhìn người dùng

### 11.1. Bốn nguồn bổ sung cho nhau

| Nguồn | Trả lời gì? | Ví dụ dùng khi phát hiện dữ liệu sai/cũ |
| --- | --- | --- |
| **Metrics/SLI** | Mức độ, phạm vi, xu hướng, ngưỡng tác động | Freshness theo region, số batch mismatch, tỷ lệ valid/invalid |
| **Logs có cấu trúc** | Sự kiện và lý do xử lý | `schema_validation_failed`, `late_event_dropped`, `checkpoint_committed` |
| **Distributed traces** | Đường đi và thời gian của thao tác | API → queue → transformer → storage → materialized view; có chỗ chậm hoặc thiếu không? |
| **Synthetic / canary đọc kết quả** | Người dùng có thấy dữ liệu đúng và đủ mới từ ngoài vào không? | Tạo sự kiện thử an toàn, đợi tới hạn, đọc API và xác nhận giá trị/snapshot version |
| **Domain reconciliation** | Sự thật nghiệp vụ khớp không? | Đối soát các khóa giao dịch, bản ghi bị thiếu/trùng và tổng tiền |

Phép thử synthetic chỉ kiểm tra `GET /health` hoặc HTTP 200 **không xác minh chất lượng nội dung**. Một kiểm thử tốt cần có fixture được kiểm soát, so sánh giá trị, phiên bản và thời hạn cập nhật; không ghi giao dịch thật gây side effect trái ý muốn.

### 11.2. Tương quan xuyên pipeline

```mermaid
flowchart LR
  A[Nguồn có thẩm quyền] --> B[Event / CDC]
  B --> C[Broker / Queue]
  C --> D[Transformer / Consumer]
  D --> E[Materialized view / Warehouse]
  E --> F[API / Dashboard người dùng]
  A --> R[Đối soát độc lập]
  E --> R
  B --> M[Watermark, throughput, schema checks]
  C --> M
  D --> M
  E --> M
  F --> S[Synthetic kiểm tra nội dung và độ mới]
  R --> I[Incident signal]
  M --> I
  S --> I
  I --> IC[On-call / Incident Command]
```

Một log sự kiện nên có thông tin chẩn đoán đã làm sạch: `service`, `pipeline`, `region`, `partition`, `schema_version`, `batch_id`, `event_type`, `event_time`, `processed_at`, `checkpoint` và `trace_id` nếu phù hợp. Không đưa ID giao dịch, email, token hoặc payload nhạy cảm vào metric label hay kênh incident chung. Tài khoản có quyền mới được tra cứu bản ghi cá nhân trong hệ log/audit.

Traces ở luồng bất đồng bộ có thể bị tách; cần truyền trace context hoặc dùng span links theo cơ chế có hỗ trợ. Tuy nhiên, **một trace đúng không chứng minh pipeline đầy đủ**: phải có kiểm tra theo tập bản ghi nguồn và watermark.

## 12. Quy trình triage cho nghi vấn dữ liệu sai hoặc cũ

```mermaid
flowchart TD
    A[SLI chất lượng giảm / đối soát mismatch / phản ánh người dùng] --> B[Tiếp nhận triệu chứng và phạm vi]
    B --> C{Nguồn đo còn đáng tin?}
    C -- Không --> D[Kiểm tra exporter, collector, heartbeat, nguồn độc lập]
    D --> E[Xác định nguồn có thẩm quyền, cutoff và bản chốt]
    C -- Có --> E
    E --> F[Khoanh region, pipeline, partition, batch, phiên bản]
    F --> G[So sánh source với target theo watermark và deadline]
    G --> H[Logs, traces, queue lag, DLQ, deploy/change]
    H --> I{Rủi ro / tác động cần incident?}
    I -- Có --> J[IC điều phối, bảo toàn dữ liệu, giảm thiểu an toàn]
    I -- Theo dõi --> K[Owner và thời điểm xác minh lại]
    J --> L[Backfill / replay / rollback có kiểm soát]
    L --> M[Đối soát lại, synthetic, SLI theo cohort]
    M --> N{Dữ liệu đúng, đủ và mới trở lại?}
    N -- Chưa --> G
    N -- Có --> O[Truyền thông, kết thúc incident, postmortem]
    K --> G
```

### 12.1. Quy trình 10 bước

1. **Mô tả triệu chứng:** người dùng nhìn thấy sai giá trị, thiếu bản ghi hay snapshot quá hạn? Cần ví dụ đã làm sạch, thời gian và sản phẩm cụ thể.
2. **Xác định tác động:** ảnh hưởng bao nhiêu giao dịch/batch/người dùng, vùng/tenant/partition nào, dữ liệu đang dùng cho quyết định gì và rủi ro nếu tiếp tục xuất bản.
3. **Kiểm tra độ tin cậy telemetry:** metric còn cập nhật không, probe có chạy, job bị mất heartbeat, counter có reset hoặc mẫu số bằng 0?
4. **Chốt ranh giới so sánh:** nguồn nào có thẩm quyền, cutoff/batch/transaction version nào đã đến hạn; tránh so dữ liệu đích chưa được phép hoàn tất.
5. **Phân biệt correctness với freshness:** dữ liệu chưa tới, tới nhưng sai, hay tới đúng nhưng người dùng đang xem cache cũ?
6. **Khoanh vùng:** pipeline, region, partition, schema_version, consumer group, provider, app version, thời điểm deploy và điểm khác biệt giữa nhóm khỏe/lỗi.
7. **Điều tra đường đi:** queue lag, DLQ, retry, checkpoint, log từ chối schema, trace tại bước transform/store/publish, tác động của backpressure.
8. **Escalate khi cần:** xác định mức rủi ro, kích hoạt Incident Command và tuyến security/data integrity nếu có liên quan; giao owner điều tra và truyền thông.
9. **Giảm thiểu an toàn:** có thể tạm gắn cảnh báo dữ liệu, hạn chế xuất bản phần sai, chuyển về snapshot đúng gần nhất kèm timestamp, rollback config hoặc replay được kiểm soát.
10. **Xác nhận khôi phục:** đối soát độc lập đạt; completeness, correctness, freshness và synthetic theo cohort đạt mục tiêu trong khoảng phù hợp; hậu quả tồn đã xử lý hoặc có kế hoạch được điều phối.

Không cần chờ kết luận root cause trước khi giảm nguy cơ gây tổn thất. Song với dữ liệu giao dịch quan trọng, phải biết chính xác **sẽ phát sinh side effect gì nếu replay, rollback hoặc backfill**.

### 12.2. Tín hiệu thường đánh lừa người điều tra

- Job `SUCCESS` chỉ chứng minh chương trình kết thúc; chưa chắc đã chốt đúng kết quả.
- Queue depth = 0 có thể do consumer **ack nhầm** hoặc drop sự kiện.
- HTTP 200 và latency thấp có thể đến từ cache cũ.
- Tổng số dòng đích không đổi có thể che dữ liệu bị sửa sai hoặc thiếu một nhóm mới.
- Tỷ lệ valid = 100% trên đích có thể che mất bản ghi **chưa hề đến đích**.
- Watermark nguồn đứng yên có thể do nguồn nhàn rỗi hợp lệ **hoặc** producer hỏng.
- Cửa sổ 5 phút toàn cục có thể che một partition chiếm ít lưu lượng nhưng rất quan trọng.
- Synthetic dùng chính dữ liệu/logic đang sai làm “đáp án chuẩn” có thể cho kết quả xanh giả.

## 13. Case study: báo cáo doanh thu thiếu và cũ sau thay đổi consumer

### 13.1. Bối cảnh

Một hệ thống thương mại điện tử công bố báo cáo doanh thu gần thời gian thực theo region. Nguồn là **ledger giao dịch đã chốt**; các sự kiện được đưa qua broker, transformer và read model. SLO nội bộ: trong kỳ có nguồn hoạt động, cập nhật cần xuất hiện ở báo cáo trong 10 phút; các batch đã chốt phải đối soát đúng số giao dịch và tổng tiền theo đơn vị tiền tệ.

Một cấu hình consumer mới khiến partition `region-c` xử lý chậm; đồng thời một số sự kiện điều chỉnh trạng thái bị loại bỏ vì schema không được hỗ trợ. API báo cáo vẫn trả 200 và p95 không tăng.

**Tất cả mốc thời gian và số liệu sau đây là giả định phục vụ học tập.**

| Mốc | Quan sát | Cách hiểu |
| --- | --- | --- |
| **09:00** | Báo cáo các vùng đều đối soát đúng, độ trễ dưới 3 phút | Baseline |
| **09:05** | Consumer phiên bản mới được triển khai theo từng vùng | Change marker, chưa chứng minh nguyên nhân |
| **09:12** | `region-c` có source watermark 09:10, target watermark 09:00 | Dữ liệu đích chậm 10 phút so với tiến độ nguồn |
| **09:15** | Freshness alert theo region vượt ngưỡng; dashboard HTTP 200 xanh | Tín hiệu đầu tiên về sai khác trải nghiệm dữ liệu |
| **09:18** | Support nhận ticket “báo cáo thiếu giao dịch sáng nay” | Bằng chứng người dùng; cần đối chiếu nguồn |
| **09:21** | Đối soát batch đã chốt: nguồn 1.000 dòng, đích 980 dòng; tổng tiền lệch 4,2% | Có cả vấn đề completeness và correctness, không chỉ freshness |
| **09:24** | Consumer log có `unsupported_schema_version` ở partition liên quan; DLQ tăng | Đặt giả thuyết thay đổi consumer gây bỏ sót sự kiện |
| **09:30** | IC phân công điều tra, đầu mối dữ liệu, hỗ trợ và truyền thông; chặn xuất bản trạng thái “dữ liệu đã hoàn tất” | Hạn chế người dùng ra quyết định từ dữ liệu không đạt |
| **09:38** | Rollback consumer sau khi kiểm tra tương thích; tái xử lý DLQ có idempotency và lưu checkpoint | Giảm thiểu có kiểm soát |
| **09:50** | Target watermark bắt kịp; số bản ghi đối soát đủ 1.000; tổng tiền khớp kỳ chốt | Bằng chứng correctness và completeness hồi phục |
| **10:05** | Synthetic kiểm tra báo cáo region-c pass liên tiếp và support xác nhận không còn báo cáo sai mới | Xác nhận chất lượng trải nghiệm, cập nhật tác động tồn |

### 13.2. Phân tích dấu hiệu và quyết định

**Tại 09:15:** tuổi dữ liệu/lag theo region phát hiện sự cố trong khi HTTP 200 không đổi. Có thể xác định nguy cơ theo SLO freshness, đồng thời kiểm tra liệu nguồn `region-c` có sự kiện mới thật sự.

**Tại 09:21:** đối soát batch đã chốt cho thấy **20/1.000 dòng thiếu**, tức completeness 98% ở cohort này. Tổng tiền lệch **4,2%** là tín hiệu riêng về correctness; không suy từ 2% bản ghi thiếu rằng tổng tiền cũng chỉ lệch 2%, vì giá trị giao dịch không đồng đều.

**Tại 09:24:** log schema làm mạnh giả thuyết về thay đổi consumer; cần kiểm tra version, DLQ và data lineage trước khi chỉ định nguyên nhân gốc.

**Tại 09:30:** nếu người dùng đang dựa vào báo cáo để ra quyết định, cần thông báo rõ dữ liệu `region-c` đang được kiểm chứng và timestamp cuối đáng tin, có thể sử dụng bản chốt cũ **nếu đã biết an toàn**. Không tuyên bố mọi vùng đều sai.

**Tại 09:50:** số lượng khớp và tổng tiền khớp là bằng chứng quan trọng, nhưng vẫn nên kiểm tra khóa giao dịch/duplicate hoặc các bất biến trọng yếu để tránh sai lệch bù trừ. Khi chuyển sang khôi phục, cần xem hành trình đọc thật từ API/ứng dụng, không chỉ quan sát consumer đã chạy.

### 13.3. Dấu hiệu cần đưa vào postmortem

- Vì sao pipeline có thể báo `SUCCESS` hoặc HTTP 200 trong lúc thiếu một partition?
- Có cảnh báo source–target watermark và đối soát **sau cutoff** không?
- Deploy/canary có theo dõi schema version và tỷ lệ DLQ theo region không?
- Có cơ chế ngăn công bố nhãn “dữ liệu đầy đủ” khi chất lượng không đạt không?
- Runbook replay có kiểm soát duplicate và giao dịch có side effect không?
- Giữa thời điểm đầu tiên có tác động, phát hiện, phân công và khôi phục có bước nào chậm vì thiếu thông tin?

Postmortem phải xem xét **hệ thống và quyết định dưới điều kiện thông tin thực tế**, không đổ lỗi cá nhân vì “không thấy metric” khi hệ thống giám sát chưa được instrument đúng.

## 14. Giảm thiểu, sửa dữ liệu và xác nhận hồi phục an toàn

Phát hiện dữ liệu sai chỉ là nửa đầu của incident. Sửa sai không đúng cách có thể tạo lỗi thứ hai, nhất là với giao dịch tài chính, tồn kho, quyền truy cập và các hành động không thể đảo ngược.

### 14.1. Chọn phương án theo cơ chế lỗi

| Tình huống | Biện pháp có thể cân nhắc | Điều kiện an toàn phải xác minh |
| --- | --- | --- |
| Snapshot quá hạn nhưng bản cũ đúng | Tạm công bố rõ `as_of` hoặc chuyển về snapshot đã xác minh, dừng nhãn “real time” | Bản cũ vẫn phù hợp mục đích sử dụng; người dùng biết độ trễ |
| Consumer không tương thích schema mới | Rollback/forward fix có kiểm soát, quarantine thông điệp không hiểu | Tương thích schema/state, checkpoint, xử lý lại không mất/trùng |
| Partition bị bỏ xử lý | Phân lại assignment, phục hồi consumer, backfill phần thiếu | Đã xác định ranh giới partition và source offset |
| Dữ liệu sai tính tiền/tồn kho | Ngăn side effect mới, cô lập tập giao dịch, đối soát từ nguồn có thẩm quyền | Kiểm tra idempotency, audit trail và quyền sửa theo nghiệp vụ |
| DLQ tăng | Khắc phục nguyên nhân rồi replay có giới hạn | Thứ tự sự kiện, retry limit, deduplication và theo dõi lỗi lặp |
| Index tìm kiếm cũ | Reindex từng phần hoặc dựng index mới và chuyển traffic | Dữ liệu mới đủ và đúng quyền; không chuyển sang index chưa kiểm chứng |
| Read model sai nhưng ledger đúng | Rebuild read model từ log/source nhất quán | Có snapshot/cutoff, không mất update trong quá trình rebuild |

**Không sửa dữ liệu bằng câu lệnh xóa hàng loạt hoặc replay vô điều kiện** chỉ để dashboard xanh. Cần kế hoạch về nguồn dữ liệu chuẩn, phạm vi, bản sao/điểm khôi phục, checkpoint, idempotency, khả năng rollback, dấu vết audit, xác minh độc lập và người chịu trách nhiệm phê duyệt khi hệ thống yêu cầu.

### 14.2. Tiêu chí phục hồi là đa chiều

Một incident dữ liệu chỉ nên kết thúc khi:

1. **Correctness:** các bất biến và đối soát có thẩm quyền trở lại mức chấp nhận, không có lỗi nghiêm trọng chưa được xử lý.
2. **Freshness:** tiến độ đích bắt kịp nguồn theo ngưỡng; snapshot hiển thị có `as_of` đúng và dữ liệu không quá hạn.
3. **Completeness:** cohort/partition/batch trong phạm vi ảnh hưởng được rà soát, không còn missing hoặc duplicate chưa có phương án.
4. **Trải nghiệm:** synthetic đọc nội dung, API phía người dùng và báo cáo ngoài thực tế hiển thị kết quả đúng; không chỉ nhìn worker chạy.
5. **Hậu quả tồn:** event backlog, DLQ, giao dịch pending, dữ liệu đã sai được người dùng nhìn thấy và quyết định dựa trên dữ liệu đó đã có phương án khắc phục/truyền thông.
6. **Độ tin cậy:** giám sát còn hoạt động và chất lượng ổn định qua một khoảng quan sát thích hợp với tần suất cập nhật.

Không nên tự tuyên bố “khôi phục đầy đủ” khi chỉ mới ngừng phát sinh bản ghi sai nhưng vẫn còn lượng dữ liệu đã công bố không chính xác. Có thể chuyển incident sang giai đoạn xử lý hậu quả với owner và lịch cập nhật rõ, theo chính sách của tổ chức.

## 15. Phân cấp tác động và truyền thông trong Incident Command

### 15.1. Severity cần dựa trên hậu quả

Không dùng một tỷ lệ mismatch đơn lẻ làm severity. Hãy cân nhắc:

- **Mức độ quan trọng:** dữ liệu dùng để tính tiền, chăm sóc sức khỏe, truy cập, an toàn, đối soát hay chỉ dashboard tham khảo?
- **Loại sai:** sai giá trị, mất record, stale, nhầm tenant, duplicate side effect.
- **Quy mô:** số giao dịch/batch/người dùng, vùng/tenant/provider, phạm vi lịch sử và dữ liệu phụ thuộc.
- **Thời gian:** bao lâu kể từ lúc bắt đầu tác động; lỗi còn lan rộng không?
- **Khả năng đảo ngược:** dữ liệu sai có thể sửa tự động hay đã gây thanh toán trùng, quyết định sai và truyền thông tới bên ngoài?
- **Nghĩa vụ và rủi ro:** chính sách bảo mật, hợp đồng, quy định chuyên ngành và các tuyến escalation riêng.

Một giao dịch bị ghi chéo tenant là tín hiệu phải xử lý theo quy trình bảo mật phù hợp ngay cả khi SLI toàn cục là 99,999%. Ngược lại, data freshness trễ một phút trên hệ cho phép chậm mười phút thường chưa phải incident.

### 15.2. Phân vai trong ứng phó

| Vai trò | Trách nhiệm liên quan đến dữ liệu |
| --- | --- |
| **On-call/service owner** | Kiểm tra cảnh báo, xác minh triệu chứng, liên hệ data owner, triage bước đầu |
| **Data owner / domain expert** | Xác định nguồn có thẩm quyền, bất biến, cutoff, phương án đối soát và hậu quả nghiệp vụ |
| **Incident Commander** | Chốt mức độ, mục tiêu giảm thiểu, owner công việc, timeline, nhịp cập nhật và điều kiện kết thúc |
| **Kỹ sư pipeline/database** | Điều tra schema, message, watermark, DLQ, replication, triển khai rollback/replay có kiểm soát |
| **Communications / support** | Diễn đạt chức năng và dữ liệu nào có thể sai, phạm vi chắc chắn, workaround, cập nhật người dùng/đối tác |
| **Security / privacy (khi liên quan)** | Xử lý truy cập sai, lộ dữ liệu, phạm vi bằng chứng và yêu cầu bảo toàn dữ liệu theo quy trình |

Trong đơn vị nhỏ, một người có thể đảm nhiệm nhiều vai trò; quyết định có nguy cơ thay đổi dữ liệu hàng loạt phải có người chịu trách nhiệm rõ ràng.

### 15.3. Ví dụ thông điệp không khẳng định quá mức

```text
Chúng tôi đang xác minh độ đầy đủ và độ mới của báo cáo giao dịch
tại region-c từ khoảng 09:10. Một số dữ liệu được hiển thị có thể
chưa phản ánh hết các giao dịch gần đây; các vùng khác chưa ghi nhận
cùng triệu chứng trong phạm vi kiểm tra hiện tại.

Đội vận hành đã tạm đánh dấu báo cáo liên quan là đang được kiểm
chứng và đối soát với dữ liệu nguồn. Nếu cần chốt số liệu trước khi
có bản cập nhật, vui lòng tham chiếu mốc "dữ liệu tới" hiển thị trên
báo cáo hoặc liên hệ đầu mối hỗ trợ.

Bản cập nhật tiếp theo: [thời điểm, múi giờ].
```

Đây là mẫu minh họa. Thông điệp thực tế phải dựa trên **bằng chứng xác nhận** và workaround an toàn đã được phê duyệt. Đừng tuyên bố đã mất dữ liệu hoặc đã xác định nguyên nhân khi chưa có kiểm chứng.

## 16. Runbook mẫu: nghi vấn dữ liệu sai, thiếu hoặc quá hạn

```text
TRIGGER
- Correctness SLI giảm hoặc bất biến nghiệp vụ bị vi phạm
- Source-target reconciliation mismatch sau cutoff hợp lệ
- Freshness / source-to-target lag vượt SLO
- Missing partition / DLQ / schema validation failure
- Người dùng/đối tác báo kết quả nghiệp vụ không đúng

INITIAL TRIAGE
1. Xác định journey, dữ liệu bị sai, thời điểm và nhóm ảnh hưởng.
2. Kiểm tra nguồn metric còn cập nhật, lịch batch, watermark.
3. Xác định source of truth, cutoff và khoảng eventual consistency.
4. Đối soát count, khóa nghiệp vụ, giá trị, duplicate, trạng thái.
5. So sánh vùng/partition/phiên bản khỏe và lỗi.
6. Mở log/trace, source offsets, queue lag, DLQ, deploy timeline.

ESCALATE
- Nếu correctness có nguy cơ gây tổn thất, mất dữ liệu hoặc nhầm quyền:
  kích hoạt tuyến khẩn/specialist theo chính sách.
- Incident Commander thống nhất severity, owner và kênh truyền thông.

MITIGATE
- Giới hạn công bố dữ liệu bị nghi ngờ; cung cấp as_of và cảnh báo.
- Kiểm tra phương án rollback / failover / rebuild / replay.
- Bảo toàn audit trail, snapshot, checkpoint; kiểm soát idempotency.
- Theo dõi tác động mới và số trường hợp tồn.

RECOVER
- Reconciliation nguồn-đích đạt theo ranh giới đã chốt.
- Freshness/completeness/correctness đạt mục tiêu từng cohort.
- Synthetic phía người dùng đọc được kết quả đúng.
- DLQ, backlog, bản ghi sai lịch sử có owner và trạng thái xử lý.
- Phê duyệt điều kiện kết thúc và cập nhật các bên liên quan.

FOLLOW UP
- Timeline tác động/phát hiện/giảm thiểu/khôi phục rõ ràng.
- Postmortem không đổ lỗi, bổ sung SLI, test contract, canary.
- Action item có owner, thời hạn và điều kiện nghiệm thu.
- Diễn tập lại ca schema mismatch, source idle, mất telemetry.
```

## 17. Bài thực hành: dữ liệu tồn kho có vẻ mới nhưng bị thiếu

### 17.1. Đề bài

Một nền tảng bán hàng có hệ thống tồn kho nguồn và search index phục vụ người dùng. SLO của luồng cập nhật: ít nhất 99,9% thay đổi tồn kho đủ điều kiện xuất hiện trong kết quả tìm kiếm **trong 5 phút**, đo trên cửa sổ 30 ngày.

Số liệu **giả định** tại 10:30:

| Kiểm tra | region-a | region-b |
| --- | ---: | ---: |
| Source update hợp lệ, đã đến hạn đối soát | 10.000 | 2.000 |
| Update có mặt đúng một lần ở index | 9.995 | 1.920 |
| Update tới index trong 5 phút | 9.990 | 1.900 |
| Tuổi snapshot hiển thị trong API | 2 phút | 1 phút |
| HTTP 5xx | 0,1% | 0,1% |
| `indexer` báo `SUCCESS` | Có | Có |

Một số khách hàng `region-b` báo hàng còn tồn kho nhưng không tìm thấy hoặc không thể đặt mua. Logs ghi một nhóm update bị từ chối do schema mới; hệ đo hiện tại không có alert theo vùng. Cache kết quả tìm kiếm vừa refresh nên `snapshot_age` ở region-b rất thấp.

**Yêu cầu:**

1. Phân biệt **completeness**, **timeliness/freshness SLI** và **snapshot age**; tính tỷ lệ đạt của hai vùng.
2. Giải thích vì sao snapshot age thấp, API 5xx thấp và job `SUCCESS` không đủ để khẳng định vùng b hoạt động bình thường.
3. Xác định nguồn có thẩm quyền và phương pháp kiểm tra chênh lệch về khóa, phiên bản và số lượng; nêu cách tránh so sánh các update chưa đến hạn.
4. Đề xuất metric và cảnh báo theo `region`, kèm phát hiện missing data và trường hợp nguồn không có update.
5. Lập kế hoạch triage, quyết định khi nào mở incident và biện pháp giảm thiểu an toàn.
6. Nêu tiêu chí xác nhận khôi phục và hai cải tiến postmortem có owner.

### 17.2. Gợi ý lời giải

**Câu 1.** Theo dữ liệu đã chốt:

- `region-a`: completeness \(9.995/10.000=99,95\%\); timeliness \(9.990/10.000=99,9\%\).
- `region-b`: completeness \(1.920/2.000=96\%\); timeliness \(1.900/2.000=95\%\).

Hai SLI có tử số khác nhau: completeness hỏi update **có mặt đúng một lần** khi đối soát; timeliness hỏi có mặt **đúng hạn 5 phút**. Số liệu giả định đã phân loại rõ trên cùng một tập đủ điều kiện để tránh đếm nhầm.

**Câu 2.** Snapshot age thấp chỉ cho biết bản cache được làm mới gần đây; nó không bảo đảm index đã nhận đủ update gốc. API có thể trả 200 với nội dung thiếu; job kết thúc thành công có thể đã drop event.

**Câu 3.** Nguồn có thẩm quyền là ledger/transaction log tồn kho đã chốt. Đối chiếu theo SKU/site/version hay khóa update theo hợp đồng, các partition đủ cutoff và watermark; cần kiểm tra tính trùng lặp và các update bù trừ. Không đánh dấu update còn trong grace period là thiếu.

**Câu 4.** Theo dõi `inventory_update_outcomes_total{region,result}` với `good/bad` và `region` có số giá trị quản lý được; bổ sung source–index watermark, số mismatch, DLQ/schema failure, exporter heartbeat. Synthetic kiểm tra sản phẩm thử đã biết tồn tại và khả năng đặt hàng bằng tài khoản kiểm thử an toàn. Source không phát update mới là trường hợp riêng, cần heartbeat và lịch kỳ vọng.

**Câu 5.** Xác minh tác động đến luồng tìm kiếm/đặt hàng, phân nhóm region-b, đối chiếu deploy schema, consumer, DLQ và các update chưa tới index. Khi hàng có thể đặt nhưng không được tìm thấy hoặc tồn kho sai gây hại đáng kể, mở incident theo policy; cân nhắc rollback indexer/tạm dừng rollout, rebuild hoặc replay update bị thiếu **sau khi kiểm tra idempotency và version order**.

**Câu 6.** Cần đối soát update đã đến hạn theo vùng, synthetic đọc kết quả đúng, SLI trở về ngưỡng, DLQ và các update tồn được xử lý, hướng dẫn support cập nhật cho người dùng bị ảnh hưởng. Postmortem nên bổ sung canary schema và kiểm tra completeness theo region, với owner, hạn hoàn thành và một ca diễn tập.

### 17.3. Câu hỏi mở rộng

Vì sao việc đặt alert trên `time() - last_publish_timestamp` có thể gây sai trong hệ thống mà dữ liệu chỉ đổi khi có giao dịch?

**Gợi ý:** Nếu nguồn hoàn toàn không có giao dịch mới, không publish trong một giờ có thể là bình thường. Cần kiểm tra thời điểm nguồn có **update thực sự đến hạn**, lịch snapshot, heartbeat hoặc source watermark; ngoài ra phải có cách nhận biết producer/telemetry đang hỏng. Freshness phải phản ánh nhu cầu và hợp đồng dữ liệu, không đơn thuần là “có dữ liệu mới mỗi phút”.

## 18. Checklist sẵn sàng vận hành

- [ ] Hành trình quan trọng có định nghĩa dữ liệu **đúng, đủ, mới và đúng hạn** từ góc nhìn người dùng.
- [ ] Có nguồn có thẩm quyền, cutoff/watermark và quy tắc nhất quán, trễ cho từng pipeline.
- [ ] Correctness SLI nêu rõ tập đủ điều kiện, cách kiểm chứng, cỡ mẫu và độ bao phủ.
- [ ] Completeness đo được phần nguồn đã đến hạn nhưng **chưa tới đích**.
- [ ] Freshness phân biệt event time, publish time, snapshot `as_of` và thời điểm người dùng nhìn thấy.
- [ ] Hệ đo hỗ trợ region, partition hoặc nhóm chức năng có ý nghĩa mà không lộ dữ liệu cá nhân trong label.
- [ ] Có kiểm tra schema, khóa trùng, bất biến nghiệp vụ, đối soát và kiểm thử hành trình từ ngoài vào.
- [ ] Có cảnh báo nguồn nhàn rỗi hợp lệ, batch trễ, không có mẫu, exporter/collector mất và dữ liệu đến muộn.
- [ ] Alerts có owner, dashboard, runbook, nguồn bằng chứng và tuyến escalation cho rủi ro cao.
- [ ] Quy trình triage xác định nguồn thật, thời điểm chốt, nhóm ảnh hưởng, thay đổi gần đây, logs/traces và DLQ.
- [ ] Mọi phương án rollback, replay hoặc backfill có kiểm tra **idempotency, thứ tự sự kiện, checkpoint, quyền truy cập và hậu quả phụ**.
- [ ] Tiêu chí khôi phục kiểm chứng correctness, completeness, freshness, synthetic và các hậu quả tồn.
- [ ] Thông điệp tới người dùng nói rõ dữ liệu nào bị nghi ngờ, mốc đáng tin và thời điểm cập nhật.
- [ ] Sau incident, postmortem không đổ lỗi có action item về phát hiện, runbook, test dữ liệu và diễn tập có owner.

## 19. Ghi nhớ

**Một hệ thống trả lời nhanh và không có HTTP 5xx vẫn có thể cung cấp dữ liệu sai hoặc cũ.** Phát hiện sự cố dữ liệu cần các phép kiểm tra dựa trên **nguồn có thẩm quyền và hợp đồng nghiệp vụ**: đúng giá trị, không thiếu/trùng, đủ mới và được xuất bản trước hạn. Hãy so sánh cùng cutoff/watermark, phân nhóm theo những nơi có thể hỏng độc lập, theo dõi cả chất lượng telemetry và xác minh từ phía người dùng. Khi có tác động, dữ liệu đúng đắn là một phần của mục tiêu phục hồi: Incident Command cần phối hợp đối soát, giảm thiểu và khôi phục an toàn, truyền thông mức độ chắc chắn, rồi biến khoảng mù phát hiện thành runbook và bài diễn tập cụ thể.
