# Đối chiếu với nguồn chuẩn có thẩm quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tính chính xác (accuracy)** với tính đầy đủ, hợp lệ, nhất quán, duy nhất và kịp thời; giải thích vì sao một giá trị đúng định dạng hoặc khớp bản sao vẫn có thể sai thực tế.
2. Xác định **nguồn chuẩn có thẩm quyền** cho từng thuộc tính và mục đích sử dụng; đánh giá hệ thống ghi nhận gốc (*system of record*), dữ liệu tham chiếu, chứng từ xác nhận và các giới hạn của chúng.
3. Thiết kế đối chiếu theo **khóa, grain, đơn vị, ngữ nghĩa và thời điểm hiệu lực**; không gán nhầm bản ghi thiếu tham chiếu hoặc tham chiếu mơ hồ thành dữ liệu sai.
4. Tạo kết quả có thể kiểm toán gồm **MATCH, MISMATCH, NO_REFERENCE, AMBIGUOUS_REFERENCE, REFERENCE_NOT_READY, INCOMPLETE_INPUT** và các bằng chứng cần thiết.
5. Định nghĩa mẫu số, **độ bao phủ đối chiếu (reference coverage)** và **tỷ lệ khớp trên tập đánh giá được**, tránh để tỷ lệ đẹp che việc chưa xác minh phần lớn dữ liệu.
6. Thực hành đối chiếu với **PostgreSQL** và **Java 17**, xử lý dữ liệu đến muộn/cập nhật hồi tố, kết quả sửa đổi, bản ghi lỗi và cảnh báo pipeline.

**Bối cảnh:** Bài thuộc chương **Tính chính xác** của module **DATA_QUALITY**. Module đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, chứ không chỉ kiểm tra định dạng; người học thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Ở bài này, vấn đề trung tâm là **“Dữ liệu có phản ánh đúng sự thật có thể kiểm chứng cho thuộc tính và thời điểm đang xét không?”**

## 1. Đúng cấu trúc không đồng nghĩa đúng thực tế

Giả sử bảng đơn hàng chứa:

```text
order_id = O-1008
currency = VND
settled_net_amount = 250000
payment_status = PAID
```

Giá trị `250000` là số dương hợp lệ, thuộc kiểu `NUMERIC` và có thể khớp với báo cáo BI. Nhưng chứng từ thanh toán được đối soát cuối cùng ghi **240.000 VND** cho đúng giao dịch, do hoàn một phần 10.000 VND. Khi câu hỏi nghiệp vụ là **tiền thực thu ròng sau điều chỉnh**, số 250.000 VND có thể **không chính xác** dù vượt mọi bước schema validation.

Ngược lại, nếu số 250.000 VND là **tổng giá trị đơn trước hoàn tiền**, so với tiền thực thu ròng 240.000 VND sẽ tạo **sai lệch giả**: hai thuộc tính không cùng ngữ nghĩa. Trước khi gọi một bản ghi là sai, phải giải thích **đang so đúng cùng đại lượng hay không**.

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ với đơn hàng |
| --- | --- | --- |
| **Đầy đủ** | Có giá trị khi bắt buộc không? | `settled_net_amount` có bị thiếu? |
| **Hợp lệ** | Có thuộc miền/định dạng/quy tắc cho phép không? | Số tiền có đúng kiểu, đơn vị và điều kiện dấu? |
| **Chính xác** | Có khớp bằng chứng về thực tế không? | Tiền thực thu ròng có khớp đối soát thanh toán? |
| **Nhất quán** | Các biểu diễn có mâu thuẫn không? | Hệ thống đơn và báo cáo BI có cùng số tiền? |
| **Duy nhất** | Có đúng một bản ghi cho grain yêu cầu không? | Một giao dịch settlement có bị nhân bản? |
| **Kịp thời** | Dữ liệu có được công bố đúng lúc cần dùng? | Kết quả đã đối soát có sẵn trước giờ chốt báo cáo? |

**Hai bản sao cùng giá trị không chứng minh giá trị đúng.** Nếu BI sao chép trực tiếp từ bảng đơn và cả hai cùng ghi 250.000, phép so khớp chỉ xác nhận sự **nhất quán giữa bản sao và nguồn**, không xác nhận **accuracy** so với khoản thực thu.

## 2. Nguồn chuẩn có thẩm quyền không phải một bảng “chuẩn” duy nhất

**Nguồn chuẩn có thẩm quyền (authoritative reference)** là nguồn được thừa nhận có quyền hoặc có bằng chứng đủ tin cậy để xác nhận **một thuộc tính nhất định, trong phạm vi và thời điểm nhất định**.

Ví dụ cùng một đơn hàng:

| Thuộc tính đang đánh giá | Nguồn bằng chứng có thể phù hợp | Vì sao không nên dùng nguồn khác thay thế? |
| --- | --- | --- |
| **Trạng thái thanh toán đã xác nhận** | Ledger/cổng thanh toán đã được xác minh, có mapping trạng thái | Trạng thái `PAID` do frontend gửi chưa chứng minh tiền đã được ghi nhận |
| **Tiền quyết toán ròng** | Sổ đối soát thanh toán/kế toán với định nghĩa gross/net và hoàn tiền rõ | Tổng tiền trước khuyến mại hoặc trước refund là đại lượng khác |
| **Số lượng hàng thực giao** | Chứng từ giao nhận/kiểm đếm có xác nhận | Số lượng đặt mua chỉ biểu diễn ý định đặt |
| **Địa chỉ khách đã chọn cho đơn** | Xác nhận địa chỉ gắn với **đúng đơn** và mốc hiệu lực | Địa chỉ mặc định khách hàng có thể khác địa chỉ giao đơn đó |
| **Giá niêm yết có hiệu lực lúc đặt** | Danh mục giá có version, kênh, đơn vị tiền và khoảng hiệu lực | Giá hiện tại không chứng minh giá áp dụng trong quá khứ |
| **Mã định danh sản phẩm được phép** | Danh mục mã có chủ sở hữu và hiệu lực | Một mã chỉ “trông hợp lệ” chưa chắc đã được cấp phát |
| **Ngày giao hàng đã hoàn tất** | Xác nhận giao nhận có bằng chứng và quy trình kiểm chứng | Ngày dự kiến giao không phải ngày thực giao |

**Tính thẩm quyền phụ thuộc thuộc tính.** CRM có thể là nguồn chuẩn cho thông tin liên hệ do khách xác nhận, nhưng không có quyền xác nhận số tiền đã quyết toán; ledger có thể xác nhận tiền nhưng không thể xác nhận địa chỉ giao hàng.

### 2.1. Các khái niệm dễ nhầm

- **System of record:** hệ thống chịu trách nhiệm ghi nhận/duy trì dữ liệu nghiệp vụ. Nó là ứng viên mạnh để đối chiếu, nhưng không mặc nhiên đúng 100%; nó vẫn có thể có lỗi nhập liệu.
- **Source of truth:** thuật ngữ tổ chức dùng để chỉ nguồn ưu tiên theo một câu hỏi nghiệp vụ; cần ghi rõ thuộc tính, người duyệt và giới hạn.
- **Golden record:** bản hợp nhất nhiều nguồn theo quy tắc chọn/merge. Tốt cho tra cứu thực thể nhưng có thể mang lỗi hợp nhất; không tự trở thành chứng cứ độc lập cho mọi trường.
- **Ground truth:** nhãn/sự thật đã được xác nhận đủ mạnh cho mục tiêu đánh giá. Trong thực tế không phải thuộc tính nào cũng có ground truth hoàn hảo.
- **Reference data:** danh mục, mã trạng thái, bảng giá, lịch làm việc có thẩm quyền. Kiểm tra với reference có thể chứng minh **validity**, trong khi accuracy của một sự kiện cụ thể cần bằng chứng thực tế.

**Bẫy vòng lặp:** Nếu “nguồn chuẩn” được tạo từ chính dataset đang kiểm tra, phép đối chiếu có thể trả 100% `MATCH` ngay cả khi dữ liệu gốc sai. Luôn truy vết lineage của nguồn chứng cứ để tránh **circular validation**.

### 2.2. Tiêu chí đánh giá một nguồn đối chiếu

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| **Chủ sở hữu và trách nhiệm** | Ai phê duyệt nguồn là có thẩm quyền cho thuộc tính này? |
| **Nguồn gốc và tính độc lập** | Giá trị được xác nhận từ sự kiện/chứng từ nào, hay chỉ sao chép từ dữ liệu đang kiểm tra? |
| **Ngữ nghĩa và grain** | Cùng đơn, cùng giao dịch, cùng dòng hàng hay cùng khách hàng? Gross/net, số lượng hay giá trị tiền? |
| **Khả năng ghép khóa** | Có khóa ổn định, duy nhất và được phép dùng để nối không? |
| **Lịch sử hiệu lực** | Có version, `valid_from`/`valid_to` hoặc cách tái hiện đúng mốc quá khứ? |
| **Thời điểm nguồn biết giá trị** | Nguồn đã có bằng chứng **trước cutoff** hay là sửa hồi tố được công bố sau đó? |
| **Độ bao phủ** | Bao nhiêu bản ghi mục tiêu có thể tìm đúng nguồn? Nhóm nào thiếu nguồn? |
| **Chất lượng bản thân nguồn** | Có giá trị thiếu, khóa trùng, chồng lấn hiệu lực, mâu thuẫn trạng thái? |
| **Khả năng vận hành** | Nguồn đã chốt/chấp nhận sử dụng chưa? SLA, quyền truy cập và bảo mật thế nào? |

Không cần tạo một điểm “độ tin cậy” rồi chọn nguồn điểm cao nhất một cách máy móc. Với số tiền quyết toán, **quyền xác nhận của ledger** và **đúng định nghĩa kế toán** là điều kiện quan trọng hơn việc nguồn nào cập nhật nhanh nhất.

## 3. Thiết kế phép đối chiếu trước khi viết SQL

Một hợp đồng đối chiếu (*reconciliation contract*) nên chốt:

1. **Khẳng định cần xác minh:** ví dụ “`settled_net_vnd` phản ánh **tiền ròng đã quyết toán**, bao gồm refund hợp lệ tại thời điểm chốt”.
2. **Tập đối tượng và grain:** một đơn đã hoàn tất quyết toán, một payment transaction, một dòng hàng hoặc một kỳ kế toán; không trộn cấp độ.
3. **Khóa nối:** `(source_system, order_id)`, `payment_id`, `settlement_id` hoặc bộ khóa được phê duyệt.
4. **Cửa sổ nghiệp vụ và snapshot cutoff:** sự kiện thuộc ngày nào, dữ liệu và nguồn chứng cứ phải đã sẵn sàng trước mốc nào.
5. **Nguồn có thẩm quyền và phiên bản:** chủ sở hữu, trạng thái phê duyệt/chốt, hiệu lực lịch sử, danh sách phụ thuộc.
6. **Phép so sánh:** so bằng nhau chính xác, có tolerance/đơn vị, sau chuẩn hóa được duyệt, hay so trạng thái theo mapping.
7. **Phân loại kết quả:** `MATCH`, `MISMATCH` và những trường hợp **chưa đủ căn cứ để so sánh**.
8. **Mức phản ứng:** cảnh báo, cách ly, đối soát thủ công, backfill hoặc ngăn một tác vụ rủi ro cao.

**Ví dụ cần thận trọng:** Hai bảng đều có `order_id='O-88'` không đủ bảo đảm đúng đơn nếu ID được tái sử dụng ở hai nguồn. Có thể cần `tenant_id`/`source_system`. Tương tự, một đơn có **ba lần thanh toán một phần** thì việc nối đơn với từng dòng giao dịch rồi so từng giá trị với tổng đơn sẽ báo sai dù cả hai hệ thống đều chính xác. Phải **tổng hợp nguồn thanh toán về đúng grain và định nghĩa nghiệp vụ** trước khi so.

### 3.1. Ghép khóa xác định trước, fuzzy matching sau

Đối chiếu theo khóa mạnh (ID do hai hệ thống cùng dùng hoặc mapping có phê duyệt) thường thích hợp cho nghiệp vụ rủi ro cao. **Fuzzy matching** theo tên, số điện thoại, địa chỉ hay khoảng thời gian có thể hỗ trợ tìm **ứng viên**, nhưng không tự biến một ứng viên gần giống thành bằng chứng chắc chắn.

Ví dụ hai người cùng tên và ngày sinh gần nhau có thể là **hai người khác nhau**. Một phép ghép sai có thể khiến dữ liệu một người được gắn vào người khác. Với tài chính, y tế, định danh và thông tin cá nhân, nên phân biệt:

- `EXACT_MATCHED_KEY`: đã ghép bằng khóa đáng tin.
- `CANDIDATE_FOR_REVIEW`: có ứng viên gần giống, chưa được phê duyệt.
- `AMBIGUOUS_KEY`: nhiều nguồn ứng viên cùng phù hợp.
- `NO_KEY`: không đủ khóa để xác định đối tượng.

Chỉ đưa các cặp đã xác nhận vào nhóm đủ điều kiện tính accuracy. Ngưỡng similarity là công cụ gợi ý điều tra, không thay thế thủ tục xác nhận.

## 4. Ngữ nghĩa, đơn vị và quy tắc so sánh

Một phép so sánh thường cần các bước:

| Kiểm tra | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Đúng thuộc tính** | `gross_amount` so với `settled_net_amount` | **Không so trực tiếp**; chọn cùng định nghĩa |
| **Đúng đơn vị** | VND so với nghìn VND | Quy đổi theo hợp đồng đơn vị và nguồn tỷ giá nếu cần |
| **Đúng tiền tệ** | VND so với USD | Phân loại `NOT_COMPARABLE` nếu chưa có phương pháp quy đổi và thời điểm tỷ giá |
| **Đúng grain** | Một đơn nhiều giao dịch | Aggregate giao dịch vào đúng tập kỳ quyết toán rồi mới đối chiếu |
| **Đúng trạng thái** | Thanh toán `AUTHORIZED` vs `SETTLED` | Chỉ so khi cùng nghĩa; mapping có phiên bản |
| **Đúng thời điểm** | Giá niêm yết hiện tại vs giá tại lúc đặt | Đối chiếu với phiên bản có hiệu lực tại `order_at` |
| **Sai số chấp nhận** | Lệch 0,01 do quy tắc làm tròn có phê duyệt | Dùng `NUMERIC/BigDecimal` và tolerance được công bố, không tùy tiện |

Nếu mục tiêu là **kiểm tra tiền VND lưu dưới dạng số nguyên**, có thể đòi hỏi **khớp chính xác**. Nếu mục tiêu là lượng đo từ cảm biến, có thể dùng tolerance dựa trên độ chính xác thiết bị. **Tolerance không nên được dùng để che sai lệch giao dịch thực tế**.

Hai kiểu so số phổ biến:

\[
\text{absolute difference}=\left|x_{\text{observed}}-x_{\text{reference}}\right|.
\]

\[
\text{relative difference}=
\frac{\left|x_{\text{observed}}-x_{\text{reference}}\right|}
{\left|x_{\text{reference}}\right|},
\quad x_{\text{reference}}\ne 0.
\]

Khi nguồn chuẩn bằng 0, **relative difference không xác định**; phải có quy tắc riêng (ví dụ dùng absolute tolerance). Với tiền tệ, lưu cả mức lệch **giá trị tuyệt đối** và **nguyên tệ** để phục vụ đối soát; nếu quy đổi cần lưu loại tỷ giá và ngày áp dụng.

### 4.1. Chuẩn hóa chỉ khi không đổi ý nghĩa

Với mã trạng thái, `TRIM` và `UPPER` có thể giúp nhận diện biến thể định dạng **nếu contract cho phép**. Với địa chỉ, bỏ dấu hoặc chuẩn hóa viết tắt tùy tiện có thể làm thay đổi ý nghĩa; với mã sản phẩm, `00123` khác `123` nếu số 0 đầu là thành phần ID. Với số tiền, làm tròn trước khi so có thể che khoản lệch đáng kể khi tích lũy nhiều giao dịch.

Nên lưu **giá trị gốc**, **giá trị canonical**, **phiên bản chuẩn hóa** và cờ nguồn sinh ra biến thể. Một `MATCH` sau chuẩn hóa không chứng minh dữ liệu gốc đã tuân thủ đầy đủ hợp đồng xuất bản.

## 5. Đối chiếu theo thời gian: effective time và recorded time

Đối chiếu dữ liệu lịch sử với nguồn hiện tại là nguồn gây sai lệch giả rất phổ biến. Hãy phân biệt:

- **Business/event time:** thời điểm nghiệp vụ xảy ra, ví dụ đơn chốt lúc 10:00 ngày 09/12.
- **Valid/effective time:** khoảng nguồn tham chiếu tuyên bố giá trị có hiệu lực trong thực tế.
- **Recorded time:** lúc hệ thống biết, ghi nhận hoặc sửa phiên bản tham chiếu.
- **Measurement as-of:** cutoff của lần đo; các chứng cứ được biết sau cutoff **không được đi ngược** vào kết quả lịch sử nếu cần tái hiện.

Ví dụ:

| Phiên bản giá | Có hiệu lực nghiệp vụ | Thời điểm được hệ thống ghi nhận | Ý nghĩa |
| --- | --- | --- | --- |
| Giá 120.000 VND | Từ 01/12 đến trước 10/12 | Ghi 30/11 | Áp dụng cho đơn 09/12 nếu đúng kênh/loại giá |
| Giá 125.000 VND | Từ 10/12 | Ghi 09/12 | Áp dụng từ ngày 10/12, không tự áp cho ngày 09/12 |
| Sửa hồi tố 118.000 VND | Sửa hiệu lực ngày 09/12 | Ghi ngày 12/12 | Chỉ xuất hiện trong **bản đánh giá sau khi sửa**; snapshot trước đó vẫn phải tái hiện được |

Nếu dữ liệu tham chiếu có cập nhật hồi tố, chỉ dùng `reference.recorded_at <= as_of` **chưa đủ** khi bảng lưu nhiều phiên bản cùng khoảng hiệu lực. Một mô hình **bitemporal** lưu cả:

```text
valid_from, valid_to        -- khoảng giá trị có hiệu lực nghiệp vụ
recorded_from, recorded_to  -- khoảng hệ thống xem phiên bản là phiên bản hiện hành
```

Khi đánh giá sự kiện tại `event_at`, snapshot tại `as_of`, lựa chọn ứng viên:

```sql
r.valid_from <= event_at
AND (r.valid_to IS NULL OR event_at < r.valid_to)
AND r.recorded_from <= as_of
AND (r.recorded_to IS NULL OR as_of < r.recorded_to)
```

Khoảng **nửa mở `[start,end)`** ngăn hai phiên bản kế tiếp cùng khớp ở đúng biên. Cần kiểm tra dữ liệu lịch sử nguồn có được lưu đủ không; hệ thống sửa tại chỗ mất phiên bản cũ **không thể tái hiện** ảnh chụp trước bằng cách thêm điều kiện cutoff.

### 5.1. Nguồn chưa chốt: không vội gắn MISMATCH

Ledger có thể chốt sau 12 giờ, dịch vụ giao nhận chốt ngày kế tiếp, danh mục mã có lịch cập nhật riêng. Nếu bảng tham chiếu còn ở trạng thái `OPEN`/`PROVISIONAL`, việc không thấy bản ghi hoặc thấy giá trị tạm **chưa đủ** chứng minh đích sai.

Nên có **manifest/readiness marker** cho nguồn tham chiếu: nguồn, kỳ, phiên bản, thời điểm công bố, trạng thái `FINALIZED` và phạm vi được bảo đảm đầy đủ. Nếu nguồn chưa hoàn tất, quy tắc trả `REFERENCE_NOT_READY` thay vì `NO_REFERENCE` hay `MISMATCH`. `NO_REFERENCE` chỉ có ý nghĩa rõ ràng khi **nguồn được xác nhận đủ điều kiện cho tập đang xét** mà vẫn không có cặp đối chiếu.

## 6. Phân loại kết quả: không chỉ MATCH và MISMATCH

Một hệ thống đối chiếu nên có các kết quả:

| Trạng thái | Điều kiện | Phản ứng phù hợp |
| --- | --- | --- |
| `MATCH` | Ghép đúng một nguồn, cùng ngữ nghĩa/đơn vị/thời điểm, so sánh đạt | Ghi bằng chứng và chỉ số khớp |
| `MISMATCH` | Ghép đúng một nguồn đã chốt, đối tượng tương đương, so sánh không đạt | Ghi mức lệch, đánh dấu cần điều tra/sửa |
| `NO_REFERENCE` | Nguồn đã sẵn sàng, không có ứng viên phù hợp cho khóa/điều kiện áp dụng | Điều tra dữ liệu nguồn/khóa, không tự gọi dữ liệu đích sai |
| `AMBIGUOUS_REFERENCE` | Có nhiều ứng viên cùng thỏa điều kiện hoặc tham chiếu bị chồng lấn | Ngừng kết luận, xử lý chất lượng nguồn hoặc chính sách chọn version |
| `REFERENCE_NOT_READY` | Nguồn chuẩn chưa chốt hoặc chưa bảo đảm kỳ dữ liệu | Chờ, retry hoặc đánh dấu kiểm tra chưa thể hoàn tất |
| `INCOMPLETE_INPUT` | Thiếu khóa, thời gian, số tiền hay điều kiện bắt buộc để so | Ghi rule thiếu dữ liệu và nguồn cần sửa |
| `NOT_COMPARABLE` | Khác grain, đơn vị, trạng thái hoặc chưa có phép chuyển hợp lệ | Xem lại measurement contract; không tính mismatch |
| `EVALUATION_ERROR` | Lỗi kết nối, truy vấn, parser hay kiểm tra kỹ thuật | Cảnh báo hệ thống đo; không gắn nhãn lỗi nghiệp vụ |

**Lựa chọn thứ tự phân loại** phải rõ: thường kiểm tra khả năng thực thi và nguồn đã chốt, điều kiện áp dụng, dữ liệu đầu vào, số lượng nguồn tham chiếu, rồi mới so giá trị. Có thể ghi **nhiều reason flags** cho cùng dòng (thiếu ID và lệch đơn vị), nhưng cần có một `primary_outcome` nhất quán để tính chỉ số.

Một cách biểu diễn:

```mermaid
flowchart TD
    A["Bản ghi mục tiêu + snapshot"] --> B{"Đã đủ điều kiện/nguồn đã chốt?"}
    B -->|Chưa| C["REFERENCE_NOT_READY"]
    B -->|Có| D{"Khóa và trường cần so đầy đủ?"}
    D -->|Không| E["INCOMPLETE_INPUT"]
    D -->|Có| F["Đối chiếu khóa, grain, hiệu lực thời gian"]
    F --> G{"Số nguồn chuẩn phù hợp"}
    G -->|0| H["NO_REFERENCE"]
    G -->|>1| I["AMBIGUOUS_REFERENCE"]
    G -->|1| J{"Cùng ngữ nghĩa và đơn vị?"}
    J -->|Không| K["NOT_COMPARABLE"]
    J -->|Có| L{"Đạt tiêu chí so sánh?"}
    L -->|Có| M["MATCH"]
    L -->|Không| N["MISMATCH + bằng chứng độ lệch"]
```

Không gắn `EVALUATION_ERROR` vào `FAIL` chỉ vì truy vấn lỗi. Cũng không nên im lặng bỏ các bản ghi `NO_REFERENCE` rồi công bố `100% MATCH` mà không báo độ bao phủ.

## 7. Chỉ số và mẫu số: accuracy cần đi cùng coverage

Giả sử một lần chạy có **1.000 đơn thuộc tập mục tiêu**, phân loại:

| Kết quả | Số đơn |
| --- | ---: |
| `MATCH` | 882 |
| `MISMATCH` | 18 |
| `NO_REFERENCE` | 60 |
| `AMBIGUOUS_REFERENCE` | 20 |
| `REFERENCE_NOT_READY` hoặc `INCOMPLETE_INPUT` | 20 |
| **Tổng** | **1.000** |

Tập **đánh giá được (comparable)** có `882 + 18 = 900` đơn:

\[
\text{Reference comparison coverage}=
\frac{900}{1000}\times 100\%=90\%.
\]

\[
\text{Match rate on comparable}=
\frac{882}{882+18}\times100\%=98\%.
\]

Và `882/1000=88,2%` chỉ là **tỷ lệ đối tượng trong tập mục tiêu đã được xác minh là khớp**, **không đồng nghĩa tỷ lệ accuracy trên toàn bộ 1.000 đơn**. Với 100 đơn chưa có kết luận, không thể suy ra chúng đều đúng hay đều sai.

Một dashboard nên hiển thị đồng thời:

- **Target count:** số đối tượng đủ điều kiện ban đầu, theo grain đúng.
- **Comparable/evaluated count:** số đối tượng có một chứng cứ phù hợp đủ tin cậy và kết quả `MATCH` hoặc `MISMATCH`.
- **Match/mismatch count & rate:** dùng mẫu số comparable đã công bố.
- **Unverified count by reason:** `NO_REFERENCE`, `AMBIGUOUS_REFERENCE`, `NOT_COMPARABLE`, `REFERENCE_NOT_READY`, `INCOMPLETE_INPUT`, `EVALUATION_ERROR`.
- **Magnitude/severity:** mức lệch tuyệt đối, khoản tiền, độ ưu tiên nghiệp vụ; một sai lệch tiền lớn có thể cần ưu tiên dù tỷ lệ lỗi rất thấp.
- **Cutoff/reference version:** để giải thích sự thay đổi khi chạy lại.

Nếu `comparable_count = 0`, tỷ lệ match/mismatch phải là **`NULL`/không đủ căn cứ**, không tự quy về 0% hay 100%. Nếu nguồn chuẩn chỉ bao phủ một nhóm khách hàng hay một kênh, tỷ lệ match trong nhóm đó không thể ngoại suy vô điều kiện cho mọi khách hàng/kênh.

### 7.1. Độ chính xác đo được không bao gồm sai sót của nguồn chuẩn

Một tỷ lệ khớp cao vẫn phụ thuộc chất lượng chứng cứ. Nếu nguồn chuẩn mang lỗi có hệ thống, `MATCH` chỉ chứng minh hai bên **khớp nguồn đang được chọn**, không chứng minh sự thật tuyệt đối. Vì vậy nên có kiểm soát chất lượng nguồn, quy trình khiếu nại/đối soát và kiểm toán định kỳ với bằng chứng độc lập khi có thể.

## 8. Lưu bằng chứng đối chiếu có khả năng kiểm toán

Với một kết quả `MISMATCH`, ghi tối thiểu:

| Nhóm | Trường đề xuất | Ý nghĩa |
| --- | --- | --- |
| Định danh | `result_id`, `run_id`, `rule_id`, `rule_version` | Tái hiện quy tắc và lần đo |
| Đối tượng | `source_system`, `order_id`, `grain`, `dataset_snapshot_id` | Biết đối tượng nào đang bị đánh giá |
| Thời gian | `event_at`, `as_of`, `evaluated_at` | Biết dữ liệu/nguồn đã có gì ở cutoff |
| Nguồn chuẩn | `reference_source`, `reference_id`, `reference_version` | Truy vết bằng chứng có thẩm quyền |
| Ngữ nghĩa | `metric_name`, `unit`, `comparison_policy` | Xác nhận cùng đại lượng và đơn vị |
| Kết quả | `outcome`, `reason_code`, `difference` | Điều kiện pass/fail hoặc chưa xác định |
| Phạm vi lỗi | `scope_type`, `scope_key`, `window` | Xác định mức trường, bản ghi, partition hay batch |
| Hành động | `severity`, `owner`, `remediation_state` | Điều phối sửa lỗi theo rủi ro |

Một kết quả **minh họa**, không chứa dữ liệu cá nhân:

```json
{
  "result_id": "run-20261210-a:O-1008:net-settlement-v2",
  "run_id": "run-20261210-a",
  "rule_id": "DQ.PAYMENT.NET_SETTLEMENT_EQUALS_LEDGER",
  "rule_version": "2.0.0",
  "dimension": "ACCURACY",
  "dataset": "order_cashflow_snapshot",
  "dataset_snapshot_id": "orders-20261210-1200",
  "scope_type": "ROW",
  "scope_key": {"source_system": "checkout", "order_id": "O-1008"},
  "event_at": "2026-12-09T03:00:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "MISMATCH",
  "reason_code": "NET_SETTLEMENT_AMOUNT_DIFFERS",
  "metric_name": "settled_net_amount",
  "unit": "VND",
  "observed_value": "250000",
  "reference_value": "240000",
  "difference": "10000",
  "comparison_policy": "exact_vnd_integer",
  "reference_source": "approved_settlement_ledger",
  "reference_id": "settlement-ref-900",
  "reference_version": "ledger-v4"
}
```

Số tiền được lưu dạng chuỗi thập phân chính xác để tránh lỗi chuyển đổi JSON sang số dấu phẩy động ở client. Với dữ liệu có tính nhạy cảm, ưu tiên lưu `evidence_ref` có quyền truy cập thay vì đưa nguyên văn thông tin cá nhân hoặc giao dịch vào log/dashboard rộng rãi.

## 9. Thực hành PostgreSQL: đối chiếu đúng grain và hai trục thời gian

Giả sử hai bảng:

```text
order_cashflow_snapshot(
    snapshot_id TEXT,
    order_row_id BIGINT,
    source_system TEXT,
    order_id TEXT,
    order_status TEXT,
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    currency TEXT,
    settled_net_amount_vnd NUMERIC(18,0)
)

approved_settlement_ledger(
    reference_id TEXT,
    source_system TEXT,
    order_id TEXT,
    currency TEXT,
    settled_net_amount_vnd NUMERIC(18,0),
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,         -- NULL = hiệu lực mở
    recorded_from TIMESTAMPTZ,
    recorded_to TIMESTAMPTZ,      -- NULL = chưa bị supersede
    approval_status TEXT
)

settlement_period_manifest(
    source_system TEXT,
    business_date DATE,
    status TEXT,                  -- FINALIZED, OPEN, ...
    published_at TIMESTAMPTZ
)
```

**Giả định của bài thực hành:**

- Mỗi dòng trong `order_cashflow_snapshot` là **một đơn duy nhất trong snapshot bất biến**, không phải từng sự kiện thanh toán. `source_system` và `order_id` cùng tạo khóa nghiệp vụ.
- `settled_net_amount_vnd` ở hai bảng biểu diễn **cùng đại lượng**: số tiền VND ròng đã quyết toán **tính trên đơn**, sau các điều chỉnh được phê duyệt tại cutoff.
- Nguồn ledger đã được **tổng hợp đúng grain một đơn**, từ giao dịch và refund mà nghiệp vụ công nhận. Nếu ledger vẫn là các dòng giao dịch, bắt buộc aggregate đúng chính sách trước khi dùng truy vấn này.
- Ledger có lịch sử **valid time + recorded time**; trường `approval_status='APPROVED'` cho biết bản tham chiếu được dùng theo quy trình có thẩm quyền.
- Manifest ngày nghiệp vụ phải ở trạng thái `FINALIZED` trước cutoff; nếu chưa chốt, không công bố một kết quả accuracy như đã xác minh.
- Thời điểm `event_at` của bảng đơn đã được kiểm tra hợp lệ; cửa sổ được cố định theo **ngày nghiệp vụ 09/12/2026 giờ Việt Nam**.

### 9.1. SQL phân loại đối chiếu mà không làm mất trường hợp chưa xác minh

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*
    FROM order_cashflow_snapshot AS o
    CROSS JOIN params AS p
    WHERE o.snapshot_id = 'orders-20261210-1200'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
      AND o.available_at <= p.as_of
      AND o.order_status = 'SETTLED'
),
checked AS (
    SELECT
        o.*,
        COALESCE(m.manifest_ready, false) AS reference_ready,
        r.candidate_count,
        r.reference_id,
        r.reference_currency,
        r.reference_amount_vnd
    FROM scoped AS o
    CROSS JOIN params AS p
    LEFT JOIN LATERAL (
        SELECT EXISTS (
            SELECT 1
            FROM settlement_period_manifest AS x
            WHERE x.source_system = o.source_system
              AND x.business_date = DATE '2026-12-09'
              AND x.status = 'FINALIZED'
              AND x.published_at <= p.as_of
        ) AS manifest_ready
    ) AS m ON true
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS candidate_count,
            MIN(x.reference_id) AS reference_id,
            MIN(x.currency) AS reference_currency,
            MIN(x.settled_net_amount_vnd)
                AS reference_amount_vnd
        FROM approved_settlement_ledger AS x
        WHERE x.source_system = o.source_system
          AND x.order_id = o.order_id
          AND x.approval_status = 'APPROVED'
          AND x.valid_from <= o.event_at
          AND (x.valid_to IS NULL OR o.event_at < x.valid_to)
          AND x.recorded_from <= p.as_of
          AND (x.recorded_to IS NULL OR p.as_of < x.recorded_to)
    ) AS r ON true
),
classified AS (
    SELECT
        c.*,
        CASE
            WHEN NOT reference_ready
                THEN 'REFERENCE_NOT_READY'
            WHEN order_id IS NULL OR BTRIM(order_id) = ''
              OR source_system IS NULL
              OR BTRIM(source_system) = ''
              OR currency IS NULL
              OR settled_net_amount_vnd IS NULL
                THEN 'INCOMPLETE_INPUT'
            WHEN candidate_count = 0
                THEN 'NO_REFERENCE'
            WHEN candidate_count > 1
                THEN 'AMBIGUOUS_REFERENCE'
            WHEN reference_currency IS NULL
              OR reference_amount_vnd IS NULL
              OR currency <> 'VND'
              OR reference_currency <> currency
                THEN 'NOT_COMPARABLE'
            WHEN settled_net_amount_vnd = reference_amount_vnd
                THEN 'MATCH'
            ELSE 'MISMATCH'
        END AS comparison_outcome
    FROM checked AS c
)
SELECT
    order_row_id, source_system, order_id,
    comparison_outcome,
    candidate_count,
    CASE WHEN candidate_count = 1 THEN reference_id END
        AS evidence_reference_id,
    CASE WHEN candidate_count = 1
              AND comparison_outcome IN ('MATCH', 'MISMATCH')
         THEN settled_net_amount_vnd - reference_amount_vnd
    END AS difference_vnd
FROM classified
ORDER BY source_system, order_id, order_row_id;
```

**Diễn giải thiết kế:**

1. `scoped` giới hạn snapshot, **event-time window** và cutoff. Nếu bảng snapshot bị ghi đè trực tiếp, điều kiện cutoff không đủ để tái hiện dữ liệu; phải lưu lịch sử.
2. `settlement_period_manifest` là **điều kiện sẵn sàng** để phân biệt chưa chốt với thiếu bản tham chiếu. Một dòng `FINALIZED` chỉ đáng tin nếu được hệ thống chủ sở hữu công bố đúng phạm vi, không phải một cờ do chính bảng đang kiểm tra tự tạo.
3. `LEFT JOIN LATERAL` trả **đúng một hàng đếm ứng viên tham chiếu cho mỗi đơn**: không làm nhân số dòng đích khi ledger có hai ứng viên. Nếu `candidate_count > 1`, giá trị `MIN` chỉ mang ý nghĩa kỹ thuật để trả cột, **không được lấy làm bằng chứng đúng**; outcome luôn là `AMBIGUOUS_REFERENCE`.
4. Khi một nguồn chuẩn có đủ một ứng viên, phép so mới kiểm tra **cùng tiền tệ và cùng đại lượng**. Ví dụ này **không cho phép tolerance** vì VND đã chuẩn hóa số nguyên và contract yêu cầu khớp chính xác.
5. `difference_vnd` chỉ được công bố cho những dòng `MATCH`/`MISMATCH` có một nguồn phù hợp; tránh đưa một khoản lệch vô nghĩa ra dashboard khi chưa có nguồn hay tiền tệ không khớp.
6. `INCOMPLETE_INPUT` bao gồm các trường thiếu ở đích; các lý do cụ thể nên được lưu bằng các `reason_flags` để phân biệt thiếu khóa, thiếu tiền hoặc thiếu currency.

**Giới hạn cần ghi rõ:** Query giả định `snapshot_id` chứa một dòng cho mỗi đơn và `event_at` được chọn là **mốc hiệu lực nghiệp vụ thích hợp của số tiền đã quyết toán**. Nếu `event_at` là lúc tạo đơn nhưng khoản refund ghi sau, mô hình cần đổi mốc đối chiếu sang thời điểm/kỳ quyết toán có hiệu lực, hoặc aggregate ledger với quy tắc đến cutoff đã được phê duyệt. **Không tái sử dụng truy vấn như công thức chung cho mọi loại ledger.**

### 9.2. Tổng hợp coverage và tỷ lệ sai lệch từ kết quả

Khi CTE `classified` ở trên được dùng làm nguồn, có thể thay SELECT cuối bằng:

```sql
SELECT
    COUNT(*) AS target_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'MATCH'
    ) AS matched_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'MISMATCH'
    ) AS mismatched_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'NO_REFERENCE'
    ) AS no_reference_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'REFERENCE_NOT_READY'
    ) AS reference_not_ready_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'INCOMPLETE_INPUT'
    ) AS incomplete_input_count,
    COUNT(*) FILTER (
        WHERE comparison_outcome = 'NOT_COMPARABLE'
    ) AS not_comparable_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE comparison_outcome IN ('MATCH', 'MISMATCH')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS comparison_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE comparison_outcome = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE comparison_outcome IN ('MATCH', 'MISMATCH')
            ), 0
        ), 2
    ) AS match_pct_on_comparable
FROM classified;
```

**Quan trọng:** `classified` ở đây là CTE được định nghĩa tại truy vấn 9.1, **không phải bảng có sẵn**. Nếu lưu kết quả vào bảng theo `run_id` và `rule_version`, tổng hợp từ bảng đó phải lọc đúng lần đo, snapshot và grain; chạy lại nhiều lần mà không khử trùng kết quả sẽ làm sai tỷ lệ. Tỷ lệ coverage và match khi mẫu số 0 nên để `NULL`.

### 9.3. Phát hiện lịch sử tham chiếu chồng lấn

Nếu một đơn có nhiều bản tham chiếu cùng hiệu lực tại cùng snapshot, phép so sánh không thể lựa chọn tùy tiện. Có thể kiểm tra overlap ở các bản đã được duyệt trong cùng thời gian ghi nhận:

```sql
SELECT
    a.source_system,
    a.order_id,
    a.reference_id AS reference_a,
    b.reference_id AS reference_b
FROM approved_settlement_ledger AS a
JOIN approved_settlement_ledger AS b
  ON b.source_system = a.source_system
 AND b.order_id = a.order_id
 AND b.reference_id > a.reference_id
WHERE a.approval_status = 'APPROVED'
  AND b.approval_status = 'APPROVED'
  AND a.valid_from < COALESCE(
      b.valid_to, 'infinity'::timestamptz
  )
  AND b.valid_from < COALESCE(
      a.valid_to, 'infinity'::timestamptz
  )
  AND a.recorded_from < COALESCE(
      b.recorded_to, 'infinity'::timestamptz
  )
  AND b.recorded_from < COALESCE(
      a.recorded_to, 'infinity'::timestamptz
  );
```

Điều kiện trên xem hai khoảng thời gian hiệu lực **và** hai khoảng phiên bản ghi nhận có giao nhau hay không (giả định đầu mút hợp lệ và ID tham chiếu duy nhất, so được theo `>`). Nếu bảng có `valid_to <= valid_from` hoặc `recorded_to <= recorded_from` thì cần kiểm tra riêng; một bản ghi có khoảng rỗng không thể là nguồn chuẩn đúng. Hệ thống thực tế nên ràng buộc tính duy nhất/không chồng lấn ở điểm ghi nguồn khi nền tảng hỗ trợ.

## 10. Thực hành Java 17: đối chiếu với số thập phân chính xác

Java phù hợp cho rule engine, consumer và job đối soát. Ví dụ dưới đây minh họa contract: mỗi giao dịch đích có một khóa (`sourceSystem`, `orderId`), một mốc nghiệp vụ, tiền VND nguyên, và danh sách bản ghi nguồn được lọc hai trục thời gian. Đầu vào tham chiếu trong ví dụ phải được bảo đảm có trạng thái `APPROVED` từ tầng truy xuất.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class AccuracyReconciliation {
    enum Outcome {
        MATCH, MISMATCH, NO_REFERENCE, AMBIGUOUS_REFERENCE,
        REFERENCE_NOT_READY, INCOMPLETE_INPUT, NOT_COMPARABLE
    }

    record OrderFact(
        String sourceSystem, String orderId,
        String currency, BigDecimal settledNetVnd,
        Instant businessAt
    ) {}

    record ReferenceFact(
        String referenceId, String sourceSystem, String orderId,
        String currency, BigDecimal settledNetVnd,
        Instant validFrom, Instant validTo,
        Instant recordedFrom, Instant recordedTo
    ) {}

    record Result(
        Outcome outcome, String referenceId, BigDecimal differenceVnd
    ) {}

    static boolean inHalfOpen(
        Instant t, Instant start, Instant endExclusive
    ) {
        return t != null && start != null && !t.isBefore(start)
            && (endExclusive == null || t.isBefore(endExclusive));
    }

    static Result compare(
        OrderFact order, List<ReferenceFact> references,
        Instant asOf, boolean referenceFinalized
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(references);
        Objects.requireNonNull(asOf);

        if (!referenceFinalized) {
            return new Result(Outcome.REFERENCE_NOT_READY, null, null);
        }
        if (order.sourceSystem() == null
                || order.sourceSystem().isBlank()
                || order.orderId() == null || order.orderId().isBlank()
                || order.currency() == null
                || order.settledNetVnd() == null
                || order.businessAt() == null) {
            return new Result(Outcome.INCOMPLETE_INPUT, null, null);
        }

        List<ReferenceFact> candidates = references.stream()
            .filter(Objects::nonNull)
            .filter(r -> Objects.equals(r.sourceSystem(), order.sourceSystem())
                && Objects.equals(r.orderId(), order.orderId())
                && inHalfOpen(
                    order.businessAt(), r.validFrom(), r.validTo())
                && inHalfOpen(
                    asOf, r.recordedFrom(), r.recordedTo()))
            .toList();

        if (candidates.isEmpty()) {
            return new Result(Outcome.NO_REFERENCE, null, null);
        }
        if (candidates.size() != 1) {
            return new Result(Outcome.AMBIGUOUS_REFERENCE, null, null);
        }

        ReferenceFact ref = candidates.get(0);
        if (!"VND".equals(order.currency())
                || !Objects.equals(order.currency(), ref.currency())
                || ref.settledNetVnd() == null
                || ref.referenceId() == null) {
            return new Result(Outcome.NOT_COMPARABLE, null, null);
        }

        BigDecimal difference =
            order.settledNetVnd().subtract(ref.settledNetVnd());
        return new Result(
            difference.compareTo(BigDecimal.ZERO) == 0
                ? Outcome.MATCH : Outcome.MISMATCH,
            ref.referenceId(),
            difference
        );
    }

    public static void main(String[] args) {
        Instant eventAt = Instant.parse("2026-12-09T03:00:00Z");
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");
        OrderFact order = new OrderFact(
            "checkout", "O-1008", "VND",
            new BigDecimal("250000"), eventAt
        );
        ReferenceFact ref = new ReferenceFact(
            "settlement-ref-900", "checkout", "O-1008", "VND",
            new BigDecimal("240000"),
            Instant.parse("2026-12-09T00:00:00Z"), null,
            Instant.parse("2026-12-09T23:00:00Z"), null
        );
        Result result = compare(order, List.of(ref), asOf, true);
        System.out.println(result.outcome());      // MISMATCH
        System.out.println(result.differenceVnd()); // 10000
    }
}
```

**Vì sao dùng `BigDecimal`?** Các số thập phân tiền tệ cần tránh lỗi nhị phân của `double`. Với hợp đồng yêu cầu tiền VND nguyên, dùng `NUMERIC(18,0)` / `BigDecimal` và so bằng `compareTo`. `BigDecimal.equals` có thể phân biệt các giá trị có khác thang (`1.0` và `1.00`), nên `compareTo` thích hợp cho so **giá trị số** trong ví dụ. Nếu cần kiểm tra **số chữ số thập phân** như một điều kiện validity, đó là rule khác.

**Giới hạn của mã minh họa:** Input `references` phải là các bản `APPROVED` ở cùng phạm vi dữ liệu; trong ứng dụng thật nên truy xuất theo khóa bằng index/truy vấn để tránh quét toàn bộ ledger cho từng đơn. Mã chưa kiểm tra khoảng thời gian tự mâu thuẫn hoặc trạng thái nguồn không hợp lệ; đó là các rule quản trị nguồn cần có trước. Không dùng giá trị `referenceFinalized=true` chỉ vì bảng trả dữ liệu: cờ này phải xuất phát từ **manifest được kiểm chứng**.

## 11. Những kết quả sai lệch thường là lỗi của phép đo

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Nhiều `NO_REFERENCE` cùng một ngày | Nguồn chuẩn chưa nạp đủ, sai cutoff, thiếu khóa | Kiểm tra manifest, trạng thái chốt, danh sách nguồn kỳ vọng |
| Chỉ có mismatch ở một kênh | Khác mapping đơn vị, mã nguồn hoặc version API | Profiling theo `source_system`/`channel` và lịch phát hành |
| Một đơn thành nhiều dòng sau JOIN | Reference chứa nhiều version hoặc giao dịch con | Kiểm tra grain, cardinality và khoảng thời gian hiệu lực |
| Sai lệch toàn bộ bằng một hệ số 1.000 | Đơn vị nghìn VND bị so với VND | Xác minh data contract và metadata đơn vị |
| Lệch vài đơn vị lẻ lặp lại | Quy tắc rounding/thuế/discount khác nhau | Đối soát công thức theo invoice/ledger; không tự nâng tolerance |
| Mismatch tăng sau backfill | Dữ liệu/chứng cứ đã cập nhật quá khứ | So `snapshot_id`, `reference_version` và cutoff trước/sau |
| Match 100% nhưng không đáng tin | Nguồn chuẩn là bản sao từ dataset cần kiểm tra | Truy vết lineage và lấy bằng chứng độc lập |
| Một số bản ghi không có khóa đối chiếu | Khóa trống hoặc ID bị chuyển đổi làm mất số 0 đầu | Kiểm tra quy tắc chuẩn hóa khóa và nguồn gốc |
| Mismatch ở bước đối soát tài chính nhưng báo cáo giao dịch đúng | Không cùng nghĩa gross/net, refund hay kỳ kế toán | Chốt đúng thuộc tính, grain và kỳ hiệu lực trước so |
| Reference trả hai giá trị hợp lệ tại cùng as-of | Nguồn chuẩn có lịch sử chồng lấn hoặc xung đột | `AMBIGUOUS_REFERENCE`, chuyển cho owner reference sửa |

Không chọn cách “sửa dữ liệu cho khớp nguồn” ngay khi thấy `MISMATCH`. Nguyên nhân có thể nằm ở **đích sai**, **nguồn tham chiếu sai**, **khóa nối sai**, **quy tắc so sánh sai** hoặc **thiếu ngữ cảnh thời gian**. Hành động sửa phải dựa trên điều tra chứ không chỉ dựa vào độ lệch.

## 12. Từ mismatch đến xử lý bản ghi lỗi và giám sát pipeline

Một kết quả đối chiếu nên được liên kết với quy trình:

```mermaid
flowchart TD
    A["Snapshot mục tiêu + manifest chuẩn"] --> B["Kiểm tra nguồn và điều kiện so"]
    B --> C["Join theo khóa, grain, valid & recorded time"]
    C --> D["Ghi outcome + reference evidence"]
    D --> E["Metrics: match rate + coverage + unverified"]
    D --> F{"Outcome / rủi ro?"}
    F -->|MISMATCH nghiêm trọng| G["Cách ly tác vụ rủi ro cao + đối soát"]
    F -->|NO_REFERENCE / AMBIGUOUS| H["Điều tra source/reference và khóa"]
    F -->|REFERENCE_NOT_READY| I["Chờ chốt / retry theo SLA"]
    F -->|MATCH| J["Tiếp tục với bằng chứng"]
    G --> K["Xác minh sự thật, sửa nguồn thích hợp"]
    H --> K
    I --> K
    K --> L["Backfill/re-evaluate snapshot mới có version"]
    E --> M["Dashboard / alert / quality SLO"]
```

### 12.1. Quarantine phải có phạm vi

Một bản ghi `MISMATCH` ở thuộc tính tiền đã quyết toán có thể cần giữ khỏi **bước báo cáo tài chính** cho đến khi xác minh, nhưng không nhất thiết xóa toàn bộ đơn khỏi hệ thống đặt hàng. Một `NO_REFERENCE` có thể được đưa vào hàng đợi chờ nguồn chuẩn cập nhật, không tự gắn là “đơn sai”.

Một hồ sơ cần giữ: `record_key`, `rule_id/version`, `outcome`, `reason_code`, `amount_difference`, `reference_id`, `source_snapshot_id`, `as_of`, `owner`, `remediation_state` và liên kết evidence bảo mật. Khi đã sửa và chạy lại, giữ **kết quả cũ** như lịch sử; `PASS` mới không xóa sự thật rằng tại cutoff trước đó đã có sai lệch.

### 12.2. Cảnh báo đúng bản chất

Các tín hiệu hữu ích:

- **Mismatch amount sum:** tổng trị tuyệt đối của các khoản lệch trong tập comparable, dùng đúng đơn vị và không đếm lặp.
- **Mismatch rate:** `MISMATCH / (MATCH + MISMATCH)`, kèm số đối tượng so được.
- **Reference coverage:** comparable / target, theo từng nguồn/kỳ và cờ manifest.
- **Ambiguous reference count:** phát hiện lỗi lịch sử nguồn chuẩn.
- **Reference readiness lag:** nguồn chuẩn công bố chậm so với SLA.
- **Reconciliation revision count:** số cửa sổ/snapshot phải công bố lại vì late data hoặc đổi quy tắc.
- **Quarantine backlog & aging:** số trường hợp chưa được xử lý và thời gian tồn.

Một ngưỡng `mismatch rate <= 1%` không phải tiêu chuẩn mặc định. Với chuyển tiền, một sai lệch nhỏ nhưng có giá trị lớn có thể cần chặn; với dữ liệu mô tả không trọng yếu, có thể tiếp tục có cờ. Chủ sở hữu nghiệp vụ cần xác định mức rủi ro và SLO phù hợp.

## 13. Bài tập tổng hợp

Hệ thống thương mại điện tử có bảng `order_cashflow_snapshot` chứa **1.000 đơn đã báo quyết toán**, trong khi ledger cuối kỳ là nguồn chuẩn đã được phê duyệt. Khi chạy đối chiếu, có:

- 882 đơn `MATCH`.
- 18 đơn `MISMATCH`.
- 60 đơn không có ID tương ứng dù ledger đã chốt.
- 20 đơn có từ hai tham chiếu cùng hiệu lực.
- 20 đơn chưa xác minh được vì thiếu khóa hoặc ngữ cảnh đầu vào.

**Yêu cầu:**

1. Tính **comparison coverage** và **match rate trên tập so được**. Giải thích vì sao `882/1.000` không được gọi là “accuracy rate toàn bộ dataset”.
2. Với một đơn có `gross_amount=250000` và ledger `settled_net_amount=240000` do hoàn 10000, bạn có được gắn `MISMATCH` ngay không? Cần chốt lại đại lượng và phép so nào?
3. Một đơn có hai dòng ledger `100000` và `150000`. Có nên so từng dòng với `250000` ở bảng đơn? Nếu không, phải thay đổi grain thế nào?
4. Ledger đã hoàn chỉnh cuối ngày, nhưng một bản điều chỉnh hồi tố được ghi ngày 12/12 cho giao dịch 09/12. Hai kết quả đánh giá as-of trưa 10/12 và trưa 13/12 có được khác nhau không? Những trường version nào phải lưu?
5. Hai hệ thống cùng có `order_id=123`, nhưng thuộc hai tenant khác nhau. Cách sửa khóa nối là gì? Nếu phải dùng fuzzy matching, kết quả trước khi con người xác minh nên mang trạng thái gì?
6. Thiết kế bảng kết quả gồm `rule_id`, `rule_version`, `record_key`, `comparison_outcome`, `reason_code`, `reference_id`, `as_of`, `source_snapshot_id`, `difference` và `remediation_state`.
7. Đề xuất một cảnh báo cho trường hợp `AMBIGUOUS_REFERENCE` tăng mạnh ở đúng một nguồn sau phát hành phiên bản mới; phân biệt lỗi dữ liệu nguồn với lỗi của pipeline đối chiếu.
8. Nếu chưa có manifest chứng minh ledger đã chốt, có được gắn `NO_REFERENCE` và tính mẫu số 900 ngay không? Giải thích.

**Gợi ý tự kiểm:**

- `comparison coverage=900/1.000=90%`; `match rate on comparable=882/900=98%`.
- Lệch giữa **gross** và **net** chưa chứng minh lỗi accuracy; phải định nghĩa cùng đại lượng hoặc phép biến đổi được duyệt.
- Với nhiều giao dịch, cần aggregate theo đúng khóa/kỳ và quy tắc net/refund trước khi đối chiếu đơn.
- Cập nhật hồi tố có thể khiến snapshot mới khác snapshot cũ; phải giữ **valid-time, recorded-time, reference version và as-of**.
- Tenant/source là phần của khóa nếu `order_id` không duy nhất toàn hệ thống; fuzzy match chưa xác nhận chỉ là **ứng viên**.
- Nếu ledger chưa có bằng chứng đã chốt, nhóm thiếu đối chiếu phải được xem là **REFERENCE_NOT_READY** hoặc chưa đủ điều kiện, không tự tạo 60 `NO_REFERENCE` như sự thật chắc chắn.

## Checklist thiết kế kiểm tra accuracy có thể vận hành

- [ ] Xác định thuộc tính và khẳng định thực tế cần kiểm chứng; phân biệt accuracy với validity/consistency.
- [ ] Chọn nguồn có thẩm quyền **theo từng thuộc tính, ngữ nghĩa, vùng và mục đích**.
- [ ] Kiểm tra lineage của nguồn chuẩn để tránh đối chiếu vòng lặp với bản sao.
- [ ] Chốt grain, khóa nối, tenant/source, đơn vị, currency, trạng thái và công thức net/gross.
- [ ] Đối chiếu theo **event/effective time** và **recorded/as-of time**, dùng khoảng `[start,end)`.
- [ ] Có manifest/readiness để phân biệt nguồn chưa chốt với không tìm thấy tham chiếu.
- [ ] Xử lý `NO_REFERENCE`, `AMBIGUOUS_REFERENCE`, `INCOMPLETE_INPUT`, `NOT_COMPARABLE` riêng.
- [ ] Dùng `NUMERIC`/`BigDecimal` và tolerance đã phê duyệt; không tự làm tròn để che mismatch.
- [ ] Kiểm tra tính duy nhất của reference; không để `JOIN` many-to-many nhân các bản ghi đích.
- [ ] Công bố `target_count`, `comparable_count`, coverage và tỷ lệ match/mismatch cùng số lượng.
- [ ] Lưu bằng chứng có ID, version, cutoff, phép so và chênh lệch; bảo vệ dữ liệu nhạy cảm.
- [ ] Không tự ghi đè giá trị đích cho khớp nguồn khi chưa điều tra nguyên nhân.
- [ ] Cách ly đúng bước nghiệp vụ, xử lý retry/backfill idempotent và lưu lịch sử sửa đổi.
- [ ] Giám sát nguồn chuẩn, độ trễ, lỗi khóa/đơn vị, nhóm không thể đánh giá và mức tiền bị lệch.

## Ghi nhớ

**Đối chiếu với nguồn chuẩn có thẩm quyền** không phải phép `JOIN` rồi so hai cột bất kỳ. Cần xác định **nguồn nào có quyền xác nhận thuộc tính nào, khóa và grain nào thực sự tương đương, giá trị có cùng ngữ nghĩa/đơn vị và có hiệu lực tại thời điểm nào**. Một `MATCH` chỉ có ý nghĩa khi bằng chứng độc lập và đủ tin cậy; một `MISMATCH` cần điều tra; một `NO_REFERENCE` hoặc `AMBIGUOUS_REFERENCE` không tự chứng minh bản ghi đích sai. Trong **DATA_QUALITY**, phép đo accuracy đáng tin phải ghi cả **tỷ lệ khớp trên tập đánh giá được**, **độ bao phủ đối chiếu** và **nguồn gốc bằng chứng**, để SQL/Java hỗ trợ quyết định nghiệp vụ chính xác thay vì tạo ra cảm giác an toàn giả từ một tỷ lệ đẹp.
