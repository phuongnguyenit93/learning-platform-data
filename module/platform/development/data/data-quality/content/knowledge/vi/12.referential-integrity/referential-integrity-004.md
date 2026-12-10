# Kiểm tra phụ thuộc hàm và tổ hợp giá trị không nhất quán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phụ thuộc hàm (functional dependency, FD)** dạng `X → Y` và điều kiện một tập dữ liệu vi phạm FD; phân biệt FD với **khóa duy nhất**, **khóa ngoại** và kiểm tra giá trị hợp lệ riêng lẻ.
2. Xác định **khóa quyết định (determinant)**, thuộc tính phụ thuộc, **grain, tenant, snapshot, phiên bản và thời điểm hiệu lực** của một ràng buộc nghiệp vụ trước khi kiểm tra.
3. Phát hiện nhóm cùng `X` nhưng có nhiều `Y` khác nhau, đồng thời tách **khóa thiếu**, **giá trị phụ thuộc chưa xác định**, **dữ liệu lịch sử hợp lệ** và **mâu thuẫn thực sự**.
4. Thiết kế danh mục **tổ hợp giá trị được phép** theo điều kiện và thời gian; kiểm tra những cặp/trạng thái hợp lệ riêng rẽ nhưng **không hợp lệ khi xuất hiện cùng nhau**.
5. Triển khai **PostgreSQL** và **Java 17+** để lập nhóm, đếm giá trị mâu thuẫn, kiểm tra quan hệ, lưu bằng chứng và tính chỉ số chất lượng có mẫu số minh bạch.
6. Vận hành quy tắc kiểm tra toàn vẹn liên kết trong **DATA_QUALITY**: data profiling, rule versioning, cảnh báo, cách ly có chọn lọc, xác minh nguồn có thẩm quyền và kiểm tra lại sau sửa.

**Bối cảnh:** Đây là bài thuộc chương **Toàn vẹn liên kết** của module **DATA_QUALITY**. Module đánh giá chất lượng dữ liệu trên sáu chiều **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra kiểu hay định dạng. Người học thực hành profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Phụ thuộc hàm và tổ hợp giá trị liên quan đến **logic giữa các thuộc tính**, nhiều khi không thể phát hiện bằng `NOT NULL`, regex hay foreign key đơn lẻ.

## 1. Tình huống: mọi mã đều hợp lệ nhưng dữ liệu vẫn mâu thuẫn

Một kho fulfillment lưu một dòng cho **mỗi yêu cầu thực hiện đơn hàng** trong một snapshot đã chốt. Các trường minh họa:

- `tenant_id`: không gian định danh của khách hàng doanh nghiệp.
- `fulfillment_id`: ID bản ghi fulfillment.
- `warehouse_id`: kho xử lý với các yêu cầu giao vận chuyển.
- `warehouse_home_region`: vùng **quản lý hành chính của kho**, được quy định mỗi kho có **một vùng** trong snapshot này; không phải vùng đích giao hàng.
- `fulfillment_method`: `SHIP`, `PICKUP` hoặc `DIGITAL`.
- `fulfillment_status`: trạng thái của nhánh fulfillment.

| `row_id` | Tenant | Fulfillment | Warehouse | Home region | Method | Status |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | A | F-001 | W-01 | NORTH | SHIP | IN_TRANSIT |
| 2 | A | F-002 | W-01 | NORTH | SHIP | DELIVERED |
| 3 | A | F-003 | W-02 | SOUTH | SHIP | IN_TRANSIT |
| 4 | A | F-004 | W-02 | CENTRAL | SHIP | DELIVERED |
| 5 | B | F-005 | W-02 | CENTRAL | SHIP | DELIVERED |
| 6 | A | F-006 | W-03 | `NULL` | SHIP | PENDING |
| 7 | A | F-007 | `NULL` | `NULL` | PICKUP | COLLECTED |
| 8 | A | F-008 | `NULL` | `NULL` | PICKUP | IN_TRANSIT |
| 9 | A | F-009 | `NULL` | `NULL` | DIGITAL | PROVISIONED |

Giả sử nghiệp vụ đã phê duyệt:

1. Trong **cùng tenant và cùng snapshot**, một `warehouse_id` dùng cho luồng `SHIP` chỉ thuộc **một `warehouse_home_region`**. Ký hiệu: `(tenant_id, warehouse_id) → warehouse_home_region`.
2. `PICKUP` chỉ dùng các trạng thái `PENDING`, `READY_FOR_PICKUP`, `COLLECTED` hoặc `CANCELLED`; `IN_TRANSIT` thuộc luồng `SHIP`.

Ta quan sát:

- **Hàng 3 và 4**: cùng `(A,W-02)` nhưng có `SOUTH` và `CENTRAL`. Đây là **bằng chứng xung đột FD** theo hợp đồng hiện tại.
- **Hàng 5** không làm tăng xung đột của kho `W-02` thuộc tenant A vì khóa quyết định **bao gồm tenant**.
- **Hàng 6**: kho `W-03` có region `NULL`. Đây là **chưa đủ dữ kiện/thiếu giá trị phụ thuộc**, không chứng minh W-03 phải thuộc một vùng cụ thể.
- **Hàng 7**: thiếu warehouse không nhất thiết sai vì `PICKUP` có thể không dùng kho vận chuyển trong mô hình này.
- **Hàng 8**: `PICKUP` và `IN_TRANSIT` đều là **giá trị thuộc miền hợp lệ khi xét riêng**, nhưng **tổ hợp không được phép** theo bảng trạng thái nghiệp vụ.
- **Hàng 9**: `DIGITAL + PROVISIONED` là tổ hợp hợp lệ nếu chính sách hiện hành cho phép.

**Không thể kết luận tự động** hàng 3 hay hàng 4 là giá trị region sai. Có thể lịch sử kho chuyển vùng nhưng mô hình thiếu mốc hiệu lực; có thể dữ liệu nguồn sai; cũng có thể tên thuộc tính thực sự là *destination region* và FD đặt ra ban đầu sai. Trước khi sửa dữ liệu, phải xác minh định nghĩa và nguồn có thẩm quyền.

## 2. Phụ thuộc hàm X → Y là gì?

Trong mô hình quan hệ, **`X → Y`** nghĩa là: **hai bộ dữ liệu có cùng giá trị ở tất cả thuộc tính của `X` phải có cùng giá trị ở tất cả thuộc tính của `Y`**, trong **phạm vi và ngữ nghĩa** đã quy định.

Với quan hệ `R` và hai bộ `t₁`, `t₂`:

\[
\forall t_1,t_2\in R:
\quad t_1[X]=t_2[X]\;\Longrightarrow\;t_1[Y]=t_2[Y].
\]

Ở ví dụ:

```text
(tenant_id, warehouse_id) -> warehouse_home_region

Hai fulfillment SHIP cùng tenant A và cùng W-01:
    NORTH và NORTH  => không thấy xung đột.

Hai fulfillment SHIP cùng tenant A và cùng W-02:
    SOUTH và CENTRAL => thấy xung đột.
```

FD là **quy tắc của miền nghiệp vụ và mô hình dữ liệu**, không phải một “quy luật” cứ quan sát nhiều dòng giống nhau là chắc chắn đúng. Nếu mọi kho trong mẫu thử đều có một vùng, phép đo mới chứng minh **chưa quan sát được vi phạm**, không chứng minh FD đúng với mọi dữ liệu ở mọi thời điểm.

### 2.1. Khóa quyết định và thuộc tính phụ thuộc

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `X` — determinant | Tập thuộc tính dùng xác định giá trị khác | `(tenant_id, warehouse_id)` |
| `Y` — dependent | Thuộc tính phải ổn định khi `X` không đổi | `warehouse_home_region` |
| Scope | Giới hạn không gian/phiên bản kiểm tra | Cùng snapshot, chỉ `SHIP` |
| Temporal policy | Quy tắc hiệu lực theo thời gian | Kho có thể đổi vùng giữa các version |
| Null policy | Quyết định khi một vế thiếu dữ liệu | Tách `INCOMPLETE_KEY` và `MISSING_DEPENDENT` |
| Evidence | Những dòng xác nhận sự mâu thuẫn | `row_id` 3 và 4, `SOUTH` so với `CENTRAL` |

**Khóa quyết định có thể là tổ hợp.** Nếu `warehouse_id=W-02` được phép dùng lại giữa tenant A và B, quy tắc `warehouse_id → warehouse_home_region` **không đúng** trên toàn kho đa tenant. Cần giữ `tenant_id` trong determinant.

### 2.2. FD khác khóa duy nhất

Giả sử bảng `fulfillment_snapshot` có 100 dòng từ cùng kho W-01 và cùng region NORTH. Điều đó **không vi phạm FD** vì cùng `X` thì `Y` vẫn nhất quán. Chúng là **100 fulfillment khác nhau**.

- **Uniqueness**: một bộ khóa `K` được xuất hiện tối đa **một dòng** theo grain.
- **FD**: một bộ giá trị `X` có thể xuất hiện **nhiều dòng**, nhưng tất cả phải đồng ý về `Y`.
- Nếu `K` thật sự là **candidate key** của quan hệ, về mặt logic `K` quyết định các thuộc tính khác trong cùng quan hệ. Chiều ngược lại **không đúng**: `X → Y` không buộc `X` là khóa duy nhất.

Vì vậy, không dùng `COUNT(*) > 1` để kết luận vi phạm FD. Điều quan trọng là **bao nhiêu giá trị `Y` khác nhau trong cùng `X`**.

### 2.3. FD khác khóa ngoại và kiểm tra membership

Một **foreign key** kiểm tra rằng giá trị con tham chiếu đến **một khóa cha tồn tại** trong nguồn quan hệ được định nghĩa. Ví dụ `warehouse_id` của fulfillment có tồn tại trong bảng `warehouses` không.

FD `(tenant_id,warehouse_id) → warehouse_home_region` kiểm tra **sự nhất quán của thuộc tính region trên các dòng**. Hai kiểm tra không thay thế nhau:

- Mọi fulfillment có warehouse ID tồn tại trong bảng cha **nhưng** bảng đích chứa hai region khác nhau cho cùng kho: FK có thể PASS, FD FAIL.
- Các dòng fulfillment cùng ghi region NORTH, FD không thấy xung đột **nhưng** `warehouse_id` không tồn tại trong danh mục kho: FD không thấy mâu thuẫn, FK FAIL.
- Danh mục kho có vùng EAST còn mọi fulfillment ghi NORTH: FD trong bảng fulfillment **có thể không FAIL**, nhưng **đối chiếu accuracy/consistency với nguồn có thẩm quyền** phát hiện giá trị lệch.

**Bài học:** FD chủ yếu đo **tính nhất quán quan hệ giữa thuộc tính**, FK đo **tính tồn tại của quan hệ tham chiếu**, uniqueness đo **cardinality**, còn accuracy cần bằng chứng độc lập về giá trị thực tế.

## 3. Những FD dễ bị xác định sai

| FD đề xuất | Có thể phù hợp khi… | Có thể sai khi… |
| --- | --- | --- |
| `(tenant_id, warehouse_id) → home_region` | Kho có một vùng quản lý tại snapshot, cùng loại kho | Kho ảo liên vùng, hoặc vùng đích giao hàng chứ không phải vùng quản lý |
| `(country_code, locale, reference_version) → country_display_name` | Một nhãn theo locale và version | Bỏ locale, cùng mã có nhiều tên theo ngôn ngữ |
| `(tenant_id, order_id) → customer_id` | Bảng đơn hiện hành có một chủ đơn | Dữ liệu lưu lịch sử chuyển chủ đơn hoặc ID được dùng lại |
| `(product_id, price_list_version, currency, sales_channel) → list_price` | Bảng giá một mức tại một phiên bản/kênh | Có giá theo bậc số lượng, khu vực hoặc thời điểm mà khóa bỏ sót |
| `(employee_id, as_of) → department_id` | Mỗi nhân viên chỉ một phòng quản lý tại một thời điểm | Kiêm nhiệm nhiều đơn vị hoặc mô hình nhiều vai trò |
| `customer_id → shipping_address` | Hiếm khi là quy tắc hợp lý ở toàn bộ lịch sử | Một khách có nhiều địa chỉ, nhiều đơn và đổi địa chỉ |

**Khả năng phản ví dụ** là cách nhanh để kiểm tra chất lượng định nghĩa. Hãy hỏi chủ sở hữu: “Có thể có hai dòng với cùng `X` mà `Y` khác nhau **nhưng vẫn đúng nghiệp vụ** không?”. Nếu câu trả lời là có, cần mở rộng determinant, giới hạn phạm vi, chuyển sang **FD có điều kiện** hoặc bỏ rule.

### 3.1. FD có điều kiện

Một FD có thể chỉ đúng khi thỏa predicate:

```text
Nếu fulfillment_method = SHIP
và warehouse_id khác NULL
và snapshot đã chốt:
    (tenant_id, warehouse_id) -> warehouse_home_region
```

Điều đó khác câu “mọi bản ghi của mọi phương thức phải có `warehouse_home_region`”. Với `PICKUP` hay `DIGITAL`, kho có thể không áp dụng. Khi đo, phải ghi rõ:

1. Tập `target_rows`.
2. Tập `applicable_rows` (ở đây là `SHIP`).
3. Tập `eligible_rows` có đầy đủ determinant.
4. Tập còn thiếu dependent, không đủ kết luận.
5. Nhóm determinant có đủ bằng chứng so sánh.

### 3.2. FD theo thời gian và phiên bản

Kho W-02 có thể thuộc NORTH trước 01/12 và CENTRAL từ 01/12. Nếu bảng lưu **lịch sử**, việc thấy cả NORTH và CENTRAL cho W-02 **không tự chứng minh lỗi**.

Có ít nhất ba cách thiết kế:

- **Current snapshot:** kiểm tra `(tenant_id,warehouse_id) → home_region` trong **một snapshot hiện hành**.
- **Versioned dictionary:** kiểm tra `(tenant_id,warehouse_id,reference_version) → home_region`.
- **Temporal reference:** xác định `home_region` tại `event_at` theo khoảng `[valid_from,valid_to)` và phiên bản được hệ thống biết tại `as_of`.

Nếu dữ liệu có sửa hồi tố, nên quản lý thêm **recorded time**:

```text
business/effective time:
    valid_from <= event_at < valid_to

recorded/as-of time:
    recorded_from <= as_of < recorded_to
```

Trong đó `valid_to`/`recorded_to` có thể `NULL` biểu diễn biên mở theo contract. Không so giá trị lịch sử năm trước với **chỉ trạng thái vùng của kho hôm nay** rồi gắn mismatch. Nếu hai phiên bản tham chiếu cùng hợp lệ tại một `event_at` và `as_of`, phải trả **`AMBIGUOUS_REFERENCE`**, không tự chọn `MIN` hay `MAX`.

## 4. Logic của một tổ hợp giá trị không nhất quán

Một tổ hợp không nhất quán xảy ra khi **từng giá trị có thể hợp lệ riêng lẻ**, nhưng **sự xuất hiện đồng thời** không phù hợp với quy trình hoặc quan hệ tham chiếu đã được phê duyệt.

Giả sử chính sách fulfillment v3:

| `fulfillment_method` | Những `fulfillment_status` được phép |
| --- | --- |
| `SHIP` | `PENDING`, `IN_TRANSIT`, `DELIVERED`, `CANCELLED` |
| `PICKUP` | `PENDING`, `READY_FOR_PICKUP`, `COLLECTED`, `CANCELLED` |
| `DIGITAL` | `PENDING`, `PROVISIONED`, `CANCELLED` |

Kiểm tra riêng từng cột chỉ xác minh `method∈{SHIP,PICKUP,DIGITAL}` và `status∈{PENDING,IN_TRANSIT,...}`. Nó **không** bắt được `PICKUP + IN_TRANSIT`. Phải kiểm tra **cặp** theo tập quan hệ cho phép.

Ký hiệu:

\[
(\text{method},\text{status})\in A_v,
\]

với `A_v` là tập những cặp được phê duyệt trong **phiên bản chính sách `v`**, và có thể có khoảng thời gian hiệu lực.

### 4.1. Quy tắc tổ hợp không phải FD

Với `SHIP` có thể có trạng thái `PENDING`, `IN_TRANSIT` và `DELIVERED` tại các fulfillment khác nhau. Vì vậy **`fulfillment_method → fulfillment_status` không đúng**. Nhưng tổ hợp `SHIP + COLLECTED` vẫn có thể bị cấm.

Đây là điểm phân biệt cốt lõi:

- **FD:** `X` quyết định **một giá trị `Y`** trong phạm vi quy tắc.
- **Allowed combination:** một `X` có thể đi cùng **nhiều giá trị `Y`**, nhưng **chỉ những cặp thuộc tập cho phép**.
- **Cross-field invariant:** quan hệ như `delivered_at >= shipped_at`, không phải FD hay bảng cặp; phải dùng phép so điều kiện.
- **FK tổng hợp:** một cặp `(method,status)` có thể được kiểm tra bằng quan hệ tham chiếu có khóa tổng hợp, hoặc bằng rule engine nếu chính sách phụ thuộc thời điểm/tenant/version.

### 4.2. Tổ hợp còn phụ thuộc phạm vi

Một bảng chính sách đơn giản gồm method–status chỉ phù hợp khi mọi tenant và kỳ dùng cùng workflow. Trong thực tế có thể cần:

```text
(tenant_id, business_process, method, status, policy_version,
 valid_from, valid_to, jurisdiction)
```

Ví dụ:

- Tenant đặc biệt cho phép `PICKUP + RESERVED`.
- Luồng hoàn hàng có trạng thái `RETURNING` mà đơn giao thường không dùng.
- Quy trình có `PARTIALLY_DELIVERED` khi một fulfillment gồm nhiều kiện hàng.
- Mã `IN_TRANSIT` ở dịch vụ này có nghĩa vận chuyển, nhưng ở dịch vụ khác là chuyển nội bộ giữa kho.

**Không xây bảng cặp cho phép từ đúng tập dữ liệu đang kiểm tra rồi coi mọi cặp đã thấy là hợp lệ.** Làm vậy khiến các tổ hợp sai đang tồn tại trở thành “chuẩn” theo vòng lặp. Danh mục cần chủ sở hữu, thời điểm hiệu lực, approval và kiểm soát thay đổi.

## 5. Từ data profiling đến quy tắc có căn cứ

Trước khi áp quy tắc, hãy profiling:

1. Đếm tỷ lệ `NULL` hoặc khóa thiếu của `tenant_id`, `warehouse_id`, `home_region` theo method.
2. Xác định **số giá trị region khác nhau trên mỗi `(tenant,warehouse)`** và tập giá trị gây xung đột.
3. Đếm những tổ hợp `fulfillment_method × fulfillment_status` thực tế, kèm nguồn, phiên bản producer và partition.
4. Kiểm tra sự thay đổi theo `snapshot_id`/`event_at` để phân biệt cập nhật có hiệu lực với mâu thuẫn cùng thời điểm.
5. Đối chiếu với **chính sách đã được duyệt**, không biến giá trị thường gặp thành luật.
6. Đánh giá những nhóm có nhiều dòng do `JOIN` một-nhiều: một kết quả join lặp không tự chứng minh bảng gốc vi phạm FD.

Một SQL profiling tổ hợp:

```sql
SELECT
    fulfillment_method,
    fulfillment_status,
    COUNT(*) AS row_count,
    COUNT(DISTINCT tenant_id) AS distinct_tenants
FROM fulfillment_snapshot
WHERE snapshot_id = 'fulfillment-20261210-1200'
GROUP BY fulfillment_method, fulfillment_status
ORDER BY row_count DESC, fulfillment_method, fulfillment_status;
```

**Kết quả phổ biến không nhất thiết đúng.** Nếu workflow phát hành phiên bản mới, một tổ hợp chỉ xuất hiện sau thời điểm phát hành có thể hợp lệ; còn nếu producer lỗi hàng loạt, tổ hợp sai có thể rất phổ biến. Profiling giúp **đặt câu hỏi** và xác định phạm vi, không thay thế phê duyệt rule.

## 6. Thiết kế kết quả kiểm tra có trạng thái rõ ràng

Thay vì kết quả boolean `is_valid`, hãy dùng các outcome:

| Outcome | Điều kiện | Hướng xử lý |
| --- | --- | --- |
| `FD_CONFLICT` | Một determinant có ít nhất hai giá trị dependent **khác nhau đã quan sát**, đủ căn cứ so | Điều tra các hàng và nguồn có thẩm quyền |
| `FD_NO_CONFLICT_OBSERVED` | Các hàng đủ dữ liệu cùng determinant có cùng dependent | Không thấy xung đột trong snapshot; **không chứng minh đúng thực tế** |
| `SINGLE_OBSERVATION` | Chỉ có một bản ghi cho determinant | Không có cặp so để phát hiện xung đột |
| `INCOMPLETE_DETERMINANT` | Thiếu một phần `X` | Chuyển rule completeness/khóa, không tự ghép null |
| `INCOMPLETE_DEPENDENT` | Thiếu `Y`, chưa thể khẳng định cả nhóm nhất quán | Đếm riêng; nếu đã thấy hai `Y` khác nhau vẫn báo xung đột đã quan sát |
| `ALLOWED_COMBINATION` | Cặp/trạng thái nằm trong policy được duyệt, đúng hiệu lực | PASS theo rule tổ hợp |
| `DISALLOWED_COMBINATION` | Cặp đủ dữ liệu, mã thuộc domain, policy đã chốt nhưng cặp bị cấm | Lưu bằng chứng và review |
| `UNKNOWN_CODE` | Một mã method/status không thuộc miền được phê duyệt | Chuyển rule validity/schema mapping |
| `AMBIGUOUS_POLICY` | Nhiều dòng policy cùng có hiệu lực cho cùng cặp khi contract yêu cầu duy nhất | Xử lý chất lượng nguồn quy tắc |
| `POLICY_NOT_READY` | Không có policy có thẩm quyền ở cutoff | Chưa đủ căn cứ; retry/escalate |
| `NOT_APPLICABLE` | Rule không áp dụng cho method/snapshot đã chọn | Không đưa vào mẫu số so được |
| `EVALUATION_ERROR` | Lỗi hệ thống kiểm tra, truy vấn, parser hoặc quyền truy cập | Báo lỗi vận hành, không gắn lỗi nghiệp vụ |

Khi một nhóm có `Y` = NORTH, SOUTH, `NULL`, ta **đã có bằng chứng FD_CONFLICT** từ NORTH/SOUTH, đồng thời còn có **thiếu dependent**. Kết quả có thể gồm `primary_outcome=FD_CONFLICT` và `reason_flags=["CONFLICTING_Y","MISSING_Y"]`. Nếu chỉ có NORTH và `NULL` thì chưa có bằng chứng hai giá trị mâu thuẫn, nhưng **không** được coi nhóm đã kiểm chứng đầy đủ.

### 6.1. Tập so được và mẫu số

Với nhóm `g` gồm những dòng có determinant hợp lệ, định nghĩa:

- `n_g`: tổng số dòng trong nhóm.
- `m_g`: số dòng thiếu dependent.
- `d_g`: số giá trị dependent **khác nhau và không null** trong nhóm.

Một nhóm **vi phạm FD quan sát được** khi `d_g > 1`. Một nhóm **đủ dữ liệu để xét toàn nhóm** khi `m_g=0`; nếu `n_g=1` chỉ có một quan sát, không thể phát hiện mâu thuẫn giữa hai dòng.

Chỉ số gợi ý:

\[
\text{FD conflict groups}=\sum_g \mathbb{1}(d_g>1).
\]

\[
\text{Complete comparable groups}=
\sum_g\mathbb{1}(n_g\ge2\land m_g=0).
\]

\[
\text{FD conflict rate on complete comparable groups}
=\frac{\#\{g:d_g>1,\ n_g\ge2,\ m_g=0\}}
{\#\{g:n_g\ge2,\ m_g=0\}}.
\]

**Quan trọng:** Các nhóm `d_g>1` dù còn dòng thiếu `Y` vẫn phải báo **xung đột quan sát được**; đồng thời chỉ số “trên nhóm hoàn toàn đủ dữ kiện” **không** bao gồm nhóm thiếu dependent. Không dùng tỷ lệ trên các nhóm hoàn toàn đầy đủ để che trường hợp xung đột khác.

Ngoài số nhóm, nên báo:

- **Affected rows:** số dòng thuộc nhóm có xung đột đã quan sát (đo phạm vi ảnh hưởng, **không** khẳng định mọi dòng đều sai).
- **Missing determinant rows / missing dependent rows:** số chưa thể đối chiếu đầy đủ.
- **Comparison coverage:** nhóm có ít nhất hai quan sát và đủ dependent / toàn bộ nhóm determinant hợp lệ.
- **Disallowed combination rate:** `disallowed / (allowed + disallowed)` trên các dòng có policy áp dụng, mã hợp lệ và đủ dữ kiện.
- **Reference/policy readiness:** tỷ lệ dòng/kỳ được đánh giá với bản chính sách đã chốt.

Nếu mẫu số 0, tỷ lệ nên là **`NULL` / không đủ căn cứ**, không mặc định 0% lỗi hay 100% đạt.

## 7. Bằng chứng vi phạm ở cấp nhóm và cấp bản ghi

Với FD, đơn vị mâu thuẫn tự nhiên là **một nhóm cùng determinant**, không phải một dòng riêng lẻ:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.FULFILLMENT.WAREHOUSE_HOME_REGION_FD",
  "rule_version": "1.0.0",
  "dimension": "CONSISTENCY",
  "dataset": "fulfillment_snapshot",
  "snapshot_id": "fulfillment-20261210-1200",
  "scope_type": "DETERMINANT_GROUP",
  "scope_key": {
    "tenant_id": "A",
    "warehouse_id": "W-02"
  },
  "applicability": "fulfillment_method = SHIP",
  "group_size": 2,
  "distinct_known_region_count": 2,
  "observed_values": ["SOUTH", "CENTRAL"],
  "evidence_row_refs": ["row-3", "row-4"],
  "outcome": "FD_CONFLICT",
  "reason_code": "MULTIPLE_HOME_REGIONS_FOR_WAREHOUSE",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "owner": "warehouse-master-data",
  "remediation_state": "NEEDS_REVIEW"
}
```

Với cặp giá trị không hợp lệ, đơn vị sự cố thường là **một dòng**:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.FULFILLMENT.METHOD_STATUS_ALLOWED",
  "rule_version": "3.0.0",
  "dimension": "CONSISTENCY",
  "scope_type": "ROW",
  "scope_key": {
    "tenant_id": "A",
    "fulfillment_id": "F-008"
  },
  "source_row_ref": "row-8",
  "observed": {
    "fulfillment_method": "PICKUP",
    "fulfillment_status": "IN_TRANSIT"
  },
  "policy_version": "fulfillment-v3",
  "outcome": "DISALLOWED_COMBINATION",
  "reason_code": "METHOD_STATUS_PAIR_NOT_APPROVED",
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "fulfillment-domain",
  "remediation_state": "OPEN"
}
```

**Không tự suy ra hàng 3 hoặc hàng 4 là “bản ghi cần xóa”.** Một FD conflict chứng minh **có ít nhất một bất đồng về giá trị**, không chỉ ra bên nào đúng. Bằng chứng phải giữ **tất cả giá trị khác nhau, khóa quyết định, số dòng và nguồn tham chiếu**. Với dữ liệu cá nhân, không log thô tên, địa chỉ hoặc số định danh; dùng `row_ref`/`evidence_ref` bảo mật.

## 8. PostgreSQL: mô hình bảng bài thực hành

Giả sử hai bảng dữ liệu và danh mục policy có cấu trúc:

```text
fulfillment_snapshot(
    row_id BIGINT,
    snapshot_id TEXT,
    source_system TEXT,
    tenant_id TEXT,
    fulfillment_id TEXT,
    fulfillment_method TEXT,
    fulfillment_status TEXT,
    warehouse_id TEXT,
    warehouse_home_region TEXT,
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ
)

allowed_fulfillment_status(
    policy_version TEXT,
    fulfillment_method TEXT,
    fulfillment_status TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    approved_at TIMESTAMPTZ
)

fulfillment_policy_manifest(
    policy_version TEXT,
    status TEXT,             -- FINALIZED, DRAFT, REVOKED
    published_at TIMESTAMPTZ
)
```

**Giả định bắt buộc:**

- `snapshot_id` cố định, có thể tái hiện; `available_at <= as_of` nghĩa là dòng đã khả dụng tại cutoff.
- Mỗi dòng là **một fulfillment riêng**. Cùng warehouse xuất hiện ở nhiều dòng là bình thường; không phải duplicate fulfillment.
- Rule FD chỉ áp dụng cho `fulfillment_method='SHIP'`. `warehouse_home_region` là vùng quản lý của kho, **không phải** vùng đích giao hàng.
- `tenant_id` là một phần determinant; không so kho của tenant khác dù cùng chuỗi ID.
- Bảng policy có chủ sở hữu, version/hiệu lực/approval đáng tin. Nếu chính sách của một tenant khác, mở rộng khóa bảng policy theo tenant hoặc phạm vi có căn cứ.
- PostgreSQL dùng `TIMESTAMPTZ` để so instant; các mốc kỳ nghiệp vụ cần quy tắc vùng giờ riêng.

### 8.1. SQL phát hiện FD conflict và thiếu dependent

```sql
-- PostgreSQL: một nhóm cho mỗi (tenant_id, warehouse_id).
WITH scoped AS (
    SELECT *
    FROM fulfillment_snapshot
    WHERE snapshot_id = 'fulfillment-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND fulfillment_method = 'SHIP'
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND warehouse_id IS NOT NULL AND BTRIM(warehouse_id) <> ''
),
fd_groups AS (
    SELECT
        tenant_id,
        warehouse_id,
        COUNT(*) AS group_size,
        COUNT(DISTINCT
            NULLIF(BTRIM(warehouse_home_region), '')
        ) AS distinct_known_region_count,
        COUNT(*) FILTER (
            WHERE warehouse_home_region IS NULL
               OR BTRIM(warehouse_home_region) = ''
        ) AS missing_dependent_rows,
        ARRAY_AGG(DISTINCT warehouse_home_region)
            FILTER (
                WHERE warehouse_home_region IS NOT NULL
                  AND BTRIM(warehouse_home_region) <> ''
            ) AS observed_regions
    FROM eligible
    GROUP BY tenant_id, warehouse_id
),
classified AS (
    SELECT g.*,
        CASE
            WHEN distinct_known_region_count > 1
                THEN 'FD_CONFLICT'
            WHEN missing_dependent_rows > 0
                THEN 'INCOMPLETE_DEPENDENT'
            WHEN group_size = 1
                THEN 'SINGLE_OBSERVATION'
            ELSE 'FD_NO_CONFLICT_OBSERVED'
        END AS fd_outcome
    FROM fd_groups AS g
)
SELECT
    tenant_id,
    warehouse_id,
    group_size,
    distinct_known_region_count,
    missing_dependent_rows,
    observed_regions,
    fd_outcome
FROM classified
ORDER BY
    CASE WHEN fd_outcome = 'FD_CONFLICT' THEN 0 ELSE 1 END,
    group_size DESC, tenant_id, warehouse_id;
```

**Diễn giải:**

1. `scoped` lọc snapshot và phương thức áp dụng **trước khi nhóm**. Nếu nhóm toàn bộ lịch sử hoặc nhiều snapshot, một kho đổi vùng đúng nghiệp vụ giữa hai thời điểm sẽ thành conflict giả.
2. `eligible` chỉ gồm dòng có đủ `tenant_id` và `warehouse_id`; dòng thiếu determinant được đo ở rule khác, **không** dồn mọi `NULL` vào một nhóm.
3. `COUNT(DISTINCT ...)` bỏ qua null. Query chủ động đo **`missing_dependent_rows`** để tránh trả PASS khi một dòng có region còn dòng khác thiếu. `BTRIM` được dùng để nhận diện giá trị rỗng theo giả định này; danh mục chuẩn hóa vùng phải có version và xử lý whitespace/case thống nhất khi triển khai.
4. `distinct_known_region_count > 1` phát hiện **mâu thuẫn đã quan sát**, dù nhóm còn có dòng thiếu region. Vì đã thấy hai giá trị khác nhau, thiếu thông tin không xóa bỏ bằng chứng xung đột.
5. `SINGLE_OBSERVATION` không phải FAIL, nhưng cũng không đủ cặp dòng để kiểm nghiệm tính ổn định của `Y`.
6. `ARRAY_AGG(DISTINCT...)` chỉ cung cấp mẫu **tập giá trị phụ thuộc đã quan sát**; với vùng rất đa dạng hoặc dữ liệu nhạy cảm, nên lưu danh sách giới hạn và liên kết `evidence_ref` để tránh phình log.

**Chú ý về chuẩn hóa:** `COUNT(DISTINCT NULLIF(BTRIM(region),''))` xem `' NORTH '` và `'NORTH'` là cùng region **theo chính sách trim của ví dụ**. Mảng `observed_regions` đang giữ **chuỗi gốc**, có thể hiển thị cả hai biến thể; nếu triển khai thực tế, nên bổ sung cột canonical region được tính **cùng phép chuẩn hóa có version**, đồng thời giữ raw value để điều tra. Không tự xóa dấu, đổi case hoặc thay mã vùng nếu chưa có contract.

### 8.2. Báo cáo số dòng thiếu determinant

```sql
SELECT
    COUNT(*) AS applicable_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR warehouse_id IS NULL
           OR BTRIM(warehouse_id) = ''
    ) AS incomplete_determinant_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND warehouse_id IS NOT NULL
          AND BTRIM(warehouse_id) <> ''
    ) AS eligible_rows
FROM fulfillment_snapshot
WHERE snapshot_id = 'fulfillment-20261210-1200'
  AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
  AND fulfillment_method = 'SHIP';
```

Nếu `warehouse_id` trống ở luồng `SHIP`, có thể còn vi phạm completeness có điều kiện. Tuy nhiên nó không phải **FD conflict** do chưa xác định được determinant. Hai rule có thể liên quan nhưng cần có **mã lỗi/mẫu số riêng**.

### 8.3. SQL tính chỉ số FD theo nhóm

Sử dụng `fd_groups` và `classified` từ truy vấn 8.1 (giữ nguyên các CTE, thay `SELECT` cuối):

```sql
SELECT
    COUNT(*) AS eligible_determinant_groups,
    COUNT(*) FILTER (
        WHERE group_size >= 2
          AND missing_dependent_rows = 0
    ) AS complete_comparable_groups,
    COUNT(*) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
    ) AS observed_conflict_groups,
    COUNT(*) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
          AND missing_dependent_rows = 0
    ) AS conflict_groups_complete,
    COUNT(*) FILTER (
        WHERE missing_dependent_rows > 0
    ) AS groups_with_missing_dependent,
    COALESCE(SUM(group_size) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
    ), 0) AS rows_in_conflicting_groups,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE fd_outcome = 'FD_CONFLICT'
              AND missing_dependent_rows = 0
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE group_size >= 2
                  AND missing_dependent_rows = 0
            ), 0
        ), 2
    ) AS fd_conflict_rate_complete_pct
FROM classified;
```

**Chỉ số `rows_in_conflicting_groups` là số dòng nằm trong nhóm có xung đột**, không chứng minh mọi dòng đó sai và không tương đương số dòng “nên xóa”. Một nhóm 10 fulfillment có 9 dòng NORTH, 1 dòng SOUTH: ít nhất một giá trị/quan hệ sai theo FD, nhưng chưa đủ bằng chứng kết luận dòng SOUTH hay chín dòng NORTH cần sửa.

**Không nhầm mẫu số:** `fd_conflict_rate_complete_pct` dùng các **nhóm có ít nhất hai dòng và không thiếu dependent**. Các nhóm `FD_CONFLICT` còn thiếu dependent vẫn nằm trong `observed_conflict_groups` nhưng không vào tỷ lệ theo nhóm hoàn chỉnh. Dashboard phải hiện đồng thời cả count xung đột, coverage và số thiếu dữ liệu.

## 9. PostgreSQL: kiểm tra tổ hợp method–status qua policy có hiệu lực

Đối chiếu được thực hiện ở **cấp dòng**. Một cặp chỉ được gọi là **bị cấm** nếu bảng chính sách **đã được phê duyệt, có đủ phạm vi và đúng phiên bản**. Lưu `event_at` để tra khoảng hiệu lực; `as_of` để bảo đảm không dùng policy được công bố sau lần đánh giá.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'fulfillment-v3'::text AS policy_version
),
scoped AS (
    SELECT f.*
    FROM fulfillment_snapshot AS f
    CROSS JOIN params AS p
    WHERE f.snapshot_id = 'fulfillment-20261210-1200'
      AND f.available_at <= p.as_of
),
evaluated AS (
    SELECT
        f.*,
        policy.policy_ready,
        candidates.allowed_row_count,
        CASE
            WHEN NOT policy.policy_ready
                THEN 'POLICY_NOT_READY'
            WHEN f.fulfillment_method IS NULL
              OR BTRIM(f.fulfillment_method) = ''
              OR f.fulfillment_status IS NULL
              OR BTRIM(f.fulfillment_status) = ''
              OR f.event_at IS NULL
                THEN 'INCOMPLETE_INPUT'
            WHEN f.fulfillment_method NOT IN (
                'SHIP', 'PICKUP', 'DIGITAL'
            ) OR f.fulfillment_status NOT IN (
                'PENDING', 'IN_TRANSIT', 'DELIVERED',
                'CANCELLED', 'READY_FOR_PICKUP',
                'COLLECTED', 'PROVISIONED'
            )
                THEN 'UNKNOWN_CODE'
            WHEN candidates.allowed_row_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN candidates.allowed_row_count = 0
                THEN 'DISALLOWED_COMBINATION'
            ELSE 'ALLOWED_COMBINATION'
        END AS combination_outcome
    FROM scoped AS f
    CROSS JOIN params AS p
    CROSS JOIN LATERAL (
        SELECT EXISTS (
            SELECT 1
            FROM fulfillment_policy_manifest AS m
            WHERE m.policy_version = p.policy_version
              AND m.status = 'FINALIZED'
              AND m.published_at <= p.as_of
        ) AS policy_ready
    ) AS policy
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS allowed_row_count
        FROM allowed_fulfillment_status AS a
        WHERE a.policy_version = p.policy_version
          AND a.fulfillment_method = f.fulfillment_method
          AND a.fulfillment_status = f.fulfillment_status
          AND a.approved_at <= p.as_of
          AND a.valid_from <= f.event_at
          AND (
              a.valid_to IS NULL
              OR f.event_at < a.valid_to
          )
    ) AS candidates ON true
)
SELECT
    row_id, tenant_id, fulfillment_id,
    fulfillment_method, fulfillment_status,
    policy_ready, allowed_row_count, combination_outcome
FROM evaluated
ORDER BY combination_outcome, tenant_id, row_id;
```

**Điểm cần hiểu:**

1. `CROSS JOIN LATERAL` kiểm tra **trạng thái sẵn sàng của policy**; chỉ khi policy đã `FINALIZED` mới được kết luận cặp bị cấm. Trong hệ thống thật, manifest cần chứng minh **bao phủ mọi method/status áp dụng**, không chỉ tồn tại một dòng metadata.
2. `LEFT JOIN LATERAL` với `COUNT(*)` cho đúng **một hàng số lượng ứng viên** mỗi fulfillment, tránh nhân bản dòng khi policy có bản ghi chồng lấn.
3. Nếu `allowed_row_count > 1`, kết quả `AMBIGUOUS_POLICY` vì contract giả định đúng một định nghĩa cho cùng cặp ở thời điểm đánh giá. Không dùng `LIMIT 1` để âm thầm chọn bản đầu tiên.
4. Nếu `allowed_row_count=0`, mã method/status đã thuộc miền hợp lệ nhưng **cặp không nằm trong bảng cho phép**: `DISALLOWED_COMBINATION` theo chính sách hiện hành.
5. Các mã mới chưa có trong danh mục v3 nên trả `UNKNOWN_CODE`, không gán ngay `DISALLOWED` trước khi xác định có phát hành schema/policy mới hay không.
6. `INCOMPLETE_INPUT` tách trường hợp thiếu status/method/event time. `NULL` không được biến thành một cặp “bị cấm” mà không có tiền đề so sánh.

**Giới hạn cần nói rõ:** Query dùng một `policy_version` cố định cho mọi tenant trong snapshot và một manifest `FINALIZED`. Nếu nhiều chính sách có hiệu lực đồng thời theo tenant/kênh/địa phương hoặc cần tái hiện policy đã biết tại cutoff cũ, phải mở rộng khóa, thêm lịch sử recorded time và giải quyết mâu thuẫn version. Không áp dụng truy vấn này như công thức chung cho mọi domain.

### 9.1. Kiểm tra policy bị chồng lấn

Nếu bảng cho phép một cặp giống nhau có nhiều khoảng thời gian, những khoảng đó phải **không chồng lấn** khi contract chỉ cho một định nghĩa hoạt động:

```sql
SELECT
    a.policy_version,
    a.fulfillment_method,
    a.fulfillment_status,
    a.valid_from AS a_from,
    b.valid_from AS b_from
FROM allowed_fulfillment_status AS a
JOIN allowed_fulfillment_status AS b
  ON b.policy_version = a.policy_version
 AND b.fulfillment_method = a.fulfillment_method
 AND b.fulfillment_status = a.fulfillment_status
 AND b.valid_from > a.valid_from
WHERE a.valid_from < COALESCE(
    b.valid_to, 'infinity'::timestamptz
)
  AND b.valid_from < COALESCE(
    a.valid_to, 'infinity'::timestamptz
);
```

Ví dụ này tìm **một số dạng** chồng lấn giữa hai khoảng khác `valid_from`. Hai bản cùng `valid_from` hoặc có khóa version/recorded time phức tạp có thể bị bỏ lọt; production nên có **ID dòng policy** để so mọi cặp khác ID và kiểm tra `valid_from < valid_to` riêng. Với PostgreSQL có thể dùng **range types** và exclusion constraint phù hợp để ngăn khoảng hiệu lực chồng nhau tại điểm ghi.

## 10. Phụ thuộc hàm bậc cao và tổ hợp nhiều trường

### 10.1. Phụ thuộc hàm nhiều cột ở cả hai vế

Ký hiệu `(tenant_id, product_id, price_version) → (currency, tax_class)` nghĩa là hai dòng có cùng bộ determinant phải cùng **cả currency và tax_class**. Khi triển khai, không nên chỉ tạo hai rule độc lập nếu tổ chức cần một kết luận tổng hợp về bộ thuộc tính, nhưng vẫn nên ghi **field nào lệch** để xử lý.

Ví dụ SQL đếm số bộ giá trị dependent khác nhau trên cùng `X`:

```sql
SELECT
    tenant_id, product_id, price_version,
    COUNT(DISTINCT (currency, tax_class))
        AS distinct_dependent_tuples
FROM product_reference_snapshot
WHERE snapshot_id = 'catalog-20261210-v1'
  AND tenant_id IS NOT NULL
  AND product_id IS NOT NULL
  AND price_version IS NOT NULL
  AND currency IS NOT NULL
  AND tax_class IS NOT NULL
GROUP BY tenant_id, product_id, price_version
HAVING COUNT(DISTINCT (currency, tax_class)) > 1;
```

Đây là ví dụ cho **một bảng khác được đặt tên để minh họa schema nghiệp vụ**, không phải bảng có sẵn trong bài thực hành. Nếu một dependent bị `NULL`, truy vấn lọc nó đi nên **chỉ phát hiện xung đột trên phần đủ dữ kiện**; phải bổ sung rule thiếu dependent riêng và báo coverage để không che vấn đề.

### 10.2. Không nhầm FD với quan hệ một–nhiều được phép

Một đơn có nhiều dòng sản phẩm:

```text
order_id = O-01 -> sku = P-100
order_id = O-01 -> sku = P-200
```

Không có lý do áp `order_id → sku` nếu mỗi đơn được phép có nhiều sản phẩm. Ràng buộc hợp lý có thể là:

- `(order_id, line_id) → sku` trong một snapshot.
- `order_id → customer_id` **nếu** chủ đơn ổn định trong scope.
- `order_line.order_id` tham chiếu tới `orders.order_id` (foreign key), không phải FD giữa `order_id` và `sku`.

Nếu dữ liệu bị nhân bản sau `JOIN` với bảng dòng hàng, đếm `COUNT(*)` trên join có thể tăng dù không có FD conflict. Kiểm tra ở grain gốc, hoặc chuẩn hóa lại dataset theo hợp đồng trước khi đo.

### 10.3. Tổ hợp giá trị đa chiều

Một quy tắc có thể cần:

```text
(country, service_type, fulfillment_method, status, policy_version)
```

Trong đó một cặp method–status được phép tại Việt Nam nhưng bị hạn chế ở khu vực khác. Có thể kiểm tra bằng **tập khóa tham chiếu composite** có hiệu lực. Nếu nguồn policy chỉ chứa các cặp có thể dùng trong một thị trường cụ thể, không được **mặc định** mọi cặp không thấy ở đó đều sai ở tất cả thị trường.

Với bảng quy tắc nhiều chiều, không nên ghép bằng chuỗi đơn giản `country || '-' || method`: các thành phần có thể chứa dấu phân cách và tạo collision. Dùng **khóa nhiều cột có kiểu** hoặc canonical encoding có chiều dài/escaping và version.

## 11. Java 17+: nhóm theo determinant và kiểm tra cặp trạng thái

Ví dụ Java dưới đây mô phỏng một snapshot fulfillment đã chốt. Nó không tự sửa dữ liệu mà trả **kết quả FD cấp nhóm** và **kết quả tổ hợp cấp dòng**. Các giá trị trống và trường phụ thuộc thiếu được phân loại riêng. Trong production, policy phải đến từ nguồn được duyệt, có version, thời gian hiệu lực và manifest.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class ReferentialQualityRules {
    record Row(
        long rowId,
        String tenantId,
        String fulfillmentId,
        String method,
        String status,
        String warehouseId,
        String homeRegion
    ) {}

    record WarehouseKey(String tenantId, String warehouseId) {}

    enum FdOutcome {
        FD_CONFLICT,
        INCOMPLETE_DEPENDENT,
        SINGLE_OBSERVATION,
        FD_NO_CONFLICT_OBSERVED
    }

    enum CombinationOutcome {
        POLICY_NOT_READY,
        INCOMPLETE_INPUT,
        UNKNOWN_CODE,
        DISALLOWED_COMBINATION,
        ALLOWED_COMBINATION
    }

    record FdResult(
        WarehouseKey determinant,
        FdOutcome outcome,
        int groupSize,
        int knownRegionCount,
        int missingDependentRows,
        List<String> observedRegions,
        List<Long> evidenceRowIds
    ) {}

    record ComboResult(
        long rowId,
        String method,
        String status,
        CombinationOutcome outcome,
        String policyVersion
    ) {}

    record Summary(
        List<FdResult> fdResults,
        List<Long> incompleteDeterminantRows,
        List<ComboResult> combinationResults
    ) {}

    static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static List<FdResult> checkWarehouseFd(
        List<Row> rows,
        List<Long> incompleteKeyRowIds
    ) {
        Map<WarehouseKey, List<Row>> byWarehouse = new HashMap<>();
        for (Row row : rows) {
            if (!"SHIP".equals(row.method())) {
                continue; // Rule FD không áp dụng cho PICKUP/DIGITAL.
            }
            if (missing(row.tenantId()) || missing(row.warehouseId())) {
                incompleteKeyRowIds.add(row.rowId());
                continue;
            }
            WarehouseKey key = new WarehouseKey(
                row.tenantId(), row.warehouseId()
            );
            byWarehouse.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(row);
        }

        List<FdResult> results = new ArrayList<>();
        for (Map.Entry<WarehouseKey, List<Row>> entry
                : byWarehouse.entrySet()) {
            Set<String> regions = new HashSet<>();
            int missingRegions = 0;
            List<Long> rowIds = new ArrayList<>();
            for (Row row : entry.getValue()) {
                rowIds.add(row.rowId());
                if (missing(row.homeRegion())) {
                    missingRegions++;
                } else {
                    regions.add(row.homeRegion().trim());
                }
            }
            FdOutcome outcome;
            if (regions.size() > 1) {
                outcome = FdOutcome.FD_CONFLICT;
            } else if (missingRegions > 0) {
                outcome = FdOutcome.INCOMPLETE_DEPENDENT;
            } else if (entry.getValue().size() == 1) {
                outcome = FdOutcome.SINGLE_OBSERVATION;
            } else {
                outcome = FdOutcome.FD_NO_CONFLICT_OBSERVED;
            }

            List<String> knownRegions = new ArrayList<>(regions);
            knownRegions.sort(String::compareTo);
            rowIds.sort(Long::compare);
            results.add(new FdResult(
                entry.getKey(), outcome, entry.getValue().size(),
                regions.size(), missingRegions,
                List.copyOf(knownRegions), List.copyOf(rowIds)
            ));
        }
        results.sort(Comparator
            .comparing((FdResult r) -> r.determinant().tenantId())
            .thenComparing(r -> r.determinant().warehouseId()));
        return results;
    }

    static final Map<String, Set<String>> ALLOWED = Map.of(
        "SHIP", Set.of(
            "PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"
        ),
        "PICKUP", Set.of(
            "PENDING", "READY_FOR_PICKUP", "COLLECTED", "CANCELLED"
        ),
        "DIGITAL", Set.of(
            "PENDING", "PROVISIONED", "CANCELLED"
        )
    );

    static final Set<String> KNOWN_STATUSES = Set.of(
        "PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED",
        "READY_FOR_PICKUP", "COLLECTED", "PROVISIONED"
    );

    static ComboResult checkCombination(
        Row row, String policyVersion, boolean policyFinalized
    ) {
        CombinationOutcome outcome;
        if (!policyFinalized) {
            outcome = CombinationOutcome.POLICY_NOT_READY;
        } else if (missing(row.method()) || missing(row.status())) {
            outcome = CombinationOutcome.INCOMPLETE_INPUT;
        } else if (!ALLOWED.containsKey(row.method())
                || !KNOWN_STATUSES.contains(row.status())) {
            outcome = CombinationOutcome.UNKNOWN_CODE;
        } else if (!ALLOWED.get(row.method()).contains(row.status())) {
            outcome = CombinationOutcome.DISALLOWED_COMBINATION;
        } else {
            outcome = CombinationOutcome.ALLOWED_COMBINATION;
        }
        return new ComboResult(
            row.rowId(), row.method(), row.status(),
            outcome, policyVersion
        );
    }

    static Summary evaluate(
        List<Row> rows, String policyVersion, boolean policyFinalized
    ) {
        Objects.requireNonNull(rows);
        List<Long> missingKeys = new ArrayList<>();
        List<FdResult> fd = checkWarehouseFd(rows, missingKeys);
        missingKeys.sort(Long::compare);

        List<ComboResult> combos = rows.stream()
            .map(row -> checkCombination(
                row, policyVersion, policyFinalized
            ))
            .sorted(Comparator.comparingLong(ComboResult::rowId))
            .toList();
        return new Summary(
            List.copyOf(fd),
            List.copyOf(missingKeys),
            combos
        );
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row(1, "A", "F-001", "SHIP",
                "IN_TRANSIT", "W-01", "NORTH"),
            new Row(2, "A", "F-002", "SHIP",
                "DELIVERED", "W-01", "NORTH"),
            new Row(3, "A", "F-003", "SHIP",
                "IN_TRANSIT", "W-02", "SOUTH"),
            new Row(4, "A", "F-004", "SHIP",
                "DELIVERED", "W-02", "CENTRAL"),
            new Row(5, "B", "F-005", "SHIP",
                "DELIVERED", "W-02", "CENTRAL"),
            new Row(6, "A", "F-006", "SHIP",
                "PENDING", "W-03", null),
            new Row(7, "A", "F-007", "PICKUP",
                "COLLECTED", null, null),
            new Row(8, "A", "F-008", "PICKUP",
                "IN_TRANSIT", null, null),
            new Row(9, "A", "F-009", "DIGITAL",
                "PROVISIONED", null, null)
        );

        Summary summary = evaluate(
            rows, "fulfillment-v3", true
        );
        summary.fdResults().stream()
            .filter(r -> r.outcome() == FdOutcome.FD_CONFLICT)
            .forEach(r -> System.out.println(
                "FD_CONFLICT " + r.determinant()
                    + " regions=" + r.observedRegions()
                    + " rows=" + r.evidenceRowIds()
            ));
        summary.combinationResults().stream()
            .filter(r -> r.outcome()
                == CombinationOutcome.DISALLOWED_COMBINATION)
            .forEach(r -> System.out.println(
                "DISALLOWED row=" + r.rowId()
                    + " method=" + r.method()
                    + " status=" + r.status()
            ));
        // FD_CONFLICT (A,W-02), SOUTH/CENTRAL, rows 3/4.
        // DISALLOWED row=8, PICKUP + IN_TRANSIT.
    }
}
```

### 11.1. Đọc kết quả Java đúng cách

- `WarehouseKey` gồm `tenantId` và `warehouseId`. `rowId` chỉ là ID bằng chứng, không phải determinant.
- Với `SHIP` thiếu kho hoặc tenant, trả danh sách `incompleteDeterminantRows`; các dòng `PICKUP` và `DIGITAL` **không** bị gắn thiếu kho bởi rule FD này.
- Nếu có hai giá trị region khác nhau, trả `FD_CONFLICT`. Nếu có một giá trị và một dòng thiếu region, trả `INCOMPLETE_DEPENDENT`, không tự coi PASS.
- `String.trim()` trong ví dụ là cách chuẩn hóa đơn giản phục vụ bài tập; **không tương đương hoàn toàn với PostgreSQL `BTRIM` hoặc Java `isBlank()` trên mọi Unicode whitespace**. Production cần một bộ canonicalization chung, có version.
- `HashMap` không bảo đảm thứ tự duyệt; mã sắp kết quả để evidence có thứ tự ổn định. Với dữ liệu lớn, không lưu mọi row ID trong RAM: ghi evidence theo nhóm vào kho có phân quyền và chỉ xuất số đếm/mẫu an toàn.
- `ALLOWED` là policy được hard-code **chỉ cho minh họa**. Hệ thống thật phải tải policy đã phê duyệt ở `as_of`, kiểm tra hiệu lực, version và các dòng chồng lấn; boolean `policyFinalized` phải đến từ manifest đáng tin.
- `evaluate` không chọn giá trị đúng, không sửa nguồn và không tự xóa hàng xung đột. Kết luận về bản ghi cần sửa đòi hỏi nguồn có thẩm quyền.

## 12. Từ phát hiện FD đến xác minh nguồn chuẩn

Một nhóm cùng `warehouse_id` nhưng hai region có thể đến từ:

| Giả thuyết | Bằng chứng cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| Bảng fulfillment có dữ liệu sao chép cũ | Kho chuẩn đã cập nhật region, cache chưa đồng bộ | Đối soát phiên bản/cutoff, backfill nếu được duyệt |
| Kho thực sự chuyển vùng theo thời gian | Lịch sử hiệu lực `valid_from/valid_to` | Kiểm tra theo temporal FD, không so xuyên phiên bản |
| Hai tenant dùng ID trùng | Tenant ID thiếu trong khóa | Bổ sung determinant và kiểm tra lại |
| `home_region` thực chất là vùng đích giao | Data contract và mapping schema | Đổi định nghĩa hoặc bỏ FD sai |
| Dữ liệu bị nhân vì phép JOIN | Lineage SQL và cardinality đầu vào | Đo trên bảng grain gốc, sửa join |
| Hai nguồn cùng có quyền cập nhật | Quy trình master data ownership | Chọn source of authority và cơ chế giải quyết tranh chấp |
| Producer gửi payload khác trong retry | Event ID/sequence/offset, version | Điều tra idempotency và nguồn phát |

**Thực hành quan trọng:** FD conflict là **bằng chứng bất đồng trong một quan hệ**, không chỉ ra giá trị đúng. Mô hình khắc phục nên giữ:

```text
run_id, rule_id, rule_version,
source_snapshot_id, as_of,
determinant_key, affected_row_refs,
observed_distinct_values,
reference_source, reference_version,
evidence_ref, root_cause,
remediation_state, corrected_run_id
```

Khi sửa, giữ kết quả lỗi tại snapshot cũ, tạo run mới và liên kết bằng chứng; nếu sửa hồi tố đã ảnh hưởng báo cáo đã chốt, công bố phiên bản báo cáo điều chỉnh thay vì thay đổi lịch sử âm thầm.

## 13. Giám sát pipeline và quản trị quy tắc

```mermaid
flowchart TD
    A["Snapshot + schema + version + as-of"] --> B["Kiểm tra điều kiện áp dụng"]
    B --> C["Profiling khóa và miền giá trị"]
    C --> D["FD groups: X -> Y"]
    C --> E["Approved combination policy"]
    D --> F["Conflict, incomplete, single observation"]
    E --> G["Allowed, disallowed, unknown, policy not ready"]
    F --> H["Evidence theo determinant group và row"]
    G --> H
    H --> I["Metrics + coverage + owner + severity"]
    I --> J{"Loại và mức ảnh hưởng"}
    J -->|Conflict quan trọng| K["Quarantine bước rủi ro + điều tra"]
    J -->|Policy not ready| L["Chờ nguồn rule / retry có SLA"]
    J -->|Thiếu khóa/y| M["Rule completeness và sửa nguồn"]
    J -->|No conflict observed| N["Cho downstream theo policy"]
    K --> O["Đối soát nguồn chuẩn và root cause"]
    L --> O
    M --> O
    O --> P["Backfill/reprocess có version"]
    P --> Q["Re-evaluate + giữ lịch sử"]
```

### 13.1. Dashboard nên báo những gì?

| Metric | Ý nghĩa | Mẫu số/giới hạn |
| --- | --- | --- |
| `applicable_rows` | Số dòng thuộc phạm vi FD hoặc combination | Ghi rõ method/source/snapshot |
| `determinant_key_coverage` | Tỷ lệ dòng đủ mọi thành phần `X` | `eligible_rows/applicable_rows` |
| `observed_fd_conflict_groups` | Số determinant có ít nhất hai `Y` khác nhau | Số nhóm, không phải số dòng sai |
| `rows_in_fd_conflict_groups` | Số dòng thuộc nhóm xung đột | Có thể chứa dòng đúng, chỉ là phạm vi |
| `groups_missing_dependent` | Nhóm thiếu `Y` | Không tính như nhóm PASS |
| `complete_comparable_groups` | Nhóm có ≥2 dòng và mọi `Y` đủ | Mẫu số của tỷ lệ xung đột có dữ kiện đầy đủ |
| `fd_conflict_rate_complete` | Xung đột trên nhóm hoàn toàn so được | Không che count xung đột từ nhóm còn thiếu `Y` |
| `disallowed_combination_count` | Số dòng có cặp bị cấm theo policy | Chỉ tính khi policy chốt, đúng hiệu lực |
| `unknown_code_count` | Số trạng thái/method chưa nằm trong danh mục | Có thể do thay version schema |
| `policy_readiness_coverage` | Phạm vi có policy hợp lệ ở cutoff | Không gọi NO ISSUE khi policy chưa có |
| `unresolved_incident_age` | Tuổi tồn nhóm lỗi chưa xử lý | Phân loại owner/severity và SLO |

Một chỉ số chênh lệch tăng đột ngột sau phát hành schema có thể do **đổi ý nghĩa trường**, **mapping chưa cập nhật** hoặc **dữ liệu thực sự mâu thuẫn**. Dashboard cần theo **producer_version**, `source_system`, tenant, partition, rule version và thời điểm phát hành để tránh kết luận phiến diện.

### 13.2. Quy trình cách ly và xử lý

1. **FD_CONFLICT:** cách ly tập hợp bị ảnh hưởng khỏi phần **phụ thuộc vào region quyết định**, ví dụ báo cáo phân bổ kho, thay vì xóa mọi fulfillment của kho.
2. **DISALLOWED_COMBINATION:** xác minh workflow và policy; nếu trạng thái thực sự sai, sửa tại hệ thống có quyền phát trạng thái hoặc qua correction flow.
3. **INCOMPLETE_DETERMINANT/DEPENDENT:** chuyển cho owner nguồn; không biến `NULL` thành một giá trị mặc định chỉ để rule PASS.
4. **POLICY_NOT_READY:** giữ trạng thái chưa thể xác minh, theo dõi SLA công bố policy và retry; không gắn lỗi cho downstream.
5. **AMBIGUOUS_POLICY:** xử lý bản policy chồng lấn trước khi dùng để từ chối giao dịch.
6. **Sửa xong:** reprocess idempotent, ghi snapshot/run mới, lưu liên kết incident–evidence–correction và đánh giá lại.

Việc một nhóm FD có nhiều giá trị khác nhau có thể ảnh hưởng nhiều báo cáo, nhưng **không được tự lấy giá trị xuất hiện nhiều nhất làm đúng**. Majority vote có thể hữu ích để **xếp mức ưu tiên xác minh**, không thay thế nguồn master có thẩm quyền.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `COUNT(*)>1` để báo vi phạm FD | Nhầm nhiều fulfillment cùng kho thành lỗi | Đếm số `Y` khác nhau theo `X` |
| Gọi FD là uniqueness | Đặt ràng buộc mỗi kho chỉ được một fulfillment | Phân biệt determinant và khóa bản ghi |
| Bỏ tenant/version khỏi determinant | Gắn nhãn xung đột giả | Chọn khóa và scope đúng hợp đồng |
| Gom dữ liệu của nhiều snapshot | Báo sai kho thay vùng hợp lệ | Lọc snapshot/cutoff trước group |
| Xem `NULL` bằng nhau và PASS | Che giá trị dependent chưa xác minh | Đếm missing Y riêng |
| Xem mọi `NULL` determinant là cùng kho | Gom hàng không có ID thành một thực thể | Tách `INCOMPLETE_DETERMINANT` |
| Dùng `MIN/MAX(Y)` để quyết định giá trị đúng | Có thể giữ vùng sai | Đối chiếu nguồn chuẩn |
| Cho rằng method → status | Thực tế một method có nhiều status hợp lệ | Dùng bảng cặp/trạng thái cho phép |
| Kiểm tra từng domain rời rạc | Bỏ sót `PICKUP + IN_TRANSIT` | Kiểm tra membership theo bộ cột |
| Tạo allowlist từ dữ liệu đang kiểm | Hợp thức hóa lỗi có sẵn | Policy độc lập, owner phê duyệt |
| Bảng policy có phiên bản chồng lấn | JOIN nhân dòng, kết quả mơ hồ | Kiểm tra hiệu lực và cardinality |
| Không phân biệt mã mới với tổ hợp cấm | Báo sai sau rollout schema | Tách `UNKNOWN_CODE`, xác minh policy version |
| So giá trị cũ với danh mục hiện tại | Mismatch lịch sử giả | Valid time/recorded time/as-of |
| Coi không thấy conflict là accuracy | Các dòng cùng sai vẫn “nhất quán” | Đối chiếu nguồn sự thật có thẩm quyền |
| Đếm mỗi dòng nhóm conflict là một dòng chắc chắn sai | Phóng đại lỗi thực tế | Nêu phạm vi ảnh hưởng, chưa kết luận dòng sai |
| Sửa source cho khớp majority | Có thể phá dữ liệu đúng | Xác minh và correction có audit |
| Loại dòng quarantine khỏi mẫu số | Tỷ lệ đẹp giả | Đo toàn input và downstream separately |
| Không lưu rule/snapshot/version | Không tái hiện kết quả | Evidence có cutoff, version, source refs |

## 15. Bài tập thực hành

Cho bảng fulfillment chín dòng ở mục 1. Quy tắc `(tenant_id,warehouse_id) → warehouse_home_region` chỉ áp dụng khi `method=SHIP`; phép kiểm tra status theo policy fulfillment-v3 ở mục 4, được công bố và chốt trước cutoff.

**Yêu cầu:**

1. Xác định nhóm determinant đủ khóa trong luồng `SHIP`. Nhóm nào vi phạm FD? Nhóm nào thiếu dependent? Vì sao nhóm `(B,W-02)` không làm tăng conflict của `(A,W-02)`?
2. Nếu hàng 4 thực sự thuộc **snapshot mới hơn** sau khi kho W-02 chuyển từ SOUTH sang CENTRAL, kết luận FD cần điều chỉnh thế nào? Hãy đề xuất mốc `valid_from/valid_to` và lọc snapshot.
3. Phân loại tổ hợp `SHIP + IN_TRANSIT`, `PICKUP + COLLECTED`, `PICKUP + IN_TRANSIT`, `DIGITAL + PROVISIONED`, `DIGITAL + DELIVERED`.
4. Giả sử `warehouse_home_region` của hàng 4 là `NULL` thay vì CENTRAL. Có còn đủ bằng chứng FD_CONFLICT không? Rule nên trả trạng thái gì cho nhóm `(A,W-02)`?
5. Có thể viết `SELECT warehouse_id, COUNT(*) ... HAVING COUNT(*)>1` để phát hiện FD không? Nếu không, viết truy vấn đúng.
6. Khi bảng policy đang ở trạng thái `DRAFT`, bạn có quyền gắn `DISALLOWED_COMBINATION` cho hàng 8 không? Cần evidence nào để kết luận?
7. Một kho W-01 có năm fulfillment cùng region NORTH. Có phải dữ liệu trùng lặp không? Phải kiểm tra uniqueness của grain fulfillment theo khóa nào?
8. Thiết kế JSON evidence cấp `DETERMINANT_GROUP` cho `(A,W-02)` với `rule_id`, `rule_version`, `snapshot_id`, `as_of`, `observed_values`, `evidence_row_refs` và `owner`.
9. Nếu producer mới phát trạng thái `READY_FOR_PICKUP` cho luồng `SHIP`, bạn phân biệt **mã ngoài domain**, **tổ hợp bị cấm** và **policy version đã cũ** như thế nào?
10. Viết tối thiểu ba trường hợp kiểm thử cho Java và SQL: tenant khác nhau, một dependent `NULL`, cùng `X` có hai `Y` khác nhau. Giải thích cách đồng bộ quy tắc canonicalization.
11. Nếu sau correction chỉ còn một region cho W-02, có được xóa kết quả conflict ở run cũ không? Nêu cách theo dõi `run_id`, snapshot, remediation và re-evaluation.
12. Khi hai region NORTH và SOUTH cùng xuất hiện nhưng bảng kho chuẩn ghi SOUTH, cần thêm bước gì trước khi sửa dữ liệu fulfillment? Phân biệt kiểm tra FD với kiểm tra accuracy.

### Đáp án định hướng

- **FD:** `(A,W-01)` có hai dòng NORTH → không quan sát conflict; `(A,W-02)` có SOUTH và CENTRAL → `FD_CONFLICT`; `(B,W-02)` riêng theo tenant; `(A,W-03)` chỉ có một dòng với region thiếu → `INCOMPLETE_DEPENDENT`. Dòng PICKUP/DIGITAL không thuộc phạm vi FD.
- **Tổ hợp:** `SHIP + IN_TRANSIT`, `PICKUP + COLLECTED`, `DIGITAL + PROVISIONED` → `ALLOWED_COMBINATION`; `PICKUP + IN_TRANSIT`, `DIGITAL + DELIVERED` → `DISALLOWED_COMBINATION` theo v3, miễn policy có thẩm quyền và đúng hiệu lực.
- Nếu hàng 4 có region `NULL`, nhóm W-02 chỉ thấy một dependent SOUTH và một giá trị thiếu; đó là **`INCOMPLETE_DEPENDENT`**, không tự coi PASS và chưa có hai giá trị mâu thuẫn.
- Nếu policy mới chỉ là `DRAFT`, không được kết luận cặp bị cấm theo policy đó; cần nguồn chính sách được duyệt phù hợp với thời điểm event/as-of.
- Nếu W-01 có nhiều fulfillment khác ID, đây là quan hệ **một kho–nhiều fulfillment hợp lệ**; uniqueness nên kiểm theo `(tenant_id,fulfillment_id)` trong snapshot nếu đó là khóa chính thức.
- Kết quả đã phát hiện conflict trong snapshot cũ là bằng chứng lịch sử. Khi sửa, lưu **run mới**, theo dõi phiên bản và liên kết correction thay vì xóa dấu vết.

## Checklist thiết kế rule FD và tổ hợp liên kết

- [ ] Xác định rõ **grain**, phạm vi thời gian, tenant, phiên bản và đối tượng cần kiểm tra.
- [ ] Viết FD `X → Y` bằng ngôn ngữ nghiệp vụ; hỏi liệu có phản ví dụ hợp lệ không.
- [ ] Phân biệt FD với uniqueness, foreign key, domain validity, accuracy và invariant nội bản ghi.
- [ ] Định nghĩa **determinant** đủ các thành phần, không tự thêm row ID để che conflict.
- [ ] Xác định điều kiện áp dụng của rule và dòng được miễn kiểm hợp lệ.
- [ ] Xử lý **NULL/khóa thiếu** riêng; không coi mọi khóa null là cùng thực thể.
- [ ] Chỉ so cùng snapshot hoặc cùng valid/recorded time theo rule có hiệu lực.
- [ ] Đếm số giá trị dependent khác nhau, số nhóm conflict và số dòng thuộc nhóm; không tự chỉ ra dòng sai.
- [ ] Với allowlist, có owner, phiên bản, ngày hiệu lực, trạng thái duyệt và phạm vi tenant/kênh.
- [ ] Phân biệt **UNKNOWN_CODE**, **DISALLOWED_COMBINATION**, **POLICY_NOT_READY** và **AMBIGUOUS_POLICY**.
- [ ] Kiểm tra tính duy nhất/chồng lấn của bản policy, tránh JOIN nhân kết quả.
- [ ] Ghi evidence theo `DETERMINANT_GROUP` hoặc `ROW` với rule ID, version, cutoff, snapshot và refs.
- [ ] Công bố mẫu số, coverage, số nhóm thiếu dữ kiện và tỷ lệ conflict trên tập so được.
- [ ] Dùng các bộ test SQL–Java cho tenant, NULL, chuẩn hóa chuỗi, time/version và cập nhật hồi tố.
- [ ] Không dùng số đông, `MIN/MAX` hay `DISTINCT` để âm thầm sửa dữ liệu mâu thuẫn.
- [ ] Phân quyền evidence nhạy cảm, bảo toàn nguồn gốc và lưu lịch sử khắc phục.
- [ ] Kiểm tra lại sau backfill/reprocess và báo phiên bản mới mà không xóa kết quả lịch sử.

## Ghi nhớ

**Phụ thuộc hàm** kiểm tra rằng **cùng determinant `X` thì dependent `Y` không được mâu thuẫn** trong **đúng phạm vi và thời điểm**; nó **không** yêu cầu determinant là khóa duy nhất và không tự xác định giá trị nào đúng. **Tổ hợp giá trị không nhất quán** là câu chuyện khác: nhiều giá trị có thể hợp lệ riêng lẻ nhưng **cặp hoặc bộ giá trị** không thuộc chính sách được phê duyệt. Để kiểm tra **toàn vẹn liên kết** trong **DATA_QUALITY**, cần cố định grain, tenant, phiên bản, null policy, nguồn tham chiếu và cutoff; lưu bằng chứng ở cấp nhóm/dòng; đo coverage và mâu thuẫn đúng mẫu số; dùng SQL/Java để phát hiện mà **không tự sửa hoặc xóa dữ liệu khi chưa có căn cứ nghiệp vụ**.
