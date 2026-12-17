# Xây dựng phân cấp và đường đi từ tổng quan đến chi tiết

## 1. Vì sao dashboard cần phân cấp và đường đi phân tích?

Giám đốc kinh doanh nhìn thấy **doanh thu thuần tháng này giảm** và muốn biết: khu vực nào giảm, cửa hàng nào tác động mạnh nhất, rồi đơn hàng nào cần kiểm tra. Nếu mỗi trang báo cáo dùng cách nhóm dữ liệu và công thức khác nhau, người dùng có thể thấy tổng 4,5 tỷ ở trang tổng quan nhưng chỉ 4,3 tỷ khi đi vào cửa hàng, dù cùng bộ lọc. Bảng điều khiển có nhiều biểu đồ vẫn khó phục vụ quyết định khi **không có một đường đi nhất quán từ tổng đến chi tiết**.

Trong module **BUSINESS_INTELLIGENCE**, lớp ngữ nghĩa (*semantic layer*) đặt tên và định nghĩa chung cho chỉ số, chiều phân tích, mối quan hệ và quyền truy cập. **Phân cấp (*hierarchy*)** mô tả quan hệ cấp cha–con có ý nghĩa nghiệp vụ; **đường đi phân tích (*drill path*)** quy định cách người dùng chuyển từ mức tổng quan xuống mức chi tiết, đi ngược lên hoặc mở bản ghi để điều tra. Đây là nền tảng để triển khai báo cáo thống nhất trên **Excel, Power BI, Tableau và Looker**.

Sau bài học, người học có thể:

1. Thiết kế phân cấp địa lý, thời gian và sản phẩm từ **grain** dữ liệu và quan hệ cha–con được xác minh.
2. Phân biệt **drill-down**, **drill-up**, **drill-through** và **lọc chéo**; chọn đường đi phù hợp từng câu hỏi kinh doanh.
3. Bảo đảm tổng doanh thu, số đơn, tỷ lệ và số dư được tổng hợp đúng ở mọi mức.
4. Xây các bảng và measure dùng lại được cho nhiều công cụ BI, kèm ngữ cảnh thời gian và phiên bản.
5. Kiểm thử quan hệ, tính đầy đủ, phân quyền và hiệu năng trước khi phát hành dashboard.

## 2. Phân biệt ba thành phần trong lớp ngữ nghĩa

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Dimension/thuộc tính** | Có thể cắt lát dữ liệu theo gì? | Khu vực, cửa hàng, ngày kinh doanh, nhóm sản phẩm. |
| **Hierarchy** | Cấp con thuộc cấp cha nào theo quy tắc nào? | Khu vực → cửa hàng; năm → quý → tháng → ngày. |
| **Measure/KPI** | Đo cái gì, trên tập dữ liệu nào và tổng hợp ra sao? | Doanh thu thuần VND; số đơn duy nhất; AOV thuần. |
| **Drill path** | Người dùng đi từ một kết quả đến thông tin nào tiếp theo? | Tổng doanh thu → khu vực → cửa hàng → danh sách đơn → dòng đơn. |

**Hierarchy là quan hệ dữ liệu**, còn drill path là hành trình sử dụng quan hệ đó để trả lời một câu hỏi. Đường đi không nhất thiết chỉ gồm các cấp trong một hierarchy: từ **cửa hàng** sang **danh sách đơn** thường là một thao tác *drill-through* tới bảng chi tiết, có bộ lọc và quyền truy cập phù hợp.

Ví dụ, **khu vực → cửa hàng** là một phân cấp địa lý hợp lý khi mỗi cửa hàng thuộc đúng một khu vực tại thời điểm báo cáo. Nhưng **cửa hàng → nhóm sản phẩm** không phải quan hệ cha–con tự nhiên: cùng một nhóm sản phẩm có thể bán ở nhiều cửa hàng. Muốn xem nhóm sản phẩm trong cửa hàng, nên dùng **cắt lát theo hai chiều** hoặc đường điều hướng liên chiều, đồng thời giữ rõ bộ lọc đang có.

Một lớp ngữ nghĩa hữu ích không nhất thiết là một phần mềm riêng. Nó có thể được triển khai bằng datamart và từ điển KPI có kiểm soát, mô hình ngữ nghĩa Power BI, mô hình dữ liệu trong Looker hoặc các định nghĩa chung trong nền tảng BI. Yêu cầu cốt lõi là **mọi người dùng cùng một ý nghĩa chỉ số và quan hệ dữ liệu**.

## 3. Bắt đầu từ grain, khóa và quan hệ trước khi vẽ cây

Giả sử doanh nghiệp bán hàng đa khu vực và muốn phân tích doanh thu từ cấp công ty đến từng dòng hàng. Một mô hình đề xuất:

| Bảng | Grain | Khóa/thuộc tính quan trọng |
|---|---|---|
| `FactSalesLine` | **Một dòng hàng trong một đơn** | `order_id`, `line_id`, `date_key`, `store_key`, `product_key`, `net_amount_vnd`. |
| `DimStore` | Một phiên bản cửa hàng hợp lệ trong khoảng thời gian áp dụng | `store_key` duy nhất, `store_id`, `region_code`, tên cửa hàng, mốc hiệu lực. |
| `DimDate` | Một ngày kinh doanh | `date_key`, ngày, tháng-năm, quý-năm, năm, lịch tài chính nếu có. |
| `DimProduct` | Một phiên bản sản phẩm theo quy tắc phân loại | `product_key`, SKU, nhóm sản phẩm, ngành hàng, mốc hiệu lực. |

Trong ví dụ học tập, một đơn chỉ thuộc **một cửa hàng tại thời điểm bán**, và mỗi dòng hàng thuộc một sản phẩm cùng nhóm phân loại tại thời điểm đó. `net_amount_vnd` của các dòng đã được phân bổ đúng giảm giá/điều chỉnh để **cộng các dòng ra doanh thu thuần của đơn**, không còn cần cộng tiền ở một bảng đơn cấp cao.

~~~mermaid
flowchart TD
    D["DimDate\nNăm → Quý → Tháng → Ngày"] --> F["FactSalesLine\n1 dòng / order_id + line_id"]
    S["DimStore\nKhu vực → Cửa hàng"] --> F
    P["DimProduct\nNgành hàng → Nhóm → SKU"] --> F
    F --> M["Measure chung\nDoanh thu, số đơn, AOV"]
    M --> V["Dashboard tổng quan và trang chi tiết"]
~~~

Trong mô hình sao, dimension thường lọc fact thông qua **khóa tương ứng với phiên bản hợp lệ**. Không nối hai fact khác grain trực tiếp chỉ vì chúng cùng có ngày và cửa hàng, vì quan hệ nhiều–nhiều có thể nhân bản số tiền.

Trước khi tạo hierarchy, cần xác định **mức nhỏ nhất có dữ liệu thực**, không suy diễn cấp chi tiết chưa có. Một fact chỉ lưu tổng doanh thu ngày × cửa hàng **không thể tự tạo danh sách đơn hàng**; muốn drill tới đơn cần có fact chi tiết hoặc nguồn drill-through hợp lệ khác.

## 4. Thiết kế những phân cấp có ý nghĩa nghiệp vụ

### 4.1. Phân cấp địa lý và tổ chức

~~~text
Toàn doanh nghiệp
├── Khu vực Bắc
│   ├── Cửa hàng HN01
│   └── Cửa hàng HN02
└── Khu vực Nam
    ├── Cửa hàng SG01
    └── Cửa hàng SG02
~~~

Một phân cấp tự nhiên cần trả lời: **mỗi cấp con có một cấp cha được xác định rõ không?**, cha–con áp dụng từ ngày nào, và các cấp có bao phủ hết phạm vi báo cáo không?

- **Strict hierarchy:** tại một thời điểm, mỗi cửa hàng có một khu vực cha duy nhất. Khi đó có thể cộng số tiền cửa hàng thành khu vực nếu các cửa hàng không chồng lặp.
- **Non-strict/many-to-many:** một cửa hàng đồng thời báo cáo cho hai vùng quản trị; cộng trực tiếp có thể **nhân đôi doanh thu**. Phải chọn một khu vực sở hữu cho KPI tổng hoặc xây quy tắc phân bổ có trọng số được duyệt; báo cáo đa vai trò thì mô tả rõ không được cộng theo hai vai trò.
- **Ragged/không đều tầng:** một đơn vị không có cấp “quận” hoặc “chi nhánh” trung gian. Không tự tạo cấp giả gây điều hướng khó hiểu; quy tắc bỏ cấp/nhóm chưa phân loại cần được thiết kế.
- **Thay đổi theo thời gian:** cửa hàng chuyển khu vực tháng 7. Báo cáo “theo khu vực tại thời điểm bán” phải dùng quan hệ có hiệu lực của tháng giao dịch; báo cáo “theo khu vực hiện tại” là một phép nhìn lại có chủ đích khác.

Nếu `DimStore` có lịch sử thay đổi kiểu SCD Type 2, `FactSalesLine.store_key` nên trỏ đến phiên bản `DimStore` đúng tại giao dịch. Nối fact với tất cả các phiên bản dựa trên mã `store_id` mà không xét hiệu lực sẽ nhân số dòng.

### 4.2. Phân cấp thời gian

Một đường thời gian phổ biến:

~~~text
Năm 2026
  → Quý II/2026
    → Tháng 06/2026
      → Ngày kinh doanh 02/06/2026
~~~

Các khóa cấp nên **chứa đủ ngữ cảnh**: dùng `2026-06` thay vì chỉ số tháng `06`, vì tháng 6 ở nhiều năm khác nhau không phải cùng một đối tượng báo cáo. Tuần ISO, tuần kinh doanh, tháng tài chính 4-4-5 và quý dương lịch có thể **không lồng nhau theo một cây duy nhất**; khi cần, xây hierarchy riêng cho từng lịch và ghi rõ quy tắc.

**Ngày trong fact** có thể là ngày tạo đơn, ngày thanh toán, ngày giao hoặc ngày ghi sổ. Dashboard phải chỉ rõ đang dùng vai trò ngày nào. Một measure doanh thu thuần theo ngày thanh toán không được âm thầm đổi thành ngày giao khi người dùng drill từ tháng xuống ngày.

### 4.3. Phân cấp sản phẩm

Một ví dụ là **Ngành hàng → Nhóm sản phẩm → SKU**. Mỗi SKU thuộc một nhóm theo chính sách phân loại tại kỳ cần báo cáo. Nếu một SKU nằm trong nhiều nhóm phục vụ phân tích marketing, đó là quan hệ nhiều–nhiều cần cơ chế gán vai trò/bridge hoặc phân bổ, không mặc nhiên là cây duy nhất.

Tên hiển thị có thể trùng ở các nhánh; sử dụng **khóa ổn định** làm định danh cha/con. Ví dụ tên “Phụ kiện” có thể xuất hiện dưới hai ngành hàng khác nhau; dùng tên đơn thuần làm khóa nhóm dễ gộp nhầm.

## 5. Tổ chức đường đi từ tổng quan đến chi tiết

Với báo cáo doanh thu, một đường đi hợp lý là:

~~~mermaid
flowchart TD
    A["Tổng quan\nDoanh thu + số đơn + AOV toàn công ty"] --> B["Drill-down\nSo sánh theo khu vực"]
    B --> C["Drill-down\nDanh sách cửa hàng trong khu vực"]
    C --> D["Drill-through\nDanh sách đơn thuộc cửa hàng và kỳ"]
    D --> E["Chi tiết từng đơn\nCác dòng sản phẩm, trạng thái, kiểm tra"]
    E --> F["Điều tra nguyên nhân\nNguồn giao dịch / ghi chú đối soát"]
    C --> G["Đổi chiều phân tích\nNhóm sản phẩm trong cửa hàng đã chọn"]
~~~

| Tương tác | Hành vi | Ví dụ |
|---|---|---|
| **Drill-down** | Đi từ một cấp cha xuống các cấp con trong một hierarchy | Chọn Bắc → HN01/HN02. |
| **Drill-up** | Trở lại cấp cha, vẫn giữ ngữ cảnh phù hợp | Từ HN01 trở lại tổng Bắc. |
| **Drill-through** | Mở trang/bảng khác với **bộ lọc ngữ cảnh** được truyền theo | Từ HN01 tháng 6 → danh sách order_id của HN01 tháng 6. |
| **Cross-filter/cross-highlight** | Chọn một đối tượng để lọc hoặc tô sáng các biểu đồ liên quan | Chọn Bắc để biểu đồ nhóm sản phẩm chỉ còn đơn Bắc. |
| **Đổi chiều phân tích** | Đổi từ hierarchy địa lý sang sản phẩm, khách hàng hoặc kênh | Bắc → phân bố theo nhóm sản phẩm, giữ bộ lọc Bắc. |

**Một cú nhấp vào biểu đồ không tự bảo đảm drill đúng.** Cần biết bộ lọc nào đã được giữ, loại bỏ hoặc đặt lại: tháng, kênh, đơn vị tiền, trạng thái đơn, khu vực và quyền người dùng. Trang chi tiết nên hiển thị **breadcrumb** như `Toàn doanh nghiệp / Bắc / HN01`, cùng các chip bộ lọc và lựa chọn quay lên.

Khi mở trang đơn hàng, truyền **khóa `store_id`/phiên bản định danh thích hợp** thay vì chỉ tên hiển thị. Nếu hai cửa hàng cùng tên, lọc theo tên có thể lộ thêm dữ liệu ngoài phạm vi. Chỉ truyền các bộ lọc được mô hình và chính sách quyền truy cập hỗ trợ; không tin vào tham số URL do người dùng có thể chỉnh tay.

## 6. Ví dụ dữ liệu: doanh thu từ công ty đến từng dòng đơn

Giả sử có **8 dòng hàng thuộc 6 đơn**, tất cả đã được chuẩn hóa, hợp lệ và thuộc **tháng 06/2026** theo ngày kinh doanh tại Việt Nam. Dữ liệu **minh họa**, đơn vị VND, không có dòng hoàn tiền hay đơn bị hủy. Mỗi đơn thuộc một cửa hàng duy nhất; các dòng của một đơn được phân bổ tiền đúng nên cộng được doanh thu.

| Ngày | Khu vực | Cửa hàng | Đơn | Dòng | Nhóm sản phẩm | Doanh thu thuần (VND) |
|---|---|---|---|---:|---|---:|
| 02/06 | Bắc | HN01 | O101 | 1 | Phụ kiện | 500.000 |
| 02/06 | Bắc | HN01 | O101 | 2 | Máy tính | 800.000 |
| 03/06 | Bắc | HN02 | O103 | 1 | Máy tính | 1.200.000 |
| 02/06 | Nam | SG01 | O201 | 1 | Máy tính | 800.000 |
| 02/06 | Nam | SG01 | O201 | 2 | Phụ kiện | 100.000 |
| 03/06 | Nam | SG02 | O202 | 1 | Phụ kiện | 400.000 |
| 03/06 | Nam | SG02 | O203 | 1 | Máy tính | 600.000 |
| 03/06 | Nam | SG02 | O204 | 1 | Phụ kiện | 100.000 |

### 6.1. Các mức tổng hợp cần đối soát

| Mức | Phân nhóm | Doanh thu thuần | Số đơn duy nhất |
|---|---|---:|---:|
| Toàn doanh nghiệp | Tất cả | **4.500.000 VND** | **6** |
| Khu vực | Bắc | **2.500.000 VND** | **2** |
| Khu vực | Nam | **2.000.000 VND** | **4** |
| Cửa hàng | HN01 | 1.300.000 VND | 1 |
| Cửa hàng | HN02 | 1.200.000 VND | 1 |
| Cửa hàng | SG01 | 900.000 VND | 1 |
| Cửa hàng | SG02 | 1.100.000 VND | 3 |

Kiểm tra: **2.500.000 + 2.000.000 = 4.500.000 VND** và **1.300.000 + 1.200.000 + 900.000 + 1.100.000 = 4.500.000 VND**. Số đơn của các cửa hàng cũng cộng thành 6 **chỉ vì giả định mỗi đơn thuộc đúng một cửa hàng**. Với đơn có thể thuộc nhiều đơn vị, cần làm rõ grain và quy tắc phân bổ.

Khi drill **Bắc → HN01 → O101**, dashboard lần lượt hiển thị **2.500.000 → 1.300.000 → 1.300.000 VND**; tại O101, hai dòng **500.000 + 800.000 = 1.300.000 VND**. Chỉ số cha không phải lúc nào cũng bằng một nhánh con được chọn; tại cửa hàng HN01, ở ví dụ này chỉ có một đơn nên số trùng.

### 6.2. Đi theo phân cấp ngày và sản phẩm

- **Theo ngày** trong tháng: 02/06 có **2.200.000 VND** (O101 và O201); 03/06 có **2.300.000 VND** (O103, O202, O203, O204). Tổng hai ngày bằng **4.500.000 VND**.
- **Theo nhóm sản phẩm:** Máy tính **3.400.000 VND**, Phụ kiện **1.100.000 VND**. Hai nhóm cộng bằng **4.500.000 VND**, vì từng dòng hàng chỉ thuộc một nhóm và doanh thu đã được phân bổ ở hạt dòng.
- **Theo nhóm sản phẩm tại khu vực Bắc:** Máy tính **2.000.000 VND**, Phụ kiện **500.000 VND**. Đây là kết quả **kết hợp bộ lọc địa lý với chiều sản phẩm**, không phải coi nhóm sản phẩm là “cửa hàng con” của Bắc.

### 6.3. Chỉ số không thể cộng như doanh thu

**AOV thuần = doanh thu thuần / số đơn duy nhất** trong phạm vi bộ lọc. Với dữ liệu ví dụ:

| Phạm vi | Doanh thu | Số đơn | AOV thuần |
|---|---:|---:|---:|
| Bắc | 2.500.000 | 2 | **1.250.000 VND/đơn** |
| Nam | 2.000.000 | 4 | **500.000 VND/đơn** |
| Toàn doanh nghiệp | 4.500.000 | 6 | **750.000 VND/đơn** |

Nếu lấy trung bình đơn giản của hai AOV khu vực thì `(1.250.000 + 500.000)/2 = 875.000` VND, **sai** so với AOV toàn công ty **750.000 VND**. Cách đúng là **tổng tử số / tổng mẫu số** sau khi áp dụng cùng bộ lọc. Với tỷ lệ chuyển đổi, biên lợi nhuận, tỷ lệ hoàn tiền cũng cần tổng hợp lại tử số/mẫu số tương ứng, không cộng các tỷ lệ.

**Số đơn theo nhóm sản phẩm cũng không cộng đơn giản:** trong ví dụ, nhóm Máy tính xuất hiện ở **4 đơn** (O101, O103, O201, O203); Phụ kiện cũng ở **4 đơn** (O101, O201, O202, O204). Cộng 4 + 4 = 8 **không phải 8 đơn toàn doanh nghiệp** vì O101 và O201 chứa cả hai nhóm. Ở mức tổng phải tính lại `COUNT(DISTINCT order_id)` trên tập dòng đã lọc.

## 7. Định nghĩa measure và hợp đồng phân cấp trong semantic layer

Mỗi measure cần hợp đồng nhất quán để Excel, Power BI, Tableau, Looker hay truy vấn SQL trực tiếp không tự diễn giải khác nhau.

| Thuộc tính hợp đồng | `net_revenue_vnd` | `paid_orders` | `net_aov_vnd` |
|---|---|---|---|
| **Ý nghĩa** | Tổng thuần đã phân bổ đến dòng hàng hợp lệ | Số đơn hợp lệ duy nhất | Thuần bình quân mỗi đơn hợp lệ |
| **Grain gốc** | `order_id + line_id` | Khóa `order_id` trên các dòng hợp lệ | Measure dẫn xuất |
| **Công thức** | `SUM(net_amount_vnd)` | `COUNT(DISTINCT order_id)` | `net_revenue_vnd / paid_orders` |
| **Đơn vị** | VND | Đơn | VND/đơn |
| **Tổng hợp qua hierarchy** | Cộng nếu các nhóm con không chồng doanh thu | Tính distinct lại trong ngữ cảnh mới | Chia lại tổng tiền cho tổng đơn, không AVG các AOV cấp con |
| **Thời gian** | `business_date` theo quy tắc đã duyệt | Cùng ngày/kỳ với tập dòng | Theo cùng tập đơn với doanh thu |
| **Bộ lọc bắt buộc** | Trạng thái, chính sách hoàn tiền, phạm vi tổ chức | Tập đơn tương ứng | Kế thừa hai measure đầu |
| **Điều kiện biên** | NULL/điều chỉnh phải theo data contract | Khóa NULL phải được xử lý trước báo cáo | Nếu số đơn = 0, trả NULL hoặc trạng thái không xác định |

Trong thực tế, chỉ số `paid_orders` có thể được định nghĩa trên **fact đơn** riêng để xử lý đầy đủ trạng thái thanh toán, không nhất thiết trên fact dòng hàng. Khi ấy semantic layer phải bảo đảm **cùng tập đơn** với `net_revenue_vnd` trước khi dùng tính AOV và tránh nối hai fact thành quan hệ nhiều–nhiều.

### Hợp đồng hierarchy

Đối với hierarchy `region_to_store`, ghi rõ: mã hierarchy, các cấp `region_code → store_id`, khóa từng cấp, nhãn hiển thị, cha áp dụng theo thời gian nào, tập cửa hàng được tính, chính sách “Chưa gán khu vực”, bộ lọc mặc định, owner và phiên bản. Tương tự, hierarchy ngày phải ghi **calendar** dương lịch hay tài chính, vai trò ngày và timezone.

**Không dùng nhãn hiển thị làm khóa định danh.** Hai cửa hàng có tên trùng nhau vẫn phải là hai `store_id` riêng. Khi một khu vực đổi tên mà mã không đổi, báo cáo có thể cập nhật tên hiển thị mà không làm mất khả năng đối soát lịch sử, tùy chính sách phiên bản đã duyệt.

## 8. SQL mẫu: tổng hợp theo nhiều cấp mà vẫn đối soát được

Đoạn SQL PostgreSQL sau **chạy độc lập**, tạo đúng tám dòng minh họa ở mục 6 bằng `VALUES` rồi dùng `ROLLUP` để nhận một kết quả có cả **toàn công ty, khu vực và cửa hàng**. Trong dữ liệu thực, thay CTE `sales_lines` bằng mart fact đã chuẩn hóa ở đúng grain và kỳ.

~~~sql
WITH sales_lines (
    business_date, region_code, store_id,
    order_id, line_id, category, net_amount_vnd
) AS (
    VALUES
        (DATE '2026-06-02', 'BAC', 'HN01', 'O101', 1, 'PHU_KIEN',  500000::numeric),
        (DATE '2026-06-02', 'BAC', 'HN01', 'O101', 2, 'MAY_TINH',  800000::numeric),
        (DATE '2026-06-03', 'BAC', 'HN02', 'O103', 1, 'MAY_TINH', 1200000::numeric),
        (DATE '2026-06-02', 'NAM', 'SG01', 'O201', 1, 'MAY_TINH',  800000::numeric),
        (DATE '2026-06-02', 'NAM', 'SG01', 'O201', 2, 'PHU_KIEN',  100000::numeric),
        (DATE '2026-06-03', 'NAM', 'SG02', 'O202', 1, 'PHU_KIEN',  400000::numeric),
        (DATE '2026-06-03', 'NAM', 'SG02', 'O203', 1, 'MAY_TINH',  600000::numeric),
        (DATE '2026-06-03', 'NAM', 'SG02', 'O204', 1, 'PHU_KIEN',  100000::numeric)
)
SELECT
    CASE WHEN GROUPING(region_code) = 1
         THEN 'ALL_REGIONS' ELSE region_code END AS region_level,
    CASE WHEN GROUPING(store_id) = 1
         THEN 'ALL_STORES' ELSE store_id END AS store_level,
    SUM(net_amount_vnd) AS net_revenue_vnd,
    COUNT(DISTINCT order_id) AS unique_orders,
    COUNT(*) AS order_lines
FROM sales_lines
GROUP BY ROLLUP (region_code, store_id)
ORDER BY
    GROUPING(region_code) DESC,
    region_code,
    GROUPING(store_id) DESC,
    store_id;
~~~

Kết quả doanh thu phải có **7 dòng tổng hợp**: **1 dòng toàn công ty (4.500.000)**, **2 dòng khu vực (2.500.000; 2.000.000)** và **4 dòng cửa hàng (1.300.000; 1.200.000; 900.000; 1.100.000)**. Trong cú pháp `ROLLUP(region_code, store_id)`, SQL tạo đúng các cấp `(region, store)`, `(region)` và `()`; sẽ **không** tạo tổng theo store riêng bỏ qua region. `GROUPING()` giúp phân biệt các hàng tổng hợp với trường hợp khóa vùng/cửa hàng thực sự là NULL.

Để mở danh sách đơn khi người dùng chọn **Nam → SG02**, có thể dùng truy vấn tham khảo sau trên bảng mart chi tiết đã được dựng từ cùng nguồn:

~~~sql
-- Giả định mart_sales_line có đúng một dòng / order_id + line_id,
-- và region_code được gán theo khu vực có hiệu lực lúc bán.
SELECT
    order_id,
    SUM(net_amount_vnd) AS net_revenue_vnd,
    COUNT(*) AS line_count
FROM mart_sales_line
WHERE business_date >= DATE '2026-06-01'
  AND business_date < DATE '2026-07-01'
  AND region_code = 'NAM'
  AND store_id = 'SG02'
GROUP BY order_id
ORDER BY order_id;
~~~

Với dữ liệu ví dụ, trang chi tiết phải liệt kê **O202 = 400.000**, **O203 = 600.000**, **O204 = 100.000 VND**, cộng thành **1.100.000 VND**. Query thật phải có bộ lọc trạng thái nghiệp vụ và quyền truy cập tương đương measure tổng quan. Nếu người dùng chọn thêm một kênh hoặc nhóm khách hàng trên dashboard, trang drill-through phải giữ hoặc hiển thị rõ những điều kiện đó.

## 9. Triển khai trong Excel, Power BI, Tableau và Looker

Các công cụ hỗ trợ drill theo cách khác nhau, nhưng nên bắt đầu từ cùng một datamart và từ điển measure:

| Công cụ | Cách triển khai gợi ý | Kiểm soát bắt buộc |
|---|---|---|
| **Excel / Power Query / PivotTable** | Nạp bảng fact/dimension đã chuẩn hóa, tổ chức các cấp vùng/cửa hàng và năm/tháng/ngày thành trường phân nhóm; dùng PivotTable mở rộng/thu gọn cấp | Không cộng cột tổng khu vực lặp trong mỗi cửa hàng; để drill tới đơn cần bảng chi tiết và bộ lọc đúng. |
| **Power BI** | Tạo hierarchy trong DimStore, DimDate, DimProduct; measure DAX dùng chung; bật drill-down trong visual và trang drill-through theo khóa lọc | Quản lý active/inactive date relationships, filter context, row-level security và kiểm tra AOV ở mọi cấp. |
| **Tableau** | Tạo hierarchies cho dimension, dùng dấu cộng/trừ để mở cấp và dashboard filter action, trang chi tiết | Phân biệt filter action với drill-down; tránh aggregation bị thay đổi khi dùng join/LOD khác grain. |
| **Looker** | Định nghĩa dimension groups/đường drill fields và measure trong LookML hoặc semantic model tương đương | Khai báo primary key, join relationship, filter và quyền ở mức mô hình, kiểm tra trường hợp fanout. |

Ví dụ DAX **minh họa** trong Power BI khi bảng `FactSalesLine` đã có một dòng mỗi `order_id + line_id` hợp lệ, và `OrderId` không NULL:

~~~dax
Net Revenue VND = SUM ( FactSalesLine[NetAmountVND] )

Orders = DISTINCTCOUNT ( FactSalesLine[OrderId] )

Net AOV VND = DIVIDE ( [Net Revenue VND], [Orders] )
~~~

Đây là measure ở mức cơ bản: các bộ lọc ngày, cửa hàng, sản phẩm và điều kiện hợp lệ phải được thiết lập đúng ở model/source; DAX không tự giải quyết việc một đơn có nhiều trạng thái, giao dịch hoàn nhiều lần hoặc khóa fact bị nhân qua JOIN. Khi sản phẩm được chọn, `Orders` đếm **đơn có ít nhất một dòng thuộc sản phẩm đó**; nó có thể được đếm lại ở nhóm sản phẩm khác, nên không cộng số đơn từng nhóm lên tổng.

### Thiết kế trải nghiệm

Ở trang tổng quan, dùng KPI cards cho doanh thu/số đơn/AOV, một biểu đồ doanh thu theo khu vực và bộ lọc kỳ. Tại trang vùng, giữ bộ lọc kỳ và mở danh sách cửa hàng. Tại trang cửa hàng, hiển thị doanh thu theo ngày, nhóm sản phẩm và nút/biểu đồ dẫn tới chi tiết đơn. Trang đơn cần hiển thị khóa đơn, ngày, các dòng hàng, tổng tiền và trạng thái đối soát nếu được phép truy cập.

Hiển thị rõ các thông tin: **đường dẫn hiện tại**, **kỳ**, **múi giờ/ngày nghiệp vụ**, **đơn vị tiền**, **thời điểm dữ liệu (as-of)** và **trạng thái tạm tính/đã chốt**. Một đường drill tốt cũng giúp người dùng quay lên và trả về ngữ cảnh ban đầu, tránh để thay đổi bộ lọc ở trang chi tiết làm người dùng tưởng KPI tổng công ty đã đổi định nghĩa.

## 10. Những trường hợp phân cấp có thể làm sai số liệu

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Tổng vùng lớn hơn tổng công ty | Cửa hàng được gắn nhiều khu vực; join dimension theo mã mà bỏ điều kiện phiên bản | Xác định cha tại một thời điểm hoặc mô hình phân bổ; kiểm tra khóa và fanout. |
| Tổng doanh thu đúng nhưng số đơn theo nhóm cộng vượt tổng | Một đơn chứa nhiều nhóm sản phẩm | COUNT DISTINCT tại ngữ cảnh hiện tại; không cộng distinct count giữa nhóm chồng lặp. |
| AOV công ty lệch AOV vùng | Lấy AVG của AOV đã tính theo vùng | Tính lại tổng doanh thu / tổng số đơn trên tập lọc. |
| Drill theo tháng cho ra ngày thuộc tháng khác | Cấp tháng chỉ có số 1–12, thiếu năm; hoặc dùng nhầm vai trò ngày | Dùng year-month key, kiểm tra đường lọc DimDate và định nghĩa mốc nghiệp vụ. |
| Khi lọc sản phẩm, chỉ số số đơn biến động không như kỳ vọng | Đếm đơn chứa sản phẩm thay vì tổng đơn toàn công ty | Công bố phạm vi `Orders` và cách bộ lọc sản phẩm tác động đến mẫu số. |
| Một cửa hàng chuyển vùng làm thay đổi lịch sử | Dimension chỉ lưu vùng hiện tại | Lưu quan hệ có thời điểm hiệu lực hoặc ghi rõ báo cáo dùng cơ cấu tổ chức hiện tại. |
| Đường drill mất dữ liệu | Cấp con thiếu khóa cha, sự kiện đến muộn, dimension nạp sau fact | Theo dõi orphan keys, nhóm Chưa xác định, data quality và chính sách bổ sung. |
| Trang đơn có nhiều người xem thấy dữ liệu ngoài quyền | Drill-through truyền khóa nhưng không áp dụng bảo mật nguồn | Áp dụng RLS/authorization ở dataset/query; kiểm tra quyền ở mọi cấp và export. |
| Drill chậm khi đi xuống cấp cuối | Nhiều dòng fact, bộ lọc không đẩy xuống nguồn, truy vấn fanout | Aggregate trước cho cấp trên, tối ưu partition/index, phân trang detail, thử concurrency. |

**Tồn kho/backlog** là measure *semi-additive*: có thể cộng giữa cửa hàng độc lập **ở cùng một mốc ngày**, nhưng không cộng tồn cuối ngày qua nhiều ngày như doanh thu phát sinh. Khi hierarchy thời gian đi từ ngày lên tháng, cần một quy tắc riêng, ví dụ **tồn cuối tháng**, **bình quân tồn theo ngày** hoặc chỉ số dòng vào/ra; không mặc nhiên lấy `SUM(backlog_eod)`.

Một phân cấp có các cấp con không bao phủ đủ toàn bộ nhóm cha cũng gây sai: doanh thu của cửa hàng chưa gắn khu vực bị rơi mất khi drill khu vực. Có thể dùng nhóm **Chưa phân loại** có thể truy vết, nhưng chỉ khi chính sách báo cáo cho phép và đảm bảo tổng toàn công ty vẫn đối soát được.

## 11. Bảo mật, hiệu năng và khả năng tái hiện kết quả

### Bảo mật theo cấp và theo bản ghi

Người quản lý khu vực Bắc có thể được quyền xem tổng và các cửa hàng Bắc nhưng không được xem danh sách khách của Nam; người xem tổng công ty chưa chắc được xem thông tin cá nhân từng đơn. Vì vậy:

1. **Áp quyền trên nguồn dữ liệu hoặc semantic model**, không chỉ ẩn nút drill trong giao diện.
2. Kiểm tra quyền khi đổi trang, xuất Excel/CSV, truy vấn API và sử dụng liên kết trực tiếp đến chi tiết.
3. Truyền khóa đối tượng và bộ lọc có thể kiểm tra, hạn chế đưa thông tin nhạy cảm vào URL hoặc tiêu đề trang.
4. Dùng dữ liệu tổng hợp/ẩn danh nếu người xem chỉ cần nguyên nhân xu hướng, chưa có quyền xem giao dịch nhận diện cá nhân.

Đối với row-level security, cần kiểm tra cả **tổng cha** có phản ánh phạm vi được phép hay không. Nếu một người chỉ được phép xem Bắc, KPI “Toàn doanh nghiệp” trên trang của họ có thể thực tế là **tổng trong phạm vi quyền**, nên tên hiển thị và trải nghiệm phải giúp họ hiểu điều đó.

### Hiệu năng khi mở nhiều cấp

Thay vì để dashboard truy vấn toàn bộ đơn ở mọi tương tác, có thể lưu bảng doanh thu đã tổng hợp theo ngày × cửa hàng, sử dụng aggregation phù hợp cho cấp tổng quan, rồi mở fact dòng đơn khi drill-through. Tuy nhiên, bảng tổng hợp và fact chi tiết cần **cùng định nghĩa KPI, cùng kỳ, cùng quyền và cùng as-of**; hai nguồn có lịch làm mới khác nhau có thể làm tổng và chi tiết lệch tạm thời.

Đo ít nhất P95 phản hồi tại cấp công ty, khu vực, cửa hàng và đơn, số người dùng đồng thời, lượng dữ liệu quét và số query phát sinh khi mở trang. Thực hiện kiểm thử ở mức dữ liệu thực tế và các tổ hợp bộ lọc thường dùng, không chỉ với vài dòng mẫu.

### Lưu phiên bản để giải thích lịch sử

Nếu một đơn tháng 6 được điều chỉnh sau ngày chốt, tổng vùng và chi tiết đơn cần cùng phiên bản của dữ liệu tháng 6 khi được so sánh. Lưu **report_as_of_at**, phiên bản định nghĩa measure và trạng thái chốt; có chính sách dữ liệu đến muộn, điều chỉnh kỳ cũ và công bố lại. Truy vấn lại nguồn hiện tại mà không có lịch sử không bảo đảm tái hiện được dashboard đã phát hành.

## 12. Kiểm thử đường drill trước khi phát hành

Một danh sách kiểm thử thực tế:

1. **Đúng grain và khóa:** mỗi `(order_id, line_id)` có một dòng hợp lệ; `DimStore.store_key` và các khóa dimension không tạo fanout.
2. **Bao phủ cha–con:** mỗi cửa hàng thuộc một vùng được duyệt tại ngày giao dịch; các cửa hàng chưa phân loại được ghi nhận; mọi vùng cần báo cáo đều có đường đi hợp lệ.
3. **Đối soát số cộng được:** tổng dòng → đơn → cửa hàng → vùng → toàn công ty cho cùng kỳ, trạng thái và as-of phải khớp (trong ví dụ là 4.500.000 VND).
4. **Đo không cộng được:** AOV và tỷ lệ tính lại từ tử số/mẫu số; số đơn distinct không cộng qua nhóm sản phẩm chồng lặp.
5. **Giữ ngữ cảnh:** drill Bắc → HN01 vẫn giữ tháng 6, trạng thái đơn, đơn vị tiền; đường quay lên khôi phục phạm vi hợp lý.
6. **Ngày và thời gian:** năm–quý–tháng–ngày đúng lịch; không lấy tháng “06” gộp mọi năm; các vai trò ngày không bị đổi khi drill.
7. **Phân quyền:** người dùng từng vai trò chỉ thấy đúng tổng, chi tiết, thông tin giao dịch và chức năng export được cho phép.
8. **Dữ liệu chưa đủ:** thông báo tạm tính, thiếu dimension, không có đơn, tổng bằng 0 và các trường hợp không thể chia.
9. **Hiệu năng:** truy vấn cấp chi tiết có giới hạn số dòng hoặc phân trang; thao tác giữa các cấp đạt SLA trên dữ liệu thật.
10. **Phiên bản:** tổng/chi tiết từ cùng lần chốt, có thể so khớp một bản report đã phát hành với giao dịch gốc.

### Điều kiện nghiệm thu minh họa

Với dữ liệu mục 6, sau khi chọn **Bắc**, tổng doanh thu phải là **2.500.000 VND**; mở HN01 phải là **1.300.000 VND**; trang đơn trả đúng **O101**, có hai dòng **500.000** và **800.000 VND**. Khi quay lại toàn công ty, doanh thu trở lại **4.500.000 VND**, `Orders = 6` và `AOV = 750.000 VND`. Nếu lọc riêng **Phụ kiện**, doanh thu thuần thành **1.100.000 VND**, số đơn có phụ kiện là **4**, và KPI phải ghi rõ số đơn đang được hiểu theo **ngữ cảnh sản phẩm**.

## 13. Bài tập áp dụng và tự đối chiếu

Sử dụng nguyên bộ **8 dòng hàng thuộc 6 đơn** ở mục 6, cùng định nghĩa `net_amount_vnd`, khóa đơn, lịch và phân loại sản phẩm. Chỉ dùng số đã cho; không tự thêm đơn, hoàn tiền hoặc thay đổi doanh thu.

**Yêu cầu:**

1. Vẽ hoặc mô tả hai hierarchy phù hợp cho bảng này: một cho địa lý, một cho thời gian. Chỉ rõ cấp chi tiết nào cần *drill-through* thay vì coi là cấp con tự nhiên của địa lý.
2. Tính doanh thu và số đơn duy nhất của **Bắc**, **Nam**, rồi kiểm tra với tổng công ty.
3. Khi drill **Nam → SG02**, cho biết các `order_id` được hiển thị và tổng doanh thu SG02. Nêu bộ lọc cần giữ.
4. Tính AOV toàn công ty và giải thích vì sao không lấy trung bình đơn giản hai AOV khu vực.
5. Tính doanh thu và số đơn duy nhất cho mỗi nhóm **Máy tính** và **Phụ kiện**. Tại sao tổng hai số đơn nhóm vượt số đơn toàn công ty?
6. Giả sử sau ngày chốt, cửa hàng HN02 được chuyển sang khu vực Nam. Với báo cáo “theo khu vực tại thời điểm bán”, bạn cần chọn phiên bản `DimStore` nào và nên kiểm tra điều gì để tổng không bị đếm đôi?

### Đáp án tự đối chiếu

| Nội dung | Kết quả |
|---|---|
| Hierarchy địa lý | Toàn doanh nghiệp → Khu vực → Cửa hàng; từ cửa hàng **drill-through** sang danh sách đơn rồi mở từng dòng hàng. |
| Hierarchy thời gian | Năm → Quý → Tháng-năm → Ngày kinh doanh, có mã tháng chứa năm và lịch đã duyệt. |
| Doanh thu và đơn Bắc | **2.500.000 VND**, **2 đơn** (O101, O103). |
| Doanh thu và đơn Nam | **2.000.000 VND**, **4 đơn** (O201, O202, O203, O204). |
| Tổng đối soát | 2.500.000 + 2.000.000 = **4.500.000 VND**; 2 + 4 = **6 đơn** trong giả định mỗi đơn một khu vực. |
| Drill Nam → SG02 | O202: 400.000; O203: 600.000; O204: 100.000; tổng **1.100.000 VND**, **3 đơn**. Giữ kỳ 06/2026, vùng Nam, cửa hàng SG02 và chính sách trạng thái hợp lệ. |
| AOV toàn công ty | 4.500.000 / 6 = **750.000 VND/đơn**; trung bình AOV Bắc và Nam không có trọng số cho **875.000 VND**, không đúng. |
| Máy tính | **3.400.000 VND**, **4 đơn duy nhất**. |
| Phụ kiện | **1.100.000 VND**, **4 đơn duy nhất**. |
| Vì sao số đơn nhóm không cộng được | O101 và O201 chứa cả hai nhóm; cộng 4 + 4 đếm hai đơn đó hai lần; toàn công ty vẫn là **6 đơn**. |
| Đổi khu vực sau kỳ bán | Dùng phiên bản `DimStore` có hiệu lực tại ngày giao dịch, kiểm tra đúng một phiên bản khớp mỗi dòng fact; không nối mọi phiên bản theo `store_id` để tránh fanout. |

## 14. Ghi nhớ

Một đường đi phân tích tốt bắt đầu từ **grain của fact**, tiếp theo là **phân cấp có khóa và quan hệ cha–con hợp lệ**, rồi đến **measure có quy tắc tổng hợp đúng**. Drill-down mở cấp trong một hierarchy; drill-through đưa người dùng đến dữ liệu chi tiết có bộ lọc và quyền được giữ rõ ràng. Khi mọi cấp chia sẻ cùng định nghĩa KPI, ngày nghiệp vụ, as-of và quy tắc đối soát, dashboard trong Excel, Power BI, Tableau hoặc Looker sẽ giúp đi từ phát hiện biến động đến điều tra nguyên nhân mà không làm thay đổi ý nghĩa của con số.
