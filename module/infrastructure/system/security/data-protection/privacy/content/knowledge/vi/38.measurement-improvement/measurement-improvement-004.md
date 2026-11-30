# Tỷ lệ trường dữ liệu không sử dụng

## 1. Vì sao phải đo trường dữ liệu không sử dụng?

Ứng dụng và nền tảng dữ liệu thường thu thập ngày càng nhiều trường: ban đầu phục vụ một tính năng, sau đó được thêm vào API, cơ sở dữ liệu, sự kiện analytics, log, data warehouse, công cụ tìm kiếm và bản xuất. Khi sản phẩm thay đổi, một số trường không còn phục vụ mục đích đã xác định nhưng vẫn được thu thập, sao chép hoặc lưu giữ. **Tỷ lệ trường dữ liệu không sử dụng** là một chỉ số giúp tổ chức phát hiện sự tích lũy đó để ưu tiên **giảm thu thập và giảm lưu giữ dữ liệu cá nhân**.

Ví dụ, một biểu mẫu đặt lịch từng thu **nghề nghiệp** để cung cấp báo cáo định kỳ. Tính năng báo cáo đã ngừng, không còn quy trình nào cần nghề nghiệp, nhưng ứng dụng vẫn yêu cầu người dùng nhập, API tiếp tục gửi và database vẫn giữ dữ liệu. Dù trường không được đưa lên giao diện, tổ chức vẫn đang xử lý thông tin mà có thể không còn cần thiết.

Trong chương **Đo lường và cải tiến** thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**, chỉ số này hỗ trợ **Privacy by Design** trong vòng đời dữ liệu cá nhân: xác định mục đích rõ ràng, thu thập tối thiểu, minh bạch, bảo vệ quyền của chủ thể dữ liệu, giới hạn chia sẻ, lưu giữ và xóa, cùng đánh giá tác động quyền riêng tư khi cần.

Sau bài học, người học có thể:

1. Định nghĩa rõ **“trường dữ liệu”, “được sử dụng”, “không sử dụng”, “chưa xác minh” và “ngoại lệ cần duy trì”**.
2. Tính tỷ lệ theo tử số, mẫu số và kỳ quan sát có thể tái lập, không đánh đồng thiếu bằng chứng với không sử dụng.
3. Thu thập tín hiệu từ data catalog, code, query, API, event schema, data lineage, hợp đồng và owner mà không tự tạo thêm kênh rò rỉ PII.
4. Phân tích các trường hợp dữ liệu ít được truy cập nhưng vẫn có mục đích hợp lệ, nghĩa vụ lưu giữ hoặc giá trị điều tra.
5. Xây kế hoạch giảm thu thập, thu hẹp quyền, ngừng nhân bản, đặt thời hạn giữ, xóa có kiểm soát và xác minh kết quả.
6. Báo cáo kết quả qua dashboard với **độ bao phủ, mức độ nhạy cảm và giới hạn đo lường**, thay vì dùng một tỷ lệ đơn lẻ để khẳng định hệ thống đã tuân thủ đầy đủ.

## 2. Các khái niệm cần thống nhất trước khi đo

### 2.1. “Trường dữ liệu” là đơn vị nào?

Trường có thể là:

- Cột của một bảng hoặc thuộc tính trong document/collection.
- Thuộc tính của request/response API.
- Property trong sự kiện analytics, message queue hoặc telemetry.
- Trường của file CSV, bản xuất hoặc hệ thống đối tác.
- Trường được suy ra từ nhiều giá trị, ví dụ **risk_score** hoặc nhóm hành vi.
- Metadata như installation ID, IP, request ID, vị trí hoặc timestamp chi tiết nếu liên quan đến cá nhân.

**Đơn vị đếm phải nhất quán:** một lựa chọn thông dụng là **field instance** — một trường trong một data contract hoặc dataset cụ thể, có **field_id ổn định**. Ví dụ **email** trong bảng khách hàng và **email** trong sự kiện marketing được tính là **hai instance** vì mục đích, nơi lưu, quyền và vòng đời có thể khác nhau. Đếm theo tên trường duy nhất trên toàn công ty có thể che giấu những bản sao không cần thiết.

Nếu catalog có nhiều bản sao vật lý của cùng một logical field, cần xác định rõ đang đo **logical field** hay **physical field instance**. Không trộn hai cách đếm trong cùng một chuỗi KPI.

### 2.2. “Được sử dụng” không đơn giản là “có truy vấn”

Một trường có thể phục vụ mục đích hợp lệ khi:

- Là dữ liệu bắt buộc cho quy trình nghiệp vụ đang vận hành.
- Được đọc để cung cấp một chức năng cho chủ thể dữ liệu.
- Dùng trong kiểm tra tính toàn vẹn, chống gian lận hoặc bảo mật theo phạm vi đã duyệt.
- Được lưu để đáp ứng nghĩa vụ lưu giữ có căn cứ, dù chưa được đọc trong kỳ quan sát.
- Cần cho khôi phục sự cố, đối soát kế toán hoặc xử lý yêu cầu dữ liệu với điều kiện phù hợp.

Ngược lại, một trường được truy vấn hàng nghìn lần chỉ vì **debug log, đồng bộ vô điều kiện hoặc bảng dữ liệu được SELECT *** không đủ chứng minh việc thu thập nó là cần thiết hay hợp lệ. **Tần suất truy cập** là bằng chứng kỹ thuật, không phải kết luận về **mục đích và tính cần thiết**.

### 2.3. Bốn trạng thái phân loại hữu ích

| Trạng thái | Ý nghĩa | Điều kiện xem xét |
| --- | --- | --- |
| **USED_JUSTIFIED** | Có mục đích hiện hành, owner xác nhận và có chứng cứ sử dụng/nhu cầu hợp lệ | Liên kết tới feature, data contract, policy, workflow hoặc bằng chứng phù hợp |
| **CONFIRMED_UNUSED** | Không còn mục đích/nhu cầu hợp lệ được xác định, đã kiểm các đường sử dụng chính và owner xác nhận | Có biên bản rà soát và phạm vi chứng cứ; sẵn sàng đánh giá phương án loại bỏ |
| **UNKNOWN** | Chưa đủ chứng cứ để biết còn dùng hoặc có nghĩa vụ giữ hay không | Thiếu lineage, owner, khoảng thời gian, dữ liệu từ bên thứ ba hoặc test |
| **REQUIRED_RETENTION_ONLY** | Không cần cho chức năng đang chạy nhưng phải được giữ theo một căn cứ/điều kiện được xác minh | Cần hạn chế truy cập và sử dụng lại, áp dụng thời hạn và ngày kết thúc ngoại lệ |

Trong một số hệ thống có thể dùng trạng thái **UNDER_REVIEW** hoặc **DEPRECATED_PENDING_REMOVAL**. Quan trọng là định nghĩa rõ chúng có thuộc **tử số KPI** không, có thể đổi thành **đã xác nhận không sử dụng** tại thời điểm nào, và ai được quyền phê duyệt.

**Lưu ý quan trọng:** **REQUIRED_RETENTION_ONLY** không tương đương “đang được dùng thường xuyên”, và cũng không nên bị xóa chỉ để cải thiện KPI. Báo cáo trạng thái này thành nhóm riêng, kèm lý do và quy tắc kết thúc lưu giữ.

## 3. Định nghĩa công thức và ranh giới đo lường

### 3.1. Công thức chính

Với **tập S** gồm các field instance dữ liệu cá nhân thuộc phạm vi được phê duyệt tại một thời điểm chốt:

\[
\text{Tỷ lệ trường đã xác nhận không sử dụng (\%)} =
\frac{N_{\text{CONFIRMED\_UNUSED}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

Trong đó:

- **N_IN_SCOPE:** tổng số field instance thuộc phạm vi đã công bố, gồm cả trường chưa đủ bằng chứng.
- **N_CONFIRMED_UNUSED:** số trường có kết luận **CONFIRMED_UNUSED** theo quy trình xác minh.
- Kỳ đo, tiêu chí đưa vào phạm vi, catalog snapshot và phiên bản phân loại phải được ghi rõ.

**Đừng loại trường chưa kiểm khỏi mẫu số mà không công bố.** Nếu chỉ tính trên những trường dễ quan sát, tỷ lệ có thể bị thiên lệch. Có thể báo cáo thêm tỷ lệ trong nhóm đã đánh giá, nhưng phải gắn nhãn khác và kèm tỷ lệ chưa xác minh.

### 3.2. Các chỉ số đi kèm bắt buộc để hiểu đúng kết quả

\[
\text{Coverage (\%)} =
\frac{N_{\text{USED\_JUSTIFIED}}+N_{\text{CONFIRMED\_UNUSED}}+N_{\text{REQUIRED\_RETENTION\_ONLY}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

\[
\text{Unknown (\%)} =
\frac{N_{\text{UNKNOWN}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

Để dễ diễn giải, nên báo cáo riêng:

- **Confirmed unused rate:** tỷ lệ đã có bằng chứng đủ để coi không còn sử dụng.
- **Assessment coverage:** tỷ lệ đã phân loại xong, gồm cả những trường phải lưu theo căn cứ độc lập.
- **Unknown rate:** tỷ lệ chưa thể kết luận, cần bổ sung bằng chứng.
- **Retention-only rate:** tỷ lệ cần lưu nhưng không nên dùng lại cho mục đích khác.
- **Remediation completion:** trong số trường được phê duyệt loại bỏ, bao nhiêu đã dừng thu, dừng phân phối và xử lý dữ liệu tồn dư theo kế hoạch.

Nếu nhóm muốn tính “tỷ lệ không sử dụng trong các trường đã đánh giá”, có thể dùng **N_CONFIRMED_UNUSED / (N_IN_SCOPE − N_UNKNOWN)**, nhưng phải trình bày đúng tên và không thay nó bằng tỷ lệ toàn phạm vi khi báo cáo xu hướng.

### 3.3. Ví dụ tính với 100 field instance giả lập

Giả sử tại ngày chốt, một sản phẩm có **100 field instance** dữ liệu cá nhân thuộc phạm vi đã thống nhất:

| Phân loại | Số trường |
| --- | ---: |
| USED_JUSTIFIED | 60 |
| CONFIRMED_UNUSED | 18 |
| REQUIRED_RETENTION_ONLY | 10 |
| UNKNOWN | 12 |
| **Tổng** | **100** |

Kết quả:

- **Confirmed unused rate = 18/100 = 18%**.
- **Coverage = (60 + 18 + 10)/100 = 88%**.
- **Unknown rate = 12/100 = 12%**.
- **Retention-only rate = 10/100 = 10%**.
- Nếu chỉ xét **88 trường đã phân loại**, tỷ lệ không sử dụng là **18/88 ≈ 20,45%**; số này không nên thay thế tỷ lệ 18% cho toàn bộ 100 trường.

Nếu **12 trường chưa xác minh** sau này đều được xác nhận không dùng, con số toàn phạm vi sẽ là **30%**; nếu tất cả đều có mục đích hợp lệ, con số vẫn **18%**, với giả định phạm vi không đổi. Đây là một cách thể hiện **độ bất định của phép đo**, không phải dự báo. Việc biết 18% không cho phép kết luận 82% trường còn lại là cần thiết.

## 4. Xác định phạm vi để chỉ số có ý nghĩa

### 4.1. Ranh giới dữ liệu cá nhân

Trước tiên cần xác định có tính:

- Trường nhận diện trực tiếp như tên, email, số điện thoại, ID.
- Trường nhận diện gián tiếp: IP, mã thiết bị, lịch sử truy vấn, vị trí và quasi-identifier.
- Trường nhạy cảm: sức khỏe, tài chính, dữ liệu trẻ em, dữ liệu có thể gây tác động đáng kể.
- Trường suy ra: phân khúc, điểm rủi ro, hồ sơ hành vi, embedding có thể liên kết tới người.
- Trường trong telemetry, crash log và event bus mà nhóm sản phẩm thường bỏ qua.

Không phân loại bằng cách chỉ tìm những cột tên **name**, **email**, **phone**. Trường có mã giả danh hoặc hash ổn định vẫn có thể là dữ liệu cá nhân khi có thể liên kết/tái định danh theo bối cảnh.

### 4.2. Ranh giới hạ tầng và phiên bản

Nêu rõ sản phẩm, tenant, bộ phận, hệ thống, môi trường, bản sao, thời gian chốt và kỳ quan sát. Ví dụ:

> “Chỉ số của tháng 11/2026 dựa trên field instance của các dataset và event schema production thuộc sản phẩm X được catalog ghi nhận tại 30/11/2026, có điều chỉnh theo danh mục dữ liệu cá nhân. Kiểm tra hoạt động sử dụng trong các luồng đã liệt kê ở 90 ngày gần nhất, đồng thời rà các quy trình ít chạy, mục đích và nghĩa vụ giữ dữ liệu độc lập. Không bao gồm dữ liệu từ những hệ thống đối tác chưa có đủ quyền quan sát; các trường tương ứng được đưa vào nhóm UNKNOWN hoặc ghi nhận phạm vi chưa được kiểm kê.”

**90 ngày chỉ là khoảng minh họa**, không phải thời gian chuẩn áp dụng cho mọi sản phẩm. Nếu có nghiệp vụ hàng năm, báo cáo thuế hoặc sự kiện khẩn cấp, một cửa sổ 90 ngày không đủ. Việc ghi “không có truy vấn trong 90 ngày” chỉ là **tín hiệu rà soát**, không chứng minh trường không cần thiết.

### 4.3. Chọn đơn vị đếm và phiên bản snapshot

Nếu cùng trường **home_address** được lặp ở form, API, bảng chính, data warehouse và vendor:

- **Logical-field metric:** có thể đếm một thuộc tính logic của hoạt động xử lý.
- **Field-instance metric:** đếm từng nơi xử lý/lưu theo data contract hoặc dataset, thuận tiện phát hiện bản sao.

Hai cách đo trả lời câu hỏi khác nhau. Cần giữ một **inventory snapshot** có ID, thời điểm, mapping nguồn và nguyên tắc xử lý trường bị đổi tên, chia/tách hoặc chuyển hệ thống. Không xem sự thay đổi số trường chỉ vì refactor schema là cải thiện quyền riêng tư khi lượng dữ liệu và mục đích vẫn như cũ.

## 5. Thu thập tín hiệu: dùng gì để biết một trường còn được sử dụng?

Không nên kết luận chỉ bằng một truy vấn thống kê. Hãy kết hợp **bằng chứng kỹ thuật, nghiệp vụ và chính sách**.

| Nguồn bằng chứng | Câu hỏi có thể trả lời | Giới hạn |
| --- | --- | --- |
| **Data catalog / schema registry** | Trường nào tồn tại, nằm ở dataset/event nào, owner là ai? | Tồn tại không đồng nghĩa còn cần thiết. |
| **Code search / static analysis** | Có code đọc/ghi, serialize, tính toán, validate trường không? | Có thể bỏ sót code động, feature flag hoặc job ngoài repo. |
| **Query audit / lineage** | Trường được đọc, join, group hoặc xuất trong luồng nào? | SELECT * và bản ghi kế thừa có thể tạo tín hiệu dùng giả. |
| **API contract / SDK event catalog** | Payload nào thu, trả, ghi và chuyển tiếp trường? | Contract có thể khác hành vi thực của SDK/production. |
| **Pipeline DAG / ETL mapping** | Trường đi qua các bước và tới hệ thống nào? | Được chuyển tiếp không chứng minh cần cho mục đích cuối. |
| **Business owner / feature owner** | Mục đích, chức năng, nhu cầu hiếm xảy ra và kết quả nghiệp vụ là gì? | Tự khai cần đối chiếu, có thể lỗi thời. |
| **Retention và nghĩa vụ lưu giữ** | Có phải giữ trường dù không đọc thường xuyên không? | Phải xác nhận căn cứ và giới hạn thời gian, không viện dẫn mơ hồ. |
| **DSR / incident / security workflow** | Có cần dữ liệu để thực hiện yêu cầu hợp lệ hoặc điều tra có căn cứ? | Không có nghĩa được giữ mọi trường vô thời hạn. |
| **Vendor assessment và export** | Trường có đang chuyển ra ngoài tổ chức, mục đích nào? | Dữ liệu đã gửi có thể tồn tại sau khi nguồn không còn dùng. |

### 5.1. Quan sát “read” không đủ

Một cột được **SELECT *** hàng nghìn lần để cung cấp toàn bộ object tới tầng sau, nhưng tầng sau không bao giờ đọc nó. Chỉ số truy vấn có thể cho rằng trường “được sử dụng” dù nó chỉ **được sao chép**. Cần lần theo đến **consumer thực**, mục đích và phép xử lý có giá trị.

Ngược lại, một trường phục vụ quy trình khôi phục khẩn cấp có thể **không có lần đọc nào** trong cửa sổ ngắn nhưng vẫn có mục đích hợp lệ. Vì vậy nhãn CONFIRMED_UNUSED cần review theo chính sách, không phải kết quả của điều kiện kỹ thuật **read_count = 0**.

### 5.2. Điều kiện null hoặc giá trị mặc định không phải bằng chứng không dùng

Một trường có tỷ lệ NULL cao có thể bị bỏ trống vì người dùng không thuộc nhóm cần khai hoặc feature chưa kích hoạt; nhưng nó cũng có thể là dấu hiệu biểu mẫu đã lỗi thời. Một trường chứa toàn **false** cũng có thể là điều kiện bảo mật quan trọng. Hãy phân biệt:

- **Completeness / null rate:** có giá trị trong dữ liệu hay không.
- **Usage / purpose:** có luồng và mục đích hợp lệ cần trường đó hay không.
- **Redundancy:** có thể tính lại từ nguồn ít nhạy cảm hoặc có trường trùng lặp không.
- **Necessity:** mục đích có thực sự yêu cầu lưu trường thô hay có thể dùng dạng tổng hợp?

Không tự động xóa cột chỉ vì tất cả giá trị của một bản mẫu đều trống.

## 6. Quy trình đo lường có kiểm soát

~~~mermaid
flowchart TD
    A[Chốt phạm vi và đơn vị field instance] --> B[Kiểm kê trường dữ liệu cá nhân]
    B --> C[Ghép owner, mục đích, policy và data flow]
    C --> D[Thu tín hiệu usage và retention]
    D --> E[Phân loại USED / UNUSED / UNKNOWN / RETENTION ONLY]
    E --> F[Owner và privacy review xác minh]
    F --> G[Tính tỷ lệ cùng coverage và unknown]
    G --> H[Ưu tiên hành động theo rủi ro]
    H --> I[Chặn thu, sửa contract, xử lý bản sao và xóa]
    I --> J[Kiểm chứng kết quả và cập nhật inventory]
    J --> K[Đo lại theo snapshot và giải thích biến động]
~~~

### Bước 1 — Lập danh mục và chốt phạm vi

Lấy danh sách field instance từ catalog, schema registry, API, event schemas, data warehouse, search index, hệ thống log và bên nhận liên quan. Với mỗi trường, ghi **field_id, dataset, hệ thống, môi trường, data owner, processing activity, purpose, loại dữ liệu cá nhân và phiên bản schema**.

Những hệ thống chưa thể kiểm không nên được âm thầm bỏ khỏi báo cáo tổng hợp. Hãy ghi **coverage of inventory** và giới hạn nguồn dữ liệu, hoặc thu hẹp phát biểu KPI thành phạm vi thực sự có thể kiểm.

### Bước 2 — Chọn kỳ quan sát phù hợp từng nhóm

Chức năng có thể chạy theo phút, tuần, quý hoặc năm. Xác định kỳ quan sát theo vòng đời nghiệp vụ, sự kiện mùa vụ và mục đích ít gặp. Đối với dữ liệu chỉ cần khi có sự cố, xác minh qua **playbook, test, nghĩa vụ giữ và owner**, không đợi một sự cố thật xảy ra để “chứng minh usage”.

### Bước 3 — Xây evidence map

Mỗi trường cần ít nhất:

- Nguồn schema và đường dữ liệu, định danh chứng cứ kỹ thuật.
- Mục đích/luồng sử dụng hoặc lý do đã ngừng.
- Người chủ trì xác minh và thời điểm kết luận.
- Trạng thái phân loại và mức độ tin cậy.
- Rủi ro dữ liệu, bản sao, bên nhận, retention và hạn rà soát.

Đối với trường chưa có owner hoặc không có lineage, giữ trạng thái UNKNOWN và mở nhiệm vụ kiểm tra, không xếp ngay vào nhóm cần xóa.

### Bước 4 — Xác nhận tính cần thiết, không chỉ lượng truy cập

Thảo luận với owner về **đầu ra nghiệp vụ** thực sự cần trường. Xem có thể:

- Không thu nữa hoặc đặt thành tùy chọn phù hợp.
- Thay bằng mã trạng thái, nhóm khoảng hoặc dữ liệu tổng hợp.
- Dùng một trường ít nhạy cảm hơn.
- Tính toán tạm thời thay vì lưu dữ liệu thô dài hạn.
- Giảm thời hạn hoặc số nơi lưu và số bên nhận.

Một trường có thể đang “được dùng” nhưng không còn **cần thiết cho mục đích hợp lệ**. Trường này cần mở finding về minimization; không để nhãn USED_JUSTIFIED chỉ vì code vẫn gọi nó.

### Bước 5 — Tính chỉ số và phân tích theo phân khúc

Tính tổng và chia theo **sản phẩm, owner, mục đích, độ nhạy cảm, nguồn thu, kho lưu, nơi nhận và thời gian chưa review**. Nếu một trường nhạy cảm không còn cần trong log, rủi ro có thể lớn hơn nhiều trường không nhạy cảm trong dữ liệu tổng hợp.

### Bước 6 — Đề xuất, triển khai và xác minh cải tiến

Xác nhận các phụ thuộc, xóa hoặc ngừng thu theo lộ trình được duyệt; kiểm tra API, mobile SDK, queue, search, warehouse, log, vendor và backup theo chính sách. Chỉ ghi “đã giảm xử lý” khi **hành vi thực tế** đã đổi và bằng chứng đủ phạm vi.

## 7. Thiết kế bảng kiểm kê và trạng thái phân loại

Một bảng inventory có thể lưu:

| Trường | Mục đích |
| --- | --- |
| **field_id** | Định danh ổn định của field instance |
| **processing_activity_id** | Liên kết mục đích trong ROPA hoặc hồ sơ xử lý |
| **dataset_ref / contract_ref** | Xác định nơi trường được khai báo hoặc được truyền |
| **personal_data_class** | Loại dữ liệu cá nhân và mức nhạy cảm |
| **business_owner / system_owner** | Người chịu trách nhiệm mục đích và triển khai |
| **declared_purpose** | Mục đích đã được xác định |
| **classification** | USED_JUSTIFIED, CONFIRMED_UNUSED, UNKNOWN hoặc REQUIRED_RETENTION_ONLY |
| **usage_evidence_ref** | Tham chiếu tới code, query, consumer, test hoặc owner review |
| **retention_policy_ref** | Chính sách lưu giữ và ngoại lệ |
| **assessment_at / reviewer** | Mốc và người xác minh |
| **remediation_ticket** | Kế hoạch ngừng thu/xóa hoặc tăng cường bằng chứng |

**Không cần sao chép giá trị dữ liệu cá nhân** vào bảng này để tính tỷ lệ. Metadata tên trường có thể tự tiết lộ loại dữ liệu nhạy cảm (ví dụ trường về chẩn đoán hoặc tình trạng gia đình); vì vậy catalog và báo cáo audit cũng cần phân quyền, phân loại và thời hạn lưu phù hợp.

### 7.1. Ví dụ bảng trạng thái chỉ chứa metadata giả lập

| field_id | Nguồn | Trạng thái | Evidence / lý do |
| --- | --- | --- | --- |
| booking.contact_channel | API đặt lịch | USED_JUSTIFIED | SPEC-01, TEST-01: cần gửi xác nhận |
| booking.legacy_job_title | Form cũ | CONFIRMED_UNUSED | REVIEW-02: tính năng báo cáo nghề nghiệp đã ngừng |
| security.audit_event_id | Audit store | REQUIRED_RETENTION_ONLY | POLICY-03: giữ phục vụ kiểm toán trong phạm vi được duyệt |
| mobile.legacy_device_tag | SDK mobile | UNKNOWN | Chưa xác minh consumer và vendor |
| analytics.screen_name | Sự kiện phân tích | USED_JUSTIFIED | PURPOSE-04: mục đích đã được kiểm và thiết lập quyền phù hợp |

Nhãn tại bảng chỉ là **ví dụ**. Không thể suy ra một trường bất kỳ ngoài đời có thể xóa chỉ vì tên của nó giống **legacy_**.

## 8. Ví dụ SQL để tính chỉ số từ bảng phân loại

Mã PostgreSQL sau **chỉ tính trên một bảng metadata kiểm kê có sẵn**. Bảng giả định **privacy_field_inventory_snapshot** có các cột:

- **snapshot_id**, **field_id**, **in_scope**.
- **classification**, thuộc đúng một trong bốn giá trị đã quy định.

Kết quả là tỷ lệ trong **snapshot đã chốt**, không tự phát hiện trường nào thực sự còn dùng.

~~~sql
WITH scoped AS (
    SELECT field_id, classification
    FROM privacy_field_inventory_snapshot
    WHERE snapshot_id = '2026-11-example'
      AND in_scope = TRUE
),
counts AS (
    SELECT
        COUNT(*) AS total_fields,
        COUNT(*) FILTER (
            WHERE classification = 'CONFIRMED_UNUSED'
        ) AS unused_fields,
        COUNT(*) FILTER (
            WHERE classification = 'UNKNOWN'
               OR classification IS NULL
        ) AS unknown_fields,
        COUNT(*) FILTER (
            WHERE classification = 'REQUIRED_RETENTION_ONLY'
        ) AS retention_only_fields
    FROM scoped
)
SELECT
    total_fields,
    unused_fields,
    unknown_fields,
    retention_only_fields,
    ROUND(100.0 * unused_fields / NULLIF(total_fields, 0), 2)
        AS confirmed_unused_pct,
    ROUND(100.0 * (total_fields - unknown_fields)
        / NULLIF(total_fields, 0), 2) AS assessment_coverage_pct,
    ROUND(100.0 * unknown_fields / NULLIF(total_fields, 0), 2)
        AS unknown_pct
FROM counts;
~~~

**Điều kiện phải kiểm ngoài câu SQL:**

1. Một **field_id chỉ xuất hiện một lần trong snapshot và phạm vi**; nếu không, truy vấn sẽ đếm trùng. Nên có unique constraint hoặc kiểm tra chất lượng inventory.
2. Không âm thầm loại các trường chưa phân loại: giá trị NULL được tính vào UNKNOWN trong ví dụ.
3. Các trạng thái khác hoặc dữ liệu lỗi phải được phát hiện bằng kiểm tra chất lượng, **không tự coi là USED**.
4. Định nghĩa **in_scope** và nguồn kiểm kê phải cố định cho kỳ so sánh.
5. **REQUIRED_RETENTION_ONLY** được tính là đã đánh giá, nhưng vẫn báo riêng để theo dõi thời hạn giữ.

Không chạy truy vấn tính KPI trên dữ liệu hồ sơ cá nhân thô nếu danh mục metadata đã đủ. Nếu cần kiểm tra runtime, chỉ dùng môi trường và quyền được phép.

## 9. Ví dụ Python: tính KPI, coverage và giới hạn bất định

Đoạn Python dùng **danh sách metadata giả lập** thay vì bản ghi cá nhân:

~~~python
from collections import Counter

classification_counts = {
    "USED_JUSTIFIED": 60,
    "CONFIRMED_UNUSED": 18,
    "REQUIRED_RETENTION_ONLY": 10,
    "UNKNOWN": 12,
}

expected_classes = {
    "USED_JUSTIFIED",
    "CONFIRMED_UNUSED",
    "REQUIRED_RETENTION_ONLY",
    "UNKNOWN",
}

assert set(classification_counts) == expected_classes
assert all(isinstance(n, int) and n >= 0
           for n in classification_counts.values())

total = sum(classification_counts.values())
unused = classification_counts["CONFIRMED_UNUSED"]
unknown = classification_counts["UNKNOWN"]
retention_only = classification_counts["REQUIRED_RETENTION_ONLY"]
assessed = total - unknown

if total == 0:
    raise ValueError("Không có field instance trong phạm vi")

def percentage(numerator: int, denominator: int) -> float:
    return round(100.0 * numerator / denominator, 2)

print("Confirmed unused:", percentage(unused, total), "%")
print("Coverage:", percentage(assessed, total), "%")
print("Unknown:", percentage(unknown, total), "%")
print("Retention-only:", percentage(retention_only, total), "%")
print("Assessed-only unused:", percentage(unused, assessed), "%")
print("Possible upper bound if all unknown are unused:",
      percentage(unused + unknown, total), "%")

# Confirmed unused: 18.0 %
# Coverage: 88.0 %
# Unknown: 12.0 %
# Retention-only: 10.0 %
# Assessed-only unused: 20.45 %
# Possible upper bound if all unknown are unused: 30.0 %
~~~

**Giới hạn:** cận trên 30% chỉ là kịch bản khi tất cả trường UNKNOWN cuối cùng được xác nhận không dùng, không phải ước lượng xác suất. Đoạn mã không thể kết luận đúng/sai việc phân loại; chất lượng KPI phụ thuộc **review, evidence, inventory và điều kiện chính sách**.

### 9.1. Tự kiểm tra độ nhất quán dữ liệu đầu vào

Trước khi công bố tỷ lệ, nên tự động kiểm tra:

- **field_id** không trùng bất thường trong mỗi snapshot.
- Không có trạng thái phân loại ngoài danh mục hoặc thiếu review khi đã gắn CONFIRMED_UNUSED.
- Mỗi trường có **owner, purpose hoặc mã lý do chưa xác định**.
- Các trường retention-only có policy ref và ngày xem xét tiếp.
- Những trường được đánh dấu đã loại bỏ có bằng chứng **ngừng thu, xử lý bản sao và đánh giá tác động**.
- Mẫu số và phạm vi có thể đối chiếu với kỳ trước; các trường mới, trường bị gộp/tách và hệ thống mới được giải thích.

## 10. Phân tích theo độ nhạy cảm và tác động thực

**18% trường không sử dụng** không nói trực tiếp **rủi ro quyền riêng tư** cao hay thấp. Một trường về tình trạng sức khỏe được thu không cần thiết có thể nguy hiểm hơn hàng chục trường mã trạng thái công khai.

| Góc nhìn bổ sung | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Unused fields by sensitivity** | Bao nhiêu trường nhạy cảm chưa cần thiết? | Phụ thuộc dữ liệu được phân loại chính xác. |
| **Unused fields by collection surface** | Form, API, mobile SDK, log hay data warehouse tạo dư thừa? | Nguồn thu có thể khác nơi lưu. |
| **Unused fields by destination** | Có bao nhiêu bản sao tại vendor/export? | Nên đếm rõ logical field và field instance. |
| **Unused fields by age** | Trường đã tồn tại bao lâu từ lần cuối có mục đích được xác minh? | Không được dùng tuổi thọ đơn lẻ để quyết định xóa. |
| **Data volume affected** | Số bản ghi hoặc byte chịu ảnh hưởng sau kiểm định | Dung lượng không phản ánh đầy đủ độ nhạy cảm. |
| **Exposure footprint** | Bao nhiêu role, hệ thống, nơi nhận có quyền truy cập? | Phải kiểm quyền thực tế và các bản sao. |
| **Remediation verified** | Đã dừng thu/xóa/hạn chế sử dụng được đến đâu? | Ticket đóng không chứng minh hiệu lực. |

Có thể xây **risk-prioritized backlog** dựa trên độ nhạy cảm, lượng dữ liệu, số người ảnh hưởng, số nơi nhận và khả năng truy cập, nhưng không nên tự đặt trọng số rồi gọi điểm số đó là đánh giá tác động pháp lý. Trọng số cần công bố và được owner phù hợp phê duyệt.

### 10.1. Không để một chỉ số che giấu trường rủi ro cao

Ví dụ đội A bỏ 30 trường cấu hình ít rủi ro; đội B phát hiện một trường **vị trí chính xác của trẻ** vẫn gửi vào analytics dù không còn mục đích. Nếu chỉ tối ưu số lượng, thành tích của A có thể “che” vấn đề B. Dashboard cần báo riêng **số trường nhạy cảm CONFIRMED_UNUSED, số luồng đang thu thập không cần thiết và số finding chưa khắc phục**.

## 11. Từ phát hiện đến hành động: không xóa mù quáng

Khi một trường được xác nhận không còn cần, mục tiêu là **giảm xử lý không cần thiết trên toàn luồng**. Không chỉ chạy một lệnh **DROP COLUMN**.

### 11.1. Quy trình loại bỏ an toàn

1. **Xác nhận mục đích không còn:** hỏi owner và privacy/data steward; rà các yêu cầu hợp pháp, nghiệp vụ hiếm và hợp đồng.
2. **Lập bản đồ phụ thuộc:** producer, consumer, API, event schema, job định kỳ, export, migration, báo cáo, backup, search, vendor.
3. **Thiết kế phương án:** ngừng thu tại nguồn, loại khỏi payload, không gửi tới SDK, tắt sử dụng thừa, thay bằng dữ liệu ít nhạy cảm hơn nếu cần.
4. **Thông qua change review:** đánh giá khả năng tương thích, trách nhiệm giữ chứng cứ, an ninh và quyền của chủ thể dữ liệu.
5. **Triển khai theo giai đoạn:** bỏ bắt buộc trên form, thay schema, giới hạn truy cập, loại khỏi các message và cập nhật downstream trước khi thay cấu trúc lưu trữ.
6. **Xử lý dữ liệu tồn dư:** áp dụng retention/deletion và yêu cầu hợp lệ tới DB, index, cache, data warehouse, export, vendor và backup theo khả năng và nghĩa vụ đã xác định.
7. **Kiểm thử và giám sát:** unit/contract/integration/E2E, phân quyền, lỗi ở consumer, dữ liệu phát lại từ queue và các đường restore.
8. **Ghi bằng chứng đóng:** update data catalog, ROPA, data contract, thông báo nếu cần và kết quả đo ở snapshot mới.

**Không tự ý xóa dữ liệu production** khi mới phát hiện một trường ít được đọc: việc loại bỏ phải qua cơ chế thay đổi, bảo vệ chứng cứ, phụ thuộc và nghĩa vụ giữ phù hợp.

### 11.2. Trường chỉ cần lưu, không cần dùng thường xuyên

Với **REQUIRED_RETENTION_ONLY**, kiểm soát nên là:

- Không tiếp tục **thu mới** nếu mục đích thu đã hết và không có căn cứ phù hợp.
- Chuyển dữ liệu tồn dư sang vùng có quyền hạn chế nếu cần, tách khỏi analytics/marketing.
- Giảm số người truy cập, chặn sao chép hoặc sử dụng lại ngoài mục đích.
- Thiết lập ngày hết hạn, sự kiện chấm dứt nghĩa vụ giữ, cơ chế xóa và audit.

Tỷ lệ trường không sử dụng không được tạo động lực để loại bỏ bằng chứng đang phải bảo quản, hoặc giữ vô thời hạn chỉ vì “có thể hữu ích một ngày nào đó”.

## 12. Ví dụ cải tiến thực tế giả lập

Một ứng dụng **StudyFlow** hư cấu có các luồng đăng ký, tiến độ học và hỗ trợ. Nhóm đo lường phát hiện:

| Trường | Kết luận sau review | Hành động |
| --- | --- | --- |
| **signup.old_job_title** | Tính năng phân tích nghề nghiệp đã ngừng, không còn mục đích | Bỏ khỏi form/API và danh sách thu, đối soát dữ liệu cũ theo retention. |
| **mobile.installation_label** | Được ghi trong SDK nhưng chưa xác định consumer | Giữ UNKNOWN, yêu cầu kiểm tra SDK/vendor và dữ liệu thực gửi. |
| **support.error_code** | Cần cho xử lý lỗi với giá trị enum | Giữ theo mục đích đã duyệt, kiểm log không kèm request body. |
| **security.privileged_action_id** | Ít dùng nhưng phục vụ audit được xác minh | REQUIRED_RETENTION_ONLY hoặc USED_JUSTIFIED tùy cách phân loại đã quy định, giới hạn truy cập và retention. |
| **analytics.free_text_query** | Còn được đọc nhưng thực tế làm tăng thu thập nội dung nhạy cảm không cần thiết | Mở finding minimization, thay bằng danh mục đã chuẩn hóa; không tự coi “USED” là hợp lý. |

Điểm mấu chốt: **một trường vẫn được đọc có thể vẫn cần cải tiến vì mục đích không còn phù hợp**, còn một trường không được đọc thường xuyên có thể vẫn được giữ hợp lệ. Hệ thống đo cần phân biệt **technical usage** với **justified necessity**.

## 13. Biến KPI thành chương trình cải tiến liên tục

### 13.1. Vòng lặp cải tiến

~~~mermaid
flowchart LR
    A[Đo và phân loại] --> B[Ưu tiên theo rủi ro]
    B --> C[Phê duyệt hành động]
    C --> D[Ngừng thu / giảm dữ liệu / xóa]
    D --> E[Kiểm chứng tác động]
    E --> F[Cập nhật ROPA, catalog và dashboard]
    F --> A
~~~

Ở mỗi vòng lặp, cần biết **nguyên nhân tạo ra trường dư thừa**: yêu cầu ban đầu thiếu mục đích, API contract quá rộng, SDK bật auto-collection, data warehouse dùng SELECT *, thiếu owner, backup/retention không được quản trị hay quy trình ngừng tính năng không xử lý dữ liệu tồn dư.

Một chương trình tốt sẽ thay đổi **quy trình tạo trường mới**, không chỉ xóa trường cũ. Ví dụ mọi yêu cầu thêm field vào event analytics cần nêu **purpose_id, owner, category, nơi nhận và retention**, có kiểm tra schema trước phát hành.

### 13.2. Các KPI nên báo cáo cùng nhau

| Chỉ số | Mục tiêu quản trị | Ví dụ câu hỏi |
| --- | --- | --- |
| **Confirmed unused rate** | Phát hiện dư thừa đã xác minh | Có bao nhiêu field instance nên được rà để loại bỏ? |
| **Assessment coverage** | Bảo đảm chất lượng phép đo | Có đang chỉ nhìn vào những hệ thống dễ quan sát? |
| **Unknown rate** | Giảm điểm mù quản trị | Những hoạt động nào thiếu owner hoặc lineage? |
| **Unnecessary collection still active** | Ưu tiên rủi ro đang tiếp diễn | Trường đã xác định thừa có còn được thu mới? |
| **Verified removal rate** | Theo dõi hiệu lực khắc phục | Những trường đã được phê duyệt loại bỏ có thực sự ngừng thu? |
| **High-sensitivity exposure** | Không để dữ liệu nhạy cảm bị che trong số tổng | Có trường nhạy cảm dư thừa nào vẫn ở log/vendor? |
| **Retention-only review** | Kiểm soát nghĩa vụ giữ hạn chế | Có ngoại lệ giữ nào đã tới hạn đánh giá/xóa? |
| **New-field review compliance** | Ngăn dư thừa tái phát | Trường mới có purpose/owner/data contract trước triển khai? |

Không dùng **tỷ lệ càng thấp càng tốt** như chỉ tiêu đơn độc: nó có thể giảm do giảm kiểm tra hoặc do phát sinh nhiều trường “USED” mới không được xem xét tính cần thiết.

### 13.3. Giải thích xu hướng theo kỳ

Ví dụ tỷ lệ giảm từ 18% xuống 12% sau một quý có thể là:

- Nhóm đã loại bỏ các trường dư thừa và xác minh việc giảm thu: **cải tiến thực**.
- Nhóm thêm nhiều trường có mục đích hợp lệ, làm tăng mẫu số: **thay đổi cấu trúc**, chưa chắc đã giảm rủi ro.
- Một nhóm trường UNKNOWN được gắn USED mà không có chứng cứ: **chất lượng đo kém**.
- Hệ thống chưa được kiểm bị đưa ra khỏi scope: **mất độ bao phủ**.

Mỗi kỳ cần báo số **added/removed/reclassified field instances**, changes in scope, coverage và các finding trọng yếu. Khi thay đổi cách đếm, phải **đánh dấu điểm gãy chuỗi số liệu** hoặc tính lại kỳ trước bằng cùng định nghĩa để tránh so sánh sai.

## 14. Dashboard mẫu: đọc một số liệu đúng cách

Báo cáo kỳ minh họa cho 100 field instance:

| Chỉ số | Giá trị | Diễn giải |
| --- | ---: | --- |
| Tổng field instance trong phạm vi | 100 | Snapshot đã chốt, gồm cả trường chưa xác minh |
| Confirmed unused | 18 (18%) | Có bằng chứng cần xem xét loại bỏ |
| Assessment coverage | 88% | 12 trường chưa đủ chứng cứ |
| Retention-only | 10 (10%) | Không xem là mục tiêu xóa ngay |
| UNKNOWN | 12 (12%) | Ưu tiên bổ sung owner/lineage |
| Trường nhạy cảm chưa xử lý | Chưa có số liệu giả lập | Không tự suy từ tỷ lệ 18%; cần một phép phân loại riêng |

**Phần diễn giải nên ghi rõ:** phép đo này chưa khẳng định mọi trường được sử dụng đều cần thiết, không đại diện cho các hệ thống ngoài scope và không phải kết luận tuân thủ pháp luật. Khi có các trường đã xác nhận thu thập dư thừa, owner phải xem xét rủi ro ngay cả khi chỉ số tổng còn thấp.

## 15. Những sai lầm cần tránh

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Dùng **read_count = 0** để xác nhận không dùng | Có nghiệp vụ hiếm hoặc nghĩa vụ giữ không phát sinh truy vấn trong kỳ | Review mục đích, owner, quy trình ít chạy và retention. |
| Coi mọi trường có read_count lớn là cần thiết | Có thể chỉ do SELECT *, log hoặc đồng bộ vô điều kiện | Kiểm consumer cuối và mục đích hợp lệ. |
| Loại UNKNOWN khỏi mẫu số mà không công bố | Tỷ lệ có thể thiên lệch mạnh | Báo cùng coverage/unknown và định nghĩa denominator. |
| Trộn logical field với physical copy | Đếm không nhất quán giữa các kỳ | Chốt đơn vị và versioning/mapping. |
| Chỉ đo database, bỏ SDK, event bus và vendor | Bỏ các nơi thu và nhân bản dữ liệu nhiều nhất | Dùng data flow, inventory và phạm vi nhận dữ liệu. |
| Đồng nhất NULL rate với unused rate | Trường hiếm được điền vẫn có thể cần; trường có dữ liệu vẫn có thể không cần | Dùng tín hiệu usage, mục đích và nghĩa vụ giữ riêng. |
| Xóa ngay trường được gắn CONFIRMED_UNUSED | Có thể phá contract hoặc xóa dữ liệu phải bảo quản | Có kế hoạch phê duyệt, migration, retest và retention. |
| Cập nhật tên trường để giảm KPI | Không thực sự giảm xử lý | Đo theo định danh ổn định và bản đồ lineage. |
| Chỉ xóa cột, giữ dữ liệu ở log/warehouse/vendor | Dư thừa và rủi ro vẫn còn | Kiểm chứng ngừng thu, bản sao, export và quy trình xóa. |
| Thu bản sao PII để tính KPI | Tự tạo thêm rủi ro | Ưu tiên metadata, synthetic test và quyền kiểm soát. |
| Dùng tỷ lệ thấp làm chứng nhận tuân thủ | Không bao quát mục đích, quyền, consent, bảo mật và nghĩa vụ pháp lý | Xem đây là một tín hiệu của chương trình quản trị rộng hơn. |

## 16. Ma trận kiểm thử và nghiệm thu quy trình đo

| Test ID | Trường hợp giả lập | Kết quả mong đợi |
| --- | --- | --- |
| **T-01** | Hai field instance cùng tên khác dataset | Được đếm riêng theo định nghĩa physical instance. |
| **T-02** | Một field_id trùng trong snapshot | Cảnh báo chất lượng dữ liệu, không im lặng tăng mẫu số. |
| **T-03** | Field không có query trong 90 ngày nhưng là nghĩa vụ giữ đã xác minh | Không tự đánh CONFIRMED_UNUSED; gắn lý do, thời hạn hoặc nhãn phù hợp. |
| **T-04** | Cột có nhiều truy vấn SELECT * nhưng không consumer nào cần | Không mặc nhiên USED_JUSTIFIED; yêu cầu đánh giá mục đích. |
| **T-05** | Field chưa có owner/lineage | UNKNOWN, nằm trong mẫu số, xuất hiện trong backlog điều tra. |
| **T-06** | Field có nhãn thừa nhưng còn được SDK thu tự động | Vẫn ghi rủi ro active collection; chưa coi là xử lý xong. |
| **T-07** | Field cần xóa nhưng tồn tại trong search index hoặc vendor | Finding chưa đóng cho đến khi có hành động và bằng chứng thích hợp. |
| **T-08** | Hệ thống mới được thêm vào scope | Dashboard giải thích thay đổi mẫu số và coverage. |
| **T-09** | Trường từng được coi thừa nay có bằng chứng mục đích hợp lệ | Giữ revision và nguồn chứng cứ cho thay đổi phân loại. |
| **T-10** | Một field nhạy cảm dư thừa giữa nhiều trường ít nhạy cảm | Được đưa vào hàng ưu tiên theo rủi ro, không bị che bởi tỷ lệ tổng. |
| **T-11** | Khôi phục backup chứa schema cũ | Luồng phục hồi không tự tái kích hoạt thu hoặc chia sẻ trường đã ngừng. |
| **T-12** | Bảng phân loại có UNKNOWN dưới dạng NULL | Truy vấn và báo cáo ghi vào UNKNOWN; coverage không bị thổi phồng. |

### 16.1. Ví dụ tiêu chí nghiệm thu dạng Given–When–Then

~~~gherkin
Feature: Đo và xác nhận trường dữ liệu không sử dụng

  Scenario: Tỷ lệ được tính trên cùng một snapshot và đơn vị đếm
    Given catalog snapshot có 100 field instance dữ liệu cá nhân trong scope
    And 60 USED_JUSTIFIED, 18 CONFIRMED_UNUSED
    And 10 REQUIRED_RETENTION_ONLY, 12 UNKNOWN
    When hệ thống tính KPI theo định nghĩa đã phê duyệt
    Then confirmed unused rate bằng 18%
    And assessment coverage bằng 88%
    And unknown rate bằng 12%
    And báo cáo nêu snapshot, scope, thời điểm và phương pháp phân loại

  Scenario: Trường chưa có chứng cứ usage
    Given field mobile.legacy_device_tag chưa có owner xác minh
    And không quan sát thấy query trong cửa sổ ngắn
    When chạy quy trình phân loại
    Then field vẫn là UNKNOWN
    And không được tự động đưa vào danh sách xóa production
    And phải tạo nhiệm vụ kiểm tra lineage, SDK và mục đích

  Scenario: Đã ngừng thu nhưng còn bản sao
    Given field booking.legacy_job_title được phê duyệt loại bỏ
    And API đã ngừng thu field đó
    But warehouse vẫn giữ bản sao còn quá chính sách
    When kiểm tra trạng thái khắc phục
    Then không đánh dấu remediation fully verified
    And ghi nhiệm vụ đối soát retention ở warehouse và nơi nhận
~~~

Kết quả nghiệm thu cần gắn **phiên bản catalog, kỳ quan sát, policy version, test data giả lập và đường lưu bằng chứng**. Một phép tính đúng không chứng minh bản phân loại đầu vào đúng nếu chưa có kiểm tra owner, mục đích và dữ liệu thực.

## 17. Bài tập thực hành

### Tình huống A — Trường có NULL rate 99%

Một bảng đăng ký có trường **guardian_contact** với 99% bản ghi NULL. Nhóm đề xuất xóa vì “không ai dùng”.

**Câu hỏi:** Có thể suy ra không cần thiết từ tỷ lệ NULL không?

**Gợi ý:** Không. Trường có thể chỉ cần với một nhóm người dùng hoặc theo tình huống bảo vệ trẻ em. Cần kiểm mục đích, dữ liệu người đại diện, chính sách theo đối tượng, consumer và cách thu tối thiểu. Có thể giới hạn trường theo nhánh nghiệp vụ thay vì xóa mù quáng.

### Tình huống B — Rất nhiều lượt đọc nhưng không có người dùng thực

Một cột **legacy_marketing_segment** được đọc trong hàng triệu query vì data warehouse dùng SELECT *, nhưng dashboard không còn sử dụng và owner không tìm ra mục đích hiện hành.

**Câu hỏi:** Cột có được xếp USED_JUSTIFIED không?

**Gợi ý:** Không nên chỉ dựa vào read_count. Xác minh consumer cuối, mục đích, đường export và nghĩa vụ lưu. Có thể kết luận không cần thiết, nhưng trước khi loại cần kiểm phụ thuộc và dữ liệu đã chia sẻ.

### Tình huống C — Chỉ số cải thiện do thay mẫu số

Tháng trước có 100 trường, 18 xác nhận không dùng. Tháng này thêm 100 trường mới chưa review, dashboard vẫn hiện **9% không sử dụng**.

**Câu hỏi:** Có thể quảng bá rằng mức dư thừa giảm một nửa không?

**Gợi ý:** Không. Tử số 18 không đổi, mẫu số tăng và số trường UNKNOWN tăng mạnh. Báo coverage, thay đổi scope, trường mới chưa đánh giá và diễn biến của cohort ban đầu. Không đánh đồng giảm tỷ lệ với giảm số trường dư thừa hoặc giảm rủi ro.

### Tình huống D — Trường ít dùng nhưng có nghĩa vụ lưu giữ

Một bảng audit có ID hành động đặc quyền, gần như không truy vấn suốt quý. Nhóm muốn xóa nhằm nâng KPI.

**Câu hỏi:** Quyết định nào đúng?

**Gợi ý:** Kiểm chính sách và điều kiện giữ, hạn xóa, quyền truy cập và mục đích điều tra. Nếu cần giữ hợp lệ, phân loại REQUIRED_RETENTION_ONLY hoặc nhóm phù hợp, hạn chế sử dụng ngoài mục đích; không xóa vì số lần đọc thấp.

### Tình huống E — Đã bỏ trường khỏi form, vendor vẫn nhận

Ứng dụng bỏ **date_of_birth** khỏi form khảo sát, nhưng SDK được cấu hình cũ vẫn chuyển trường đó từ cache local tới đối tác phân tích.

**Câu hỏi:** Có thể đóng finding “đã xử lý” không?

**Gợi ý:** Chưa. Cần kiểm SDK, hàng đợi offline, server, vendor và bản sao theo chính sách, sau đó xác minh dữ liệu không tiếp tục thu/chuyển. Bỏ khỏi UI chỉ là một bước.

## 18. Checklist trước khi công bố và cải tiến chỉ số

- [ ] Có định nghĩa field instance, phạm vi dữ liệu cá nhân và snapshot cụ thể.
- [ ] Có công thức, tử số, mẫu số, khoảng quan sát và thời gian chốt dữ liệu.
- [ ] Phân biệt USED_JUSTIFIED, CONFIRMED_UNUSED, UNKNOWN và REQUIRED_RETENTION_ONLY.
- [ ] Không tự xác nhận không dùng chỉ từ read_count = 0, NULL rate hoặc tên trường.
- [ ] Có chứng cứ từ code/query/lineage **và** xác nhận mục đích/nghĩa vụ liên quan.
- [ ] Đã bao quát SDK, event schema, log, search, export, vendor và những bản sao liên quan hoặc công bố giới hạn.
- [ ] Có chỉ số coverage, unknown, retention-only và mức nhạy cảm đi kèm tỷ lệ chính.
- [ ] Có cơ chế phát hiện trùng field_id, phân loại lỗi, nguồn thiếu và thay đổi cách đếm.
- [ ] Chỉ dùng metadata và tài khoản thử khi có thể; bảo vệ catalog/evidence chứa thông tin nhạy cảm.
- [ ] Mọi trường xác nhận không dùng có owner, phương án xử lý và đánh giá phụ thuộc.
- [ ] Không xóa dữ liệu phải bảo quản hoặc ảnh hưởng đến quyền dữ liệu, sự cố và nghĩa vụ liên quan.
- [ ] Kiểm chứng đã **ngừng thu, ngừng chuyển và xử lý bản sao** trước khi đóng remediation.
- [ ] Có trigger review khi thêm field, đổi mục đích, SDK, vendor, retention hoặc xử lý dữ liệu nhạy cảm.
- [ ] So sánh giữa các kỳ có giải thích thay đổi mẫu số, coverage và rủi ro trọng yếu.
- [ ] Không dùng tỷ lệ thấp như chứng nhận tuân thủ tổng thể; kết hợp kiểm toán, DPIA/PIA và các phép đo quyền riêng tư khác.

## 19. Câu hỏi tự kiểm tra

1. Vì sao nên định nghĩa **field instance** thay vì chỉ đếm tên trường duy nhất?
2. Một trường không có query trong 90 ngày có thể được đánh ngay CONFIRMED_UNUSED không?
3. Trong ví dụ 100 trường với 18 CONFIRMED_UNUSED và 12 UNKNOWN, confirmed unused rate và coverage là bao nhiêu?
4. Vì sao không nên loại UNKNOWN khỏi mẫu số mà không công bố?
5. Có thể coi trường xuất hiện trong SELECT * là cần thiết cho mục đích nghiệp vụ không?
6. Một trường phục vụ nghĩa vụ lưu giữ nhưng không được đọc thường xuyên nên được xử lý ra sao?
7. Trường nhạy cảm chỉ xuất hiện một lần trong log có thể quan trọng hơn nhiều trường ít nhạy cảm như thế nào?
8. Vì sao bỏ một trường khỏi UI chưa chứng minh tổ chức đã ngừng xử lý dữ liệu đó?
9. Tỷ lệ giảm từ 18% xuống 9% sau khi thêm 100 trường UNKNOWN mới cho thấy điều gì?
10. Cần những bằng chứng nào trước khi đóng một hoạt động loại bỏ trường không cần thiết?

**Gợi ý đáp án:**

1. Vì cùng tên trường ở các dataset/mục đích khác nhau có quyền, bản sao và thời hạn lưu khác nhau.
2. Không; phải xác nhận mục đích, quy trình ít chạy, nguồn khác và nghĩa vụ giữ.
3. Confirmed unused rate = **18%**, coverage = **88%**; unknown = **12%**.
4. Vì làm lệch tỷ lệ và che khoảng trống chưa được kiểm, nhất là hệ thống khó quan sát.
5. Không tự động; phải xác minh consumer thật và tính cần thiết của việc đọc.
6. Lưu trong phạm vi hợp lệ, giới hạn quyền/sử dụng lại, xác định hạn kết thúc và kiểm xóa; báo riêng.
7. Mức rủi ro phụ thuộc loại dữ liệu, khả năng gây hại, số người/đích nhận, không chỉ số trường.
8. API, SDK, queue, cache, log, warehouse, export và vendor có thể vẫn thu hoặc giữ bản sao.
9. Chưa chứng minh cải thiện; có thể chỉ tăng mẫu số và giảm coverage.
10. Phê duyệt mục đích, bản đồ phụ thuộc, test ngừng thu/chuyển, kết quả ở các bản sao, tuân thủ retention và xác minh lại.

## 20. Ghi nhớ

**Tỷ lệ trường dữ liệu không sử dụng là chỉ số về cơ hội giảm xử lý dữ liệu cá nhân, không phải phép đo duy nhất của quyền riêng tư.** Nó chỉ có ý nghĩa khi đơn vị đếm và phạm vi ổn định, “không sử dụng” được **xác nhận bằng mục đích và bằng chứng**, đồng thời báo rõ phần chưa xác minh, những trường phải giữ và giới hạn quan sát.

Theo **Privacy by Design**, hãy dùng chỉ số này để **dừng thu thập không cần thiết ngay tại nguồn, giảm bản sao, giới hạn người nhận, rút ngắn thời hạn phù hợp và xử lý dữ liệu tồn dư có kiểm soát**. Đo lại sau mỗi thay đổi, xác minh trên hệ thống thật trong phạm vi được phép, và ưu tiên trường nhạy cảm cùng rủi ro đang tiếp diễn thay vì chỉ tìm cách làm đẹp một con số phần trăm.
