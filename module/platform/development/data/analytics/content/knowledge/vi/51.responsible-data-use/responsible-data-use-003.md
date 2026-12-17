# Ẩn danh, giả danh hóa và giới hạn của việc loại bỏ định danh

## Mục tiêu học tập

Một bảng dữ liệu không còn cột tên hoặc số điện thoại vẫn có thể tiết lộ một người là ai. Ngày sinh, khu vực sinh sống, nghề nghiệp, thời điểm giao dịch hoặc một tổ hợp thuộc tính hiếm có thể được đối chiếu với nguồn khác để nhận diện cá nhân. Vì vậy, xóa tên chỉ là một bước giảm rủi ro; nó không tự động biến dữ liệu thành dữ liệu ẩn danh.

Trong chương **Trách nhiệm với dữ liệu**, bài học này phân biệt **ẩn danh hóa (anonymization)** và **giả danh hóa (pseudonymization)**, giải thích vì sao việc loại bỏ định danh có giới hạn, và hướng dẫn chọn biện pháp bảo vệ phù hợp với mục đích phân tích. Đây là năng lực cần thiết trong **DATA_ANALYTICS**: dùng dữ liệu để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, đồng thời bảo vệ quyền riêng tư và hạn chế việc sử dụng dữ liệu vượt quá mục đích đã được cho phép.

Sau bài này, người học có thể:

1. Phân biệt định danh trực tiếp, định danh gián tiếp và quasi-identifier.
2. Phân biệt ẩn danh hóa, giả danh hóa, masking, tokenization, encryption và aggregation.
3. Giải thích các nguy cơ linkage attack, singling out, inference và re-identification.
4. Hiểu k-anonymity, l-diversity, t-closeness và giới hạn của chúng.
5. Nhận biết differential privacy giúp kiểm soát rủi ro ở đầu ra thống kê như thế nào.
6. Chọn mức độ khái quát hóa, suppression và giảm dữ liệu theo mục đích phân tích.
7. Sử dụng Python/pandas, R và SQL để minh họa việc giảm định danh trên dữ liệu giả lập.
8. Thiết kế quy trình quản trị, kiểm soát truy cập, lưu khóa, retention và review rủi ro.

**Dữ liệu, mã cá nhân, khu vực và kết quả trong bài là giả lập để học tập.** Không dùng dữ liệu khách hàng thật hoặc dữ liệu nhạy cảm để chạy các ví dụ này.

## 1. Vì sao bỏ tên chưa đủ để bảo vệ danh tính?

### 1.1. Ví dụ một bảng đã xóa tên

Giả sử một bảng phân tích có các cột:

| Tuổi | Quận | Giới tính | Ngày khám | Chẩn đoán |
|---:|---|---|---|---|
| 37 | Q.1 | Nữ | 2026-11-02 | A |
| 52 | Q.3 | Nam | 2026-11-04 | B |
| 29 | Q.7 | Nữ | 2026-11-08 | C |

Không còn tên, email hay số điện thoại. Nhưng nếu một người biết đồng nghiệp của mình là nữ, 37 tuổi, sống ở Q.1 và vừa đi khám vào đầu tháng 11, họ có thể suy đoán dòng dữ liệu nào thuộc về người đó. Khi đó, thuộc tính chẩn đoán có thể bị tiết lộ.

Rủi ro xuất hiện vì thông tin trong bảng có thể được liên kết với:

- Bài đăng công khai, hồ sơ nghề nghiệp hoặc thông tin trên mạng xã hội.
- Dữ liệu địa chỉ, bản đồ, danh bạ hoặc danh sách thành viên.
- Một tập dữ liệu khác mà bên nhận đã có.
- Kiến thức cá nhân của người truy cập.
- Các bản phát hành dữ liệu trước đó.

**Danh tính có thể được suy ra từ tổ hợp thuộc tính**, kể cả khi không có một cột nào tự nó nhận diện duy nhất cá nhân.

### 1.2. Ba nhóm thuộc tính

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Direct identifier — định danh trực tiếp** | Có thể nhận diện cá nhân trực tiếp hoặc gần như trực tiếp | Họ tên, số điện thoại, email, số giấy tờ, mã khách hàng có thể tra cứu |
| **Quasi-identifier — định danh bán trực tiếp/gián tiếp** | Một thuộc tính hoặc tổ hợp có thể nhận diện khi liên kết với thông tin khác | Tuổi/ngày sinh, mã bưu chính, khu vực, nghề nghiệp, ngày giao dịch, giới tính |
| **Sensitive attribute — thuộc tính nhạy cảm** | Nội dung có thể gây tổn hại hoặc xâm phạm riêng tư nếu bị tiết lộ | Tình trạng sức khỏe, thu nhập, vị trí, lịch sử mua hàng, tài chính, hành vi |

Phân loại phụ thuộc bối cảnh. Mã khách hàng có thể là định danh trực tiếp nếu người nhận có quyền tra cứu; một ngày giao dịch đơn lẻ có thể ít rủi ro nhưng trở nên nhận diện khi kết hợp với khu vực và loại dịch vụ.

Không có danh sách quasi-identifier cố định cho mọi hệ thống. Cần xét dữ liệu người nhận đã có, mục đích sử dụng, khả năng liên kết, thời gian lưu và môi trường truy cập.

### 1.3. Tấn công liên kết và suy luận

**Linkage attack:** kẻ tấn công kết hợp các trường trong bảng đã loại tên với một nguồn khác có danh tính.

**Singling out:** cô lập một cá nhân hoặc một bản ghi bằng tổ hợp thuộc tính, ngay cả khi chưa biết tên.

**Inference attack:** suy ra một thuộc tính nhạy cảm từ nhóm, mô hình hoặc dữ liệu phụ trợ. Ví dụ, nếu mọi người trong một nhóm nhỏ đều có cùng thuộc tính nhạy cảm, biết một người thuộc nhóm đó có thể tiết lộ thuộc tính của họ.

**Re-identification:** gắn một bản ghi hoặc nhóm bản ghi trở lại một cá nhân cụ thể. Đây có thể là kết quả của linkage, singling out hoặc nguồn phụ trợ khác.

Một bản phát hành có thể không nhận diện được khi đứng riêng, nhưng trở nên nhận diện được khi ghép với một bản phát hành khác hoặc thông tin mới xuất hiện. Vì vậy, đánh giá quyền riêng tư cần xét **tổng thể các dữ liệu có thể kết hợp**, không chỉ một file.

## 2. Phân biệt các kỹ thuật thường bị gọi chung là “ẩn danh”

### 2.1. Anonymization — ẩn danh hóa

Ẩn danh hóa là quá trình biến đổi dữ liệu để cá nhân không còn có thể được nhận diện bằng những phương tiện có khả năng được sử dụng một cách hợp lý trong bối cảnh cụ thể. Việc đánh giá phải xét cả dữ liệu còn lại, thông tin phụ trợ, người nhận, môi trường và công nghệ hiện có.

Không thể kết luận dữ liệu đã ẩn danh chỉ vì:

- Đã xóa tên và số điện thoại.
- Đã thay mã khách hàng bằng một chuỗi khác.
- Đã băm email.
- Đã làm tròn tuổi hoặc bỏ địa chỉ chi tiết.
- Đã xuất một bảng tổng hợp.

Ẩn danh hóa không phải một thao tác đơn lẻ. Đây là **kết luận về mức rủi ro nhận diện còn lại trong bối cảnh sử dụng**, và cần được đánh giá lại khi bối cảnh thay đổi.

### 2.2. Pseudonymization — giả danh hóa

Giả danh hóa thay định danh trực tiếp bằng một mã giả hoặc token. Thông tin bổ sung có thể liên kết mã giả với danh tính được giữ riêng và bảo vệ bằng kiểm soát truy cập.

Ví dụ:

| Bảng định danh được bảo vệ | Bảng phân tích |
|---|---|
| `customer_id = C102` ↔ `token = T8F2` | `token = T8F2`, `orders = 4` |
| Chỉ hệ thống/nhân sự được phép mới tra cứu mapping | Analyst được phép chỉ thấy token và biến cần cho phân tích |

Giả danh hóa giảm việc lộ định danh trực tiếp trong luồng phân tích, nhưng **dữ liệu vẫn có thể liên kết trở lại cá nhân** thông qua mapping, khóa, dữ liệu phụ trợ hoặc hành vi đặc trưng. Trong nhiều khung pháp lý, dữ liệu giả danh hóa vẫn được coi là dữ liệu cá nhân; cách phân loại cụ thể phụ thuộc luật áp dụng.

### 2.3. So sánh nhanh

| Kỹ thuật | Có thể khôi phục/đối chiếu? | Mục đích chính | Giới hạn |
|---|---|---|---|
| **Anonymization** | Không nên còn khả năng nhận diện hợp lý trong bối cảnh đã đánh giá | Giảm khả năng nhận diện cá nhân | Không có bảo đảm tuyệt đối; rủi ro thay đổi theo nguồn phụ trợ |
| **Pseudonymization** | Có thể liên kết lại bằng mapping/key hoặc thông tin phụ trợ | Giảm lộ định danh trực tiếp, vẫn hỗ trợ liên kết có kiểm soát | Không phải dữ liệu vô danh; cần bảo vệ thông tin bổ sung |
| **Masking** | Có thể còn phần giá trị gốc | Ẩn một phần dữ liệu trên giao diện/log | Phần còn lộ có thể vẫn nhận diện |
| **Tokenization** | Có thể tra cứu qua token vault hoặc dịch vụ được bảo vệ | Thay giá trị nhạy cảm bằng token | Vault và quyền truy cập là mục tiêu bảo vệ |
| **Encryption** | Có thể giải mã nếu có khóa | Bảo mật dữ liệu khi lưu/truyền | Không làm dữ liệu thành vô danh; dữ liệu giải mã vẫn nhận diện |
| **Aggregation** | Thường không còn từng dòng cá nhân, nhưng nhóm nhỏ có thể lộ | Chia sẻ thống kê theo nhóm | Nhóm hiếm hoặc nhiều truy vấn có thể tiết lộ thông tin |
| **Synthetic data** | Không phải bản ghi thật nếu được tạo đúng cách | Thử nghiệm, phát triển, minh họa | Có thể ghi nhớ hoặc sao chép dữ liệu gốc nếu tạo không an toàn |

### 2.4. Encryption không đồng nghĩa anonymization

Mã hóa bảo vệ dữ liệu khi người không có khóa truy cập. Người có khóa vẫn có thể giải mã và nhận diện cá nhân. Vì vậy, encryption là biện pháp bảo mật quan trọng, nhưng **không tự biến dữ liệu cá nhân thành dữ liệu ẩn danh**.

### 2.5. Masking không phải xóa định danh hoàn toàn

Ví dụ hiển thị `ng***@example.com` hoặc `****1234` có thể hữu ích cho giao diện hỗ trợ. Tuy nhiên, phần ký tự còn lại có thể đủ để người quen nhận diện. Masking thường phục vụ kiểm soát hiển thị, không thay thế việc đánh giá quasi-identifier trong bản dữ liệu xuất ra.

## 3. Chọn kỹ thuật theo mục đích phân tích

### 3.1. Data minimization — chỉ giữ những gì cần thiết

Trước khi ẩn danh, hãy hỏi:

1. Câu hỏi kinh doanh cần giải đáp là gì?
2. Đơn vị phân tích là người, tài khoản, đơn hàng hay sự kiện?
3. Những trường nào thật sự cần để tính metric?
4. Có thể dùng dữ liệu tổng hợp thay cho dữ liệu cấp cá nhân không?
5. Có cần liên kết qua thời gian không?
6. Ai cần truy cập, trong bao lâu và để làm gì?

Nếu mục tiêu là tổng doanh thu theo tuần và kênh, có thể chỉ cần `week`, `channel`, `order_count` và `net_revenue`. Không nên đưa tên, email, ngày sinh hoặc địa chỉ giao hàng vào dataset chỉ vì nguồn có sẵn các trường đó.

**Loại bỏ ngay từ nguồn** thường an toàn và đơn giản hơn việc thu thập đầy đủ rồi cố gắng che giấu sau đó.

### 3.2. Suppression — loại bỏ trường hoặc nhóm quá hiếm

Suppression có thể xóa:

- Cột không cần cho mục đích phân tích.
- Giá trị hiếm có nguy cơ nhận diện.
- Nhóm có số quan sát dưới ngưỡng đã định.
- Một bản ghi có tổ hợp thuộc tính quá đặc biệt.

Suppression làm giảm khả năng phân tích một số phân khúc. Cần ghi rõ số dòng bị loại và đánh giá xem việc loại nhóm hiếm có gây sai lệch kết quả hoặc bỏ qua nhóm dễ bị tổn thương hay không.

### 3.3. Generalization — khái quát hóa

Thay giá trị chi tiết bằng nhóm rộng hơn:

| Giá trị ban đầu | Giá trị khái quát |
|---|---|
| Tuổi 27 | Nhóm 20–29 |
| Phường cụ thể | Quận hoặc vùng |
| Ngày 2026-11-18 | Tuần 2026-11-16 |
| Nghề nghiệp chi tiết | Nhóm ngành |
| Mã sản phẩm hiếm | Nhóm sản phẩm |

Khái quát hóa giảm độ chi tiết và có thể làm giảm utility. Chọn mức rộng vừa đủ để hỗ trợ câu hỏi kinh doanh, sau đó đo xem kết quả phân tích còn chính xác/đủ hữu ích không.

### 3.4. Perturbation — biến đổi giá trị

Có thể làm tròn, thêm nhiễu, hoán đổi hoặc biến đổi số liệu theo quy tắc. Ví dụ làm tròn tuổi thành nhóm 5 năm hoặc thêm nhiễu vào tổng hợp.

Biến đổi tùy tiện có thể làm sai tổng, tương quan, phân phối hoặc kết quả thử nghiệm. Nếu cần bảo đảm riêng tư có tính toán, phải dùng phương pháp được phân tích chính thức, như differential privacy, thay vì tự thêm một lượng nhiễu không có căn cứ.

### 3.5. Aggregation — tổng hợp

Tổng hợp theo tuần, vùng hoặc nhóm sản phẩm giúp giảm độ chi tiết cấp cá nhân. Tuy nhiên, một nhóm chỉ có một hoặc hai người vẫn có thể tiết lộ thông tin. Việc công bố nhiều bảng tổng hợp khác nhau cũng có thể cho phép lấy hiệu hai tổng để suy ra một cá nhân hoặc nhóm rất nhỏ.

### 3.6. Tokenization và pseudonymization

Thay mã định danh bằng token phù hợp khi cần:

- Theo dõi hành trình một tài khoản qua nhiều lần giao dịch.
- Tính retention/cohort mà không cần analyst biết tên.
- Phân tích thử nghiệm theo user ID.
- Liên kết bảng có kiểm soát trong môi trường được cấp quyền.

Token phải được tạo bằng dịch vụ/thuật toán phù hợp, có kiểm soát mapping hoặc secret key. Tránh dùng số thứ tự tuần tự, email đã băm không khóa, hoặc mã có thể suy ngược từ định danh dễ đoán.

### 3.7. Chọn biện pháp theo câu hỏi

| Mục đích | Dữ liệu tối thiểu có thể cần | Hướng bảo vệ |
|---|---|---|
| Doanh thu theo tuần/kênh | Tuần, kênh, số đơn, doanh thu | Aggregation, bỏ định danh cá nhân |
| Retention theo cohort | Token ổn định, cohort week, event week | Pseudonymization, giới hạn liên kết và retention |
| A/B test theo user | Experiment arm, pseudonymous user key, outcome | Token domain-specific, phân quyền, giới hạn thời gian |
| Phân tích vùng | Region rộng, thời gian tổng hợp | Generalization, suppression nhóm nhỏ |
| Phát triển dashboard | Dữ liệu tổng hợp hoặc synthetic | Không dùng PII thật nếu không cần |
| Review một case cá nhân | Case ID tạm, thông tin tối thiểu | Access có lý do, audit, thời hạn ngắn |

## 4. k-anonymity và các mô hình bảo vệ theo nhóm

### 4.1. k-anonymity là gì?

Một tập dữ liệu đạt **k-anonymity** đối với tập quasi-identifier đã chọn nếu mỗi tổ hợp giá trị quasi-identifier xuất hiện ở ít nhất k bản ghi. Một cá nhân khi đó không bị cô lập bằng riêng tổ hợp thuộc tính đó trong bảng đã phát hành.

Ví dụ, nếu chọn tuổi nhóm, vùng và giới tính làm quasi-identifiers, một nhóm có bốn bản ghi có cùng tổ hợp thuộc tính đạt 4-anonymity theo các trường đó. Điều này **không** có nghĩa cá nhân chắc chắn không thể được nhận diện bằng dữ liệu phụ trợ khác.

### 4.2. Bộ dữ liệu giả lập để quan sát

Giả sử có tám hồ sơ giả lập. Mã P01–P08 chỉ là ID nội bộ của dữ liệu học tập:

| ID | Tuổi | Quận | Giới tính | Thuộc tính nhạy cảm (chẩn đoán) |
|---|---:|---|---|---|
| P01 | 24 | D1 | Nữ | A |
| P02 | 27 | D1 | Nữ | B |
| P03 | 25 | D2 | Nữ | A |
| P04 | 28 | D2 | Nữ | C |
| P05 | 41 | D3 | Nam | A |
| P06 | 44 | D3 | Nam | B |
| P07 | 43 | D4 | Nam | A |
| P08 | 46 | D4 | Nam | C |

Trước khi khái quát hóa, tổ hợp tuổi chính xác + quận + giới tính là duy nhất trong ví dụ. Một người biết tuổi và quận của một cá nhân có thể tìm ra một dòng.

Giả sử ta khái quát:

- Tuổi 20–29 thành nhóm `20–29`, tuổi 40–49 thành `40–49`.
- D1 và D2 thành vùng `North`.
- D3 và D4 thành vùng `South`.

Sau biến đổi, có hai nhóm:

| Nhóm tuổi | Vùng | Giới tính | Số bản ghi | Chẩn đoán khác nhau |
|---|---|---|---:|---:|
| 20–29 | North | Nữ | 4 | 3 |
| 40–49 | South | Nam | 4 | 3 |

Với các quasi-identifier đã chọn, mỗi nhóm có 4 người nên ví dụ đạt **k=4**. Nhưng mỗi nhóm vẫn có phân phối chẩn đoán A=2, B=1, C=1. Nếu người nhận biết trước một người thuộc nhóm thứ nhất, họ vẫn có thể suy ra xác suất chẩn đoán A cao hơn; nếu tất cả thành viên có cùng chẩn đoán thì thuộc tính nhạy cảm bị tiết lộ hoàn toàn dù k lớn.

### 4.3. l-diversity và t-closeness

**l-diversity** bổ sung yêu cầu mỗi nhóm tương đương có đủ sự đa dạng của thuộc tính nhạy cảm. Một biến thể đơn giản là distinct l-diversity: có ít nhất l giá trị nhạy cảm khác nhau trong mỗi nhóm. Với ví dụ trên, mỗi nhóm có ba giá trị chẩn đoán khác nhau nên đạt distinct 3-diversity.

Distinct l-diversity vẫn có thể yếu nếu phân phối bị lệch, ví dụ 98% bản ghi thuộc một loại và 2% thuộc loại còn lại. Người nhận có thông tin nền có thể suy ra thuộc tính với xác suất rất cao.

**t-closeness** yêu cầu phân phối thuộc tính nhạy cảm trong từng nhóm gần với phân phối của toàn bộ dữ liệu theo một thước đo khoảng cách đã chọn. Mục tiêu là giảm việc một nhóm tiết lộ nhiều hơn đáng kể so với phân phối chung. Việc chọn khoảng cách, ngưỡng t và cách xử lý biến liên tục cần chuyên môn; không chỉ kiểm số lượng giá trị khác nhau.

| Mô hình | Kiểm soát điều gì? | Không tự giải quyết |
|---|---|---|
| **k-anonymity** | Khả năng cô lập bằng quasi-identifiers đã định nghĩa | Đồng nhất thuộc tính nhạy cảm, kiến thức nền, liên kết ngoài |
| **l-diversity** | Thiếu đa dạng của thuộc tính nhạy cảm trong nhóm | Phân phối lệch, prior knowledge và suy luận xác suất |
| **t-closeness** | Khác biệt phân phối nhạy cảm giữa nhóm và toàn thể | Mọi loại rò rỉ, sai mô hình khoảng cách hoặc nhiều lần phát hành |

### 4.4. Chọn k không phải chọn một con số thần kỳ

k=5, k=10 hay k=20 không tự động an toàn. Ngưỡng cần căn cứ vào:

- Mức độ nhạy cảm của thuộc tính.
- Khả năng người nhận liên kết dữ liệu phụ trợ.
- Quy mô và độ hiếm của dân số.
- Mức chi tiết của quasi-identifiers.
- Khả năng phát hành lặp lại hoặc truy vấn nhiều lần.
- Hậu quả nếu một cá nhân bị nhận diện.
- Utility cần thiết cho mục đích phân tích.

Với một nhóm dễ bị tổn thương hoặc thuộc tính có hậu quả nghiêm trọng, yêu cầu bảo vệ có thể cao hơn. Không nên dùng một ngưỡng k duy nhất cho mọi dataset.

### 4.5. Giới hạn của suppression theo k

Chỉ lọc các nhóm có count ≥ k chưa đủ:

- Nhóm còn lại có thể vẫn liên kết được với nguồn ngoài.
- Người nhận có thể suy luận thuộc tính nhạy cảm từ nhóm.
- Nhiều bảng phát hành có thể bị differencing attack.
- Kết quả có thể thiên lệch vì các nhóm hiếm bị loại có hệ thống.
- Các lần cập nhật có thể làm lộ ai vừa xuất hiện hoặc rời nhóm.

Vì vậy, k-anonymity là một phép kiểm trên một số trường đã chọn, không phải chứng nhận dữ liệu đã ẩn danh.

## 5. Differential privacy: kiểm soát rò rỉ qua đầu ra thống kê

### 5.1. Ý tưởng

Differential privacy (DP) đưa ra bảo đảm toán học về việc đầu ra của một thuật toán thống kê thay đổi thế nào khi dữ liệu của một cá nhân được thêm vào hoặc bỏ ra. Ý tưởng là một cá nhân không nên làm thay đổi đầu ra quá nhiều để người quan sát có thể suy ra sự hiện diện của họ chỉ từ kết quả đó.

Một định nghĩa thường dùng là (ε, δ)-differential privacy. Với hai dataset lân cận D và D' chỉ khác nhau ở dữ liệu của một cá nhân, thuật toán M thỏa:

\[
\Pr[M(D)\in S]
\le e^{\varepsilon}\Pr[M(D')\in S]+\delta
\]

với mọi tập kết quả S.

- ε (epsilon) điều khiển mức độ riêng tư; nhìn chung ε nhỏ hơn tạo bảo đảm mạnh hơn nhưng thường cần đánh đổi utility.
- δ (delta) là xác suất nhỏ cho phần bảo đảm xấp xỉ; cần được chọn rất cẩn thận theo quy mô và bối cảnh.
- Privacy budget bị tiêu hao khi thực hiện nhiều truy vấn/phát hành; phải theo dõi composition.

### 5.2. DP không phải một thao tác xóa định danh

DP thường được áp dụng cho **thuật toán tạo đầu ra**, chẳng hạn số lượng, tổng hoặc thống kê. Nó không tự biến bảng raw thành dữ liệu ẩn danh để gửi đi. Người triển khai vẫn phải kiểm soát raw data, quyền truy cập, code và output.

DP cũng không xóa các sự thật đã biết từ nguồn khác. Nếu một người công khai một thông tin, DP không thể làm thông tin đó biến mất; nó giới hạn mức đóng góp riêng của dữ liệu cá nhân vào đầu ra của thuật toán.

### 5.3. Sensitivity và clipping

Để thêm nhiễu có bảo đảm, phải biết một cá nhân có thể làm thay đổi kết quả tối đa bao nhiêu (sensitivity). Với tổng chi tiêu, nếu không giới hạn số giao dịch hoặc giá trị mỗi người, sensitivity có thể rất lớn. Thường cần clipping hoặc giới hạn đóng góp trước khi áp dụng cơ chế DP.

Không được tự chọn epsilon, delta hoặc noise scale chỉ để biểu đồ trông ổn. Phải xác định adjacency definition, contribution bounds, privacy budget, utility và threat model.

### 5.4. Composition và phát hành nhiều lần

Nhiều truy vấn DP trên cùng dữ liệu sẽ cộng dồn privacy loss theo quy tắc composition. Một truy vấn tổng doanh thu, một truy vấn theo vùng và mười truy vấn lọc nhóm nhỏ không thể được xem như mười hai lần phát hành độc lập không liên quan.

Quản lý privacy budget cần:

- Danh mục truy vấn/phát hành.
- Chủ sở hữu và mục đích.
- Cơ chế tính budget theo phương pháp đã chọn.
- Kiểm soát truy vấn tùy ý và lặp lại.
- Lưu cấu hình, phiên bản thư viện và ngân sách còn lại.

### 5.5. Khi nào cân nhắc DP?

DP hữu ích khi chia sẻ thống kê hoặc cung cấp truy vấn tổng hợp cho nhiều người dùng, đặc biệt khi cần bảo đảm có thể định lượng trước một số kiểu suy luận về sự hiện diện của cá nhân. Cần triển khai bằng thư viện đã được kiểm chứng và có review chuyên môn.

Nếu chỉ cần báo cáo nội bộ cho một nhóm nhỏ có quyền truy cập, aggregation, minimization và access control có thể là biện pháp phù hợp hơn. Không phải mọi bảng đều cần DP; quyết định phụ thuộc mục đích, rủi ro và utility.

## 6. Python/pandas: generalization, k-anonymity và pseudonymization

### 6.1. Tạo dữ liệu giả lập

Ví dụ dưới dùng Python 3, pandas và thư viện chuẩn. Dữ liệu chỉ gồm tám hồ sơ giả lập ở mục 4.

```python
import pandas as pd

raw = pd.DataFrame([
    ("P01",24,"D1","F","A"),
    ("P02",27,"D1","F","B"),
    ("P03",25,"D2","F","A"),
    ("P04",28,"D2","F","C"),
    ("P05",41,"D3","M","A"),
    ("P06",44,"D3","M","B"),
    ("P07",43,"D4","M","A"),
    ("P08",46,"D4","M","C"),
], columns=[
    "person_id","age","district","sex","diagnosis"
])

assert len(raw) == 8
assert raw["person_id"].is_unique
```

Trong hệ thống thực, direct identifier như person ID phải được bảo vệ theo quyền truy cập. Không dùng ID thật trong notebook, log hoặc artifact chia sẻ.

### 6.2. Khái quát hóa quasi-identifiers

```python
work = raw.copy()
work["age_band"] = pd.cut(
    work["age"],
    bins=[20,30,40,50],
    right=False,
    labels=["20-29","30-39","40-49"],
)
work["region"] = work["district"].map({
    "D1":"North",
    "D2":"North",
    "D3":"South",
    "D4":"South",
})

if work[["age_band","region"]].isna().any().any():
    raise ValueError("Unmapped age or district value")

release = work[
    ["age_band","region","sex","diagnosis"]
].copy()

assert "person_id" not in release.columns
assert "age" not in release.columns
assert "district" not in release.columns
```

Đây là bản giảm định danh ở cấp dòng. Việc bỏ cột ID trực tiếp không tự làm nó thành dữ liệu ẩn danh; quasi-identifiers và chẩn đoán vẫn cần đánh giá rủi ro.

### 6.3. Kiểm tra k-anonymity trên quasi-identifiers đã chọn

```python
quasi = ["age_band","region","sex"]
k = 4

group_stats = (
    release.groupby(quasi, observed=True)
    .agg(
        group_size=("diagnosis","size"),
        distinct_sensitive=("diagnosis","nunique"),
    )
)

print(group_stats)

assert group_stats["group_size"].min() == 4
assert (group_stats["group_size"] >= k).all()
```

Trong ví dụ, hai nhóm đều có bốn bản ghi nên đạt 4-anonymity theo ba quasi-identifiers đã chọn. Nếu có nhóm nhỏ hơn k, một cách xử lý là generalize thêm hoặc suppress nhóm; phải đo số dòng bị loại và utility bị mất.

### 6.4. Kiểm tra l-diversity đơn giản

```python
l = 3
assert (group_stats["distinct_sensitive"] >= l).all()

sensitive_distribution = (
    release.groupby(quasi + ["diagnosis"], observed=True)
    .size()
    .rename("count")
    .reset_index()
)
print(sensitive_distribution)
```

Hai nhóm có ba chẩn đoán khác nhau nên đạt distinct 3-diversity trong ví dụ. Tuy nhiên, phân phối A=2, B=1, C=1 vẫn lệch; một người biết thêm thông tin nền có thể suy luận xác suất. Kiểm tra distinct count không phải đánh giá đầy đủ về l-diversity, t-closeness hoặc re-identification risk.

### 6.5. Suppress nhóm dưới ngưỡng

Nếu mục tiêu là chỉ phát hành các nhóm có ít nhất k bản ghi, có thể lọc bằng thống kê nhóm:

```python
release_with_counts = release.merge(
    group_stats.reset_index(),
    on=quasi,
    how="left",
    validate="many_to_one",
)
candidate = release_with_counts.loc[
    release_with_counts["group_size"] >= k
].copy()

suppressed_rows = len(release_with_counts)-len(candidate)
print({
    "input_rows": len(release),
    "candidate_rows": len(candidate),
    "suppressed_rows": suppressed_rows,
})
```

Trong ví dụ, không có dòng nào bị suppress vì cả hai nhóm đều có bốn người. Trong dữ liệu thật, suppression có thể làm sai lệch phân tích nếu nhóm hiếm có đặc điểm khác biệt; phải báo cáo số lượng và đánh giá bias.

### 6.6. Tạo pseudonymous key bằng HMAC

Nếu cần theo dõi cùng một khách hàng qua nhiều lần giao dịch, có thể dùng HMAC với secret key được quản lý. Ví dụ:

```python
import hashlib
import hmac
import os

def pseudonymize_customer(customer_id, namespace, secret):
    if not customer_id:
        raise ValueError("customer_id is required")
    message = f"{namespace}:{customer_id}".encode("utf-8")
    return hmac.new(
        secret,
        message,
        hashlib.sha256,
    ).hexdigest()

# Retrieve this value from a secret manager at runtime.
secret = os.environ["ANALYTICS_TOKEN_KEY"].encode("utf-8")

token_a = pseudonymize_customer(
    "C102", "retention-analysis-v1", secret
)
token_b = pseudonymize_customer(
    "C102", "retention-analysis-v1", secret
)
token_other_domain = pseudonymize_customer(
    "C102", "support-analysis-v1", secret
)

assert token_a == token_b
assert token_a != token_other_domain
```

HMAC tạo mã ổn định để liên kết trong cùng namespace; nó **không phải anonymization**. Người nhận có token vẫn có thể theo dõi cùng một cá nhân trong namespace đó. Namespace giúp tách mục đích, nhưng môi trường rủi ro cao nên dùng key riêng theo domain/service qua KMS hoặc secret manager.

Secret nên được tạo bằng bộ sinh ngẫu nhiên mật mã hoặc KMS với entropy cao; không dùng mật khẩu do người dùng tự đặt làm key. Nếu secret được lưu dưới dạng Base64 trong biến môi trường, ứng dụng phải dùng đúng quy ước encode/decode đã thống nhất. Không in key ra log để debug.

Không thay HMAC bằng SHA-256 thuần trên email/số điện thoại: không gian giá trị có thể đoán được và kẻ tấn công có thể băm danh sách ứng viên để đối chiếu. Không dùng hàm `hash()` tích hợp của Python cho pseudonymization; hàm này không phải thuật toán mật mã và có thể thay đổi giữa process.

HMAC không giải mã ngược về customer ID. Tuy vậy, nếu secret bị lộ, attacker có thể thử các ID dự đoán được và so token. Vì thế cần bảo vệ key, giới hạn truy cập, audit, version key và kế hoạch rotation. Nếu cần khôi phục định danh, dùng token vault/mapping service riêng có quyền truy cập chặt chẽ.

### 6.7. Token vault khác HMAC như thế nào?

Token vault tạo token ngẫu nhiên và lưu mapping trong một dịch vụ riêng:

```text
Protected identity store:
  customer_id <-> random_token
  access: tokenization service only

Analytics dataset:
  random_token, cohort_week, outcome
  access: approved analyst role

Re-identification:
  requires authorized request, approval and audit
```

Vault hỗ trợ liên kết ngược khi có phê duyệt, nhưng chính mapping store trở thành tài sản nhạy cảm cần bảo vệ. Không gửi mapping cùng dataset phân tích hoặc đặt chung quyền truy cập.

### 6.8. Key rotation và liên kết theo thời gian

Khi đổi key, token HMAC sẽ thay đổi. Điều này có thể làm gián đoạn cohort hoặc longitudinal analysis. Trước rotation cần xác định:

- Có cần liên kết dữ liệu cũ và mới không?
- Có thể chuyển token qua dịch vụ được phép không?
- Key version nào áp dụng cho từng bản ghi?
- Ai được phép thực hiện migration?
- Có thể bỏ mapping cũ khi hết mục đích không?

Không giữ key cũ vô thời hạn chỉ để tiện join. Quyết định cần cân bằng continuity, mục đích sử dụng, thời hạn lưu và rủi ro.

## 7. R base: khái quát hóa và kiểm tra nhóm tương đương

### 7.1. Dựng dữ liệu giả lập

```r
raw <- data.frame(
  person_id=c("P01","P02","P03","P04",
              "P05","P06","P07","P08"),
  age=c(24,27,25,28,41,44,43,46),
  district=c("D1","D1","D2","D2",
             "D3","D3","D4","D4"),
  sex=c("F","F","F","F","M","M","M","M"),
  diagnosis=c("A","B","A","C","A","B","A","C")
)
stopifnot(
  nrow(raw)==8L,
  !anyDuplicated(raw$person_id)
)
```

### 7.2. Generalize và loại direct identifier

```r
work <- raw
work$age_band <- cut(
  work$age,
  breaks=c(20,30,40,50),
  right=FALSE,
  labels=c("20-29","30-39","40-49")
)
work$region <- ifelse(
  work$district %in% c("D1","D2"),
  "North",
  ifelse(
    work$district %in% c("D3","D4"),
    "South",
    NA_character_
  )
)
stopifnot(
  !anyNA(work$age_band),
  !anyNA(work$region)
)

release <- work[
  ,c("age_band","region","sex","diagnosis"),
  drop=FALSE
]
stopifnot(
  !("person_id" %in% names(release)),
  !("age" %in% names(release)),
  !("district" %in% names(release))
)
```

### 7.3. Kiểm k và distinct l

```r
quasi <- c("age_band","region","sex")
group_size <- aggregate(
  diagnosis ~ age_band+region+sex,
  data=release,
  FUN=length
)
names(group_size)[names(group_size)=="diagnosis"] <- "n"

distinct_sensitive <- aggregate(
  diagnosis ~ age_band+region+sex,
  data=release,
  FUN=function(x) length(unique(x))
)
names(distinct_sensitive)[
  names(distinct_sensitive)=="diagnosis"
] <- "distinct_l"

checks <- merge(
  group_size,distinct_sensitive,
  by=quasi,all=TRUE
)
print(checks)
stopifnot(
  min(checks$n)==4L,
  all(checks$n>=4L),
  all(checks$distinct_l>=3L)
)
```

Trong ví dụ, các nhóm đạt k=4 và distinct l=3 theo thuộc tính nhạy cảm đã chọn. Cần đánh giá thêm phân phối chẩn đoán, nguồn phụ trợ, các lần phát hành và tác động utility trước khi quyết định chia sẻ.

### 7.4. Suppression minh họa

```r
k <- 4L
safe_keys <- checks[
  checks$n>=k,
  quasi,
  drop=FALSE
]
candidate <- merge(
  release,safe_keys,
  by=quasi,
  all=FALSE
)
suppressed_rows <- nrow(release)-nrow(candidate)
stopifnot(nrow(candidate)==8L)
cat("Suppressed rows:",suppressed_rows,"\n")
```

Đây chỉ là phép lọc nhóm nhỏ dựa trên một tập quasi-identifier. Nó không chứng minh bảng đã ẩn danh, cũng không kiểm soát các truy vấn khác có thể kết hợp để suy ra nhóm đã suppress.

## 8. SQL: giảm định danh ở tầng truy vấn

### 8.1. Generalize và tổng hợp theo nhóm

Giả sử bảng nguồn có một dòng cho mỗi người trong bộ dữ liệu giả lập, với các cột person_id, age, district, sex và diagnosis. Query minh họa:

```sql
WITH generalized AS (
  SELECT
    CASE
      WHEN age >= 20 AND age < 30 THEN '20-29'
      WHEN age >= 30 AND age < 40 THEN '30-39'
      WHEN age >= 40 AND age < 50 THEN '40-49'
      ELSE NULL
    END AS age_band,
    CASE
      WHEN district IN ('D1','D2') THEN 'North'
      WHEN district IN ('D3','D4') THEN 'South'
      ELSE NULL
    END AS region,
    sex,
    diagnosis
  FROM protected.customer_profile
  WHERE age >= 20 AND age < 50
),
grouped AS (
  SELECT
    age_band,
    region,
    sex,
    COUNT(*) AS group_size,
    COUNT(DISTINCT diagnosis) AS distinct_sensitive
  FROM generalized
  WHERE age_band IS NOT NULL
    AND region IS NOT NULL
  GROUP BY age_band,region,sex
)
SELECT
  age_band,
  region,
  sex,
  group_size,
  distinct_sensitive
FROM grouped
WHERE group_size >= 4
ORDER BY age_band,region,sex;
```

Ví dụ giả định mỗi dòng tương ứng một cá nhân và nguồn đã được kiểm soát. Query chỉ trả thống kê nhóm, không trả person_id. Điều kiện HAVING/group_size ≥ 4 là minh họa cho k=4, **không phải ngưỡng bảo đảm an toàn**.

### 8.2. Không xuất quasi-identifiers chi tiết cùng lúc

Một lỗi thường gặp là xóa person_id nhưng vẫn xuất ngày sinh chính xác, địa chỉ chi tiết và timestamp. Query nên chỉ chọn các trường đã được duyệt:

```sql
SELECT
  DATE_TRUNC('week',event_date)::date AS event_week,
  approved_region AS region,
  product_category,
  COUNT(DISTINCT pseudonymous_customer_key) AS customers,
  SUM(net_revenue) AS net_revenue
FROM approved_analytics_view
WHERE event_date >= DATE '2026-10-01'
  AND event_date < DATE '2026-12-01'
GROUP BY 1,2,3
HAVING COUNT(DISTINCT pseudonymous_customer_key) >= 10;
```

Query này là ví dụ về aggregation có ngưỡng. Việc đếm distinct pseudonymous key chỉ hỗ trợ xác định quy mô nhóm; token vẫn là pseudonymous identifier. Nếu chia sẻ đầu ra ra ngoài, phải xét differencing, query composition, nhóm hiếm và quyền truy cập.

### 8.3. Chống differencing và truy vấn lặp

Giả sử một người dùng được phép xem tổng doanh thu của vùng North, rồi xem tổng doanh thu North trừ một khách hàng cụ thể. Nếu hai kết quả chỉ khác nhau bởi một người, phép trừ có thể tiết lộ đóng góp của người đó.

Kiểm soát có thể gồm:

- Chỉ phát hành query đã được duyệt, không cho filter tùy ý trên nhóm nhỏ.
- Áp dụng suppression nhất quán cho các bảng liên quan.
- Theo dõi truy vấn trước đó và khả năng lấy hiệu giữa các kết quả.
- Giới hạn số lần truy vấn và nhóm thuộc tính được phép.
- Dùng differential privacy khi cần bảo đảm toán học cho đầu ra.
- Review tổng thể các bản phát hành thay vì kiểm từng query riêng.

### 8.4. Quyền truy cập view không thay thế data governance

View chỉ chọn trường cần thiết giúp giảm bề mặt rủi ro, nhưng vẫn cần:

- Quyền truy cập theo vai trò.
- Kiểm soát query và export.
- Logging/audit phù hợp.
- Giới hạn thời gian và mục đích sử dụng.
- Review các join có thể tái nhận diện.

Không cấp quyền đọc bảng mapping hoặc raw identity cho analyst chỉ vì họ cần xem báo cáo tổng hợp.

## 9. Đánh giá rủi ro tái nhận diện theo bối cảnh

### 9.1. Xác định người nhận và năng lực của họ

Không thể đánh giá một dataset trong khoảng trống. Cần mô tả:

- **Data subject:** dữ liệu mô tả ai và họ có thể chịu tác động gì?
- **Recipient:** nhân viên nội bộ, đối tác, nhà cung cấp hay công chúng?
- **Auxiliary information:** người nhận có thể có nguồn dữ liệu nào khác?
- **Access environment:** dữ liệu được xem trong secure workspace hay tải về thiết bị cá nhân?
- **Purpose:** mục đích được duyệt là gì?
- **Retention:** giữ trong bao lâu và ai có thể sao chép?
- **Release pattern:** đây là lần phát hành đơn lẻ hay một chuỗi file/dashboard/query?

Một bảng có thể chấp nhận được trong môi trường kiểm soát chặt, nhưng không phù hợp để tải công khai. **Ẩn danh là đánh giá theo bối cảnh**, không phải nhãn bất biến gắn vào file.

### 9.2. Lập threat model

Một threat model cơ bản:

| Tài sản cần bảo vệ | Tác nhân/nguồn rủi ro | Kịch bản | Kiểm soát |
|---|---|---|---|
| Danh tính | Người nhận có dữ liệu công khai | Linkage qua tuổi/vùng/thời điểm | Generalization, suppression, review liên kết |
| Thuộc tính nhạy cảm | Người xem bảng nhóm | Nhóm nhỏ đồng nhất thuộc tính | l-diversity/t-closeness hoặc DP |
| Mapping token | Analyst hoặc attacker lấy được vault | Tra token về khách hàng | Tách vault, least privilege, audit |
| Secret key | Key bị lộ từ code/log | Tạo lại token cho ID dự đoán được | Secret manager, HMAC, rotation |
| Lịch sử truy vấn | Người dùng query nhiều lần | Differencing attack | Query control, privacy budget, audit |
| Dữ liệu lịch sử | Nhiều bản phát hành | Join qua thời gian để tái nhận diện | Release inventory, version/review |
| Raw export | Thiết bị cá nhân hoặc file chia sẻ | Mất kiểm soát bản sao | Secure workspace, DLP, retention |

Threat model cần được cập nhật khi đổi người nhận, mục đích, trường dữ liệu, nguồn phụ trợ hoặc công nghệ.

### 9.3. Ước lượng rủi ro và utility

Không chỉ hỏi “có thể nhận diện không?”, hãy hỏi:

1. Một cá nhân có thể bị nhận diện với mức khả thi nào?
2. Nếu nhận diện, thuộc tính gì bị tiết lộ?
3. Hậu quả có thể là gì: phân biệt đối xử, lừa đảo, tổn hại danh tiếng, mất an toàn hay xâm phạm quyền riêng tư?
4. Ai có khả năng thực hiện tấn công và họ có động cơ gì?
5. Kiểm soát hiện tại làm giảm xác suất hoặc tác động đến đâu?
6. Sau generalization/suppression, phân tích còn trả lời được câu hỏi không?

Một bảng rủi ro có thể dùng likelihood × impact để ưu tiên, nhưng điểm số không thay thế đánh giá định tính và chuyên môn. Rủi ro thấp theo một giả định có thể tăng mạnh nếu dữ liệu mới được công khai hoặc chia sẻ rộng hơn.

### 9.4. Utility loss — bảo vệ dữ liệu cũng có chi phí phân tích

Khái quát hóa và suppression có thể:

- Làm mất độ chính xác ở cấp địa bàn hoặc thời gian.
- Làm nhóm hiếm biến mất khỏi phân tích.
- Thay đổi phân phối hoặc tỷ lệ.
- Làm yếu khả năng kiểm định giả thuyết.
- Làm sai cohort/retention nếu token không ổn định.
- Làm giảm khả năng phát hiện bất thường.

Đo utility trước và sau biến đổi:

| Phân tích | Kiểm tra utility |
|---|---|
| Doanh thu theo vùng | Chênh tổng, phân phối vùng, tỷ lệ nhóm bị suppress |
| Retention | Tính nhất quán token, cohort size, bias do mất liên kết |
| A/B test | Balance giữa arm, outcome coverage, power và precision |
| Forecast | Sai số theo kỳ, segment và thời điểm |
| Anomaly detection | Tỷ lệ phát hiện, false positive/negative sau generalization |

Không tối ưu privacy bằng cách làm dữ liệu vô dụng mà không nói rõ. Cũng không giữ chi tiết quá mức chỉ để tăng độ chính xác khi mục đích không cần.

### 9.5. Cẩn trọng với dữ liệu hiếm và nhóm dễ bị tổn thương

Các nhóm nhỏ theo tuổi, vùng, nghề nghiệp, tình trạng sức khỏe hoặc sự kiện hiếm có thể dễ bị nhận diện hơn. Suppression có thể giảm rủi ro nhưng cũng có thể loại bỏ đúng nhóm cần được nghiên cứu.

Hãy:

- Đánh giá riêng các nhóm nhạy cảm/hiếm.
- Không mặc định nhóm nhỏ có thể bị bỏ qua.
- Xem xét báo cáo tổng hợp cấp cao hơn hoặc phương pháp thống kê bảo vệ riêng tư.
- Ghi nhận tác động utility và ai bị mất khỏi phân tích.
- Xin review của privacy/data owner trước khi chia sẻ.

## 10. Quản trị pseudonym và khóa

### 10.1. Tách vai trò và hệ thống

Một kiến trúc có thể gồm:

```mermaid
flowchart LR
    A["Identity source"] --> B["Tokenization service"]
    B --> C["Protected token vault / key service"]
    B --> D["Pseudonymous analytics dataset"]
    D --> E["Approved analyst workspace"]
    E --> F["Aggregated or reviewed output"]
    C -. "authorized, audited re-link only" .-> B
```

Mục tiêu là analyst có thể thực hiện phép phân tích cần thiết mà không cần quyền truy cập bảng mapping. Việc liên kết ngược chỉ xảy ra khi có lý do được phê duyệt và được ghi audit.

### 10.2. Quản lý secret key

Nếu dùng HMAC:

- Tạo key ngẫu nhiên có entropy cao bằng hệ thống quản lý khóa.
- Lưu trong secret manager/KMS, không commit vào Git hoặc notebook.
- Chỉ cấp quyền sử dụng key cho service identity cần thiết.
- Phân tách key theo domain/mục đích để hạn chế liên kết xuyên hệ thống.
- Lưu key version, ngày hiệu lực và rotation procedure.
- Audit việc sử dụng key và điều tra truy cập bất thường.
- Không ghi key, raw ID hoặc token đầy đủ vào log nếu không cần.

Một namespace trong message HMAC giúp phân tách logic, nhưng **không thay thế key separation** nếu hai nhóm có thể dùng chung secret.

### 10.3. Bảng mapping/token vault

Nếu cần khôi phục định danh, mapping phải:

- Được lưu riêng khỏi dataset phân tích.
- Mã hóa khi lưu/truyền.
- Có access control và approval theo từng mục đích.
- Có audit cho thao tác lookup/export.
- Có retention và deletion rule.
- Có quy trình xử lý khi token/key bị lộ.

Không gửi mapping cho analyst cùng file giả danh hóa; điều đó triệt tiêu mục tiêu tách quyền.

### 10.4. Stable token và nguy cơ liên kết chéo

Một token ổn định giúp phân tích retention hoặc hành vi qua thời gian, nhưng cũng cho phép liên kết các bảng và phát hiện hành vi cá nhân. Cân nhắc:

- Token riêng theo mục đích hoặc project.
- Giới hạn thời gian token được phép hoạt động.
- Không dùng cùng token cho marketing, fraud, support và research nếu không có căn cứ.
- Hạn chế join ngoài phạm vi đã duyệt.
- Dùng aggregation khi không cần theo dõi cấp cá nhân.

Stable pseudonym là một công cụ phân tích có giá trị nhưng cũng là một định danh giả có khả năng liên kết. Cần quản trị như tài sản nhạy cảm.

## 11. Vòng đời dữ liệu và giới hạn mục đích

### 11.1. Trước khi thu thập

- Xác định mục đích cụ thể và câu hỏi phân tích.
- Chỉ thu thập trường cần thiết.
- Xác định cơ sở xử lý/quyền sử dụng phù hợp với bối cảnh và chính sách.
- Xác định ai là owner và ai là recipient.
- Đặt thời hạn lưu, retention và deletion.
- Đánh giá có cần dữ liệu cấp cá nhân hay có thể dùng aggregate/synthetic.

### 11.2. Trong khi xử lý

- Tách raw identity khỏi analytical dataset.
- Pseudonymize/tokenize trước khi cấp cho nhóm phân tích khi phù hợp.
- Áp dụng least privilege, secure workspace và audit.
- Kiểm tra output, log, export và temporary files.
- Giới hạn join và truy vấn vượt mục đích.
- Review mọi thay đổi về schema, recipient và use case.

### 11.3. Khi chia sẻ

- Xác định chính xác người nhận và mục đích.
- Chia sẻ mức chi tiết thấp nhất đủ dùng.
- Review quasi-identifiers và linkage risk.
- Xem xét các bản phát hành trước đó và khả năng differencing.
- Có điều khoản/kiểm soát cấm re-identification nếu phù hợp.
- Không xem thỏa thuận cấm tái nhận diện là biện pháp kỹ thuật duy nhất.
- Ghi lại dataset version, người nhận, ngày và phạm vi.

### 11.4. Khi hết mục đích

- Xóa hoặc ẩn danh theo chính sách đã duyệt.
- Xóa mapping/token key nếu không còn mục đích liên kết.
- Xử lý backup, export và bản sao theo retention policy.
- Giữ lại metadata audit tối thiểu nếu được phép.
- Ghi nhận bằng chứng hoàn tất và owner chịu trách nhiệm.

Không giữ dữ liệu giả danh hóa mãi chỉ vì nó không chứa tên. Nếu còn liên kết được với cá nhân, vẫn phải quản trị theo rủi ro và quy định áp dụng.

### 11.5. Khi có yêu cầu truy cập hoặc xóa dữ liệu

Quy trình phải biết dữ liệu được lưu ở đâu, token nào liên quan, output nào có thể bị ảnh hưởng và cách xử lý bản sao. Nếu token được tạo theo namespace, mapping/service cần hỗ trợ tra cứu theo đúng quyền và mục đích.

Không tự ý xóa một bản ghi khỏi output đã phát hành mà không đánh giá ảnh hưởng tới thống kê, backup, audit và các consumer. Cần phối hợp data owner/privacy/legal theo quy trình hiện hành.

## 12. Quyết định kỹ thuật theo tình huống

| Tình huống | Cách tiếp cận có thể phù hợp | Điều phải kiểm tra |
|---|---|---|
| Dashboard tổng doanh thu | Aggregate theo tuần/kênh, bỏ customer ID | Nhóm nhỏ, differencing, output sharing |
| Cohort retention | Token domain-specific, cohort/week | Linkability, key control, retention |
| A/B test | Pseudonymous experiment key | Assignment integrity, cross-arm linkage, access |
| Dữ liệu nghiên cứu chia sẻ rộng | Generalization/suppression, có thể DP | Threat model, utility, nhiều lần phát hành |
| Môi trường dev/test | Synthetic hoặc fixture giả lập | Không sao chép nguyên bản ghi thật |
| Điều tra một giao dịch | Temporary case token, quyền giới hạn | Approval, audit, thời hạn và xóa sau mục đích |
| Đối soát tài chính cần trace | Token vault hoặc quyền truy cập có kiểm soát | Separation of duties, audit và legal basis |

Không có kỹ thuật nào tốt nhất trong mọi tình huống. Chọn biện pháp theo câu hỏi, mức độ nhạy cảm, recipient, rủi ro liên kết và độ chính xác cần thiết.

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Xóa tên rồi gọi là anonymized | Quasi-identifiers vẫn có thể nhận diện | Đánh giá tổ hợp thuộc tính và nguồn phụ trợ |
| Băm email bằng SHA-256 thuần | Email có không gian đoán được, dễ dictionary attack | Dùng HMAC/key management hoặc token vault |
| Dùng Python hash() | Không phải hash mật mã, có thể đổi giữa process | Dùng thư viện mật mã phù hợp |
| Gọi HMAC là anonymization | Token vẫn ổn định và liên kết được | Ghi rõ pseudonymization và giới hạn join |
| Để mapping cạnh dataset | Người nhận có thể liên kết ngay | Tách vault, service identity và approval |
| Dùng một token cho mọi mục đích | Liên kết chéo giữa hệ thống dễ hơn | Token/key theo domain và purpose |
| Mã hóa rồi chia sẻ không kiểm soát | Người có key có thể giải mã | Access control, key separation, recipient review |
| Mask vài ký tự rồi xuất rộng | Phần còn lại có thể đủ nhận diện | Xét toàn bộ trường và bối cảnh người nhận |
| Chỉ kiểm k-anonymity | Không bảo vệ attribute disclosure | Xem l-diversity, t-closeness, prior knowledge |
| Chọn k=5 như bảo đảm tuyệt đối | Rủi ro phụ thuộc bối cảnh và nguồn phụ trợ | Threat model và đánh giá định kỳ |
| Chỉ suppress nhóm nhỏ trong một file | Nhiều file có thể bị differencing | Release inventory và query composition review |
| Xuất tổng hợp có nhóm một người | Tổng hợp vẫn có thể tiết lộ | Threshold, aggregation, DP hoặc không phát hành |
| Thêm noise tùy ý | Không có bảo đảm DP và có thể làm sai utility | Cơ chế đã được phân tích, privacy budget |
| Coi synthetic data luôn an toàn | Model có thể ghi nhớ hoặc sao chép mẫu hiếm | Kiểm tra disclosure và phương pháp tạo |
| Giữ token vô thời hạn | Linkability tăng theo thời gian | Retention, rotation và deletion |
| Log raw ID để debug | Log tạo thêm một kho định danh | Mask, request ID, access-limited audit |
| Không đánh giá utility loss | Nhóm hiếm có thể biến mất, kết quả thiên lệch | So sánh trước/sau và ghi suppression |
| Không xét người nhận | Môi trường khác nhau có nguồn phụ trợ khác nhau | Đánh giá theo recipient và access environment |
| Cho phép join tùy ý | Dataset được bảo vệ riêng lẻ nhưng lộ khi kết hợp | Approved joins, query control, audit |
| Không quản lý key rotation | Token cũ/mới có thể liên kết ngoài ý muốn | Version key và quy trình migration |
| Chia sẻ mapping “cho tiện” | Mất separation of duties | Chỉ re-link theo phê duyệt, ghi audit |
| Không ghi mục đích và thời hạn | Dữ liệu bị tái sử dụng không kiểm soát | Purpose limitation và retention schedule |

### 13.1. Ví dụ một lần phát hành thất bại

Một nhóm phân tích gửi file có tuổi, quận, giới tính và chẩn đoán cho đối tác. Họ xóa tên và mã khách hàng, nhưng vẫn giữ ngày khám chính xác. Đối tác có một danh sách sự kiện công khai theo ngày và quận, có thể ghép để tìm ra người. Sau đó nhóm gửi thêm một bảng khác có cùng tuổi và quận nhưng số liệu đã lọc một nhóm nhỏ; lấy hiệu hai bảng có thể tiết lộ số liệu của nhóm đó.

Điểm sai không chỉ nằm ở việc thiếu xóa tên. Nhóm đã:

1. Không xác định nguồn phụ trợ đối tác có thể có.
2. Không đánh giá quasi-identifiers kết hợp.
3. Không xem xét các lần phát hành trước/sau.
4. Không kiểm soát truy vấn và differencing.
5. Không đánh giá hậu quả và utility của việc giữ ngày chi tiết.
6. Không có review độc lập trước khi chia sẻ.

Quy trình tốt hơn là xác định mục đích, giảm dữ liệu, khái quát thời gian/vùng, đánh giá nhóm nhỏ và các bản phát hành liên quan, kiểm tra utility, xin phê duyệt và ghi release record.

### 13.2. Mẫu đánh giá trước khi chia sẻ

| Câu hỏi | Bằng chứng cần ghi |
|---|---|
| Mục đích và căn cứ sử dụng? | Purpose, owner, approval |
| Người nhận là ai? | Tổ chức, vai trò, môi trường truy cập |
| Trường nào trực tiếp nhận diện? | Data inventory |
| Quasi-identifiers nào có thể kết hợp? | Threat model và linkage review |
| Thuộc tính nhạy cảm nào được giữ? | Sensitive attribute inventory |
| Có mapping/key không? | Vault/key owner, access policy |
| Các bản phát hành nào có liên quan? | Release inventory |
| Biện pháp đã áp dụng? | Generalization, suppression, aggregation, DP |
| Rủi ro còn lại? | Likelihood, impact, mitigations |
| Utility bị mất? | Metric comparison, suppressed records |
| Thời hạn lưu/xóa? | Retention/deletion schedule |
| Ai phê duyệt và khi nào review lại? | Decision record |

Đánh giá này nên có data owner và privacy/security reviewer phù hợp với mức rủi ro; analyst không tự gắn nhãn “đã ẩn danh” chỉ dựa vào một phép kiểm.

## 14. Bài tập tự luyện

### Bài 1 — Nhận diện thuộc tính

Với bảng có tên, email, tuổi, quận, ngày giao dịch, kênh và loại sản phẩm, hãy phân loại direct identifiers, quasi-identifiers và sensitive attributes. Giải thích vì sao phân loại phụ thuộc mục đích và recipient.

### Bài 2 — Vì sao xóa tên chưa đủ?

Một bảng bỏ tên/email nhưng giữ tuổi chính xác, quận và ngày khám. Hãy mô tả một linkage attack có thể xảy ra và đề xuất hai cách giảm rủi ro.

### Bài 3 — Phân biệt kỹ thuật

Giải thích điểm khác nhau giữa anonymization, pseudonymization, tokenization, masking và encryption. Kỹ thuật nào cho phép liên kết có kiểm soát?

### Bài 4 — Chọn dữ liệu tối thiểu

Mục tiêu là tính doanh thu theo tuần và kênh. Những trường nào cần thiết? Những trường nào nên loại bỏ trước khi cấp dataset cho analyst?

### Bài 5 — k-anonymity

Một bảng có quasi-identifier là tuổi nhóm, vùng và giới tính. Các nhóm có kích thước 5, 5, 2 và 1. Bảng có đạt 4-anonymity không? Có thể xử lý hai nhóm nhỏ thế nào?

### Bài 6 — l-diversity

Một nhóm k=10 có 10 người cùng một chẩn đoán. Vì sao k-anonymity không ngăn disclosure? Distinct l-diversity có giúp không?

### Bài 7 — Giới hạn của l-diversity

Một nhóm có 100 người: 98 người thuộc loại A, 2 người thuộc loại B. Nhóm đạt distinct 2-diversity nhưng rủi ro suy luận còn gì?

### Bài 8 — t-closeness

Giải thích vì sao t-closeness so sánh phân phối thuộc tính nhạy cảm của từng nhóm với phân phối toàn bộ dữ liệu. Khi nào cần thận trọng với biến liên tục?

### Bài 9 — HMAC

Vì sao HMAC với secret key an toàn hơn SHA-256 thuần khi pseudonymize một ID dễ đoán? Vì sao token HMAC vẫn không phải anonymization?

### Bài 10 — Token vault

Một nhóm cần liên kết token về customer ID khi xử lý yêu cầu hỗ trợ được phê duyệt. Hãy đề xuất cách tổ chức mapping, quyền truy cập, audit và thời hạn.

### Bài 11 — Differential privacy

Giải thích epsilon, delta, sensitivity và privacy budget. Vì sao nhiều truy vấn trên cùng dataset cần theo dõi composition?

### Bài 12 — Aggregation và differencing

Một người xem tổng của nhóm A, rồi xem tổng nhóm A trừ một thành viên. Vì sao hai kết quả có thể làm lộ đóng góp của cá nhân? Nêu ba biện pháp kiểm soát.

### Bài 13 — Đánh đổi utility

Suppression loại bỏ phần lớn nhóm hiếm. Điều này có thể làm sai lệch kết luận phân khúc hoặc fairness ra sao? Đề xuất cách đánh giá.

### Bài 14 — Chọn phương án theo mục đích

Chọn cách bảo vệ cho ba mục tiêu: dashboard doanh thu tuần/kênh; cohort retention 6 tháng; chia sẻ nghiên cứu tổng hợp với nhiều bên. Nêu dữ liệu tối thiểu và kiểm soát chính.

### Bài 15 — Đánh giá phát hành

Viết một threat model ngắn cho việc chia sẻ bảng giả danh hóa với đối tác. Xác định tài sản, recipient, nguồn phụ trợ, tấn công có thể xảy ra, tác động, kiểm soát và owner phê duyệt.

## 15. Đáp án và cách tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm</summary>

**Bài 1 — Phân loại.**

- Tên và email thường là direct identifiers.
- Tuổi, quận và ngày giao dịch thường là quasi-identifiers, nhất là khi kết hợp.
- Loại sản phẩm có thể là thuộc tính nhạy cảm tùy mặt hàng và bối cảnh.
- Kênh có thể là biến phân tích ít nhạy cảm hơn, nhưng vẫn có thể góp phần nhận diện nếu kết hợp với thời gian/vị trí.

Recipient có thể có dữ liệu phụ trợ khác nhau; một trường không nhạy cảm trong một bối cảnh có thể trở thành quasi-identifier trong bối cảnh khác.

**Bài 2 — Linkage attack.** Người nhận biết một người sống ở quận cụ thể và có cuộc hẹn vào ngày nhất định; họ đối chiếu tuổi/quận/ngày khám với bảng đã xóa tên để tìm bản ghi. Có thể giảm rủi ro bằng generalize ngày thành tuần/tháng, quận thành vùng rộng hơn, suppress nhóm hiếm hoặc chỉ phát hành thống kê tổng hợp. Cần đánh giá utility và các nguồn phụ trợ khác.

**Bài 3 — Phân biệt.**

- Anonymization hướng tới giảm khả năng nhận diện hợp lý trong bối cảnh.
- Pseudonymization thay direct identifier bằng mã giả, nhưng vẫn có thể liên kết.
- Tokenization thay giá trị bằng token; mapping có thể nằm trong vault.
- Masking chỉ che một phần giá trị hiển thị.
- Encryption bảo vệ nội dung bằng khóa và có thể giải mã.

Pseudonymization/tokenization hỗ trợ liên kết có kiểm soát; encryption cho phép khôi phục khi có key. Không kỹ thuật nào trong số đó tự chứng minh dữ liệu đã ẩn danh.

**Bài 4 — Data minimization.** Để tính doanh thu theo tuần/kênh có thể cần order date hoặc week, channel, status, gross, discount và refund theo metric contract. Có thể aggregate sớm thành week/channel/order count/net revenue. Nên bỏ tên, email, số điện thoại, địa chỉ chi tiết, ngày sinh, mã khách hàng và các trường không tham gia phép tính. Nếu cần chống double count, giữ order key trong môi trường xử lý có kiểm soát rồi loại khỏi output chia sẻ.

**Bài 5 — k-anonymity.** Nhóm nhỏ nhất là 1 nên không đạt 4-anonymity. Có thể generalize tuổi/vùng/giới tính thêm để gộp nhóm, hoặc suppress nhóm nhỏ. Cần kiểm utility và bias; không xóa nhóm hiếm mà không ghi nhận tác động.

**Bài 6 — l-diversity.** k=10 chỉ nói có 10 người cùng quasi-identifier; nếu cả 10 cùng chẩn đoán thì biết một người thuộc nhóm có thể tiết lộ chẩn đoán. Distinct l-diversity yêu cầu nhiều giá trị nhạy cảm khác nhau, nên nhóm đồng nhất không đạt l lớn hơn 1. Nhưng l-diversity vẫn có thể bị skewness/prior knowledge.

**Bài 7 — Skewness.** Nhóm 98/2 đạt distinct 2-diversity nhưng xác suất A là 98%. Nếu người nhận biết một người thuộc nhóm, họ có thể suy ra A với độ tin cậy cao. Cần xem phân phối, prior knowledge, t-closeness hoặc phương pháp DP phù hợp.

**Bài 8 — t-closeness.** Nếu phân phối nhạy cảm trong nhóm khác mạnh so với toàn thể, việc biết cá nhân thuộc nhóm sẽ tiết lộ thêm thông tin. t-closeness giới hạn khoảng cách giữa hai phân phối. Với biến liên tục, cần chọn khoảng cách/thang đo và cách xử lý outlier, binning, support; lựa chọn này có thể ảnh hưởng kết quả và phải được review.

**Bài 9 — HMAC.** SHA-256 thuần trên ID dễ đoán cho phép attacker băm danh sách ứng viên và đối chiếu. HMAC dùng secret key khiến việc kiểm tra ứng viên khó hơn khi key còn an toàn. Tuy nhiên token ổn định vẫn cho phép liên kết bản ghi; nếu key bị lộ hoặc có nguồn phụ trợ, nhận diện vẫn có thể xảy ra. Vì vậy đó là pseudonymization, không phải anonymization.

**Bài 10 — Token vault.** Lưu mapping trong dịch vụ riêng, mã hóa, least privilege và chỉ cho tokenization service/role được phê duyệt lookup. Mỗi lần re-link phải có ticket/approval, mục đích, người thực hiện và audit log. Đặt retention, deletion và key rotation; không cấp mapping cho toàn bộ nhóm analyst.

**Bài 11 — Differential privacy.**

- Epsilon (ε) điều khiển mức chênh cho phép giữa hai dataset lân cận; ε thấp hơn thường cho bảo đảm mạnh hơn.
- Delta (δ) là phần xác suất nhỏ của bảo đảm xấp xỉ.
- Sensitivity là mức thay đổi tối đa của truy vấn khi thêm/bỏ đóng góp một cá nhân.
- Privacy budget theo dõi tổng privacy loss qua nhiều truy vấn/phát hành.

Nhiều truy vấn có thể kết hợp để suy ra thông tin; composition cho biết privacy loss tích lũy. Không thể đánh giá một query đơn lẻ rồi bỏ qua lịch sử phát hành.

**Bài 12 — Differencing.** Nếu tổng nhóm A và tổng nhóm A trừ một người được công bố, lấy hiệu cho ra đóng góp của cá nhân. Biện pháp: ngưỡng/suppression nhất quán, query control và audit lịch sử, giới hạn filter tùy ý, aggregation theo nhóm rộng hơn, hoặc DP có privacy budget.

**Bài 13 — Utility/fairness.** Nhóm hiếm có thể bị loại nhiều hơn, làm kết quả không đại diện và che khuất tác động lên nhóm dễ bị tổn thương. So sánh phân phối và KPI trước/sau suppression, tỷ lệ bị loại theo segment, missingness và kết quả fairness; cân nhắc generalization hoặc phương pháp bảo vệ khác thay vì xóa tự động.

**Bài 14 — Chọn phương án.**

- Dashboard doanh thu tuần/kênh: aggregate, bỏ customer ID và trường cá nhân; kiểm nhóm nhỏ, differencing và access.
- Cohort retention 6 tháng: token domain-specific ổn định, cohort week/event week; giới hạn join, quyền truy cập, key/mapping và retention.
- Chia sẻ nghiên cứu tổng hợp nhiều bên: minimization, generalization/suppression, review release history; cân nhắc DP nếu cần chia sẻ truy vấn/thống kê nhiều lần và có privacy budget.

**Bài 15 — Threat model mẫu.**

| Thành phần | Ví dụ |
|---|---|
| Asset | Danh tính và thuộc tính giao dịch/sức khỏe |
| Recipient | Đối tác phân tích bên ngoài |
| Auxiliary data | Hồ sơ công khai, dữ liệu địa chỉ, bản phát hành cũ |
| Attack | Link token/age/region/time với nguồn phụ trợ; differencing giữa báo cáo |
| Impact | Nhận diện cá nhân, tiết lộ thuộc tính, phân biệt đối xử |
| Controls | Token riêng theo mục đích, bỏ trường thừa, generalize, suppression, secure workspace, cấm export tùy ý, audit |
| Residual risk | Token ổn định vẫn linkable; đối tác có thể có dữ liệu phụ trợ chưa biết |
| Owner | Data owner và privacy/security reviewer phê duyệt; analyst chịu trách nhiệm tài liệu hóa |

Nếu rủi ro còn cao hoặc không thể đánh giá nguồn phụ trợ, không phát hành cho tới khi có biện pháp bổ sung hoặc thay đổi mục đích/phạm vi.

</details>

## 16. Synthetic data và giới hạn của dữ liệu giả lập

### 16.1. Synthetic data là gì?

Synthetic data là dữ liệu được tạo ra bằng quy tắc, mô hình hoặc thuật toán để mô phỏng một số đặc điểm của dữ liệu nguồn. Nó có thể hữu ích cho:

- Phát triển pipeline và kiểm thử schema.
- Tạo ví dụ đào tạo không dùng hồ sơ khách hàng thật.
- Thử giao diện dashboard.
- Kiểm tra logic xử lý giá trị hiếm hoặc lỗi.

Ví dụ tám hồ sơ P01–P08 trong bài được tạo thủ công, không phải bản sao của người thật. Chúng dùng để kiểm tra logic generalization và group size.

### 16.2. Synthetic data không mặc nhiên an toàn

Nếu mô hình sinh dữ liệu học quá sát các bản ghi huấn luyện, nó có thể ghi nhớ hoặc tái tạo các mẫu hiếm. Attacker có thể thử:

- Membership inference: suy đoán một cá nhân có nằm trong tập huấn luyện không.
- Attribute inference: suy đoán thuộc tính nhạy cảm từ output.
- Nearest-neighbor/linkage: tìm bản ghi synthetic quá giống một cá nhân thật.
- Memorization: phát hiện output lặp lại bản ghi hoặc tổ hợp hiếm.

Vì vậy, cần kiểm tra mức độ giống bản ghi, nhóm hiếm, membership/attribute disclosure và khả năng liên kết. Nếu yêu cầu bảo đảm quyền riêng tư mạnh, cân nhắc DP trong quá trình sinh dữ liệu hoặc phương pháp đã được kiểm chứng.

### 16.3. Chọn synthetic hay dữ liệu đã giảm định danh?

| Mục đích | Lựa chọn có thể phù hợp |
|---|---|
| Kiểm schema, pipeline và UI | Synthetic fixture được tạo thủ công |
| Kiểm hiệu năng trên volume lớn | Synthetic có phân phối và edge cases được kiểm soát |
| Phân tích outcome thực tế | Dữ liệu thật trong môi trường được cấp quyền hoặc output đã được bảo vệ phù hợp |
| Chia sẻ nghiên cứu | Aggregate/DP hoặc synthetic đã được đánh giá disclosure |

Synthetic data có thể không giữ được các quan hệ phức tạp, tỷ lệ hiếm hoặc cấu trúc causal của dữ liệu thật. Không dùng nó để kết luận business outcome nếu chưa xác nhận utility và tính đại diện.

## 17. Quy trình quyết định trước khi chia sẻ dữ liệu

### 17.1. Sáu bước release review

1. **Xác định mục đích:** câu hỏi kinh doanh, consumer, decision và thời hạn.
2. **Giảm dữ liệu:** loại trường không cần, chọn grain, giữ ít thuộc tính nhất.
3. **Đánh giá định danh:** direct identifiers, quasi-identifiers, sensitive attributes và nguồn phụ trợ.
4. **Chọn biện pháp:** generalization, suppression, aggregation, pseudonymization, tokenization hoặc DP theo yêu cầu.
5. **Kiểm tra rủi ro và utility:** linkage, singling out, inference, differencing, utility loss và nhóm bị ảnh hưởng.
6. **Phê duyệt và ghi nhận:** owner, recipient, release version, access, retention, audit và review date.

### 17.2. Điều kiện dừng phát hành

Không phát hành nếu:

- Chưa rõ mục đích hoặc recipient.
- Còn direct identifier không cần thiết.
- Có nhóm nhỏ/hiếm chưa được đánh giá.
- Mapping/key có thể truy cập ngoài quyền được duyệt.
- Có khả năng differencing qua các bảng hoặc query trước đó mà chưa kiểm soát.
- Dữ liệu nhạy cảm có thể bị suy ra với xác suất/hậu quả không chấp nhận được.
- Không có owner phê duyệt hoặc retention/deletion plan.
- Không thể đánh giá nguồn phụ trợ quan trọng của recipient.

Nếu phải phát hành trong khi còn rủi ro, cần ghi rõ rủi ro còn lại, biện pháp bù đắp, người chấp nhận rủi ro và thời hạn review. Không tự gắn nhãn “anonymous” để bỏ qua quy trình phê duyệt.

### 17.3. Phân biệt vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác định mục đích và utility cần thiết |
| Data owner/steward | Xác nhận nguồn, schema, quyền sử dụng và retention |
| Analyst | Giảm dữ liệu, mô tả biến đổi, đánh giá utility và tài liệu hóa |
| Privacy/security reviewer | Review threat model, biện pháp và rủi ro còn lại |
| Recipient owner | Chịu trách nhiệm môi trường, truy cập và sử dụng đúng mục đích |
| Legal/compliance (khi cần) | Đánh giá nghĩa vụ theo luật/chính sách áp dụng |

Analyst có thể đề xuất kỹ thuật nhưng không nên tự phê duyệt việc chia sẻ dữ liệu nhạy cảm khi không có thẩm quyền.

### 17.4. Ghi nhận thay đổi sau khi phát hành

Khi đổi trường, recipient, mục đích hoặc kỹ thuật:

- Tạo release version mới.
- Ghi input snapshot và transformation version.
- Cập nhật threat model và utility review.
- Đánh giá các file đã phát hành trước đó.
- Xem xét key rotation hoặc thu hồi quyền.
- Thông báo recipient nếu có thay đổi ảnh hưởng cách sử dụng.
- Lưu quyết định, owner và ngày review tiếp theo.

Rủi ro nhận diện thay đổi theo thời gian. Một bản phát hành cũ cần được đánh giá lại khi xuất hiện dữ liệu phụ trợ mới, công nghệ mới hoặc thay đổi môi trường truy cập.

## 18. Checklist trước khi gọi dữ liệu là ẩn danh hoặc chia sẻ

### A. Mục đích và dữ liệu

- [ ] Mục đích, câu hỏi phân tích và recipient được ghi rõ.
- [ ] Đã xác định grain và đơn vị phân tích.
- [ ] Chỉ giữ các trường cần thiết.
- [ ] Direct identifiers được loại bỏ hoặc bảo vệ phù hợp.
- [ ] Quasi-identifiers được đánh giá theo tổ hợp và bối cảnh.
- [ ] Sensitive attributes được nhận diện và phân loại.
- [ ] Nguồn phụ trợ mà recipient có thể dùng đã được xem xét.
- [ ] Các bản phát hành trước và khả năng liên kết chéo đã được kiểm tra.

### B. Kỹ thuật bảo vệ

- [ ] Đã phân biệt anonymization, pseudonymization, masking, tokenization và encryption.
- [ ] Không gọi hash/token ổn định là anonymization.
- [ ] Nếu dùng HMAC, secret key có entropy cao và nằm trong secret manager/KMS.
- [ ] Không dùng SHA-256 thuần cho ID dễ đoán hoặc Python hash() để tạo pseudonym.
- [ ] Mapping/token vault được tách và giới hạn quyền.
- [ ] Token/key được tách theo domain/mục đích khi cần.
- [ ] Generalization/suppression được kiểm tra utility và bias.
- [ ] Nếu dùng k-anonymity, đã xét l-diversity/t-closeness và linkage risk.
- [ ] Nếu dùng DP, đã xác định adjacency, sensitivity, epsilon, delta và privacy budget.
- [ ] Nếu dùng synthetic data, đã kiểm tra disclosure/memorization và utility.

### C. Rủi ro và kiểm soát

- [ ] Đã xem xét linkage, singling out, inference và re-identification.
- [ ] Đã đánh giá nhóm nhỏ/hiếm và nhóm dễ bị tổn thương.
- [ ] Đã kiểm tra differencing và query composition.
- [ ] Access control, audit và secure environment đã được xác định.
- [ ] Log, export, backup và temporary files không làm lộ định danh.
- [ ] Retention, deletion và key rotation có owner.
- [ ] Có đánh giá rủi ro còn lại và phương án xử lý.

### D. Phê duyệt và bàn giao

- [ ] Business/data owner đã xác nhận mục đích và utility.
- [ ] Privacy/security reviewer đã xem threat model khi cần.
- [ ] Recipient, quyền truy cập và giới hạn sử dụng được ghi.
- [ ] Release version, ngày phát hành và transformation version được lưu.
- [ ] Có retention/deletion date và review date.
- [ ] Có người chịu trách nhiệm khi xuất hiện rủi ro hoặc yêu cầu re-identification.
- [ ] Không tự tuyên bố tuân thủ pháp luật nếu chưa có review theo luật áp dụng.

## Ghi nhớ

**Ẩn danh hóa và giả danh hóa là hai kết quả khác nhau.** Giả danh hóa thay định danh trực tiếp bằng token hoặc mã giả để giảm lộ danh tính trong luồng phân tích, nhưng dữ liệu vẫn có thể liên kết qua mapping, key, thông tin phụ trợ hoặc các bản phát hành khác. Ẩn danh hóa đòi hỏi đánh giá khả năng nhận diện còn lại trong bối cảnh cụ thể; xóa tên, băm email, mã hóa hoặc xuất bảng tổng hợp không tự chứng minh điều đó. Quasi-identifiers như tuổi, vùng, ngày và nghề nghiệp có thể kết hợp thành dấu vết riêng biệt. k-anonymity giúp hạn chế cô lập bằng một tập thuộc tính, nhưng cần xét disclosure của thuộc tính nhạy cảm qua l-diversity, t-closeness, prior knowledge và differencing. Differential privacy cung cấp bảo đảm định lượng cho đầu ra thuật toán khi được thiết kế và quản lý privacy budget đúng cách; nó không thay thế bảo vệ raw data. Trong **DATA_ANALYTICS**, hãy bắt đầu từ mục đích và data minimization, chọn kỹ thuật phù hợp, đo utility loss, kiểm soát khóa/truy cập/retention và ghi lại người phê duyệt. **Không có một phép biến đổi duy nhất bảo đảm an toàn trong mọi bối cảnh; trách nhiệm là đánh giá rủi ro còn lại trước và sau khi chia sẻ.**
