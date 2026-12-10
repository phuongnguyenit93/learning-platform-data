# Xử lý xung đột giữa nhiều nguồn cùng mô tả một đối tượng

Trong **DATA_QUALITY**, cùng một đối tượng có thể được mô tả trong hệ thống giao dịch, CRM, ERP, kho dữ liệu và báo cáo của đối tác. Các nguồn này đôi khi ghi **những giá trị khác nhau** cho cùng một thuộc tính: đơn hàng O102 có số tiền 200.000 VND trong ERP nhưng chỉ 180.000 VND trong bản quyết toán. Vấn đề không thể giải quyết chỉ bằng cách lấy giá trị mới nhất, chọn số đông hoặc chọn giá trị lớn nhất.

Bài thuộc chương **Tính chính xác** hướng dẫn xác minh **các nguồn có thực sự nói về cùng đối tượng, cùng thuộc tính và cùng thời điểm hay không**, xác định nguồn có thẩm quyền theo **từng thuộc tính**, xử lý các bằng chứng mâu thuẫn và công bố rõ trường hợp **chưa thể kết luận**. Người học sẽ thực hành rà soát xung đột, đo chỉ số accuracy và độ phủ xác minh, thiết kế kiểm tra bằng **PostgreSQL/Java 17**, rồi tổ chức xử lý bản ghi lỗi và giám sát pipeline.

**Nguyên tắc xuyên suốt:** *bất đồng giữa các nguồn là tín hiệu cần điều tra; nó chưa tự chứng minh nguồn nào chính xác*. Ngay cả nhiều nguồn cùng giá trị cũng có thể cùng sao chép một lỗi từ hệ thống đầu vào.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bất đồng giữa nguồn**, **xung đột của các bằng chứng có thẩm quyền** và **dữ liệu đích thực sự không chính xác**.
2. Kiểm tra định danh thực thể, ngữ nghĩa thuộc tính, đơn vị, trạng thái nghiệp vụ và thời gian hiệu lực trước khi so sánh.
3. Xây dựng **chính sách giải quyết xung đột (conflict-resolution policy)** theo từng thuộc tính, có thứ tự ưu tiên và điều kiện dùng bằng chứng.
4. Xác định lúc nào có thể chấm **PASS/FAIL**, lúc nào phải ghi **UNKNOWN/NEEDS_REVIEW**.
5. Tính **verification coverage**, **verified accuracy** và tỷ lệ có bất đồng nguồn với mẫu số rõ ràng.
6. Dùng PostgreSQL và Java 17 để phát hiện các giá trị xung đột mà **không tự ý làm mất bản ghi chứng cứ**.
7. Lưu dấu vết nguồn gốc, phiên bản, mốc đánh giá và phê duyệt khi hợp nhất hoặc sửa dữ liệu.

## 2. Ba khái niệm không được đánh đồng

| Khái niệm | Câu hỏi | Ví dụ | Kết luận cho accuracy |
|---|---|---|---|
| **Bất đồng nguồn (source disagreement)** | Hai nguồn có giá trị khác nhau không? | ERP ghi 200.000, quyết toán ghi 180.000 | Chưa đủ để biết ai sai |
| **Xung đột chứng cứ tham chiếu (reference conflict)** | Những chứng cứ **đều đủ điều kiện làm chuẩn** nhưng trái nhau? | Hai biên bản quyết toán đều APPROVED, cùng giao dịch/cùng mốc nhưng ghi 400.000 và 450.000 | Chưa có một tham chiếu đáng tin duy nhất → thường **UNKNOWN** |
| **Sai lệch xác nhận (verified mismatch)** | Dữ liệu đích có khác nguồn tham chiếu **đã giải quyết hợp lệ** không? | ERP ghi 200.000, chứng từ quyết toán độc lập được chấp nhận ghi 180.000 | **FAIL** của accuracy theo hợp đồng |

Đồng thời, **tính nhất quán (consistency)** hỏi hai hệ thống có khớp nhau hay không; **tính chính xác (accuracy)** hỏi dữ liệu có phản ánh đúng sự việc cần mô tả theo chứng cứ đủ tin cậy hay không. Hai nguồn trùng nhau có thể chỉ cho thấy chúng cùng kế thừa một nguồn sai.

Đừng nhầm vấn đề này với **tính duy nhất (uniqueness)**. Hai dòng `order_id` trùng trong cùng một hệ thống có thể là lỗi duplicate; nhưng hai nguồn có bản ghi cho cùng một đơn là điều bình thường nếu chúng phục vụ các nghiệp vụ khác nhau. Vấn đề là **các thuộc tính có khớp với ngữ nghĩa được kỳ vọng hay không**.

## 3. Xác minh “cùng đối tượng” trước khi đối chiếu

Một phép JOIN đúng cú pháp chưa chắc nối đúng thực thể. Trong môi trường đa nguồn, cần có **chiến lược định danh và phân giải thực thể (entity resolution)**:

- **Khóa định danh**: `order_id` có duy nhất toàn cầu hay chỉ trong từng `source_system`? Có cần cặp `(tenant_id, order_id)`?
- **Quan hệ nghiệp vụ**: một đơn có thể có nhiều đợt thanh toán, nhiều hóa đơn hoặc nhiều lần hoàn tiền; hai bản ghi `payment_id` khác nhau không nhất thiết xung đột.
- **Granularity (grain)**: bảng nguồn mô tả **dòng hàng**, **toàn đơn**, **đợt thanh toán** hay **lần quyết toán**?
- **Hợp nhất định danh**: khi khách hàng thay đổi mã, cần bảng ánh xạ có phiên bản và bằng chứng; không ghép tự động dựa vào tên gần giống.
- **Chất lượng khóa**: khóa NULL, trùng trong nguồn, bị đổi namespace hoặc không có chứng cứ ghép → **không đủ điều kiện xác minh**.

Ví dụ một đối tượng có `customer_id = C01` trong CRM và `member_id = M07` trong ứng dụng. Muốn so địa chỉ, phải có mapping C01 ↔ M07 đáng tin. Kết luận “địa chỉ xung đột” trước khi xác nhận mapping có thể tạo **FAIL giả** trên hai người khác nhau.

**Nguyên tắc an toàn:** khi ghép mơ hồ, lưu `ENTITY_MATCH_UNCERTAIN` và yêu cầu xác minh bổ sung. Không dùng phép ghép gần đúng làm ground truth nếu chưa có ngưỡng, phương pháp kiểm chứng và phê duyệt.

## 4. Cùng thuộc tính, cùng đơn vị và cùng ý nghĩa nghiệp vụ

Hai giá trị chỉ so sánh trực tiếp được khi nói về **cùng đại lượng**.

| Dữ liệu A | Dữ liệu B | Có thực sự xung đột? |
|---|---|---|
| `order_total_vnd = 200000` trước khuyến mại | `settled_amount_vnd = 180000` sau giảm giá | **Chưa chắc**; hai thuộc tính có nghĩa khác nhau |
| `weight_kg = 1.20` | `weight_g = 1200` | **Không**, nếu đã chuẩn hóa cùng đơn vị và thời điểm cân |
| `customer_address` trước chuyển nhà | `customer_address` sau chuyển nhà | **Không**, nếu hai khoảng hiệu lực khác nhau |
| `payment_status = PENDING` lúc 10:00 | `payment_status = PAID` lúc 10:05 | **Không**, nếu trạng thái chuyển hợp lệ theo thời gian |
| Hai `settled_amount_vnd` của cùng lần quyết toán, cùng mốc, đã phê duyệt nhưng khác nhau | — | **Ứng viên xung đột thực sự** |

Bước chuẩn hóa phải được mô tả rõ trong hợp đồng dữ liệu: **kiểu số, đơn vị, tỷ giá và mốc tỷ giá, vùng giờ, phiên bản danh mục, xử lý NULL, độ phân giải và dung sai**. Với tiền đã quyết toán theo số nguyên VND, phép so sánh bằng nhau có thể hợp lý; với cân nặng đo bằng hai thiết bị, cần dung sai đã được thống nhất.

**Không âm thầm biến đổi dữ liệu chỉ để khớp.** Chẳng hạn, đổi 1.200 kg thành 1.200 g do nghi sai đơn vị có thể tạo kết luận giả. Việc chuẩn hóa phải dựa trên metadata hoặc quy tắc chuyển đổi được phê duyệt và có dấu vết.

## 5. Hai trục thời gian trong xử lý xung đột

Một hệ thống có thể biết về cùng một giá trị ở những thời điểm khác nhau:

- **`event_at`**: thời điểm sự kiện nghiệp vụ xảy ra.
- **`valid_from`, `valid_to`**: khoảng mà giá trị tham chiếu có hiệu lực đối với đối tượng; dùng khoảng **[start, end)**.
- **`available_at`**: thời điểm chứng cứ trở nên quan sát được trong pipeline kiểm tra.
- **`evaluated_at` (as-of)**: thời điểm chụp ảnh dữ liệu để đưa ra kết luận.
- **`corrected_at`**: thời điểm chứng cứ được đính chính hoặc phát hành lại.

Ví dụ một nguồn cập nhật địa chỉ ngày 10/12, nguồn khác vẫn lưu địa chỉ ngày 09/12. Hai bản ghi có thể đều đúng nếu chúng mô tả hai thời kỳ khác nhau. Dùng giá trị **mới nhất hôm nay** để kiểm tra đơn hàng quá khứ có thể gây **bất đồng giả**.

Để tái lập một cuộc kiểm tra phát hành lúc **02:00 ngày 10/12/2026 (UTC+07)**, chỉ được dùng **chứng cứ đã hiện diện trước hoặc đúng thời điểm đó** và có hiệu lực đối với thời gian nghiệp vụ cần đánh giá. Chứng cứ xuất hiện lúc 03:00 không được dùng để làm lại một kết luận “as-of 02:00” mà không ghi phiên bản **RESTATED**.

**Bẫy look-ahead:** khi đánh giá lại một snapshot lịch sử bằng cơ sở dữ liệu hiện tại, biết rằng chứng từ sẽ tới lúc 03:00 là một kiến thức của tương lai. Ở 02:00 nên ghi **NO_TRUSTED_REFERENCE_AS_OF**, không tự tạo kết luận “có chứng từ muộn” từ dữ liệu mà hệ thống chưa biết lúc đó. Khi phát hành đánh giá mới lúc 03:00, có thể bổ sung `LATE_EVIDENCE_DISCOVERED` ở lịch sử xử lý.

## 6. Chọn nguồn có thẩm quyền theo từng thuộc tính

Không tồn tại một thứ tự ưu tiên duy nhất dùng được cho mọi loại dữ liệu. Một bảng **attribute authority matrix** có thể là:

| Thuộc tính | Nguồn ưu tiên khi đủ điều kiện | Nguồn hỗ trợ | Điều kiện cần kiểm tra |
|---|---|---|---|
| **Số tiền đã quyết toán** | Hệ thống quyết toán đã đối soát | ERP, ứng dụng bán hàng | Cùng giao dịch/đơn vị, APPROVED, độc lập, đúng mốc |
| **Trạng thái vận chuyển hiện tại** | Hệ thống theo dõi trạng thái vận chuyển có thẩm quyền | CRM, ứng dụng người mua | Mốc ghi nhận, khả năng cập nhật chậm, nguồn phát hành |
| **Địa chỉ giao hàng đã chọn cho đơn** | Snapshot địa chỉ được xác nhận tại lúc chốt đơn | Sổ địa chỉ hiện tại trong CRM | Địa chỉ hiện tại không tự thay thế địa chỉ lúc chốt |
| **Số cân bàn giao** | Biên bản cân đã hiệu chuẩn và xác nhận | Cân kho, nhãn vận đơn | Cùng bưu kiện/lần cân, đơn vị, dung sai |
| **Tên pháp lý của tổ chức** | Hồ sơ pháp lý có hiệu lực/nguồn có thẩm quyền theo phạm vi pháp lý | CRM, danh sách marketing | Hiệu lực, loại thực thể, hồ sơ thay đổi |

Các tiêu chí đánh giá nguồn:

1. **Authority (thẩm quyền)**: nguồn được giao chịu trách nhiệm cho **thuộc tính này** không?
2. **Independence/lineage**: nguồn có thực sự cung cấp chứng cứ độc lập, hay chỉ sao chép dữ liệu đích?
3. **Approval/quality**: chứng từ đã phê duyệt, có chữ ký, hiệu chuẩn hoặc quy trình kiểm soát phù hợp?
4. **Temporal alignment**: đúng thời gian hiệu lực và đúng snapshot?
5. **Coverage**: nguồn bao phủ bao nhiêu bản ghi, nhóm khách hàng hoặc loại giao dịch?
6. **Identity quality**: có thể ghép chắc chắn tới cùng một thực thể/lần sự kiện?
7. **Revocation/version**: chứng từ có bị hủy, thay thế hay mâu thuẫn với phiên bản khác?

**Số đông không thay thế thẩm quyền.** Hai bảng báo cáo cùng copy số tiền từ ERP không tạo thành “hai phiếu độc lập” để bác một chứng từ quyết toán đáng tin. Ngược lại, nếu **chính nguồn có thẩm quyền** chứa hai chứng từ APPROVED trái nhau, không được chọn tùy ý bản thuận tiện nhất.

## 7. Các chính sách xử lý xung đột thường gặp

| Chính sách | Khi có thể dùng | Rủi ro / điều kiện bổ sung |
|---|---|---|
| **Nguồn chuẩn theo thuộc tính** (*attribute authority*) | Chủ dữ liệu đã phê duyệt một nguồn đúng nghĩa nghiệp vụ | Nguồn chuẩn vẫn có thể sai hoặc có hai chứng từ trái nhau |
| **Phiên bản hiệu lực được xác định** | Nguồn có lịch sử thay đổi và quy tắc supersession rõ | Không lấy “dòng mới nhất” chỉ vì timestamp lớn hơn |
| **Đối chiếu độc lập / đồng thuận có trọng số** | Không có một chuẩn tuyệt đối, có nhiều nguồn độc lập được kiểm soát | Phải kiểm tra phụ thuộc nguồn, thiên lệch, độ phủ và cách tính mức tin cậy |
| **Quorum (đủ số nguồn đồng thuận)** | Có hợp đồng cho phép nhiều nguồn độc lập bỏ phiếu | Ba bản copy một upstream không tương đương ba nguồn độc lập |
| **Quy tắc suy ra có điều kiện** | Có công thức nghiệp vụ được phê duyệt, ví dụ tổng từng khoản sau giảm giá | Phải ghi đơn vị, điều kiện áp dụng và phiên bản công thức |
| **Manual review/exception** | Bằng chứng có thẩm quyền mâu thuẫn hoặc định danh mơ hồ | Cần SLA xử lý, người chịu trách nhiệm và audit |
| **UNKNOWN/quarantine** | Không thể xác minh an toàn mà quyết định ảnh hưởng lớn | Không coi UNKNOWN là PASS hoặc FAIL; cân nhắc giữ xử lý nghiệp vụ nhạy cảm |

**Không dùng `MAX`, `MIN`, `COALESCE` hay “last-write-wins” làm cơ chế giải quyết chính xác mặc định**. Những phép này có thể hữu ích trong tình huống cụ thể có hợp đồng rõ ràng, nhưng tự thân chúng không biết dữ liệu nào là sự thật.

### 7.1. Xử lý hai nguồn có thẩm quyền xung đột

Nếu một nguồn quyết toán phát hành hai chứng từ APPROVED cho cùng `order_id`, cùng lần quyết toán và cùng khoảng hiệu lực, nhưng giá trị khác nhau:

- Kiểm tra xem chứng từ sau có **tuyên bố thay thế/chỉnh sửa** chứng từ trước không; thông tin sửa phải được cơ quan/nguồn có thẩm quyền xác nhận.
- Nếu chỉ tồn tại song song và không có quan hệ thay thế, đánh dấu **REFERENCE_CONFLICT**.
- Đối chiếu định danh phiên thanh toán và tình trạng hoàn/điều chỉnh; có thể chúng thực ra mô tả **hai sự kiện khác nhau**.
- Khi chưa phân giải được, chấm **UNKNOWN** cho accuracy của số tiền; không chọn chứng từ khớp với dữ liệu đích để làm đẹp tỷ lệ.

Quy tắc này bảo vệ hệ thống khỏi một sai lầm phổ biến: **quyết định kết quả trước rồi tìm bằng chứng phù hợp sau**.

## 8. Ví dụ xuyên suốt: sáu đơn hàng và ba nguồn

Giả sử cần xác minh `settled_amount_vnd` trên **sáu đơn PAID** đã ghi nhận trong ngày 09/12/2026. Hợp đồng yêu cầu một số tiền **đã quyết toán** theo **VND**, đối chiếu với nguồn **SETTLEMENT** đã phê duyệt và độc lập. `evaluated_at` là **10/12/2026 02:00 +07**.

Các nguồn ERP và MERCHANT trong ví dụ này đều **sao chép từ một dịch vụ đơn hàng chung**, nên có thể hữu ích để phát hiện bất đồng nhưng **không phải hai chứng cứ độc lập** cho số tiền quyết toán.

| Đơn | Giá trị trong bảng cần kiểm tra | Chứng cứ từ SETTLEMENT | ERP / MERCHANT | Quyết định |
|---|---:|---|---|---|
| **O101** | 100.000 | 100.000, APPROVED, nhìn thấy trước 02:00 | 100.000 / 100.000 | **PASS** |
| **O102** | 200.000 | 180.000, APPROVED, nhìn thấy trước 02:00 | 200.000 / 200.000 | **FAIL**; có bất đồng nguồn |
| **O103** | 150.000 | Không có chứng cứ đủ điều kiện | 150.000 / 150.000 | **UNKNOWN**; hai bản copy không tạo ground truth |
| **O104** | 400.000 | Hai chứng từ APPROVED: **400.000 và 450.000** cùng hiệu lực | 400.000 / — | **UNKNOWN**; xung đột trong nguồn có thẩm quyền |
| **O105** | 510.000 | Chứng từ 500.000 chỉ xuất hiện **lúc 03:00**, sau as-of | 510.000 / — | **UNKNOWN** tại 02:00 |
| **O106** | 600.000 | 600.000, APPROVED, nhìn thấy trước 02:00 | 600.000 / — | **PASS** |

**Quan trọng về mẫu số và cách phân loại:**

- **Số đơn áp dụng:** 6.
- **PASS:** 2 (O101, O106).
- **FAIL:** 1 (O102).
- **UNKNOWN:** 3 (O103, O104, O105).
- **Số đơn có thể xác minh:** 2 + 1 = **3**.
- **Verified accuracy:** 2/3 = **66,67%**.
- **Verification coverage:** 3/6 = **50%**.
- **Có bất đồng giữa bản ghi đích và nguồn đã nhìn thấy, hoặc giữa các nguồn:** 2/6 = **33,33%** (O102, O104).
- **Có mâu thuẫn chưa giải quyết trong nguồn tham chiếu:** 1/6 = **16,67%** (O104).

Không được gộp **33,33% bất đồng nguồn** thành **33,33% dữ liệu sai**: O104 chưa đủ bằng chứng để phán đúng/sai. Đồng thời, **66,67%** chỉ là accuracy **trong ba đơn đã xác minh được**, không phải accuracy đã được chứng minh của cả sáu đơn.

Đối với O105, chứng từ xuất hiện 03:00 không được dùng để sửa trực tiếp kết luận 02:00. Có thể tạo kết quả mới **RESTATED** với `evaluated_at` và phiên bản chứng cứ mới, rồi so sánh hai lần công bố.

## 9. Thiết kế thuật toán hòa giải có thể giải thích

Một luồng xử lý có thể chia thành bảy bước:

~~~mermaid
flowchart TD
    A["Bản ghi đích + các quan sát từ nhiều nguồn"] --> B["Xác minh định danh, grain, thuộc tính và đơn vị"]
    B --> C{"Cùng đối tượng và thời gian?"}
    C -- "Không / mơ hồ" --> U["UNKNOWN + reason_code"]
    C -- "Có" --> D["Lọc chứng cứ đã hiện diện tại evaluated_at"]
    D --> E["Đánh giá approval, lineage, authority và hiệu lực"]
    E --> F{"Số giá trị distinct của nguồn chuẩn đủ điều kiện"}
    F -- "0" --> U
    F -- "Lớn hơn 1" --> R["REFERENCE_CONFLICT + REVIEW"]
    F -- "Đúng 1" --> G["So sánh với giá trị đích bằng policy đã chốt"]
    G --> H["PASS hoặc FAIL"]
    R --> I["Lưu kết quả và cảnh báo"]
    U --> I
    H --> I
    I --> J["Accuracy, coverage, disagreement và remediation"]
~~~

**Tách hai lớp kết quả:**

1. **Reference-resolution result**: `TRUSTED_UNIQUE`, `NO_TRUSTED_REFERENCE`, `REFERENCE_CONFLICT`, `ENTITY_UNCERTAIN`...
2. **Accuracy outcome**: `PASS`, `FAIL` hoặc `UNKNOWN` (có thể thêm `NOT_APPLICABLE` cho bản ghi ngoài tập).

Nhờ đó, một **bất đồng nguồn đã được giải quyết** không bị ghi nhầm thành UNKNOWN; đồng thời một **xung đột chứng cứ chưa giải quyết** không bị chấm FAIL của dữ liệu đích.

Tùy mức độ nhạy cảm, rule có thể **quarantine** bản ghi UNKNOWN hoặc phát hành dữ liệu kèm nhãn chưa xác minh; hành động này phải được người sở hữu nghiệp vụ phê duyệt, không được xem UNKNOWN = dữ liệu sai.

## 10. Thực hành PostgreSQL: tìm bất đồng và chấm accuracy

Truy vấn dưới đây minh họa **PostgreSQL** trên dữ liệu tự dựng. Các điều kiện chính:

- Đích là đơn PAID ngày **09/12/2026** theo giờ Việt Nam.
- Chỉ dùng chứng cứ `available_at <= evaluated_at` để kết luận tại **as-of 02:00 ngày 10/12**.
- Chứng cứ đủ làm chuẩn phải đến từ `SETTLEMENT`, đã `APPROVED`, độc lập với bảng đích và có hiệu lực khi sự kiện xảy ra.
- Nếu có **nhiều giá trị chuẩn khác nhau**, chấm `REFERENCE_CONFLICT`, không lấy một giá trị bằng `MIN` hay `MAX`.
- Bất đồng nguồn là **tín hiệu phụ**, phát hiện khi giá trị đích khác một nguồn đã nhìn thấy hoặc các nguồn có giá trị khác nhau; nó không mặc định là FAIL.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at
),
target_orders (order_id, event_at, amount_vnd, status) AS (
    VALUES
        ('O101', TIMESTAMPTZ '2026-12-09 10:00+07', 100000::numeric, 'PAID'),
        ('O102', TIMESTAMPTZ '2026-12-09 10:00+07', 200000::numeric, 'PAID'),
        ('O103', TIMESTAMPTZ '2026-12-09 10:00+07', 150000::numeric, 'PAID'),
        ('O104', TIMESTAMPTZ '2026-12-09 10:00+07', 400000::numeric, 'PAID'),
        ('O105', TIMESTAMPTZ '2026-12-09 10:00+07', 510000::numeric, 'PAID'),
        ('O106', TIMESTAMPTZ '2026-12-09 10:00+07', 600000::numeric, 'PAID')
),
evidence (
    evidence_id, order_id, source_system, lineage_group,
    amount_vnd, approval_status, independent_from_target,
    valid_from, valid_to, available_at
) AS (
    VALUES
        ('S101', 'O101', 'SETTLEMENT', 'PAYMENT', 100000::numeric, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E101', 'O101', 'ERP', 'ORDER_COPY', 100000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M101', 'O101', 'MERCHANT', 'ORDER_COPY', 100000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S102', 'O102', 'SETTLEMENT', 'PAYMENT', 180000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E102', 'O102', 'ERP', 'ORDER_COPY', 200000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M102', 'O102', 'MERCHANT', 'ORDER_COPY', 200000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('E103', 'O103', 'ERP', 'ORDER_COPY', 150000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('M103', 'O103', 'MERCHANT', 'ORDER_COPY', 150000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S104A', 'O104', 'SETTLEMENT', 'PAYMENT', 400000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('S104B', 'O104', 'SETTLEMENT', 'PAYMENT', 450000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E104', 'O104', 'ERP', 'ORDER_COPY', 400000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S105', 'O105', 'SETTLEMENT', 'PAYMENT', 500000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 03:00+07'),
        ('E105', 'O105', 'ERP', 'ORDER_COPY', 510000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),

        ('S106', 'O106', 'SETTLEMENT', 'PAYMENT', 600000, 'APPROVED', TRUE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('E106', 'O106', 'ERP', 'ORDER_COPY', 600000, 'APPROVED', FALSE,
         TIMESTAMPTZ '2026-12-09 00:00+07', TIMESTAMPTZ '2026-12-10 00:00+07',
         TIMESTAMPTZ '2026-12-10 01:00+07')
),
eligible AS (
    SELECT o.*
    FROM target_orders AS o CROSS JOIN params AS p
    WHERE o.status = 'PAID'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
),
reference_candidates AS (
    SELECT
        o.order_id, e.evidence_id, e.amount_vnd, e.available_at
    FROM eligible AS o
    JOIN evidence AS e ON e.order_id = o.order_id
    WHERE e.source_system = 'SETTLEMENT'
      AND e.approval_status = 'APPROVED'
      AND e.independent_from_target IS TRUE
      AND e.valid_from <= o.event_at
      AND (e.valid_to IS NULL OR o.event_at < e.valid_to)
),
reference_profile AS (
    SELECT
        o.order_id,
        COUNT(r.evidence_id) FILTER (
            WHERE r.available_at <= p.evaluated_at
              AND r.amount_vnd IS NOT NULL
        ) AS visible_reference_rows,
        COUNT(DISTINCT r.amount_vnd) FILTER (
            WHERE r.available_at <= p.evaluated_at
        ) AS distinct_reference_values,
        MIN(r.amount_vnd) FILTER (
            WHERE r.available_at <= p.evaluated_at
        ) AS single_value_candidate
    FROM eligible AS o
    CROSS JOIN params AS p
    LEFT JOIN reference_candidates AS r
      ON r.order_id = o.order_id
    GROUP BY o.order_id
),
visible_sources AS (
    SELECT
        o.order_id,
        COUNT(DISTINCT e.amount_vnd) AS distinct_visible_values,
        COALESCE(
            BOOL_OR(e.amount_vnd IS DISTINCT FROM o.amount_vnd)
                FILTER (WHERE e.evidence_id IS NOT NULL),
            FALSE
        ) AS differs_from_target
    FROM eligible AS o
    CROSS JOIN params AS p
    LEFT JOIN evidence AS e
      ON e.order_id = o.order_id
     AND e.approval_status = 'APPROVED'
     AND e.available_at <= p.evaluated_at
     AND e.valid_from <= o.event_at
     AND (e.valid_to IS NULL OR o.event_at < e.valid_to)
     AND e.amount_vnd IS NOT NULL
    GROUP BY o.order_id
),
classified AS (
    SELECT
        o.order_id, o.amount_vnd,
        CASE WHEN r.distinct_reference_values = 1
            THEN r.single_value_candidate ELSE NULL
        END AS verified_reference_vnd,
        (v.distinct_visible_values > 1 OR v.differs_from_target)
            AS source_disagreement,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN r.distinct_reference_values > 1 THEN 'UNKNOWN'
            WHEN r.distinct_reference_values = 0 THEN 'UNKNOWN'
            WHEN o.amount_vnd = r.single_value_candidate
                THEN 'PASS'
            ELSE 'FAIL'
        END AS accuracy_outcome,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'SOURCE_VALUE_MISSING'
            WHEN r.distinct_reference_values > 1 THEN 'REFERENCE_CONFLICT'
            WHEN r.distinct_reference_values = 0
                THEN 'NO_TRUSTED_REFERENCE_AS_OF'
            WHEN o.amount_vnd = r.single_value_candidate THEN 'MATCH'
            ELSE 'VALUE_MISMATCH'
        END AS reason_code
    FROM eligible AS o
    JOIN reference_profile AS r ON r.order_id = o.order_id
    JOIN visible_sources AS v ON v.order_id = o.order_id
)
SELECT
    order_id, amount_vnd, verified_reference_vnd,
    source_disagreement, accuracy_outcome, reason_code
FROM classified
ORDER BY order_id;
~~~

Kết quả mong đợi:

| order_id | verified_reference_vnd | source_disagreement | accuracy_outcome | reason_code |
|---|---:|---|---|---|
| O101 | 100000 | false | PASS | MATCH |
| O102 | 180000 | true | FAIL | VALUE_MISMATCH |
| O103 | NULL | false | UNKNOWN | NO_TRUSTED_REFERENCE_AS_OF |
| O104 | NULL | true | UNKNOWN | REFERENCE_CONFLICT |
| O105 | NULL | false | UNKNOWN | NO_TRUSTED_REFERENCE_AS_OF |
| O106 | 600000 | false | PASS | MATCH |

**Vì sao SQL không chọn giá trị bằng MIN trong O104?** `MIN` chỉ được dùng **sau khi** kiểm tra `COUNT(DISTINCT ...) = 1` để lấy lại giá trị duy nhất. Khi có hai giá trị khác nhau, `verified_reference_vnd` trả **NULL**. Nếu dùng `MIN` ngay từ đầu, kết quả sẽ âm thầm chọn 400.000 và chấm O104 PASS, che giấu mâu thuẫn chứng cứ.

**Giới hạn của ví dụ SQL:** giả định `order_id` trong bảng đích là duy nhất và cùng một lần quyết toán. Trong sản xuất, cần chứng minh điều đó hoặc mở rộng khóa sang `transaction_id/payment_attempt_id`; phải kiểm tra các chứng từ được APPROVED có **quan hệ supersession hợp lệ** trước khi xếp chúng ngang hàng. Bảng dữ liệu đích và chứng cứ phải được đọc từ **snapshot có thể tái lập**, thay vì cập nhật tại chỗ làm kết quả lịch sử thay đổi.

### 10.1. Tính các chỉ số có mẫu số rõ ràng

Giữ nguyên các CTE đến `classified` ở trên, rồi thay câu SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS applicable_orders,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE accuracy_outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE accuracy_outcome IN ('PASS', 'FAIL')
    ) AS verifiable,
    COUNT(*) FILTER (WHERE source_disagreement) AS disagreement_orders,
    COUNT(*) FILTER (
        WHERE reason_code = 'REFERENCE_CONFLICT'
    ) AS unresolved_reference_conflicts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE accuracy_outcome = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE accuracy_outcome IN ('PASS', 'FAIL')
            ), 0
        ), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE accuracy_outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS verification_coverage_pct
FROM classified;
~~~

Dữ liệu minh họa trả **6 đơn áp dụng, 2 PASS, 1 FAIL, 3 UNKNOWN, 3 verifiable, 2 bất đồng nguồn, 1 xung đột tham chiếu chưa giải quyết**; `verified_accuracy_pct = 66,67`, `verification_coverage_pct = 50,00`.

**Độ phủ thấp là vấn đề riêng:** sau khi thêm chứng cứ cho O103/O105 và giải quyết O104, tỷ lệ accuracy có thể đổi đáng kể mà **chất lượng dữ liệu đích không đổi**. Vì vậy dashboard phải luôn hiển thị số lượng có thể xác minh và UNKNOWN bên cạnh tỷ lệ PASS.

## 11. Thực hành Java 17: tránh ghi đè chứng cứ xung đột

Một lỗi phổ biến khi xử lý bằng Java là dùng `Map<orderId, Evidence>` rồi ghi đè bản trước bằng bản sau. Với O104, việc này sẽ làm mất một trong hai chứng từ APPROVED khác nhau. Thay vào đó, giữ **danh sách chứng cứ**, lọc theo as-of và thời gian hiệu lực, rồi đếm số giá trị phân biệt **trước khi** chọn tham chiếu.

Ví dụ Java 17 sau dùng cùng sáu đơn và dữ liệu nguồn ở mục 8:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;

public final class MultiSourceAccuracy {
    enum Outcome { PASS, FAIL, UNKNOWN }

    record Order(
        String orderId, BigDecimal settledAmount, Instant eventAt
    ) {}

    record Evidence(
        String evidenceId, String orderId, String source,
        String lineageGroup, BigDecimal amount, boolean approved,
        boolean independentFromTarget,
        Instant validFrom, Instant validTo, Instant availableAt
    ) {}

    record Check(Outcome outcome, String reason, boolean disagreement) {}

    static final Instant START = Instant.parse("2026-12-08T17:00:00Z");
    // 2026-12-09 00:00 +07
    static final Instant END = Instant.parse("2026-12-09T17:00:00Z");
    // 2026-12-10 00:00 +07
    static final Instant AS_OF = Instant.parse("2026-12-09T19:00:00Z");
    // 2026-12-10 02:00 +07
    static final Instant SEEN = Instant.parse("2026-12-09T18:00:00Z");
    // 2026-12-10 01:00 +07
    static final Instant AFTER_AS_OF =
        Instant.parse("2026-12-09T20:00:00Z");
    // 2026-12-10 03:00 +07

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Evidence evidence(
            String id, String orderId, String source,
            String lineage, String value,
            boolean independent, Instant availableAt) {
        return new Evidence(
            id, orderId, source, lineage, money(value),
            true, independent, START, END, availableAt);
    }

    static boolean visibleFor(
            Evidence e, Order o, Instant asOf) {
        return e.orderId().equals(o.orderId())
            && e.approved()
            && e.amount() != null
            && e.availableAt() != null
            && !e.availableAt().isAfter(asOf)
            && !o.eventAt().isBefore(e.validFrom())
            && (e.validTo() == null
                || o.eventAt().isBefore(e.validTo()));
    }

    static Check verify(
            Order order, List<Evidence> allEvidence, Instant asOf) {
        List<Evidence> visible = allEvidence.stream()
            .filter(e -> visibleFor(e, order, asOf))
            .toList();

        // Cùng giá trị số với BigDecimal có thể khác scale (1.0 / 1.00).
        Set<BigDecimal> allDistinct = visible.stream()
            .map(e -> e.amount().stripTrailingZeros())
            .collect(Collectors.toSet());

        // So cả giá trị đích với các nguồn, không chỉ giữa các nguồn.
        boolean disagreement = allDistinct.size() > 1
            || (order.settledAmount() != null
                && visible.stream().anyMatch(
                    e -> e.amount().compareTo(order.settledAmount()) != 0));

        Set<BigDecimal> trusted = visible.stream()
            .filter(e -> e.source().equals("SETTLEMENT"))
            .filter(Evidence::independentFromTarget)
            .map(e -> e.amount().stripTrailingZeros())
            .collect(Collectors.toSet());

        if (order.settledAmount() == null) {
            return new Check(
                Outcome.UNKNOWN, "SOURCE_VALUE_MISSING", disagreement);
        }
        if (trusted.size() > 1) {
            return new Check(
                Outcome.UNKNOWN, "REFERENCE_CONFLICT", disagreement);
        }
        if (trusted.isEmpty()) {
            return new Check(
                Outcome.UNKNOWN, "NO_TRUSTED_REFERENCE_AS_OF",
                disagreement);
        }

        BigDecimal reference = trusted.iterator().next();
        boolean match = order.settledAmount().compareTo(reference) == 0;
        return new Check(
            match ? Outcome.PASS : Outcome.FAIL,
            match ? "MATCH" : "VALUE_MISMATCH",
            disagreement);
    }

    public static void main(String[] args) {
        Instant event = Instant.parse("2026-12-09T03:00:00Z");
        // 2026-12-09 10:00 +07
        List<Order> orders = List.of(
            new Order("O101", money("100000"), event),
            new Order("O102", money("200000"), event),
            new Order("O103", money("150000"), event),
            new Order("O104", money("400000"), event),
            new Order("O105", money("510000"), event),
            new Order("O106", money("600000"), event)
        );

        List<Evidence> evidence = List.of(
            evidence("S101", "O101", "SETTLEMENT", "PAYMENT",
                "100000", true, SEEN),
            evidence("E101", "O101", "ERP", "ORDER_COPY",
                "100000", false, SEEN),
            evidence("M101", "O101", "MERCHANT", "ORDER_COPY",
                "100000", false, SEEN),

            evidence("S102", "O102", "SETTLEMENT", "PAYMENT",
                "180000", true, SEEN),
            evidence("E102", "O102", "ERP", "ORDER_COPY",
                "200000", false, SEEN),
            evidence("M102", "O102", "MERCHANT", "ORDER_COPY",
                "200000", false, SEEN),

            evidence("E103", "O103", "ERP", "ORDER_COPY",
                "150000", false, SEEN),
            evidence("M103", "O103", "MERCHANT", "ORDER_COPY",
                "150000", false, SEEN),

            evidence("S104A", "O104", "SETTLEMENT", "PAYMENT",
                "400000", true, SEEN),
            evidence("S104B", "O104", "SETTLEMENT", "PAYMENT",
                "450000", true, SEEN),
            evidence("E104", "O104", "ERP", "ORDER_COPY",
                "400000", false, SEEN),

            evidence("S105", "O105", "SETTLEMENT", "PAYMENT",
                "500000", true, AFTER_AS_OF),
            evidence("E105", "O105", "ERP", "ORDER_COPY",
                "510000", false, SEEN),

            evidence("S106", "O106", "SETTLEMENT", "PAYMENT",
                "600000", true, SEEN),
            evidence("E106", "O106", "ERP", "ORDER_COPY",
                "600000", false, SEEN)
        );

        long passed = 0, failed = 0, unknown = 0, disagreement = 0;
        for (Order order : orders) {
            Check check = verify(order, evidence, AS_OF);
            System.out.println(order.orderId() + " "
                + check.outcome() + " " + check.reason()
                + " disagreement=" + check.disagreement());
            if (check.disagreement()) disagreement++;
            switch (check.outcome()) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        long verifiable = passed + failed;
        String accuracy = verifiable == 0 ? "N/A"
            : String.format(Locale.ROOT, "%.2f%%",
                100.0 * passed / verifiable);
        String coverage = orders.isEmpty() ? "N/A"
            : String.format(Locale.ROOT, "%.2f%%",
                100.0 * verifiable / orders.size());

        System.out.printf(Locale.ROOT,
            "pass=%d fail=%d unknown=%d disagreement=%d "
            + "verified_accuracy=%s coverage=%s%n",
            passed, failed, unknown, disagreement, accuracy, coverage);
    }
}
~~~

Đầu ra tổng hợp mong đợi:

~~~text
O101 PASS MATCH disagreement=false
O102 FAIL VALUE_MISMATCH disagreement=true
O103 UNKNOWN NO_TRUSTED_REFERENCE_AS_OF disagreement=false
O104 UNKNOWN REFERENCE_CONFLICT disagreement=true
O105 UNKNOWN NO_TRUSTED_REFERENCE_AS_OF disagreement=false
O106 PASS MATCH disagreement=false
pass=2 fail=1 unknown=3 disagreement=2 verified_accuracy=66.67% coverage=50.00%
~~~

**Giới hạn của mã Java mẫu:** tất cả chứng cứ minh họa đều `approved=true`; ứng dụng thật phải xét **REVOKED/PENDING**, phiên bản, thuộc tính, đơn vị, `payment_attempt_id`, chất lượng định danh, chính sách supersession và hạn hiệu lực. `independentFromTarget` chỉ là cờ **đã được xác minh bởi quy trình provenance**, không phải một thuộc tính có thể tin ngay nếu nguồn tự điền.

Trong ví dụ, việc lọc ở as-of làm **O105 không thấy chứng từ 03:00**. Đây là chủ ý; khi chạy lại với as-of mới và nguồn dữ liệu tương ứng, kết quả có thể thay đổi, phải ghi phiên bản phát hành lại. Trong Java thật, nên tối ưu việc tìm chứng cứ theo `order_id` bằng index/map tới **danh sách** từng khóa, nhưng **không được làm mất nhiều chứng từ cùng khóa**.

## 12. Phân biệt hòa giải nguồn với xử lý lỗi dữ liệu

Khi phát hiện xung đột, cần tách các hành động:

| Tình huống | Outcome accuracy | Hành động phù hợp |
|---|---|---|
| Bản ghi đích khớp một tham chiếu đã xác minh duy nhất | PASS | Lưu bằng chứng, tiếp tục pipeline |
| Bản ghi đích khác tham chiếu đã xác minh duy nhất | FAIL | Cách ly dữ liệu dùng cho quyết định nhạy cảm; điều tra mapping, đơn vị, trạng thái giao dịch |
| Không có tham chiếu đủ điều kiện | UNKNOWN | Theo dõi thiếu chứng cứ, hỏi nguồn, chờ SLA hoặc review |
| Nhiều tham chiếu có thẩm quyền khác nhau | UNKNOWN + REFERENCE_CONFLICT | Mở incident với đơn vị sở hữu tham chiếu, không tự chọn |
| Có bất đồng nguồn nhưng đã giải quyết bằng policy | PASS hoặc FAIL tùy giá trị đích | Giữ flag bất đồng để điều tra nguồn lệch và cập nhật hệ thống sai |
| Nguồn chỉ đồng ý vì sao chép cùng upstream | UNKNOWN nếu không có chuẩn khác | Xác nhận lineage; không coi số đông là chứng cứ độc lập |

**Không tự động ghi đè dữ liệu gốc bằng giá trị “thắng cuộc”.** Nên lưu hai lớp:

- **Raw/source layer**: các giá trị và metadata nguyên bản để truy vết, điều tra.
- **Reconciled/canonical view**: giá trị được lựa chọn theo quy tắc đã phê duyệt, kèm `reference_id`, `resolution_policy_version`, trạng thái và thời gian áp dụng.

Khi lỗi được xác nhận, dùng quy trình sửa có **người duyệt, idempotency key, version và rollback**, đặc biệt với đơn hàng/tiền tệ. Một bản ghi sửa chỉ để làm đẹp dashboard có thể làm giảm tính chính xác thật của hệ thống.

## 13. Đo chất lượng nguồn và tiến độ giải quyết xung đột

Ngoài **verified accuracy**, nên giám sát thêm các chỉ số chuyên biệt:

| Chỉ số | Cách tính gợi ý | Cần chú ý |
|---|---|---|
| **Source disagreement rate** | Số đối tượng có giá trị đích khác nguồn nhìn thấy hoặc các nguồn khác nhau / số đối tượng có ít nhất một nguồn quan sát ngoài bản ghi đích | Trong ví dụ O102/O104 có bất đồng; thiếu nguồn đối chiếu phải xử lý riêng |
| **Unresolved reference conflict count** | Số đối tượng có nhiều chứng cứ **đủ điều kiện làm chuẩn** nhưng chưa phân giải | Không đồng nghĩa số dòng FAIL |
| **Verified accuracy** | PASS / (PASS + FAIL) | Chỉ trên đối tượng đã có chứng cứ chấp nhận được |
| **Verification coverage** | (PASS + FAIL) / (PASS + FAIL + UNKNOWN) | Coverage thấp không thể suy accuracy toàn bộ |
| **No-trusted-reference rate** | Số đối tượng thiếu bằng chứng đủ điều kiện / số đối tượng phải có bằng chứng | Nêu rõ mốc as-of và SLA chứng từ |
| **Entity-resolution failure rate** | Số đối tượng ghép không chắc chắn / số đối tượng cố gắng đối chiếu | Phân nhóm theo hệ thống, phiên bản khóa |
| **Time-to-resolution** | Thời gian từ khi finding được ghi nhận đến khi được chốt | Phân biệt chờ nguồn, điều tra và đã sửa |

**Lưu ý mẫu số:** bảng ví dụ báo **2/6 bất đồng nguồn** vì cả sáu đơn đều có ít nhất một nguồn ngoài bản ghi đích được quan sát tại as-of. Trong một hệ thống lớn, nếu chỉ 20% đối tượng có nguồn khác để so sánh, thì `disagreement_rate` trên nhóm đủ nguồn cần hiển thị cùng **source-comparison coverage**. Không dùng mẫu số toàn bộ rồi che thiếu nguồn so sánh.

Nên phân nhóm theo **nguồn, thuộc tính, trạng thái đối tượng, loại khách hàng, cửa sổ thời gian, phiên bản schema và nguồn tham chiếu**. Một nguồn bị trễ đồng bộ có thể gây spike consistency mà chưa làm accuracy thay đổi. Ngược lại, một lỗi chung upstream có thể làm consistency cao nhưng accuracy thấp.

## 14. Quản trị xung đột trong pipeline có phiên bản

Một hồ sơ `dq_conflict_finding` có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `finding_id, run_id, subject_key, attribute_name` | Sự cố và thuộc tính bị tranh chấp |
| `source_system, evidence_id, source_lineage_id` | Nguồn, chứng cứ và quan hệ phụ thuộc |
| `raw_value_ref, normalized_value_ref, unit` | Giá trị gốc/chuẩn hóa và đơn vị (tránh log dữ liệu nhạy cảm) |
| `valid_from/to, available_at, evaluated_at` | Thời gian hiệu lực và thời điểm được quan sát |
| `authority_policy_version, rule_version` | Quy tắc chọn nguồn và so sánh |
| `reference_resolution_state, accuracy_outcome` | Phân biệt xung đột tham chiếu với PASS/FAIL |
| `reason_code, severity, owner, review_status` | Lý do, tác động, người xử lý |
| `chosen_reference_id, rationale, approved_by` | Chứng cứ cuối cùng và lý do lựa chọn nếu đã giải quyết |
| `data_snapshot_id, result_version, supersedes_result` | Tái lập lịch sử và lần phát hành lại |

Quy trình xử lý điển hình:

1. **Phát hiện** nhiều giá trị cho cùng entity/attribute và cùng thời gian hiệu lực.
2. **Đối chiếu danh tính và đơn vị**; loại các “xung đột” giả do nhầm grain hoặc cách biểu diễn.
3. **Kiểm tra provenance** và phát hiện những nguồn chỉ là bản copy.
4. **Áp dụng chính sách authority** và xác định chứng cứ đủ điều kiện làm chuẩn.
5. **Giải quyết hoặc chuyển review** nếu chứng cứ chuẩn xung đột; có SLA và chủ sở hữu rõ ràng.
6. **Chấm accuracy** của dữ liệu đích nếu và chỉ nếu có tham chiếu đã được chốt.
7. **Ghi kết quả và phát hành** có phiên bản; cảnh báo/tạm giữ dữ liệu tùy mức độ rủi ro.
8. **Theo dõi sau sửa**: xem discrepancy, tỷ lệ UNKNOWN và incident lặp lại.

Đối với dữ liệu tài chính, không nên tự động phát hành một `canonical_amount` còn tranh chấp vào hệ thống chi trả. Với dữ liệu nghiên cứu/analytics ít nhạy cảm, có thể phát hành các giá trị kèm **cờ chưa giải quyết và mô tả nguồn**, miễn là người sử dụng hiểu giới hạn.

## 15. Các sai lầm dễ mắc

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| “Hai nguồn khác nhau thì có một dòng sai” | Có thể hai nguồn mô tả hai thời điểm/định nghĩa khác nhau | Căn chỉnh entity, attribute, time, unit |
| “Nguồn nào cập nhật mới nhất thì đúng” | Chứng từ mới có thể đến muộn hoặc bị sửa sai | Dùng thời gian hiệu lực, approval và version |
| “Hai nguồn đồng ý thắng một nguồn” | Hai nguồn có thể cùng copy một upstream | Kiểm tra lineage và tính độc lập |
| “Chọn MIN/MAX để hết xung đột” | Che chứng cứ trái nhau, có thể sai tiền | Xác minh policy và cơ chế supersession |
| “JOIN nhiều chứng từ rồi COUNT là số đơn” | Nhân bản đơn trong mẫu số | Gom theo subject key, kiểm tra một tham chiếu xác định |
| “Bằng chứng không có nghĩa là dữ liệu FAIL” | Thổi phồng lỗi accuracy | Dùng UNKNOWN, theo dõi coverage |
| “Có chứng từ 03:00 để đánh giá as-of 02:00” | Look-ahead, mất khả năng tái lập | Giữ snapshot và phát hành RESTATED |
| “Xung đột nguồn chuẩn nhưng chọn số trùng đích” | Làm đẹp KPI, không giải quyết sự thật | REFERENCE_CONFLICT + review |
| “Giải quyết xung đột là ghi đè dữ liệu nguồn” | Mất provenance, khó rollback | Bảo tồn raw, dùng canonical view có phiên bản |
| “Verified accuracy cao thì hệ thống đã chính xác” | Thiếu độ phủ, có thể thiên lệch mẫu | Báo cả accuracy, coverage, cỡ mẫu và phương pháp chọn |
| “Một policy nguồn chuẩn dùng được cho mọi thuộc tính” | Nguồn thẩm quyền về trạng thái có thể không đúng về số tiền | Authority matrix theo từng thuộc tính |
| “Trường khớp định dạng nghĩa là chính xác” | Validity chỉ kiểm tra quy tắc miền/biểu diễn | Accuracy cần bằng chứng về sự thật tham chiếu |

## 16. Bài tập thực hành

Hệ thống logistics nhận ba nguồn cân nặng bưu kiện:

- **WMS**: cân nặng do kho lưu.
- **CARRIER**: phiếu cân của đơn vị vận chuyển; chỉ có thể dùng làm chứng cứ tham chiếu khi **APPROVED**, đã hiệu chuẩn và cùng lần bàn giao.
- **REPORT**: một bản sao tự động của WMS.

Hợp đồng cho phép dung sai **0,05 kg** khi so WMS với CARRIER đã xác minh; trạng thái xác minh tính theo snapshot lúc **12:00 ngày 10/12/2026**.

| Bưu kiện | WMS (kg) | CARRIER (kg) | REPORT (kg) | Trạng thái/chú thích của CARRIER |
|---|---:|---:|---:|---|
| S1 | 1,20 | 1,22 | 1,20 | APPROVED, hiệu chuẩn, đúng lần bàn giao |
| S2 | 2,00 | 2,10 | 2,00 | APPROVED, hiệu chuẩn, đúng lần bàn giao |
| S3 | 3,50 | — | 3,50 | Không có chứng từ |
| S4 | 4,00 | 4,00 và 4,30 | 4,00 | Hai phiếu APPROVED cùng hiệu lực, chưa có quan hệ thay thế |
| S5 | 5,00 | 5,02 | 5,00 | Phiếu APPROVED nhưng chỉ xuất hiện **13:00** |
| S6 | 6,00 | 6,04 | 6,00 | Phiếu PENDING lúc 12:00 |

**Yêu cầu**

1. Từng bưu kiện S1–S6 có outcome PASS, FAIL hay UNKNOWN tại 12:00? Nêu lý do.
2. S2 có WMS và REPORT cùng số 2,00; tại sao vẫn có thể FAIL khi CARRIER ghi 2,10?
3. Với S4, có thể chọn 4,00 vì trùng với WMS và REPORT không? Vì sao?
4. Tính **verified accuracy** và **verification coverage** tại 12:00.
5. Tại sao không dùng phiếu CARRIER xuất hiện 13:00 để thay đổi âm thầm bản công bố lúc 12:00?
6. Nêu ít nhất **bảy trường** bắt buộc trong hợp đồng nguồn tham chiếu và quy trình giải quyết xung đột.
7. Nếu WMS có các bản ghi cho cùng `shipment_id` nhưng khác lần bàn giao, muốn đối chiếu chính xác cần bổ sung khóa nào?
8. Gợi ý quy trình xử lý khi một phiếu đã APPROVED bị thu hồi hoặc có quyết định supersede chính thức.

### Đáp án gợi ý

1. **S1 PASS** vì \(|1,20-1,22|=0,02\le0,05\). **S2 FAIL** vì \(|2,00-2,10|=0,10>0,05\). **S3 UNKNOWN** vì không có tham chiếu. **S4 UNKNOWN** vì hai chứng từ có thẩm quyền xung đột. **S5 UNKNOWN** tại 12:00 vì chứng từ chưa hiện diện. **S6 UNKNOWN** vì phiếu PENDING.
2. REPORT được copy từ WMS, nên WMS và REPORT **không tạo hai quan sát độc lập**. Theo hợp đồng, CARRIER được thẩm định là tham chiếu cho lần cân bàn giao.
3. **Không**: WMS/REPORT là hai biểu diễn cùng upstream. Phải xác minh hai phiếu CARRIER, lịch sử thay thế hoặc đưa vào review; không chọn theo giá trị thuận tiện.
4. Có **2 bưu kiện có thể xác minh**, gồm 1 PASS và 1 FAIL: **accuracy = 1/2 = 50%**, **coverage = 2/6 = 33,33%**.
5. Phải giữ snapshot và kết quả cũ. Khi nhận chứng từ mới, có thể chạy lại với as-of mới, tạo **result_version / RESTATED** và nêu lý do.
6. Ví dụ: `subject_key`, `attribute_name`, `unit`, `evidence_id`, `source_system`, `lineage_id`, `approval_status`, `valid_from/to`, `available_at`, `independence`, `policy_version`, `approved_by`, `resolution_status`.
7. Thêm **handover_id / weigh_event_id** hoặc khóa xác định chính xác lần bàn giao/cân. Chỉ có `shipment_id` có thể ghép nhầm hai lượt cân hợp lệ.
8. Đánh dấu chứng từ **REVOKED/SUPERSEDED** theo chính sách, giữ lịch sử và hiệu lực, chọn phiên bản thay thế nếu đã được phê duyệt; tính lại các bản ghi bị ảnh hưởng và phát hành kết quả mới với dấu vết review.

## 17. Ghi nhớ

- **Bất đồng nguồn** không tự chứng minh dữ liệu sai; **xung đột chứng cứ có thẩm quyền** cần được giải quyết trước khi chấm accuracy.
- Luôn xác minh **cùng thực thể, cùng thuộc tính, cùng đơn vị và cùng thời gian hiệu lực** trước khi kết luận.
- Một nguồn chuẩn phải được chọn theo **từng thuộc tính và điều kiện chứng cứ**. Không lấy số đông, thời điểm cập nhật mới nhất hoặc MAX/MIN làm đáp án mặc định.
- Khi thiếu hoặc có mâu thuẫn giữa các chứng cứ đủ tin cậy, chấm **UNKNOWN**, lưu lý do và độ phủ; không tạo PASS/FAIL giả.
- SQL/Java phải giữ **mọi chứng cứ**, phát hiện nhiều giá trị chuẩn khác nhau và chấm theo **as-of snapshot** có thể tái lập.
- Để quản trị vận hành, lưu **lineage, reference_id, rule_version, resolution_policy, owner, review status và result version**, đồng thời đo riêng accuracy, coverage và bất đồng nguồn.

Trong **DATA_QUALITY**, xử lý xung đột tốt không chỉ tạo ra một giá trị “cuối cùng”; nó tạo ra **một quyết định có căn cứ**, giải thích được nguồn nào đáng tin, giá trị nào chưa chắc chắn, ai có quyền giải quyết và thời điểm kết luận có hiệu lực. Cách tiếp cận này hỗ trợ đánh giá chính xác, kiểm soát tính nhất quán, phát hiện sai lệch, xử lý bản ghi lỗi và giám sát pipeline dựa trên bằng chứng thay vì phỏng đoán.
