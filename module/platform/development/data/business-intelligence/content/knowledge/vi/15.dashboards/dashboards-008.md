# Kiểm tra tính nhất quán của bộ lọc, tổng số và trạng thái lựa chọn

## 1. Vì sao dashboard đúng số liệu vẫn có thể dẫn tới quyết định sai?

Trưởng phòng kinh doanh mở dashboard doanh thu, thấy tổng công ty là **7.000.000 VND**, bấm chọn khu vực Bắc và nhìn thấy biểu đồ kênh bán thay đổi. Một thẻ KPI vẫn giữ 7.000.000 VND, bảng bên dưới chỉ còn 3.600.000 VND, còn tệp Excel xuất ra có 4.500.000 VND. Cả ba số đều có thể là kết quả hợp lệ của những **phạm vi lọc khác nhau**, nhưng nếu giao diện không giải thích phạm vi nào đang áp dụng, người dùng sẽ khó biết số nào phục vụ quyết định.

Trong **BUSINESS_INTELLIGENCE**, bảng điều khiển (*dashboard*) phải nối liền định nghĩa chỉ số, mô hình dữ liệu, thao tác lọc, lựa chọn và đối soát. Nội dung bài này thuộc chương **Bảng điều khiển**, tập trung vào ba câu hỏi:

1. **Bộ lọc có nhất quán không?** Lựa chọn một khu vực, thời gian hoặc kênh có tác động đúng đến tất cả thành phần cần tác động không?
2. **Tổng số có khớp không?** Số trong KPI, bảng, biểu đồ và tệp xuất có cùng kỳ, grain, phạm vi và quy tắc tổng hợp không?
3. **Trạng thái lựa chọn có rõ không?** Người dùng có biết đang chọn một/nhiều mục, đang tô sáng hay thực sự lọc, dữ liệu đã tải xong hay chưa, và cách đưa dashboard về trạng thái mặc định không?

Sau bài học, người học có thể mô tả hợp đồng bộ lọc, phân biệt lọc với tô sáng, dựng phép kiểm tra tổng số, thiết kế trạng thái tương tác, áp dụng nguyên tắc tương ứng trên **Excel, Power BI, Tableau và Looker**, và xây bộ kiểm thử có kết quả kỳ vọng rõ ràng.

## 2. Cấu trúc trạng thái của một dashboard

Một dashboard không chỉ có dữ liệu và biểu đồ: tại mỗi thời điểm nó có **trạng thái**. Có thể mô tả bằng các nhóm thuộc tính sau:

| Nhóm trạng thái | Ví dụ | Điều người dùng cần thấy |
|---|---|---|
| **Dữ liệu** | Kỳ tháng 6/2026; as-of 03/06/2026 08:00; đã chốt/tạm tính | Kỳ và độ mới của số liệu, nguồn kiểm chứng. |
| **Phạm vi truy cập** | Người dùng có quyền xem Bắc và Nam hoặc chỉ Bắc | “Toàn bộ” có nghĩa là toàn bộ **trong phạm vi quyền**. |
| **Bộ lọc cố định** | Chỉ đơn PAID, tiền VND, ngày kinh doanh | Điều kiện cấu thành KPI hoặc chính sách báo cáo. |
| **Bộ lọc tương tác** | Chọn Bắc, WEB, ngày 01/06 | Những điều kiện đang thu hẹp dữ liệu. |
| **Lựa chọn trên biểu đồ** | Nhấp thanh Bắc để lọc hoặc làm nổi bật trong các biểu đồ khác | Đối tượng nào đang chọn, tác động là lọc hay tô sáng. |
| **Điều hướng** | Trang tổng quan → vùng → cửa hàng → đơn hàng | Breadcrumb, đường quay lại, những bộ lọc được giữ. |
| **Vận hành** | Đang tải, tải lỗi, không có giao dịch, dữ liệu chưa đủ | Không biến lỗi thành “0 doanh thu”. |
| **Phiên bản hiển thị** | Định nghĩa KPI v2; snapshot dữ liệu đã phát hành | Có thể tái hiện khi số liệu kỳ cũ thay đổi. |

Một cách nhìn hữu ích là định nghĩa tập dữ liệu đủ điều kiện của từng visual:

~~~text
Tập được phép truy cập
  ∩ điều kiện KPI và chất lượng nguồn
  ∩ bộ lọc kỳ / trang / visual
  ∩ lựa chọn tương tác có hiệu lực lọc
  = tập bản ghi dùng để tính measure của visual đó
~~~

Đây là mô hình logic, không phải cú pháp của một công cụ. **Không mặc nhiên mọi visual luôn có cùng bộ lọc**: một thẻ “Toàn doanh nghiệp” cố ý giữ bối cảnh tổng quan có thể không chịu một bộ lọc chỉ tác động lên bảng cửa hàng. Trường hợp đó phải được **đặt tên và chú thích rõ**, không để người dùng hiểu nhầm hai số đang cùng phạm vi.

## 3. Bộ dữ liệu chung để kiểm thử tất cả trạng thái

Giả sử doanh nghiệp theo dõi **8 đơn thanh toán hợp lệ** trong hai ngày kinh doanh 01–02/06/2026 theo múi giờ **Asia/Ho_Chi_Minh**. Mỗi dòng dưới đây là **một đơn duy nhất**, không có đơn bị hoàn/hủy, không có bản gửi trùng, đã quy đổi về VND và đã đối soát tại cùng bản dữ liệu. Khu vực và kênh bán là các nhóm **loại trừ nhau** tại thời điểm bán. Mọi con số chỉ phục vụ học tập.

| Đơn | Ngày nghiệp vụ | Khu vực | Kênh | Doanh thu thuần (VND) |
|---|---|---|---|---:|
| O101 | 01/06 | Bắc (BAC) | WEB | 1.200.000 |
| O102 | 01/06 | Bắc (BAC) | QUAY | 800.000 |
| O103 | 01/06 | Nam (NAM) | WEB | 1.000.000 |
| O104 | 01/06 | Nam (NAM) | QUAY | 600.000 |
| O105 | 02/06 | Bắc (BAC) | WEB | 900.000 |
| O106 | 02/06 | Bắc (BAC) | QUAY | 700.000 |
| O107 | 02/06 | Nam (NAM) | WEB | 1.400.000 |
| O108 | 02/06 | Nam (NAM) | QUAY | 400.000 |

### 3.1. Số chuẩn khi không chọn thêm bộ lọc

| Phạm vi | Doanh thu (VND) | Số đơn | AOV = doanh thu / đơn |
|---|---:|---:|---:|
| **Toàn bộ dữ liệu ví dụ** | **7.000.000** | **8** | **875.000 VND/đơn** |
| Bắc | 3.600.000 | 4 | 900.000 |
| Nam | 3.400.000 | 4 | 850.000 |
| WEB | 4.500.000 | 4 | 1.125.000 |
| QUAY | 2.500.000 | 4 | 625.000 |
| 01/06 | 3.600.000 | 4 | 900.000 |
| 02/06 | 3.400.000 | 4 | 850.000 |

**Đối soát:** 3.600.000 + 3.400.000 = **7.000.000 VND**; 4.500.000 + 2.500.000 = **7.000.000 VND**; 3.600.000 + 3.400.000 theo **ngày** cũng bằng 7.000.000 VND. Ba phép chia tập khác nhau nhưng đều bao phủ đúng **tám đơn**, không chồng lặp và không bỏ sót.

Lưu ý: tổng doanh thu là *additive* qua các nhóm không chồng lặp. **AOV không cộng được**; tổng công ty phải là **7.000.000 / 8 = 875.000**, không lấy trung bình AOV các nhóm một cách tùy ý khi nhóm có quy mô khác nhau. Khi fact chuyển sang grain dòng hàng, số đơn phải tính bằng **COUNT DISTINCT order_id**, không đếm số hàng.

### 3.2. Ma trận khu vực × kênh

| Khu vực | WEB (VND) | QUAY (VND) | Tổng khu vực |
|---|---:|---:|---:|
| Bắc | 2.100.000 (2 đơn) | 1.500.000 (2 đơn) | **3.600.000 (4 đơn)** |
| Nam | 2.400.000 (2 đơn) | 1.000.000 (2 đơn) | **3.400.000 (4 đơn)** |
| **Tổng kênh** | **4.500.000 (4 đơn)** | **2.500.000 (4 đơn)** | **7.000.000 (8 đơn)** |

Ma trận này là **bảng kiểm thử tham chiếu** cho các thao tác lọc. Ví dụ, chọn **Bắc và WEB** phải còn **2 đơn O101, O105**, doanh thu **2.100.000 VND**, AOV **1.050.000 VND/đơn**. Chọn **Nam và QUAY** phải còn **O104, O108**, doanh thu **1.000.000 VND**, AOV **500.000 VND/đơn**.

## 4. Thiết kế hợp đồng bộ lọc: phạm vi và mức ưu tiên

Một dashboard thường có nhiều nơi tạo điều kiện lọc, nhưng tên gọi “lọc” có thể che giấu **phạm vi tác động khác nhau**.

| Mức/bộ lọc | Tác động dự kiến | Rủi ro thường gặp |
|---|---|---|
| **Điều kiện dữ liệu/KPI** | Chỉ đơn thanh toán hợp lệ, quy tắc hoàn và ngày nghiệp vụ đã duyệt | Visual tự bỏ điều kiện, khiến doanh thu không thể so sánh. |
| **Quyền dữ liệu (RLS/authorization)** | Giới hạn bản ghi được phép truy cập ở cấp nguồn/model | “Clear all” hoặc export làm lộ dữ liệu ngoài quyền nếu chỉ bảo vệ giao diện. |
| **Bộ lọc toàn báo cáo** | Áp dụng cho những trang/visual được thiết kế đồng bộ | Có trang không nhận bộ lọc dù tiêu đề trông giống nhau. |
| **Bộ lọc trang** | Tác động đến các visual của trang nhất định | KPI trang khác không giữ cùng bối cảnh khi điều hướng. |
| **Bộ lọc visual** | Chỉ giới hạn một biểu đồ/bảng | Tổng KPI và tổng bảng bị so như thể cùng một tập dữ liệu. |
| **Slicer/filter control** | Người dùng chọn ngày, vùng, kênh theo hợp đồng | Slicer hiển thị trạng thái chưa chọn, chọn nhiều hoặc không còn hợp lệ. |
| **Tương tác giữa các visual** | Click có thể lọc, highlight, điều hướng hoặc không tương tác | Người dùng nghĩ biểu đồ đã lọc khi thực tế chỉ tô sáng. |

Trước khi xây dashboard, lập một **ma trận tác động của bộ lọc**:

| Visual | Ngày | Khu vực | Kênh | Chọn thanh khu vực | Giải thích |
|---|---|---|---|---|---|
| KPI doanh thu | Có | Có | Có | Lọc | Số tiền trong ngữ cảnh đang xem. |
| KPI số đơn/AOV | Có | Có | Có | Lọc | Cùng tập đơn với KPI doanh thu. |
| Biểu đồ doanh thu theo kênh | Có | Có | Có | Lọc hoặc highlight đã công bố | Chọn một chế độ, ghi rõ. |
| Bảng danh sách đơn | Có | Có | Có | Lọc | Chỉ hiện đơn thuộc ngữ cảnh đang chọn. |
| KPI tổng chuẩn đối chiếu toàn phạm vi | Có | Có thể **cố ý không** | Có | Không lọc khu vực nếu dùng làm mẫu số toàn vùng | Tên phải ghi “Tổng các khu vực được phép xem”, tránh nhầm “KPI đang lọc”. |

**Mọi ngoại lệ phải được viết ra.** Nếu KPI tổng chuẩn không đổi khi chọn Bắc vì dùng làm mẫu số tỷ trọng, nên đặt nhãn “Doanh thu toàn phạm vi đang xét (không theo lựa chọn vùng)” thay vì chỉ “Doanh thu”. Bỏ lọc khu vực ở một measure **không được** vượt qua quyền RLS.

### 4.1. Mối quan hệ trong mô hình ảnh hưởng bộ lọc

Ví dụ, **DimDate → FactOrder**, **DimRegion → FactOrder**, **DimChannel → FactOrder** là mô hình sao dễ kiểm soát. Khóa vùng, kênh và ngày trong fact phải nối đúng dimension; dimension không được có nhiều phiên bản trùng khóa mà gây nhân bản bản ghi. Nếu một đơn có nhiều dòng sản phẩm hoặc nhiều trạng thái, bộ lọc sản phẩm/trạng thái cần định nghĩa rõ có làm số đơn trở thành “số đơn chứa sản phẩm/trạng thái đó” hay không.

Không giải quyết tình trạng visual không nhận lọc bằng cách bật **lọc hai chiều trên tất cả quan hệ** một cách tùy tiện. Điều đó có thể tạo đường lọc mơ hồ, quan hệ nhiều–nhiều và kết quả khác nhau theo thứ tự tương tác. Hãy kiểm tra grain, khóa, chiều lọc và chính sách mô hình trước.

## 5. Phân biệt lựa chọn, cross-filter và cross-highlight

Một lần nhấp trên biểu đồ chưa chắc là một bộ lọc thực sự:

| Tương tác | Ý nghĩa | Ví dụ người dùng chọn Bắc |
|---|---|---|
| **Selection** | Đánh dấu đối tượng người dùng đã chọn | Thanh Bắc có viền/trạng thái chọn; dữ liệu các visual khác tùy cấu hình. |
| **Cross-filter** | Các visual liên quan được tính lại trên **tập Bắc** | Biểu đồ kênh chỉ còn WEB = 2.100.000 và QUAY = 1.500.000. |
| **Cross-highlight** | Giữ hình nền toàn tập và tô sáng **phần thuộc Bắc** | Nền kênh: WEB = 4.500.000, QUAY = 2.500.000; phần sáng tương ứng 2.100.000 và 1.500.000. |
| **Drill-through** | Chuyển sang trang chi tiết, truyền ngữ cảnh | Trang đơn hàng chỉ có O101, O102, O105, O106 khi chọn Bắc. |
| **Không tương tác** | Click chọn thanh không làm thay đổi visual khác | Cần có lý do và mô tả, không để người dùng kỳ vọng lọc. |

Ở chế độ **highlight**, phần sáng trong WEB là **2.100.000/4.500.000 ≈ 46,67%**, còn QUAY là **1.500.000/2.500.000 = 60%**. Hai tỷ lệ này có mẫu số là **từng kênh của toàn phạm vi**, không phải tỷ trọng kênh trong riêng Bắc. Nếu chuyển sang **filter**, tỷ trọng doanh thu **trong Bắc** lần lượt là **2.100.000/3.600.000 ≈ 58,33%** và **1.500.000/3.600.000 ≈ 41,67%**. Đây là hai câu hỏi khác nhau.

**Cách thiết kế dễ hiểu:** hiển thị rõ “Đang lọc: Bắc” khi cross-filter, hoặc chú giải “Đang làm nổi bật Bắc; thanh mờ là tổng các vùng” khi cross-highlight. Nếu người dùng không hiểu khác biệt, KPI và biểu đồ có thể trông như mâu thuẫn.

~~~mermaid
flowchart TD
    A["Người dùng nhấp Bắc"] --> B{"Loại tương tác được cấu hình?"}
    B -->|Cross-filter| C["Tập fact chỉ còn đơn Bắc"]
    B -->|Cross-highlight| D["Tổng vẫn gồm các vùng; phần Bắc được tô sáng"]
    B -->|Drill-through| E["Mở trang chi tiết, mang bộ lọc Bắc"]
    C --> F["KPI/bảng liên quan tính lại đúng grain"]
    D --> G["Chú giải phân biệt số tổng và số được tô sáng"]
    E --> H["Kiểm tra kỳ, as-of và quyền ở trang đích"]
~~~

## 6. Trạng thái lựa chọn: không chọn, chọn một, chọn nhiều và đặt lại

**“Không có mục nào đang được chọn” khác “đã chọn tất cả mục” ở giao diện**, dù kết quả số liệu có thể giống nhau. Đó là khác biệt quan trọng nếu một nhóm mới xuất hiện trong tương lai: lựa chọn “tất cả mục hiện có” có thể có ngữ nghĩa khác với “không giới hạn điều kiện vùng”, tùy hệ thống. Hãy ghi rõ hợp đồng lọc.

Các trạng thái cần có:

| Trạng thái | Hiển thị nên có | Kiểm thử cần thực hiện |
|---|---|---|
| **Mặc định/All trong phạm vi quyền** | “Tất cả khu vực được phép xem” | Tổng phải bằng 7.000.000 VND trong dữ liệu ví dụ khi không có RLS hạn chế. |
| **Chọn một** | Chip “Bắc” và nút bỏ chọn | KPI = 3.600.000 VND, 4 đơn. |
| **Chọn nhiều** | Chip “Bắc, Nam” hoặc “2 khu vực” có danh sách chi tiết | Tổng = 7.000.000 VND; không cộng cùng một bản ghi hai lần. |
| **Kết hợp các trường** | “Bắc · WEB · 01/06” | KPI = 1.200.000 VND, 1 đơn. |
| **Lựa chọn không còn hợp lệ** | Hiển thị mục đã chọn nhưng hiện không áp dụng được, hoặc cảnh báo và lý do reset | Không tự chọn một vùng khác mà không thông báo. |
| **Không có kết quả thật** | “Không có đơn hợp lệ với bộ lọc này” | Sau khi xác nhận dữ liệu nguồn đã đủ, có thể hiển thị 0 đơn; AOV phải không xác định. |
| **Đang tải/lỗi** | Spinner/status/error và mốc dữ liệu hiện tại | Không biểu diễn truy vấn thất bại như 0 doanh thu. |

### 6.1. Định nghĩa thao tác Clear/Reset

**Clear selection** chỉ bỏ lựa chọn trên biểu đồ đang hoạt động; **Clear filter** có thể chỉ xóa một slicer; **Reset report** đưa tất cả bộ lọc **người dùng được phép điều chỉnh** về mặc định đã công bố. Không thao tác nào được loại điều kiện KPI bắt buộc hoặc RLS.

Khi có nút “Đặt lại”, người dùng cần thấy trạng thái sau đặt lại: kỳ có trở về 01–02/06 hay về 30 ngày gần nhất? Kênh có trở về All hay WEB? Trang drill-through có quay về trang tổng quan? Không để ý nghĩa Reset khác nhau giữa các trang mà không có lý do.

### 6.2. Bộ lọc phụ thuộc nhau

Nếu chọn **Bắc**, danh sách cửa hàng có thể chỉ hiển thị cửa hàng Bắc. Khi bỏ Bắc, danh sách phải cập nhật phù hợp. Nếu đã chọn cửa hàng chỉ thuộc Bắc rồi chuyển vùng thành Nam, cần quy định:

- **Xóa lựa chọn cửa hàng không hợp lệ** và hiển thị một thông báo rõ; hoặc
- **Giữ lựa chọn để người dùng biết đang có giao không rỗng** và hiển thị “Không có kết quả”.

Không nên tự động chọn một cửa hàng Nam bất kỳ vì như vậy **thay đổi đối tượng phân tích** mà người dùng không quyết định. Với các danh mục phụ thuộc, cần thử cả lựa chọn đơn, nhiều, xóa và điều hướng.

## 7. Tổng số và mẫu số: kiểm tra theo đúng tính cộng được của chỉ số

Khi dashboard hiển thị tổng, cần trả lời: **tổng cái gì, trên tập nào, tính như thế nào?**

| Measure | Có cộng theo khu vực/ngày/kênh không? | Quy tắc tổng đúng |
|---|---|---|
| **Doanh thu đơn** | Có, nếu mỗi đơn được gán một vùng/kênh/ngày duy nhất và không nhân dòng | SUM các số tiền hợp lệ trong phạm vi lọc. |
| **Số đơn** | Trong bộ mẫu một dòng/đơn là cộng được giữa các nhóm độc quyền; trong fact dòng hàng thì không cộng số dòng | COUNT DISTINCT order_id trong phạm vi tổng. |
| **Số khách duy nhất** | Có thể xuất hiện ở nhiều vùng hoặc kênh | COUNT DISTINCT customer_id **tính lại** ở cấp tổng, không cộng distinct theo từng nhóm. |
| **AOV** | Không cộng | SUM doanh thu / COUNT DISTINCT đơn, xử lý mẫu số 0. |
| **Tỷ lệ chuyển đổi** | Không cộng hoặc AVG đơn giản các tỷ lệ nhóm | Tổng lượt chuyển đổi / tổng tập đủ điều kiện cùng định nghĩa. |
| **Tồn kho/backlog cuối ngày** | Có thể cộng các điểm bán không chồng lặp **cùng mốc ngày**; không cộng số tồn qua ngày | Lấy tồn cuối kỳ hoặc trung bình theo kỳ có chính sách trọng số. |
| **Phân vị P95** | Không lấy trung bình các P95 nhóm | Tính lại trên quan sát gốc hoặc phương pháp phân vị gộp phù hợp. |

Với dữ liệu mẫu, AOV theo vùng là **900.000** và **850.000 VND/đơn**. Vì hai vùng đều có 4 đơn, trung bình số học tình cờ bằng 875.000; **đó không phải công thức tổng hợp AOV được khuyến nghị**. Nếu kích thước nhóm thay đổi, trung bình các AOV nhóm sẽ sai; luôn tính **7.000.000 / 8** từ tử số và mẫu số của tập tổng.

### 7.1. Tổng tất cả hay tổng đang nhìn thấy?

Dashboard có thể chứa biểu đồ **Top 1 khu vực**: Bắc = **3.600.000 VND**, trong khi tổng cả hai vùng là **7.000.000 VND**. Tổng của các thanh đang thấy là 3.600.000, **không phải** doanh thu toàn doanh nghiệp. Nếu KPI tổng hiển thị 7.000.000, phải ghi rằng biểu đồ đang chỉ hiển thị **Top 1**, và nếu cần báo “các vùng còn lại” là 3.400.000.

Tương tự, bảng có **phân trang**, giới hạn 1.000 dòng, hoặc tìm kiếm chỉ trong các dòng đang hiển thị. Tổng trang, tổng kết quả lọc và tổng toàn nguồn có thể khác nhau. Cần ghi nhãn:

- **Tổng trang hiện tại:** các dòng đang được vẽ/hiển thị.
- **Tổng tập sau lọc:** tất cả bản ghi đủ điều kiện dù bảng đang phân trang.
- **Tổng chuẩn:** toàn bộ tập được phép xem theo kỳ, có thể cố ý bỏ một số lọc tương tác.

Không lấy **SUM doanh thu của các hàng subtotal cùng với hàng chi tiết**. Một bảng đã có hàng “Bắc 3.600.000” cộng với hai hàng kênh Bắc “2.100.000 + 1.500.000” mà SUM cả ba sẽ đếm hai lần.

### 7.2. Thiếu dữ liệu không phải bằng 0

Một vùng không có đơn vì **thực sự không phát sinh đơn** khác vùng không có đơn vì connector chưa nạp dữ liệu hoặc người dùng không có quyền xem. Với kỳ chưa đủ, cần nhãn **tạm tính/chưa xác minh** và nêu phần thiếu; không tự COALESCE dữ liệu lỗi thành 0 rồi diễn giải “doanh thu sụt giảm”.

Khi có giao dịch đến muộn, cần thống nhất **as-of** giữa card KPI và bảng; nếu card dùng snapshot 08:00 nhưng bảng đã nhận sự kiện 08:10, chênh lệch có thể phản ánh phiên bản chứ không phải lỗi công thức.

## 8. Đi qua các bộ lọc bằng SQL: kết quả có thể tự chạy và kiểm chứng

Ví dụ dưới đây dùng **PostgreSQL**. CTE tạo đúng tám đơn của mục 3. Đặt `region_filter` hoặc `channel_filter` là `NULL::text` để biểu thị **không giới hạn theo trường đó**; dùng `'BAC'` và `'WEB'` để thử giao hai điều kiện. Ở môi trường thật, nên dùng parameter binding an toàn thay vì ghép chuỗi SQL từ thao tác người dùng.

~~~sql
WITH orders (
    order_id, business_date, region_code, channel_code, net_amount_vnd
) AS (
    VALUES
        ('O101', DATE '2026-06-01', 'BAC', 'WEB',  1200000::numeric),
        ('O102', DATE '2026-06-01', 'BAC', 'QUAY',  800000::numeric),
        ('O103', DATE '2026-06-01', 'NAM', 'WEB',  1000000::numeric),
        ('O104', DATE '2026-06-01', 'NAM', 'QUAY',  600000::numeric),
        ('O105', DATE '2026-06-02', 'BAC', 'WEB',   900000::numeric),
        ('O106', DATE '2026-06-02', 'BAC', 'QUAY',  700000::numeric),
        ('O107', DATE '2026-06-02', 'NAM', 'WEB',  1400000::numeric),
        ('O108', DATE '2026-06-02', 'NAM', 'QUAY',  400000::numeric)
),
parameters AS (
    SELECT
        'BAC'::text AS region_filter,
        'WEB'::text AS channel_filter,
        DATE '2026-06-01' AS from_date,
        DATE '2026-06-03' AS to_date_exclusive
),
scoped AS (
    SELECT o.*
    FROM orders AS o
    CROSS JOIN parameters AS p
    WHERE o.business_date >= p.from_date
      AND o.business_date < p.to_date_exclusive
      AND (p.region_filter IS NULL OR o.region_code = p.region_filter)
      AND (p.channel_filter IS NULL OR o.channel_code = p.channel_filter)
)
SELECT
    COUNT(*) AS rows_at_order_grain,
    COUNT(DISTINCT order_id) AS orders,
    SUM(net_amount_vnd) AS net_revenue_vnd,
    ROUND(
        SUM(net_amount_vnd)
        / NULLIF(COUNT(DISTINCT order_id), 0),
        2
    ) AS aov_vnd
FROM scoped;
~~~

Với tham số **BAC + WEB**, truy vấn trả **2 dòng, 2 đơn, 2.100.000 VND, AOV 1.050.000 VND/đơn**. Nếu thay cả hai tham số thành `NULL::text`, kết quả là **8 dòng, 8 đơn, 7.000.000 VND, AOV 875.000 VND/đơn**. Nếu thay `region_filter` thành `NAM`, giữ `channel_filter = 'WEB'`, kết quả là **2 đơn, 2.400.000 VND, AOV 1.200.000 VND/đơn**.

Truy vấn đang dựa trên đúng **một dòng cho mỗi đơn**. Khi dữ liệu thực có nhiều dòng hàng hoặc nhiều lần cập nhật trạng thái, số lượng hàng và số đơn có thể khác nhau; cần thiết kế fact/khóa phiên bản đúng trước khi đo. Nếu tập lọc không có dòng, `SUM` có thể trả `NULL` còn `COUNT` trả 0: UI phải phân biệt **không có đơn đã xác minh** với lỗi/thiếu nguồn; AOV không xác định khi không có đơn.

### 8.1. Đối soát các mức tổng trong SQL

Giả sử có bảng `mart_order` đã được duyệt, một dòng mỗi đơn như mẫu, chứa các trường ở trên **và thêm `order_status`** (cả tám đơn minh họa đều có trạng thái `PAID`). Khi đó có thể dùng `GROUPING SETS`:

~~~sql
SELECT
    CASE WHEN GROUPING(region_code) = 1
         THEN 'ALL_REGIONS' ELSE region_code END AS region_level,
    CASE WHEN GROUPING(channel_code) = 1
         THEN 'ALL_CHANNELS' ELSE channel_code END AS channel_level,
    SUM(net_amount_vnd) AS revenue_vnd,
    COUNT(DISTINCT order_id) AS unique_orders
FROM mart_order
WHERE business_date >= DATE '2026-06-01'
  AND business_date < DATE '2026-06-03'
  AND order_status = 'PAID'
GROUP BY GROUPING SETS (
    (region_code, channel_code),
    (region_code),
    (channel_code),
    ()
)
ORDER BY
    GROUPING(region_code) DESC, region_code,
    GROUPING(channel_code) DESC, channel_code;
~~~

Trong bảng thực cần kiểm tra `order_status` và việc fact chỉ chứa phiên bản đơn đã được chọn; nếu không, tổng có thể bị nhân bởi các lần cập nhật. Kết quả dự kiến cho ví dụ: **4 ô vùng × kênh, 2 tổng vùng, 2 tổng kênh, 1 tổng toàn bộ = 9 dòng**. Không lấy `SUM(revenue_vnd)` trên cả chín dòng để làm KPI, vì các subtotal được lặp lại ở nhiều mức. `GROUPING()` giúp phân biệt hàng tổng với mã vùng/kênh thực sự NULL.

## 9. Measure và ngữ cảnh lọc trong Power BI

Trong một mô hình sao với `FactOrder` ở grain đơn và các dimension `DimDate`, `DimRegion`, `DimChannel`, có thể bắt đầu bằng DAX minh họa:

~~~dax
Net Revenue VND = SUM ( FactOrder[NetAmountVND] )

Orders = DISTINCTCOUNT ( FactOrder[OrderId] )

Net AOV VND = DIVIDE ( [Net Revenue VND], [Orders] )

Revenue All Regions Same Other Filters =
    CALCULATE (
        [Net Revenue VND],
        REMOVEFILTERS ( DimRegion )
    )

Region Share of Allowed Scope =
    DIVIDE (
        [Net Revenue VND],
        [Revenue All Regions Same Other Filters]
    )
~~~

**Ba measure đầu** tuân theo bộ lọc hiện tại nếu quan hệ mô hình được thiết kế đúng. Measure **Revenue All Regions Same Other Filters** được dùng khi muốn mẫu số bỏ **các bộ lọc thông thường trên DimRegion** nhưng vẫn chịu ngày, kênh và các điều kiện còn lại. RLS ở model **không được xem là có thể vượt qua** bằng `REMOVEFILTERS`: người dùng chỉ có quyền Bắc không thể dùng measure này để nhận doanh thu Nam. Nếu vùng còn được lọc trực tiếp ở fact hoặc dimension khác, phải phân tích thêm đường lọc; công thức minh họa không tự hóa giải mọi trường hợp.

**Cảnh báo về tỷ trọng:** trong một slicer chọn nhiều khu vực, mẫu số “tất cả các vùng được phép truy cập” khác mẫu số “chỉ các vùng hiện được người dùng chọn”. Cách dùng `REMOVEFILTERS`, `ALLSELECTED` hoặc bảng tập chọn phụ thuộc **câu hỏi nghiệp vụ** và mức tác động của tương tác; không đổi hàm chỉ để tỷ lệ trông đẹp. Tên measure phải phản ánh ngữ nghĩa của mẫu số.

Một kiểm tra thực tế trong Power BI là chọn Bắc và WEB rồi đối chiếu KPI doanh thu **2.100.000**, đơn **2**, AOV **1.050.000**; tiếp tục bỏ chọn Bắc để trở về WEB **4.500.000**, 4 đơn. Nếu một visual cố ý không nhận tương tác thì phải có nhãn/trải nghiệm phù hợp.

## 10. Đồng bộ trạng thái khi điều hướng, lưu dấu trang và xuất tệp

Một báo cáo không chỉ được sử dụng ở một trang. Người dùng có thể chọn Bắc + WEB, đi tới trang cửa hàng, quay lại trang tổng, lưu bookmark, chia sẻ đường liên kết hoặc xuất dữ liệu.

### 10.1. Những thông tin cần mang theo

| Thao tác | Trạng thái cần giữ hoặc chỉ rõ khi thay đổi |
|---|---|
| **Drill-down** | Cấp cha, ngày, vùng, kênh, định nghĩa KPI và as-of. |
| **Drill-through sang trang đơn** | Khóa đối tượng, bộ lọc kỳ/vùng/kênh, quyền người dùng. |
| **Quay lại (Back)** | Khôi phục lựa chọn trước đó hoặc trạng thái trang theo chính sách đã công bố. |
| **Bookmark / URL** | Bộ lọc và phiên bản báo cáo nếu nền tảng hỗ trợ; quy tắc xử lý bookmark cũ sau khi cấu trúc đổi. |
| **Export Excel/CSV/PDF** | Tập dữ liệu/tổng số cùng phạm vi được công bố, as-of, loại xuất tóm tắt hay chi tiết, giới hạn hàng. |
| **Đăng nhập bằng vai trò khác** | Chỉ dữ liệu được phép trong vai trò mới, không tin trạng thái lọc lưu từ vai trò cũ. |

Ví dụ, xuất danh sách đơn khi đang chọn **Bắc + WEB** phải có **O101 và O105**, doanh thu **2.100.000 VND** nếu nút ghi “Xuất đơn theo bộ lọc hiện tại”. Nếu nút xuất **tất cả đơn tháng 6** thì có thể ra 8 đơn, nhưng tên nút/tệp cần nói rõ. Không tự đặt tiêu đề “Dữ liệu đã lọc” cho một tệp được xuất từ ngữ cảnh khác.

### 10.2. Rủi ro yêu cầu trả về không theo thứ tự

Người dùng chọn Bắc rồi nhanh chóng chuyển sang Nam. Nếu truy vấn Nam hoàn thành trước, còn kết quả Bắc trả về muộn và ghi đè giao diện, bộ lọc có thể hiển thị **Nam** nhưng KPI vẫn là **Bắc**. Đây là lỗi **race condition** ở ứng dụng tương tác.

Giải pháp thiết kế: quản lý mã phiên bản/yêu cầu của trạng thái lọc, bỏ qua kết quả đã cũ hoặc hủy tác vụ cũ nếu công cụ hỗ trợ; chỉ hiển thị kết quả KPI và biểu đồ khi chúng tương ứng **cùng trạng thái đã xác nhận**. Khi đang tải, hiển thị trạng thái tải rõ, không để hai snapshot khác nhau tạo ra một quyết định sai.

### 10.3. Dữ liệu đồng bộ theo thời điểm

Một card KPI có cache 08:00 và bảng chi tiết đã cập nhật 08:15 có thể lệch dù filter giống nhau. Với báo cáo tài chính/đã chốt, nên dùng một **report_as_of** hoặc snapshot/phiên bản dữ liệu được xác nhận cho mọi visual cần đối soát; với báo cáo vận hành liên tục, ít nhất phải hiển thị độ mới và quy tắc tạm tính.

Khi số kỳ cũ bị điều chỉnh, lưu lại **data_as_of**, phiên bản measure và chính sách restatement để có thể giải thích vì sao bản PDF đã gửi hôm trước khác dashboard hiện tại.

## 11. Các nền tảng BI: kiểm tra tương tác theo nguyên tắc chung

| Công cụ | Điểm triển khai hữu ích | Bẫy cần kiểm thử |
|---|---|---|
| **Excel / PivotTable / Slicer** | Dùng bảng dữ liệu sạch cùng grain, kết nối slicer với những PivotTable/PivotChart cần lọc; để sheet đối soát số nguồn. | Một slicer không liên kết mọi PivotTable; tổng sau filter khác tổng dữ liệu gốc; mã/kỳ bị ép kiểu, cache khác nhau. |
| **Power BI** | Kiểm tra tương tác visual (filter/highlight/none), slicer, DAX filter context, đồng bộ slicer qua trang, trang drill-through. | Một visual bị tắt tương tác; measure cố ý bỏ lọc nhưng nhãn không rõ; RLS và export không khớp; quan hệ dữ liệu gây fanout. |
| **Tableau** | Filter actions, highlight actions, dashboard actions, context filters và tính toán ở mức chi tiết phù hợp. | Highlight bị hiểu là filter; thứ tự áp dụng filter hoặc LOD khiến total khác ngữ cảnh người xem. |
| **Looker** | Dashboard filters, tile mapping, tham số dashboard, measure chung, drill fields và quyền của người dùng. | Filter không được map tới một tile; join cardinality làm nhân fact; export và quyền khác điều đang hiển thị. |

Tính năng và vị trí thiết lập thay đổi theo **phiên bản, quyền, loại nguồn và chế độ kết nối** của từng nền tảng. Vì vậy, kiểm tra phải chạy trong môi trường đang dùng: thao tác thật, chụp trạng thái lọc và xác nhận con số, không chỉ đọc mô tả tính năng.

Một nguyên tắc xuyên nền tảng: **người sử dụng cần biết visual nào đang chịu bộ lọc nào**. Trường hợp có ngoại lệ như “tỷ trọng so toàn công ty”, phải thể hiện rõ mẫu số, thay vì giấu logic ở biểu thức measure.

## 12. Bộ kiểm thử nghiệp vụ cho dashboard mẫu

Không nên chỉ kiểm thử trạng thái mặc định. Hãy có **bảng trạng thái → kết quả mong đợi**, kiểm tra tương tác từng bước rồi kiểm tra trở lại. Tất cả kết quả sau dùng đúng dữ liệu mục 3 và cùng phiên bản đã chốt.

| Mã test | Bộ lọc hoặc thao tác | Doanh thu (VND) | Số đơn | AOV (VND/đơn) |
|---|---|---:|---:|---:|
| T01 | Không lọc vùng/kênh, 01–02/06 | **7.000.000** | **8** | **875.000** |
| T02 | Chỉ **Bắc** | **3.600.000** | **4** | **900.000** |
| T03 | Chỉ **WEB** | **4.500.000** | **4** | **1.125.000** |
| T04 | **Bắc + WEB** | **2.100.000** | **2** | **1.050.000** |
| T05 | **Nam + QUAY** | **1.000.000** | **2** | **500.000** |
| T06 | **Bắc + WEB + 01/06** | **1.200.000** | **1** | **1.200.000** |
| T07 | Chọn cả **Bắc và Nam**, kênh All | **7.000.000** | **8** | **875.000** |
| T08 | Từ **Bắc + WEB**, xóa riêng lọc vùng | **4.500.000** | **4** | **1.125.000** |
| T09 | Từ T04, **Reset** về mặc định T01 | **7.000.000** | **8** | **875.000** |
| T10 | **Nam + WEB** | **2.400.000** | **2** | **1.200.000** |

Những test tiếp theo **không chỉ kiểm số tiền**:

1. **T11 — Cross-highlight:** chọn Bắc; nền kênh WEB 4.500.000, QUAY 2.500.000; phần sáng lần lượt 2.100.000 và 1.500.000. Khi click ngoài vùng chọn, highlight được xóa đúng cách.
2. **T12 — Top N:** chỉ hiện Top 1 khu vực là Bắc 3.600.000; nhãn tổng toàn bộ nếu có vẫn là 7.000.000 và nói rõ không phải tổng các thanh đang thấy.
3. **T13 — Không có kết quả:** lọc ngày 03/06 không nằm trong tập mẫu; nếu kỳ nguồn đã xác minh đầy đủ thì hiển thị 0 đơn và AOV không xác định, **không** hiển thị một số AOV cũ.
4. **T14 — Quyền truy cập:** người chỉ được phép xem Bắc khi chọn “All” không được thấy Nam; export, URL và drill-through cũng không thể vượt quyền.
5. **T15 — Điều hướng:** từ Bắc + WEB sang trang đơn chỉ có O101/O105; quay lại giữ hoặc khôi phục đúng bộ lọc theo hợp đồng.
6. **T16 — Dữ liệu đến muộn/lỗi:** một visual không được silently hiển thị bản dữ liệu khác as-of hoặc 0 khi nguồn tải thất bại; phải có trạng thái và bước điều tra.
7. **T17 — Chọn nhanh:** chuyển Bắc → Nam liên tục không thể khiến nhãn Nam đi với doanh thu Bắc.

**Lưu bằng chứng kiểm thử:** mã test, vai trò người dùng, trạng thái lọc, snapshot/as-of, chỉ số kỳ vọng, kết quả thực tế, ảnh/tệp xuất nếu cần, người xác nhận và nguyên nhân nếu lệch. Không chỉ ghi “PASS” mà thiếu phạm vi và phiên bản dữ liệu.

### Sơ đồ vận hành kiểm thử

~~~mermaid
flowchart TD
    A["Cố định snapshot, KPI, quyền và tập test"] --> B["Đặt trạng thái lọc đầu vào"]
    B --> C["Chờ mọi visual của trạng thái mới hoàn tất"]
    C --> D["Đối chiếu KPI, bảng, biểu đồ và tệp xuất"]
    D --> E{"Khớp cả số và trạng thái?"}
    E -->|Có| F["Lưu bằng chứng, chạy trạng thái kế tiếp"]
    E -->|Không| G["Phân loại: dữ liệu / model / filter / tương tác / cache / quyền"]
    G --> H["Sửa nguyên nhân, chạy lại toàn kịch bản liên quan"]
    H --> B
~~~

## 13. Lỗi phổ biến và cách truy tìm nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| KPI 7 triệu, bảng 3,6 triệu sau khi chọn Bắc | KPI không nhận lọc hoặc đang là tổng chuẩn; bảng đã lọc | Xem matrix tương tác và nhãn KPI; quyết định ngoại lệ có chủ đích hay lỗi. |
| Biểu đồ kênh vẫn cao 4,5/2,5 triệu nhưng phần màu đậm nhỏ hơn | Đang cross-highlight, không phải filter | Kiểm tra chú giải và tính giá trị phần highlight. |
| Tổng các hàng > KPI | Subtotal bị cộng lại, join fanout, dimension trùng khóa, phiên bản chồng lặp | Kiểm tra grain, số khóa phân biệt, số hàng trước/sau JOIN và mức tổng. |
| Đếm khách theo vùng cộng ra quá số khách công ty | Khách xuất hiện ở nhiều vùng | COUNT DISTINCT khách trên toàn tập, không cộng distinct nhóm. |
| Chọn cùng một ngày nhưng hai thẻ khác nhau | Vai trò ngày khác, timezone khác, dữ liệu/refresh khác hoặc bộ lọc riêng | Đối chiếu date field, as-of, data lineage và điều kiện KPI. |
| Reset xong vẫn lọc một vùng | Bookmark mặc định lưu lựa chọn cũ, filter đồng bộ khác trang hoặc lọc cố định | Phân biệt reset tương tác với KPI/RLS, đọc các cấp lọc. |
| Chọn Nam nhưng kết quả Bắc | Request cũ về muộn, trạng thái URL không cập nhật hoặc cache dùng sai khóa | Kiểm tra event log/timestamp của trạng thái, request id, cache key. |
| CSV khác số trên dashboard | Export bỏ qua bộ lọc, quyền, giới hạn dòng hoặc khác snapshot | Đối chiếu order_id, số hàng, as-of, scope, định dạng và trạng thái. |
| Một vùng biến mất khi chọn kênh | Không có giao dịch thật hoặc dimension không khớp | Phân biệt 0 hợp lệ với orphan key/thiếu nguồn; có cần hiển thị vùng 0 không. |
| Total tỷ lệ sai so với các nhóm | Đang AVG tỷ lệ hoặc cộng mẫu số bị lặp | Tính lại trên tử số/mẫu số đúng phạm vi, kiểm tra nhóm chồng lặp. |

Thứ tự chẩn đoán nên là: **cùng kỳ và as-of? → cùng KPI và quyền? → cùng tập bộ lọc? → đúng grain và quan hệ? → đúng phép tổng hợp? → cùng trạng thái tương tác/refresh?**. Bắt đầu từ giao dịch gốc và mẫu số giúp giải quyết sai lệch nhanh hơn việc sửa số bằng tay trên từng biểu đồ.

## 14. Bài tập áp dụng

Sử dụng đúng **8 đơn** của mục 3. Giả định hai ngày đã được đối soát, mọi đơn thuộc một vùng và một kênh, không có giao dịch đến muộn hoặc thay đổi quyền trong khi làm bài. Bộ lọc mặc định là **01–02/06, tất cả vùng, tất cả kênh**.

**Yêu cầu:**

1. Xác định tổng doanh thu, số đơn và AOV ở trạng thái mặc định. Đối soát tổng theo hai vùng và hai kênh.
2. Người dùng chọn **Bắc**, sau đó chọn thêm **WEB**. Hãy liệt kê order_id còn lại và tính ba KPI; giải thích vì sao đây là giao của hai điều kiện.
3. Từ trạng thái Bắc + WEB, người dùng **bỏ riêng lựa chọn Bắc** rồi chọn ngày **02/06**. Tổng phải là bao nhiêu?
4. Biểu đồ kênh ở chế độ **cross-highlight** khi chọn Bắc: nền toàn vùng và phần tô sáng của WEB/QUAY bằng bao nhiêu? Khi nào con số trong biểu đồ trở thành doanh thu **chỉ vùng Bắc**?
5. Một visual chỉ hiển thị **Top 1 khu vực** và card tổng công ty vẫn hiện 7.000.000 VND. Đây có nhất thiết là lỗi không? Phải ghi nhãn gì?
6. Đội BI thay nút “Reset” bằng thao tác chỉ xóa bộ lọc kênh, trong khi lọc khu vực vẫn còn. Vì sao nút này gây hiểu lầm và nên sửa thế nào?
7. Nếu một người chỉ có quyền Bắc bấm “All”, họ phải thấy số nào? Có thể dùng công thức bỏ lọc vùng để xem doanh thu Nam không?
8. Nêu ít nhất bốn kiểm thử cần chạy khi xuất danh sách đơn từ dashboard đang chọn **Bắc + WEB**.

### Đáp án tự đối chiếu

| Câu | Kết quả / giải thích |
|---|---|
| 1 | **7.000.000 VND**, **8 đơn**, **875.000 VND/đơn**. Theo vùng: Bắc 3.600.000 + Nam 3.400.000; theo kênh: WEB 4.500.000 + QUAY 2.500.000, cùng bằng 7.000.000. |
| 2 | **O101 và O105**; doanh thu **2.100.000 VND**, **2 đơn**, AOV **1.050.000 VND/đơn**. Hai đơn vừa thuộc Bắc vừa thuộc WEB. |
| 3 | Bỏ Bắc còn WEB cả hai vùng: 4.500.000 VND. Sau đó chọn 02/06 còn **O105 + O107 = 900.000 + 1.400.000 = 2.300.000 VND**, **2 đơn**, AOV **1.150.000 VND/đơn**. |
| 4 | Nền WEB **4.500.000**, QUAY **2.500.000**; phần sáng Bắc WEB **2.100.000**, Bắc QUAY **1.500.000**. Chỉ khi tương tác là **cross-filter**, visual được tính lại trên tập Bắc; khi highlight, nền tổng vẫn còn. |
| 5 | **Không nhất thiết.** Biểu đồ chỉ gồm Bắc = **3.600.000 VND** vì là Top 1; card là “Tổng hai vùng = 7.000.000 VND”. Cần nhãn Top 1, phạm vi tổng và cách xem vùng còn lại. |
| 6 | Nút ghi “Reset” nhưng không đưa dashboard về mặc định; nên đổi thành “Xóa lọc kênh” hoặc thiết kế Reset đưa mọi bộ lọc tương tác được phép điều chỉnh về mặc định đã duyệt. |
| 7 | Trong dữ liệu mẫu, người chỉ có quyền Bắc khi xem toàn bộ phạm vi **được phép truy cập** thấy **3.600.000 VND, 4 đơn**, nếu không có lọc kênh/ngày khác. Bỏ lọc thường **không** vượt quyền RLS/authorization. |
| 8 | Kiểm tra `order_id` là O101/O105, tổng xuất 2.100.000 VND, số đơn 2, kỳ và as-of giống dashboard, bộ lọc Bắc+WEB còn hiệu lực, quyền truy cập không lộ vùng khác, không bị giới hạn dòng âm thầm, kiểu tiền/mã đơn giữ nguyên. |

## 15. Nguyên tắc ghi nhớ

Một dashboard đáng tin không chỉ có KPI đúng **ở trạng thái mặc định** mà còn đúng khi người dùng **lọc, chọn nhiều, tô sáng, đi sâu, quay lại, đặt lại, tải lại và xuất dữ liệu**. Luôn ghi rõ phạm vi bộ lọc, sự khác biệt giữa **cross-filter** và **cross-highlight**, ý nghĩa của tổng số và mẫu số, trạng thái lựa chọn cùng thời điểm dữ liệu. Dùng tập dữ liệu chuẩn và bảng kịch bản có kết quả kỳ vọng để kiểm tra từ Excel đến Power BI, Tableau hoặc Looker. Nhờ vậy bảng điều khiển thực sự phục vụ quyết định kinh doanh thay vì chỉ hiển thị các con số rời rạc.
