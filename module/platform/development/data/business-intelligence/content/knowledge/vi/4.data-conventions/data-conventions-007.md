# Quản lý danh mục dùng chung và ánh xạ mã giữa các hệ thống

> **Chương:** Quy ước dữ liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **danh mục dùng chung**, **mã nguồn**, **mã chuẩn** và **bảng ánh xạ** trong hệ thống BI.
- Thiết kế danh mục có mã định danh ổn định, tên hiển thị, phân cấp, trạng thái hiệu lực và người chịu trách nhiệm.
- Xây dựng ánh xạ mã từ nhiều hệ thống nguồn mà không nhầm các mã giống nhau, mất số 0 đầu chuỗi hoặc nhân đôi giao dịch.
- Xử lý mã chưa ánh xạ, mã hết hiệu lực, mã đổi nghĩa theo thời gian và trường hợp không thể xác định ánh xạ duy nhất.
- Kiểm tra độ bao phủ, tính duy nhất của ánh xạ, đối soát tổng chỉ số và ghi nhận quyết định thay đổi có truy vết.
- Giải thích cách dùng danh mục chuẩn nhất quán trong Excel, Power BI, Tableau và Looker.

## 2. Vì sao BI cần danh mục dùng chung?

Một doanh nghiệp có thể sử dụng nhiều phần mềm: hệ thống bán hàng tại cửa hàng (POS), hệ thống quản trị nguồn lực (ERP), quản lý khách hàng (CRM) và kho dữ liệu. Mỗi phần mềm có thể dùng tên hoặc mã khác nhau cho cùng một khái niệm nghiệp vụ.

Ví dụ, POS đặt nhóm hàng **Đồ uống** là DRK, ERP đặt là 10, còn phòng kinh doanh gọi là “Beverages”. Nếu báo cáo tổng hợp doanh thu bằng chính tên/mã trong mỗi nguồn, cùng một nhóm hàng có thể bị tách thành nhiều dòng. Ngược lại, mã **10** có thể nghĩa là **Đồ ăn** trong POS nhưng là **Đồ uống** trong ERP. Gộp theo chuỗi “10” sẽ đưa doanh thu vào sai nhóm.

**Danh mục dùng chung (shared reference data)** cung cấp bộ giá trị đã được thống nhất để các hệ thống báo cáo hiểu cùng một khái niệm. **Ánh xạ mã (code mapping/crosswalk)** xác định giá trị ở hệ thống nào tương ứng với mã chuẩn nào và trong khoảng thời gian nào.

Mục đích không chỉ là làm các nhãn trên dashboard trông giống nhau. Danh mục nhất quán hỗ trợ:

1. **So sánh được:** tổng hợp doanh thu, khách hàng, chi nhánh hoặc sản phẩm xuyên hệ thống.
2. **Tính KPI đúng:** tránh tách/gộp sai nhóm, đếm trùng hoặc bỏ sót dữ liệu chưa ánh xạ.
3. **Truy vết được:** giải thích vì sao một giao dịch thuộc nhóm chuẩn cụ thể tại thời điểm báo cáo.
4. **Thay đổi có kiểm soát:** quản lý đổi tên, sáp nhập, tách nhóm hoặc hệ thống nguồn đổi mã.
5. **Dùng lại được:** các báo cáo và công cụ BI có thể cùng sử dụng một định nghĩa đã phê duyệt.

## 3. Các khái niệm cần phân biệt

| Khái niệm | Giải thích | Ví dụ |
|---|---|---|
| **Danh mục tham chiếu (reference data)** | Tập mã/giá trị dùng để phân loại hoặc giới hạn lựa chọn | Nhóm hàng, trạng thái đơn, loại tiền tệ |
| **Danh mục dùng chung/canonical dictionary** | Phiên bản được tổ chức chấp thuận để phân tích xuyên nguồn | CAT01 = Đồ uống |
| **Mã nguồn (source code)** | Giá trị do hệ thống cụ thể phát sinh hoặc quản lý | POS_A: DRK; ERP_B: 10 |
| **Mã chuẩn (canonical code/key)** | Khóa định danh ổn định cho cùng một khái niệm trong báo cáo | CAT01 |
| **Bảng ánh xạ (mapping/crosswalk)** | Quy tắc chuyển từ mã của nguồn sang mã chuẩn | (ERP_B, PRODUCT_CATEGORY, 10) → CAT01 |
| **Danh mục phân cấp (hierarchy)** | Quan hệ cấp trên/cấp dưới giữa các mục | Hàng tiêu dùng → Đồ uống |
| **Dữ liệu chủ (master data)** | Thông tin cốt lõi về thực thể nghiệp vụ như khách hàng, sản phẩm, chi nhánh | Hồ sơ sản phẩm với mã định danh chuẩn |
| **Dữ liệu giao dịch (transaction data)** | Bản ghi về sự kiện kinh doanh | Dòng bán hàng, đơn đặt hàng |

**Reference data** thường gồm các tập giá trị tương đối ổn định. **Master data** mô tả các thực thể nghiệp vụ và thuộc tính của chúng; việc hợp nhất khách hàng hay sản phẩm giữa nhiều nguồn thường phức tạp hơn ánh xạ một danh mục phân loại. Hai loại dữ liệu có liên quan nhưng không đồng nhất.

Cần phân biệt **mã định danh** với **tên hiển thị**. Nếu nhóm “Đồ uống” đổi nhãn thành “Thức uống”, không nhất thiết phải đổi CAT01. Ngược lại, nếu ý nghĩa nghiệp vụ thay đổi thật sự, chỉ đổi tên có thể che giấu việc cần tách mã hoặc tạo phiên bản lịch sử.

## 4. Nguyên tắc thiết kế danh mục chuẩn

### 4.1. Dùng khóa chuẩn ổn định và định nghĩa rõ nghĩa

Mỗi giá trị chuẩn nên có ít nhất:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| category_id | CAT01 | Khóa ổn định dùng để liên kết dữ liệu |
| category_name | Đồ uống | Tên hiển thị đã duyệt |
| category_definition | Nhóm sản phẩm là đồ uống dùng để bán | Phân biệt với nhóm gần giống |
| parent_category_id | FNB | Tổ chức phân cấp, nếu có |
| effective_from | 01/01/2026 | Bắt đầu hiệu lực của định nghĩa/phiên bản |
| effective_to | Để trống | Kết thúc hiệu lực; trống nghĩa là chưa có ngày kết thúc |
| is_active | true | Có còn được chọn cho dữ liệu mới không |
| data_owner | Chủ sở hữu danh mục sản phẩm | Người có thẩm quyền phê duyệt |
| display_order | 10 | Thứ tự trình bày ổn định trên báo cáo |

**Không lấy tên làm khóa chính.** Tên có thể đổi, có cách viết tắt, dấu tiếng Việt hoặc bản dịch khác nhau. Khóa cũng không nên phụ thuộc vào thứ tự hàng trong Excel vì chèn/sắp xếp hàng sẽ làm thay đổi định danh.

### 4.2. Mã nguồn phải đi kèm ngữ cảnh nguồn

Khóa tra cứu không nên chỉ là source_code. Với nhiều nguồn, cần xét ít nhất:

**(source_system, code_type, source_code, ngày hiệu lực)**

Ví dụ, (POS_A, PRODUCT_CATEGORY, 10) và (ERP_B, PRODUCT_CATEGORY, 10) là **hai khóa tra cứu khác nhau** dù source_code đều bằng 10. Nếu một nguồn dùng nhiều bộ mã, code_type giúp phân biệt mã nhóm hàng với mã khu vực hoặc trạng thái.

Nếu tên miền tổ chức hoặc hệ thống chứa nhiều tenant/công ty độc lập, khóa có thể còn cần **tenant_id, legal_entity hoặc namespace**. Phạm vi khóa phải được ghi trong tài liệu chứ không tự suy từ tên cột.

### 4.3. Giữ mã ở dạng chuỗi và giữ giá trị gốc

Các giá trị như **030**, **0030** và **30** có thể là những mã khác nhau. Nếu Excel hoặc pipeline ép kiểu thành số, thông tin số 0 ở đầu sẽ bị mất; thậm chí khi chuyển về chuỗi cũng không khôi phục được mã gốc.

- Giữ mã nguồn ở kiểu **TEXT/STRING** khi nhập và lưu.
- Lưu giá trị gốc riêng với giá trị đã làm sạch, ví dụ source_code_raw và source_code_normalized.
- Chỉ chuẩn hóa khoảng trắng, chữ hoa/thường, dấu hoặc ký tự đặc biệt theo **quy tắc được chủ nguồn xác nhận**. Đừng tự xóa số 0 đầu hay bỏ dấu nếu điều đó có thể đổi nghĩa mã.
- Giữ source_system và mã giao dịch gốc để đối soát, kể cả sau khi đã xác định mã chuẩn.

### 4.4. Một mã chuẩn có thể nhận nhiều mã nguồn

Quan hệ **nhiều mã nguồn → một mã chuẩn** là bình thường: POS_A dùng DRK và ERP_B dùng 10 để biểu diễn cùng CAT01. Tuy nhiên, **một mã nguồn tại một thời điểm → nhiều mã chuẩn** có thể nhân bản giao dịch nếu join trực tiếp.

Nếu nguồn có mã “Khác” bao gồm nhiều nhóm chuẩn, không thể đoán một giá trị chuẩn chỉ từ mã đó. Cần bổ sung SKU, thuộc tính hoặc quy tắc phân loại đã được chấp thuận; trong lúc chưa rõ, để trạng thái **chưa ánh xạ**.

## 5. Mô hình dữ liệu đề xuất

Một thiết kế dễ kiểm soát gồm **bảng danh mục chuẩn**, **bảng ánh xạ**, **bảng dữ liệu giao dịch gốc** và **bảng dữ liệu đã chuẩn hóa**.

~~~mermaid
flowchart LR
    P[POS_A] --> R[Dữ liệu nguồn có mã gốc]
    E[ERP_B] --> R
    C[CRM hoặc nguồn khác] --> R
    D[Danh mục chuẩn] --> M[Bảng ánh xạ theo nguồn và hiệu lực]
    R --> V[Kiểm tra khóa, mã, ngày và chất lượng]
    M --> V
    V -->|Ánh xạ hợp lệ| F[Fact chuẩn có khóa danh mục]
    V -->|Chưa ánh xạ hoặc mơ hồ| Q[Danh sách xử lý ngoại lệ]
    F --> BI[KPI và dashboard dùng chung]
    D --> BI
    Q --> S[Chủ sở hữu nghiệp vụ duyệt bổ sung ánh xạ]
    S --> M
~~~

### 5.1. Bảng danh mục chuẩn

Giả sử doanh nghiệp thống nhất ba nhóm sản phẩm. Mỗi nhóm có một mã riêng, dùng lại khi đặt tên khác trên các báo cáo.

| category_id | category_name | Nhóm cấp trên | Diễn giải |
|---|---|---|---|
| CAT01 | Đồ uống | FNB | Sản phẩm đồ uống bán cho khách |
| CAT02 | Đồ ăn | FNB | Sản phẩm thức ăn bán cho khách |
| CAT03 | Phụ kiện | RETAIL | Hàng phụ kiện bán kèm |

Các giá trị FNB và RETAIL trong cột nhóm cấp trên là **khóa ví dụ của cấp phân loại cao hơn**. Trong hệ thống thực tế, bảng cấp cha cũng cần được định nghĩa và quản trị; không xem tên cha là mã không cần kiểm tra.

### 5.2. Bảng ánh xạ theo hệ thống nguồn

Áp dụng các khoảng hiệu lực dạng **[valid_from, valid_to)**: bao gồm ngày bắt đầu, loại trừ ngày kết thúc. NULL ở valid_to nghĩa là chưa có ngày hết hiệu lực.

| source_system | code_type | source_code | category_id | valid_from | valid_to (loại trừ) | Trạng thái |
|---|---|---|---|---|---|---|
| POS_A | PRODUCT_CATEGORY | DRK | CAT01 | 01/01/2026 | NULL | APPROVED |
| POS_A | PRODUCT_CATEGORY | 10 | CAT02 | 01/01/2026 | 01/12/2026 | APPROVED |
| POS_A | PRODUCT_CATEGORY | 10 | CAT01 | 01/12/2026 | NULL | APPROVED |
| ERP_B | PRODUCT_CATEGORY | 10 | CAT01 | 01/01/2026 | NULL | APPROVED |
| ERP_B | PRODUCT_CATEGORY | 20 | CAT02 | 01/01/2026 | NULL | APPROVED |
| ERP_B | PRODUCT_CATEGORY | 030 | CAT03 | 01/01/2026 | NULL | APPROVED |

**Giả định nghiệp vụ của ví dụ:** POS_A thay đổi ý nghĩa mã 10 kể từ 01/12/2026 theo thông báo được phê duyệt của chủ nguồn: trước ngày đó là **Đồ ăn**, từ ngày đó là **Đồ uống**. Bản ghi tháng 11 vẫn ánh xạ sang CAT02; bản ghi từ tháng 12 mới ánh xạ sang CAT01. Không tự áp dụng cách đổi nghĩa này trong doanh nghiệp thật khi chưa có bằng chứng từ hệ thống nguồn.

Bảng vận hành nên có thêm mapping_id duy nhất, người đề nghị, người phê duyệt, ngày phê duyệt, mã yêu cầu thay đổi, lý do và phiên bản phát hành. Dữ liệu ở trạng thái DRAFT hoặc REJECTED không được tự động áp dụng cho báo cáo chính thức.

### 5.3. Quy tắc duy nhất và hiệu lực

Tại **một ngày nghiệp vụ xác định**, cùng một bộ (source_system, code_type, source_code) chỉ được có **một** ánh xạ APPROVED hợp lệ, trừ khi nghiệp vụ có quy tắc nhiều chiều rõ ràng và mô hình dữ liệu hỗ trợ điều đó.

Ví dụ hợp lệ:

- POS_A / 10 → CAT02 trong khoảng 01/01 đến **trước** 01/12.
- POS_A / 10 → CAT01 từ 01/12 trở đi.

Ví dụ **không hợp lệ**: thêm một dòng POS_A / 10 → CAT03 có hiệu lực 15/11 đến 15/12 trong khi hai dòng trên còn được áp dụng. Khi join dữ liệu ngày 20/11, một giao dịch sẽ khớp **hai** dòng mapping và có thể bị tính hai lần.

Nếu mã có ý nghĩa khác nhau theo chi nhánh, công ty hoặc loại đơn, phải bổ sung trường phân biệt ấy vào khóa ánh xạ. Không dùng việc “lấy dòng đầu tiên” để che giấu xung đột.

## 6. Ví dụ xuyên suốt: chuẩn hóa doanh thu POS và ERP

### 6.1. Dữ liệu nguồn

Giả sử báo cáo cần doanh thu thuần theo nhóm sản phẩm chuẩn cho kỳ **02–03/11/2026**. Mỗi dòng dưới đây là **một giao dịch bán hàng độc lập đã hoàn tất**; doanh thu thuần đã được kiểm tra ở nguồn, tính bằng **nghìn đồng**. Không có giao dịch bị lặp, hoàn hàng, thuế hoặc quy đổi tiền tệ trong dữ liệu minh họa.

| transaction_id | source_system | business_date | source_category_code | net_revenue (nghìn đồng) |
|---|---|---|---|---:|
| S001 | POS_A | 02/11/2026 | DRK | 1.200 |
| S002 | POS_A | 02/11/2026 | 10 | 800 |
| S003 | ERP_B | 02/11/2026 | 10 | 500 |
| S004 | ERP_B | 03/11/2026 | 20 | 700 |
| S005 | ERP_B | 03/11/2026 | 030 | 300 |
| S006 | POS_A | 03/11/2026 | OTH | 200 |

**Tổng doanh thu nguồn = 1.200 + 800 + 500 + 700 + 300 + 200 = 3.700 nghìn đồng.**

Mã OTH của POS_A chưa có quy tắc xác định nhóm chuẩn: giả định đây là nhóm tổng hợp nhiều loại sản phẩm. Chưa đủ thông tin để phân loại OTH thành CAT01, CAT02 hay CAT03.

### 6.2. Kết quả ánh xạ theo ngày nghiệp vụ

| transaction_id | Khóa nguồn | category_id sau ánh xạ | Giải thích |
|---|---|---|---|
| S001 | POS_A / DRK | CAT01 | Đồ uống |
| S002 | POS_A / 10 | CAT02 | Đồ ăn trong tháng 11 |
| S003 | ERP_B / 10 | CAT01 | Đồ uống của ERP_B |
| S004 | ERP_B / 20 | CAT02 | Đồ ăn |
| S005 | ERP_B / 030 | CAT03 | Phụ kiện; giữ số 0 đầu |
| S006 | POS_A / OTH | **Chưa ánh xạ** | Chưa có định nghĩa đủ rõ để quyết định |

Dữ liệu sau chuẩn hóa cho báo cáo:

| Nhóm chuẩn | Doanh thu thuần (nghìn đồng) | Số giao dịch |
|---|---:|---:|
| CAT01 — Đồ uống | 1.700 | 2 |
| CAT02 — Đồ ăn | 1.500 | 2 |
| CAT03 — Phụ kiện | 300 | 1 |
| **Chưa ánh xạ** | **200** | **1** |
| **Tổng** | **3.700** | **6** |

Đối soát: 1.700 + 1.500 + 300 + 200 = **3.700 nghìn đồng**, bằng số nguồn. Nếu loại S006 khỏi báo cáo mà không thông báo, dashboard sẽ chỉ còn **3.500** và không khớp tổng doanh thu toàn doanh nghiệp.

Nhãn **“Chưa ánh xạ”** là một **nhóm hiển thị ngoại lệ**, không phải mã danh mục chính thức được tự động gán cho OTH. Nhóm đó giúp người dùng thấy phần chưa phân loại và giúp nhóm dữ liệu theo dõi để xử lý.

### 6.3. Đo độ bao phủ ánh xạ

Có thể đo chất lượng theo hai cách:

- **Độ bao phủ theo số giao dịch** = số giao dịch ánh xạ hợp lệ / tổng giao dịch đủ điều kiện = **5 / 6 = 83,33%**.
- **Độ bao phủ theo giá trị doanh thu** = tổng doanh thu của các giao dịch ánh xạ hợp lệ / tổng doanh thu đủ điều kiện = **3.500 / 3.700 = 94,59%**.

Hai tỷ lệ cho góc nhìn khác nhau. Một mã thiếu ánh xạ có rất ít giao dịch nhưng giá trị rất lớn vẫn là rủi ro đáng kể. Ngược lại, mã nhỏ lặp lại thường xuyên khiến độ bao phủ theo số giao dịch thấp.

Ví dụ, tổ chức có thể quy định **ít nhất 99,5% doanh thu được ánh xạ** trước khi công bố báo cáo phân tích nhóm hàng, đồng thời **không còn mã chưa ánh xạ ở các danh mục trọng yếu**. Đây chỉ là **ngưỡng minh họa**; người sở hữu báo cáo phải phê duyệt ngưỡng phù hợp trước khi vận hành. Theo ngưỡng minh họa này, tập dữ liệu trên **chưa đạt** và cần xử lý hoặc cảnh báo minh bạch.

### 6.4. Trường hợp đổi mã theo thời gian

Giả sử có thêm giao dịch POS_A sử dụng mã **10** vào **02/12/2026**, giá trị **400 nghìn đồng**. Theo bảng ánh xạ đã được phê duyệt, giao dịch tháng 12 thuộc **CAT01 — Đồ uống**.

Điều này không làm thay đổi S002 ngày 02/11: S002 vẫn thuộc **CAT02 — Đồ ăn**. Nếu pipeline chỉ join với “mapping hiện tại” và bỏ điều kiện ngày hiệu lực, báo cáo tháng 11 có thể bị phân loại lại sai khi làm mới trong tháng 12.

## 7. Cài đặt ánh xạ trong dữ liệu BI

### 7.1. Luồng xử lý chuẩn

1. **Nhận dữ liệu gốc:** giữ mã nguồn và tên nguồn, kiểu chuỗi, mã giao dịch, ngày nghiệp vụ.
2. **Kiểm tra dữ liệu đầu vào:** phát hiện mã trống, mã sai kiểu, ký tự không chuẩn, định danh giao dịch trùng.
3. **Tìm ánh xạ đã phê duyệt:** đối chiếu theo source_system, code_type, source_code và business_date nằm trong khoảng hiệu lực.
4. **Xử lý số kết quả tra cứu:** một kết quả là hợp lệ; không có kết quả là chưa ánh xạ; hơn một kết quả là **xung đột cần chặn**.
5. **Liên kết danh mục chuẩn:** lấy category_id và tên theo phiên bản danh mục phù hợp.
6. **Đối soát:** đảm bảo số giao dịch và tổng doanh thu không tăng/giảm do phép join.
7. **Phát hành:** lưu phiên bản mapping, mốc dữ liệu và tỷ lệ mã chưa ánh xạ cùng các KPI.

Điểm quan trọng: **khử trùng giao dịch nguồn** và **đảm bảo một bản ghi nguồn chỉ khớp một mapping hợp lệ** là hai việc riêng. Dữ liệu nguồn không trùng vẫn có thể bị nhân đôi nếu bảng ánh xạ chứa các khoảng hiệu lực chồng nhau.

### 7.2. Ví dụ SQL minh họa

Truy vấn sau dùng cú pháp tương thích PostgreSQL. Giả định:

- fact_sales_raw lưu các cột transaction_id, source_system, business_date, source_category_code và net_revenue_kvnd;
- category_code_map lưu mapping_id, source_system, code_type, source_code, canonical_category_id, valid_from, valid_to, mapping_status;
- dim_category lưu category_id và category_name;
- business_date, valid_from, valid_to dùng kiểu DATE; tất cả mã dùng TEXT;
- đã có kiểm soát bảo đảm các mapping APPROVED không chồng hiệu lực tại cùng một khóa.

~~~sql
WITH mapped_sales AS (
    SELECT
        f.transaction_id,
        f.source_system,
        f.business_date,
        f.source_category_code,
        f.net_revenue_kvnd,
        m.canonical_category_id
    FROM fact_sales_raw AS f
    LEFT JOIN category_code_map AS m
      ON m.source_system = f.source_system
     AND m.code_type = 'PRODUCT_CATEGORY'
     AND m.source_code = f.source_category_code
     AND m.mapping_status = 'APPROVED'
     AND f.business_date >= m.valid_from
     AND (
          m.valid_to IS NULL
          OR f.business_date < m.valid_to
     )
    WHERE f.business_date >= DATE '2026-11-02'
      AND f.business_date <  DATE '2026-11-04'
)
SELECT
    COALESCE(d.category_name, 'Chưa ánh xạ') AS category_label,
    COUNT(*) AS transaction_count,
    SUM(m.net_revenue_kvnd) AS net_revenue_kvnd
FROM mapped_sales AS m
LEFT JOIN dim_category AS d
  ON d.category_id = m.canonical_category_id
GROUP BY COALESCE(d.category_name, 'Chưa ánh xạ')
ORDER BY category_label;
~~~

Điểm kiểm tra trước khi tin kết quả SQL: số dòng mapped_sales phải bằng số giao dịch nguồn đủ điều kiện nếu mỗi transaction_id là một giao dịch duy nhất; mọi canonical_category_id không NULL phải tồn tại trong danh mục chuẩn; tổng net_revenue_kvnd trước/sau join phải bằng nhau. Nếu không có kiểm soát uniqueness ở bảng mapping, truy vấn **có thể nhân đôi giao dịch** và SUM/COUNT cho kết quả sai.

Ví dụ truy vấn phát hiện **hai khoảng thời gian mapping đã duyệt chồng nhau** tại cùng một khóa tra cứu:

~~~sql
SELECT
    a.source_system,
    a.code_type,
    a.source_code,
    a.mapping_id AS first_mapping_id,
    b.mapping_id AS second_mapping_id
FROM category_code_map AS a
JOIN category_code_map AS b
  ON a.source_system = b.source_system
 AND a.code_type = b.code_type
 AND a.source_code = b.source_code
 AND a.mapping_id < b.mapping_id
 AND a.mapping_status = 'APPROVED'
 AND b.mapping_status = 'APPROVED'
 AND a.valid_from < COALESCE(b.valid_to, DATE '9999-12-31')
 AND b.valid_from < COALESCE(a.valid_to, DATE '9999-12-31');
~~~

Theo giả định các khoảng hiệu lực là **[valid_from, valid_to)**, kết quả đúng của kiểm tra trên là **không có dòng**. Trong triển khai thực tế, cần kiểm tra cả valid_from không NULL, valid_to nếu có phải **lớn hơn** valid_from, sự tồn tại của danh mục đích và hiệu lực của danh mục chuẩn. Có thể bổ sung ràng buộc cơ sở dữ liệu hoặc quy trình phê duyệt để ngăn dữ liệu chồng hiệu lực ngay tại đầu vào.

### 7.3. Vị trí áp dụng trong các công cụ

| Công cụ | Cách dùng danh mục/ánh xạ | Lưu ý |
|---|---|---|
| **Excel** | Nạp bảng mapping qua Power Query, hợp nhất theo khóa nguồn, kiểm tra trạng thái ngoại lệ và đối soát tổng | Giữ mã dạng văn bản như 030; với ánh xạ có ngày hiệu lực, kiểm tra điều kiện ngày sau khi hợp nhất và không để nhiều dòng trùng khớp |
| **Power BI** | Chuẩn hóa fact trước khi nạp hoặc ở Power Query; mô hình quan hệ fact → dimension theo category_id | Quan hệ dimension cần khóa duy nhất; tránh lặp logic đổi mã trong nhiều measure DAX |
| **Tableau** | Kết nối fact đã chuẩn hóa hoặc nguồn có lớp ánh xạ được quản trị; dùng dimension làm bộ lọc và nhóm biểu đồ | Kiểm tra quan hệ/join không tạo thêm dòng và cùng dùng một phiên bản mapping |
| **Looker** | Duy trì bảng mapping trong kho dữ liệu và công bố chiều nhóm hàng chuẩn qua mô hình LookML | Đảm bảo quan hệ join, tính duy nhất, mốc hiệu lực và quyền truy cập được phản ánh đúng trong mô hình |

Các phép ánh xạ có điều kiện theo thời gian, trạng thái phê duyệt và ngoại lệ thường nên được xử lý tại **tầng chuẩn hóa dữ liệu dùng chung** khi có nhiều công cụ báo cáo cùng sử dụng. Nếu nhóm chỉ dùng một workbook nhỏ, Excel vẫn có thể thực hiện ánh xạ, nhưng phải giữ bảng mapping được kiểm soát thay vì công thức thủ công rải rác.

## 8. Thay đổi danh mục và ánh xạ theo thời gian

### 8.1. Đổi nhãn, đổi nghĩa, gộp và tách là các thay đổi khác nhau

| Loại thay đổi | Ví dụ | Cách xem xét |
|---|---|---|
| **Đổi tên hiển thị** | “Đồ uống” thành “Thức uống” nhưng nghĩa giữ nguyên | Có thể giữ mã CAT01; quyết định hiển thị tên hiện hành hay tên theo lịch sử |
| **Đổi nghĩa mã nguồn** | POS_A / 10 chuyển từ Đồ ăn sang Đồ uống ngày 01/12 | Tạo khoảng hiệu lực mới, giữ được quy tắc cũ |
| **Ngừng dùng mã** | ERP_B bỏ mã cũ từ 01/01 năm sau | Đóng hiệu lực, không xóa lịch sử cần đối soát |
| **Gộp hai nhóm chuẩn** | Hai nhóm nhỏ được gộp vào một nhóm báo cáo mới | Quy định có tái phân loại lịch sử hay chỉ áp dụng từ ngày hiệu lực |
| **Tách một nhóm chuẩn** | “Khác” được phân thành nhiều nhóm chi tiết | Cần thuộc tính bổ sung hoặc quy tắc phân bổ, không thể tự suy từ một mã nguồn duy nhất |
| **Đổi quan hệ cấp cha** | Phụ kiện chuyển sang một nhóm cấp cao hơn | Quản lý phiên bản phân cấp nếu báo cáo lịch sử cần giữ cấu trúc tại thời điểm cũ |

**Quy tắc thực hành:** nếu chỉ nhãn thay đổi nhưng khái niệm không đổi, giữ khóa định danh thường giúp hệ thống ổn định. Nếu định nghĩa của nhóm thay đổi đáng kể, cần xem xét tạo khóa/phiên bản mới để tránh làm sai số liệu so sánh lịch sử.

### 8.2. Dùng hiệu lực theo ngày và giữ lịch sử

Một bảng danh mục có lịch sử kiểu **Slowly Changing Dimension (SCD) Type 2** có thể giữ nhiều phiên bản của cùng khóa nghiệp vụ với khoảng ngày hiệu lực khác nhau. Nếu chỉ lưu thuộc tính hiện hành (phong cách SCD Type 1), tên hoặc phân cấp cũ có thể bị thay đổi trên mọi báo cáo lịch sử sau khi refresh.

Không phải mọi báo cáo đều phải hiển thị phân cấp quá khứ. Cần xác nhận rõ:

- **Báo cáo “theo cấu trúc khi phát sinh”:** giao dịch tháng 11 dùng phân loại/đường phân cấp hiệu lực tháng 11.
- **Báo cáo “theo cấu trúc hiện tại”:** giao dịch cũ có thể được biểu diễn lại theo tổ chức nhóm hiện tại.
- **Báo cáo so sánh trước/sau tái phân loại:** phải nêu rõ phiên bản quy tắc và phạm vi tính lại.

Ba cách nhìn có thể đều hợp lệ cho ba câu hỏi kinh doanh khác nhau; tuyệt đối không để dashboard âm thầm chuyển giữa các cách nhìn mà thiếu nhãn giải thích.

### 8.3. Khi một mã cần ánh xạ sang nhiều nhóm

Trường hợp nguồn chỉ có mã OTH nhưng từng sản phẩm cụ thể thuộc nhóm khác nhau cần một trong các hướng sau:

1. **Bổ sung khóa phân loại:** dựa trên SKU hoặc thuộc tính sản phẩm đã được xác nhận, tra cứu danh mục sản phẩm trước khi suy ra nhóm chuẩn.
2. **Yêu cầu nguồn sửa dữ liệu:** nếu mã OTH là lỗi nhập liệu hoặc hệ thống nguồn thiếu trường phân loại.
3. **Tách phân bổ được phê duyệt:** nếu nghiệp vụ chỉ có dữ liệu tổng hợp và được phép phân bổ theo tỷ lệ có căn cứ, phải có bảng tỷ lệ, kỳ hiệu lực và phương pháp đối soát.

Không join trực tiếp một giao dịch vào hai nhóm rồi cộng toàn bộ giá trị cho cả hai: như vậy một giao dịch 200 có thể biến thành tổng 400. Nếu thật sự phân bổ thành hai nhóm thì tổng trọng số phân bổ cho **mỗi giao dịch hoặc mỗi dòng đủ điều kiện** phải bằng 1 theo chính sách đã duyệt.

## 9. Quy trình quản trị và phân công trách nhiệm

Một quy trình thay đổi danh mục/crosswalk có thể tổ chức theo các bước sau:

1. **Đề xuất:** người dùng hoặc hệ thống kiểm tra phát hiện mã mới, mã sai, tên trùng hay yêu cầu đổi nhóm; tạo mã yêu cầu thay đổi.
2. **Phân tích:** xác định hệ thống nguồn, ý nghĩa mã, ngày hiệu lực, số giao dịch và doanh thu bị ảnh hưởng; tìm mã chuẩn đã có trước khi đề nghị tạo mới.
3. **Thiết kế:** xác định ánh xạ đơn trị hoặc bổ sung điều kiện, ghi lý do và bằng chứng; chỉ rõ có hồi tố dữ liệu không.
4. **Duyệt:** chủ sở hữu nghiệp vụ chấp nhận định nghĩa; người phụ trách dữ liệu xác nhận khả năng triển khai và tính nhất quán.
5. **Kiểm thử:** chạy thử trên dữ liệu mẫu và kỳ có liên quan; kiểm tra không chồng hiệu lực, không nhân đôi fact và KPI đối soát.
6. **Phát hành:** công bố phiên bản mapping, lịch hiệu lực và những dashboard chịu ảnh hưởng; dùng cùng bản phát hành cho các báo cáo liên quan.
7. **Giám sát:** theo dõi mã chưa ánh xạ, thay đổi bất thường và khiếu nại về số liệu; có phương án thu hồi bản mapping sai.

| Vai trò | Trách nhiệm chính |
|---|---|
| **Chủ sở hữu nghiệp vụ/danh mục (data owner)** | Quyết định định nghĩa mã, chấp thuận gộp/tách/đổi nghĩa và cách xử lý hồi tố |
| **Người quản trị danh mục (data steward)** | Kiểm tra đề xuất, chuẩn hóa mô tả, ghi bằng chứng và tổ chức duyệt |
| **Kỹ sư dữ liệu** | Áp dụng mapping an toàn, quản lý lịch sử, kiểm soát khóa và làm mới pipeline |
| **Nhà phân tích BI** | Kiểm tra phân loại trên báo cáo, đối soát KPI, phản hồi mã chưa ánh xạ |
| **Người sử dụng/duyệt báo cáo** | Xác nhận nhóm phân tích có ý nghĩa cho quyết định kinh doanh và chấp nhận giới hạn còn tồn tại |

Trong nhóm nhỏ, một người có thể đảm nhận nhiều vai trò, nhưng **quyền quyết định ý nghĩa nghiệp vụ** phải được xác định. Nhân viên kỹ thuật không nên tự gán mã OTH vào Đồ ăn chỉ để tỷ lệ ánh xạ hiển thị thành 100%.

### 9.1. Nhật ký thay đổi mẫu

| change_id | Đối tượng | Lý do | Hiệu lực | Phê duyệt | Hành động báo cáo |
|---|---|---|---|---|---|
| CHG-01 | POS_A / 10 | Nguồn thay đổi ý nghĩa mã | 01/12/2026 | Chủ danh mục sản phẩm | Đóng mapping CAT02, mở CAT01 từ ngày hiệu lực |
| CHG-02 | POS_A / OTH | Mã tổng hợp chưa xác định nhóm | Chưa có | Chờ xử lý | Giữ ngoại lệ, không tự phân loại |
| CHG-03 | CAT01 | Đề xuất đổi tên hiển thị | Chưa quyết định | Chờ duyệt | Đánh giá ảnh hưởng tên/phiên bản trên dashboard |

Các dòng trên chỉ là **ví dụ minh họa quy trình**. Không xem đề xuất CHG-02 hoặc CHG-03 là mapping được phê duyệt.

## 10. Kiểm tra chất lượng dữ liệu và tiêu chí chấp nhận

### 10.1. Bộ kiểm tra tối thiểu

| Mã | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| **DQ-01** | Tất cả category_id trong mapping APPROVED | Tồn tại trong danh mục chuẩn và hợp lệ theo chính sách hiệu lực |
| **DQ-02** | Cùng (source_system, code_type, source_code) ở cùng ngày | Không có hai mapping APPROVED cùng hiệu lực |
| **DQ-03** | Mã ERP_B / 030 | Vẫn là chuỗi “030”, ánh xạ được CAT03 |
| **DQ-04** | POS_A / 10 trong tháng 11 và tháng 12 | Tháng 11 → CAT02, từ 01/12 → CAT01 |
| **DQ-05** | POS_A / 10 và ERP_B / 10 trong tháng 11 | Không bị gộp nhầm: lần lượt CAT02 và CAT01 |
| **DQ-06** | POS_A / OTH không có mapping | Ghi ngoại lệ, không mất giao dịch, không gán mã chuẩn tùy tiện |
| **DQ-07** | Đếm transaction_id theo nguồn và sau mapping | Không phát sinh thêm hoặc mất dòng do join |
| **DQ-08** | Tổng doanh thu trước và sau chuẩn hóa | Cùng bằng 3.700 nghìn đồng trong ví dụ tháng 11 |
| **DQ-09** | Nguồn gửi lại cùng giao dịch | Không tính doanh thu hai lần nếu bản ghi trùng nghiệp vụ |
| **DQ-10** | Áp dụng phiên bản mapping mới rồi làm mới báo cáo lịch sử | Không âm thầm đổi phân loại lịch sử trái chính sách |
| **DQ-11** | Tên nhóm chuẩn có thay đổi hoặc phân cấp mới | Báo cáo áp dụng nhất quán chế độ hiện hành/lịch sử đã chốt |
| **DQ-12** | Mã chưa ánh xạ tăng vượt ngưỡng đã duyệt | Có cảnh báo, người xử lý và thời hạn phản hồi |

Tại mỗi lần công bố, nên lưu **ngày giờ làm mới, kỳ dữ liệu, phiên bản danh mục/mapping, số mã chưa ánh xạ, số giao dịch chưa ánh xạ, giá trị chưa ánh xạ và số đối soát nguồn**. Nếu một mapping vừa thay đổi có thể ảnh hưởng lịch sử, cần xem xét chạy lại kỳ liên quan và ghi nhận chênh lệch trước/sau.

### 10.2. Bốn nhóm lỗi hay gặp

**Lỗi 1 — Ánh xạ bằng tên thay vì mã:** “Đồ Uống”, “do uong”, “Beverages” trở thành những nhóm khác nhau hoặc bị chuẩn hóa sai. **Khắc phục:** sử dụng mã chuẩn và quản lý nhãn/alias riêng.

**Lỗi 2 — Join chỉ bằng source_code:** mã 10 của POS_A và ERP_B bị nhập chung. **Khắc phục:** dùng khóa nguồn đầy đủ và ngày hiệu lực.

**Lỗi 3 — Inner join khiến mất dữ liệu chưa ánh xạ:** doanh thu mã OTH biến mất mà không ai nhận ra. **Khắc phục:** sử dụng quy trình giữ ngoại lệ, báo cáo tổng khớp nguồn và kiểm tra độ bao phủ.

**Lỗi 4 — Ánh xạ chồng hiệu lực làm nhân đôi dòng:** một giao dịch khớp nhiều mapping APPROVED. **Khắc phục:** ràng buộc duy nhất theo khóa và thời gian, kiểm tra trước khi phát hành, không tùy tiện chọn một dòng khi xung đột.

## 11. Bài tập vận dụng

Dùng bảng danh mục và mapping tại mục 5, cùng sáu giao dịch tháng 11 tại mục 6. Đây là dữ liệu minh họa, không có mã ngoài những mã đã liệt kê.

**Phần A — Kiểm tra dữ liệu hiện có:**

1. Giải thích vì sao S002 và S003 cùng có source_category_code là 10 nhưng thuộc hai nhóm chuẩn khác nhau.
2. Tính doanh thu thuần của CAT01, CAT02, CAT03 và nhóm chưa ánh xạ; kiểm tra tổng bằng số nguồn.
3. Tính tỷ lệ bao phủ theo giao dịch và theo doanh thu. Nếu ngưỡng công bố minh họa là 99,5% doanh thu được ánh xạ, dữ liệu đã đạt chưa?
4. Đề xuất bước tiếp theo cho mã POS_A / OTH. Vì sao không thể đoán mã chuẩn chỉ từ chuỗi OTH?

**Phần B — Một tập dữ liệu mới, xét riêng kỳ tháng 12/2026:**

| transaction_id | source_system | business_date | source_category_code | net_revenue (nghìn đồng) |
|---|---|---|---|---:|
| D001 | POS_A | 02/12/2026 | 10 | 400 |
| D002 | ERP_B | 02/12/2026 | 030 | 600 |

5. Ánh xạ D001 và D002 sang category_id nào? Tính doanh thu theo nhóm **chỉ với hai giao dịch tháng 12**.
6. Nhóm kỹ thuật đề xuất thay dòng POS_A / 10 → CAT02 cũ bằng một dòng POS_A / 10 → CAT01 áp dụng cho mọi ngày. Hãy nêu tác động đối với S002 tháng 11 và cách triển khai đúng.
7. Viết hai tiêu chí kiểm thử để ngăn mã trùng khác nguồn và thay đổi nghĩa mã theo ngày gây sai KPI.

### Gợi ý tự đối chiếu

- **Câu 1:** mã cần được hiểu theo hệ thống nguồn. POS_A / 10 là **CAT02** trong tháng 11; ERP_B / 10 là **CAT01**.
- **Câu 2:** CAT01 = **1.700**, CAT02 = **1.500**, CAT03 = **300**, chưa ánh xạ = **200** nghìn đồng; tổng **3.700**.
- **Câu 3:** 5/6 = **83,33%** theo giao dịch; 3.500/3.700 = **94,59%** theo doanh thu; **chưa đạt** ngưỡng minh họa 99,5%.
- **Câu 4:** lập hồ sơ ngoại lệ, hỏi chủ sở hữu danh mục và kiểm tra có SKU/thuộc tính bổ sung hay không; OTH có thể bao gồm nhiều nhóm, không đủ điều kiện ánh xạ duy nhất.
- **Câu 5:** D001 → **CAT01 = 400**; D002 → **CAT03 = 600** nghìn đồng; tổng riêng tháng 12 là **1.000**.
- **Câu 6:** ghi đè mapping sẽ phân loại S002 sai sang CAT01 khi làm mới tháng 11. Cần giữ bản hiệu lực cũ đến trước 01/12 và bản mới từ 01/12 như bảng mapping.
- **Câu 7:** kiểm tra POS_A / 10 khác ERP_B / 10 trong tháng 11; kiểm tra POS_A / 10 ở ngày 30/11 và 01/12 trả về lần lượt CAT02 và CAT01, mỗi giao dịch chỉ khớp một mapping.

## 12. Ghi nhớ

Danh mục dùng chung giúp các hệ thống báo cáo cùng dùng **một định nghĩa phân loại**. Muốn ánh xạ đúng, phải giữ mã nguồn và ngữ cảnh nguồn, dùng khóa chuẩn ổn định, kiểm tra hiệu lực theo thời gian, chỉ áp dụng mapping đã duyệt và xử lý công khai những giá trị chưa xác định. Sự nhất quán của dashboard trên Excel, Power BI, Tableau hoặc Looker phụ thuộc vào **bảng ánh xạ có quản trị, kết quả join không nhân đôi, tổng số liệu đối soát được và mọi thay đổi đều có dấu vết**.
