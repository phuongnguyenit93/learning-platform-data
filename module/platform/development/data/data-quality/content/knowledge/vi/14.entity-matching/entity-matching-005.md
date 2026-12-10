# Kết hợp nhiều tín hiệu thành điểm đối sánh

## Mục tiêu bài học

Trong module **DATA_QUALITY**, đối sánh thực thể (*entity matching* hoặc *record linkage*) nhằm trả lời câu hỏi: **hai bản ghi đến từ các nguồn khác nhau có nói về cùng một thực thể hay không?** Ví dụ, CRM ghi `Nguyễn Minh An` và hệ thống chăm sóc khách hàng ghi `NGUYEN MINH AN`; số điện thoại có thể được chuẩn hóa về cùng dạng, nhưng địa chỉ đã thay đổi. Chỉ dựa vào tên hoặc số điện thoại sẽ dễ **gộp nhầm**, còn yêu cầu tất cả trường phải giống hệt nhau sẽ **bỏ sót** trường hợp thực sự cùng người.

Bài thuộc chương **Đối sánh thực thể**, chủ đề **“Kết hợp nhiều tín hiệu thành điểm đối sánh”**. Ta sẽ xây một cách chấm điểm **minh bạch, có thể tái lập**, đồng thời giữ các ràng buộc về **bằng chứng, phạm vi khóa, ngưỡng ra quyết định, duyệt thủ công và kiểm soát chất lượng**. Đây không chỉ là bài toán tạo ra một điểm số; nó là bài toán **đưa ra quyết định liên kết có rủi ro và có thể kiểm toán**.

Sau bài học, người học có thể:

1. Phân biệt **candidate generation/blocking**, **tạo đặc trưng so khớp**, **tính điểm**, **phân loại quyết định** và **gộp thực thể**.
2. Kết hợp tín hiệu tên, điện thoại, địa chỉ, email và ngày sinh trong một **weighted score** có quy tắc cụ thể.
3. Xử lý đúng **giá trị thiếu**, **tín hiệu bất đồng**, **tín hiệu tương quan** và **bằng chứng phủ quyết (must-not-link)**.
4. Thiết kế ngưỡng **đề xuất liên kết / cần duyệt / không liên kết / chưa đủ bằng chứng**, thay vì ép mọi cặp thành đúng–sai.
5. Dùng **PostgreSQL** và **Java 17+** tạo điểm cho 15 cặp giả định và tính metric trên nhãn kiểm chứng độc lập.
6. Thiết lập quality gate để hạn chế **false merge**, bảo vệ quyền riêng tư, giám sát drift và quản lý kết quả duyệt.

## 1. Điểm đối sánh giải quyết vấn đề gì?

Hình dung hai hệ thống có bản ghi:

| Trường | CRM – bản ghi A | Support – bản ghi B |
| --- | --- | --- |
| Tên | Nguyễn Minh An | NGUYỄN MINH AN |
| Số điện thoại | `0912 345 678` | `+84 912 345 678` |
| Địa chỉ | Phường Mẫu 1, thành phố X | Phường Mẫu 1, thành phố X |
| Email | `an.old@example.invalid` | `an.new@example.invalid` |
| Ngày sinh | Ngày sinh do nguồn cung cấp | Cùng ngày sinh đã chuẩn hóa |

Tên, điện thoại, địa chỉ và ngày sinh có thể cung cấp **bằng chứng ủng hộ**, còn email khác nhau **không nhất thiết bác bỏ** vì email có thể đổi. Nhưng điều ngược lại cũng quan trọng: nhiều người trong một gia đình có thể dùng cùng địa chỉ và số điện thoại liên hệ, nên nhiều trường giống nhau **không tự chứng minh cùng một người**.

Trong một quy trình đối sánh, nên tách:

1. **Xác định phạm vi:** so thực thể loại gì, giữa những nguồn/tenant nào, theo thời điểm nào?
2. **Tạo cặp ứng viên:** thu hẹp số cặp cần so bằng blocking hoặc tìm kiếm có kiểm soát.
3. **Chuẩn hóa và rút trích tín hiệu:** tạo các đặc trưng theo contract.
4. **Tính điểm và nhận diện hard constraints:** tổng hợp bằng chứng, phát hiện mâu thuẫn có thẩm quyền.
5. **Ra quyết định:** liên kết có điều kiện, chuyển duyệt, không liên kết, hoặc chưa đủ bằng chứng.
6. **Xác minh và quản trị identity:** lưu bằng chứng, phiên bản quyết định, giám sát lỗi gộp/không gộp và hỗ trợ thu hồi.

**Điểm cao là tín hiệu ưu tiên điều tra, không phải giấy phép tự động sửa mọi khóa chính/khóa ngoại.** Đặc biệt với thông tin cá nhân và dữ liệu tài chính, chi phí của một lần **gộp nhầm người** thường lớn hơn chi phí phải để hai hồ sơ chờ xác minh.

## 2. Chuẩn bị tín hiệu trước khi cộng điểm

### 2.1. Không chấm điểm trên chuỗi thô không cùng ngữ nghĩa

Một số tín hiệu ứng viên:

| Tín hiệu | Cách biểu diễn sau chuẩn hóa | Lưu ý |
| --- | --- | --- |
| **Tên** | Điểm tương tự `name_similarity` trong khoảng `[0,1]` | Khác thứ tự từ, dấu tiếng Việt, tên viết tắt và đồng âm cần quy tắc riêng. |
| **Điện thoại** | `phone_equal = true/false/NULL` khi đủ context quốc gia | Cùng số không bảo đảm cùng người; số có thể được tái cấp. |
| **Địa chỉ** | `address_equal` dựa trên thành phần/mã vùng có phiên bản | Cùng hộ gia đình hoặc tòa nhà là tín hiệu tương quan, không phải định danh duy nhất. |
| **Email** | `email_equal` theo contract canonicalization đã phê duyệt | Không tự bỏ dấu chấm, phần sau dấu `+` hoặc đổi local-part theo mọi nhà cung cấp. |
| **Ngày sinh** | `birth_date_equal` khi có dữ liệu cùng độ tin cậy và granularity | Thông tin cá nhân nhạy cảm; không nên coi trùng ngày sinh là bằng chứng đủ. |
| **ID đã chứng thực** | `verified_id_conflict` từ hệ thống định danh có thẩm quyền | Nếu hai ID chắc chắn thuộc hai thực thể khác nhau, cần **veto** dù score cao. |

Cần phân biệt **tín hiệu quan sát được** với **tín hiệu so sánh cho kết quả false**:

- `phone_equal = false`: có hai số so sánh được và **khác nhau**.
- `phone_equal = NULL`: một hoặc cả hai phía **thiếu số / không parse được / chưa được phép dùng**.
- `phone_equal = true`: hai biểu diễn đã chuẩn hóa trùng nhau nhưng **chưa xác nhận chủ sở hữu**.

Nếu biến `NULL` thành `false` mà không lưu metadata, hai lý do “khác số” và “không có số” sẽ bị lẫn. Ngược lại, bỏ mọi trường thiếu rồi chia lại cho tổng trọng số còn lại có thể tạo **điểm 100% chỉ từ một trường duy nhất**.

### 2.2. Ngữ cảnh của mỗi tín hiệu quan trọng

Tín hiệu chỉ có ý nghĩa khi biết:

- `source_system`, `tenant_id` và tập identity được phép so.
- Dạng chuẩn hóa và `normalization_version` của từng trường.
- Country/locale, timezone và đơn vị dữ liệu nếu có.
- `observed_at` hoặc `effective_at`: email/số điện thoại/địa chỉ thuộc thời điểm nào?
- `evidence_source` và `evidence_verified_at`: bằng chứng từ người dùng tự khai hay từ dịch vụ có thẩm quyền?
- Quyền được dùng trường cho mục đích đối sánh và thời hạn lưu trữ.
- Grain: một hồ sơ hiện hành hay một phiên bản CDC/sự kiện?

Đừng so số điện thoại `0912345678` với `+84912345678` bằng so chuỗi thô; nhưng cũng đừng tự thêm `+84` khi không có căn cứ cho quốc gia. Đừng coi mã `C100` ở hai tenant là cùng đối tượng nếu namespace được quy định theo tenant.

### 2.3. Các mức giá trị bằng chứng

Một thiết kế thường phân biệt:

1. **Bằng chứng mạnh có thẩm quyền:** cùng một stable identity được hệ thống xác thực cấp và đối chiếu đúng namespace, hiệu lực.
2. **Bằng chứng tương tự:** tên giống, số điện thoại giống, địa chỉ giống, email giống.
3. **Bằng chứng phủ quyết:** hai stable IDs đã xác minh và có ràng buộc **không được gộp** theo nghiệp vụ.
4. **Bằng chứng chưa đủ:** thiếu dữ liệu hoặc không thể so cùng thời điểm/đơn vị/locale.

Một tín hiệu “đúng format” chỉ chứng minh **validity**, không tự chứng minh **accuracy** hay quan hệ cùng thực thể. Vì vậy **normalization → evidence assessment → scoring → decision** là các bước riêng.

## 3. Tạo cặp ứng viên (blocking) trước khi tính điểm

Nếu tập A có 1 triệu bản ghi và tập B có 1 triệu, so toàn bộ cặp có thể cần \(10^{12}\) phép so sánh. Blocking giúp tìm **các cặp có khả năng đáng xem** rồi mới tính điểm.

Ví dụ các chiến lược tạo ứng viên:

- Cùng `tenant_id` hoặc tập tenant được **cho phép** đối soát.
- Cùng vùng quốc gia và cùng tiền tố tên đã chuẩn hóa khi chính sách cho phép.
- Cùng số điện thoại chuẩn hóa **hoặc** cùng email chuẩn hóa, nếu hai tín hiệu được phép xử lý.
- Cùng alias ổn định hoặc cùng khóa tham chiếu trong **một namespace**.
- Tìm gần đúng tên theo index/trigram và giới hạn `top-k` khi có thư viện phù hợp.

**Không dùng chỉ một điều kiện blocking quá chặt.** Nếu chỉ lấy cặp có cùng điện thoại, mọi khách vừa đổi số sẽ **không bao giờ tới bước scoring**, dù tên và các bằng chứng khác rất mạnh.

Một luồng minh họa:

~~~mermaid
flowchart TD
    A["Raw CRM / Support / Order"] --> B["Contract & scope / tenant / consent"]
    B --> C["Canonical fields + provenance"]
    C --> D["Candidate generation / blocking"]
    D --> E["Feature comparison"]
    E --> F["Score + evidence coverage + hard veto"]
    F --> G{"Decision"}
    G -->|AUTO_LINK_CANDIDATE| H["Gate xác minh / quản trị identity"]
    G -->|REVIEW| I["Human review có chứng cứ"]
    G -->|NO_MATCH| J["Không gộp; giữ audit"]
    G -->|INSUFFICIENT / HARD_CONFLICT| K["HOLD / điều tra / must-not-link"]
    H --> L["Identity graph có version"]
    I --> L
    L --> M["Quality metrics / drift / rollback"]
~~~

**Hai mức recall khác nhau:**

- **Candidate-generation recall:** bao nhiêu cặp thực sự cùng thực thể đã được đưa vào tập ứng viên?
- **Scoring/link recall:** trong các cặp có nhãn, bao nhiêu true matches vượt ngưỡng liên kết?

Score tốt không cứu được **true match bị bỏ ngay ở blocking**. Đo cả hai, không chỉ precision trên những cặp được sinh ra.

## 4. Công thức điểm có thể giải thích

### 4.1. Trọng số minh họa

Bài thực hành sử dụng năm tín hiệu, tổng trọng số bằng 1:

| Tín hiệu | Ký hiệu | Trọng số |
| --- | --- | ---: |
| Tên tương tự trong khoảng 0–1 | \(n\) | **0,25** |
| Điện thoại khớp | \(p\) | **0,30** |
| Địa chỉ khớp | \(a\) | **0,15** |
| Email khớp | \(e\) | **0,15** |
| Ngày sinh khớp | \(d\) | **0,15** |
| **Tổng** | | **1,00** |

Giá trị boolean quan sát được chuyển thành `true → 1`, `false → 0`. Tên được biểu diễn bằng một điểm tương tự trong `[0,1]` đã được upstream tính theo **một phương pháp/version cố định**.

**Điểm cộng có trọng số:**

\[
S=0.25n+0.30p+0.15a+0.15e+0.15d.
\]

Nếu một tín hiệu bị thiếu, đóng góp của nó vào \(S\) được đặt **0**, nhưng phải đồng thời tính **độ phủ bằng chứng** \(C\):

\[
C=\sum_{i\in\{\text{tên, phone, address, email, dob}\}}
w_i\,\mathbf{1}(x_i\ \text{được quan sát}).
\]

Nghĩa là:

- `false` được **quan sát**: đóng góp score = 0, nhưng trọng số đó **vẫn tính vào coverage**.
- `NULL` không quan sát được: đóng góp score = 0 **và** không tăng coverage.

Chính sách minh họa yêu cầu **\(C\geq0.70\)** mới đủ bằng chứng để đưa ra một trong ba kết luận điểm số. Ngưỡng coverage ở đây là **policy giả định**; không phải hằng số chung cho mọi domain.

### 4.2. Vì sao không chia lại cho trọng số còn quan sát?

Giả sử một cặp chỉ có **tên giống hoàn toàn**; điện thoại, địa chỉ, email và ngày sinh đều thiếu:

- `score = 0,25`.
- `coverage = 0,25`.
- **INSUFFICIENT_EVIDENCE**, dù tín hiệu tên đang quan sát được là 100% giống.

Nếu chia lại \(0.25/0.25=1.00\) rồi gọi là “100% match”, hệ thống có thể tự gộp người chỉ vì **trùng tên**.

Có những mô hình thống kê tính xác suất với missing features theo cơ chế riêng, nhưng phải **huấn luyện/calibrate và kiểm định**; không tự coi điểm chuẩn hóa theo trọng số có nghĩa là xác suất.

### 4.3. Điểm này không phải xác suất

`S = 0,90` nghĩa là **điểm theo công thức** đạt 0,90; **không có nghĩa xác suất hai bản ghi cùng người là 90%**. Để diễn giải thành xác suất cần tập nhãn đáng tin, dữ liệu phân bố đại diện, phương pháp hiệu chỉnh xác suất (*calibration*) và giám sát sau triển khai.

Trọng số trên chỉ dành cho bài tập, không phải cấu hình triển khai mặc định. Trong hệ thống thật phải đánh giá tần suất trùng tự nhiên, lỗi chuẩn hóa, tương quan tín hiệu, nguồn gốc và chi phí quyết định sai.

## 5. Thiết kế quyết định theo score, coverage và phủ quyết

Một policy minh họa:

| Ưu tiên | Điều kiện | Quyết định | Ý nghĩa |
| --- | --- | --- | --- |
| 1 | `same_scope = false` | **OUT_OF_SCOPE** | Không được so/gộp theo phạm vi contract. |
| 2 | `verified_id_conflict = true` | **HARD_CONFLICT** | Có bằng chứng không được gộp, **dù score cao**. |
| 3 | `evidence_coverage < 0.70` | **INSUFFICIENT_EVIDENCE** | Chưa đủ bằng chứng, không ép là NO_MATCH. |
| 4 | `score >= 0.85` | **AUTO_LINK_CANDIDATE** | Chỉ là ứng viên liên kết tự động **nếu gate bổ sung đạt**. |
| 5 | `0.60 <= score < 0.85` | **REVIEW** | Chuyển người/phương thức kiểm chứng đáng tin xét duyệt. |
| 6 | `score < 0.60` | **NO_MATCH** | Không đề xuất gộp theo policy hiện hành, không khẳng định tuyệt đối khác người. |

**Thứ tự rất quan trọng.** Một cặp có score 0,95 nhưng bị bằng chứng ID xác minh **phủ quyết** phải vào `HARD_CONFLICT` trước khi xét ngưỡng. Không được thiết kế `CASE WHEN score >= 0.85 THEN MATCH` ở đầu để vô tình bỏ qua điều kiện này.

**AUTO_LINK_CANDIDATE khác với MERGE_EXECUTED.** Với dữ liệu nhạy cảm hoặc tác động cao, có thể yêu cầu thêm kiểm tra không có must-not-link, uniqueness của identity graph, nguồn xác minh và độ tin cậy tối thiểu trước khi thực hiện gộp. Không tự sửa PK/FK của raw data dựa trên một score heuristic.

### 5.1. False positive và false negative khác chi phí

- **False positive:** hai người khác nhau bị nhận là một; hậu quả có thể gồm gửi thông tin sai người, gộp nhầm giao dịch, sai quyền truy cập.
- **False negative:** cùng người nhưng hệ thống không liên kết; hậu quả có thể gồm trùng CRM records, bỏ sót lịch sử hỗ trợ, chi phí vận hành bổ sung.
- **Review:** chi phí con người, độ trễ, nguy cơ quyết định không nhất quán.
- **HOLD:** làm chậm công bố hoặc liên kết nhưng bảo toàn tính không chắc chắn.

Thay đổi ngưỡng 0,85 thành 0,90 có thể giảm số auto-link nhưng tăng số cần review. Không chọn ngưỡng tùy tiện theo mục tiêu “ít hồ sơ phải duyệt”; nên chọn theo **giới hạn false merge có thể chấp nhận và chi phí nghiệp vụ**.

### 5.2. Tương quan và bằng chứng không độc lập

Tên và email có thể chứa cùng chuỗi tên; địa chỉ và số điện thoại có thể dùng chung trong một hộ gia đình. Nếu mô hình cộng điểm coi tất cả tín hiệu là độc lập, bằng chứng có thể bị **đếm hai lần**.

Các biện pháp:

1. Kiểm tra ma trận tương quan, tần suất giá trị phổ biến và đặc tính của từng nguồn.
2. Giảm trọng số hoặc gom nhóm tín hiệu có cùng nguồn gốc.
3. Không để số điện thoại dùng chung, email chung hoặc địa chỉ chung trở thành “khóa duy nhất”.
4. Dùng hard constraints đối với bằng chứng định danh được quản trị.
5. Đánh giá false positives theo phân khúc nguồn, tenant, quốc gia và độ đầy đủ tín hiệu.
6. Hiệu chỉnh các ngưỡng bằng bộ nhãn độc lập; giữ review path khi không chắc chắn.

**Mô hình cộng điểm chỉ minh họa cách kết hợp**; không thay thế đánh giá domain hoặc mô hình phân biệt được thiết kế riêng.

## 6. Ví dụ PostgreSQL: chấm điểm 15 cặp ứng viên

Các đoạn dưới dùng **PostgreSQL**, chạy tuần tự trong **cùng một session** vì tạo bảng tạm. Tất cả ID, feature và nhãn đều **giả định**; không có dữ liệu cá nhân thực.

Để tách biệt vấn đề kết hợp tín hiệu, ta giả định upstream đã:

- Tạo cặp ứng viên bằng blocking có kiểm soát.
- Chuẩn hóa các trường theo source/country/tenant và bản quy tắc được duyệt.
- Tính `name_similarity` trong khoảng 0–1 bằng một thuật toán cố định.
- Chuyển bốn tín hiệu còn lại thành `true`, `false` hoặc `NULL` theo bằng chứng thực sự quan sát được.
- Xác định `verified_id_conflict` từ nguồn **có thẩm quyền**, không suy từ khác số điện thoại/email.
- Xác định cặp có nằm trong scope được phép hay không.

SQL này **không cố chứng minh cách tính similarity tên**; phần đó thuộc feature extraction, cần version/test riêng.

### 6.1. Tạo bảng cặp ứng viên

~~~sql
CREATE TEMP TABLE match_pairs (
    pair_id                    text PRIMARY KEY,
    left_entity_id             text NOT NULL,
    right_entity_id            text NOT NULL,
    same_scope                 boolean NOT NULL,
    name_similarity            numeric(4, 3),
    phone_equal                boolean,
    address_equal              boolean,
    email_equal                boolean,
    birth_date_equal           boolean,
    verified_id_conflict       boolean NOT NULL DEFAULT false,
    CHECK (
        name_similarity IS NULL
        OR name_similarity BETWEEN 0 AND 1
    )
);

INSERT INTO match_pairs (
    pair_id, left_entity_id, right_entity_id,
    same_scope, name_similarity, phone_equal,
    address_equal, email_equal, birth_date_equal,
    verified_id_conflict
) VALUES
    ('P01','A01','B01',true, 1.000, true,  true,  true,  true,  false),
    ('P02','A02','B02',true, 0.900, true,  true,  false, true,  false),
    ('P03','A03','B03',true, 1.000, true,  true,  true,  false, true ),
    ('P04','A04','B04',true, 0.800, true,  true,  NULL,  NULL,  false),
    ('P05','A05','B05',true, 1.000, NULL,  NULL,  NULL,  NULL,  false),
    ('P06','A06','B06',true, 0.900, true,  false, true,  true,  false),
    ('P07','A07','B07',true, 0.000, false, true,  false, false, false),
    ('P08','A08','B08',true, 1.000, true,  true,  NULL,  true,  false),
    ('P09','A09','B09',false,1.000, true,  true,  true,  true,  false),
    ('P10','A10','B10',true, 0.600, true,  true,  true,  true,  false),
    ('P11','A11','B11',true, 0.900, NULL,  true,  true,  true,  false),
    ('P12','A12','B12',true, 1.000, true,  false, true,  true,  false),
    ('P13','A13','B13',true, 0.550, false, true,  false, true,  false),
    ('P14','A14','B14',true, 0.950, true,  NULL,  true,  NULL,  false),
    ('P15','A15','B15',true, 1.000, NULL,  NULL,  true,  NULL,  false);
~~~

Các trường `left_entity_id`/`right_entity_id` đóng vai trò **định danh bản ghi đầu vào** trong fixture, chưa phải canonical ID đã được phê duyệt. Mỗi cặp có một `pair_id` ổn định; trong sản xuất, nên bảo đảm tính duy nhất của cặp theo `(source, namespace, min(record_id), max(record_id), snapshot_version)` đối với đối sánh vô hướng, tránh sinh cùng cặp theo hai thứ tự.

### 6.2. Tính score và coverage độc lập

~~~sql
CREATE TEMP VIEW match_evaluations AS
WITH features AS (
    SELECT
        p.*,
        (
            COALESCE(p.name_similarity, 0) * 0.25
            + CASE WHEN p.phone_equal IS TRUE
                   THEN 0.30::numeric ELSE 0::numeric END
            + CASE WHEN p.address_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.email_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.birth_date_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
        ) AS raw_score,
        (
            CASE WHEN p.name_similarity IS NOT NULL
                 THEN 0.25::numeric ELSE 0::numeric END
            + CASE WHEN p.phone_equal IS NOT NULL
                   THEN 0.30::numeric ELSE 0::numeric END
            + CASE WHEN p.address_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.email_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.birth_date_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
        ) AS observed_weight
    FROM match_pairs p
)
SELECT
    f.*,
    ROUND(f.raw_score, 4) AS match_score,
    ROUND(f.observed_weight, 4) AS evidence_coverage,
    CASE
        WHEN f.same_scope IS FALSE
            THEN 'OUT_OF_SCOPE'
        WHEN f.verified_id_conflict IS TRUE
            THEN 'HARD_CONFLICT'
        WHEN f.observed_weight < 0.70
            THEN 'INSUFFICIENT_EVIDENCE'
        WHEN f.raw_score >= 0.85
            THEN 'AUTO_LINK_CANDIDATE'
        WHEN f.raw_score >= 0.60
            THEN 'REVIEW'
        ELSE 'NO_MATCH'
    END AS match_decision
FROM features f;

SELECT
    pair_id,
    match_score,
    evidence_coverage,
    verified_id_conflict,
    match_decision
FROM match_evaluations
ORDER BY pair_id;
~~~

**Vì sao dùng `numeric` thay cho `float` trong fixture?** Để kiểm tra ngưỡng **0,85** có thể tái lập mà không vướng sai khác biểu diễn nhị phân. Điểm số vẫn cần được lưu cùng `scoring_policy_version` và độ chính xác làm tròn; trong hệ thống thật, không so ngưỡng trên giá trị đã round nếu policy định nghĩa so trên điểm gốc.

### 6.3. Đối chiếu kết quả mẫu

| Pair | Điểm | Coverage | Quyết định | Giải thích |
| --- | ---: | ---: | --- | --- |
| P01 | **1,0000** | 1,00 | AUTO_LINK_CANDIDATE | Cả năm tín hiệu khớp. |
| P02 | **0,8250** | 1,00 | REVIEW | Email khác, các bằng chứng còn lại ủng hộ. |
| P03 | **0,8500** | 1,00 | HARD_CONFLICT | Có ID xác minh mâu thuẫn; **veto** thắng score. |
| P04 | **0,6500** | 0,70 | REVIEW | Chưa quan sát email và ngày sinh, vẫn đủ coverage mức tối thiểu. |
| P05 | **0,2500** | 0,25 | INSUFFICIENT_EVIDENCE | Chỉ tên giống nhau. |
| P06 | **0,8250** | 1,00 | REVIEW | Điểm cao nhưng có tín hiệu bất đồng. |
| P07 | **0,1500** | 1,00 | NO_MATCH | Chỉ địa chỉ khớp. |
| P08 | **0,8500** | 0,85 | AUTO_LINK_CANDIDATE | Email thiếu nhưng các tín hiệu còn lại đủ. |
| P09 | **1,0000** | 1,00 | OUT_OF_SCOPE | Không được liên kết dù tín hiệu giống hoàn toàn. |
| P10 | **0,9000** | 1,00 | AUTO_LINK_CANDIDATE | Điểm rất cao nhưng bộ nhãn minh họa cho thấy **false positive**. |
| P11 | **0,6750** | 0,70 | REVIEW | Điện thoại thiếu, chưa mặc định khác số. |
| P12 | **0,8500** | 1,00 | AUTO_LINK_CANDIDATE | Địa chỉ khác, các tín hiệu khác ủng hộ. |
| P13 | **0,4375** | 1,00 | NO_MATCH | Tên chỉ tương tự một phần, các tín hiệu còn lại đa số bất đồng. |
| P14 | **0,6875** | 0,70 | REVIEW | Thiếu địa chỉ và ngày sinh, có tên/phone/email ủng hộ. |
| P15 | **0,4000** | 0,40 | INSUFFICIENT_EVIDENCE | Tên và email khớp nhưng nhiều trường chưa có. |

Bộ kiểm thử **cố ý có một cặp P10 điểm 0,90 nhưng thực tế khác người**. Đây là ví dụ cho vấn đề có thể xảy ra khi điện thoại, địa chỉ và email được chia sẻ trong nhóm người cùng nhà, cùng tổ chức hoặc do dữ liệu bị sao chép. Không có công thức điểm cộng đơn giản nào bảo đảm không sai.

### 6.4. Profile các quyết định và bằng chứng thiếu

~~~sql
SELECT
    match_decision,
    COUNT(*) AS pair_count
FROM match_evaluations
GROUP BY match_decision
ORDER BY match_decision;

SELECT
    COUNT(*) AS candidate_pairs,
    COUNT(*) FILTER (
        WHERE same_scope
    ) AS in_scope_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
    ) AS auto_link_candidates,
    COUNT(*) FILTER (
        WHERE match_decision = 'REVIEW'
    ) AS review_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'NO_MATCH'
    ) AS no_match_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'INSUFFICIENT_EVIDENCE'
    ) AS insufficient_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'HARD_CONFLICT'
    ) AS hard_conflicts,
    COUNT(*) FILTER (
        WHERE match_decision = 'OUT_OF_SCOPE'
    ) AS out_of_scope_pairs
FROM match_evaluations;
~~~

Kết quả: **15 cặp**, gồm **14 cặp cùng scope**, **4 AUTO_LINK_CANDIDATE**, **5 REVIEW**, **2 NO_MATCH**, **2 INSUFFICIENT_EVIDENCE**, **1 HARD_CONFLICT** và **1 OUT_OF_SCOPE**.

Không cộng lượt “phone missing” và “DOB missing” rồi gọi là số cặp lỗi; một cặp có thể thiếu nhiều trường. Nếu muốn đếm cặp chưa đủ bằng chứng, dùng chính `match_decision` hoặc `COUNT(DISTINCT pair_id)`.

### 6.5. Lưu trạng thái nguồn tính điểm và phiên bản

Bảng/view thực tế nên đi kèm:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `pair_id`, `left_ref`, `right_ref` | P10, ID bản ghi hai nguồn | Theo dõi cặp đã được sinh và duyệt. |
| `candidate_generator_version` | `blocking@v3` | Phân tích recall thay đổi khi cập nhật blocking. |
| `feature_version` | `signals@v2` | Tái lập parse/chuẩn hóa/tương tự tên. |
| `scoring_policy_version` | `weighted@v1` | Biết trọng số/ngưỡng nào đã dùng. |
| `match_score`, `evidence_coverage` | 0,9000 / 1,0000 | Điểm và mức đủ bằng chứng. |
| `hard_conflict_reason` | `VERIFIED_ID_CONFLICT` | Bằng chứng không được gộp. |
| `decision` | `AUTO_LINK_CANDIDATE` | Quyết định của rule engine, chưa phải merge. |
| `evaluation_as_of`, `input_snapshot_ids` | Timestamp, snapshot list | Có thể tái hiện kết quả theo thời gian. |
| `review_status`, `reviewer_reference` | `APPROVED/REJECTED/PENDING` | Quy trình xét duyệt và audit. |

Trong ví dụ, các feature số đã được điền trực tiếp. Hệ thống thực nên lưu thêm **nguồn gốc và thời điểm của từng field**, không chỉ năm giá trị so sánh.

## 7. Đánh giá với nhãn kiểm chứng độc lập

### 7.1. Tuyệt đối không dùng “nhãn thật” làm đầu vào scoring

Để biết mô hình có sai, cần tập **nhãn cùng thực thể/khác thực thể** được xác minh bởi quy trình độc lập. Không dùng kết quả của chính score làm ground truth, và không dùng nhãn test khi chọn trọng số rồi tuyên bố test độc lập.

Tạo tập nhãn **giả định** cho 12 cặp. P05/P15 chưa đủ bằng chứng và P09 ngoài scope nên **không có nhãn trong ví dụ**.

~~~sql
CREATE TEMP TABLE reviewed_pair_labels (
    pair_id text PRIMARY KEY REFERENCES match_pairs(pair_id),
    same_entity boolean NOT NULL,
    review_source text NOT NULL
);

INSERT INTO reviewed_pair_labels VALUES
    ('P01', true,  'synthetic-independent-review'),
    ('P02', true,  'synthetic-independent-review'),
    ('P03', false, 'synthetic-independent-review'),
    ('P04', true,  'synthetic-independent-review'),
    ('P06', false, 'synthetic-independent-review'),
    ('P07', false, 'synthetic-independent-review'),
    ('P08', true,  'synthetic-independent-review'),
    ('P10', false, 'synthetic-independent-review'),
    ('P11', true,  'synthetic-independent-review'),
    ('P12', true,  'synthetic-independent-review'),
    ('P13', false, 'synthetic-independent-review'),
    ('P14', true,  'synthetic-independent-review');
~~~

Có **12 cặp có nhãn**, gồm **7 cặp thật sự cùng thực thể** và **5 cặp khác thực thể** trong fixture. Cặp P10 là **false positive** đối với ngưỡng tự động.

### 7.2. Precision của đề xuất liên kết tự động

~~~sql
WITH labeled AS (
    SELECT
        e.pair_id,
        e.match_decision,
        l.same_entity
    FROM match_evaluations e
    JOIN reviewed_pair_labels l
      ON l.pair_id = e.pair_id
)
SELECT
    COUNT(*) AS labeled_pairs,
    COUNT(*) FILTER (
        WHERE same_entity
    ) AS true_matching_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
    ) AS auto_link_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
          AND same_entity
    ) AS auto_link_true_positives,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
          AND NOT same_entity
    ) AS auto_link_false_positives,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE match_decision = 'AUTO_LINK_CANDIDATE'
              AND same_entity
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE match_decision = 'AUTO_LINK_CANDIDATE'
            ), 0
        ), 2
    ) AS auto_link_precision_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE match_decision = 'AUTO_LINK_CANDIDATE'
              AND same_entity
        ) / NULLIF(
            COUNT(*) FILTER (WHERE same_entity), 0
        ), 2
    ) AS auto_link_recall_on_labeled_pct,
    COUNT(*) FILTER (
        WHERE match_decision = 'REVIEW'
    ) AS review_queue_pairs
FROM labeled;
~~~

Kết quả:

| Metric | Giá trị |
| --- | ---: |
| `labeled_pairs` | **12** |
| `true_matching_pairs` | **7** |
| `auto_link_pairs` | **4** |
| `auto_link_true_positives` | **3** |
| `auto_link_false_positives` | **1** |
| `auto_link_precision_pct` | **3/4 = 75%** |
| `auto_link_recall_on_labeled_pct` | **3/7 ≈ 42,86%** |
| `review_queue_pairs` | **5** |

Điểm đáng chú ý: **4 cặp auto-link nhưng 1 cặp bị sai** theo nhãn giả định, nên precision chỉ **75%**. Với miền có rủi ro lớn khi gộp nhầm, đây là **kết quả không đạt để tự động merge**. Không nên lấy “có 4 cặp điểm cao” làm bằng chứng hệ thống chính xác.

**Diễn giải recall ở đây có giới hạn:** nó chỉ tính **tỷ lệ true matches có nhãn trong 12 cặp đã sinh ra** được gắn đề xuất liên kết tự động. Nó **không đo** những cặp thật sự cùng người bị bỏ qua ở candidate generation. Không gọi 42,86% là recall toàn hệ thống.

### 7.3. Đánh giá review và trường hợp xung đột

~~~sql
SELECT
    e.match_decision,
    l.same_entity,
    COUNT(*) AS labeled_pairs
FROM match_evaluations e
JOIN reviewed_pair_labels l
  ON l.pair_id = e.pair_id
GROUP BY e.match_decision, l.same_entity
ORDER BY e.match_decision, l.same_entity;
~~~

Trong 5 cặp `REVIEW`, có **4 cặp cùng thực thể** (P02, P04, P11, P14) và **1 cặp khác thực thể** (P06). Đây là lý do phải lưu review queue và **không gọi mọi REVIEW là lỗi scoring**; review giúp tránh tự động gộp nhầm khi bằng chứng chưa đủ quyết định.

P03 là `HARD_CONFLICT`: điểm 0,85 nhưng nhãn xác minh là khác thực thể. Nếu đặt ngưỡng trước kiểm tra conflict, P03 sẽ là một false positive nữa.

### 7.4. Precision, recall và coverage không thể thay thế nhau

| Metric | Tử số/mẫu số | Hạn chế |
| --- | --- | --- |
| **Auto-link precision** | True matches trong các auto-link có nhãn / các auto-link có nhãn | Nhạy với độ đại diện và cách chọn cặp để đánh nhãn. |
| **Auto-link recall trong candidate set** | True matches được auto-link / tất cả true matches có nhãn trong candidate set | Không đo true matches chưa từng được sinh cặp. |
| **Candidate recall** | True pairs được sinh / tất cả true pairs trong benchmark đủ rộng | Cần tập ground truth trước hoặc độc lập với blocking. |
| **Review rate** | Số cặp REVIEW / số cặp trong scope | Đo chi phí vận hành, không phải chất lượng tự động. |
| **Insufficient-evidence rate** | Cặp thiếu coverage / cặp trong scope | Đo độ đầy đủ đặc trưng/bằng chứng. |
| **False merge count** | Số liên kết đã gộp được xác nhận sai | Metric sự cố thực, không chỉ metric offline. |
| **Time-to-resolution** | Từ khi vào REVIEW/HOLD đến khi có quyết định đáng tin | Liên hệ timeliness/SLA. |

Nếu mẫu số = 0, metric là **N/A/không xác định**, không được tự báo precision 100%. Khi có nhiều tenant/partition, gộp **số TP/FP** rồi mới chia; không trung bình phần trăm nhóm có cỡ mẫu khác nhau.

## 8. Phụ thuộc vào ngưỡng, độ phủ và calibration

### 8.1. Ngưỡng không nên là một con số mặc định

Trong ví dụ:

- Tại `0.85`: 4 cặp được đề xuất auto-link (trong đó 1 cặp khác thực thể).
- Nếu nâng ngưỡng thành `0.95`: trong fixture chỉ P01 còn vượt ngưỡng, bỏ bớt các đề xuất khác, nhưng điều đó **không chứng minh** mọi cặp vượt 0,95 trong dữ liệu thật đều đúng.
- Nếu hạ ngưỡng thành `0.80`: P02/P06 có thể được đưa vào auto-link; P06 là cặp khác thực thể trong bộ nhãn giả định.

Khi chọn ngưỡng nên dùng tập validation riêng, đánh giá PR curve/precision-recall theo cohort, và kiểm tra **false positive rate tại khối lượng vận hành dự kiến**. Một số tổ chức có thể dùng **hai ngưỡng** với vùng abstain/review ở giữa; các mức phải dựa vào chi phí cụ thể, không chỉ F1 cao nhất.

### 8.2. Một weighted score không được gọi là xác suất

Nếu cần ước lượng \(P(\text{same entity}\mid\text{signals})\), có thể dùng mô hình xác suất hoặc học máy, sau đó kiểm tra:

- **Calibration:** các cặp được dự báo xác suất 0,9 có khoảng 90% thật sự cùng thực thể trên tập kiểm chứng tương ứng không?
- **Class imbalance:** tỷ lệ cặp cùng người trong tập ứng viên khác xa so với mọi cặp ngẫu nhiên.
- **Sampling bias:** chỉ gán nhãn cặp điểm cao sẽ không đo được false negatives và candidate recall.
- **Group drift:** thay đổi tên, thiết bị, nguồn dữ liệu, quốc gia, đối tác, địa chỉ hoặc thói quen dùng số liên hệ.
- **Concept drift:** ý nghĩa của cùng một trường hoặc quy tắc kinh doanh thay đổi.
- **Cost:** false merge có thể nghiêm trọng hơn việc bỏ sót liên kết.

Không dùng trực tiếp điểm 0,90 làm xác suất 90% trong dashboard, báo cáo rủi ro hoặc giao diện xét duyệt. Với score heuristic, nên hiển thị **score/threshold/policy version**.

### 8.3. Tránh học từ chính quyết định của hệ thống

Nếu lấy các cặp đã được auto-link làm nhãn “true” và dùng để huấn luyện, hệ thống sẽ củng cố sai lầm sẵn có. Để đánh giá độc lập:

1. Lấy mẫu gồm cặp điểm cao, trung bình, thấp và một số **cặp ngoài blocking**.
2. Có quy trình gán nhãn riêng với bằng chứng đáng tin và quy tắc xử lý bất đồng reviewer.
3. Tách train/validation/test theo thời gian, người và nguồn để tránh rò rỉ dữ liệu.
4. Giữ tập test chưa dùng trong lúc chỉnh ngưỡng.
5. Gắn version của đặc trưng, score và ground truth ở từng lần đánh giá.
6. Không sử dụng nhãn chỉ dựa trên thông tin sau thời điểm quyết định nếu không đánh dấu rõ đánh giá hồi cứu.

## 9. Xử lý cặp chưa đủ bằng chứng và tín hiệu phủ quyết

### 9.1. NULL, bất đồng và trạng thái chưa kiểm chứng

Một thiết kế chống suy đoán:

| Trường hợp | Xử lý hợp lý |
| --- | --- |
| Điện thoại không có ở một nguồn | `phone_equal=NULL`, coverage giảm, không coi là bằng chứng bất đồng. |
| Điện thoại có ở hai nguồn nhưng khác nhau | `phone_equal=false`, coverage vẫn có trọng số đó. |
| Tên giống và tất cả tín hiệu khác thiếu | `INSUFFICIENT_EVIDENCE`, không được tự gộp. |
| Cùng địa chỉ nhưng tên/định danh khác | Chỉ một tín hiệu ủng hộ, có thể `NO_MATCH` hoặc REVIEW theo policy. |
| Hai stable IDs được xác minh thuộc hai thực thể khác nhau | `HARD_CONFLICT` ngay cả khi score cao; phải giữ must-not-link. |
| Cặp khác tenant mà contract cấm liên kết | `OUT_OF_SCOPE` trước khi scoring thành quyết định. |
| Hai số điện thoại trùng nhau nhưng đã qua thời điểm tái cấp | Cần lịch sử ownership/verification; không suy cùng người. |
| Các tín hiệu từ snapshot khác thời điểm | `UNKNOWN_EVIDENCE`/HOLD nếu không thể so cùng ngữ cảnh. |

Mọi quyết định nên có **reason codes**. Một cặp có thể đồng thời thiếu điện thoại, có email khác và địa chỉ cũ; score tổng không cho biết nguyên nhân nếu không lưu từng feature.

### 9.2. Phủ quyết phải đến từ chứng cứ đáng tin

`verified_id_conflict` trong fixture được giả định từ hệ thống cấp identity có thẩm quyền. Không được tạo cờ này chỉ vì:

- Hai số điện thoại khác nhau.
- Hai địa chỉ khác nhau.
- Hai email khác nhau.
- Hai tên có dấu khác nhau.
- Hai mã khách của hai nguồn khác namespace.

Các thuộc tính trên có thể thay đổi hoặc không đủ chứng minh khác người. **Hard veto** phải có contract xác định, `evidence_id`, thời hạn hiệu lực, provenance và cơ chế kháng nghị/sửa khi nguồn tham chiếu sai.

### 9.3. Không đánh giá thiếu bằng chứng bằng cách tự gán 0 rồi gọi NO_MATCH

Nếu chỉ dùng điểm \(S\) với ngưỡng 0,60 và bỏ coverage, P05/P15 sẽ bị gán `NO_MATCH` vì score thấp. Điều đó biến **không biết** thành kết luận “khác người”. Bài mẫu dùng `INSUFFICIENT_EVIDENCE` để giữ trường hợp chưa đủ quan sát, giúp phát hiện **data completeness gap** thay vì coi đó là sự thật định danh.

## 10. Java 17+: bộ tính điểm thống nhất với SQL

Đoạn Java 17+ dưới đây dùng **thư viện chuẩn** và `BigDecimal` để tính điểm chính xác theo các hệ số thập phân. Input là **tín hiệu đã chuẩn hóa**, không chứa tên/số điện thoại/email thô. Trạng thái trả về phản ánh **quyết định heuristic**, không tự cập nhật identity graph.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public class MultiSignalEntityMatcher {
    enum Decision {
        AUTO_LINK_CANDIDATE,
        REVIEW,
        NO_MATCH,
        INSUFFICIENT_EVIDENCE,
        HARD_CONFLICT,
        OUT_OF_SCOPE,
        INVALID_FEATURES
    }

    record Pair(
        String pairId,
        boolean sameScope,
        BigDecimal nameSimilarity,
        Boolean phoneEqual,
        Boolean addressEqual,
        Boolean emailEqual,
        Boolean birthDateEqual,
        boolean verifiedIdConflict
    ) {}

    record Result(
        Decision decision,
        BigDecimal score,
        BigDecimal evidenceCoverage,
        String reasonCode
    ) {}

    static final BigDecimal NAME_WEIGHT = new BigDecimal("0.25");
    static final BigDecimal PHONE_WEIGHT = new BigDecimal("0.30");
    static final BigDecimal ADDRESS_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal EMAIL_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal DOB_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal MIN_COVERAGE = new BigDecimal("0.70");
    static final BigDecimal AUTO_THRESHOLD = new BigDecimal("0.85");
    static final BigDecimal REVIEW_THRESHOLD = new BigDecimal("0.60");

    static BigDecimal binaryContribution(Boolean value, BigDecimal weight) {
        return Boolean.TRUE.equals(value) ? weight : BigDecimal.ZERO;
    }

    static BigDecimal observedWeight(Object value, BigDecimal weight) {
        return value == null ? BigDecimal.ZERO : weight;
    }

    static Result evaluate(Pair p) {
        if (p == null || p.pairId() == null || p.pairId().isBlank()
                || (p.nameSimilarity() != null
                    && (p.nameSimilarity().compareTo(BigDecimal.ZERO) < 0
                        || p.nameSimilarity().compareTo(BigDecimal.ONE) > 0))) {
            return new Result(
                Decision.INVALID_FEATURES,
                BigDecimal.ZERO, BigDecimal.ZERO,
                "INVALID_INPUT_OR_NAME_SIMILARITY"
            );
        }

        BigDecimal score =
            (p.nameSimilarity() == null ? BigDecimal.ZERO
                : p.nameSimilarity().multiply(NAME_WEIGHT))
            .add(binaryContribution(p.phoneEqual(), PHONE_WEIGHT))
            .add(binaryContribution(p.addressEqual(), ADDRESS_WEIGHT))
            .add(binaryContribution(p.emailEqual(), EMAIL_WEIGHT))
            .add(binaryContribution(p.birthDateEqual(), DOB_WEIGHT));

        BigDecimal coverage =
            observedWeight(p.nameSimilarity(), NAME_WEIGHT)
            .add(observedWeight(p.phoneEqual(), PHONE_WEIGHT))
            .add(observedWeight(p.addressEqual(), ADDRESS_WEIGHT))
            .add(observedWeight(p.emailEqual(), EMAIL_WEIGHT))
            .add(observedWeight(p.birthDateEqual(), DOB_WEIGHT));

        // Thứ tự gate giống CASE trong PostgreSQL.
        Decision decision;
        String reason;
        if (!p.sameScope()) {
            decision = Decision.OUT_OF_SCOPE;
            reason = "SCOPE_NOT_ALLOWED";
        } else if (p.verifiedIdConflict()) {
            decision = Decision.HARD_CONFLICT;
            reason = "VERIFIED_ID_MUST_NOT_LINK";
        } else if (coverage.compareTo(MIN_COVERAGE) < 0) {
            decision = Decision.INSUFFICIENT_EVIDENCE;
            reason = "FEATURE_COVERAGE_TOO_LOW";
        } else if (score.compareTo(AUTO_THRESHOLD) >= 0) {
            decision = Decision.AUTO_LINK_CANDIDATE;
            reason = "HIGH_HEURISTIC_SCORE";
        } else if (score.compareTo(REVIEW_THRESHOLD) >= 0) {
            decision = Decision.REVIEW;
            reason = "REVIEW_BAND";
        } else {
            decision = Decision.NO_MATCH;
            reason = "BELOW_REVIEW_BAND";
        }

        return new Result(
            decision,
            score.setScale(4, RoundingMode.HALF_UP),
            coverage.setScale(4, RoundingMode.HALF_UP),
            reason
        );
    }

    public static void main(String[] args) {
        List<Pair> cases = List.of(
            // P01: tất cả tín hiệu khớp
            new Pair("P01", true, new BigDecimal("1.000"),
                true, true, true, true, false),
            // P03: score 0.85, nhưng phải bị hard veto
            new Pair("P03", true, new BigDecimal("1.000"),
                true, true, true, false, true),
            // P05: chỉ tên khớp, coverage 0.25
            new Pair("P05", true, new BigDecimal("1.000"),
                null, null, null, null, false),
            // P10: score 0.90 nhưng thực tế vẫn có thể sai
            new Pair("P10", true, new BigDecimal("0.600"),
                true, true, true, true, false)
        );

        cases.stream().map(MultiSignalEntityMatcher::evaluate)
            .forEach(System.out::println);

        // P01 = AUTO_LINK_CANDIDATE (1.0000; 1.0000)
        // P03 = HARD_CONFLICT      (0.8500; 1.0000)
        // P05 = INSUFFICIENT_EVIDENCE (0.2500; 0.2500)
        // P10 = AUTO_LINK_CANDIDATE (0.9000; 1.0000)
    }
}
~~~

### 10.1. Những điều Java mẫu chưa làm

- Không tự tính name similarity từ chuỗi Unicode; cần một bộ feature extractor riêng, có version, normalization và test thống nhất.
- Không tự truy cập nguồn định danh để xác minh `verifiedIdConflict`.
- Không tính xác suất đã calibration hoặc giải quyết tương quan giữa các tín hiệu.
- Không tính pair blocking recall hoặc quản trị nhãn độc lập.
- Không thực hiện merge hay sửa FK; đó là một **quy trình riêng có transaction, audit và rollback**.
- Không kiểm tra snapshot lệch thời gian, missing evidence metadata, consent, quality của upstream; những thiếu sót này cần được gate trước khi gọi scorer.

Một API production nên trả cả **feature values, missing indicators, source reliability, score, coverage, veto reasons, policy version và decision**; không chỉ trả một boolean `same_person`.

## 11. Gộp nhiều cặp thành nhóm thực thể: không chỉ so từng cặp

Kết quả đối sánh cặp là **cạnh** trong một đồ thị. Việc tạo identity từ các cạnh đòi hỏi thêm quy tắc.

Giả sử:

- A có điểm cao với B.
- B có điểm cao với C.
- A có điểm thấp với C, hoặc giữa A và C có bằng chứng **must-not-link**.

Nếu chỉ dùng thuật toán nối tất cả thành phần liên thông (*connected components*), ba bản ghi sẽ bị gộp vào **một cụm**, kể cả khi A và C xung đột. Tính bắc cầu của kết quả **tương tự** không bảo đảm tính bắc cầu của quyết định **cùng thực thể đã xác minh**.

Trước khi tạo cluster:

1. Kiểm tra mọi cạnh được phê duyệt, không chỉ score cao.
2. Phát hiện **must-not-link** giữa bất kỳ hai nút nào trong cluster dự định.
3. Kiểm tra cùng namespace hoặc quy tắc cross-namespace được phép.
4. Kiểm tra **cardinality**: có thể có một hồ sơ hiện hành cho mỗi source hay không?
5. Tránh **merge cycle**, trùng canonical ID và xung đột alias theo thời gian.
6. Giữ `original_record_id`, `source_system`, `cluster_version` và lineage để tách lại khi quyết định sai.
7. Chạy đối soát downstream: số order, tổng tiền, hỗ trợ khách hàng, quyền truy cập và số bản ghi không mất/nhân bất thường.

**Không viết lại raw ID khi mới chỉ có AUTO_LINK_CANDIDATE.** Ưu tiên identity bridge có version; quyết định merge phải có thủ tục phê duyệt và reversal khi phát hiện sai.

## 12. Quality gate và quy trình xét duyệt

### 12.1. Gate theo mức rủi ro

| Tình huống | Trạng thái đối sánh | Quyết định vận hành |
| --- | --- | --- |
| Score cao, coverage đủ nhưng **chưa có đánh giá độ chính xác độc lập** | AUTO_LINK_CANDIDATE | **HOLD auto-merge** cho tới khi policy/validation đạt. |
| Có ID xác minh phủ quyết | HARD_CONFLICT | **BLOCK** gộp và ghi must-not-link. |
| Khác tenant ngoài scope | OUT_OF_SCOPE | **BLOCK** liên kết qua scope đó. |
| Coverage thấp | INSUFFICIENT_EVIDENCE | **HOLD** và bổ sung bằng chứng, không tự gọi NO_MATCH. |
| Điểm ở vùng REVIEW | REVIEW | Duyệt theo evidence bundle, có reviewer và SLA. |
| Điểm thấp, coverage đủ | NO_MATCH | Không gộp ở policy hiện tại; có thể tái đánh giá nếu dữ liệu mới xuất hiện. |
| Mô hình có false-positive rate vượt giới hạn | Gate mô hình **BLOCK** | Không bật auto-link; điều chỉnh trọng số, ngưỡng, blocking và test. |
| Có xung đột trong identity cluster | Cluster **BLOCK** | Không publish cluster mới cho đến khi xử lý. |

Với fixture, precision của đề xuất tự động chỉ **75%**. Nếu policy nghiệp vụ yêu cầu **ít nhất 99,5% auto-link precision trên tập validation đáng tin**, ví dụ này **không đạt**. Lưu ý: 12 nhãn giả định là tập quá nhỏ để chứng minh một SLO production; chỉ minh họa cách gate dựa trên dữ liệu chứ không dựa vào cảm giác.

### 12.2. Human review cần có chứng cứ, không chỉ số điểm

Giao diện review nên hiển thị trong phạm vi quyền truy cập:

- Record refs của hai phía, nguồn và phiên bản snapshot.
- Từng feature đã chuẩn hóa, **không nhất thiết hiển thị toàn bộ PII**.
- Tín hiệu nào trùng/khác/thiếu, độ tin cậy và thời gian.
- Score, coverage, policy version, hard veto và must-not-link.
- Bằng chứng identity có thẩm quyền, hồ sơ tranh chấp hoặc rủi ro collision.
- Các lựa chọn `SAME_ENTITY`, `DIFFERENT_ENTITY`, `INSUFFICIENT_EVIDENCE` và lý do.
- Reviewer, thời điểm, mức phê duyệt thứ hai nếu tác động cao và cơ chế kháng nghị/rollback.

Không bắt reviewer “chọn có/không” khi bằng chứng không đủ. Trạng thái **INSUFFICIENT_EVIDENCE** phải là lựa chọn hợp lệ.

### 12.3. Audit trail của một quyết định

Một bản ghi quyết định nên có:

~~~json
{
  "pair_id": "P10",
  "left_ref": "CRM/A10",
  "right_ref": "SUPPORT/B10",
  "scoring_policy_version": "weighted-demo-v1",
  "feature_version": "signals-demo-v1",
  "match_score": 0.9,
  "evidence_coverage": 1.0,
  "decision": "AUTO_LINK_CANDIDATE",
  "identity_merge_executed": false,
  "verification_status": "PENDING_INDEPENDENT_REVIEW",
  "reason_codes": ["HIGH_HEURISTIC_SCORE"],
  "evaluation_as_of": "2026-12-10T10:00:00Z"
}
~~~

Trong ví dụ, **P10 có ground truth là khác thực thể**, nên hoạt động QA sau đó phải chuyển đề xuất sang **REJECTED/MUST_NOT_LINK** qua một quyết định có audit, không xóa sạch lịch sử điểm số. Một kết quả khác trong tương lai cần ghi **policy version/evidence snapshot mới**, không sửa lại kết quả đánh giá cũ để trông như chưa từng có lỗi.

## 13. Giám sát drift và tác động lên các chiều chất lượng

### 13.1. Các chỉ số nên thu thập

| Metric | Grain/định nghĩa | Ý nghĩa |
| --- | --- | --- |
| `generated_candidate_pairs` | Số cặp sau blocking theo source/tenant/batch | Theo dõi khối lượng ứng viên. |
| `candidate_recall_on_benchmark` | True pairs có mặt trong candidates / true pairs benchmark | Đo liệu blocking có làm bỏ sót cặp thật không. |
| `feature_missing_rate` | Cặp thiếu từng tín hiệu / cặp đủ điều kiện | Phát hiện producer thay schema và mất dữ liệu. |
| `evidence_coverage_distribution` | Histogram coverage theo nguồn/nhóm | Tránh score cao do thiếu trường. |
| `auto_link_candidate_rate` | Auto candidates / cặp trong scope | Theo dõi khối lượng auto-link đề xuất. |
| `human_review_rate` | Review / cặp trong scope | Dự báo chi phí SLA duyệt. |
| `hard_conflict_count` | Cặp bị nguồn định danh phủ quyết | Điều tra mâu thuẫn identity và mapping. |
| `labeled_auto_precision` | True links / auto proposals có nhãn | Gate an toàn; phải biết cỡ mẫu và sampling. |
| `labeled_auto_recall` | True links auto / true pairs có nhãn trong candidates | Không thay candidate recall. |
| `false_merge_incidents` | Các merge đã chạy được xác nhận sai | Rủi ro vận hành nghiêm trọng. |
| `review_age_p95` | Phân vị tuổi các case review | Timeliness của quy trình chứng thực. |
| `cluster_must_not_link_violations` | Cluster chứa cặp phủ quyết | Cấm publish identity graph sai. |
| `linked_identity_count_delta` | Số identity trước–sau thay policy | Phát hiện gộp/tách hàng loạt ngoài dự kiến. |
| `downstream_reconciliation_delta` | Chênh lệch fact counts/sums theo snapshot | Chặn fanout hoặc mất dữ liệu khi gộp. |

Trong dashboard, không lấy trung bình phần trăm các tenant có quy mô khác nhau. Tính từ **số cặp và số nhãn** phù hợp; không xem số cặp review là số lỗi, vì nhiều cặp chỉ **chưa đủ bằng chứng**.

### 13.2. Phân tích theo cohort

Theo dõi riêng các nhóm có điều kiện khác nhau:

- Quốc gia và cách ghi tên/ngôn ngữ.
- Tenant, nguồn CRM, đối tác và hệ thống hỗ trợ.
- Cặp có/không có số điện thoại/email.
- Bản ghi có chung địa chỉ hộ gia đình hoặc số tổng đài.
- Bản ghi mới và bản ghi lịch sử đến muộn.
- Cặp có dữ liệu bị truncate, lỗi Unicode, thiếu country code hoặc ID mất số 0 đầu.
- Phiên bản normalization/feature/scoring mới và cũ.

**Cẩn trọng với sai lệch chất lượng giữa nhóm.** Một thuật toán tương tự tên có thể hoạt động khác nhau với tên tiếng Việt có dấu, tên viết tắt hoặc họ tên nhiều thành phần. Đánh giá bằng tập dữ liệu phù hợp, không suy đoán đặc tính cá nhân hay loại nhóm nào “dễ trùng hơn” mà không có bằng chứng.

### 13.3. Một cảnh báo có thể hành động

~~~text
DATA_QUALITY / ENTITY_MATCHING
batch=match-20261210-v1
pair_scoring_policy=weighted-demo-v1
candidate_count=15
in_scope_count=14
auto_link_candidates=4
review_queue=5
insufficient_evidence=2
hard_conflicts=1
out_of_scope=1
labeled_auto_precision_pct=75.00
validation_labeled_auto_pairs=4
gate=BLOCK_AUTO_MERGE
reason=PRECISION_BELOW_REQUIRED_THRESHOLD
next_action=review_false_positive_and_recalibrate
~~~

**Đây là dữ liệu fixture**, không phải chỉ số chất lượng của một hệ thống đang chạy thật. Với dữ liệu nhạy cảm, log và metric nên dùng `source`, `tenant`, `policy_version`, counts và nhóm lỗi; không đưa tên, số điện thoại, địa chỉ hoặc ngày sinh thô lên metric labels.

## 14. Vòng xử lý lỗi, replay và thay đổi policy

Khi phát hiện P10 là false positive hoặc nhiều cặp bị gộp nhầm:

1. **Đóng băng publish hoặc tắt auto-merge** cho phạm vi bị ảnh hưởng nếu rủi ro cao.
2. **Giữ bằng chứng:** raw IDs (phân quyền), feature values/version, score, reason, hard constraints, reviewer result, thời điểm và identity mapping đã phát.
3. **Phân tích nguyên nhân:** số điện thoại dùng chung, email copy, địa chỉ chung, lỗi normalize, blocking bias, trọng số tương quan hoặc label sai.
4. **Cập nhật dữ liệu/feature hoặc policy:** chỉ khi có bằng chứng và owner phê duyệt; không sửa ngưỡng tùy tiện để chạy qua gate.
5. **Đánh giá độc lập lại:** tính precision/recall/coverage theo tập validation có cohort phù hợp; đối chiếu score distributions.
6. **Nếu đã merge sai:** thực hiện **unmerge/reversal** có version và audit; kiểm tra quyền truy cập, case hỗ trợ, consent và báo cáo downstream.
7. **Replay idempotent:** mỗi cặp/event/decision không được nhân bản khi reprocessing; giữ original record IDs.
8. **Postcheck:** không có must-not-link trong cluster, không mất/nhân fact, các quyết định cũ được truy vết.
9. **Giám sát sau rollout:** metric theo source/tenant/cohort, chênh lệch số identity và review backlog.
10. **Thông báo consumer nếu cần:** chỉ rõ thời điểm có thể tin dùng identity graph/snapshot mới, tác động những báo cáo trước đó.

**Không tự động “undo” bằng cách xóa một cạnh trong graph nếu cluster đã phát tới nhiều hệ thống.** Các consumer có thể đã sao chép canonical ID, phân quyền hoặc tổng hợp giao dịch theo kết quả cũ; cần kế hoạch bù trừ/reconciliation.

## 15. Thực hành nâng cao và câu hỏi tư duy

Dùng bảng `match_pairs`, view `match_evaluations` và `reviewed_pair_labels`:

1. **Phân biệt công đoạn:** candidate generation, feature extraction, scoring, decision và merge khác nhau thế nào? Vì sao một điểm cao chưa đủ cho merge?
2. **Tự tính score:** tính P02: tên 0,9, điện thoại khớp, địa chỉ khớp, email khác, ngày sinh khớp. Giải thích kết quả `0,825`.
3. **Coverage:** tính P04 và P05. Vì sao P05 không được gán NO_MATCH chỉ vì điểm thấp?
4. **Phủ quyết:** P03 có score 0,85. Vì sao kết luận là HARD_CONFLICT, không phải AUTO_LINK_CANDIDATE?
5. **Namespace:** P09 có score 1,00. Vì sao vẫn OUT_OF_SCOPE? Điều gì cần có để cho phép một chính sách cross-tenant đặc biệt?
6. **False positive:** P10 có score 0,90 nhưng nhãn khác người. Những tín hiệu tương quan hoặc yếu tố nghiệp vụ nào có thể tạo ra tình huống như vậy?
7. **Missing vs false:** nếu `phone_equal=NULL` được thay thành `false`, score đổi hay không? Coverage thay đổi như thế nào, và vì sao đây là thay đổi ý nghĩa?
8. **Đếm trạng thái:** chạy profile và xác nhận **4 AUTO_LINK_CANDIDATE**, **5 REVIEW**, **2 NO_MATCH**, **2 INSUFFICIENT_EVIDENCE**, **1 HARD_CONFLICT**, **1 OUT_OF_SCOPE**.
9. **Precision:** chạy truy vấn đánh giá và tính precision tự động. Tại sao 3/4 = 75% chưa đủ an toàn cho một hệ thống có rủi ro gộp nhầm cao?
10. **Recall:** phân biệt 3/7 trên tập có nhãn với candidate recall của toàn hệ thống. Cần lấy nhãn ở đâu để đo các cặp bị blocking bỏ qua?
11. **Thay ngưỡng:** nếu tăng auto threshold từ 0,85 lên 0,95, những cặp nào còn là auto candidate theo fixture? Review backlog thay đổi ra sao?
12. **Review sampling:** thiết kế cách chọn cặp để gán nhãn nhằm tránh bias chỉ lấy các cặp điểm cao.
13. **Java:** chạy `MultiSignalEntityMatcher` với P01/P03/P05/P10. Thêm test `nameSimilarity=1.2`, `nameSimilarity=NULL` và `sameScope=false`.
14. **Tương quan:** một hộ gia đình có cùng phone, address và email liên hệ. Vì sao việc cộng toàn bộ trọng số có thể làm quá cao score?
15. **Cluster:** A–B và B–C đều điểm cao nhưng A–C có must-not-link. Thiết kế rule ngăn merge cả ba.
16. **Temporal:** một số điện thoại được cấp lại cho người khác sau thời điểm giao dịch. Vì sao cần `verified_at` và ownership timeline khi so sánh?
17. **Quản trị dữ liệu cá nhân:** đề xuất log/review UI hiển thị đủ bằng chứng mà không phát tán PII rộng rãi.
18. **Quality gate:** mô tả preflight, review, post-merge reconciliation và rollback khi nâng cấp model hoặc trọng số.

### Đáp án kiểm tra nhanh

- Công thức: \(S=0,25n+0,30p+0,15a+0,15e+0,15d\), coverage là tổng **trọng số tín hiệu đã quan sát**; `false` tăng coverage nhưng không tăng score.
- **P02 = 0,825 / coverage 1,00 → REVIEW**; **P04 = 0,650 / 0,70 → REVIEW**; **P05 = 0,250 / 0,25 → INSUFFICIENT_EVIDENCE**.
- **P03 = 0,850 / 1,00 → HARD_CONFLICT** vì phủ quyết được kiểm tra trước ngưỡng.
- **P09 = 1,000 / 1,00 → OUT_OF_SCOPE**, dù các tín hiệu giống hoàn toàn.
- Bộ mẫu có **15 cặp**, **14 trong scope**, phân loại **4 auto, 5 review, 2 no-match, 2 insufficient, 1 hard conflict, 1 out of scope**.
- Trong **12 cặp được gán nhãn độc lập**, có **7 true matches, 5 non-matches**; auto-link có **3 true positives/4 đề xuất = 75% precision**, và **3/7 ≈ 42,86% recall trên true matches đã gán nhãn trong candidate set**.
- **P10 là false positive** dù score 0,90. Score weighted heuristic **không phải xác suất**, nên phải có nhãn, ngưỡng được hiệu chỉnh và gate an toàn trước khi gộp identity thật.
- `AUTO_LINK_CANDIDATE` chỉ là đề xuất; `MERGE_EXECUTED` cần bằng chứng/phê duyệt, kiểm tra graph và hậu kiểm downstream.

## Ghi nhớ

**Kết hợp nhiều tín hiệu thành điểm đối sánh phải song hành với độ phủ bằng chứng, điều kiện phủ quyết và chính sách ra quyết định theo rủi ro.** Một tên giống, số điện thoại giống hoặc điểm số cao **không đủ chứng minh hai bản ghi cùng thực thể**. Hãy đo riêng **score, coverage, hard conflicts, precision, recall, review backlog và candidate recall**; lưu nguồn, snapshot và phiên bản luật; không làm mất trạng thái **chưa đủ bằng chứng**. Kết hợp PostgreSQL, Java 17, kiểm chứng độc lập, quality gate và quản trị identity graph để giảm gộp nhầm, bỏ sót liên kết và sai lệch dữ liệu downstream.
