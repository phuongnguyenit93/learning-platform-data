# Chuẩn hóa tập mã và ánh xạ giá trị đồng nghĩa

Trong một nền tảng dữ liệu, cùng một trạng thái đơn hàng có thể được ghi là `PAID`, `paid`, `da_thanh_toan`, `P` hoặc `10` tùy hệ thống nguồn. Nếu chỉ thống kê theo chuỗi ký tự gốc, báo cáo sẽ xem chúng là **nhiều giá trị khác nhau**. Ngược lại, nếu máy móc gộp mọi mã có vẻ giống nhau, hệ thống có thể biến `DONE` thành `PAID` trong khi một nguồn khác dùng `DONE` với nghĩa **đã giao hàng**.

Đó là lý do **chuẩn hóa tập mã (code-set standardization)** và **ánh xạ giá trị đồng nghĩa (synonym/value mapping)** phải dựa trên **ngữ nghĩa được quản trị**, không chỉ trên thao tác viết hoa, xóa khoảng trắng hoặc thay ký tự.

Trong module **DATA_QUALITY**, bài thuộc chương **Chuẩn hóa dữ liệu** hướng dẫn xây dựng danh mục mã chuẩn, phân biệt chuẩn hóa biểu diễn với chuyển đổi ngữ nghĩa, tổ chức bảng ánh xạ có **phạm vi nguồn và thời gian hiệu lực**, phát hiện mã lạ hoặc ánh xạ mâu thuẫn, đo độ phủ và thực hành bằng **PostgreSQL/Java 17**. Khi làm đúng, dữ liệu dễ đo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** hơn mà vẫn giữ được chứng cứ gốc để điều tra.

**Nguyên tắc nền tảng:** một giá trị chưa có ánh xạ đáng tin phải được ghi là **chưa giải quyết**, không được tự chọn một mã chuẩn chỉ để làm dashboard đẹp hơn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mã nguồn**, **mã chuẩn (canonical code)**, **nhãn hiển thị** và **từ đồng nghĩa/alias**.
2. Tách **chuẩn hóa biểu diễn** khỏi **ánh xạ ngữ nghĩa**, hiểu giới hạn của lower-case, trim, Unicode normalization và fuzzy matching.
3. Thiết kế **canonical code catalog** và bảng `source-to-canonical mapping` có khóa phạm vi, chủ sở hữu, trạng thái phê duyệt, phiên bản và thời gian hiệu lực.
4. Phân loại các đầu vào thành `MAPPED`, `UNMAPPED`, `AMBIGUOUS`, `MISSING_RAW` và `INACTIVE_MAPPING`.
5. Viết SQL PostgreSQL phát hiện nhiều ánh xạ cùng hiệu lực, giải mã từng bản ghi mà **không tùy tiện chọn `MIN`/`MAX`**, tính tỷ lệ có mẫu số rõ ràng.
6. Thực hiện cùng logic bằng Java 17 và lưu cả `raw_value`, `normalized_alias`, `canonical_code`, `mapping_id`, `rule_version` và `reason_code`.
7. Xây quy trình cập nhật bảng mã, cutover, xử lý mã lạ, replay/backfill và giám sát mà không làm thay đổi lịch sử âm thầm.

## 2. Bốn khái niệm không được trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Raw/source value** | Giá trị do nguồn thực sự gửi | `" PAID "`, `"P"`, `"10"` |
| **Normalized alias** | Chuỗi được làm sạch **theo quy tắc biểu diễn đã công bố** | `" PAID "` → `"paid"` |
| **Canonical code** | Mã nghiệp vụ chuẩn, không phụ thuộc nhà cung cấp | `PAID` |
| **Display label** | Nhãn cho người dùng bằng ngôn ngữ/locale phù hợp | `"Đã thanh toán"` |

Mối quan hệ:

~~~mermaid
flowchart LR
    A["Giá trị gốc + source/context"] --> B["Normalizer có phiên bản"]
    B --> C["Normalized alias"]
    C --> D["Mapping theo nguồn, thuộc tính, thời gian"]
    D --> E{"Đủ đúng một ánh xạ?"}
    E -- "Có" --> F["Canonical code + mapping_id"]
    E -- "Không" --> G["UNKNOWN / REVIEW + reason"]
    F --> H["Bảng dữ liệu chuẩn hóa / metrics"]
    G --> I["Quarantine, triage, cập nhật catalog"]
~~~

**Viết giống nhau không có nghĩa giống nghiệp vụ.** Chuỗi `"10"` có thể là **đã thanh toán** trong POS, nhưng là **đang xử lý** ở một hệ thống khác. Muốn ánh xạ phải biết ít nhất **source_system và attribute_name**, đôi khi còn cần `tenant_id`, `country`, `channel`, `workflow_version` hoặc `product_type`.

**Một nghĩa có nhiều alias là bình thường:** `"paid"`, `"da_thanh_toan"`, `"P"` có thể cùng ánh xạ tới `PAID` khi hợp đồng xác nhận chúng đồng nghĩa trong đúng ngữ cảnh. Nhưng **một alias cùng ngữ cảnh, cùng thời gian ánh xạ tới hai nghĩa khác nhau** là trường hợp mơ hồ hoặc lỗi governance, không thể xử lý bằng cách chọn một dòng tùy ý.

### 2.1. Canonical code khác nhãn tiếng Việt

Nhãn hiển thị có thể thay đổi khi chỉnh câu chữ hoặc thêm ngôn ngữ:

| Mã chuẩn ổn định | Nhãn vi | Nhãn en |
|---|---|---|
| `NEW` | Mới tạo | Created |
| `PAID` | Đã thanh toán | Paid |
| `SHIPPED` | Đã bàn giao vận chuyển | Shipped |
| `CANCELLED` | Đã hủy | Cancelled |

Nếu người dùng đổi nhãn `"Đã bàn giao vận chuyển"` thành `"Đang vận chuyển"`, canonical code **không nên tự thay đổi**. Khi có thay đổi thực sự về định nghĩa nghiệp vụ, cần **phiên bản định nghĩa**, kế hoạch migration và kiểm tra tương thích, không chỉ đổi display label.

## 3. Chọn đúng tập mã chuẩn

Một tập mã chuẩn tốt phải có **định nghĩa nghiệp vụ** rõ ràng, không chỉ một danh sách chữ viết tắt.

### 3.1. Ví dụ canonical catalog cho `order_status`

| canonical_code | Định nghĩa minh họa | Không được đồng nhất với |
|---|---|---|
| **NEW** | Đơn đã được tạo nhưng chưa xác nhận thanh toán | Đã thanh toán |
| **PAID** | Việc thanh toán đã được xác nhận theo hợp đồng của hệ thống | Đã quyết toán với đối tác, nếu đây là hai mốc khác nhau |
| **SHIPPED** | Đã bàn giao cho đơn vị vận chuyển | Đã giao thành công tới người nhận |
| **CANCELLED** | Đơn bị hủy theo workflow | Đã hoàn tiền, nếu có một quy trình hoàn tiền khác |

Đây là tập mã **minh họa**. Trong nghiệp vụ thật có thể phải thêm `DELIVERED`, `RETURNED`, `REFUNDED`, `SETTLED`, `PARTIALLY_SHIPPED`... Một mã chuẩn không nên được dùng để gộp những mốc khác nghĩa chỉ vì muốn ít nhóm trong báo cáo.

### 3.2. Các thuộc tính quản trị nên có trong catalog

Một catalog có thể chứa:

| Trường | Vai trò |
|---|---|
| `attribute_name`, `canonical_code` | Định danh mã trong một miền nghiệp vụ |
| `semantic_definition` | Mô tả điều kiện mã đúng |
| `display_label_vi/en` | Hiển thị; không dùng làm khóa |
| `code_set_version` | Phiên bản tập mã và định nghĩa |
| `introduced_at`, `deprecated_at` | Vòng đời của mã |
| `owner`, `approval_status` | Đơn vị chịu trách nhiệm và phê duyệt |
| `successor_code`, `migration_note` | Hỗ trợ thay mã, không tự động suy chuyển đổi |

Khi bỏ một mã chuẩn, cần xác định **dữ liệu lịch sử vẫn hiểu được** bằng catalog phiên bản cũ hay không. Không xóa mã khỏi reference data khi lịch sử vẫn còn những bản ghi đã công bố sử dụng mã đó.

## 4. Hai tầng chuyển đổi: biểu diễn và ngữ nghĩa

### 4.1. Tầng A: chuẩn hóa biểu diễn

Các phép có thể phù hợp **nếu hợp đồng cho phép**:

- **Trim** khoảng trắng đầu/cuối.
- **Collapse** nhiều ký tự khoảng trắng liên tiếp thành một khoảng trắng.
- Chuyển chữ hoa/thường với quy tắc locale/Unicode được thống nhất.
- Chuẩn hóa **Unicode NFC** để những chuỗi biểu diễn cùng ký tự có cùng dạng chuẩn.
- Chuẩn hóa dấu phân cách như `_`, `-`, khoảng trắng **chỉ khi chúng được định nghĩa là tương đương**.
- Chuẩn hóa kiểu lưu trữ có kiểm soát, chẳng hạn mã `"10"` luôn là **chuỗi**, không phải số.

Ví dụ:

| Raw | Bước biểu diễn được phép | Normalized alias |
|---|---|---|
| `" PAID "` | Trim + lower-case | `"paid"` |
| `"  new "` | Trim + lower-case | `"new"` |
| `"  In   Transit  "` | Collapse whitespace + lower-case | `"in transit"` |
| `"0010"` | Giữ nguyên vì là mã định danh có số 0 đầu | `"0010"` |
| `"Đã thanh toán"` | NFC + casefold theo policy | Một alias Unicode được quản trị |
| `"Đa thanh toán"` | **Không** tự bỏ dấu để gộp với giá trị khác | Cần điều tra nếu chưa có mapping |

**Không mặc định xóa dấu tiếng Việt.** `ma`, `má`, `mã` là các từ khác nhau. Ngay cả với tên riêng, bỏ dấu có thể ghép nhầm đối tượng. Việc `lower()` và so sánh Unicode trong PostgreSQL có thể phụ thuộc database collation; khi cần kết quả đồng nhất giữa SQL và Java, phải có **bộ test Unicode và phiên bản normalizer chung**.

### 4.2. Tầng B: ánh xạ ngữ nghĩa

Sau khi biểu diễn đã ổn định, cần xác nhận quan hệ:

\[
(\text{source},\text{attribute},\text{context},\text{alias},\text{valid time})
\longrightarrow\text{canonical code}
\]

Ví dụ:

| source_system | Alias đã chuẩn hóa | canonical_code | Vì sao |
|---|---|---|---|
| WEB | `paid` | PAID | WEB định nghĩa là xác nhận thanh toán |
| WEB | `da_thanh_toan` | PAID | Alias dạng slug có cùng ngữ nghĩa trong WEB |
| ERP | `p` | PAID | Theo tài liệu ERP ở giai đoạn mã này còn hiệu lực |
| POS | `10` | PAID | POS quy định `10` là trạng thái thanh toán |
| WEB | `dang_giao` | SHIPPED | Theo hợp đồng WEB, nghĩa là đã bàn giao vận chuyển |
| WEB | `da_giao` | **Chưa ánh xạ** | Có thể nghĩa là đã giao thành công; không đồng nhất với SHIPPED |

Chuẩn hóa biểu diễn là phép biến đổi chuỗi **theo cú pháp**. Ánh xạ ngữ nghĩa là **quyết định nghiệp vụ có chứng cứ và thẩm quyền**. Không được dùng regex hoặc fuzzy similarity để âm thầm quyết định rằng hai mã cùng nghĩa.

### 4.3. Đừng tự tạo mã OTHER hay UNKNOWN

Nếu `"99"` không có trong bảng ánh xạ, có ít nhất ba khả năng:

1. Nguồn vừa bổ sung một mã mới nhưng chưa thông báo.
2. Nguồn gửi lỗi và mã không tồn tại.
3. Mã có nghĩa thật nhưng catalog của DATA_QUALITY chưa cập nhật.

Gán tất cả thành `OTHER` có thể che vấn đề. Nếu nghiệp vụ **thực sự có mã chuẩn `OTHER` với định nghĩa riêng**, phải có **một rule ánh xạ được phê duyệt**; không coi OTHER là thùng chứa mặc định cho mọi trường hợp chưa hiểu.

Nên tách `canonical_code = NULL` và `resolution_status = UNMAPPED` cho trường hợp chưa giải quyết. Đây **không phải** cùng điều với `canonical_code = 'UNKNOWN'` nếu `UNKNOWN` là một mã nghiệp vụ được catalog định nghĩa.

## 5. Hợp đồng ánh xạ phải có phạm vi và thời gian

Một hàng mapping không nên chỉ là `raw_value → canonical_code`. Ví dụ hợp đồng:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `mapping_id` | `ERP-P-v1` | Định danh quy tắc |
| `source_system` | `ERP` | Không áp sang WEB/POS |
| `attribute_name` | `order_status` | Tránh nhầm mã `P` của trạng thái với phương thức thanh toán |
| `tenant/channel/context` | Tùy nghiệp vụ | Bổ sung nếu ngữ nghĩa phụ thuộc ngữ cảnh |
| `alias_norm` | `p` | Chuỗi sau normalizer có phiên bản |
| `canonical_code` | `PAID` | Khóa ngoại vào catalog |
| `valid_from`, `valid_to` | `[01/12,08/12)` | Khoảng ngày nghiệp vụ áp dụng |
| `approved_at`, `approval_status` | `APPROVED` | Chứng minh được dùng chính thức |
| `published_at` | Thời điểm mapping được phát hành | Tái lập snapshot mapping tại as-of |
| `mapping_version`, `normalization_version` | `v1` | Khả năng so sánh và replay |
| `owner`, `evidence_ref`, `change_reason` | Data steward, contract nguồn | Giải thích vì sao alias có nghĩa ấy |

### 5.1. Khoảng hiệu lực không đồng nghĩa thời điểm phát hành

Giả sử ERP dùng `P → PAID` **trước 08/12**, rồi chuyển sang mã `PY → PAID` từ **08/12**.

| Alias ERP | Canonical | valid_from | valid_to |
|---|---|---|---|
| `p` | PAID | 01/12 | 08/12 (không gồm) |
| `py` | PAID | 08/12 | NULL (không có kết thúc xác định) |

Một bản ghi ERP ngày **07/12** có `P` được ánh xạ PAID. Một bản ghi ngày **09/12** vẫn gửi `P` **không có ánh xạ đang hiệu lực**, nên cần ghi `INACTIVE_MAPPING`, kiểm tra nguồn và migration. Không tự dùng mapping cũ cho mọi thời điểm.

Đồng thời, một mapping được người quản trị **phát hành ngày 10/12 nhưng có valid_from từ 01/12** có thể dùng để đánh giá lại dữ liệu hồi tố, nhưng **không được xuất hiện trong kết quả giả lập snapshot của ngày 09/12** nếu lúc đó mapping chưa được phát hành. Để tái lập lịch sử, cần cả **valid time** và **system/published time**.

### 5.2. Một alias đang hiệu lực phải có quyết định duy nhất

Với cùng `source_system`, `attribute_name`, `alias_norm` và ngữ cảnh, một thời điểm không nên có:

- Hai mapping APPROVED cùng hiệu lực tới **hai canonical code** khác nhau; hoặc
- Hai hàng mapping APPROVED trùng nội dung và chồng lấn, khiến quy trình không chọn được **mapping_id** duy nhất.

Cả hai cần được phát hiện bằng rule governance. Nếu chính sách thật cho phép nhiều giá trị chuẩn từ một alias, phải định nghĩa **multi-label mapping** khác với trường hợp **single-value mapping** ở bài này, và các downstream phải hiểu rõ cardinality.

## 6. Bộ dữ liệu xuyên suốt: 15 trạng thái từ WEB, ERP, POS

Giả sử chuẩn hóa `order_status` về bốn mã **NEW, PAID, SHIPPED, CANCELLED**. Ngày nghiệp vụ đã được xác định đúng theo timezone của sự kiện.

### 6.1. Các alias được quản trị

| Source | alias_norm | Canonical | Hiệu lực |
|---|---|---|---|
| WEB | `new` | NEW | Từ 01/12 |
| WEB | `da_thanh_toan` | PAID | Từ 01/12 |
| WEB | `paid` | PAID | Từ 01/12 |
| WEB | `dang_giao` | SHIPPED | Từ 01/12 |
| WEB | `da_huy` | CANCELLED | Từ 01/12 |
| ERP | `n` | NEW | Từ 01/12 |
| ERP | `p` | PAID | **[01/12,08/12)** |
| ERP | `py` | PAID | Từ 08/12 |
| ERP | `s` | SHIPPED | Từ 01/12 |
| ERP | `x` | CANCELLED | Từ 01/12 |
| ERP | `done` | PAID | Từ 01/12, **đang xung đột** |
| ERP | `done` | SHIPPED | Từ 01/12, **đang xung đột** |
| POS | `00` | NEW | Từ 01/12 |
| POS | `10` | PAID | Từ 01/12 |
| POS | `90` | CANCELLED | Từ 01/12 |

Hai hàng `ERP/done` cố ý **cùng được đánh dấu APPROVED trong bộ dữ liệu lỗi để thực hành phát hiện**. Một hệ thống xuất bản mapping chuẩn không nên cho phép hai hàng ấy đồng thời tồn tại như một quy tắc có thể chạy.

### 6.2. Mười lăm quan sát cần chuẩn hóa

| ID | Source | Raw status | business_date | Resolution | Canonical |
|---|---|---|---|---|---|
| **R01** | WEB | `" new "` | 09/12 | MAPPED | NEW |
| **R02** | WEB | `"da_thanh_toan"` | 09/12 | MAPPED | PAID |
| **R03** | ERP | `"P"` | **07/12** | MAPPED | PAID |
| **R04** | ERP | `"S"` | 09/12 | MAPPED | SHIPPED |
| **R05** | POS | `"10"` | 09/12 | MAPPED | PAID |
| **R06** | WEB | `"dang_giao"` | 09/12 | MAPPED | SHIPPED |
| **R07** | ERP | `"X"` | 09/12 | MAPPED | CANCELLED |
| **R08** | WEB | `"da_huy"` | 09/12 | MAPPED | CANCELLED |
| **R09** | POS | `"99"` | 09/12 | **UNMAPPED** | NULL |
| **R10** | ERP | `"DONE"` | 09/12 | **AMBIGUOUS** | NULL |
| **R11** | WEB | `"  "` | 09/12 | **MISSING_RAW** | NULL |
| **R12** | ERP | `"P"` | **09/12** | **INACTIVE_MAPPING** | NULL |
| **R13** | WEB | `"PAID"` | 09/12 | MAPPED | PAID |
| **R14** | WEB | `"da_giao"` | 09/12 | **UNMAPPED** | NULL |
| **R15** | ERP | `"PY"` | 09/12 | MAPPED | PAID |

**Kiểm tra thủ công quan trọng:**

- R01 và R13 chỉ khác **cách viết/viết hoa/khoảng trắng** so với alias đã có; normalizer xử lý được.
- R03 và R12 có cùng raw `P` nhưng **khác ngày nghiệp vụ**. R03 dùng mapping còn hiệu lực; R12 không được quay lại dùng quy tắc đã hết hiệu lực.
- R10 là lỗi **mâu thuẫn trong mapping rule**, không phải bằng chứng người dùng phải chọn PAID hay SHIPPED.
- R11 không có giá trị có nghĩa để đưa vào normalizer: đây là **FAIL của completeness/required-value**; phép gán canonical phải dừng và ghi trạng thái thiếu đầu vào.
- R14 `da_giao` không đồng nghĩa với `dang_giao`. Nó có thể cần canonical **DELIVERED**, hiện chưa có trong catalog mẫu.

### 6.3. Kết quả profiling và KPI

| Chỉ số | Giá trị | Công thức |
|---|---:|---|
| Tổng quan sát áp dụng | **15** | Số dòng input |
| Quan sát có raw sau trim | **14** | 15 − 1 MISSING_RAW |
| Đã ánh xạ duy nhất | **10** | Các dòng MAPPED |
| Chưa có alias | **2** | R09 và R14 |
| Ánh xạ đang mơ hồ | **1** | R10 |
| Có alias nhưng không còn hiệu lực | **1** | R12 |
| Thiếu raw | **1** | R11 |
| **Raw-value availability** | **93,33%** | 14/15 |
| **Mapping success trên raw đủ điều kiện** | **71,43%** | 10/14 |
| **End-to-end canonical coverage** | **66,67%** | 10/15 |
| **Unresolved trên raw không rỗng** | **28,57%** | (2+1+1)/14 |

Không đặt tên `standardization_accuracy = 71,43%` nếu **chưa có dữ liệu truth/reference để kiểm chứng 10 ánh xạ đúng về mặt nghiệp vụ**. Tỷ lệ ở đây là **coverage/resolution success**, chưa phải accuracy.

Một mapping có thể **khớp 100% ký tự** nhưng sai nghĩa, ví dụ gộp `da_giao` thành SHIPPED. Điều đó có thể làm coverage tăng và **accuracy giảm**. Trong DATA_QUALITY, chỉ số tốt phải đo **mức hoàn thành** và **mức đáng tin của kết quả** riêng.

## 7. Quy trình chuẩn hóa và phân loại kết quả

Một luồng xử lý có thể gồm các bước:

~~~mermaid
flowchart TD
    A["Raw input + source + attribute + business_date"] --> B{"Có raw hữu nghĩa?"}
    B -- "Không" --> M["MISSING_RAW + completeness finding"]
    B -- "Có" --> C["Normalizer theo policy/version"]
    C --> D["Tra mapping đúng source/attribute/context"]
    D --> E["Lọc APPROVED + valid time + snapshot"]
    E --> F{"Số mapping hiệu lực?"}
    F -- "0; alias chưa từng có" --> U["UNMAPPED + review"]
    F -- "0; alias đã có" --> X["INACTIVE_MAPPING + review"]
    F -- ">1" --> V["AMBIGUOUS + governance incident"]
    F -- "1" --> G["Kiểm tra canonical trong catalog"]
    G --> H["MAPPED + canonical + mapping_id"]
    M --> Z["Lưu raw/normalized/result/lineage"]
    U --> Z
    X --> Z
    V --> Z
    H --> Z
    Z --> I["Metrics, quarantine và cải thiện mapping"]
~~~

**Hai điểm không được làm tắt:**

1. Không `COALESCE(canonical_code,'OTHER')` nếu không có rule nghiệp vụ được phê duyệt cho OTHER.
2. Không chọn `MIN(canonical_code)`, `MAX(updated_at)` hay `LIMIT 1` khi có nhiều mapping đang hiệu lực. Đó là **chọn một kết quả tùy ý**, không phải giải quyết ngữ nghĩa.

Có thể lưu `resolution_status` độc lập với `dq_outcome`: R11 có `resolution_status=MISSING_RAW` và `completeness_outcome=FAIL`; R09 có `resolution_status=UNMAPPED` và `canonical_resolution_outcome=UNKNOWN`. Cách này tránh diễn giải mọi lỗi quy tắc thành **dữ liệu nghiệp vụ chắc chắn sai**.

## 8. PostgreSQL: catalog và bảng mapping minh họa

Đoạn SQL sau thiết lập **bảng TEMP trong một session PostgreSQL**. Không áp trực tiếp lên production; ví dụ cố ý có **hai mapping mâu thuẫn** để minh họa cách phát hiện trước khi xuất bản.

Ở đây `business_date` là **DATE theo Asia/Ho_Chi_Minh đã được nguồn và pipeline thống nhất**. Mọi interval hiệu lực là `[valid_from,valid_to)`. Tập alias minh họa dùng ký tự ASCII, để SQL `lower()` không phụ thuộc khác biệt case conversion Unicode giữa môi trường. Triển khai tiếng Việt có dấu phải kiểm thử NFC/collation theo contract.

~~~sql
CREATE TEMP TABLE dq_demo_canonical_codes (
    attribute_name TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    meaning_vi TEXT NOT NULL,
    PRIMARY KEY (attribute_name, canonical_code)
);

INSERT INTO dq_demo_canonical_codes
    (attribute_name,canonical_code,meaning_vi)
VALUES
('order_status','NEW','Mới tạo'),
('order_status','PAID','Đã xác nhận thanh toán'),
('order_status','SHIPPED','Đã bàn giao vận chuyển'),
('order_status','CANCELLED','Đã hủy');

CREATE TEMP TABLE dq_demo_alias_maps (
    mapping_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    approval_status TEXT NOT NULL DEFAULT 'APPROVED',
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (approval_status IN ('APPROVED','DRAFT','REVOKED')),
    FOREIGN KEY (attribute_name, canonical_code)
        REFERENCES dq_demo_canonical_codes
            (attribute_name, canonical_code)
);

INSERT INTO dq_demo_alias_maps
    (mapping_id,source_system,attribute_name,
     alias_norm,canonical_code,valid_from,valid_to)
VALUES
('M01','WEB','order_status','new','NEW','2026-12-01',NULL),
('M02','WEB','order_status','da_thanh_toan','PAID','2026-12-01',NULL),
('M03','WEB','order_status','paid','PAID','2026-12-01',NULL),
('M04','WEB','order_status','dang_giao','SHIPPED','2026-12-01',NULL),
('M05','WEB','order_status','da_huy','CANCELLED','2026-12-01',NULL),

('M06','ERP','order_status','n','NEW','2026-12-01',NULL),
('M07','ERP','order_status','p','PAID','2026-12-01','2026-12-08'),
('M08','ERP','order_status','py','PAID','2026-12-08',NULL),
('M09','ERP','order_status','s','SHIPPED','2026-12-01',NULL),
('M10','ERP','order_status','x','CANCELLED','2026-12-01',NULL),
('M11','ERP','order_status','done','PAID','2026-12-01',NULL),
('M12','ERP','order_status','done','SHIPPED','2026-12-01',NULL),

('M13','POS','order_status','00','NEW','2026-12-01',NULL),
('M14','POS','order_status','10','PAID','2026-12-01',NULL),
('M15','POS','order_status','90','CANCELLED','2026-12-01',NULL);

CREATE TEMP TABLE dq_demo_status_events (
    record_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    raw_status TEXT,
    business_date DATE NOT NULL
);

INSERT INTO dq_demo_status_events
    (record_id,source_system,raw_status,business_date)
VALUES
('R01','WEB',' new ','2026-12-09'),
('R02','WEB','da_thanh_toan','2026-12-09'),
('R03','ERP','P','2026-12-07'),
('R04','ERP','S','2026-12-09'),
('R05','POS','10','2026-12-09'),
('R06','WEB','dang_giao','2026-12-09'),
('R07','ERP','X','2026-12-09'),
('R08','WEB','da_huy','2026-12-09'),
('R09','POS','99','2026-12-09'),
('R10','ERP','DONE','2026-12-09'),
('R11','WEB','  ','2026-12-09'),
('R12','ERP','P','2026-12-09'),
('R13','WEB','PAID','2026-12-09'),
('R14','WEB','da_giao','2026-12-09'),
('R15','ERP','PY','2026-12-09');
~~~

**Catalog là ràng buộc về validity, không phải chứng minh semantic accuracy.** Khóa ngoại bảo đảm mapping chỉ trỏ tới canonical code đã khai báo; nó không chứng minh `"done"` thực sự nghĩa là PAID hay SHIPPED. Việc phê duyệt semantic mapping cần **chủ nghiệp vụ và bằng chứng nguồn**.

## 9. PostgreSQL: chấm từng bản ghi mà không chọn mapping ngẫu nhiên

Cách sau sử dụng `LEFT JOIN LATERAL` với phép **tổng hợp trên các mapping cùng phạm vi**. Mỗi bản ghi đầu vào vẫn có **một dòng kết quả**, kể cả khi alias không có mapping, hết hiệu lực hoặc nhiều mapping.

Quy tắc:

1. Trim, gộp khoảng trắng liên tiếp và lower-case.
2. Đếm tất cả mapping **APPROVED** đã định nghĩa cho alias trong phạm vi nguồn/thuộc tính.
3. Đếm số mapping **APPROVED đang hiệu lực tại business_date**.
4. Chỉ trả canonical code nếu **số mapping đang hiệu lực bằng đúng một**.

~~~sql
CREATE TEMP VIEW dq_demo_resolution AS
WITH normalized AS (
    SELECT
        r.*,
        CASE
            WHEN NULLIF(btrim(raw_status), '') IS NULL THEN NULL
            ELSE lower(
                regexp_replace(
                    btrim(raw_status), '[[:space:]]+', ' ', 'g'
                )
            )
        END AS alias_norm
    FROM dq_demo_status_events AS r
),
resolved AS (
    SELECT
        n.*,
        m.approved_definitions,
        m.active_mappings,
        m.only_canonical_candidate,
        m.only_mapping_candidate
    FROM normalized AS n
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) FILTER (
                WHERE approval_status = 'APPROVED'
            ) AS approved_definitions,
            COUNT(*) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS active_mappings,
            MIN(canonical_code) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS only_canonical_candidate,
            MIN(mapping_id) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS only_mapping_candidate
        FROM dq_demo_alias_maps AS a
        WHERE a.source_system = n.source_system
          AND a.attribute_name = 'order_status'
          AND a.alias_norm = n.alias_norm
    ) AS m ON TRUE
)
SELECT
    record_id, source_system, raw_status, alias_norm,
    business_date, approved_definitions, active_mappings,
    CASE WHEN active_mappings = 1
         THEN only_canonical_candidate
         ELSE NULL
    END AS canonical_code,
    CASE WHEN active_mappings = 1
         THEN only_mapping_candidate
         ELSE NULL
    END AS mapping_id,
    CASE
        WHEN alias_norm IS NULL THEN 'MISSING_RAW'
        WHEN active_mappings > 1 THEN 'AMBIGUOUS'
        WHEN active_mappings = 1 THEN 'MAPPED'
        WHEN approved_definitions > 0 THEN 'INACTIVE_MAPPING'
        ELSE 'UNMAPPED'
    END AS resolution_status
FROM resolved;

SELECT
    record_id, alias_norm,
    active_mappings, canonical_code, mapping_id,
    resolution_status
FROM dq_demo_resolution
ORDER BY record_id;
~~~

Kết quả mong đợi:

| record_id | alias_norm | active_mappings | canonical_code | mapping_id | resolution_status |
|---|---|---:|---|---|---|
| R01 | new | 1 | NEW | M01 | MAPPED |
| R02 | da_thanh_toan | 1 | PAID | M02 | MAPPED |
| R03 | p | 1 | PAID | M07 | MAPPED |
| R04 | s | 1 | SHIPPED | M09 | MAPPED |
| R05 | 10 | 1 | PAID | M14 | MAPPED |
| R06 | dang_giao | 1 | SHIPPED | M04 | MAPPED |
| R07 | x | 1 | CANCELLED | M10 | MAPPED |
| R08 | da_huy | 1 | CANCELLED | M05 | MAPPED |
| R09 | 99 | 0 | NULL | NULL | UNMAPPED |
| R10 | done | **2** | NULL | NULL | AMBIGUOUS |
| R11 | NULL | 0 | NULL | NULL | MISSING_RAW |
| R12 | p | **0** | NULL | NULL | INACTIVE_MAPPING |
| R13 | paid | 1 | PAID | M03 | MAPPED |
| R14 | da_giao | 0 | NULL | NULL | UNMAPPED |
| R15 | py | 1 | PAID | M08 | MAPPED |

**Vì sao có `MIN(canonical_code)` nhưng vẫn an toàn ở đây?** `MIN` chỉ lấy lại giá trị **sau khi** kiểm tra `active_mappings = 1`, tức tập chỉ có **một** hàng hợp lệ. Nếu có hai hàng đang hiệu lực, câu `CASE` bắt buộc trả NULL. Dùng `MIN` mà không kiểm tra số lượng sẽ biến R10 thành PAID và che mất mapping conflict.

**Vì sao R12 không phải UNMAPPED?** Bảng quy tắc có alias `p` từng được phê duyệt, nhưng mapping cũ kết thúc tại 08/12 và ngày nghiệp vụ là 09/12. Đây là **INACTIVE_MAPPING**, một tín hiệu quan trọng về nguồn chưa theo kịp cutover.

**Giới hạn phạm vi:** SQL mẫu sử dụng `business_date` và mapping catalog được xem là **snapshot thống nhất tại thời điểm chạy**. Production muốn tái lập kết luận cũ còn phải lọc mapping theo **`published_at <= evaluated_at`** và version/snapshot, không chỉ theo ngày hiệu lực. Nếu nguồn đổi ý nghĩa alias theo giờ, phải dùng `timestamptz` và khoảng thời gian theo phút/giây.

### 9.1. Truy vấn KPI

Dùng ngay view `dq_demo_resolution` đã tạo:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE alias_norm IS NOT NULL
    ) AS raw_eligible_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'MAPPED'
    ) AS mapped_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'UNMAPPED'
    ) AS unmapped_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'AMBIGUOUS'
    ) AS ambiguous_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'INACTIVE_MAPPING'
    ) AS inactive_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'MISSING_RAW'
    ) AS missing_raw_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE alias_norm IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS raw_availability_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'MAPPED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE alias_norm IS NOT NULL
        ), 0), 2
    ) AS mapping_success_on_eligible_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'MAPPED'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS end_to_end_coverage_pct
FROM dq_demo_resolution;
~~~

Kết quả:

| total_rows | raw_eligible_rows | mapped_rows | unmapped_rows | ambiguous_rows | inactive_rows | missing_raw_rows | raw_availability_pct | mapping_success_on_eligible_pct | end_to_end_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 15 | 14 | 10 | 2 | 1 | 1 | 1 | 93.33 | 71.43 | 66.67 |

**Không giấu phần chưa ánh xạ bằng cách loại khỏi mẫu số.** Mapped success trên raw đủ điều kiện là 10/14, nhưng **end-to-end coverage toàn input** chỉ 10/15. Cả hai đều cần nếu người sử dụng muốn hiểu vấn đề đến từ **thiếu raw** hay **thiếu/nhầm mapping**.

## 10. PostgreSQL: phát hiện và ngăn mapping conflict

Bảng mapping có thể chứa **nhiều hàng cho một alias** nếu chúng được áp dụng **ở các khoảng thời gian không chồng lấn**. Điều cần tìm là hai mapping cùng `source_system,attribute_name,alias_norm`, cùng APPROVED, có **phần giao hiệu lực**.

~~~sql
SELECT
    a.source_system, a.attribute_name, a.alias_norm,
    a.mapping_id AS left_mapping_id,
    a.canonical_code AS left_code,
    b.mapping_id AS right_mapping_id,
    b.canonical_code AS right_code,
    daterange(a.valid_from, a.valid_to, '[)')
      * daterange(b.valid_from, b.valid_to, '[)')
        AS overlapping_effective_dates
FROM dq_demo_alias_maps AS a
JOIN dq_demo_alias_maps AS b
  ON a.source_system = b.source_system
 AND a.attribute_name = b.attribute_name
 AND a.alias_norm = b.alias_norm
 AND a.mapping_id < b.mapping_id
 AND a.approval_status = 'APPROVED'
 AND b.approval_status = 'APPROVED'
 AND daterange(a.valid_from, a.valid_to, '[)')
       && daterange(b.valid_from, b.valid_to, '[)')
ORDER BY a.source_system, a.alias_norm;
~~~

Kết quả có một cặp **M11/M12** thuộc `ERP/order_status/done`, với hai mã `PAID` và `SHIPPED`. Phần giao là `[2026-12-01, +∞)` theo quy ước upper bound mở.

### 10.1. Ngăn sai ngay từ khi phê duyệt mapping

Trong một bảng mapping **đã làm sạch dữ liệu** có thể áp exclusion constraint, với `btree_gist` để so sánh bằng trên TEXT trong GiST:

~~~sql
-- Minh họa, không chạy trên bảng demo còn M11/M12 mâu thuẫn.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE dq_protected_alias_maps (
    mapping_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    approval_status TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (approval_status IN ('APPROVED','DRAFT','REVOKED')),
    EXCLUDE USING gist (
        source_system WITH =,
        attribute_name WITH =,
        alias_norm WITH =,
        daterange(valid_from, valid_to, '[)') WITH &&
    ) WHERE (approval_status = 'APPROVED')
);
~~~

**Ý nghĩa:** trong mỗi `source_system/attribute_name/alias_norm`, hai rule APPROVED **không thể cùng hiệu lực**, kể cả khi chúng cùng trỏ một canonical code. Các rule DRAFT có thể được lưu để review, nhưng không được dùng cho production resolution trước khi phê duyệt.

Không áp cấu trúc này một cách máy móc nếu mapping còn có **tenant, channel, country, workflow_version hoặc loại sản phẩm** làm chiều định nghĩa. Cần đưa các chiều quyết định **ngữ nghĩa** vào khóa/rule và có cách biểu diễn phạm vi rõ ràng; nếu không, constraint có thể **chặn mapping hợp lệ hoặc bỏ sót xung đột**.

### 10.2. Kiểm tra canonical code và schema

Trước khi phê duyệt một mapping:

- `canonical_code` phải tồn tại trong catalog **đúng attribute/domain**.
- Code có đang bị **deprecated** không? Nếu có, có được phép dùng cho thời kỳ này không?
- Source contract có định nghĩa alias tương ứng không?
- Một alias có xung đột với mapping đang hiệu lực khác trong cùng phạm vi?
- Các khoảng `valid_from/to` có hợp lệ không?
- Canonicalization policy có làm **hai raw khác nghĩa rơi vào cùng một alias** không?
- Migration có làm đổi kết quả của các báo cáo đã công bố không?

**Constraint cơ sở dữ liệu bảo vệ cấu trúc rule; data steward xác minh ý nghĩa.** Chúng bổ sung cho nhau, không thay thế nhau.

## 11. Java 17: cùng một luật chuẩn hóa có thể giải thích

Đoạn Java 17 dưới đây giữ danh sách mapping, lọc theo **source/attribute + ngày hiệu lực**, đếm số mapping đang áp dụng rồi mới chọn mã. Dữ liệu dùng đúng **15 quan sát** và tập mapping ở mục 6.

Java sử dụng `Normalizer.Form.NFC`, `Locale.ROOT` và regex Unicode cho khoảng trắng. Với ví dụ có alias ASCII, kết quả tương ứng với PostgreSQL; trong sản xuất phải chạy **conformance tests** cho ký tự Unicode tiếng Việt ở cả hai runtime.

~~~java
import java.text.Normalizer;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class CanonicalCodeMapping {
    enum State {
        MAPPED, UNMAPPED, AMBIGUOUS,
        MISSING_RAW, INACTIVE_MAPPING
    }

    record Observation(
        String id, String source, String raw,
        LocalDate businessDate
    ) {}

    record AliasMapping(
        String id, String source, String attribute,
        String alias, String canonical,
        LocalDate from, LocalDate toExclusive,
        boolean approved
    ) {}

    record Resolution(
        State state, String normalizedAlias,
        String canonical, String mappingId
    ) {}

    static final LocalDate FROM =
        LocalDate.of(2026, 12, 1);
    static final LocalDate CUTOVER =
        LocalDate.of(2026, 12, 8);
    static final LocalDate D07 =
        LocalDate.of(2026, 12, 7);
    static final LocalDate D09 =
        LocalDate.of(2026, 12, 9);

    static final Set<String> CANONICAL = Set.of(
        "NEW", "PAID", "SHIPPED", "CANCELLED"
    );

    static String normalize(String raw) {
        if (raw == null) return null;
        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String clean = nfc.strip()
            .replaceAll("(?U)\\s+", " ")
            .toLowerCase(Locale.ROOT);
        return clean.isEmpty() ? null : clean;
    }

    static AliasMapping map(
        String id, String source, String alias,
        String code, LocalDate from, LocalDate to
    ) {
        return new AliasMapping(
            id, source, "order_status", alias,
            code, from, to, true);
    }

    static Observation event(
        String id, String source, String raw,
        LocalDate date
    ) {
        return new Observation(id, source, raw, date);
    }

    static boolean active(
        AliasMapping mapping, LocalDate at
    ) {
        return !at.isBefore(mapping.from())
            && (mapping.toExclusive() == null
                || at.isBefore(mapping.toExclusive()));
    }

    static Resolution resolve(
        Observation obs, List<AliasMapping> mappings
    ) {
        String alias = normalize(obs.raw());
        if (alias == null) {
            return new Resolution(
                State.MISSING_RAW, null, null, null);
        }

        List<AliasMapping> defined = mappings.stream()
            .filter(AliasMapping::approved)
            .filter(m -> m.source().equals(obs.source()))
            .filter(m -> m.attribute().equals("order_status"))
            .filter(m -> m.alias().equals(alias))
            .toList();

        List<AliasMapping> eligible = defined.stream()
            .filter(m -> active(m, obs.businessDate()))
            .toList();

        if (eligible.size() > 1) {
            return new Resolution(
                State.AMBIGUOUS, alias, null, null);
        }
        if (eligible.isEmpty()) {
            State state = defined.isEmpty()
                ? State.UNMAPPED : State.INACTIVE_MAPPING;
            return new Resolution(state, alias, null, null);
        }

        AliasMapping chosen = eligible.get(0);
        if (!CANONICAL.contains(chosen.canonical())) {
            throw new IllegalStateException(
                "Mapping references invalid canonical code: "
                + chosen.id());
        }
        return new Resolution(
            State.MAPPED, alias,
            chosen.canonical(), chosen.id());
    }

    public static void main(String[] args) {
        List<AliasMapping> mappings = List.of(
            map("M01","WEB","new","NEW",FROM,null),
            map("M02","WEB","da_thanh_toan","PAID",FROM,null),
            map("M03","WEB","paid","PAID",FROM,null),
            map("M04","WEB","dang_giao","SHIPPED",FROM,null),
            map("M05","WEB","da_huy","CANCELLED",FROM,null),

            map("M06","ERP","n","NEW",FROM,null),
            map("M07","ERP","p","PAID",FROM,CUTOVER),
            map("M08","ERP","py","PAID",CUTOVER,null),
            map("M09","ERP","s","SHIPPED",FROM,null),
            map("M10","ERP","x","CANCELLED",FROM,null),
            map("M11","ERP","done","PAID",FROM,null),
            map("M12","ERP","done","SHIPPED",FROM,null),

            map("M13","POS","00","NEW",FROM,null),
            map("M14","POS","10","PAID",FROM,null),
            map("M15","POS","90","CANCELLED",FROM,null)
        );

        List<Observation> input = List.of(
            event("R01","WEB"," new ",D09),
            event("R02","WEB","da_thanh_toan",D09),
            event("R03","ERP","P",D07),
            event("R04","ERP","S",D09),
            event("R05","POS","10",D09),
            event("R06","WEB","dang_giao",D09),
            event("R07","ERP","X",D09),
            event("R08","WEB","da_huy",D09),
            event("R09","POS","99",D09),
            event("R10","ERP","DONE",D09),
            event("R11","WEB","  ",D09),
            event("R12","ERP","P",D09),
            event("R13","WEB","PAID",D09),
            event("R14","WEB","da_giao",D09),
            event("R15","ERP","PY",D09)
        );

        Map<State, Integer> counts = new EnumMap<>(State.class);
        int rawEligible = 0;
        for (Observation obs : input) {
            Resolution result = resolve(obs, mappings);
            counts.merge(result.state(), 1, Integer::sum);
            if (result.normalizedAlias() != null) rawEligible++;
            System.out.printf(
                "%s alias=%s status=%s canonical=%s mapping=%s%n",
                obs.id(), result.normalizedAlias(),
                result.state(), result.canonical(), result.mappingId());
        }

        int mapped = counts.getOrDefault(State.MAPPED, 0);
        double rawAvailability =
            100.0 * rawEligible / input.size();
        double mappingCoverage = rawEligible == 0
            ? Double.NaN : 100.0 * mapped / rawEligible;
        double endToEnd = 100.0 * mapped / input.size();

        System.out.printf(Locale.ROOT,
            "total=%d raw_eligible=%d mapped=%d "
            + "unmapped=%d ambiguous=%d inactive=%d missing=%d%n",
            input.size(), rawEligible, mapped,
            counts.getOrDefault(State.UNMAPPED, 0),
            counts.getOrDefault(State.AMBIGUOUS, 0),
            counts.getOrDefault(State.INACTIVE_MAPPING, 0),
            counts.getOrDefault(State.MISSING_RAW, 0));
        System.out.printf(Locale.ROOT,
            "raw_availability=%.2f%% "
            + "mapping_coverage=%.2f%% end_to_end=%.2f%%%n",
            rawAvailability, mappingCoverage, endToEnd);
    }
}
~~~

Đầu ra tóm tắt:

~~~text
R01 alias=new status=MAPPED canonical=NEW mapping=M01
R03 alias=p status=MAPPED canonical=PAID mapping=M07
R09 alias=99 status=UNMAPPED canonical=null mapping=null
R10 alias=done status=AMBIGUOUS canonical=null mapping=null
R11 alias=null status=MISSING_RAW canonical=null mapping=null
R12 alias=p status=INACTIVE_MAPPING canonical=null mapping=null
R13 alias=paid status=MAPPED canonical=PAID mapping=M03
R14 alias=da_giao status=UNMAPPED canonical=null mapping=null
R15 alias=py status=MAPPED canonical=PAID mapping=M08
total=15 raw_eligible=14 mapped=10 unmapped=2 ambiguous=1 inactive=1 missing=1
raw_availability=93.33% mapping_coverage=71.43% end_to_end=66.67%
~~~

### 11.1. Giới hạn và mở rộng cho production

- Ví dụ dùng `LocalDate` vì chính sách hiệu lực theo **ngày nghiệp vụ**. Nếu source đổi mã lúc 13:30, dùng `Instant`/`OffsetDateTime` và khoảng nửa mở theo thời điểm.
- Java và PostgreSQL có thể khác nhau khi **lower-case Unicode**, chuẩn hóa dấu, ký tự `NBSP` hoặc khoảng trắng đặc biệt. Phải có **golden test vectors** và cách chuẩn hóa đã được duyệt, thay vì tin rằng `lower()` ở mọi runtime có cùng kết quả.
- Java trong ví dụ đã giữ mọi mapping; production nên **validate catalog trước khi publish**, dùng index theo `(source,attribute,alias)` để không quét toàn bảng ở mỗi event.
- Chưa có `published_at` và approval history trong mã mẫu: ứng dụng thật phải lấy **đúng snapshot mapping hiện diện tại evaluated_at**. Một rule mới được thêm ngày mai không tự được dùng để viết lại kết quả hôm qua.
- Không gộp các giá trị `null`, chuỗi trống, chuỗi chỉ khoảng trắng và mã `"0"`: chúng có thể mang ý nghĩa khác nhau. Trong ví dụ `"  "` thiếu raw, còn `"00"` của POS là một mã thực.
- Kết quả `MAPPED` nghĩa là **rule phù hợp và đủ điều kiện**, không chứng minh logic nghiệp vụ nguồn luôn chính xác. Accuracy cần chứng cứ tham chiếu độc lập nếu yêu cầu.
- Nếu downstream có thể cần cập nhật catalog trong khi job đang chạy, phải **pin mapping_version** ở cấp run; nếu không, cùng một batch có thể bị chuẩn hóa theo hai rule khác nhau.

## 12. Đánh giá chất lượng ánh xạ khác với tăng tỷ lệ coverage

Một dự án standardization dễ bị chi phối bởi mục tiêu “ít NULL hơn”. Nhưng **ít NULL không đồng nghĩa chính xác hơn**.

| Tình huống | Coverage có thể thay đổi? | Rủi ro ngữ nghĩa |
|---|---|---|
| Bổ sung alias đã được nguồn xác nhận `da_thanh_toan → PAID` | Tăng | Thấp nếu đúng phạm vi và hiệu lực |
| Tự gán mọi mã chưa biết thành `PAID` | Tăng mạnh | Rất cao, che lỗi nguồn |
| Tự gộp `da_giao → SHIPPED` | Tăng | Sai khác giữa đã giao và mới gửi đi |
| Chọn ngẫu nhiên một mapping cho `done` | Tăng | Che mâu thuẫn governance |
| Đổi mapping ERP `p` thành `py` không xét thời gian | Có thể tăng hoặc giảm | Sửa sai lịch sử trước/sau cutover |
| Chặn mapping trùng khi publish | Có thể giảm coverage tạm thời | Bảo vệ kết luận đúng về ngữ nghĩa |
| Giữ `UNMAPPED` để data steward xử lý | Không tự tăng | Bảo vệ provenance và audit |

Do đó nên có **hai chỉ số**:

- **Resolution coverage:** bao nhiêu bản ghi đã được ánh xạ theo rule có hiệu lực.
- **Semantic mapping accuracy:** trong một mẫu được đối soát với **chứng cứ đáng tin**, bao nhiêu ánh xạ phản ánh đúng sự thật nghiệp vụ.

Ví dụ, nếu trong 10 dòng MAPPED của bài, data steward lấy mẫu toàn bộ và chứng minh 9 dòng đúng, 1 dòng sai ngữ nghĩa do một rule chưa chính xác, thì **verified semantic accuracy = 9/10 = 90% trong 10 dòng đã xác minh**, còn **end-to-end coverage vẫn 10/15 = 66,67%**. Đây là một tình huống **giả định để minh họa cách tính**, không phải đánh giá có thật của bộ dữ liệu bài.

Độ phủ có thể tăng trong khi accuracy giảm; hãy công bố **cỡ mẫu, phương pháp chọn mẫu, nguồn đối chiếu và khoảng tin cậy** nếu cần đánh giá thống kê.

## 13. Quản trị thay đổi: thêm alias, đổi mã và replay lịch sử

Quá trình triển khai an toàn nên gồm:

1. **Data profiling:** nhóm raw theo `source_system, attribute_name, business_date`; đo top values, NULL, long tail, tần suất và drift.
2. **Đề xuất mapping:** nguồn hoặc data steward giải thích ý nghĩa, tập áp dụng và chứng cứ.
3. **Phân tích va chạm:** cùng alias có mapping khác đang hiệu lực không? Normalizer mới có gộp nhầm raw?
4. **Đối chiếu semantics:** mã nguồn có thực sự đồng nghĩa với canonical trong mọi ngữ cảnh áp dụng không?
5. **Phê duyệt:** owner ký duyệt, lưu `mapping_id/version`, `valid_from/to`, `published_at`, lý do.
6. **Kiểm thử:** golden cases, biên thời gian, alias trống, unknown, xung đột, thử replay.
7. **Publish có phiên bản:** không cập nhật tùy ý quy tắc giữa các record của cùng run.
8. **Backfill có kiểm soát:** đánh giá tác động tới dữ liệu/các báo cáo đã công bố, lưu phiên bản kết quả mới.
9. **Giám sát:** coverage, unmapped/ambiguous/inactive, lỗi canonical không tồn tại, độ trễ cập nhật catalog.
10. **Review định kỳ:** xóa alias không còn dùng **không làm mất khả năng hiểu dữ liệu lịch sử**.

### 13.1. Backfill và sửa hồi tố

Giả sử tại `evaluated_at` 09/12, R14 chưa có mapping và bị ghi `UNMAPPED`. Ngày 11/12, nguồn xác nhận rằng `da_giao` thật ra có nghĩa **DELIVERED** và catalog được thêm mã DELIVERED cùng mapping đã phê duyệt.

Không được âm thầm thay kết luận 09/12 bằng DELIVERED **mà vẫn giữ nguyên dấu vết như chưa từng có UNMAPPED**. Cần:

- Giữ snapshot và kết quả mapping v1.
- Xuất bản catalog/mapping v2 với `published_at`, valid time và approval.
- Chạy lại dữ liệu bị ảnh hưởng theo phiên bản mới.
- Lưu `result_version`, `supersedes_result_id`, `reason_code`, số dòng thay đổi và owner.

**Ngày hiệu lực trong nghiệp vụ** và **ngày rule được hệ thống biết** là hai trục thời gian khác nhau. Nếu bỏ trục system time, một báo cáo lịch sử chạy lại có thể cho kết quả khác mà không giải thích được.

### 13.2. Deprecation không đồng nghĩa xóa dữ liệu cũ

Khi ERP chuyển từ `P` sang `PY`, cần phân biệt:

- Mapping `P` **không còn dùng cho record mới từ 08/12**.
- Mapping `P` **vẫn dùng để đọc đúng record cũ từ 07/12**.
- Giá trị `P` xuất hiện ngày 09/12 là tín hiệu **nguồn không theo code-set version hiện tại** hoặc event date bị gán sai.
- Nếu nguồn còn retry/backfill các sự kiện **thực sự thuộc ngày 07/12**, vẫn phải dùng thời gian nghiệp vụ của bản ghi để đọc mapping cũ.

Không cập nhật tất cả `P` thành `PY` trong raw layer; nên giữ nguyên raw và ánh xạ trên view/canonical layer có phiên bản.

## 14. Data profiling và giám sát bất thường mã nguồn

Bên cạnh KPI chung, nên giám sát các tín hiệu đặc thù:

| Chỉ số | Định nghĩa gợi ý | Cần lưu ý |
|---|---|---|
| **Raw availability** | Dòng có raw hữu nghĩa / tất cả dòng áp dụng | Đo completeness của thuộc tính |
| **Mapping coverage** | MAPPED / dòng raw có thể đánh giá | Đo độ phủ bảng alias |
| **Unmapped distinct count** | Số alias_norm khác nhau chưa có mapping, theo source | Khác số dòng unmapped |
| **Unmapped frequency** | Số dòng không mapping theo source và ngày | Một mã lạ có thể chiếm lượng lớn traffic |
| **Ambiguous mapping count** | Dòng gặp >1 mapping hiệu lực | Lỗi quản trị rule nghiêm trọng |
| **Overlapping approved-rule pairs** | Số cặp mapping cùng phạm vi chồng khoảng hiệu lực | Đo chất lượng catalog |
| **Inactive mapping rate** | Dòng gặp alias lịch sử nhưng không còn hiệu lực / dòng raw có giá trị | Báo migration/cutover không đồng bộ |
| **Canonical domain validity** | MAPPED code tồn tại trong catalog đúng attribute / tổng MAPPED | Lỗi tham chiếu mapping catalog |
| **Mapping publication lag** | Thời gian từ nguồn công bố mã mới tới mapping được phê duyệt | Liên hệ timeliness của reference data |
| **Top unknown share** | Tần suất nhóm mã lạ lớn nhất / tổng dòng unknown | Ưu tiên xử lý nguồn ảnh hưởng rộng |
| **Mapping semantic error rate** | Sai trong mẫu đã kiểm chứng / số mapping đã kiểm chứng | Cần truth, không suy từ rule match |
| **Normalizer collision count** | Số normalized alias nhận nhiều raw đáng phân biệt | Cảnh báo chuẩn hóa quá mạnh |

Ví dụ để tìm mã lạ có tần suất cao, dùng view tại mục 9:

~~~sql
SELECT
    source_system, alias_norm, resolution_status,
    COUNT(*) AS affected_rows
FROM dq_demo_resolution
WHERE resolution_status IN (
    'UNMAPPED', 'AMBIGUOUS', 'INACTIVE_MAPPING'
)
GROUP BY source_system, alias_norm, resolution_status
ORDER BY affected_rows DESC, source_system, alias_norm;
~~~

Trên dữ liệu mẫu, các nhóm R09, R10, R12, R14 đều có **1 dòng**. Trong dữ liệu thật, một alias `"99"` mới phát sinh 100.000 lần cần được ưu tiên hơn hàng chục alias lạ chỉ xuất hiện một lần, dù số alias phân biệt tương tự nhau.

**Không giám sát chỉ tổng tỷ lệ:** nếu mapping coverage chung ổn định ở 99% nhưng riêng một source vừa đổi mã dẫn đến coverage 60%, sự cố có thể bị che bởi nguồn lớn còn lại. Phân nhóm theo **source, attribute, tenant, schema/code-set version, business_date, mapping_version và cohort**.

### 14.1. Ngưỡng và severity

Ngưỡng có thể do chủ dữ liệu đề ra:

- **CRITICAL:** cùng alias có hai mapping APPROVED cùng hiệu lực tới hai ý nghĩa khác nhau trong luồng quyết toán hoặc thanh toán.
- **HIGH:** nguồn gửi mã mới chiếm lượng lớn traffic, dẫn tới canonical NULL và dashboard không đầy đủ.
- **WARNING:** mã đã deprecated vẫn xuất hiện sau cutover, nhưng chưa gây tác động đối ngoại.
- **UNKNOWN:** thiếu raw hoặc thiếu source/context, chưa đủ dữ liệu để đánh giá.

Đây là **ví dụ về phân loại**, không phải ngưỡng cố định. Một hệ thống rủi ro cao có thể yêu cầu quarantine ngay khi mapping mơ hồ; một kho phân tích có thể giữ raw với cờ unresolved để tiếp tục xử lý các phần độc lập.

## 15. Lưu vết đầy đủ, không ghi đè raw

Một bản ghi sau chuẩn hóa nên có:

| Trường | Mục đích |
|---|---|
| `record_id, source_system, attribute_name` | Định danh và phạm vi |
| `raw_value` hoặc `raw_value_ref` | Giữ chứng cứ từ nguồn |
| `normalized_alias` | Giá trị sau xử lý biểu diễn |
| `canonical_code` | Giá trị chuẩn nếu có thể gán |
| `mapping_id`, `mapping_version` | Quy tắc nào tạo kết quả |
| `normalization_version`, `code_set_version` | Phương pháp chuẩn hóa và tập mã |
| `business_date/event_at` | Thời gian dùng để chọn mapping |
| `mapping_snapshot_id`, `evaluated_at` | Hệ thống đã biết mapping nào ở lúc chấm |
| `resolution_status`, `reason_code` | MAPPED/UNMAPPED/AMBIGUOUS/... |
| `owner`, `review_status`, `resolution_ref` | Người xử lý và quyết định |
| `source_lineage_ref`, `result_version` | Truy vết và tái lập |

Nếu có dữ liệu cá nhân, không ghi toàn bộ raw nhạy cảm vào log công khai; dùng tham chiếu có quyền truy cập. Với trạng thái đơn hàng trong ví dụ, giá trị raw không nhạy cảm, nhưng nguyên tắc này quan trọng khi ánh xạ **giới tính, quốc tịch, địa chỉ, bệnh án hoặc thông tin pháp lý**.

**Không được chạy**:

~~~sql
-- CHỈ LÀ VÍ DỤ CẦN TRÁNH:
-- UPDATE orders SET raw_status = canonical_code;
~~~

thay cho bước chuẩn hóa. Ghi đè raw làm mất chứng cứ lỗi của nguồn và khiến backfill dựa trên policy mới không thể kiểm tra lại.

Nên tách **raw/bronze** và **canonical/silver** (hoặc các tầng tương đương). Một record canonical NULL vẫn phải giữ raw, key và reason_code để người vận hành biết **vì sao chưa chuẩn hóa**.

## 16. Trường hợp cần kiểm soát bằng review thay vì tự động map

| Tình huống | Quyết định đúng |
|---|---|
| Alias cùng source/context đang map hai canonical khác nhau | AMBIGUOUS; khóa phát hành rule hoặc review |
| Alias mới chưa xuất hiện trong catalog | UNMAPPED; thu bằng chứng và chờ phê duyệt |
| Alias đã hết hạn nhưng vẫn được nguồn gửi | INACTIVE_MAPPING; xác minh event date, code-set migration và SLA |
| Raw là NULL/blank | MISSING_RAW; đo completeness riêng |
| Có raw gần giống alias cũ về mặt chữ | Fuzzy candidate cho người review, **không auto-accept** |
| Alias có nghĩa phụ thuộc loại hợp đồng | Thêm `contract_type` vào ngữ cảnh; không map rộng mọi record |
| Source đổi nghĩa của cùng alias theo thời gian | Mapping hiệu lực theo valid time, quản lý published time |
| Catalog đổi nhãn nhưng giữ ngữ nghĩa | Cập nhật display label, không đổi canonical ID tùy tiện |
| Hai raw đồng nghĩa chắc chắn, cùng scope | Nhiều alias → một canonical được phép |
| Mapping hợp lệ nhưng một event có giá trị nghiệp vụ sai | Mapping MAPPED vẫn có thể thất bại về accuracy/consistency |

Nhiều dự án gọi việc ánh xạ theo từ điển là **data cleansing**. Nhưng kết quả cần đảm bảo **không làm phát sinh sai ngữ nghĩa**, bảo toàn lineage và **không ép giải quyết mọi trường hợp chưa rõ**.

## 17. Bài tập thực hành

Một nền tảng logistics muốn chuẩn hóa trạng thái vận chuyển thành:

- `REGISTERED`: đã đăng ký vận đơn.
- `IN_TRANSIT`: hàng đang vận chuyển.
- `DELIVERED`: đã giao tới người nhận.
- `RETURNED`: hàng đã hoàn về người gửi.

Hai nguồn `SRC_A` và `SRC_B` sử dụng các alias:

| Nguồn | Alias | Canonical | Hiệu lực |
|---|---|---|---|
| SRC_A | `reg` | REGISTERED | Từ 01/12 |
| SRC_A | `moving` | IN_TRANSIT | Từ 01/12 |
| SRC_A | `del` | DELIVERED | **[01/12,10/12)** |
| SRC_A | `delivered` | DELIVERED | Từ 10/12 |
| SRC_B | `01` | REGISTERED | Từ 01/12 |
| SRC_B | `02` | IN_TRANSIT | Từ 01/12 |
| SRC_B | `03` | DELIVERED | Từ 01/12 |
| SRC_B | `done` | DELIVERED | Từ 01/12 |
| SRC_B | `done` | RETURNED | Từ 01/12 |

Hai dòng `SRC_B/done` cùng APPROVED chỉ nhằm minh họa **mapping conflict**.

| Event | Source | Raw | business_date |
|---|---|---|---|
| T1 | SRC_A | `" REG "` | 09/12 |
| T2 | SRC_A | `"moving"` | 09/12 |
| T3 | SRC_B | `"02"` | 09/12 |
| T4 | SRC_B | `"DONE"` | 09/12 |
| T5 | SRC_B | `"99"` | 09/12 |
| T6 | SRC_A | `""` | 09/12 |
| T7 | SRC_A | `"del"` | 09/12 |
| T8 | SRC_A | `"DEL"` | **11/12** |
| T9 | SRC_B | `"03"` | 09/12 |

**Câu hỏi**

1. Gán `MAPPED`, `UNMAPPED`, `AMBIGUOUS`, `MISSING_RAW` hoặc `INACTIVE_MAPPING` cho T1–T9; ghi canonical khi xác định được.
2. Tính raw-value availability, mapping coverage trên raw đủ điều kiện và end-to-end canonical coverage.
3. Vì sao T8 không thể dùng mapping cũ `SRC_A/del → DELIVERED`?
4. Vì sao không nên dùng `MIN(canonical_code)` để chọn một kết quả cho T4?
5. Nếu nguồn xác nhận `done` chỉ có nghĩa RETURNED đối với `parcel_type=RETURN`, cần làm gì với khóa mapping?
6. Viết SQL tìm các alias có hai mapping APPROVED chồng lấn thời gian.
7. Khi một alias mới xuất hiện và chưa có người duyệt, nên chọn `OTHER`, `NULL` hay suy đoán mã gần nhất?
8. Chỉ ra hai loại KPI để tách mapping coverage khỏi semantic accuracy.
9. Nêu ít nhất **tám trường metadata** để kiểm toán và replay một kết quả chuẩn hóa.
10. Nếu ngày 12/12 mapping `"99"` mới được phê duyệt với valid_from 01/12, có nên viết lại kết quả đã chốt ngày 09/12 mà không tạo version mới không?

### Đáp án gợi ý

1. **T1 MAPPED REGISTERED**; **T2 MAPPED IN_TRANSIT**; **T3 MAPPED IN_TRANSIT**; **T4 AMBIGUOUS**; **T5 UNMAPPED**; **T6 MISSING_RAW**; **T7 MAPPED DELIVERED**; **T8 INACTIVE_MAPPING**; **T9 MAPPED DELIVERED**.
2. Tổng **9**, có raw **8**, MAPPED **5**. Raw availability = **8/9 ≈ 88,89%**; mapping coverage trên raw = **5/8 = 62,50%**; end-to-end = **5/9 ≈ 55,56%**.
3. Mapping `del` có `valid_to = 10/12` (biên không bao gồm), trong khi T8 có ngày nghiệp vụ 11/12; rule đã hết hiệu lực, không được tự kéo dài.
4. T4 có hai mapping `DELIVERED` và `RETURNED` cùng hiệu lực; MIN chỉ chọn theo thứ tự chuỗi ký tự, không phải theo sự thật nghiệp vụ.
5. Bổ sung `parcel_type` hoặc ngữ cảnh thực sự có thẩm quyền vào business key của mapping, xét cả effective time; phê duyệt riêng quy tắc trước khi áp dụng.
6. Ví dụ ý tưởng PostgreSQL:

~~~sql
SELECT
    a.source_system, a.attribute_name, a.alias_norm,
    a.mapping_id, b.mapping_id
FROM alias_mapping AS a
JOIN alias_mapping AS b
  ON a.source_system = b.source_system
 AND a.attribute_name = b.attribute_name
 AND a.alias_norm = b.alias_norm
 AND a.mapping_id < b.mapping_id
 AND a.approval_status = 'APPROVED'
 AND b.approval_status = 'APPROVED'
 AND daterange(a.valid_from, a.valid_to, '[)')
       && daterange(b.valid_from, b.valid_to, '[)');
~~~

7. Trả **canonical NULL và resolution UNMAPPED**, giữ raw/lineage để triage; không tự chọn OTHER hoặc fuzzy match khi chưa có hợp đồng.
8. **Resolution/mapping coverage** đo phần đã có rule hợp lệ; **verified semantic accuracy** phải đo trên tập được xác minh bằng chứng nghiệp vụ, nêu cỡ mẫu và phương pháp.
9. Ví dụ: `record_id`, `source_system`, `attribute_name`, `raw_value`, `normalized_alias`, `canonical_code`, `mapping_id`, `mapping_version`, `normalization_version`, `business_date`, `evaluated_at`, `mapping_snapshot_id`, `resolution_status`, `reason_code`, `owner`, `result_version`.
10. **Không.** Giữ kết quả và snapshot ngày 09/12; chạy lại bằng mapping phiên bản mới, lưu `published_at`, `result_version` và quyết định **RESTATED** nếu được duyệt.

## 18. Checklist triển khai

- [ ] Đã định nghĩa rõ **canonical code**, ý nghĩa và đơn vị sở hữu theo từng thuộc tính.
- [ ] Đã phân biệt **raw/normalized alias/canonical code/display label**.
- [ ] Đã chọn **source, tenant, workflow, channel, context** đúng grain của mapping.
- [ ] Đã chốt chính sách **trim, whitespace, Unicode NFC, lower-case, dấu, zero-padding** và phiên bản.
- [ ] Đã xác minh **valid time và published/system time**, cùng biên nửa mở.
- [ ] Đã chặn **nhiều mapping APPROVED chồng lấn cùng phạm vi**.
- [ ] Đã có `MISSING_RAW`, `UNMAPPED`, `AMBIGUOUS`, `INACTIVE_MAPPING` rõ ràng.
- [ ] Đã lưu **raw, canonical, mapping_id, rule_version, snapshot, reason** và độ phủ.
- [ ] Đã kiểm thử SQL/Java với **golden cases**, Unicode, blank, code có số 0 đầu và cutover.
- [ ] Đã thiết kế quarantine/review, rollback, replay có phiên bản và phân công data steward.
- [ ] Đã giám sát **coverage, mapping conflicts, source drift và semantic accuracy** riêng biệt.

## 19. Ghi nhớ

- **Chuẩn hóa cách viết** chỉ xử lý biểu diễn; **ánh xạ đồng nghĩa** là một quyết định **ngữ nghĩa nghiệp vụ**.
- Một tập mã chuẩn cần **định nghĩa, chủ sở hữu và phiên bản**; nhãn hiển thị không nên làm khóa định danh.
- Mapping cần biết **nguồn, thuộc tính, ngữ cảnh và thời gian hiệu lực**; một alias có thể có nghĩa khác nhau ở hai nguồn.
- Nhiều alias cùng ánh xạ một canonical là bình thường; **một alias cùng ngữ cảnh cùng thời điểm có hai mapping APPROVED** phải được review.
- **Mã lạ, mã hết hạn và raw thiếu** cần trạng thái riêng. Không đẩy tất cả sang OTHER hoặc chọn mã bất kỳ.
- PostgreSQL và Java phải chỉ chọn canonical khi **đúng một mapping đủ điều kiện**; giữ raw và dấu vết để điều tra.
- Công bố **coverage với mẫu số rõ ràng**, nhưng không đánh đồng coverage với **accuracy của ý nghĩa nghiệp vụ**.
- Mọi thay đổi mapping có khả năng tác động lịch sử cần `valid_from/to`, `published_at`, phiên bản và quy trình backfill/restatement có kiểm soát.

Trong **DATA_QUALITY**, chuẩn hóa tập mã và ánh xạ giá trị đồng nghĩa giúp kết nối nhiều hệ thống về một cách hiểu chung **mà không làm mất bản sắc và chứng cứ của từng nguồn**. Khi thiết kế canonical catalog đúng ngữ nghĩa, ràng buộc mapping theo nguồn/ngữ cảnh/thời gian, xử lý unknown minh bạch và giám sát SQL/Java có phiên bản, pipeline có thể cải thiện **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của dữ liệu thay vì chỉ làm đẹp các chuỗi ký tự.
