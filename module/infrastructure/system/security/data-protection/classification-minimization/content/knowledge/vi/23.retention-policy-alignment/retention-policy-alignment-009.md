# Anonymization rule

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **anonymization rule (quy tắc ẩn danh hóa)** và mối quan hệ của nó với **retention policy**: khi hết mục đích lưu thông tin nhận dạng, hệ thống cần quyết định xóa, giảm dữ liệu, tổng hợp, ẩn danh hóa được kiểm chứng hoặc tiếp tục lưu theo nghĩa vụ hợp lệ.
- Phân biệt **anonymization** với **masking, redaction, pseudonymization, tokenization, hashing, encryption, aggregation** và **de-identification**, tránh tuyên bố dữ liệu đã ẩn danh chỉ vì không còn tên.
- Xác định **direct identifiers, quasi-identifiers, sensitive attributes, linkage keys**, bản dẫn xuất và bối cảnh bên nhận để đánh giá khả năng nhận dạng, liên kết, suy luận.
- Thiết kế quy tắc **kích hoạt theo purpose, retention trigger, scope, output schema, recipient và threat model**, có người chịu trách nhiệm và điều kiện phê duyệt.
- Áp dụng **suppression, generalization, aggregation, sampling, noise có phân tích rủi ro**; hiểu giới hạn của k-anonymity, l-diversity, t-closeness và differential privacy.
- Thiết kế workflow **review → transform → validate → release → delete/restrict sources and copies → monitor**, không làm hỏng dữ liệu còn cần cho nghiệp vụ/đối soát hợp lệ.
- Kiểm tra việc ẩn danh hóa ở database, ETL/BI, API/export, log, backup, processor, AI/OCR/RAG và test/staging; xử lý bản sao, retention và sự thay đổi rủi ro theo thời gian.
- Viết metadata policy YAML, mã Python minh họa, bảng kiểm thử và case study triển khai an toàn với dữ liệu giả.

Bài nằm trong chương **Retention liên kết** thuộc mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng đến kiểm kê, phân loại, gắn nhãn dữ liệu nhạy cảm, xác định mục đích/phạm vi chia sẻ và thực hành masking, giảm thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu thử nghiệm trong toàn bộ vòng đời. **Anonymization rule** là một phần quan trọng của việc liên kết retention: nếu một mục đích chỉ còn cần thông tin thống kê, hệ thống không nên tiếp tục giữ hoặc chia sẻ bản ghi nhận dạng cá nhân chỉ vì trước đây chúng đã được thu.

## 1. Anonymization rule là gì?

**Anonymization rule** là một quy tắc quản trị và kỹ thuật xác định **khi nào, với dữ liệu nào, cho mục đích và bên nhận nào, dùng biến đổi nào, kiểm tra rủi ro ra sao và được phép công bố hoặc tiếp tục lưu kết quả trong phạm vi nào** nhằm giảm khả năng liên hệ dữ liệu tới một cá nhân đến mức đáp ứng tiêu chí ẩn danh được áp dụng.

Quy tắc phải cụ thể hơn một câu như:

> “Sau 90 ngày, xóa họ tên và coi dữ liệu là anonymous.”

Câu này bỏ qua email, số điện thoại, địa chỉ, thời gian, tọa độ, mã khách hàng, tổ hợp sự kiện hiếm, khóa liên kết, dữ liệu ở hệ thống khác và quyền truy cập của bên nhận. **Thời hạn 90 ngày trong ví dụ không phải thời hạn khuyến nghị hay yêu cầu pháp lý**; vấn đề là logic xác nhận ẩn danh chưa đầy đủ.

Một quy tắc có chất lượng nên mô tả:

1. **Purpose:** output còn cần để làm gì, ví dụ thống kê số ticket theo tuần?
2. **Input:** loại tài sản, trường, nhãn, nguồn, phân vùng/tenant nào?
3. **Trigger:** tại sao xử lý lúc này, ví dụ mục đích tác nghiệp đã kết thúc hoặc policy retention tới hạn?
4. **Transformation:** loại trường, tổng hợp, làm thô, bỏ ngoại lệ, áp cơ chế thống kê nào?
5. **Adversary/recipient:** ai có thể nhận output; họ có nguồn phụ hoặc quyền truy cập dữ liệu nào?
6. **Risk criteria:** tiêu chí không cho nhận dạng, liên kết hoặc suy luận vượt mức chấp nhận là gì?
7. **Validation:** ai và công cụ nào đánh giá trước khi release? Dữ liệu thực tế có thỏa không?
8. **Lifecycle:** xử lý source, mapping, cache, backup, log và processor copies ra sao?
9. **Governance:** owner, reviewer, policy version, hồ sơ quyết định và lịch đánh giá lại?
10. **Fallback:** nếu output không đạt tiêu chí thì không release, hoặc chuyển sang xóa/giữ hạn chế theo policy.

**Không được đánh đồng “đã chạy thuật toán ẩn danh” với “kết quả đã được chứng minh không còn có thể nhận dạng”.** Tiêu chí đánh giá phụ thuộc dữ liệu, bối cảnh, người nhận, kỹ thuật và quy định áp dụng.

## 2. Vì sao anonymization rule phải liên kết retention?

**Retention policy** trả lời: dữ liệu được giữ để phục vụ mục đích/nghĩa vụ nào và đến khi nào?

**Anonymization rule** trả lời: khi không còn cần giữ thông tin ở mức nhận dạng, liệu có một **sản phẩm dữ liệu đã giảm khả năng nhận dạng** còn cần cho mục đích riêng được duyệt hay không, và liệu việc biến đổi có đạt điều kiện công bố/lưu hay không?

Hai quy tắc không thể tách rời:

- Một dữ liệu **chưa hết mục đích tác nghiệp** có thể cần lưu có kiểm soát, không thể tự ẩn danh rồi làm mất khả năng xử lý giao dịch.
- Một dữ liệu **đã hết mục đích và không có lý do tiếp tục giữ** nên được xử lý xóa/giảm phù hợp; không mặc định tạo một bản “anonymous” để giữ mãi.
- Nếu **mục đích phân tích tổng hợp độc lập** đã được đánh giá và dữ liệu có thể biến đổi đáp ứng tiêu chí, tổ chức có thể cân nhắc giữ bản output tương ứng, đồng thời xử lý bản nhận dạng cũ theo retention.
- Khi **nghĩa vụ giữ chứng cứ** còn hiệu lực, hệ thống có thể phải giữ bản nguồn trong vùng hạn chế; một bản aggregate không thay thế chứng cứ đó nếu không được phép.
- Nếu **kỹ thuật không thể ẩn danh đến mức cần**, không được đổi nhãn cho qua; có thể phải xóa, hạn chế quyền hoặc không công bố.

### Sơ đồ quyết định

```mermaid
flowchart TD
  A["Retention/purpose event được xác minh"] --> B["Inventory: nguồn, nhãn, owner, bản sao"]
  B --> C{"Còn mục đích/nghĩa vụ giữ bản nhận dạng?"}
  C -- "Có" --> D["Giữ đúng scope/thời hạn, giới hạn quyền; review lại"]
  C -- "Không" --> E{"Có purpose độc lập cần một output giảm định danh?"}
  E -- "Không" --> F["Xóa/hạn chế theo chính sách và đối soát bản sao"]
  E -- "Có" --> G["Thiết kế anonymization rule + threat model"]
  G --> H["Transform trong vùng an toàn"]
  H --> I{"Risk assessment + output checks đạt?"}
  I -- "Không" --> J["Không release; điều chỉnh hoặc xóa"]
  I -- "Có" --> K["Phê duyệt output/scope/bên nhận"]
  K --> L["Release đúng contract; xử lý source và mapping theo retention"]
  L --> M["Theo dõi thay đổi bối cảnh và rủi ro tái định danh"]
  D --> N["Đến lần review/expiry tiếp theo"]
  N --> B
```

**Một quyết định “KEEP_ANONYMIZED_OUTPUT” không cho phép tự động “KEEP_RAW_SOURCE_FOREVER”.** Source và output phải có tài sản, mục đích, nhãn, quyền và vòng đời riêng.

## 3. Phân biệt các phép biến đổi dễ bị nhầm

| Kỹ thuật | Thao tác | Điều **không được suy ra** |
| --- | --- | --- |
| **Masking** | Che một phần khi hiển thị, ví dụ `***1234` | Bản gốc có thể còn ở DB hoặc API; không tự ẩn danh |
| **Redaction** | Loại nội dung khỏi bản chia sẻ, tài liệu hoặc phản hồi | Có thể còn text layer, metadata, file nhúng hoặc bản cũ |
| **Pseudonymization** | Thay định danh bằng một mã/token có thể liên kết theo cơ chế nào đó | Mã vẫn có thể liên kết một người; không mặc nhiên anonymous |
| **Tokenization** | Dùng token và kho mapping/khả năng tra ngược | Vault, mapping, quyền tra và token ổn định là rủi ro riêng |
| **Hashing** | Biến đầu vào thành digest | Hash email, số điện thoại hoặc ID dễ đoán không tự ẩn danh |
| **Encryption** | Chỉ người có khóa phù hợp mới giải mã | Người nhận có khóa vẫn thấy dữ liệu; ciphertext không giải quyết mọi liên kết |
| **Generalization** | Làm thô dữ liệu: tuổi → nhóm tuổi, ngày → tháng | Tổ hợp các trường vẫn có thể duy nhất |
| **Suppression** | Bỏ giá trị, hàng, nhóm hoặc đặc điểm quá hiếm | Các phần còn lại vẫn có thể cho suy luận |
| **Aggregation** | COUNT, SUM, AVG theo nhóm | Nhóm nhỏ, nhiều truy vấn khác nhau có thể tiết lộ cá nhân |
| **Noise/statistical disclosure control** | Thêm nhiễu hoặc giới hạn truy vấn | Chất lượng bảo vệ phụ thuộc cơ chế và thông số, không phải chỉ “có nhiễu” |
| **Differential privacy** | Cơ chế định lượng ảnh hưởng của một bản ghi tới output theo định nghĩa toán học | Không tự có chỉ vì thêm nhiễu; cần budget, sensitivity, composition, threat model |
| **Anonymization** | Quy trình/công nhận giảm khả năng định danh đến tiêu chí áp dụng | Không có cam kết tuyệt đối vĩnh viễn; cần xét lại khi môi trường thay đổi |
| **Deletion/erasure** | Loại giá trị hoặc làm mất khả năng truy cập theo phạm vi xóa | Một lệnh DELETE không xóa mọi backup, replica và dữ liệu đã chia sẻ |

**Pseudonymized data thường vẫn cần được xử lý như dữ liệu có khả năng liên quan tới cá nhân.** Nếu còn bảng mapping hoặc khóa có thể dùng để nối ngược, tuyệt đối không gọi đơn thuần là “đã vô danh” chỉ dựa trên việc trường `name` không còn.

### Ví dụ: thay email bằng SHA-256

```text
email: sample@example.test
sha256(email): <deterministic-digest>
```

Một hash xác định cho cùng email cho cùng digest; nếu miền giá trị có thể đoán được, người khác có thể thử danh sách email và đối chiếu digest. Ngay cả khi không khôi phục email, một digest lặp lại giữa nhiều dataset vẫn cho phép **liên kết hoạt động**. Salt/HMAC có thể hỗ trợ bảo vệ trong một số thiết kế **pseudonymization**, nhưng **không tự biến output thành anonymous** và vẫn cần đánh giá khóa, quyền và nguồn phụ.

## 4. Anonymity phụ thuộc bối cảnh và khả năng liên kết

Một dataset không có tên có thể vẫn nhận dạng được khi kết hợp các thuộc tính khác.

Ví dụ các cột:

```text
age, district, job_title, event_timestamp, outcome
```

Một tổ hợp tuổi rất cao, phường nhỏ, nghề hiếm và thời điểm sự kiện có thể đủ để suy ra cá nhân bằng thông tin công khai. Thậm chí nếu bảng không có `user_id` hoặc `phone`, output vẫn có nguy cơ nhận dạng.

### Ba loại thông tin cần kiểm kê

1. **Direct identifiers:** tên, số định danh, email, điện thoại, ID tài khoản công khai, ảnh chân dung hoặc định danh khác có thể trực tiếp chỉ tới người trong bối cảnh.
2. **Quasi-identifiers:** tuổi/ngày sinh, vị trí, nghề nghiệp, thời gian, chuỗi hành vi, đặc trưng thiết bị, thông tin hiếm; mỗi trường có thể không định danh riêng nhưng **kết hợp** thì có.
3. **Sensitive attributes:** thông tin mà việc suy ra có thể gây ảnh hưởng, ví dụ trạng thái giao dịch hoặc dữ liệu thuộc nhóm đặc biệt, tùy bối cảnh.

Một field có thể vừa là quasi-identifier vừa là sensitive attribute. Phân loại mang tính **ngữ cảnh, purpose, quyền người nhận và dữ liệu bổ trợ**, không phải một danh mục bất biến.

### Những câu hỏi đánh giá

- Bên nhận có sẵn **CRM, bảng mapping, dữ liệu công khai, dữ liệu mua từ nguồn khác** hoặc biết trước một số người trong dataset không?
- ID có ổn định qua nhiều bộ dữ liệu hay nhiều kỳ xuất không?
- Có tập con rất nhỏ hoặc record với tổ hợp đặc điểm duy nhất không?
- Có thông tin về thời gian/vị trí quá chính xác không?
- Có thể dùng **differencing** hai bản báo cáo để suy ra một người được thêm/bớt?
- Có thể liên kết các nhóm nhỏ hoặc truy vấn nhiều lần để thu được giá trị nhạy cảm không?
- Bên nhận là nhóm nội bộ có quyền hạn chế hay **đăng công khai** cho bất kỳ ai?
- Kỹ thuật và dữ liệu bổ trợ có thể thay đổi trong tương lai không?

**Phạm vi công bố càng rộng, khả năng kiểm soát bên nhận càng thấp, đánh giá càng cần thận trọng.** Một dataset chỉ dùng trong vùng kiểm soát không được tự động công bố rộng chỉ vì từng qua bước masking.

## 5. Thiết kế threat model trước khi chọn kỹ thuật

**Threat model cho ẩn danh hóa** mô tả ai có thể cố nhận dạng hoặc suy luận và họ có thể sở hữu những nguồn thông tin nào. Không nhất thiết là kẻ tấn công mạng; một người phân tích hợp lệ nhưng tò mò hoặc đối tác có dữ liệu phụ cũng có thể vô tình hoặc cố ý liên kết.

| Thành phần | Ví dụ cần mô tả |
| --- | --- |
| **Audience/recipient** | Nhân viên BI, đối tác, nhà nghiên cứu, người dùng công khai |
| **Access scope** | Chỉ xem dashboard, download dataset, query ad-hoc hoặc API lặp |
| **Auxiliary data** | Dataset công khai, CRM, bảng đơn hàng, danh bạ hoặc các đợt export trước |
| **Identifier surfaces** | ID, rare event, timestamp, geolocation, free-text, hình/âm thanh |
| **Possible attacks** | Singling out, linkability, inference, membership, differencing |
| **Success criteria** | Khi nào khả năng nhận dạng được xem là không chấp nhận được? |
| **Controls beyond transformation** | Access, query restriction, rate limit, contracts, audit, release review |
| **Residual risks** | Kỹ thuật chưa đánh giá, dữ liệu phụ mới, kết hợp dataset hoặc model |

Các đánh giá rủi ro nên có **người phê duyệt được ủy quyền và bằng chứng**, tránh một developer tự kết luận “anonymous” chỉ từ một test trên vài dòng dữ liệu.

### Ba vấn đề thường được xem xét

- **Singling out:** có thể tách một người hoặc một thực thể duy nhất ra khỏi tập không?
- **Linkability:** có thể nối những record/tập dữ liệu liên quan cùng một người không?
- **Inference:** có thể suy ra thông tin về một người dù không biết tên hoặc chỉ biết một phần bối cảnh không?

Một rule phải xem xét cả ba thay vì chỉ kiểm tra rằng `name` và `email` đã được xóa.

## 6. K-anonymity: hữu ích nhưng không phải giấy chứng nhận ẩn danh

**k-anonymity** thường được mô tả trên một bảng dữ liệu: với tập quasi-identifier đã chọn, mỗi tổ hợp giá trị có mặt ở ít nhất **k** bản ghi trong dataset.

Ví dụ giả lập sau khi tổng quát hóa:

| Age band | Region | Số bản ghi | Kết quả với k = 5 |
| --- | --- | ---: | --- |
| 20–29 | Khu vực A | 8 | Đạt điều kiện kích thước nhóm đã kiểm |
| 30–39 | Khu vực A | 5 | Đạt điều kiện kích thước nhóm đã kiểm |
| 60–69 | Khu vực C | 1 | Không đạt; cần ẩn/bỏ/làm thô thêm |
| 40–49 | Khu vực B | 3 | Không đạt; cần ẩn/bỏ/làm thô thêm |

Đây chỉ là **phép minh họa điều kiện nhóm**, không là bằng chứng toàn bộ dataset có thể công bố an toàn. Bộ quasi-identifier được chọn có thể bỏ sót nghề hiếm, ngày sự kiện hoặc chuỗi hành vi; người nhận có thể sử dụng nguồn khác.

### Giới hạn của k-anonymity

- Nếu năm người trong một nhóm đều có cùng thuộc tính nhạy cảm, bên nhận có thể suy ra thuộc tính đó về thành viên đã biết.
- Tập dataset khác có thể làm giảm mức mơ hồ.
- Nếu nhiều bản ghi là của **cùng một người**, đếm số hàng có thể không bảo đảm có k cá nhân khác nhau.
- Các xuất bản ở nhiều thời điểm với nhóm thay đổi có thể bị **differencing**.
- k cao không đồng nghĩa tự động đáp ứng mọi tiêu chí pháp lý hoặc bảo đảm không tái nhận dạng.

**K-anonymity là một phép kiểm có giới hạn trong mô hình cụ thể.** Không nên gọi `k=5` là một ngưỡng chuẩn cho mọi dữ liệu, mục đích và người nhận. Con số này chỉ phục vụ ví dụ học tập.

### l-diversity và t-closeness

- **l-diversity** hướng đến sự đa dạng nhất định của sensitive attributes trong các nhóm tương đương, nhằm hạn chế trường hợp mọi thành viên có cùng giá trị nhạy cảm.
- **t-closeness** xem xét độ khác nhau giữa phân phối thuộc tính nhạy cảm trong nhóm và phân phối tổng thể theo một thước đo được chọn.

Hai mô hình bổ sung góc nhìn nhưng vẫn phụ thuộc việc chọn thuộc tính, thước đo, dữ liệu phụ và bối cảnh. Chúng **không biến mọi xuất bản thành an toàn**; cũng không thay thế review về liệu dữ liệu có nên chia sẻ hay không.

## 7. Differential privacy: một hướng cho output thống kê

Đối với một số mục đích phân tích, có thể cân nhắc **differential privacy (DP)**, một khuôn khổ toán học giới hạn mức ảnh hưởng của một bản ghi tới phân phối đầu ra theo tham số được chọn.

Với cơ chế Laplace cho một truy vấn số đếm có sensitivity được giới hạn đúng, ví dụ minh họa:

\[
\widetilde{f(D)} = f(D) + \operatorname{Laplace}\left(0,\frac{\Delta f}{\varepsilon}\right)
\]

Trong đó:

- `D` là dataset; `f(D)` là kết quả truy vấn.
- `Δf` là **global sensitivity** theo quan hệ dữ liệu kề nhau và phạm vi đóng góp đã định nghĩa.
- `ε > 0` là tham số privacy budget liên quan mức bảo vệ/độ chính xác của cơ chế.
- `Laplace` là nhiễu được hiệu chỉnh theo sensitivity và cơ chế đã chọn.

Đây **không phải quy tắc “cứ thêm random noise là anonymous”**. Một triển khai cần định nghĩa bản ghi/cá nhân đóng góp như thế nào, giới hạn đóng góp, quản trị truy vấn lặp và phân tích composition/privacy budget. Với nhiều truy vấn hoặc nhiều lần xuất bản, ngân sách riêng tư có thể tích lũy hoặc cần phân tích composition phù hợp.

### Khi nào không nên tự cài đặt DP?

Với sản phẩm có dữ liệu nhạy cảm và yêu cầu bảo đảm chặt, không nên dùng một hàm `random()` tự viết trong dashboard rồi tuyên bố đáp ứng DP. Cần thiết kế và review thống kê/bảo mật phù hợp, lựa chọn thư viện/khung được kiểm chứng trong môi trường thực tế, đánh giá tính đúng và quyền truy cập.

DP có thể hữu ích cho **thống kê tổng hợp**, nhưng không tự giải quyết việc **lưu raw event, log truy vấn, data lake hoặc bản export khác**. Retention và data minimization vẫn áp dụng cho các lớp này.

## 8. Chọn output: không cần dữ liệu cấp cá nhân thì đừng xuất cấp cá nhân

Một phân tích chỉ cần tỷ lệ ticket được giải quyết nên ưu tiên truy vấn và công bố **số lượng/tỷ lệ được duyệt** thay vì mỗi hàng có mã người dùng và mã trạng thái.

Ví dụ:

```sql
-- SQL minh họa: tham số phạm vi do backend xác minh.
-- Cú pháp DATE_TRUNC phụ thuộc database.
SELECT
    DATE_TRUNC('week', closed_at) AS report_week,
    COUNT(*) AS resolved_cases
FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND status = 'RESOLVED'
  AND closed_at >= :window_start
  AND closed_at < :window_end
GROUP BY DATE_TRUNC('week', closed_at);
```

Query không trả `email`, `identity_document` hay `customer_id`. Tuy nhiên:

- Database vẫn **xử lý row nguồn** để tạo thống kê.
- Output `COUNT(*)` vẫn có thể cho suy luận nếu nhóm nhỏ hoặc có các bộ lọc phối hợp.
- `tenant_id` không được lấy trực tiếp từ client chưa xác thực.
- Nếu báo cáo cho nhiều tenant, phải có purpose và quyền chia sẻ phù hợp.
- Kết quả thống kê cần **release review** nếu người nhận hoặc độ chi tiết làm tăng rủi ro.

**Aggregation là kỹ thuật giảm dữ liệu mạnh trong nhiều tình huống, nhưng không tự là phép chứng minh anonymization.**

### Không mặc định lưu cả raw và aggregated forever

Sau khi mục đích vận hành của raw rows kết thúc, một policy có thể xác định chỉ giữ output thống kê đã đạt điều kiện. Nhưng nếu raw rows vẫn phải lưu theo một nghĩa vụ khác, phải **tách chế độ retention và quyền**, không biến quyết định giữ số liệu tổng hợp thành lý do tiếp tục chia sẻ raw.

## 9. Policy decision: giữ, xóa, ẩn danh hóa hay hạn chế?

Một hệ thống có thể dùng decision matrix:

| Tình huống | Hướng quyết định | Lưu ý |
| --- | --- | --- |
| Dữ liệu vẫn cần cho xử lý hợp lệ hiện tại | `RETAIN_WITH_CONTROLS` | Giữ ít field, đúng scope, thời hạn |
| Có nghĩa vụ lưu giá trị gốc xác định | `RESTRICTED_RETENTION` | Không tự ẩn danh làm mất chứng cứ |
| Hết mục đích, không có purpose mới | `DELETE_OR_ERASE` | Đánh giá bản sao và điều kiện xóa |
| Hết mục đích nhận dạng, còn thống kê được duyệt | `ANONYMIZE_FOR_APPROVED_AGGREGATE` khi đạt review | Output riêng, xử lý nguồn theo policy |
| Output sau biến đổi còn khả năng link/re-identify đáng kể | `PSEUDONYMIZED_RESTRICTED` hoặc `REVIEW_REQUIRED` | Không công bố như anonymous |
| Không đủ metadata/provenance để đánh giá | `REVIEW_REQUIRED` | Không mặc định gắn `PUBLIC` hoặc kéo dài vô hạn |
| Dữ liệu đang tranh chấp/đang điều tra theo căn cứ | `HOLD_WITH_SCOPE` nếu được phê duyệt | Có owner và lịch rà soát |
| Dataset có nhóm rất nhỏ/đặc điểm hiếm | `SUPPRESS_OR_GENERALIZE`, hoặc không release | Rà phân biệt/truy vấn lặp |
| Bên nhận không có purpose hoặc quyền phù hợp | `DENY_TRANSFER` | Anonymization không tự cấp quyền dùng lại |

**Không phải mọi dataset đều cần hoặc nên ẩn danh hóa.** Trong nhiều trường hợp, **xóa đúng phạm vi** là giải pháp tối thiểu hóa tốt hơn, nhất là khi không có nhu cầu output nào tiếp tục.

## 10. Cấu trúc một anonymization rule có thể triển khai

Một rule nên mô tả cả **điều kiện đầu vào, quá trình, tiêu chí ra quyết định và vòng đời output**.

### Mẫu cấu trúc

```text
RULE:
  Source type + classification + owner + purpose
  Retention trigger and eligibility review
  Permitted target purpose and approved audience
  Fields eligible to retain after transformation
  Identifiers/quasi-identifiers/sensitive attributes
  Transformations + parameters + forbidden fields
  Linkage/re-identification threat model
  Validation criteria and reviewer authority
  Success/failure paths and publication gates
  Source/mapping/derived-copy deletion or restriction
  Output retention, sharing, periodic risk reassessment
  Audit evidence without raw payload
```

Không nên lưu một rule chỉ gồm `remove_fields: [name, email]` rồi đặt `anonymized: true`. Nếu `event_timestamp`, `location` và `rare_event_text` còn nguyên, kết quả vẫn có thể nhận dạng.

### Metadata YAML minh họa

```yaml
anonymization_rule:
  rule_id: ANON-SUPPORT-TRENDS-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  processing_activity_id: ACT-SUPPORT-OPERATIONS-ANALYTICS
  approved_purpose_ref: weekly_support_trend_report

  eligibility:
    source_asset_id: SUPPORT-CASES
    source_classification_ref: SUPPORT-DATA-CLASSIFICATION-V2
    source_retention_policy_ref: SUPPORT-CASE-RETENTION
    trigger: operational_purpose_completed_and_retention_reviewed
    require_authoritative_hold_check: true
    do_not_override_legal_retention: true

  threat_model:
    audience: approved_internal_analytics
    external_public_release: false
    auxiliary_data_assessment_required: true
    linkage_risk_review_required: true
    inference_risk_review_required: true

  input:
    direct_identifiers:
      - customer_id
      - email
      - phone
      - identity_document_ref
    quasi_identifiers:
      - event_timestamp
      - location
      - age
      - rare_case_type
    sensitive_attributes:
      - case_resolution
      - verification_status

  transformation:
    output_type: aggregate_only
    prohibited_output_fields:
      - customer_id
      - email
      - phone
      - identity_document_ref
      - raw_case_text
      - raw_ocr_text
    group_by:
      - week_bucket
      - broad_case_category
    include:
      - approved_group_count
    small_group_policy_ref: ANALYTICS-DISCLOSURE-REVIEW
    release_only_after_review: true

  validation:
    direct_identifier_scan: required
    quasi_identifier_risk_review: required
    group_and_differencing_review: required
    recipient_linkage_assessment: required
    reviewer_role: privacy-and-data-governance
    approval_ref: null

  source_and_copies:
    source_deletion_policy_ref: SUPPORT-CASE-RETENTION
    mapping_deletion_review_required: true
    logs_and_exports_review_required: true
    processor_copy_review_required: true
    backup_restore_reconciliation_required: true

  output:
    asset_id: SUPPORT-TRENDS-AGGREGATE-EXAMPLE
    owner_role: support-analytics-owner
    purpose_ref: weekly_support_trend_report
    classification_decision: REVIEW_REQUIRED
    allowed_recipients:
      - approved_support_analytics_team
    retention_policy_ref: SUPPORT-TRENDS-OUTPUT-RETENTION
    reassessment_trigger:
      - new_dataset_linkage
      - changed_audience
      - changed_schema_or_granularity
      - changed_external_data_risk

  audit:
    raw_source_values_logged: false
    evidence_ref: null
    last_evaluated_at: null
```

Đây là **mẫu quản trị giả lập**, không phải cấu hình được engine thực thi. `DRAFT_FOR_REVIEW`, `approval_ref: null` và `classification_decision: REVIEW_REQUIRED` nghĩa là **chưa được phê duyệt để công bố hoặc xem là anonymous**. Một rule chỉ có giá trị vận hành khi đã được kết nối với luồng xử lý, policy enforcement và kiểm chứng.

## 11. Field inventory và data lineage trước biến đổi

Một bản export thường không chỉ chứa các field nhận dạng trực tiếp. Ví dụ dataset ticket:

| Field | Phân loại minh họa | Rủi ro |
| --- | --- | --- |
| `customer_id` | Direct/linkable identifier | Liên kết tới bảng tài khoản |
| `email` | Direct identifier | Nhận dạng trực tiếp |
| `phone` | Direct identifier | Nhận dạng trực tiếp và ghép bên ngoài |
| `date_of_birth` | Quasi-identifier | Kết hợp với vùng/thời gian có thể duy nhất |
| `postal_code` | Quasi-identifier | Địa lý chi tiết |
| `created_at` | Quasi-identifier | Thời gian chính xác tạo dấu vết |
| `rare_case_code` | Quasi/sensitive | Sự kiện hiếm có thể tách người |
| `full_text` | Unstructured/sensitive | Có thể chứa tên, địa chỉ, token, dữ liệu người thứ ba |
| `device_id` | Stable/linkable identifier | Theo dõi nhiều hoạt động |
| `verification_status` | Sensitive/derived attribute | Có thể suy ra trạng thái xác minh |
| `tenant_id` | Scope and linkage | Có thể làm nhóm rất nhỏ hoặc liên kết |
| `order_ref` | Linkage key | Đối chiếu đơn hàng/bên nhận |

Một trình **column allowlist** giúp không xuất cột raw không cần, nhưng `full_text` hoặc JSON blob có thể chứa dữ liệu ẩn không liệt kê theo cột. Một tập “sạch tên” vẫn có thể có địa chỉ trong comment, tên file, metadata của PDF, ảnh hoặc OCR text.

### Phụ thuộc bản dẫn xuất

Một nguồn có thể sinh ra:

- CSV/BI staging và data mart.
- Search index, term dictionary và facets.
- OCR text, embeddings, RAG chunks và summary.
- Event/webhook, DLQ và retry payload.
- Cache, export report, email attachment.
- Log/APM, test snapshot và backup.
- Dataset đã gửi processor hoặc đối tác.

Để đánh giá ẩn danh hóa, phải ghi **đối tượng đã biến đổi và những bản còn thô**, thay vì chỉ sửa một bảng nguồn rồi khẳng định toàn hệ thống không còn định danh.

## 12. Thiết kế pipeline: tách raw zone khỏi output được duyệt

Một pipeline nên giảm việc mang raw data qua nhiều vùng quyền khác nhau:

```mermaid
flowchart LR
  SRC["Raw source theo purpose/retention"] --> ENF["Server-side eligibility + hold check"]
  ENF --> SAFE["Restricted transformation job"]
  SAFE --> TRANS["Projection, suppression, generalization, aggregation"]
  TRANS --> TEST["Risk validation: identifier, linkage, inference"]
  TEST -- "Không đạt" --> BLOCK["Quarantine / rework / no release"]
  TEST -- "Đạt tiêu chí đánh giá" --> REVIEW["Owner + reviewer approval"]
  REVIEW --> OUT["Output asset theo purpose/recipient"]
  OUT --> GATE["Egress contract + ACL + retention"]
  SAFE --> AUDIT["Audit metadata không raw"]
  ENF --> LIFE["Source & mapping retention/deletion"]
  OUT --> DRIFT["Theo dõi rủi ro mới, dataset link, schema drift"]
  DRIFT --> REVIEW
```

### Các nguyên tắc pipeline

1. **Vùng biến đổi hạn chế:** workload identity chỉ có quyền vào nguồn/cột cần thiết; không cấp quyền toàn warehouse nếu không cần.
2. **Chỉ lấy trường cần:** query projection và row filtering ở nguồn, không copy raw toàn bảng để biến đổi ở bước sau.
3. **Không tạo raw debug dump:** lỗi transform không được đính kèm dữ liệu thật vào stack trace hoặc ticket.
4. **Output có schema riêng:** cấm raw identifier, JSON blob, filename có PII và extension fields ngoài contract.
5. **Có release gate:** kiểm tra kỹ thuật và review theo policy, không tự publish sau khi job chạy xong.
6. **Không giữ staging vô hạn:** xóa/hạn chế theo vòng đời của pipeline và nghĩa vụ.
7. **Không dùng cùng ACL cho raw và aggregate:** phân quyền theo nội dung thực, bên nhận, mục đích.
8. **Audit kết quả rõ scope:** “đã chuyển đổi output X” khác “đã xóa mọi nguồn và bản sao”.

## 13. Python minh họa: suppression và aggregation cho thống kê

Đoạn mã dưới đây minh họa **giảm dữ liệu đầu ra** và kiểm tra ngưỡng nhóm bằng dữ liệu giả. Nó **không phải thuật toán chứng nhận ẩn danh**; chỉ phù hợp để dạy cấu trúc kỹ thuật và phát hiện lỗi cơ bản.

```python
from collections import Counter
from typing import Iterable

# Dữ liệu tổng hợp giả; không có thông tin người thật.
rows = [
    {"region": "A", "week": "2026-W40", "ticket_ref": "T001"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T002"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T003"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T004"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T005"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T006"},
    {"region": "B", "week": "2026-W40", "ticket_ref": "T007"},
]

def publish_candidate_counts(
    source: Iterable[dict], min_group_size: int = 5
) -> list[dict]:
    if min_group_size < 1:
        raise ValueError("Invalid test threshold")

    counts = Counter((r["region"], r["week"]) for r in source)
    result = []
    for (region, week), size in sorted(counts.items()):
        # Không xuất hàng/field định danh trực tiếp.
        # Ngưỡng 5 chỉ là ví dụ, không là tiêu chí chung.
        if size >= min_group_size:
            result.append({
                "region": region,
                "week": week,
                "ticket_count": size,
            })
    return result

candidate = publish_candidate_counts(rows)
assert candidate == [
    {"region": "A", "week": "2026-W40", "ticket_count": 6}
]

# Chưa được coi là anonymous hay được phép release.
release_state = "REVIEW_REQUIRED"
```

### Giới hạn đặc biệt quan trọng

- Đếm **ticket** không đồng nghĩa đếm **người riêng biệt**; một người có thể có nhiều ticket.
- Region/week có thể là quasi-identifiers, đặc biệt với nhóm nhỏ hoặc vùng hiếm.
- Một danh sách suppressed groups có thể vẫn bị suy ra qua tổng toàn hệ hoặc báo cáo khác.
- Các bản xuất liên tiếp có thể bị trừ nhau để suy ra người vừa xuất hiện.
- Dataset ở người nhận và dữ liệu bên ngoài có thể làm tăng khả năng liên kết.
- Không có bước đánh giá sensitive attribute, nguồn phụ, attacker hoặc quyền công bố.
- Không giải quyết raw input, backup, cache, processor hoặc dữ liệu trong log.
- Ngưỡng `min_group_size = 5` chỉ phục vụ **minh họa unit test**, không phải ngưỡng đủ cho mọi use case.

Một pipeline production phải có **policy theo mục đích, review thống kê/privacy, kiểm thử liên kết và contract bên nhận** trước khi đổi `release_state`.

## 14. Vì sao không nên dùng “xóa tên và giữ mọi hàng”?

Ví dụ sau chỉ bỏ `name`:

```json
{
  "age": 94,
  "location": "SMALL-AREA-EXAMPLE",
  "eventTime": "2026-11-30T08:31:11+07:00",
  "rareCaseType": "UNUSUAL-EVENT-EXAMPLE",
  "outcome": "PENDING"
}
```

Không có tên, số ID hoặc email, nhưng tuổi rất hiếm, địa điểm nhỏ và thời gian cụ thể có thể khiến record **khác biệt độc nhất**. Một đối tác hoặc nhân viên biết sự kiện có thể suy ra ai là người liên quan.

### Ba lựa chọn cần đánh giá

1. **Giảm độ chi tiết:** tuổi thành nhóm rộng, thời gian thành kỳ báo cáo, vị trí thành vùng rộng hơn.
2. **Bỏ/ẩn nhóm hiếm:** suppress khi việc xuất một nhóm làm tăng nguy cơ.
3. **Chuyển sang tổng hợp:** xuất số lượng/phân phối đã đánh giá thay từng dòng.

Không có lựa chọn nào tự đảm bảo không nhận dạng. Mỗi phép biến đổi làm giảm hoặc thay đổi giá trị phân tích; reviewer cần đánh giá trade-off giữa **utility** và **risk**.

### Tách source và output

Một tác vụ cần dữ liệu cấp bản ghi để xác minh giao dịch có thể giữ source hạn chế theo retention hợp lệ. Nhưng report xu hướng không cần xuất source đó. **Giữ bản gốc vì nghiệp vụ** và **công bố output giảm định danh** là hai quyết định độc lập.

## 15. Đánh giá nguy cơ suy luận từ thống kê và nhóm nhỏ

Một thống kê có thể tiết lộ cá nhân dù không công bố hàng đơn lẻ.

### Ví dụ differencing

- Báo cáo A cho một nhóm có 6 trường hợp.
- Báo cáo B dùng cùng bộ lọc trừ một người cho 5 trường hợp.
- Nếu người xem biết người bị loại, hiệu hai báo cáo có thể suy ra một đóng góp hoặc thuộc tính.

Tương tự, việc gửi count theo mỗi giờ và theo mỗi ngày, hoặc kết hợp nhiều chiều (vùng, tuổi, loại sự kiện) có thể thu hẹp nhóm rất nhanh.

### Kiểm soát cần cân nhắc

- Giới hạn chiều nhóm, độ chi tiết không gian/thời gian và filter nhạy cảm.
- Kiểm tra nhỏ nhóm, ngoại lệ hiếm và kết hợp nhiều báo cáo.
- Kiểm soát cumulative release/query budget khi có cơ chế phù hợp.
- Rate limit và access review cho truy vấn ad-hoc; tránh dùng ngưỡng nhóm riêng lẻ như cơ chế duy nhất.
- Đánh giá dữ liệu bổ trợ của bên nhận và nguy cơ tái nhận dạng.
- Theo dõi schema/recipient changes vì rủi ro có thể đổi sau mỗi đợt publish.
- Có phương án **không release** nếu rủi ro không được giảm đến mức chấp nhận.

**Một thống kê “không chứa tên” không được tự công nhận là anonymous.** Kiểm soát ở cấp truy vấn/công bố quan trọng không kém biến đổi giá trị.

## 16. Retention trigger và trạng thái workflow

Một rule ẩn danh hóa cần biết **khi nào** biến đổi được phép, **khi nào xóa nguồn** và **khi nào output được release**.

| State | Ý nghĩa | Không được giả định |
| --- | --- | --- |
| `SOURCE_ACTIVE` | Nguồn đang phục vụ mục đích hợp lệ | Được xóa ngay nếu có nghĩa vụ giữ |
| `RETENTION_REVIEW_DUE` | Đến mốc đánh giá retention | Đã tự động đủ điều kiện anonymize |
| `ELIGIBILITY_APPROVED` | Đã kiểm tra purpose/hold/source scope | Output đã ẩn danh |
| `TRANSFORMING` | Job đang tạo candidate | Raw data được phép gửi rộng |
| `VALIDATING` | Đang kiểm tra identifier, linkage, inference | Chỉ cần scan cột tên |
| `REVIEW_REQUIRED` | Chưa có phê duyệt hoặc không đủ căn cứ | Tự động public |
| `REJECTED_FOR_RELEASE` | Output không đạt điều kiện | Được giữ vô hạn trong staging |
| `OUTPUT_APPROVED` | Output đạt tiêu chí trong bối cảnh đánh giá | Mọi bối cảnh tương lai đều an toàn |
| `OUTPUT_RELEASED` | Đã gửi/cho truy cập theo contract | Source và processor copies đã xóa |
| `SOURCE_CLEANUP_PENDING` | Đang xử lý raw source/mapping/bản sao | Đã xóa xong toàn bộ |
| `PRIMARY_DELETED` | Bản chính được xác nhận theo backend | Backup/replica/vendor cũng đã xử lý |
| `COPIES_RECONCILING` | Cache/log/processor/backup còn đối soát | Có thể báo all copies deleted |
| `CLOSED_WITH_SCOPE` | Đã đóng theo phạm vi được kiểm chứng | Không còn rủi ro tái định danh trong tương lai |

### State machine minh họa

```mermaid
stateDiagram-v2
  [*] --> SOURCE_ACTIVE
  SOURCE_ACTIVE --> RETENTION_REVIEW_DUE: Mốc purpose/retention
  RETENTION_REVIEW_DUE --> ELIGIBILITY_APPROVED: Owner/hold checks pass
  RETENTION_REVIEW_DUE --> REVIEW_REQUIRED: Thiếu căn cứ
  ELIGIBILITY_APPROVED --> TRANSFORMING
  TRANSFORMING --> VALIDATING: Tạo candidate
  VALIDATING --> REJECTED_FOR_RELEASE: Risk check fail
  REJECTED_FOR_RELEASE --> REVIEW_REQUIRED: Chỉnh phương án
  REVIEW_REQUIRED --> ELIGIBILITY_APPROVED: Được phê duyệt lại
  VALIDATING --> OUTPUT_APPROVED: Review thành công
  OUTPUT_APPROVED --> OUTPUT_RELEASED: Đúng recipient/purpose
  OUTPUT_RELEASED --> SOURCE_CLEANUP_PENDING: Áp source lifecycle
  SOURCE_CLEANUP_PENDING --> PRIMARY_DELETED: Backend xác nhận
  PRIMARY_DELETED --> COPIES_RECONCILING
  COPIES_RECONCILING --> CLOSED_WITH_SCOPE: Ghi scope/pending exception
  CLOSED_WITH_SCOPE --> [*]
```

Trong thực tế cần thêm nhánh `HOLD`, `DELETE_ONLY`, `RETRY`, `FAILED` và xử lý nguồn còn phải lưu. Không phải mọi case đều đi theo đường “release rồi xóa”; với dữ liệu không cần output, **xóa trực tiếp** có thể hợp lý hơn.

## 17. Thực thi ở database và ETL: tránh over-collection

### Tình huống

Báo cáo chỉ cần số ca xử lý theo tháng nhưng ETL hiện export toàn bộ `customer_profile` và `support_case` sang warehouse, rồi mới bỏ cột nhận dạng khi chạy dashboard.

Điều này vẫn tạo **bản sao raw** ở staging, queue, data lake, log và backup, dù output dashboard nhìn có vẻ tổng hợp.

### Thay đổi được ưu tiên

- Query **chỉ field cần** và **chỉ record theo phạm vi đã được duyệt**.
- Thực hiện aggregate/biến đổi gần nguồn khi công nghệ và policy cho phép.
- Giới hạn staging TTL, quyền, mã hóa và log.
- Có output schema allowlist, cấm raw `email`/`identity_document`/`full_text` nếu purpose không cần.
- Phân biệt quyền truy vấn raw source với quyền xem aggregate output.
- Theo dõi field lineage, source version và transform version.
- Chặn job khi source classification/contract thay đổi mà không được review.
- Xử lý raw staging và bản export cũ theo retention; không tự gọi là anonymous vì dashboard hiện không hiển thị raw field.

### SQL minh họa phân tách output

```sql
-- Dataset phục vụ báo cáo, không trả hồ sơ từng người.
SELECT
    report_period,
    broad_category,
    COUNT(*) AS case_count
FROM approved_case_events
WHERE event_at >= :start_time
  AND event_at < :end_time
  AND authorized_scope = :server_resolved_scope
GROUP BY report_period, broad_category;
```

Query không tự bảo vệ khỏi **suy luận nhóm nhỏ**, không quyết định người nhận được phép hay không, cũng không tự xóa raw source. Phải có release review và chính sách nguồn/đích.

## 18. Mapping, token và khóa liên kết phải có vòng đời riêng

Một sai lầm phổ biến: database output không có tên nhưng giữ `customer_token`, đồng thời mapping token → customer vẫn tồn tại trong hệ thống.

Nếu tổ chức hoặc bên nhận có thể dùng token để nối về hồ sơ, kết quả thường vẫn là **pseudonymized/linkable data**, chứ chưa đạt yêu cầu ẩn danh theo nhiều bối cảnh.

### Bảng quyết định

| Cấu hình | Rủi ro tồn tại |
| --- | --- |
| Token ổn định trên nhiều hệ thống | Linkability và theo dõi hành vi |
| Hash email xác định không có bảo vệ bổ sung | Dictionary attack, liên kết |
| HMAC với khóa hạn chế | Khả năng liên kết của bên có khóa, rủi ro quản trị khóa |
| Token vault tồn tại cùng retention vô hạn | Có đường tái định danh |
| Mapping bị xóa nhưng dataset chứa quasi-identifiers hiếm | Vẫn có khả năng tái nhận dạng bằng nguồn khác |
| Mapping có nghĩa vụ giữ riêng | Chưa thể tuyên bố toàn bộ output là anonymous chỉ vì token ở nơi khác |

**Xóa mapping không phải phép màu ẩn danh**: có thể còn định danh trực tiếp trong văn bản, log, thời gian hiếm, vị trí, liên kết hoặc output khác.

Khi thiết kế tokenization cho nghiệp vụ, cần quy định purpose, quyền lookup, rotation/revocation, TTL mapping, key management và phạm vi bên nhận. Quyết định an toàn thường là **giữ hạn chế dưới nhãn phù hợp** thay vì cố hạ nhãn không có căn cứ.

## 19. Free text, file và dữ liệu phi cấu trúc

Một bản ghi chỉ có một cột `notes` vẫn có thể chứa tên, số điện thoại, địa chỉ, số tài khoản, tên người thứ ba hoặc thông tin sự kiện rất hiếm.

### Rủi ro trong tài liệu

- **PDF:** text layer vẫn còn sau khi che bằng hình chữ nhật; metadata, comment, file nhúng hoặc revision còn dữ liệu.
- **Ảnh:** khuôn mặt, số giấy tờ, nền ảnh, EXIF/location hoặc QR code.
- **Audio/video:** giọng nói, khuôn mặt, tên được nói, dấu hiệu môi trường.
- **OCR text:** bản trích xuất có thể chứa toàn bộ định danh của tài liệu dù ảnh gốc đã xóa.
- **CSV/Excel:** hidden sheet, comment, cell formulas, tab name hoặc các trường không thuộc output schema.
- **Log:** stack trace, URL, raw request/response và exception có thể chứa PII/secret.

**Anonymization với dữ liệu phi cấu trúc thường khó hơn xóa vài cột.** Các detector và NLP có thể hỗ trợ redaction, nhưng có false negative; cần kiểm thử thực tế và review phù hợp, nhất là trước công bố rộng.

### Nếu không thể bảo đảm?

Khi dữ liệu tự do có thể tiết lộ cá nhân và không có kỹ thuật/khả năng kiểm chứng phù hợp, không nên công bố như anonymous. Có thể giữ **chỉ chỉ số tổng hợp an toàn hơn**, hoặc không lưu/công bố output sau khi mục đích nguồn kết thúc.

## 20. Quy tắc cho AI, OCR, RAG và embeddings

AI có thể tạo **bản dẫn xuất** từ nguồn có định danh mà không hiển thị trực tiếp các trường đó.

| Tài sản | Rủi ro | Biện pháp cần đánh giá |
| --- | --- | --- |
| **OCR text** | Giữ nguyên hoặc suy ra định danh | Chỉ trích trường cần, bảo vệ output và retention |
| **Prompt** | Serialize raw profile vào model/provider | Projection trước gọi model, kiểm soát provider |
| **Model response** | Tiết lộ nội dung nguồn hoặc suy luận sai | Output review theo quyền/purpose, hạn chế log |
| **RAG chunk** | Chứa đoạn văn nhận dạng hoặc sự kiện hiếm | ACL, tenant, source lineage và filter trước prompt |
| **Embedding** | Có thể liên quan tới văn bản nguồn, link/inference | Không mặc định coi vector là anonymous |
| **Summary** | Tóm tắt nhưng vẫn chứa tên/chi tiết hiếm | Đánh giá nội dung thực và recipient |
| **Training dataset** | Mục đích mới, rủi ro membership/memorization | Purpose riêng, quyền và retention theo nguồn |
| **Prompt/answer cache** | Trả dữ liệu của user/tenant khác | Cache scope, TTL, invalidation theo quyền/nguồn |
| **Provider logs/backups** | Bản input/output nằm ngoài source | Đánh giá hợp đồng, subprocessors, xử lý/xóa |

Một bản **embedding không tự là dữ liệu ẩn danh**. Ngay cả khi không dễ đảo ngược thành văn bản, nó có thể hỗ trợ tìm tương đồng, liên kết hoặc membership trong một số bối cảnh.

### Khi nguồn hết retention

- Dừng sử dụng raw nguồn ngoài purpose.
- Xác định OCR, chunk, embedding, summary, cache và report theo lineage.
- Với bản **đã được đánh giá anonymous thực sự**, cần xem xét lại output theo bối cảnh sử dụng mới.
- Với bản **còn linkable**, áp retention/quyền và quy trình xóa/hạn chế như dữ liệu liên quan nguồn.
- Không cho RAG truy xuất chunk cũ sai quyền chỉ vì “đã vector hóa”.
- Không tuyên bố xóa source sẽ xóa mọi ảnh hưởng khỏi model đã huấn luyện khi chưa có căn cứ.

Một trợ lý chỉ cần trả lời `verification_status` có thể truy vấn trạng thái đã được phân quyền mà **không gửi nguyên giấy tờ hoặc OCR text tới model**.

## 21. Backup, archive và dữ liệu đã chuyển cho processor

Một quy tắc ẩn danh hóa ở bảng production không tự ảnh hưởng đến:

- Database replica hoặc snapshot.
- Backup bất biến và các bản được phục hồi.
- Data lake và file export CSV đã gửi.
- Queue, DLQ, retry payload.
- Cache/search index, BI dashboard snapshots.
- Kho log, APM hoặc crash reporter.
- Bản ở OCR/AI provider, vendor phân tích hoặc đối tác.
- Dữ liệu production được sao chép sang test/staging.

### Chọn cách xử lý theo từng bản sao

| Loại bản | Hướng xem xét |
| --- | --- |
| **Primary source** | Xóa, giữ hạn chế hoặc chuyển đổi theo retention được duyệt |
| **Pseudonymization mapping** | Tách quyền, thời hạn và khả năng dùng ngược |
| **Cache/index** | Invalidate/rebuild theo source/version/quyền |
| **BI/export** | Recompute/release version mới, giới hạn raw file và người nhận |
| **Log** | Tránh raw từ đầu, quản lý bản cũ theo policy |
| **Processor copy** | Yêu cầu xóa/trả/hạn chế theo hợp đồng và trách nhiệm áp dụng |
| **Backup** | Chính sách vòng quay, quyền restore và reconciliation sau phục hồi |
| **Test dataset** | Ưu tiên synthetic; đánh giá cả dữ liệu đã pseudonymize |

Một backup cần tồn tại để phục hồi có thể chứa raw dữ liệu quá thời hạn ở primary; việc xử lý phụ thuộc kiến trúc, nghĩa vụ và chính sách backup. **Không tuyên bố “mọi bản đã anonymous/xóa”** nếu mới xác nhận một view hoặc một bảng.

### Restore và re-identification risk

Sau restore từ snapshot cũ:

1. Giữ hệ thống cách ly, chưa phục vụ API hoặc job export.
2. Lấy retention/deletion decisions và policy hiện hành.
3. Áp lại yêu cầu xóa/hạn chế và thay đổi ACL/nhãn có hiệu lực sau snapshot.
4. Rebuild cache/index/derived outputs theo phiên bản đúng.
5. Kiểm tra không phát sinh lại bản raw tới hệ thống được kỳ vọng chỉ nhận output giảm định danh.
6. Ghi những trường hợp còn pending thay vì báo hoàn tất sai.

## 22. Legal hold, nghĩa vụ giữ và quyền truy cập

Một số tài sản phải được lưu đúng nguyên vẹn trong thời hạn có căn cứ, ví dụ phục vụ chứng cứ giao dịch hoặc tranh chấp theo yêu cầu áp dụng. Không được **anonymize làm mất bằng chứng cần thiết** trước khi được phép.

Tuy nhiên:

- Nghĩa vụ giữ **không tự cấp quyền sử dụng nội dung** cho analytics, marketing hay training.
- Hold phải có **scope tài sản, owner, căn cứ, quyền phê duyệt, thời điểm review và điều kiện kết thúc**.
- Không dùng một hold cho cả bộ dữ liệu rộng nếu chỉ cần một tập chứng cứ nhỏ.
- Các bản tạm, cache, log và export không cần thiết không mặc nhiên được giữ theo source.
- Khi hết nghĩa vụ và purpose, cần đánh giá xóa/giảm dữ liệu theo policy.

### Ví dụ phân tách retention

Hệ thống có ảnh giấy tờ dùng để xác minh và một status kết quả:

- **Ảnh gốc:** có thể cần review/xóa hoặc giữ hạn chế theo activity và nghĩa vụ.
- **Status:** có thể phục vụ workflow khác hợp lệ với retention riêng.
- **Báo cáo số lượng xác minh:** nếu chỉ cần aggregate, không nên giữ từng người/ảnh.
- **Audit quyết định:** có thể lưu metadata tối thiểu trong thời hạn riêng, không chép nguyên ảnh.

**Một hoạt động ẩn danh hóa không thay thế việc xác định nghĩa vụ với từng tài sản.**

## 23. Phê duyệt, reclassification và chứng nhận theo phạm vi

Một output được giảm định danh không nên tự chuyển nhãn từ `RESTRICTED` sang `PUBLIC` chỉ vì pipeline đã chạy.

### Phân vai

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/process owner** | Chứng minh mục đích đầu ra và điều kiện còn cần dữ liệu |
| **Data owner/steward** | Inventory field, classification, source lineage, schema |
| **Privacy/governance reviewer** | Đánh giá rủi ro nhận dạng, linkability, inference và release scope |
| **Security/engineering** | Bảo vệ vùng transform, quyền, key/mapping, egress controls |
| **Analytics/statistics owner** | Kiểm tra độ đúng và trade-off thống kê, small-group risk |
| **Retention/legal function khi liên quan** | Xem nghĩa vụ giữ, hold, điều kiện xử lý/công bố áp dụng |
| **Processor/vendor owner** | Đối chiếu dữ liệu nhận, retention và bản sao bên ngoài |
| **SRE/operations** | Cleanup, monitoring, restore và đối soát |
| **Approver được ủy quyền** | Chốt quyết định theo policy và phạm vi người nhận |

### Một quyết định nên ghi rõ

- **Output asset/version**, field list, transforms và source lineage.
- **Threat model** và loại đối tượng nhận đã đánh giá.
- Tiêu chí risk/quality đã kiểm và những giới hạn còn lại.
- Nhãn/ACL/output purpose, retention và điều kiện chia sẻ.
- Điều kiện thay đổi làm hết hiệu lực kết luận: thêm field, join nguồn mới, thay vùng, đổi người nhận, chia sẻ công khai...
- Kết quả xử lý raw source, mapping, backup, processor copies.
- Người duyệt, ngày đánh giá và lịch review.

Không dùng một chữ “certified anonymous” cho **mọi mục đích và mọi thời điểm**. Quyết định được lập trên **một phiên bản output và một bối cảnh cụ thể**, có thể cần đánh giá lại.

## 24. Kiểm thử tự động và kiểm chứng release

Một bộ kiểm thử nên dùng **dữ liệu synthetic hoặc được chuẩn bị có phép**, có cả trường hợp hiếm và đường lỗi.

### Ma trận test

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Hết retention nguồn, không có purpose phân tích độc lập | Không tự tạo kho anonymous; xử lý xóa/hạn chế theo policy |
| Dữ liệu còn hold hợp lệ | Không ẩn danh/xóa làm mất chứng cứ cần giữ |
| Chỉ xóa `name`, còn email/ID | Rule bị từ chối, không gắn anonymous |
| Hash email ổn định và còn mapping | Nhận diện linkability; không coi anonymous |
| Pseudonym token xuất hiện nhiều dataset | Đánh giá liên kết; giữ chính sách bảo vệ phù hợp |
| Có một nhóm kích thước 1 trong output | Suppress/generalize hoặc không release |
| Nhóm ≥ k nhưng mọi người có cùng thuộc tính nhạy cảm | Risk review phát hiện homogeneity/inference |
| Một người có nhiều record làm nhóm tưởng đủ lớn | Kiểm tra unique persons khi mục tiêu cần |
| Hai phiên bản report có thể bị trừ nhau | Differencing assessment, không chỉ kiểm một bản |
| Quasi-identifier hiếm không có trong danh sách ban đầu | Data inventory/risk test phát hiện schema drift |
| Cột JSON blob chứa raw document | Output schema/content validation phát hiện |
| PDF redaction giữ text layer | Không phát hành file đó |
| OCR text còn số giấy tờ trong summary | Detector/reviewer phát hiện, xử lý trước release |
| RAG chunk chứa tên dù embedding đã tạo | Chặn truy xuất/chia sẻ theo quyền; không coi anonymous |
| Recipient đổi từ nội bộ sang public | Bắt buộc review lại risk và release decision |
| Dataset được join với dữ liệu khác làm lộ nhóm | Re-identification/linkage assessment phát hiện |
| Output mới có thêm timestamp chính xác | Policy/schema diff kích hoạt review |
| Differential privacy dashboard chạy truy vấn lặp không kiểm soát | Budget/composition test phát hiện |
| Pipeline log raw input khi transform lỗi | Sanitization test thất bại, không ghi dữ liệu |
| Mapping bị xóa nhưng replica còn mapping | Đối soát bản sao; không kết luận đã xóa hết |
| Backup restore raw data đã hết retention | Reconciliation trước khi mở phục vụ |
| Processor giữ raw bản nguồn ngoài retention | Không kết luận all copies processed; theo dõi |
| Source bị xóa nhưng index/query cache còn | Invalidate/reindex và test không phục vụ bản cũ |
| Output đã review nhưng approval hết hiệu lực | Không release nếu cần duyệt lại theo policy |
| Thời hạn output không rõ | Không tự giữ vô hạn; yêu cầu policy |
| Truy cập source raw bởi role chỉ được xem aggregate | Chặn theo need-to-know |
| Group count sai do duplicate | Quality test trước release, không đánh đổi accuracy |
| Result release rồi phát hiện re-identification risk mới | Incident/review workflow được kích hoạt |

### Test câu chuyện

```text
GIVEN operational purpose của source đã kết thúc
 AND có analytics purpose độc lập được duyệt
WHEN anonymization workflow bắt đầu
THEN tạo output candidate trong vùng hạn chế
 AND không release trước khi risk review/approval

GIVEN dataset candidate bỏ name/email
 BUT chứa rare timestamp + very small geographic group
WHEN disclosure risk tests chạy
THEN output remains REVIEW_REQUIRED or REJECTED_FOR_RELEASE

GIVEN một output aggregate đã được duyệt cho audience nội bộ
WHEN user cố chuyển nguyên output tới public endpoint
THEN egress policy yêu cầu đánh giá recipient/threat model mới

GIVEN raw primary đã bị xóa theo retention
 BUT một backup vẫn chứa raw bản cũ
WHEN deletion status được báo
THEN verified_scope = PRIMARY_ONLY
 AND backup_reconciliation = PENDING, không báo ALL_COPIES_DELETED
```

Các assertion là mẫu mô tả. Integration tests cần đo trên database/ETL, serializer/export thực, object storage, index, processor mocks và restore workflow; một bộ unit test kiểm tên field chưa thể chứng minh không thể nhận dạng.

## 25. Giám sát sau release và kiểm tra tái định danh

Một output có thể được đánh giá đạt mức rủi ro chấp nhận được tại thời điểm phát hành, nhưng **môi trường thay đổi**:

- Có dữ liệu công khai mới để join.
- Bên nhận có thêm quyền đối với dataset khác.
- Schema xuất hiện cột ngày/địa điểm chính xác hơn.
- Một nhóm vốn đông người trở nên hiếm sau filtering.
- Có nhiều report định kỳ để differencing.
- Công nghệ phân tích hoặc mô hình suy luận tiến bộ.
- Output được chuyển từ internal dashboard sang download công khai.
- Bản source/processor copies bị lộ, khiến khả năng nối ngược tăng.

### Trigger đánh giá lại

| Thay đổi | Tác động |
| --- | --- |
| Audience mở rộng | Threat model và tiêu chí release cần review |
| Field mới hoặc độ chi tiết cao hơn | Tăng nguy cơ singling out/linkage |
| Thêm dataset để join | Mở đường liên kết |
| Đổi retention hoặc purpose | Cần cập nhật điều kiện giữ/chia sẻ |
| Các báo cáo lặp với filter mới | Khả năng differencing/inference |
| Nâng/đổi classification nguồn | Đánh giá lại derived output và ACL |
| Phát hiện re-identification attempt | Kích hoạt security/privacy incident response |
| Đổi AI/model/provider | Kiểm tra use, storage, training và nguồn phụ |

**Một lần phê duyệt không được dùng làm giấy phép cho mọi bản copy trong tương lai.** Đặc biệt với public release, khả năng thu hồi dữ liệu đã tải thường bị giới hạn; do đó kiểm soát trước phát hành là quan trọng.

## 26. Chỉ số và bằng chứng vận hành

| Chỉ số | Câu hỏi |
| --- | --- |
| `anonymization_rule_coverage` | Bao nhiêu output/asset có rule, owner, purpose, review? |
| `source_retention_alignment_rate` | Source có trigger và lifecycle phù hợp output không? |
| `outputs_pending_risk_review` | Bao nhiêu candidate chưa đủ điều kiện release? |
| `failed_direct_identifier_checks` | Có bao nhiêu output chứa direct identifiers ngoài contract? |
| `quasi_identifier_risk_findings` | Có bao nhiêu nhóm hiếm/linkability issue? |
| `unauthorized_reidentification_attempts` | Có tín hiệu truy cập/join ngoài quyền? |
| `schema_or_audience_drift_events` | Có thay đổi cần review lại rule không? |
| `raw_staging_cleanup_lag` | Bao lâu raw data còn ở staging sau khi hết nhu cầu? |
| `mapping_retention_overdue` | Mapping/vault còn giữ vượt policy không? |
| `processor_deletion_ack_pending` | Bên nhận nào chưa có kết quả xử lý bản sao? |
| `backup_restore_reintroductions` | Restore có đưa raw dữ liệu đã hết hạn trở lại phục vụ? |
| `released_output_reassessment_age` | Bao lâu output chưa được review khi bối cảnh đổi? |
| `downstream_sensitive_egress_attempts` | Có lần gửi raw/pseudonymized data ngoài contract? |
| `privacy_audit_payload_leaks` | Audit/log có lưu raw nguồn hay secrets không? |

Audit nên lưu **asset ID, policy version, transform version, validation outcome, reviewer, người nhận, phạm vi, thời điểm và các ngoại lệ**. Không chép raw source hoặc mọi hàng before/after vào audit chỉ để chứng minh đã biến đổi.

### Ví dụ audit metadata

```yaml
anonymization_audit_event:
  event_id: ANON-AUDIT-EXAMPLE-001
  output_asset_ref: SUPPORT-TRENDS-AGGREGATE-EXAMPLE
  source_asset_ref: SUPPORT-CASES
  source_policy_ref: SUPPORT-CASE-RETENTION
  anonymization_rule_ref: ANON-SUPPORT-TRENDS-EXAMPLE-V1
  rule_version: 1
  transform_version: 2
  audience_ref: APPROVED-INTERNAL-ANALYTICS
  decision: APPROVED_WITH_DEFINED_SCOPE
  reviewed_by_role: privacy-and-data-governance
  review_evidence_ref: ANON-REVIEW-EXAMPLE-001
  source_cleanup_state: PENDING_PER_RETENTION
  mapping_cleanup_state: NOT_APPLICABLE
  processor_copies_state: REVIEW_REQUIRED
  raw_data_logged: false
  release_state: NOT_YET_RELEASED
```

`APPROVED_WITH_DEFINED_SCOPE` và `NOT_YET_RELEASED` nhắc rằng **quyết định của reviewer** và **việc gửi thực tế** là hai bước khác nhau. Không thể dùng trường metadata được tự ghi như bằng chứng rằng dữ liệu đã được ẩn danh nếu thiếu validation và enforce thực tế.

## 27. Lộ trình triển khai trên hệ thống đang hoạt động

Một tổ chức đang giữ dữ liệu lịch sử nên triển khai theo nhiều pha, tránh lập tức chuyển tất cả dataset thành “anonymous” hoặc xóa các giá trị còn nghĩa vụ.

1. **Inventory:** liệt kê nguồn, data category, nhãn, chủ sở hữu, purpose, retention, điểm xuất và bản sao.
2. **Chọn use case có giá trị:** ưu tiên một báo cáo thực sự chỉ cần thống kê, không cần dữ liệu cấp cá nhân.
3. **Xác định căn cứ:** xác minh mục đích đầu ra và tình trạng giữ bản nguồn; legal/hold review khi cần.
4. **Threat model:** xác định audience, nguồn phụ, link/inference risks, tiêu chí đánh giá và reviewer.
5. **Thiết kế transform:** projection, suppression, generalization, aggregation hoặc cơ chế phù hợp khác.
6. **Phân tách môi trường:** restricted staging, output contract và egress enforcement, audit không raw.
7. **Dry run bằng dữ liệu được phép/test:** đo số hàng, nhóm hiếm, độ đúng và các vùng khó kiểm soát.
8. **Validate candidate:** kiểm tra identifier, schema, output text/file, multi-release inference, recipient linkage.
9. **Approval trước release:** reviewer phê duyệt đúng version, purpose, người nhận và phạm vi.
10. **Phát hành có kiểm soát:** đúng destination, lưu version, hạn sử dụng, quyền và không tự mở công khai.
11. **Xử lý source/mapping/copies:** theo retention/hold, xóa/hạn chế; đối soát log, index, backup và processor.
12. **Theo dõi và review:** phát hiện schema drift, receiver thay đổi, release mới và sự cố tái nhận dạng.

### Migration từ pseudonymized sang output thực sự giảm định danh

Nếu một data mart hiện có `customer_hash` ổn định:

- Không đổi tên field thành `anonymous_id` rồi báo hoàn tất.
- Kiểm tra report thực sự có cần **định danh từng người** không.
- Nếu chỉ cần count/trend, tạo aggregate thay record-level output.
- Kiểm tra rủi ro trước khi public, kể cả việc nhiều report có thể đối chiếu.
- Thu hồi quyền của mart raw, xử lý export/cache có hash theo retention.
- Với mapping/khóa còn cần cho nghiệp vụ khác, tách quyền và thời hạn; **không xem bản hash như đã anonymous** chỉ vì mapping ở database khác.

## 28. Khi không đủ điều kiện anonymize: cách xử lý

Không phải dataset nào cũng có thể ẩn danh hóa mà vẫn có ích. Ví dụ một danh sách vài sự kiện cực hiếm với vị trí và thời điểm chính xác có thể rất khó công bố an toàn.

Các lựa chọn:

- **Không xuất** dataset; dùng nguồn hạn chế cho nghiệp vụ theo quyền.
- Chỉ công bố **mức tổng hợp rộng hơn** sau review.
- **Bỏ chi tiết hiếm** hoặc bỏ cả nhóm không đủ tiêu chí, đánh giá ảnh hưởng phân tích.
- Cân nhắc **thống kê có cơ chế bảo vệ định lượng** khi có năng lực chuyên môn.
- **Xóa** khi hết mục đích và nghĩa vụ giữ.
- **Giữ hạn chế** khi còn mục đích hợp lệ nhưng không đạt chuẩn công bố.
- Chuyển mục tiêu phân tích sang **dữ liệu synthetic** nếu chỉ cần test cấu trúc/thuật toán.

Không nên **ép k-anonymity bằng cách làm sai ý nghĩa dữ liệu** rồi dùng kết quả cho quyết định nghiệp vụ quan trọng. Cần ghi rõ mức độ mất độ chính xác, sample suppression và khả năng bias.

### Lỗi “đã ẩn danh rồi thì giữ mãi”

Ngay cả output được đánh giá giảm khả năng nhận dạng vẫn có **owner, purpose, access rules, retention và review triggers**. Không phải cứ một lần gắn nhãn “anonymous” là mọi nghĩa vụ về bản nguồn biến mất, mọi bên nhận đều được dùng lại hoặc mọi thay đổi môi trường đều không quan trọng.

## 29. Sự cố nghi tái định danh hoặc output không còn an toàn

Khi phát hiện một output có thể liên kết ngược tới cá nhân:

1. **Ghi nhận incident** và xác định output version, source, người nhận, điểm xuất.
2. **Tạm dừng chia sẻ/release mới** hoặc hạn chế endpoint theo quyền và mức ảnh hưởng.
3. **Đánh giá kỹ thuật thực tế:** khả năng singling out, linkability, inference và auxiliary data.
4. **Kiểm tra quyền và hoạt động truy cập**, không chạy truy vấn nhận dạng ngoài thẩm quyền để chứng minh rủi ro.
5. **Đối chiếu các bản đã gửi** và điều kiện thông báo/thu hồi theo policy và nghĩa vụ áp dụng.
6. **Điều chỉnh rule**: mức tổng hợp, suppression, đối tượng nhận, query controls hoặc dừng output.
7. **Rà raw data retention** và dữ liệu dẫn xuất; không tạo thêm bản copy nhạy cảm khi điều tra.
8. **Báo cáo outcome có scope:** nơi nào đã chặn, nơi nào pending, nơi nào không thể thu hồi.
9. **Cập nhật threat model và tests** để tránh lặp.
10. **Theo dõi hậu kiểm** khi audience/dataset/phiên bản mới xuất hiện.

Đây là workflow minh họa, không thay thế quy trình incident response và nghĩa vụ pháp lý cụ thể của tổ chức. Một nghi vấn chưa kiểm chứng không nên tự được tuyên bố là vi phạm chắc chắn, nhưng cũng không nên xem nhẹ và tiếp tục phát hành khi rủi ro trọng yếu chưa được đánh giá.

## 30. Những lỗi thiết kế thường gặp

1. **Chỉ bỏ name/email rồi gọi anonymous**, bỏ qua quasi-identifiers.
2. **Dùng SHA-256(email) làm anonymous ID**, quên dictionary/linkability.
3. **Giữ token mapping vô hạn**, nhưng công bố dữ liệu như đã không thể liên kết.
4. **Mã hóa và gọi anonymization**, trong khi bên nhận có khóa đọc dữ liệu.
5. **Chỉ kiểm COUNT theo nhóm nhỏ**, không xét differencing qua nhiều báo cáo.
6. **Chọn k=5 như một ngưỡng pháp lý chung**, không có threat model.
7. **Đếm hàng thay vì người** khi một cá nhân có nhiều record.
8. **Bỏ qua l-diversity/homogeneity**, suy ra thuộc tính nhạy cảm của cả nhóm.
9. **Thêm random noise không có calibration**, tuyên bố differential privacy.
10. **Không quản lý privacy budget** khi xuất nhiều truy vấn.
11. **Biến đổi sau khi đã gửi raw sang vendor**, thay vì giảm dữ liệu trước egress.
12. **Không giới hạn dữ liệu free-text/JSON blob**, detector bỏ sót PII trong một cột.
13. **Che PDF bằng hình chữ nhật**, text layer vẫn có thể copy.
14. **Tin OCR/AI tóm tắt tự loại hết định danh**, không kiểm output thật.
15. **Coi embedding là anonymous mặc định**, bỏ qua membership/linkage.
16. **Gắn output PUBLIC tự động**, không review classification và audience.
17. **Thực hiện retention expiry nhưng không xóa raw staging**, giữ bản sao vô hạn.
18. **Chỉ xóa source**, bỏ qua backup, log, BI, RAG, export, processor.
19. **Xóa source đang có hold/nghĩa vụ**, làm mất chứng cứ.
20. **Dùng nghĩa vụ giữ source để giữ tất cả bản export**, tăng dữ liệu thừa.
21. **Không có người phê duyệt**, developer tự gọi job thành “anonymized”.
22. **Không version rule/source/output**, không thể tái hiện quyết định đã dùng.
23. **Không kiểm người nhận có dữ liệu phụ**, công bố output có thể link.
24. **Không review khi audience mở rộng**, dùng approval nội bộ để public.
25. **Giữ output mãi vì đã anonymous**, không có purpose hoặc retention riêng.
26. **Không đánh giá chất lượng sau suppression**, báo cáo sai hoặc thiên lệch.
27. **Ghi raw before/after vào audit**, tạo thêm bản nhạy cảm khó xóa.
28. **Không kiểm soát query ad-hoc**, người dùng lọc/đếm lặp để suy luận.
29. **Không phân biệt pseudonymized và anonymized**, hạ quyền dữ liệu quá sớm.
30. **Báo all copies deleted khi chỉ primary đã được xác nhận**, che mất các bản còn pending.
31. **Không phục hồi policy sau restore**, dữ liệu raw bị tái xuất.
32. **Dùng synthetic data mà không đánh giá nguồn tạo**, có thể vô tình nhớ lại thông tin thật.
33. **Không phân biệt xóa với ẩn danh hóa**, tạo output không cần thiết khi chỉ nên xóa.
34. **Xem một lần đánh giá là bảo đảm vĩnh viễn**, bỏ qua kỹ thuật/dataset mới.

## 31. Bài thực hành tổng hợp: retention và anonymization cho nền tảng hỗ trợ

Một hệ thống bán hàng và hỗ trợ có những tài sản:

- **A — `customer_profile`:** họ tên, email, địa chỉ, số điện thoại, account ID.
- **B — `support_cases`:** ticket, thời điểm, agent, tenant, nội dung free-text, trạng thái.
- **C — `identity_document`:** ảnh giấy tờ dùng cho xác minh đặc biệt.
- **D — `identity_ocr_text`:** dữ liệu trích xuất có số định danh.
- **E — `verification_status`:** trạng thái cuối của workflow đã duyệt.
- **F — `weekly_support_report`:** báo cáo theo tuần/vùng/nhóm tuổi; hiện chứa `customer_hash`.
- **G — `data_warehouse` và export CSV:** bản raw A+B+E từ nhiều năm trước.
- **H — `rag_chunks` và embeddings:** được tạo từ ticket và OCR text.
- **I — `log/backup/test`:** raw request và bản snapshot từ sản phẩm.
- **J — Processor OCR/BI:** bên nhận có input/output và retention riêng.

Business owner cho biết mục đích tác nghiệp của một số ticket đã hoàn thành. Nhóm BI chỉ cần biết xu hướng lượng ticket được giải quyết theo tuần và nhóm vấn đề. Bản F đang dùng hash email ổn định; một số nhóm chứa 1–2 người. Data scientist muốn thêm ngày sinh chính xác và địa chỉ để phân tích “chuyên sâu”. Một số ticket có nghĩa vụ giữ xác định, số khác không còn purpose/nghĩa vụ; backup chứa bản trước khi xóa.

### Nhiệm vụ

1. Lập **asset/purpose/retention matrix** cho A–J; phân biệt source cần giữ, source cần xóa và output có purpose độc lập.
2. Xác định direct identifiers, quasi-identifiers, sensitive fields, stable linkage keys; giải thích vì sao `customer_hash` không tự anonymous.
3. Thiết kế **anonymization rule YAML** cho một báo cáo chỉ cần xu hướng, gắn owner, trigger, transformations, recipient, test và output retention.
4. Đề xuất dữ liệu output **aggregate**; nêu cách xử lý nhóm 1–2 người, thời gian/vùng quá chi tiết và các đợt report chênh lệch.
5. Phân biệt những gì **k-anonymity** phát hiện được và không phát hiện được; nêu trường hợp homogeneity và dữ liệu bên ngoài.
6. Giải thích khi nào **differential privacy** đáng cân nhắc và những điều kiện không thể bỏ qua nếu triển khai.
7. Xây dựng release gate theo threat model; xác định vì sao một approval cho BI nội bộ không đủ để công bố rộng.
8. Lập kế hoạch xử lý raw A/B/C/D/G/H/I/J theo retention, quyền, nghĩa vụ, lineage, processor copy và backup restore.
9. Viết ba test dương, sáu test âm và hai test về quyền/restore hoặc recipient drift.
10. Đề xuất audit/metric để phản ánh trạng thái candidate, approval, source deletion và pending copies, không lưu raw value.

### Gợi ý đáp án

| Tài sản | Định hướng | Lưu ý |
| --- | --- | --- |
| **A — Profile** | Giữ/xóa theo mục đích tài khoản và nghĩa vụ liên quan | Không giữ vì F cần thống kê |
| **B — Ticket** | Phân loại theo trạng thái, purpose, retention/hold | Free-text có thể chứa PII ngoài schema |
| **C — Ảnh** | Giữ hạn chế khi còn cần, không thì xử lý theo policy | Không đưa ảnh vào report |
| **D — OCR** | Chỉ giữ cho activity xác minh có căn cứ | Xóa ảnh nguồn không tự xóa OCR |
| **E — Status** | Tài sản dẫn xuất có retention/need-to-know riêng | Có thể dùng tính aggregate mà không export từng người |
| **F — Report** | Bỏ stable hash, dùng nhóm rộng/aggregate có review | Nhóm nhỏ/differencing vẫn có rủi ro |
| **G — Warehouse/export** | Kiểm kê raw cũ, giới hạn quyền và xử lý theo retention | Không chỉ sửa dashboard |
| **H — RAG** | ACL, lineage, source version, xóa/invalidate | Embedding không mặc định anonymous |
| **I — Log/backup/test** | Ngừng raw log, synthetic test, backup/restore reconciliation | Không hứa xóa tức thì mọi snapshot |
| **J — Processor** | Xác minh scope, contract, retention, xóa/trả và bằng chứng | Không gán nhãn anonymous cho bản họ đang giữ |

**Ba test dương:** output aggregate không có direct identifier; owner và reviewer chỉ approve đúng version/purpose/recipient sau risk review; source hết mục đích không có hold được xử lý theo retention có ghi scope.

**Tám test âm:** hash email được coi anonymous; nhóm đơn lẻ được publish; PDF còn text layer; query filter lặp suy ra người; RAG chunk raw xuất hiện trong report; dataset join làm tái định danh; quyền view aggregate gọi endpoint source raw; processor tiếp tục giữ bản raw ngoài phạm vi đã đánh giá.

**Test drift:** report được duyệt cho nội bộ nhưng yêu cầu public download phải kích hoạt review mới. **Test restore:** backup phục hồi raw data đã hết retention phải áp lại deletion/access policies trước phục vụ và không tái phát export cũ.

### Câu hỏi tự kiểm tra

- Xóa trường `name` và `email` có tự biến dataset thành anonymous không?
- Hash với cùng đầu vào cho cùng digest có thể liên kết các bản ghi không?
- Nhóm k bản ghi có đảm bảo có k người khác nhau không?
- k-anonymity đạt có loại bỏ hoàn toàn suy luận sensitive attribute không?
- Thêm random noise có tự động là differential privacy không?
- Output aggregate có thể vẫn tiết lộ một người qua differencing không?
- Một output được duyệt nội bộ có mặc nhiên được public không?
- Xóa raw primary có chứng minh backup/processor/RAG không còn raw không?
- Có phải mọi dữ liệu hết retention đều cần biến đổi thành một bản lưu anonymous không?

**Đáp án:** Các câu 1, 3, 4, 5, 7, 8 và 9 là **không**; câu 2 và 6 là **có thể có** (hash xác định có thể liên kết bản ghi; phép so sánh hai báo cáo aggregate có thể làm lộ đóng góp cá nhân). Vì vậy, không được suy ra bảo đảm ẩn danh từ một phép biến đổi hoặc một điều kiện kiểm tra đơn lẻ. Quyết định cần dựa trên **purpose, bối cảnh, nguồn bổ trợ, người nhận, kỹ thuật biến đổi, validation và vòng đời từng bản sao**.

## Ghi nhớ

**Anonymization rule là một quyết định có kiểm soát về việc tạo và sử dụng output giảm khả năng nhận dạng trong mối quan hệ với retention**, không phải một lệnh xóa tên hoặc đổi nhãn `PUBLIC`. Trước khi biến đổi, phải xác định **source, purpose, owner, phân loại, nhóm định danh/quasi-identifier, bên nhận và các bản sao**. Sau khi biến đổi, phải đánh giá khả năng **singling out, linkability, inference**, xem xét nhóm hiếm, truy vấn chênh lệch, nguồn dữ liệu phụ và các giới hạn của k-anonymity hoặc cơ chế thống kê được chọn. Chỉ phát hành **đúng phiên bản output, đúng recipient và mục đích đã được phê duyệt**, đồng thời xử lý raw source, mapping, log, cache, backup, processor và AI/RAG theo retention và quyền riêng. Nếu không có lý do giữ output hoặc không chứng minh được tiêu chí ẩn danh cần thiết, **xóa hoặc tiếp tục lưu hạn chế theo nghĩa vụ hợp lệ** thường đúng hơn việc gắn nhãn “anonymous” không có căn cứ.
