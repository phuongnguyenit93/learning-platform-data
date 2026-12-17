# So sánh vai trò của Excel, Power BI, Tableau và Looker

> **Chương:** Nền tảng BI  
> **Phạm vi:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò điển hình của Excel, Power BI, Tableau và Looker trong quy trình Business Intelligence (BI).
- So sánh các công cụ theo nhu cầu phân tích, mô hình dữ liệu, trực quan hóa, chia sẻ và quản trị chỉ số.
- Chọn công cụ phù hợp với một tình huống kinh doanh, đồng thời nêu điều kiện để lựa chọn đó có hiệu quả.
- Nhận biết các kiểm soát dữ liệu cần có dù báo cáo được xây dựng bằng công cụ nào.

## 2. Bốn công cụ cùng giải quyết bài toán gì?

Một hệ thống BI hữu ích cần biến dữ liệu từ hoạt động kinh doanh thành thông tin đáng tin cậy để ra quyết định. Ví dụ, một chuỗi cửa hàng muốn biết doanh thu thuần theo khu vực, biên lợi nhuận gộp theo sản phẩm, nguyên nhân giảm doanh số và kết quả sau chương trình khuyến mại.

Quy trình thường có các hoạt động:

1. **Thu thập và chuẩn bị dữ liệu:** lấy dữ liệu từ tệp, hệ thống bán hàng hoặc kho dữ liệu; xử lý thiếu, sai và trùng.
2. **Định nghĩa và mô hình hóa:** thống nhất kỳ báo cáo, hạt dữ liệu, mối quan hệ giữa bảng và cách tính từng KPI.
3. **Phân tích và trình bày:** dùng bảng, biểu đồ và bộ lọc để trả lời câu hỏi kinh doanh.
4. **Phân phối và vận hành:** phân quyền truy cập, cập nhật dữ liệu, đối soát và theo dõi chất lượng báo cáo.

Cả bốn công cụ đều có thể xuất hiện trong quy trình này, nhưng điểm mạnh và cách vận hành khác nhau. Một dashboard đẹp không tự bảo đảm số liệu đúng; định nghĩa KPI và nguồn dữ liệu phải được kiểm soát trước.

## 3. So sánh nhanh theo vai trò

| Góc nhìn | Excel | Power BI | Tableau | Looker |
|---|---|---|---|---|
| **Vai trò nổi bật** | Bảng tính, phân tích linh hoạt và kiểm tra số liệu | Xây dựng báo cáo, mô hình chỉ số và dashboard dùng chung | Khám phá dữ liệu trực quan, phân tích sâu và kể chuyện bằng biểu đồ | Khai thác dữ liệu trên nền tảng SQL với lớp định nghĩa nghiệp vụ tập trung |
| **Người dùng thường gặp** | Nhân viên nghiệp vụ, kế toán, nhà phân tích | Nhà phân tích BI, chủ báo cáo, người quản trị dữ liệu | Nhà phân tích dữ liệu, nhóm cần trực quan hóa chuyên sâu | Nhóm dữ liệu xây dựng mô hình và người dùng nghiệp vụ khai thác dữ liệu đã quản trị |
| **Chuẩn bị và mô hình dữ liệu** | Công thức, Power Query, PivotTable; Data Model/Power Pivot tùy môi trường | Power Query, quan hệ giữa bảng, semantic model và DAX | Kết nối, quan hệ/join, phép tính; có thể chuẩn bị dữ liệu bằng Tableau Prep | Mô hình nghiệp vụ bằng LookML trên dữ liệu lưu trong cơ sở dữ liệu/kho dữ liệu |
| **Trực quan và tương tác** | Biểu đồ, PivotChart, slicer, bảng tính linh hoạt | Báo cáo và dashboard tương tác, bộ lọc, drill-down | Khả năng khám phá trực quan và tinh chỉnh biểu đồ mạnh | Explore, dashboard và nội dung nhúng dựa trên mô hình được định nghĩa |
| **Chia sẻ và quản trị** | Chia sẻ tệp hoặc cộng tác qua nền tảng lưu trữ; cần kiểm soát phiên bản | Không gian làm việc, quyền truy cập, làm mới, kiểm soát ở mô hình/báo cáo | Xuất bản qua Tableau Cloud/Server, quản lý quyền và nguồn dữ liệu | Phân quyền, mô hình dùng chung và quản lý định nghĩa chỉ số qua LookML |
| **Phụ thuộc đáng chú ý** | Dễ phát sinh nhiều bản tệp/công thức khi mở rộng | Cần thiết kế mô hình và cấu hình dịch vụ/phân quyền phù hợp | Cần kỹ năng thiết kế biểu đồ, tổ chức nội dung và quản trị nguồn | Cần nền dữ liệu SQL phù hợp và năng lực xây dựng, duy trì LookML |

Đây là các **vai trò điển hình**, không phải giới hạn cứng. Excel có thể làm dashboard; Power BI và Tableau đều phân tích trực quan; Looker cũng có dashboard. Sự khác biệt quan trọng là nơi định nghĩa chỉ số, cách người dùng khám phá dữ liệu và cách hệ thống được vận hành khi nhiều người cùng sử dụng.

## 4. Vai trò của từng công cụ

### 4.1. Excel — phân tích linh hoạt gần dữ liệu

**Excel** phù hợp khi người dùng cần thao tác trực tiếp trên dữ liệu, kiểm tra một phép tính hoặc tạo báo cáo nhỏ trong thời gian ngắn.

- **Thế mạnh:** công thức và bảng tính quen thuộc; phân tích tình huống giả định; đối soát từng dòng; PivotTable, PivotChart, Power Query hỗ trợ tổng hợp và làm sạch dữ liệu.
- **Tình huống điển hình:** nhân viên kinh doanh kiểm tra chênh lệch doanh số theo tháng; kế toán đối chiếu bảng tổng hợp với chứng từ; nhà phân tích thử công thức KPI trước khi chuẩn hóa.
- **Điểm cần quản lý:** tệp gửi qua nhiều kênh dễ khác phiên bản; công thức có thể bị sửa; nhập tay và nối tệp thủ công làm tăng rủi ro. Với nhiều nguồn dữ liệu, người dùng và lịch cập nhật phức tạp, cần thêm quy trình quản trị hoặc một nền tảng BI tập trung.

Excel có các khả năng nhập, biến đổi và mô hình dữ liệu tùy phiên bản/cấu hình. Không nên mặc định mọi bản cài đặt đều có cùng tiện ích. Khi dùng Excel lâu dài, hãy lưu nguồn dữ liệu, mô tả công thức và cách tái tạo báo cáo.

### 4.2. Power BI — mô hình chỉ số và báo cáo dùng chung

**Power BI** phù hợp khi tổ chức muốn đưa nhiều nguồn dữ liệu vào một mô hình báo cáo nhất quán, sau đó phân phối kết quả đến các nhóm kinh doanh.

- **Thế mạnh:** Power Query để chuẩn bị dữ liệu; semantic model với quan hệ giữa bảng; ngôn ngữ DAX cho các phép đo; báo cáo tương tác, lọc và phân tích theo nhiều chiều.
- **Tình huống điển hình:** công ty có các bảng bán hàng, sản phẩm và chi nhánh, cần một bộ KPI thống nhất cho quản lý vùng và ban điều hành.
- **Điểm cần quản lý:** thiết kế quan hệ, lịch dữ liệu, ngữ cảnh bộ lọc trong DAX, quyền xem dữ liệu và quyền xuất bản. Dịch vụ chia sẻ, lịch làm mới và loại kết nối khả dụng phụ thuộc cấu hình triển khai và quyền sử dụng.

Ví dụ, doanh thu thuần có thể là một **measure** chung. Các trang báo cáo khác nhau dùng lại measure này thay vì mỗi người tự gõ công thức riêng. Tuy vậy, cần ghi rõ quy tắc loại đơn hủy, xử lý hoàn hàng và thời điểm ghi nhận doanh thu.

### 4.3. Tableau — khám phá và truyền đạt câu chuyện từ dữ liệu

**Tableau** nổi bật ở quá trình kéo thả để khám phá các mối quan hệ, mẫu hình và ngoại lệ trong dữ liệu, rồi trình bày phát hiện bằng biểu đồ và dashboard.

- **Thế mạnh:** nhiều kiểu biểu diễn và tùy chỉnh trực quan; thao tác khám phá theo chiều dữ liệu; kết hợp bộ lọc, hành động tương tác và nội dung giải thích.
- **Tình huống điển hình:** nhóm phân tích muốn tìm khu vực làm biên lợi nhuận giảm, so sánh phân bố giá trị đơn hàng hoặc trình bày sự thay đổi theo thời gian.
- **Điểm cần quản lý:** cách chọn biểu đồ có thể làm người xem hiểu nhầm; phép tính và bộ lọc cần được kiểm chứng. Khi phát hành rộng, phải tổ chức quyền truy cập và nguồn dữ liệu dùng chung trên Tableau Cloud hoặc Tableau Server.

Tableau vẫn có khả năng mô hình hóa, tính toán và xây dựng dashboard quản trị. Giá trị khác biệt thường nằm ở trải nghiệm khám phá trực quan; không có nghĩa mọi dự án trực quan hóa đều bắt buộc dùng Tableau.

### 4.4. Looker — lớp định nghĩa nghiệp vụ trên nền dữ liệu tập trung

**Looker** phù hợp khi doanh nghiệp đã có dữ liệu trong cơ sở dữ liệu hoặc kho dữ liệu hỗ trợ SQL và muốn quản lý cách người dùng khai thác dữ liệu thông qua mô hình nghiệp vụ nhất quán.

- **Thế mạnh:** **LookML** mô tả các chiều, phép đo, quan hệ, quy tắc truy cập; người dùng kinh doanh khám phá dữ liệu qua **Explore** và xây dashboard trên nền các định nghĩa đó.
- **Tình huống điển hình:** nhiều phòng ban cần cùng định nghĩa “khách hàng đang hoạt động”, “doanh thu thuần” hoặc “đơn hàng hợp lệ” trên dữ liệu trung tâm; đội dữ liệu muốn quản lý thay đổi mô hình có kiểm soát.
- **Điểm cần quản lý:** cần thiết kế nguồn SQL và mô hình LookML đúng; hiệu năng truy vấn phụ thuộc thiết kế dữ liệu và hệ thống phía sau; đội phụ trách phải duy trì mô hình khi nghiệp vụ thay đổi.

**Không nhầm Looker với Looker Studio.** Đây là hai sản phẩm khác nhau: Looker tập trung vào mô hình ngữ nghĩa được quản trị bằng LookML và khả năng khai thác trên đó; Looker Studio chủ yếu phục vụ xây dựng, chia sẻ báo cáo và trực quan hóa thông qua các nguồn kết nối. Khi viết yêu cầu giải pháp, cần ghi rõ tên sản phẩm.

## 5. Công cụ đứng ở đâu trong quy trình BI?

| Hoạt động | Ví dụ cách thực hiện | Điều cần kiểm soát |
|---|---|---|
| Kiểm tra dữ liệu đầu vào | Excel lọc dòng, tìm trùng; Power Query làm sạch; hệ thống dữ liệu chuẩn hóa trước khi vào Tableau/Looker | Mã định danh, kiểu dữ liệu, giá trị thiếu, đơn vị |
| Chuẩn hóa KPI | Excel dùng công thức có tài liệu; Power BI định nghĩa measure; Tableau tạo phép tính/nguồn đã quản trị; Looker định nghĩa measure trong LookML | Công thức, phạm vi thời gian, quy tắc lọc, người sở hữu |
| Phân tích nguyên nhân | Excel dùng PivotTable; Power BI dùng tương tác theo chiều; Tableau khám phá trực quan; Looker dùng Explore | Phân biệt tương quan với nguyên nhân; tránh so sánh mẫu không tương đồng |
| Xuất bản báo cáo | Tệp Excel có kiểm soát; báo cáo trên Power BI Service; Tableau Cloud/Server; Looker dashboard | Quyền xem, độ tươi dữ liệu, lịch cập nhật, lịch sử thay đổi |
| Duy trì chất lượng | So sánh với nguồn chuẩn, tự động hóa kiểm tra và giám sát lịch cập nhật | Trách nhiệm xử lý khi số liệu lệch hoặc làm mới thất bại |

Không có quy tắc “chỉ một công cụ cho cả hệ thống”. Chẳng hạn, dữ liệu có thể được xử lý trong kho dữ liệu, chuyên viên dùng Excel để kiểm tra mẫu, còn người quản lý xem dashboard trên Power BI. Điều bắt buộc là **cùng một KPI phải cho kết quả khớp khi phạm vi và dữ liệu giống nhau**.

## 6. Ví dụ xuyên suốt: báo cáo bán hàng hai khu vực

Một doanh nghiệp bán hai sản phẩm A và B muốn theo dõi doanh thu thuần và biên lợi nhuận gộp. Dữ liệu mẫu sau có **một dòng cho mỗi dòng hàng bán đã hoàn tất**. Mọi số tiền đều tính bằng **nghìn đồng**, chưa xét thuế, phí vận chuyển và hoàn hàng.

| Mã dòng | Ngày bán | Khu vực | Sản phẩm | Số lượng | Đơn giá | Giảm giá cả dòng | Giá vốn một đơn vị |
|---|---|---|---|---:|---:|---:|---:|
| L01 | 01/10/2026 | TP.HCM | A | 2 | 500 | 0 | 300 |
| L02 | 01/10/2026 | TP.HCM | B | 1 | 800 | 100 | 450 |
| L03 | 02/10/2026 | Hà Nội | A | 3 | 500 | 150 | 300 |
| L04 | 02/10/2026 | Hà Nội | B | 1 | 800 | 0 | 450 |

**Thống nhất công thức trước khi chọn công cụ:**

- **Doanh thu gộp:** tổng (số lượng × đơn giá).
- **Doanh thu thuần:** tổng (số lượng × đơn giá − giảm giá cả dòng).
- **Giá vốn:** tổng (số lượng × giá vốn một đơn vị).
- **Lợi nhuận gộp:** doanh thu thuần − giá vốn.
- **Biên lợi nhuận gộp:** lợi nhuận gộp / doanh thu thuần × 100%; cần quy định riêng khi doanh thu thuần bằng 0.

Từ bốn dòng dữ liệu:

| KPI | TP.HCM | Hà Nội | Tổng |
|---|---:|---:|---:|
| Doanh thu thuần (nghìn đồng) | 1.700 | 2.150 | 3.850 |
| Giá vốn (nghìn đồng) | 1.050 | 1.350 | 2.400 |
| Lợi nhuận gộp (nghìn đồng) | 650 | 800 | 1.450 |
| Biên lợi nhuận gộp | 38,24% | 37,21% | 37,66% |

Kiểm tra: tổng doanh thu gộp là 4.100; giảm giá là 250; vì vậy doanh thu thuần bằng 4.100 − 250 = 3.850. **Không lấy trung bình cộng hai tỷ lệ biên lợi nhuận vùng** để tính tỷ lệ toàn doanh nghiệp; phải lấy tổng lợi nhuận gộp chia tổng doanh thu thuần.

### Cùng một câu hỏi, bốn cách triển khai

**Câu hỏi:** “Khu vực nào đóng góp nhiều doanh thu thuần hơn và biên lợi nhuận có khác biệt không?”

| Công cụ | Cách tiếp cận phù hợp | Sản phẩm đầu ra |
|---|---|---|
| **Excel** | Tạo cột tính doanh thu thuần và giá vốn theo dòng, dùng PivotTable nhóm theo khu vực, kiểm tra tổng với dữ liệu gốc | Bảng đối chiếu nhanh cho nhân viên và trưởng nhóm |
| **Power BI** | Nạp bảng giao dịch, tạo measure doanh thu thuần/lợi nhuận/biên lợi nhuận, đặt bộ lọc khu vực và thời gian | Báo cáo tương tác dùng chung cho quản lý |
| **Tableau** | Kết nối bộ dữ liệu đã kiểm tra, tạo phép tính rồi đặt khu vực trên biểu đồ, dùng màu hoặc chú thích để làm rõ chênh lệch | Phân tích trực quan giúp thảo luận nguyên nhân |
| **Looker** | Định nghĩa doanh thu thuần, giá vốn và vùng trong LookML; người dùng chọn các trường ở Explore để tạo bảng hoặc dashboard | Chỉ số được quản trị tập trung và khai thác lại giữa các nhóm |

Ví dụ biểu thức tương đương cho **doanh thu thuần**, giả sử tên cột được đặt như dưới đây:

**Excel, ở bảng có cột có cấu trúc:**

    =[@SoLuong]*[@DonGia]-[@GiamGia]

**Power BI, measure DAX trên bảng Sales:**

    DoanhThuThuan =
        SUMX(
            Sales,
            Sales[SoLuong] * Sales[DonGia] - Sales[GiamGia]
        )

**Tableau, calculated field được tổng hợp trên các dòng dữ liệu:**

    SUM([SoLuong] * [DonGia] - [GiamGia])

**Looker, ví dụ measure trong view LookML:**

    measure: doanh_thu_thuan {
      type: sum
      sql: ${TABLE}.so_luong * ${TABLE}.don_gia - ${TABLE}.giam_gia ;;
      value_format_name: "decimal_2"
    }

Các ví dụ chỉ minh họa cách diễn đạt **cùng một quy tắc nghiệp vụ**; tên cột, cú pháp đối với nguồn thực tế và xử lý giá trị rỗng cần được cấu hình, thử nghiệm. Trong Looker, trường SQL ở ví dụ giả định các cột tương ứng đã tồn tại trong nguồn dữ liệu. Khi dữ liệu có hoàn hàng, nhiều loại tiền hoặc giảm giá cấp đơn hàng, phải bổ sung quy tắc phân bổ và ghi nhận trước khi tính KPI.

## 7. Cách chọn công cụ theo hoàn cảnh

Hãy bắt đầu bằng **quyết định cần hỗ trợ**, sau đó đánh giá phạm vi và cách vận hành:

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do |
|---|---|---|
| Một chuyên viên kiểm tra chênh lệch giữa hai tệp hàng tuần | Excel | Thao tác trực tiếp, đối soát và thử phép tính nhanh |
| Nhiều nhóm cần dashboard định kỳ, đặc biệt khi đã dùng hệ sinh thái Microsoft | Power BI | Có mô hình chỉ số dùng chung và quy trình chia sẻ báo cáo |
| Nhóm phân tích cần khám phá phân bố, ngoại lệ, thay đổi theo nhiều chiều | Tableau | Khả năng trực quan hóa và khám phá linh hoạt |
| Doanh nghiệp có kho dữ liệu SQL trung tâm và cần định nghĩa KPI dùng chung giữa nhiều nhóm | Looker | LookML làm lớp quản trị định nghĩa nghiệp vụ và hỗ trợ khai thác thống nhất |
| Cần kiểm tra kết quả của dashboard trước kỳ họp | Excel kết hợp một nền tảng BI | Excel hỗ trợ đối soát, nền tảng BI phục vụ phân phối và sử dụng lặp lại |

Bảng trên là **gợi ý theo nhu cầu**, không phải bảng xếp hạng. Power BI cũng có thể dùng để khám phá dữ liệu; Tableau có thể phục vụ dashboard định kỳ; Looker cũng đáp ứng nhu cầu phân tích và báo cáo; Excel vẫn hữu ích trong hệ thống lớn.

Trước khi quyết định, cần hỏi:

1. **Ai sử dụng, bao nhiêu người và để ra quyết định gì?** Một người đối soát khác với hàng trăm người dùng dashboard.
2. **Dữ liệu đến từ đâu?** Một tệp xuất từ hệ thống khác với nhiều bảng đã chuẩn hóa trong kho dữ liệu SQL.
3. **KPI có cần dùng chung và được quản lý tập trung không?** Càng nhiều phòng ban, càng cần chủ sở hữu và một nguồn định nghĩa thống nhất.
4. **Cần khám phá tự do hay nhận báo cáo cố định?** Hành vi người dùng ảnh hưởng mạnh đến cách thiết kế báo cáo.
5. **Báo cáo cần mới đến mức nào?** Làm mới hàng ngày, hàng giờ hay theo sự kiện kéo theo yêu cầu kỹ thuật khác nhau; không công cụ nào bảo đảm “thời gian thực” trong mọi cấu hình.
6. **Ai duy trì mô hình, quyền truy cập và việc kiểm tra dữ liệu?** Phân công trách nhiệm phải rõ.
7. **Chi phí toàn bộ là gì?** Xét quyền sử dụng, cơ sở hạ tầng, tích hợp, đào tạo và vận hành theo phương án triển khai cụ thể; tránh dựa vào một giá niêm yết đơn lẻ.

## 8. Sai lầm thường gặp và cách phòng tránh

**Sai lầm 1 — Chọn công cụ trước khi thống nhất KPI.** Hai dashboard có thể cùng đặt tên “doanh thu” nhưng một bên cộng doanh thu gộp, bên kia trừ giảm giá. **Khắc phục:** lập bảng từ điển KPI: tên, công thức, nguồn, bộ lọc, đơn vị, chu kỳ, người phê duyệt.

**Sai lầm 2 — Coi trực quan đẹp là dữ liệu đúng.** Biểu đồ có thể che mất dữ liệu trùng, ngày lệch múi giờ hoặc mẫu chưa đầy đủ. **Khắc phục:** kiểm tra số dòng, khóa, giá trị rỗng, tổng kiểm soát và đối chiếu với nguồn đã thống nhất.

**Sai lầm 3 — Nhân bản phép tính tùy ý.** Mỗi workbook hoặc dashboard tự viết công thức sẽ khó bảo đảm nhất quán. **Khắc phục:** tập trung phép tính tại lớp mô hình phù hợp, ghi phiên bản định nghĩa và giới hạn việc sửa trái phép.

**Sai lầm 4 — Nhầm “tự động cập nhật” với “luôn mới”.** Lịch làm mới có thể thất bại hoặc nguồn đến trễ. **Khắc phục:** hiện thời điểm dữ liệu được cập nhật và cảnh báo khi không đạt ngưỡng độ tươi đã cam kết.

**Sai lầm 5 — Chia sẻ dữ liệu vượt phạm vi được phép.** Người xem có thể cần số liệu tổng hợp thay vì từng giao dịch nhạy cảm. **Khắc phục:** phân quyền theo vai trò, áp dụng lọc dữ liệu phù hợp, kiểm tra quyền xuất và chia sẻ.

## 9. Bài tập vận dụng

Một công ty có ba nhu cầu:

- **Nhóm A:** mỗi cuối tuần rà soát khoảng 300 dòng công nợ xuất ra từ hệ thống, tìm chứng từ sai và giải thích chênh lệch cho kế toán trưởng.
- **Nhóm B:** 20 quản lý vùng cần cùng xem doanh thu và lợi nhuận theo tháng; định nghĩa KPI phải nhất quán, dữ liệu được cập nhật theo lịch.
- **Nhóm C:** công ty đã có kho dữ liệu SQL, nhiều bộ phận dùng chung logic khách hàng hoạt động; đội dữ liệu cần quản trị và tái sử dụng các định nghĩa đó.

**Yêu cầu:** Đề xuất công cụ khởi đầu cho mỗi nhóm, giải thích lựa chọn bằng hai tiêu chí và nêu một kiểm soát chất lượng dữ liệu bắt buộc. Với nhóm B, hãy giải thích trường hợp nào Tableau có thể là lựa chọn hợp lý thay cho Power BI.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Nhóm A:** Excel phù hợp để kiểm tra từng dòng và đối soát nhanh; cần bảo vệ nguồn tệp, ghi chú điều chỉnh và lưu kết quả theo kỳ.
- **Nhóm B:** Power BI là lựa chọn khởi đầu hợp lý nếu muốn semantic model và báo cáo chia sẻ định kỳ, nhất là trong hệ sinh thái Microsoft. Tableau cũng hợp lý nếu tổ chức đã có hạ tầng, kỹ năng Tableau hoặc ưu tiên khám phá trực quan. Cả hai cần cùng một định nghĩa doanh thu/lợi nhuận, quyền truy cập và giám sát lịch làm mới.
- **Nhóm C:** Looker phù hợp với kho SQL và yêu cầu định nghĩa KPI bằng LookML có quản trị; cần kiểm tra thiết kế mô hình, quyền truy cập và kết quả truy vấn với nguồn chuẩn.

</details>

## 10. Ghi nhớ

Trong BI, **Excel** giúp phân tích và đối soát linh hoạt; **Power BI** mạnh ở mô hình chỉ số và phân phối báo cáo; **Tableau** mạnh ở khám phá và truyền đạt dữ liệu bằng trực quan; **Looker** mạnh ở khai thác qua lớp định nghĩa nghiệp vụ tập trung trên nền dữ liệu SQL. Công cụ có thể phối hợp, nhưng giá trị quyết định nằm ở **KPI nhất quán, mô hình dữ liệu đúng, báo cáo dễ hiểu và quy trình cập nhật/kiểm soát rõ ràng**.
