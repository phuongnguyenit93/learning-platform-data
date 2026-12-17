# Phát triển bản mẫu và xác nhận yêu cầu với người dùng

> **Chương:** Nhu cầu báo cáo  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển nhu cầu kinh doanh thành các thành phần có thể quan sát và kiểm tra trên bản mẫu (prototype) báo cáo BI.
- Chọn mức độ chi tiết của bản mẫu phù hợp với giai đoạn thu thập yêu cầu và khả năng sẵn có của dữ liệu.
- Tổ chức buổi xem bản mẫu để người dùng thực hiện tác vụ, nêu phản hồi và xác nhận đúng kỳ vọng.
- Viết tiêu chí chấp nhận có thể kiểm thử cho KPI, bộ lọc, trải nghiệm sử dụng, độ tươi dữ liệu và quyền truy cập.
- Quản lý phiên bản, yêu cầu thay đổi và bằng chứng xác nhận để nhóm triển khai không phải suy đoán lại.

## 2. Vì sao cần bản mẫu trước khi xây báo cáo chính thức?

Yêu cầu như “làm dashboard doanh thu theo khu vực, cập nhật hằng ngày” vẫn còn nhiều cách hiểu:

- Doanh thu gộp hay doanh thu sau giảm giá, sau hoàn hàng và thuế?
- Khu vực là nơi bán, nơi giao hàng hay nơi quản lý khách hàng?
- Hằng ngày có nghĩa là dữ liệu đến hết ngày hôm trước hay dữ liệu gần thời gian thực?
- Người xem được lọc tất cả khu vực hay chỉ khu vực phụ trách?
- Màn hình cần dẫn tới quyết định gì: điều chỉnh mục tiêu, kiểm tra cửa hàng yếu hay giải thích doanh số giảm?

**Bản mẫu báo cáo BI** là phiên bản minh họa đủ cụ thể để người dùng nhìn thấy bố cục, chỉ số, bộ lọc và luồng thao tác trước khi đầu tư đầy đủ vào mô hình, trực quan hóa và vận hành. Bản mẫu cũng có thể chạy trên một tập dữ liệu nhỏ để xác nhận cách tính hoặc hành vi tương tác.

Mục tiêu không phải nhận lời khen “giao diện đẹp”, mà là tạo được **bằng chứng rằng người dùng hiểu và chấp nhận cách báo cáo trả lời câu hỏi kinh doanh**. Việc thống nhất sớm giảm nguy cơ phải sửa công thức, mô hình hoặc quyền truy cập khi hệ thống đã đưa vào sử dụng.

### Phân biệt các mức độ bản mẫu

| Mức độ | Thường gồm | Câu hỏi cần xác nhận | Giới hạn |
|---|---|---|---|
| **Phác thảo (wireframe)** | Bố cục bằng giấy, slide hoặc khung đơn giản | “Đặt KPI, biểu đồ, bộ lọc và ghi chú ở đâu?” | Chưa chứng minh phép tính hay kết nối dữ liệu |
| **Bản mẫu trực quan** | Màn hình gần giao diện thật, bộ lọc và điều hướng mô phỏng | “Nhìn vào có hiểu thông tin và biết thao tác không?” | Hành vi hoặc số liệu có thể chỉ là mô phỏng |
| **Bản mẫu có dữ liệu** | Một phần mô hình, phép tính, dữ liệu mẫu và bộ lọc hoạt động | “KPI và cách tương tác có cho kết quả mong muốn không?” | Chưa đại diện cho hiệu năng, an ninh và toàn bộ dữ liệu sản xuất |

Chọn mức **nhẹ nhất đủ để kiểm chứng rủi ro đang có**. Nếu chưa thống nhất cách hiểu KPI, phác thảo thêm nhiều biểu đồ thường không giải quyết được vấn đề. Nếu đang nghi ngờ phép tính khi lọc theo khu vực, cần bản mẫu có dữ liệu và kết quả đối soát.

## 3. Đầu vào cần chốt trước khi dựng bản mẫu

Một buổi phỏng vấn hoặc trao đổi yêu cầu nên để lại một bản ghi ngắn với các trường sau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Người dùng và vai trò** | Ai xem, ai ra quyết định, ai phê duyệt? | Quản lý kinh doanh vùng xem; trưởng phòng kinh doanh xác nhận |
| **Quyết định nghiệp vụ** | Xem báo cáo xong sẽ làm gì? | Nhận diện vùng có doanh thu giảm để điều tra |
| **Câu hỏi chính** | Báo cáo phải trả lời được 2–3 câu hỏi nào? | Doanh thu thuần từng vùng? So với kỳ trước? Vùng nào lệch mục tiêu? |
| **KPI** | Tên, công thức, đơn vị, phạm vi và chủ sở hữu? | Doanh thu thuần, nghìn đồng, loại đơn hủy |
| **Hạt dữ liệu** | Một dòng nguồn đại diện cho gì? | Một dòng hàng trong một đơn bán |
| **Chiều phân tích** | Được nhóm/lọc theo yếu tố nào? | Ngày, vùng, cửa hàng, sản phẩm |
| **Kỳ và độ tươi** | Dữ liệu đến ngày nào, cập nhật lúc nào? | Hoàn tất dữ liệu hôm trước trước 08:00 |
| **Quyền truy cập** | Vai trò nào được xem dữ liệu nào? | Quản lý vùng chỉ thấy vùng phụ trách |
| **Ràng buộc** | Nguồn, thiết bị, công cụ và giới hạn liên quan? | Nguồn từ kho dữ liệu; xem trên laptop |
| **Ngoài phạm vi** | Điều gì chưa làm trong đợt này? | Chưa có dự báo doanh thu hoặc chỉnh sửa giao dịch |

Với mỗi KPI quan trọng, nên có **từ điển chỉ số**: tên, mô tả, công thức, điều kiện bao gồm/loại trừ, cách tổng hợp, thời gian ghi nhận, đơn vị, cách xử lý dữ liệu thiếu và người sở hữu định nghĩa. Ví dụ, “số đơn hàng” thường là số **mã đơn duy nhất**, không phải số dòng hàng; chọn sai hạt dữ liệu sẽ gây đếm trùng.

Mọi giả định chưa được chủ nghiệp vụ xác nhận phải được ghi rõ là **đang chờ xác nhận**. Đừng để một nhãn trên mockup âm thầm trở thành định nghĩa chính thức.

## 4. Quy trình phát triển và xác nhận bản mẫu

```mermaid
flowchart TD
    A[Thu thập quyết định và câu hỏi kinh doanh] --> B[Chốt KPI, hạt dữ liệu, người dùng]
    B --> C[Phác thảo bản mẫu và tác vụ cần thử]
    C --> D[Người dùng thao tác và góp ý]
    D --> E[Phân loại phản hồi, lưu quyết định]
    E --> F{Đạt tiêu chí chấp nhận?}
    F -- Chưa --> G[Sửa bản mẫu, cập nhật yêu cầu]
    G --> D
    F -- Đạt --> H[Xác nhận phạm vi và phiên bản]
    H --> I[Triển khai, kiểm thử với dữ liệu thực]
```

### Bước 1 — Lựa chọn quyết định ưu tiên

Đề nghị người dùng mô tả một quyết định gần đây và thông tin đã thiếu khi quyết định. Ví dụ: “Mỗi sáng tôi muốn xác định khu vực nào thấp hơn mục tiêu để liên hệ quản lý cửa hàng.”

Viết thành câu có thể kiểm tra:

> Với vai trò **quản lý kinh doanh vùng**, tôi muốn xem **doanh thu thuần của vùng theo ngày và cửa hàng**, để **xác định cửa hàng cần điều tra trước cuộc họp sáng**.

Hạn chế số câu hỏi trong vòng đầu. Một màn hình chứa nhiều biểu đồ ít liên quan dễ làm người dùng mất trọng tâm.

### Bước 2 — Thống nhất dữ liệu và chỉ số

Trước khi tô màu biểu đồ, xác nhận tên KPI, định nghĩa tính toán, khoảng ngày, múi giờ, khóa liên kết và các trường lọc. Dùng vài dòng dữ liệu nhỏ có kết quả kỳ vọng tính bằng tay. Nếu không đối soát được kết quả mẫu, chưa nên dùng chính KPI đó để thuyết phục người dùng về tính đúng.

Nếu chưa có nguồn dữ liệu thật, có thể dùng **dữ liệu giả lập** nhưng phải gắn nhãn rõ; số liệu giả lập chỉ kiểm tra bố cục và luồng tác vụ.

### Bước 3 — Dựng bố cục theo thứ tự đọc thông tin

Một bố cục cơ bản có thể đặt bộ lọc và thời điểm cập nhật ở phía trên, KPI chính ở hàng đầu, biểu đồ so sánh ở giữa, bảng chi tiết và giải thích định nghĩa phía dưới. Đặt đơn vị cạnh số liệu và đặt nhãn đủ cụ thể (ví dụ “Doanh thu thuần (nghìn đồng)”).

Quy tắc thiết kế hữu ích: **câu hỏi quan trọng nhất cần có đáp án dễ tìm nhất**. Người dùng nên nhìn được phạm vi thời gian, bộ lọc hiện hành và dấu hiệu dữ liệu thiếu hoặc đã cũ trước khi đưa ra quyết định.

### Bước 4 — Chọn mức tương tác cần làm mẫu

Thiết lập những hành vi có thể làm thay đổi quyết định: chọn kỳ, lọc vùng, chọn cửa hàng, xem chi tiết hoặc quay lại tổng quan. Mỗi thao tác cần có kết quả kỳ vọng. Phân biệt rõ bộ lọc nào áp dụng toàn trang và bộ lọc nào chỉ áp dụng một biểu đồ.

Nếu công cụ thực thi chưa được chọn, có thể dựng phác thảo trung lập trước, sau đó hiện thực bằng Excel, Power BI, Tableau hoặc Looker tùy yêu cầu về dữ liệu, chia sẻ và quản trị chỉ số. Không cần chọn công cụ chỉ vì bản mẫu được vẽ ở đó.

### Bước 5 — Cho người dùng thực hiện tác vụ thật

Dùng câu hỏi không gợi đáp án, chẳng hạn:

- “Hãy chỉ ra vùng có doanh thu thuần lớn nhất trong kỳ đã chọn.”
- “Hãy đổi sang vùng bạn quản lý và giải thích số trên thẻ KPI có thay đổi như thế nào.”
- “Nếu số liệu sáng nay chưa cập nhật, bạn nhận ra từ đâu?”

Quan sát chỗ người dùng dừng lại, nhấp sai, hiểu nhầm hoặc cần người hướng dẫn. Hỏi **“Bạn nghĩ chỉ số này được tính thế nào?”** hữu ích hơn hỏi chung **“Bạn có thích dashboard không?”**. Ghi cả lời nói và hành vi, tránh chỉ tổng hợp cảm nhận.

### Bước 6 — Ghi phản hồi thành vấn đề có thể xử lý

Mỗi phản hồi cần liên kết đến yêu cầu hoặc màn hình, người nêu, bằng chứng, mức ưu tiên và quyết định xử lý. Phân biệt:

- **Lỗi so với yêu cầu đã duyệt:** ví dụ doanh thu đã lọc vùng nhưng số đơn vẫn tính toàn quốc.
- **Điểm chưa rõ trong yêu cầu:** ví dụ “ngày” đang hiểu theo ngày tạo đơn hay ngày hoàn tất.
- **Đề xuất mở rộng:** ví dụ thêm dự báo quý, chưa thuộc phạm vi đã thống nhất.
- **Sở thích hiển thị:** ví dụ đổi thứ tự cột; cân nhắc theo mức hữu ích.

Khi có thay đổi về KPI, hạt dữ liệu, phân quyền hoặc tần suất cập nhật, phải xem tác động đến mô hình và kiểm thử; không xem đây chỉ là chỉnh sửa giao diện.

### Bước 7 — Lặp và chốt phiên bản để xác nhận

Sau mỗi vòng, cập nhật bản mẫu và danh sách thay đổi, rồi cho người dùng thử lại các tác vụ liên quan. Đặt nhãn phiên bản như `v0.1`, `v0.2` và lưu ngày xem, người tham gia, các quyết định còn mở. Khi các tiêu chí quan trọng đạt, chốt phiên bản tham chiếu để triển khai.

**Xác nhận bản mẫu** nghĩa là đã đồng ý về **phạm vi, định nghĩa, bố cục và hành vi dự kiến**. Nó không tự chứng minh hệ thống sản xuất đã đạt yêu cầu hiệu năng, bảo mật hoặc làm mới; những mục đó cần kiểm thử trên hệ thống triển khai.

## 5. Ví dụ xuyên suốt: thiết kế báo cáo bán hàng theo vùng

### 5.1. Bối cảnh và mục tiêu

Giả sử doanh nghiệp bán lẻ có 20 quản lý vùng. Trước 09:00 mỗi sáng, họ muốn xem dữ liệu bán hàng **đến hết ngày hôm trước** để xác định vùng/cửa hàng cần chú ý. Trưởng phòng kinh doanh xem tổng hợp toàn bộ vùng; mỗi quản lý vùng chỉ được xem dữ liệu thuộc phạm vi của mình.

Bản mẫu vòng đầu ưu tiên hai câu hỏi:

1. Doanh thu thuần và số đơn đã hoàn tất của từng vùng trong kỳ được chọn là bao nhiêu?
2. Khi đổi bộ lọc ngày hoặc vùng, số tổng hợp và bảng chi tiết có nhất quán không?

**Giả định mô phỏng:** nguồn là bảng `sales_lines`, mỗi dòng là một **dòng hàng**; đơn có nhiều dòng hàng thì mã đơn lặp lại. Các dòng bên dưới đều ở trạng thái `COMPLETED`, ghi nhận theo ngày hoàn tất tại múi giờ **Asia/Ho_Chi_Minh**. Đơn giá và giảm giá được tính bằng **nghìn đồng**, chưa xét thuế, phí vận chuyển và hoàn trả. Đây là dữ liệu học tập, không phải số liệu thật.

| Dòng | Mã đơn | Ngày hoàn tất | Vùng | Số lượng | Đơn giá | Giảm giá dòng |
|---|---|---|---|---:|---:|---:|
| L01 | O101 | 03/11/2026 | TP.HCM | 2 | 500 | 50 |
| L02 | O101 | 03/11/2026 | TP.HCM | 1 | 700 | 0 |
| L03 | O102 | 04/11/2026 | Hà Nội | 1 | 500 | 0 |
| L04 | O103 | 04/11/2026 | Hà Nội | 3 | 700 | 100 |
| L05 | O104 | 04/11/2026 | TP.HCM | 1 | 500 | 50 |

Từ điển chỉ số dành cho bản mẫu:

| Chỉ số | Quy tắc | Đơn vị / cách tổng hợp |
|---|---|---|
| **Doanh thu thuần** | Tổng `(số lượng × đơn giá − giảm giá dòng)` của các dòng thuộc đơn `COMPLETED` và kỳ lọc | Nghìn đồng; cộng được theo dòng/vùng/ngày |
| **Số đơn hoàn tất** | Đếm **mã đơn duy nhất** thuộc phạm vi lọc, trạng thái `COMPLETED` | Đơn; không cộng số dòng hàng |
| **Ngày báo cáo** | Dựa trên ngày hoàn tất theo múi giờ `Asia/Ho_Chi_Minh` | Bộ lọc từ ngày–đến ngày, bao gồm cả hai ngày |
| **Vùng** | Vùng bán hàng được ghi trong bản ghi của đơn; một đơn trong ví dụ thuộc đúng một vùng | Bộ lọc và nhóm dữ liệu |

**Kết quả đối soát cho toàn bộ dữ liệu mẫu:**

| Phạm vi | Doanh thu gộp | Giảm giá | Doanh thu thuần | Số đơn |
|---|---:|---:|---:|---:|
| TP.HCM | 2.200 | 100 | 2.100 | 2 |
| Hà Nội | 2.600 | 100 | 2.500 | 2 |
| **Tổng** | **4.800** | **200** | **4.600** | **4** |

Ví dụ: TP.HCM có `(2 × 500 − 50) + (1 × 700) + (1 × 500 − 50) = 2.100` nghìn đồng. Mặc dù có **ba dòng hàng**, TP.HCM chỉ có **hai đơn** vì hai dòng đầu cùng mã `O101`. Toàn bộ dữ liệu có năm dòng hàng, bốn mã đơn duy nhất.

### 5.2. Phác thảo màn hình đề xuất

```text
+---------------------------------------------------------------------+
| BÁO CÁO BÁN HÀNG THEO VÙNG                                         |
| Kỳ báo cáo [03/11/2026 - 04/11/2026]  Vùng [Tất cả v]              |
| Dữ liệu đến hết: 04/11/2026 | Cập nhật lần cuối: [thời điểm thực tế]|
+-----------------------------------+---------------------------------+
| DOANH THU THUẦN                   | SỐ ĐƠN HOÀN TẤT                |
| 4.600 nghìn đồng                  | 4 đơn                          |
+-----------------------------------+---------------------------------+
| SO SÁNH DOANH THU THEO VÙNG       | BỘ LỌC / CHÚ THÍCH            |
| Hà Nội   2.500                    | Định nghĩa KPI: [Xem]         |
| TP.HCM   2.100                    | Đơn vị: nghìn đồng             |
+-----------------------------------+---------------------------------+
| BẢNG CHI TIẾT: Vùng | Doanh thu thuần | Số đơn | Ngày               |
+---------------------------------------------------------------------+
| Thông báo khi dữ liệu rỗng hoặc làm mới thất bại                    |
+---------------------------------------------------------------------+
```

Các số trên minh họa cho **toàn bộ tập dữ liệu mẫu**. Trường “cập nhật lần cuối” phải hiển thị thời điểm tải dữ liệu thật khi triển khai, không điền giả một thời điểm cố định.

### 5.3. Những điều phải hỏi người dùng khi xem bản mẫu

- Có thể trả lời câu hỏi ưu tiên bằng thẻ KPI và so sánh vùng trong vài thao tác không?
- Khi chọn riêng TP.HCM, người dùng có kỳ vọng thấy **2.100 nghìn đồng và 2 đơn** không?
- Người dùng hiểu `số đơn` là số mã đơn duy nhất, hay từng dòng hàng?
- Có cần nhìn ngày dữ liệu được ghi nhận và thời điểm làm mới gần nhất ngay trên màn hình không?
- Trưởng phòng có cần xem tất cả vùng, trong khi quản lý vùng chỉ thấy vùng được phân quyền không?
- Có cần thêm bộ lọc cửa hàng trong bản đầu, hay đây là phạm vi của vòng triển khai tiếp theo?

## 6. Xác nhận yêu cầu bằng tiêu chí chấp nhận

Lời xác nhận “đúng rồi” chưa đủ để kiểm thử. Hãy viết tiêu chí dưới dạng **điều kiện – thao tác – kết quả kỳ vọng**, có thể quan sát được. Với dữ liệu mẫu ở mục 5, có thể lập bảng sau:

| Mã | Điều kiện và thao tác | Kết quả cần đạt | Loại xác nhận |
|---|---|---|---|
| **AC-01** | Chọn 03–04/11/2026, vùng Tất cả | Doanh thu thuần **4.600 nghìn đồng**, số đơn **4** | Nghiệp vụ và số liệu |
| **AC-02** | Giữ kỳ, lọc TP.HCM | Doanh thu thuần **2.100 nghìn đồng**, số đơn **2**; biểu đồ và bảng cùng cập nhật | Bộ lọc và nhất quán |
| **AC-03** | Giữ kỳ, lọc Hà Nội | Doanh thu thuần **2.500 nghìn đồng**, số đơn **2** | Bộ lọc và số liệu |
| **AC-04** | Chỉ chọn ngày 03/11/2026, vùng Tất cả | Doanh thu thuần **1.650 nghìn đồng**, số đơn **1**; không đếm O101 hai lần | Kỳ báo cáo và hạt dữ liệu |
| **AC-05** | Chọn khoảng ngày không có giao dịch | Hiện thông báo “Không có dữ liệu trong phạm vi đã chọn”; không hiển thị giá trị giả như số liệu thật | Trạng thái rỗng |
| **AC-06** | Đăng nhập bằng tài khoản quản lý vùng TP.HCM trong môi trường có phân quyền | Không truy cập được dữ liệu chi tiết hoặc tổng hợp ngoài phạm vi TP.HCM, kể cả qua thao tác xem chi tiết/xuất dữ liệu | Quyền truy cập; cần kiểm thử triển khai |
| **AC-07** | Kiểm tra báo cáo trước 08:00 theo lịch vận hành đã thống nhất | Thể hiện đầy đủ dữ liệu đến hết ngày hôm trước và hiển thị thời điểm làm mới thực tế; có trạng thái/cảnh báo khi cập nhật lỗi | Độ tươi dữ liệu; cần kiểm thử vận hành |
| **AC-08** | Đổi kỳ hoặc vùng | Tên kỳ, phạm vi lọc, đơn vị và định nghĩa KPI vẫn rõ ràng; người dùng biết cách bỏ lọc | Khả dụng |

`AC-01` đến `AC-05` có thể kiểm trên bản mẫu có dữ liệu giả lập đã nêu. `AC-06` và `AC-07` là yêu cầu của hệ thống cuối cùng, cần kiểm chứng bằng tài khoản phân quyền, dữ liệu và lịch chạy thực tế; một bản vẽ màn hình không thể chứng minh hai mục đó đã đạt.

Với nghiệm thu nghiệp vụ (UAT), ngoài kết quả đúng, hãy lưu **người kiểm tra, phiên bản, dữ liệu/kỳ thử, kết quả PASS/FAIL và bằng chứng** (ví dụ ảnh chụp, bản ghi kết quả, số đối soát). Mọi FAIL phải có người phụ trách xử lý và lần kiểm tra lại.

## 7. Ghi phản hồi và quản lý thay đổi

Mẫu nhật ký phản hồi tối thiểu:

| Mã | Phát hiện khi xem bản mẫu | Phân loại | Quyết định | Phiên bản xử lý |
|---|---|---|---|---|
| FB-01 | “Số đơn có vẻ bằng số dòng hàng” | Sai định nghĩa hoặc sai phép tính | Chốt đếm mã đơn duy nhất; thêm AC-04 | v0.2 |
| FB-02 | Không thấy mốc dữ liệu được cập nhật | Thiếu yêu cầu hiển thị | Thêm nhãn ngày dữ liệu và lần làm mới; kiểm AC-07 | v0.2 |
| FB-03 | Muốn bổ sung dự báo doanh thu quý | Mở rộng phạm vi | Ghi backlog, cần xác định nguồn/mô hình dự báo trước khi cam kết | Chưa đưa vào v0.2 |

Đối với thay đổi ảnh hưởng định nghĩa KPI hoặc phạm vi truy cập, chủ nghiệp vụ và người phụ trách dữ liệu phải cùng xác nhận tác động. Đối với đề xuất trang trí đơn thuần, có thể ưu tiên sau những vấn đề làm người dùng hiểu sai hoặc ra quyết định sai.

Để duy trì khả năng truy vết, mỗi yêu cầu nên nối được với thành phần bản mẫu và tiêu chí chấp nhận:

```text
REQ-01  Xem doanh thu thuần theo vùng
  -> KPI "Doanh thu thuần" và biểu đồ theo vùng
  -> AC-01, AC-02, AC-03

REQ-02  Đếm đơn hoàn tất theo mã đơn duy nhất
  -> Thẻ "Số đơn hoàn tất"
  -> AC-01, AC-04

REQ-03  Bảo vệ dữ liệu theo phạm vi quản lý
  -> Quy tắc phân quyền ở mô hình/hệ thống
  -> AC-06
```

Cách nối này giúp nhóm phát triển kiểm tra được rằng mỗi yêu cầu quan trọng có chỗ thể hiện và có phép kiểm chứng; đồng thời giúp người phê duyệt thấy rõ phần nào đã xác nhận, phần nào còn phải kiểm thử.

## 8. Tổ chức buổi xác nhận với người dùng

Một buổi xem bản mẫu hiệu quả có thể chia thành các phần sau:

1. **Trước buổi họp:** gửi mục tiêu, phạm vi, ảnh/bản mẫu có số phiên bản, định nghĩa KPI, các giả định cần chốt và 3–5 tác vụ thử. Mời người sử dụng thực tế, người sở hữu KPI và người phụ trách dữ liệu khi cần.
2. **Mở đầu:** nhắc câu hỏi kinh doanh và nói rõ phần nào là mô phỏng; không giới thiệu tính năng chưa hoạt động như đã hoàn thành.
3. **Thực hiện tác vụ:** để người dùng tự tìm đáp án; quan sát và ghi lại điểm khó hiểu; chỉ hỗ trợ khi cần thiết.
4. **Đối soát số liệu:** cùng kiểm dữ liệu mẫu và những trường hợp dễ sai (lọc vùng, đếm đơn nhiều dòng, không có dữ liệu).
5. **Ra quyết định:** phân loại lỗi, làm rõ yêu cầu còn mơ hồ, thống nhất ưu tiên; xác định người chịu trách nhiệm và ngày kiểm tra lại.
6. **Ghi xác nhận:** lưu bản mẫu được duyệt, bộ tiêu chí chấp nhận, danh sách vấn đề còn mở và người phê duyệt.

Mẫu biên bản xác nhận ngắn:

```text
Tên báo cáo: Báo cáo bán hàng theo vùng
Phiên bản bản mẫu: v0.2
Ngày xem: [dd/mm/yyyy]
Người dùng đại diện: [vai trò/họ tên]
Chủ sở hữu KPI: [vai trò/họ tên]

Câu hỏi kinh doanh đã đáp ứng: [mã hoặc mô tả]
KPI và quy tắc đã chốt: [danh sách/mã từ điển KPI]
Tiêu chí đã kiểm trên bản mẫu: [mã AC, PASS/FAIL]
Vấn đề còn mở và người phụ trách: [mã FB, chủ xử lý]
Phần cần kiểm chứng khi triển khai: [ví dụ AC-06, AC-07]
Quyết định: [Duyệt bản mẫu / Duyệt có điều kiện / Chưa duyệt]
Người xác nhận và ngày xác nhận: [...]
```

**Duyệt có điều kiện** chỉ phù hợp khi ghi rõ điều kiện, người chịu trách nhiệm và cách kiểm lại. Không coi “đã họp xong” là đồng nghĩa “đã nghiệm thu”. Nếu không có ai có thẩm quyền xác nhận định nghĩa KPI, hãy ghi trạng thái **chờ xác nhận** và không tự suy luận rằng yêu cầu đã được chốt.

## 9. Những lỗi thường gặp khi làm bản mẫu BI

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Vẽ dashboard trước khi chốt định nghĩa KPI | Giao diện được duyệt nhưng số liệu gây tranh cãi | Có từ điển KPI và ví dụ tính tay trước khi xây đồ họa |
| Chỉ hỏi người quản lý, không cho người dùng hằng ngày thử | Luồng thao tác thực tế bất tiện | Mời đại diện đúng vai trò và giao tác vụ thực tế |
| Dùng số giả lập nhưng không gắn nhãn | Người xem tưởng báo cáo đã nối dữ liệu thật | Ghi rõ “dữ liệu mô phỏng”, ngày/kỳ giả định |
| Chỉ nhận nhận xét “ổn/đẹp” | Không biết yêu cầu nào thực sự đã được kiểm | Dùng câu hỏi tác vụ và tiêu chí có kết quả kỳ vọng |
| Cộng số đơn theo số dòng giao dịch | Đếm trùng đơn nhiều mặt hàng | Xác định hạt dữ liệu và đếm mã đơn duy nhất |
| Thay đổi công thức sau khi chốt mà không cập nhật tiêu chí | Bản mẫu và triển khai không còn cùng ý nghĩa | Quản lý phiên bản, tác động và phê duyệt thay đổi |
| Xem duyệt bản mẫu là đạt yêu cầu vận hành | Bỏ sót lỗi quyền truy cập hoặc cập nhật dữ liệu | Tách xác nhận bản mẫu với UAT và kiểm thử vận hành |

## 10. Bài tập tự thực hành

Giả sử bạn đang thiết kế báo cáo phục vụ cuộc họp kinh doanh buổi sáng cho bối cảnh ở mục 5.

**Nhiệm vụ:**

1. Viết hai câu hỏi kinh doanh cần được trả lời bằng dashboard và gắn mỗi câu với một KPI.
2. Dựa vào năm dòng dữ liệu mẫu, cho biết doanh thu thuần và số đơn khi lọc **ngày 04/11/2026, vùng TP.HCM**. Giải thích vì sao đếm số dòng hàng có thể sai nếu dùng làm số đơn.
3. Đề xuất ba tác vụ cho người dùng thực hiện trong buổi xem bản mẫu; với mỗi tác vụ, nêu kết quả hoặc biểu hiện quan sát được.
4. Người dùng đề nghị thêm dự báo doanh thu quý trong lúc xem bản mẫu. Bạn sẽ ghi nhận và quyết định xử lý yêu cầu này ra sao?
5. Liệt kê hai việc bản mẫu chưa chứng minh được và loại kiểm thử cần thực hiện trước khi đưa báo cáo vào vận hành.

### Gợi ý tự đối chiếu

- Hai câu hỏi có thể là “Vùng nào có doanh thu thuần lớn nhất trong kỳ?” và “Có bao nhiêu đơn hoàn tất theo vùng?”. Chỉ số tương ứng là doanh thu thuần và số mã đơn hoàn tất duy nhất.
- Ngày **04/11/2026**, vùng **TP.HCM** chỉ có dòng `L05`: doanh thu thuần `1 × 500 − 50 = 450` nghìn đồng, **1 đơn (`O104`)**. Khi lọc cả hai ngày, `O101` có hai dòng nhưng chỉ là một đơn, nên không được đếm hai lần.
- Tác vụ có thể gồm lọc TP.HCM (kỳ 03–04/11 được **2.100 nghìn đồng, 2 đơn**), lọc ngày 03/11 (được **1.650 nghìn đồng, 1 đơn**), và nhận diện thời điểm cập nhật từ nhãn trên màn hình.
- Dự báo quý là **đề xuất mở rộng phạm vi**; ghi vào nhật ký thay đổi/backlog, xác định mục tiêu, dữ liệu và người phê duyệt trước khi quyết định đưa vào vòng sau.
- Bản mẫu chưa chứng minh được **quyền truy cập trên dữ liệu thực** và **làm mới đúng hạn**; cần kiểm thử phân quyền bằng tài khoản theo vai trò, cùng kiểm thử lịch làm mới, cảnh báo và đối soát độ tươi trên môi trường triển khai.

## 11. Ghi nhớ

Phát triển bản mẫu trong BI là quá trình **làm rõ và kiểm chứng yêu cầu**, không chỉ thiết kế bố cục. Một vòng bản mẫu hiệu quả bắt đầu từ quyết định kinh doanh, xác nhận định nghĩa chỉ số và hạt dữ liệu, cho người dùng thực hiện tác vụ, ghi phản hồi có thể xử lý, rồi chốt phiên bản cùng tiêu chí chấp nhận. Bản mẫu được duyệt tạo căn cứ để xây báo cáo trên Excel, Power BI, Tableau hoặc Looker; chất lượng và mức sẵn sàng đưa vào sử dụng phải tiếp tục được chứng minh bằng đối soát số liệu, kiểm thử quyền truy cập và vận hành cập nhật dữ liệu.
