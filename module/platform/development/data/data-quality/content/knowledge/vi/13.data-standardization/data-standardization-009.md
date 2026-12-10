# Chuẩn hóa địa chỉ, số điện thoại và định danh theo ngữ cảnh

## Mục tiêu bài học

Trong module **DATA_QUALITY**, dữ liệu đến từ CRM, hệ thống đơn hàng, đối tác và ứng dụng di động thường dùng những cách biểu diễn khác nhau cho **cùng một giá trị**: `TP.HCM` và `Thành phố Hồ Chí Minh`, số điện thoại `0912345678` và `+84 912 345 678`, hoặc mã khách hàng `abc-009` và `ABC-009`. Chuẩn hóa giúp các hệ thống **so sánh, liên kết và báo cáo nhất quán**, nhưng thực hiện thiếu ngữ cảnh lại có thể phá hỏng dữ liệu: xóa số 0 đầu mã, gộp nhầm khách hàng, đổi mã địa giới theo danh mục sai thời điểm, hoặc biến số điện thoại quốc tế thành số Việt Nam.

Bài thuộc chương **Chuẩn hóa dữ liệu**, chủ đề **“Chuẩn hóa địa chỉ, số điện thoại và định danh theo ngữ cảnh”**. Trọng tâm là xác định quy tắc theo **quốc gia, hệ thống nguồn, tenant, loại dữ liệu, thời gian hiệu lực và hợp đồng nghiệp vụ**, thay vì áp dụng một hàm `TRIM` hoặc một biểu thức chính quy duy nhất cho mọi nơi.

Sau bài học, người học có thể:

1. Phân biệt **chuẩn hóa biểu diễn**, **kiểm tra tính hợp lệ**, **xác minh với nguồn có thẩm quyền** và **giải quyết danh tính (entity resolution)**.
2. Thiết kế chuẩn hóa địa chỉ theo **thành phần, cấp hành chính, quốc gia và phiên bản danh mục**, không tự suy địa chỉ từ một chuỗi mơ hồ.
3. Chuẩn hóa điện thoại về biểu diễn quốc tế khi **có đủ ngữ cảnh quốc gia**, đồng thời giữ extension và cảnh báo số không thể phân tích.
4. Chuẩn hóa định danh theo **namespace và quy tắc nguồn**, giữ số 0 đầu và tránh dùng số điện thoại/email làm identity vĩnh viễn.
5. Viết **PostgreSQL** và **Java 17+** để profiling, gắn mã lỗi, áp dụng quality gate và ghi lineage.
6. Đo tỷ lệ chuẩn hóa thành công, phần cần xác minh và tác động xuống pipeline theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## 1. Chuẩn hóa theo ngữ cảnh là gì?

**Chuẩn hóa (standardization)** là quá trình chuyển một biểu diễn nguồn sang dạng chuẩn **được hợp đồng dữ liệu định nghĩa**, sao cho còn truy vết được giá trị và cách chuyển đổi. Không nên nhầm với việc “làm sạch cho đẹp mắt” hay khẳng định dữ liệu đúng ngoài đời.

| Giá trị gốc | Ngữ cảnh | Chuẩn hóa an toàn | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| `TP.HCM` | Danh mục địa danh Việt Nam đã phê duyệt | Mã thành phố `HCM` trong catalog minh họa | Chưa chứng minh địa chỉ nhà thực tế có tồn tại. |
| `P. Mẫu 1` | Thành phố HCM, catalog demo | Mã phường giả định `HCM-W01` | Không suy ra phường tương ứng tại thời điểm khác nếu catalog thay đổi. |
| `0912345678` | Điện thoại di động dạng quốc gia, `country=VN` | `+84912345678` theo quy tắc cú pháp minh họa | Chưa xác nhận số được cấp, đang hoạt động hay thuộc người đó. |
| `+84 912 345 678` | `country=VN` | `+84912345678` | Không suy ra chủ sở hữu từ cùng số. |
| `000123` | `source=CRM, tenant=A`, ID dài 6 chữ số | Giữ nguyên `000123` | Không được ép thành số `123`. |
| `abc-009` | `source=PARTNER`, ID không phân biệt chữ hoa/thường theo contract | `ABC-009` | Chưa chứng minh đối tác cấp ID hợp lệ hoặc ID chưa trùng. |
| `C100` | `tenant=A` và `tenant=B` | Hai khóa **khác namespace** | Không gộp khách chỉ vì chuỗi mã giống nhau. |

### 1.1. Bốn việc cần phân tách

1. **Normalization/standardization:** chuyển cách biểu diễn, ví dụ xóa khoảng trắng định dạng số điện thoại và thêm mã quốc gia khi đủ căn cứ.
2. **Validity:** kiểm tra kết quả đáp ứng **pattern, catalog, miền dữ liệu và chính sách** hay chưa.
3. **Accuracy/verification:** xác nhận số điện thoại, địa chỉ hoặc ID **đúng với nguồn có thẩm quyền**, không chỉ đúng định dạng.
4. **Entity resolution:** xác định hai bản ghi có thuộc **cùng thực thể** hay không dựa trên bằng chứng; không thể chỉ dựa vào chuỗi chuẩn hóa giống nhau.

Một bản ghi có `phone_e164=+84912345678` không đồng nghĩa người dùng sở hữu số này. Một địa chỉ được chuẩn hóa đến mã phường cũng không đồng nghĩa đơn hàng giao được.

### 1.2. Hợp đồng chuẩn hóa tối thiểu

| Metadata | Câu hỏi |
| --- | --- |
| `source_system` | Nguồn nào gửi dữ liệu? Dùng schema/version nào? |
| `tenant_id / namespace` | Mã có duy nhất theo tenant, quốc gia hay hệ thống không? |
| `country_context` | Số điện thoại/địa chỉ thuộc quốc gia nào, từ nguồn nào có thông tin đó? |
| `field_semantics` | Đây là số di động, tổng đài, số phụ, số khách hàng hay mã giao dịch? |
| `catalog_version` | Danh mục địa giới, alias và danh sách tiền tố áp dụng phiên bản nào? |
| `effective_at / observed_at` | Địa chỉ hoặc mã có hiệu lực ở giai đoạn nào? |
| `normalization_policy_version` | Dùng quy tắc chuyển đổi nào để có thể replay? |
| `confidence / verification_state` | Có bằng chứng xác nhận, chỉ parse được, hay cần rà soát? |
| `raw_value` | Có giữ nguyên đầu vào, kể cả khác biệt dấu, hoa/thường và khoảng trắng không? |

Nguyên tắc **bảo toàn và tái lập**: giữ **raw**, giá trị chuẩn hóa và **rule/catalog version**; không ghi đè dữ liệu nguồn đến mức không còn biết tại sao kết quả thay đổi.

## 2. Vì sao không có một quy tắc chuẩn hóa chung?

Cùng một biểu diễn có thể có những nghĩa khác nhau theo ngữ cảnh:

- `00123` là ID văn bản có **năm ký tự**; ép sang kiểu số nguyên `123` làm mất số 0 đầu. Nhưng một trường `quantity=00123` lại có thể mang nghĩa số 123.
- `1.234` có thể là cách viết số một nghìn hai trăm ba mươi bốn hoặc số thập phân 1,234 tùy locale/contract; không tự chuẩn hóa nếu chưa biết định dạng.
- `(02) 1234 5678` có thể là số điện thoại theo kế hoạch đánh số khác nhau; chỉ xóa dấu câu chưa đủ xác định quốc gia hoặc loại số.
- `P. Mẫu 1` không thể tìm mã phường chỉ từ tên, vì cùng tên rút gọn có thể xuất hiện dưới nhiều thành phố hoặc nhiều giai đoạn tổ chức hành chính.
- `ABC-009` và `abc-009` chỉ là cùng mã nếu **nguồn xác nhận identifier case-insensitive**. Với hệ thống khác, chữ hoa/thường có thể phân biệt hai ID.
- `0`, `N/A` và chuỗi rỗng có thể là placeholder của một nguồn, nhưng không tự là placeholder ở mọi nguồn.

Vì vậy, nên thiết kế API chuẩn hóa nhận ít nhất **`value + semantic_type + source + namespace + locale/country + as_of + policy_version`** khi trường tương ứng cần các thông tin đó.

Một thứ tự an toàn:

~~~mermaid
flowchart TD
    A["Raw value + source/tenant/country + observed_at"] --> B["Xác định field semantics & contract version"]
    B --> C["Kiểm tra required context & raw completeness"]
    C --> D["Chuẩn hóa kỹ thuật tối thiểu: trim, Unicode, khoảng trắng"]
    D --> E["Tra catalog/parse theo loại dữ liệu"]
    E --> F{"Có đúng một cách diễn giải hợp lệ?"}
    F -->|Có| G["Canonical candidate + rule/version + lineage"]
    F -->|Thiếu/mơ hồ| H["HOLD / REVIEW / không tự đoán"]
    F -->|Vi phạm rõ| I["BLOCK / quarantine"]
    G --> J["Verification độc lập nếu consumer yêu cầu"]
    J --> K{"Quality gate"}
    K -->|PASS| L["Publish"]
    K -->|HOLD/BLOCK| H
~~~

**Chuẩn hóa có thể hoàn tất nhưng verification vẫn `UNKNOWN`**; hai trạng thái phải được lưu riêng.

## 3. Chuẩn hóa địa chỉ: phân rã thành phần và phiên bản hành chính

### 3.1. Địa chỉ là dữ liệu có cấu trúc

Một địa chỉ thường có:

| Thành phần | Ví dụ minh họa | Lưu ý |
| --- | --- | --- |
| `country_code` | `VN` | Không suy ra chỉ từ ngôn ngữ chuỗi. |
| `administrative_area` | Mã tỉnh/thành phố của catalog | Mã phải gắn với phiên bản/hiệu lực. |
| `subdivision_code` | Mã phường/xã theo catalog | Cần phạm vi cha; không JOIN chỉ bằng tên. |
| `street_line` | `12 Đường Hoa Mai` | Giữ số nhà, hẻm/ngõ, tầng, căn hộ; không tự tách sai. |
| `building/unit` | `Tầng 3, Căn 03` | Thường quan trọng khi giao hàng. |
| `postal_code` | Chỉ khi nguồn cung cấp/hợp đồng yêu cầu | Không tự bịa mã bưu chính. |
| `address_type` | Giao hàng, liên hệ, pháp lý | Các loại địa chỉ có thể dùng cùng cấu trúc nhưng quy tắc khác. |
| `valid_from / valid_to` | Khoảng thời gian địa chỉ được áp dụng | Địa chỉ người dùng có thể đổi theo thời gian. |

Một chuỗi `"12 Đường Hoa Mai, P. Mẫu 1, TP.HCM"` có thể tách được phần nào theo quy tắc, nhưng việc xác định **mã phường và đường phố thực** cần dữ liệu tham chiếu. Với dữ liệu tự do, lưu `parsed_components`, `parse_confidence` và `review_reason` thay vì tự khẳng định kết quả chính xác.

### 3.2. Không gộp mọi biến thể tên thành cùng một địa chỉ

- **Alias được phê duyệt:** `TP.HCM` và `TP HCM` có thể ánh xạ đến cùng mã thành phố trong catalog.
- **Tên cùng chữ ở hai vùng:** một `Phường Mẫu 1` tại HCM và một tại Hà Nội trong fixture là **hai mã khác nhau**.
- **Tên cũ/mới:** địa giới có thể được điều chỉnh; cần mapping theo **catalog version và valid interval**, không chỉ thay chuỗi tất cả bản ghi lịch sử.
- **Thiếu cấp hành chính:** địa chỉ có thành phố nhưng thiếu phường/xã không nhất thiết sai ở mọi mục đích; consumer giao hàng có thể bắt buộc, phân tích tổng hợp theo thành phố có thể cho phép.
- **Dấu tiếng Việt:** Unicode NFC có thể giúp biểu diễn nhất quán, nhưng **bỏ dấu** có thể gộp nhầm tên khác nhau; chỉ áp dụng alias đã kiểm chứng.

> Các nhãn **“Phường Mẫu 1”**, **“Phường Mẫu 2”** và mã `HCM-W01`, `HAN-W01` trong ví dụ dưới đây hoàn toàn **giả định**, không khẳng định đây là đơn vị hành chính đang tồn tại. Khi triển khai thực, sử dụng danh mục chính thức phù hợp thời điểm và phạm vi.

### 3.3. Chuẩn hóa không phải geocoding

| Bước | Kết luận được phép |
| --- | --- |
| Parse địa chỉ | Có thể nhận diện các thành phần theo cú pháp. |
| Tra alias có version | Thành phần tương ứng **một mã catalog** tại thời điểm quy định. |
| Geocode từ dịch vụ phù hợp | Có tọa độ/điểm ứng viên với độ tin cậy và nguồn. |
| Kiểm chứng giao hàng | Địa chỉ **có thể giao tới** theo dịch vụ và thời điểm cụ thể. |

Không dùng một tọa độ geocoding độ tin cậy thấp làm bằng chứng địa chỉ chính xác tuyệt đối. Dịch vụ địa chỉ cũng có thể thay đổi cách mã hóa sau lần cập nhật; nên lưu `geocoder_version` và `match_confidence` nếu sử dụng.

## 4. Chuẩn hóa số điện thoại đúng ngữ cảnh quốc gia

### 4.1. Cách biểu diễn quốc gia và quốc tế

Trong ví dụ học tập, hợp đồng quy định số liên hệ Việt Nam dạng di động:

- Mẫu quốc gia **`0` + 9 chữ số**, ví dụ `0912345678`.
- Mẫu quốc tế **`+84` + 9 chữ số**, ví dụ `+84912345678`.
- Khi biết `country_context=VN`, có thể chuyển `0912345678` thành `+84912345678` bằng cách bỏ số `0` đầu và thêm `+84`.
- Chuỗi `+84 912 345 678` có thể bỏ khoảng trắng định dạng thành `+84912345678`.

Đây là **mẫu cú pháp đơn giản hóa của bài thực hành**, **không phải bộ luật kiểm tra toàn bộ kế hoạch đánh số**. Số đạt mẫu không tự được xác nhận là số di động đã cấp hoặc còn hoạt động. Trong sản xuất, nên dùng thư viện xử lý số điện thoại quốc tế có dữ liệu kế hoạch đánh số được duy trì, cùng contract quốc gia/loại số.

| Giá trị nguồn | Context | Kết quả ví dụ | Tình trạng |
| --- | --- | --- | --- |
| `0912345678` | `VN` | `+84912345678` | Parse được theo pattern minh họa. |
| `+84 912 345 678` | `VN` | `+84912345678` | Cùng biểu diễn chuẩn với dòng trên. |
| `12345` | `VN` | Không có | Pattern không đáp ứng contract. |
| `+1 415 555 2671` | `VN`, nguồn chỉ chấp nhận số VN | Không tự đổi | Khác quốc gia so với contract; cần xử lý theo chính sách. |
| `912345678` | `VN` | Không tự thêm số 0 | Có thể thiếu tiền tố hoặc thuộc cách biểu diễn khác. |
| `0912345678 x123` | `VN` | Không xóa `x123` rồi coi là số chính xác | Extension phải được tách và xử lý riêng theo contract. |
| `00 84 912 345 678` | Không có quy tắc tiền tố quốc tế cho nguồn | Không tự coi là `+84...` | Phải xác nhận cách quay số và quốc gia nguồn. |

### 4.2. E.164 và các giới hạn ngữ nghĩa

**E.164** là chuẩn biểu diễn số điện thoại quốc tế với mã quốc gia và số quốc gia; chuỗi xuất ra thường ở dạng `+<country-code><national-number>` (dấu cộng là quy ước trình bày phổ biến). Cách lưu **canonical_phone** có thể dùng định dạng đó, nhưng:

- Extension/tổng đài nhánh **không nằm trong số E.164 chính**, phải lưu ở trường riêng.
- Quốc gia **không thể suy từ ngôn ngữ của tên khách**; người dùng Việt Nam có thể dùng số nước ngoài.
- Số có thể được tái cấp cho thuê bao khác, nên **không dùng phone làm khóa định danh vĩnh viễn**.
- Dùng cùng một số cho nhiều tài khoản có thể hợp lệ với gia đình/tổng đài; cần policy uniqueness riêng.
- **SMS OTP thành công** có thể là bằng chứng kiểm soát số tại một thời điểm, nhưng không chứng minh danh tính pháp lý hay quyền sử dụng mãi mãi.

Không ghi số điện thoại nguyên văn vào metric labels hoặc log truy cập rộng rãi. Nên phân quyền và áp dụng thời hạn lưu trữ thích hợp.

## 5. Chuẩn hóa định danh: namespace, zero-padding và phiên bản

### 5.1. Định danh là chuỗi theo contract, không phải số đo

Ví dụ hệ thống `CRM` quy định mỗi mã khách là **đúng 6 chữ số**, giữ cả số 0 đầu; hệ thống `PARTNER` quy định **3 chữ cái + dấu gạch + 3 chữ số**, không phân biệt chữ hoa/thường. Trong ví dụ:

| Nguồn | Giá trị | Kết luận |
| --- | --- | --- |
| CRM | `000123` | Hợp lệ ở mức pattern. |
| CRM | `123` | **Không tự thêm `000`**; cần biết ID có thực sự là 000123 không. |
| CRM | `00123` | Khác `000123` và sai độ dài nếu contract yêu cầu 6 chữ số. |
| PARTNER | `abx-009` | Có thể chuẩn hóa thành `ABX-009` theo quy tắc nguồn. |
| PARTNER | `AB-009` | Không đạt pattern của nguồn minh họa. |
| CRM tenant A | `000123` | Không mặc nhiên cùng khách với CRM tenant B `000123`. |

**Độ duy nhất của ID** phải xét `(source_system, tenant_id, canonical_id)` hoặc phạm vi được phê duyệt. Một `UNIQUE(canonical_id)` toàn kho có thể tạo xung đột giả giữa hai tenant.

### 5.2. Khi nào được xóa dấu câu hoặc đổi chữ hoa/thường?

- Chỉ `BTRIM`/`strip` khoảng trắng ngoài khi contract cho phép.
- Chỉ chuyển sang chữ hoa khi ID **không phân biệt hoa/thường**.
- Không xóa `-`, `/`, dấu chấm hoặc số 0 đầu nếu chúng có thể là thành phần định danh.
- Không thay placeholder `UNKNOWN`, `N/A`, `0` bằng NULL nếu chưa được chủ dữ liệu xác nhận.
- Với Unicode, chọn **NFC** làm chuẩn kỹ thuật khi cần, nhưng phải kiểm tra tác động của **NFKC** (compatibility folding), vì nó có thể thay đổi ký tự mang ý nghĩa định danh.
- Khi mã bị thu hồi/tái sử dụng, cần lịch sử `(key, valid_from, valid_to, identity_id)`; normalization **không giải quyết được bài toán owner theo thời gian**.

### 5.3. Chuẩn hóa mã không phải gộp thực thể

Hai dòng có cùng `canonical_id` trong cùng namespace cần được **kiểm tra uniqueness theo grain**. Nếu đây là hai sự kiện CDC khác phiên bản, có thể hoàn toàn hợp lệ. Nếu đây là hai bản ghi hiện hành của hai người khác nhau, có thể là lỗi nghiêm trọng. **Không tự `SELECT DISTINCT` rồi xóa một dòng** trước khi tìm bằng chứng.

Địa chỉ và số điện thoại đã chuẩn hóa có thể hỗ trợ tìm ứng viên trùng, nhưng **entity resolution** phải có nguồn và quy tắc riêng: trạng thái `POSSIBLE_MATCH` không được tự nâng thành `SAME_PERSON_VERIFIED`.

## 6. Thực hành PostgreSQL: chuẩn hóa 12 bản ghi liên hệ

Bài thực hành chạy bằng **PostgreSQL trong cùng một session**, sử dụng bảng tạm. Toàn bộ tên phường và mã phường là **giả định**; dữ liệu số điện thoại là ví dụ định dạng, không phải thông tin liên hệ cần gọi. Ta giả định:

- `country_context='VN'` là dữ liệu đáng tin do nguồn gửi.
- Thành phố/phường phải được tra qua **catalog demo** và đều bắt buộc cho luồng giao hàng.
- `CRM` và `PARTNER` có quy tắc customer ID **khác nhau**.
- Số điện thoại chỉ chấp nhận mẫu VN của bài thực hành; trường hợp quốc tế khác cần chính sách riêng.
- Canonicalization **không tự xác nhận** quyền sở hữu số, địa chỉ giao được hoặc ID đã đăng ký.

### 6.1. Dữ liệu gốc có nhiều biến thể

~~~sql
CREATE TEMP TABLE raw_contacts (
    row_id          bigint PRIMARY KEY,
    batch_id        text NOT NULL,
    source_system   text NOT NULL,
    tenant_id       text NOT NULL,
    country_context text,
    city_raw        text,
    ward_raw        text,
    address_line_raw text,
    phone_raw       text,
    customer_id_raw text,
    observed_at     timestamptz NOT NULL
);

INSERT INTO raw_contacts (
    row_id, batch_id, source_system, tenant_id,
    country_context, city_raw, ward_raw, address_line_raw,
    phone_raw, customer_id_raw, observed_at
) VALUES
    (1, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', ' 12 Đường Hoa   Mai ',
     '0912345678', '000123', '2026-12-09 08:00+00'),
    (2, 'b001', 'CRM', 'A', 'VN',
     'Tp HCM', 'Phường Mẫu 1', '12 Đường Hoa Mai',
     '+84 912 345 678', ' 000123 ', '2026-12-09 08:05+00'),
    (3, 'b001', 'CRM', 'B', 'VN',
     'Hà Nội', 'Phường Mẫu 1', '5 Phố Sen',
     '0987654321', '000123', '2026-12-09 08:10+00'),
    (4, 'b001', 'CRM', 'A', 'VN',
     'Hà Nội', 'P. Mẫu 1', '7 Phố Trúc',
     '0933445566', '000124', '2026-12-09 08:15+00'),
    (5, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 9', '8 Đường Lúa',
     '0901234567', '000125', '2026-12-09 08:20+00'),
    (6, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', NULL, '8 Đường Tre',
     '0901234568', '000126', '2026-12-09 08:25+00'),
    (7, 'b001', 'CRM', 'A', 'VN',
     'Thành phố không rõ', 'P. Mẫu 1', '10 Đường Cây',
     '0901234569', '000127', '2026-12-09 08:30+00'),
    (8, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '12345', '000128', '2026-12-09 08:35+00'),
    (9, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '0901234570', '123', '2026-12-09 08:40+00'),
    (10,'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '0901234571', NULL, '2026-12-09 08:45+00'),
    (11,'b001', 'PARTNER', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '14 Đường Nắng',
     '0901234572', 'abx-009', '2026-12-09 08:50+00'),
    (12,'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '15 Đường Mây',
     '+1 415 555 2671', '000129', '2026-12-09 08:55+00');
~~~

Dòng **1 và 2** mang cùng mã CRM/A `000123`, cùng số điện thoại và địa chỉ sau chuẩn hóa. Đây là **ứng viên trùng cần profiling**, không được tự suy có hai khách hay một khách; hai dòng có thể là hai lần cập nhật. Dòng **3** có cùng mã `000123` nhưng ở **tenant B**, nên không trùng namespace với hai dòng đầu.

### 6.2. Catalog alias có scope rõ ràng

Trong bài, dùng catalog **`demo-v1`**. Tên thành phố được ánh xạ sang mã nội bộ minh họa, còn tên phường giả định được phân giải **trong phạm vi thành phố**.

~~~sql
CREATE TEMP TABLE city_aliases (
    catalog_version text NOT NULL,
    country_code text NOT NULL,
    alias_token text NOT NULL,
    city_code text NOT NULL,
    city_display text NOT NULL,
    PRIMARY KEY (catalog_version, country_code, alias_token)
);

INSERT INTO city_aliases VALUES
    ('demo-v1','VN','tp.hcm','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','tp hcm','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','hồ chí minh','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','tp. hồ chí minh','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','hà nội','HAN','Thành phố Hà Nội'),
    ('demo-v1','VN','hn','HAN','Thành phố Hà Nội');

CREATE TEMP TABLE ward_aliases (
    catalog_version text NOT NULL,
    city_code text NOT NULL,
    alias_token text NOT NULL,
    ward_code text NOT NULL,
    ward_display text NOT NULL,
    PRIMARY KEY (catalog_version, city_code, alias_token)
);

INSERT INTO ward_aliases VALUES
    ('demo-v1','HCM','p. mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HCM','p mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HCM','phường mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','p. mẫu 1','HAN-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','phường mẫu 1','HAN-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','p. mẫu 2','HAN-W02','Phường Mẫu 2');
~~~

**Không** JOIN phường chỉ bằng tên `"Phường Mẫu 1"`: HCM và HAN cho **hai ward codes khác nhau**. Trong sản xuất, catalog cần lưu cả **valid_from/valid_to, phiên bản quyết định hành chính và lineage**. `demo-v1` là bản minh họa cố định, không phải danh mục địa giới có hiệu lực hiện tại.

### 6.3. Chuẩn hóa kỹ thuật, nhưng giữ nguyên raw

~~~sql
CREATE TEMP VIEW contact_tokens AS
SELECT
    r.*,
    NULLIF(
        LOWER(REGEXP_REPLACE(BTRIM(city_raw),
                            '[[:space:]]+', ' ', 'g')), ''
    ) AS city_token,
    NULLIF(
        LOWER(REGEXP_REPLACE(BTRIM(ward_raw),
                            '[[:space:]]+', ' ', 'g')), ''
    ) AS ward_token,
    NULLIF(
        REGEXP_REPLACE(BTRIM(address_line_raw),
                       '[[:space:]]+', ' ', 'g'), ''
    ) AS address_line_clean,
    NULLIF(
        REGEXP_REPLACE(BTRIM(phone_raw), '[ ().-]', '', 'g'), ''
    ) AS phone_token,
    NULLIF(UPPER(BTRIM(customer_id_raw)), '') AS id_token
FROM raw_contacts r;
~~~

Các bước trên chỉ thay **khoảng trắng/hoa-thường theo chính sách ví dụ**; giá trị nguồn vẫn ở các cột `*_raw`. PostgreSQL `LOWER` xử lý chữ thường theo cấu hình môi trường/collation; khi cần bảo đảm Unicode theo chuẩn nhất quán giữa nhiều hệ thống, nên chuẩn hóa NFC ở boundary và có test liên nền tảng. **Không tự bỏ dấu tiếng Việt** và không “sửa” địa chỉ bằng cách thay các từ gần giống nhau không có trong catalog.

### 6.4. Tra mã thành phố và phường theo ngữ cảnh

~~~sql
CREATE TEMP VIEW contact_candidates AS
SELECT
    t.*,
    c.city_code,
    c.city_display,
    w.ward_code,
    w.ward_display,
    CASE
        WHEN t.country_context = 'VN'
         AND t.phone_token ~ '^0[0-9]{9}$'
            THEN '+84' || SUBSTRING(t.phone_token FROM 2)
        WHEN t.country_context = 'VN'
         AND t.phone_token ~ '^[+]84[0-9]{9}$'
            THEN t.phone_token
        ELSE NULL
    END AS phone_e164_candidate
FROM contact_tokens t
LEFT JOIN city_aliases c
  ON c.catalog_version = 'demo-v1'
 AND c.country_code = t.country_context
 AND c.alias_token = t.city_token
LEFT JOIN ward_aliases w
  ON w.catalog_version = 'demo-v1'
 AND w.city_code = c.city_code
 AND w.alias_token = t.ward_token;
~~~

Với dữ liệu demo, dòng 1 và 2 cùng trả `phone_e164_candidate=+84912345678` và cùng cặp mã `(HCM, HCM-W01)`. Dòng 3 và 4 trả ward code `HAN-W01` dù ward text tương tự HCM.

Không coi kết quả phone parse được là `phone_verified=true`. Cột tên `phone_e164_candidate` cố ý nói rõ đây là **giá trị chuẩn hóa đề xuất theo pattern**, chưa có kiểm chứng thuê bao.

### 6.5. Gắn trạng thái riêng cho từng trường

~~~sql
CREATE TEMP VIEW contact_field_status AS
SELECT
    c.*,
    CASE
        WHEN c.country_context IS NULL
            THEN 'MISSING_COUNTRY_CONTEXT'
        WHEN c.country_context <> 'VN'
            THEN 'UNSUPPORTED_COUNTRY_CONTEXT'
        WHEN c.city_token IS NULL
            THEN 'MISSING_CITY'
        WHEN c.city_code IS NULL
            THEN 'UNRESOLVED_CITY'
        ELSE 'RESOLVED'
    END AS city_status,
    CASE
        WHEN c.ward_token IS NULL
            THEN 'MISSING_WARD'
        WHEN c.city_code IS NULL
            THEN 'PARENT_CITY_UNRESOLVED'
        WHEN c.ward_code IS NULL
            THEN 'UNRESOLVED_WARD'
        ELSE 'RESOLVED'
    END AS ward_status,
    CASE
        WHEN c.phone_token IS NULL
            THEN 'MISSING_PHONE'
        WHEN c.country_context IS NULL
            THEN 'MISSING_COUNTRY_CONTEXT'
        WHEN c.country_context <> 'VN'
            THEN 'UNSUPPORTED_COUNTRY_CONTEXT'
        WHEN c.phone_e164_candidate IS NOT NULL
            THEN 'PARSED'
        WHEN c.phone_token ~ '^[+][0-9]+$'
            THEN 'PHONE_COUNTRY_MISMATCH'
        ELSE 'INVALID_PHONE_PATTERN'
    END AS phone_status,
    CASE
        WHEN c.id_token IS NULL
            THEN 'MISSING_IDENTIFIER'
        WHEN c.source_system = 'CRM'
         AND c.id_token ~ '^[0-9]{6}$'
            THEN 'RESOLVED'
        WHEN c.source_system = 'PARTNER'
         AND c.id_token ~ '^[A-Z]{3}-[0-9]{3}$'
            THEN 'RESOLVED'
        WHEN c.source_system NOT IN ('CRM', 'PARTNER')
            THEN 'UNSUPPORTED_SOURCE'
        ELSE 'INVALID_IDENTIFIER_PATTERN'
    END AS id_status
FROM contact_candidates c;

CREATE TEMP VIEW contact_decisions AS
SELECT
    f.*,
    CASE
        WHEN id_status IN (
            'MISSING_IDENTIFIER', 'INVALID_IDENTIFIER_PATTERN'
        ) OR phone_status IN (
            'MISSING_PHONE',
            'INVALID_PHONE_PATTERN',
            'PHONE_COUNTRY_MISMATCH'
        ) THEN 'BLOCK'
        WHEN id_status <> 'RESOLVED'
          OR phone_status <> 'PARSED'
          OR city_status <> 'RESOLVED'
          OR ward_status <> 'RESOLVED'
            THEN 'HOLD'
        ELSE 'PASS'
    END AS row_gate
FROM contact_field_status f;
~~~

Bài học dùng policy minh họa:

- **BLOCK:** thiếu/sai ID bắt buộc, số điện thoại VN không đáp ứng pattern hoặc không phù hợp contract quốc gia.
- **HOLD:** city/ward chưa tìm được mã, hoặc ngữ cảnh cần để kết luận chưa đủ. Không tự chọn một thành phố/phường gần giống.
- **PASS:** các trường **đạt quy tắc chuẩn hóa minh họa**, không phải bằng chứng địa chỉ giao được hay số điện thoại đã xác minh.

Một hệ thống thực có thể đặt rule khác: ví dụ nếu chỉ phân tích theo thành phố, **thiếu ward có thể WARN**. Ngược lại, giao hàng có COD có thể yêu cầu xác minh địa chỉ và số điện thoại trước khi giao. **Severity phụ thuộc consumer**.

### 6.6. Kiểm chứng kết quả mẫu

~~~sql
SELECT
    row_id,
    source_system, tenant_id,
    city_code, ward_code,
    phone_e164_candidate,
    id_token AS canonical_customer_id,
    city_status, ward_status, phone_status, id_status,
    row_gate
FROM contact_decisions
ORDER BY row_id;

SELECT
    row_gate,
    COUNT(*) AS rows
FROM contact_decisions
GROUP BY row_gate
ORDER BY row_gate;
~~~

Kết quả tham chiếu:

| Row | Gate | Lý do/điểm cần chú ý |
| --- | --- | --- |
| 1 | PASS | `TP.HCM`, `P. Mẫu 1`, `0912345678`, `000123` chuẩn hóa được. |
| 2 | PASS | Cùng canonical city/ward/phone/ID với row 1; kiểm tra trùng riêng. |
| 3 | PASS | Tenant B dùng `000123` hợp lệ trong namespace khác; ward `HAN-W01`. |
| 4 | PASS | Tên phường giống ở HCM nhưng vì thành phố HAN nên ward code `HAN-W01`. |
| 5 | HOLD | `P. Mẫu 9` không có alias trong catalog demo. |
| 6 | HOLD | Thiếu ward bắt buộc theo policy giao hàng. |
| 7 | HOLD | Thành phố không có trong catalog; phường không được tự gán. |
| 8 | BLOCK | `12345` không đạt pattern số điện thoại VN minh họa. |
| 9 | BLOCK | CRM ID `123` thiếu độ dài; không tự pad thành `000123`. |
| 10 | BLOCK | Không có customer ID bắt buộc. |
| 11 | PASS | `abx-009` của PARTNER → `ABX-009` theo rule nguồn. |
| 12 | BLOCK | `+1...` không đáp ứng contract chỉ cho phép số VN; cần kiểm tra ngữ cảnh. |

Tổng cộng: **12 dòng**, **5 PASS**, **3 HOLD**, **4 BLOCK**. Chỉ có **5 dòng đạt kiểm tra chuẩn hóa trong fixture**, không được gọi là **“5 địa chỉ/số điện thoại chính xác”**. Những dòng HOLD vẫn còn dữ liệu raw để rà soát và có thể được xử lý lại khi cập nhật catalog.

### 6.7. Tách lỗi theo quy tắc, đừng cộng lượt lỗi thành số dòng

~~~sql
CREATE TEMP VIEW contact_rule_findings AS
SELECT row_id, batch_id, source_system, tenant_id,
       'CITY'::text AS field_group, city_status AS rule_result
FROM contact_decisions
WHERE city_status <> 'RESOLVED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'WARD', ward_status
FROM contact_decisions
WHERE ward_status <> 'RESOLVED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'PHONE', phone_status
FROM contact_decisions
WHERE phone_status <> 'PARSED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'IDENTIFIER', id_status
FROM contact_decisions
WHERE id_status <> 'RESOLVED';

SELECT
    field_group, rule_result, COUNT(*) AS finding_occurrences
FROM contact_rule_findings
GROUP BY field_group, rule_result
ORDER BY field_group, rule_result;

SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE row_gate = 'PASS') AS passed_rows,
    COUNT(*) FILTER (WHERE row_gate = 'HOLD') AS held_rows,
    COUNT(*) FILTER (WHERE row_gate = 'BLOCK') AS blocked_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE row_gate = 'PASS')
            / NULLIF(COUNT(*), 0), 2
    ) AS standardization_pass_pct
FROM contact_decisions;
~~~

Truy vấn thứ hai trả **`standardization_pass_pct = 5/12 ≈ 41,67%`**. Nếu một dòng sai cả city và ward, bảng findings chứa **hai lượt lỗi** nhưng chỉ có **một row_id** bị ảnh hưởng. Khi đo số bản ghi cần xử lý, dùng cờ `row_gate` hoặc `COUNT(DISTINCT row_id)`; không cộng số findings rồi gọi là số bản ghi sai.

### 6.8. Collision: phát hiện chuỗi chuẩn giống nhau nhưng không tự gộp

~~~sql
SELECT
    source_system,
    tenant_id,
    id_token AS canonical_customer_id,
    COUNT(*) AS observed_rows,
    COUNT(DISTINCT phone_e164_candidate) AS distinct_phones
FROM contact_decisions
WHERE row_gate = 'PASS'
GROUP BY source_system, tenant_id, id_token
HAVING COUNT(*) > 1
ORDER BY source_system, tenant_id, id_token;
~~~

Kết quả: nhóm **`CRM/A/000123` có 2 dòng** (row 1 và 2); `CRM/B/000123` là nhóm namespace khác. Nếu grain được xác định là “một hồ sơ khách hiện hành cho mỗi ID”, nhóm A có thể là **duplicate candidate**. Nếu grain là “một sự kiện thay đổi thông tin”, hai dòng có thể đều hợp lệ. Phải kiểm tra `event_id`, `source_version` và snapshot trước khi dedupe.

Đặc biệt, việc cùng `phone_e164_candidate` không chứng minh hai dòng cùng một người. Số điện thoại có thể được chia sẻ/tái cấp; địa chỉ cũng vậy.

## 7. Java 17+: chuẩn hóa theo country, catalog và namespace

Đoạn Java 17+ sau chỉ dùng **thư viện chuẩn**, đủ chạy độc lập. Nó minh họa áp dụng catalog giả định tương tự SQL và giữ **mã lý do**, không tự nâng một giá trị được parse thành dữ liệu đã xác minh.

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class ContextAwareStandardizer {
    enum Gate { PASS, HOLD, BLOCK }

    record RawContact(
        String source, String tenant, String country,
        String cityRaw, String wardRaw,
        String phoneRaw, String customerIdRaw
    ) {}

    record Result(
        Gate gate, String cityCode, String wardCode,
        String phoneCandidate, String canonicalCustomerId,
        List<String> reasons
    ) {}

    // Catalog giả định: alias được scoped theo thành phố.
    private static final Map<String, String> CITY = Map.of(
        "tp.hcm", "HCM",
        "tp hcm", "HCM",
        "hồ chí minh", "HCM",
        "hà nội", "HAN"
    );

    private static final Map<String, String> WARD = Map.of(
        "HCM|p. mẫu 1", "HCM-W01",
        "HCM|phường mẫu 1", "HCM-W01",
        "HAN|p. mẫu 1", "HAN-W01",
        "HAN|phường mẫu 1", "HAN-W01"
    );

    private static String token(String input) {
        if (input == null || input.isBlank()) return null;
        String value = Normalizer.normalize(input, Normalizer.Form.NFC)
            .strip().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
        return value.isBlank() ? null : value;
    }

    private static String phoneCandidate(String raw, String country) {
        if (raw == null || raw.isBlank()
                || !"VN".equals(country)) return null;
        String cleaned = raw.strip().replaceAll("[ ().-]", "");
        if (cleaned.matches("0[0-9]{9}")) {
            return "+84" + cleaned.substring(1);
        }
        if (cleaned.matches("[+]84[0-9]{9}")) {
            return cleaned;
        }
        return null;
    }

    static Result normalize(RawContact raw) {
        if (raw == null || raw.source() == null
                || raw.tenant() == null || raw.tenant().isBlank()) {
            return new Result(
                Gate.HOLD, null, null, null, null,
                List.of("MISSING_SOURCE_OR_NAMESPACE")
            );
        }

        List<String> reasons = new ArrayList<>();
        String city = null;
        String ward = null;
        String phone = null;
        String id = null;
        boolean block = false;
        boolean hold = false;

        if (!"VN".equals(raw.country())) {
            reasons.add("COUNTRY_CONTEXT_UNRESOLVED");
            hold = true;
        } else {
            city = CITY.get(token(raw.cityRaw()));
            if (city == null) {
                reasons.add("CITY_UNRESOLVED");
                hold = true;
            } else {
                String wardToken = token(raw.wardRaw());
                ward = wardToken == null ? null :
                    WARD.get(city + "|" + wardToken);
                if (ward == null) {
                    reasons.add("WARD_UNRESOLVED");
                    hold = true;
                }
            }

            phone = phoneCandidate(raw.phoneRaw(), raw.country());
            if (phone == null) {
                reasons.add("PHONE_NOT_ALLOWED_BY_VN_CONTRACT");
                block = true;
            }
        }

        String rawId = raw.customerIdRaw();
        if (rawId == null || rawId.isBlank()) {
            reasons.add("MISSING_CUSTOMER_IDENTIFIER");
            block = true;
        } else if ("CRM".equals(raw.source())) {
            String candidate = rawId.strip();
            if (candidate.matches("[0-9]{6}")) {
                id = candidate; // giữ số 0 đầu
            } else {
                reasons.add("INVALID_CRM_IDENTIFIER");
                block = true;
            }
        } else if ("PARTNER".equals(raw.source())) {
            String candidate = rawId.strip().toUpperCase(Locale.ROOT);
            if (candidate.matches("[A-Z]{3}-[0-9]{3}")) {
                id = candidate;
            } else {
                reasons.add("INVALID_PARTNER_IDENTIFIER");
                block = true;
            }
        } else {
            reasons.add("UNKNOWN_IDENTIFIER_NAMESPACE");
            hold = true;
        }

        Gate decision = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        if (reasons.isEmpty()) reasons.add("SYNTAX_AND_CATALOG_RESOLVED");
        return new Result(
            decision, city, ward, phone, id, List.copyOf(reasons)
        );
    }

    public static void main(String[] args) {
        RawContact good = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 1",
            "0912345678", "000123"
        );
        RawContact badId = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 1",
            "0901234570", "123"
        );
        RawContact unknownWard = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 9",
            "0901234567", "000125"
        );

        System.out.println(normalize(good));
        // PASS / HCM / HCM-W01 / +84912345678 / 000123
        System.out.println(normalize(badId).gate());       // BLOCK
        System.out.println(normalize(unknownWard).gate()); // HOLD
    }
}
~~~

Java dùng `Normalizer.Form.NFC` để giảm khác biệt biểu diễn Unicode, nhưng **không bỏ dấu**; catalog cần ghi alias và version để có hành vi lặp lại được. Mẫu `phoneCandidate` chỉ thể hiện tập con số VN theo giả định bài học, không thay thế thư viện số điện thoại có metadata được cập nhật.

**Giới hạn của demo:** Java dùng map catalog cố định, chưa kiểm tra ngày hiệu lực, không tra dịch vụ xác minh điện thoại, không kết nối identity registry và không hỗ trợ địa chỉ quốc tế. Trong hệ thống thật phải có `catalog_version`, `observed_at` và kiểm tra danh sách rules đã chạy để tránh cấp PASS khi thiếu bằng chứng.

## 8. Chuẩn hóa theo thời gian: danh mục có thể thay đổi

Cùng một tên địa giới có thể tương ứng các mã khác nhau sau khi cơ cấu tổ chức hành chính thay đổi. Một số khách cũng có thể chuyển địa chỉ hoặc số điện thoại qua thời gian. Vì vậy cần phân biệt:

- **Source event time:** thời điểm địa chỉ/định danh được ghi nhận theo nghiệp vụ.
- **Reference valid time:** khoảng hiệu lực của alias/cấp hành chính.
- **Ingestion time:** thời điểm pipeline nhận bản ghi, có thể đến rất muộn.
- **Evaluation as-of:** thời điểm pipeline đánh giá quy tắc.
- **Catalog version:** snapshot quy tắc sử dụng để tái lập kết quả.

Một catalog có hiệu lực theo thời gian có thể dùng cấu trúc:

~~~sql
-- Mẫu thiết kế; không cần chạy để hoàn thành fixture.
CREATE TEMP TABLE address_alias_history (
    country_code text NOT NULL,
    parent_area_code text NOT NULL,
    alias_token text NOT NULL,
    canonical_area_code text NOT NULL,
    catalog_version text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- Khi đối chiếu cần đồng thời:
-- a.country_code = r.country_context
-- a.parent_area_code = r.parent_area_code
-- a.alias_token = r.alias_token
-- r.observed_at >= a.valid_from
-- (a.valid_to IS NULL OR r.observed_at < a.valid_to)
-- Và xác minh chỉ khớp đúng 1 assignment có hiệu lực.
~~~

Nếu tên cũ được tái sử dụng hoặc một alias được áp dụng cho hai khu vực trong cùng khoảng hiệu lực, phải đánh dấu **AMBIGUOUS_MAPPING**. Không chọn `MIN(canonical_area_code)` hoặc bản có `ingested_at` mới nhất rồi tự tuyên bố chính xác.

Để tránh thay đổi lịch sử báo cáo âm thầm khi catalog update:

1. Lưu `raw_components` và `catalog_version` được dùng ban đầu.
2. Khi có catalog mới, **tạo evaluation/snapshot mới**, không ghi đè kết quả cũ mà không có audit.
3. Đối soát số bản ghi đổi mã, địa chỉ không resolve được, tổng hợp theo vùng trước–sau.
4. Nếu nguồn cung cấp địa chỉ thay đổi hồi tố, cần xử lý timeline/linage theo policy.
5. Cập nhật downstream với version và thời điểm chuyển đổi, đặc biệt với báo cáo khu vực.

## 9. Thiết kế data contract và quality gate

### 9.1. Các trạng thái cần phân biệt

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| **STANDARDIZED** | Có đúng một cách chuyển đổi theo contract/catalog | Có thể dùng biểu diễn chuẩn trong phạm vi rule. |
| **VERIFIED** | Có bằng chứng độc lập về tính đúng của địa chỉ/số/ID | Consumer tin cậy theo mức độ của nguồn xác minh. |
| **UNRESOLVED** | Thiếu alias hoặc catalog chưa hỗ trợ | HOLD, bổ sung reference hoặc rà soát. |
| **AMBIGUOUS** | Có nhiều candidate hợp lệ hoặc bản ghi có thể thuộc nhiều khu vực/ID | HOLD, không tự chọn một. |
| **INVALID** | Vi phạm pattern/domain bắt buộc được chứng minh | BLOCK, quarantine/sửa tại producer. |
| **NOT_APPLICABLE** | Trường không bắt buộc trong trạng thái nghiệp vụ này | Loại khỏi mẫu số phù hợp, nhưng ghi rõ lý do. |
| **PENDING_VERIFICATION** | Đã chuẩn hóa cú pháp nhưng còn chờ xác minh ownership/deliverability | HOLD nếu consumer yêu cầu bằng chứng này. |

**STANDARDIZED không phải VERIFIED.** Chẳng hạn một số parse được về E.164 có thể đạt gate chuẩn hóa của một dashboard thống kê số lượng, nhưng gate gửi hàng giá trị cao có thể yêu cầu số xác minh hoặc địa chỉ được xác nhận riêng.

### 9.2. Chính sách mức độ nghiêm trọng minh họa

| Phát hiện | Gate | Lý do |
| --- | --- | --- |
| Thiếu mã khách bắt buộc ở đơn đã thanh toán | **BLOCK** | Không xác định khóa tham chiếu một cách đáng tin. |
| CRM ID `123` sai độ dài | **BLOCK** | Không tự tạo `000123` và có thể nhầm người. |
| Số điện thoại không parse theo contract bắt buộc | **BLOCK** hoặc HOLD theo luồng | Không thể dùng làm contact chuẩn khi chưa có ngữ cảnh. |
| Thành phố/phường không có trong catalog | **HOLD** | Có thể thiếu alias hoặc địa giới thay đổi, chưa chứng minh giá trị sai. |
| Phường được ánh xạ nhiều mã cùng hiệu lực | **HOLD/BLOCK** | Không được gắn sai khu vực. |
| Hai bản ghi có cùng canonical phone | **WARN/INVESTIGATE** | Không tự suy hai identity là một. |
| Catalog version chưa chốt | **HOLD** | Thiếu bằng chứng chuẩn hóa. |
| Số điện thoại đã được xác minh quyền sử dụng theo policy và chưa hết hạn | Có thể **PASS_VERIFICATION** | Vẫn không chứng minh identity tuyệt đối. |

Tránh để `HOLD` kéo dài vô hạn: đặt `recheck_due_at`, owner, deadline, danh sách tài liệu cần bổ sung và điều kiện chuyển sang incident hoặc BLOCK.

### 9.3. Luồng quarantine và replay

~~~mermaid
flowchart LR
    A["Producer: raw contact"] --> B["Raw immutable + context"]
    B --> C["Rule & catalog version"]
    C --> D["Field statuses + canonical candidates"]
    D --> E{"Gate"}
    E -->|PASS| P["Curated canonical + lineage"]
    E -->|HOLD| H["Review queue / missing alias"]
    E -->|BLOCK| Q["Quarantine + producer feedback"]
    H --> R["Approved reference update"]
    Q --> S["Corrected source event"]
    R --> C
    S --> C
    D --> M["Metrics, dashboard, alert"]
~~~

Một bản ghi được sửa và replay không được tạo khách hàng mới hoặc đơn hàng mới chỉ vì ID canonical thay đổi. Hãy dùng `event_id`, `source_version` và idempotency key phù hợp grain; giữ bản ghi nguồn và audit quá trình chuyển đổi.

## 10. Profiling, metric và phát hiện bất thường

Theo dõi theo **source, tenant, country, field, catalog version, policy version, partition và ngày nghiệp vụ**, nhưng tránh đưa PII trực tiếp lên time-series labels.

| Metric | Tử số/mẫu số | Cách dùng |
| --- | --- | --- |
| `missing_address_component_pct` | Dòng thiếu thành phần bắt buộc / dòng cần thành phần đó | Phân biệt yêu cầu của giao hàng và phân tích vùng. |
| `city_resolution_pct` | Dòng có city code đã resolve / dòng đủ điều kiện tra catalog | Phát hiện alias mới hoặc schema nguồn thay đổi. |
| `ward_resolution_pct` | Dòng có ward code đúng parent / dòng cần ward | Theo dõi sai lệch catalog theo tỉnh/thành. |
| `phone_parse_pct` | Dòng parse được theo rule / dòng bắt buộc có phone | Theo dõi thay đổi định dạng nguồn. |
| `phone_verification_pct` | Số phone có bằng chứng ownership còn hiệu lực / số cần xác minh | Khác với tỷ lệ parse cú pháp. |
| `invalid_identifier_pct` | ID vi phạm contract / ID bắt buộc | Phát hiện producer ép kiểu số hoặc đổi schema. |
| `canonical_collision_groups` | Nhóm ID/phone/address có nhiều dòng sau chuẩn hóa | **Ứng viên** cần phân giải theo grain, không tự dedupe. |
| `manual_review_backlog` | Số dòng HOLD chưa giải quyết | Đo chi phí vận hành và backlog. |
| `catalog_ambiguity_rows` | Dòng khớp >1 alias hiệu lực | Chặn silent mis-mapping. |
| `standardization_pass_pct` | PASS / tổng dòng eligible | Tỷ lệ vượt rule set; **không phải accuracy tổng thể**. |
| `change_impact_pct` | Số dòng đổi canonical sau version mới / số dòng tái xử lý | Giám sát drift và tương thích downstream. |

Khi tổng hợp nhiều phân vùng, **cộng tử số và mẫu số** của các nhóm không chồng lấn rồi chia. Không lấy trung bình thô phần trăm giữa tenant 10 dòng và tenant 100.000 dòng. Nếu mẫu số bằng 0, báo **N/A/NO_DATA**, không tự 100%.

### 10.1. Những tín hiệu cần điều tra

- Một nguồn đột ngột gửi `"123"` thay vì `"000123"`: có thể producer vừa chuyển ID từ string sang integer, làm **mất số 0 đầu**.
- Số điện thoại bắt đầu bằng `+84` tăng đột ngột: có thể SDK thay biểu diễn; không nhất thiết lỗi nếu parser và contract được cập nhật.
- Tỷ lệ địa chỉ `UNRESOLVED_WARD` tăng sau thay đổi catalog: có thể tên hành chính mới, nhưng cần đối soát phiên bản nguồn.
- Tỷ lệ collision tăng sau khi bỏ dấu hoặc xóa dấu câu quá mức: có thể hàm chuẩn hóa **gộp nhầm**.
- Tỷ lệ khách cùng canonical phone tăng: có thể một số tổng đài được dùng hợp lệ hoặc data duplication, cần thêm bằng chứng trước khi kết luận.
- Row `PASS` giảm còn 0 nhưng job không lỗi: cần giám sát **quality metrics** độc lập với job success.

### 10.2. Không để số liệu hợp lệ che đi sai dữ liệu

Một địa chỉ có city/ward code hợp lệ vẫn có thể **sai số nhà hoặc thuộc khách khác**. Một CRM ID khớp pattern vẫn có thể **không tồn tại trong master registry**. Một số chuẩn E.164 có thể **không đang hoạt động**. Vì vậy, pipeline công bố quan trọng cần thêm:

- **Completeness:** các trường và nhóm nguồn bắt buộc được nhận đủ.
- **Validity:** pattern/country/ID format/catalog mapping phù hợp.
- **Accuracy:** đối chiếu registry, xác minh liên hệ hoặc nguồn địa chỉ có thẩm quyền khi cần.
- **Consistency:** country, city, ward và customer identity không mâu thuẫn giữa các bảng.
- **Uniqueness:** kiểm tra canonical collision theo grain và namespace.
- **Timeliness:** dữ liệu, catalog và bằng chứng xác minh còn trong thời gian hiệu lực và đến trước deadline.

## 11. Quản trị an toàn dữ liệu cá nhân

Địa chỉ, điện thoại và ID khách là thông tin có thể nhận diện hoặc liên hệ với cá nhân; cần kiểm soát việc chuẩn hóa như một bước xử lý dữ liệu có rủi ro:

1. **Giới hạn mục đích:** chỉ chuẩn hóa và chia sẻ các trường cần thiết cho nghiệp vụ.
2. **Phân quyền raw/canonical:** raw có thể chứa thông tin nhạy cảm; truy cập theo vai trò, audit và chính sách lưu trữ.
3. **Không đưa PII vào nhãn metric/log công khai:** báo counts theo rule, source, tenant/partition phù hợp, không hiển thị full phone hay địa chỉ.
4. **Che dữ liệu trong báo cáo lỗi:** dùng record reference, masking/tokenization khi gửi incident.
5. **Đừng dùng hash thường làm identity:** hash số điện thoại có không gian nhỏ, có thể bị dò; nếu cần đối chiếu riêng tư, dùng cơ chế mã hóa/tokenization hoặc HMAC có khóa được quản lý, mục đích rõ và kiểm soát truy cập.
6. **Quản lý thay đổi/thu hồi:** người dùng có thể đổi số, địa chỉ; không giữ liên kết sai vĩnh viễn.
7. **Tái lập có kiểm toán:** version, nguồn bằng chứng, người duyệt mapping, thời điểm và mục đích sử dụng.

Không suy đoán danh tính hoặc thuộc tính cá nhân dựa trên tên, địa chỉ, số điện thoại chỉ vì các bản ghi có biểu diễn tương tự.

## 12. Bài tập thực hành

Chạy tuần tự các bảng `raw_contacts`, `city_aliases`, `ward_aliases` và ba view `contact_tokens`, `contact_candidates`, `contact_decisions`:

1. **Khái niệm:** phân biệt chuẩn hóa, validity, accuracy và entity resolution. Một số `+84912345678` được parse thành công đã được xác minh chủ thuê bao chưa?
2. **Namespace:** vì sao `CRM/A/000123` và `CRM/B/000123` không tự là cùng một khóa khách? Khi nào hai bản ghi cùng `CRM/A/000123` là duplicate, khi nào hợp lệ?
3. **Địa chỉ:** tìm `city_code`, `ward_code` của row 1 và row 3; vì sao cùng `Phường Mẫu 1` lại ra hai ward codes?
4. **Alias:** thêm một cách viết `"TP Hồ Chí Minh"` vào `city_aliases` của catalog demo; nêu bước duyệt và version cần thiết khi thay đổi trong sản xuất.
5. **Thiếu ward:** row 6 có thành phố đã resolve. Vì sao gate là HOLD chứ không tự chọn ward phổ biến nhất?
6. **Số điện thoại:** tính canonical candidate của `0912345678` và `+84 912 345 678`; giải thích vì sao không được áp dụng công thức VN cho số quốc tế của row 12.
7. **Extension:** giả sử thêm `0912345678 x123`. Đề xuất cấu trúc `phone_main` và `extension`; vì sao xóa extension có thể làm mất khả năng liên lạc đúng?
8. **Zero-padding:** giải thích vì sao row 9 với ID `123` không được tự biến thành `000123`, dù một mã như vậy tồn tại ở row 1.
9. **Source-specific ID:** row 11 được chuẩn hóa thành mã nào? Nếu cùng cách viết đưa từ CRM, có hợp lệ không?
10. **Đo metric:** xác nhận **12 dòng**, **5 PASS**, **3 HOLD**, **4 BLOCK** và tỷ lệ PASS 41,67%. Phân biệt số lượt findings với số dòng có vấn đề.
11. **Collision:** chạy SQL profiling theo `(source_system, tenant_id, id_token)`. Khi nào có thể khử trùng? Cần `event_id` hoặc `source_version` nào?
12. **Java:** chạy ví dụ, so kết quả good/badId/unknownWard; bổ sung test `country=null` và `source=UNKNOWN`.
13. **Danh mục theo thời gian:** giả định một alias hành chính đổi mã hiệu lực 01/01/2027. Cần lưu những mốc nào để replay sự kiện 2026 và 2027 đúng?
14. **Quality gate:** thiết kế chính sách khác nhau cho báo cáo thống kê theo thành phố và quy trình giao hàng cần phường/số điện thoại đã xác minh.
15. **Privacy:** đề xuất thiết kế log và metric cho phát hiện bất thường mà không ghi số điện thoại/địa chỉ đầy đủ.
16. **Incident:** sau phiên bản mới, tỷ lệ `UNRESOLVED_CITY` từ 2% lên 35%. Liệt kê ít nhất 5 bước điều tra trước khi tự thêm alias hàng loạt.
17. **Đối soát upstream:** nếu producer đổi kiểu `customer_id` từ text sang integer, cần kiểm tra gì ở data contract và dữ liệu lịch sử?

### Đáp án kiểm tra nhanh

- Row 1 và 2 chuẩn hóa cùng **`HCM / HCM-W01 / +84912345678 / CRM-A-000123`** theo các trường riêng `(source,tenant,id)`; **không** tự kết luận đây là một khách hàng từ việc biểu diễn giống nhau.
- Row 3 thuộc tenant B và mã phường `HAN-W01`; row 4 cùng ward code ở Hà Nội, không phải `HCM-W01`.
- Các row **5, 6, 7 = HOLD** vì ward/city không có bằng chứng danh mục đủ để chuẩn hóa.
- Các row **8, 9, 10, 12 = BLOCK** vì phone/ID không đáp ứng contract minh họa.
- Row **11 = PASS**, ID PARTNER `abx-009` thành **`ABX-009`**.
- **PASS = 5/12 = 41,67%**, không phải tỷ lệ địa chỉ chính xác hoặc số điện thoại đang hoạt động.
- ID CRM `123` không thể tự pad thành `000123`; cùng chuỗi ID ở hai tenant không chứng minh cùng identity.
- Chuẩn hóa theo catalog version và thời gian hiệu lực để giữ lịch sử; thay đổi version phải có kiểm soát impact và replay.

## Ghi nhớ

**Chuẩn hóa địa chỉ, số điện thoại và định danh phải theo ngữ cảnh**, không theo một regex hay một hàm cắt ký tự chung. Hãy giữ **raw + canonical candidate + status + country/source/tenant + catalog/rule version + thời gian hiệu lực**; phân biệt **parse được** với **đã xác minh**, giữ số 0 đầu, không tự gộp danh tính, không đoán địa chỉ/phường khi catalog thiếu, và kiểm soát dữ liệu cá nhân. Kết hợp profiling, SQL/Java, chất lượng danh mục, quality gate, quarantine và replay có audit để tạo dữ liệu chuẩn hóa hữu ích mà không đánh đổi tính chính xác, nhất quán và toàn vẹn liên kết.
