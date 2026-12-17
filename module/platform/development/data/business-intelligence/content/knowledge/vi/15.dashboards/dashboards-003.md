# Thiết kế bố cục tổng quan theo dõi mục tiêu và tình trạng kinh doanh

## 1. Dashboard tổng quan phục vụ quyết định nào?

**Dashboard tổng quan kinh doanh** không chỉ là nơi xếp nhiều biểu đồ trên một màn hình. Đó là giao diện để người có trách nhiệm nhìn thấy **mục tiêu, kết quả thực tế, mức chênh lệch, diễn biến, khu vực bất thường và hành động ưu tiên** trong thời gian họ cần ra quyết định.

Một trưởng vùng chuẩn bị họp lúc 08:00 cần nhanh chóng trả lời:

1. **Hiện tại có đạt mục tiêu không?** Chênh lệch bao nhiêu, tốt hơn hay xấu hơn kỳ so sánh?
2. **Tình trạng nào cần chú ý nhất?** Cửa hàng, sản phẩm hoặc bước vận hành nào tạo phần lớn khoảng cách?
3. **Tình hình đang cải thiện hay xấu đi?** Chênh lệch là sự kiện nhất thời hay xu hướng lặp lại?
4. **Tôi nên làm gì tiếp?** Cần mở chi tiết nào, giao ai kiểm tra và đến khi nào?
5. **Số liệu này đáng tin đến đâu?** Kỳ đã chốt chưa, còn nguồn nào thiếu và phiên bản được cập nhật lúc nào?

Nếu dashboard trả lời được cả năm câu hỏi, nó hỗ trợ quản trị. Nếu chỉ hiển thị doanh thu lớn ở giữa trang mà không có mục tiêu, phạm vi hoặc trạng thái dữ liệu, người dùng vẫn phải tự làm phần phân tích quan trọng nhất.

Bài học thuộc chương **Bảng điều khiển** của module **BUSINESS_INTELLIGENCE**. Phạm vi là thiết kế hệ thống báo cáo hỗ trợ quyết định, chuẩn hóa chỉ số, tổ chức mô hình dữ liệu, kiểm tra số liệu và triển khai bằng **Excel, Power BI, Tableau hoặc Looker**. Nội dung tập trung **bố cục tổng quan theo dõi mục tiêu và tình trạng kinh doanh**, không chỉ vào kỹ thuật chọn màu hay tạo một biểu đồ riêng lẻ.

### Kết quả học tập

Sau bài, người học có thể:

- Chuyển một yêu cầu kinh doanh thành cấu trúc trang dashboard **tổng quan → phát hiện → giải thích → hành động**.
- Xác định các KPI cần đặt ở vùng chú ý đầu tiên, cùng **actual, target, gap, trend và status**.
- Tạo bố cục có thứ bậc thị giác, đủ thông tin nhưng không gây quá tải.
- Chọn loại biểu đồ phù hợp để so **kết quả với mục tiêu**, xem **xu hướng** và **phân rã nguyên nhân**.
- Quy định tương tác, bộ lọc, trạng thái dữ liệu và quyền xem mà không làm sai nghĩa của số liệu.
- Xây dựng wireframe cho màn hình lớn, laptop, thiết bị nhỏ và bản xuất báo cáo.
- Kiểm thử một dashboard tổng quan bằng bộ số liệu và tiêu chí nghiệm thu có thể đo.

## 2. Bắt đầu từ người xem, nhịp quyết định và câu hỏi hành động

Không có một bố cục chung tốt nhất cho mọi tổ chức. Trước khi vẽ khung trang, hãy xác định **vai trò của người dùng**, **quyết định cần hỗ trợ** và **tần suất sử dụng**.

| Vai trò | Nhịp sử dụng | Câu hỏi đầu tiên | Phản hồi mong đợi |
|---|---|---|---|
| Ban điều hành | Tháng/tuần | Các mục tiêu tài chính và tăng trưởng có được đáp ứng? | Xác định ưu tiên điều chỉnh và phân bổ nguồn lực. |
| Trưởng vùng | Ngày/tuần | Cửa hàng nào lệch mục tiêu và cần hỗ trợ? | Chọn điểm bán cần rà soát trước. |
| Quản lý cửa hàng | Theo ca/ngày | Đơn hàng, tồn kho hoặc năng suất có bất thường? | Điều phối nhân sự, kiểm tra quy trình. |
| Trưởng marketing | Ngày/tuần | Chiến dịch có tạo kết quả và đạt ngân sách? | Phân tích kênh, đánh giá và đề xuất thử nghiệm. |
| Nhóm vận hành BI | Mỗi đợt cập nhật | Dữ liệu đã đủ và đáng tin để công bố chưa? | Xử lý nguồn lỗi, dữ liệu đến trễ, kiểm soát chất lượng. |

**Một dashboard tổng quan nên có một người xem chính và một quyết định chính.** Có thể phục vụ nhiều nhóm bằng trang phân cấp hoặc quyền xem khác nhau, nhưng không nên nhồi toàn bộ yêu cầu của mọi phòng ban vào một màn hình duy nhất.

### 2.1. Câu phát biểu thiết kế

Mẫu diễn đạt trước khi dựng biểu đồ:

> “Mỗi sáng, trưởng vùng cần xác định các cửa hàng có nguy cơ không đạt mục tiêu tháng, mức chênh lệch và nguyên nhân cần kiểm tra; trang mặc định hiển thị kỳ đã chốt hoặc chế độ tiến độ tháng có đánh dấu rõ, trong phạm vi cửa hàng người này được phép xem.”

Từ câu trên, thiết kế mới suy ra những thành phần cần có: KPI doanh thu, mục tiêu, chênh lệch, tình trạng theo cửa hàng, xu hướng ngày và liên kết tới trang chi tiết.

### 2.2. Phân biệt màn hình giám sát với báo cáo phân tích chuyên sâu

- **Dashboard giám sát:** ưu tiên tín hiệu, ngoại lệ và điều hướng; người dùng phải hiểu tình hình trong vài giây đầu.
- **Báo cáo phân tích chuyên sâu:** có nhiều chiều, biểu đồ, bảng giao dịch và bộ lọc phục vụ điều tra.
- **Báo cáo định kỳ xuất file:** tối ưu cho một mốc chốt, khả năng đọc độc lập và truy vết phiên bản.

Không nhất thiết hiển thị cùng mức chi tiết trên cả ba. Một trang tổng quan tốt cho phép **đi sâu khi cần**, thay vì buộc tất cả người xem đọc toàn bộ bảng giao dịch.

## 3. Xây “hợp đồng hiển thị” cho từng KPI

Trước khi chọn thẻ KPI hay biểu đồ, phải thống nhất định nghĩa. Cùng tên **Doanh thu** có thể ám chỉ giá trị đơn tạo, đơn thanh toán hoặc giá trị ghi nhận; nếu KPI chưa chuẩn, thiết kế đẹp chỉ làm sai lệch lan rộng.

| Thuộc tính | Câu hỏi kiểm soát |
|---|---|
| **Tên và mã chỉ số** | Người dùng đọc tên gì? Các báo cáo có dùng cùng một định nghĩa không? |
| **Công thức** | Tử số, mẫu số, đơn vị và quy tắc cộng gộp là gì? |
| **Tập dữ liệu** | Đơn/cửa hàng/sản phẩm/trạng thái nào được tính, đối tượng nào loại trừ? |
| **Độ hạt** | Dữ liệu nguồn ở cấp đơn, dòng hàng, cửa hàng–ngày hay cửa hàng–tháng? |
| **Kỳ và mốc chốt** | Dùng ngày tạo, ngày thanh toán hay ngày giao? Múi giờ nào? |
| **Target** | Mục tiêu dành cho tập đối tượng và kỳ nào? Ai phê duyệt phiên bản mục tiêu? |
| **Hướng tốt** | Giá trị càng cao càng tốt hay càng thấp càng tốt? Có khoảng tối ưu không? |
| **Ngưỡng** | Lệch bao nhiêu mới xem là cảnh báo? Ngưỡng có nguồn phê duyệt không? |
| **Nguồn và độ mới** | Dataset nào, thời điểm kiểm tra/công bố nào? |
| **Chủ sở hữu** | Ai xử lý chênh lệch và ai chịu trách nhiệm giải thích metric? |

### 3.1. Sáu giá trị thường cần trên scorecard

Một KPI không nhất thiết luôn hiển thị đủ sáu giá trị trên mặt thẻ, nhưng mô hình dữ liệu phải hỗ trợ khi người dùng cần:

1. **Actual:** giá trị thực tế của phạm vi và kỳ đã chọn.
2. **Target:** mục tiêu tương ứng **cùng phạm vi, cùng kỳ, cùng đơn vị**.
3. **Gap:** actual − target, có đơn vị.
4. **Attainment:** actual / target, nếu phép chia có nghĩa.
5. **Comparison:** chênh lệch với kỳ trước, cùng kỳ năm trước hoặc baseline được chỉ rõ.
6. **Status:** đạt, theo dõi, cần can thiệp, chưa đủ dữ liệu hoặc không đánh giá được theo quy tắc.

Với chỉ số **càng thấp càng tốt**, chẳng hạn tỷ lệ hoàn hàng, không nên dùng nguyên công thức actual / target rồi tô xanh khi số lớn. Nên hiển thị **actual, giới hạn tối đa, độ lệch theo điểm phần trăm** và nhãn tình trạng.

### 3.2. Không chọn KPI chỉ vì có dữ liệu

Trang tổng quan cần cân bằng:

- **Kết quả kinh doanh:** doanh thu, lợi nhuận gộp, số đơn, tăng trưởng.
- **Chất lượng kết quả:** biên lợi nhuận, tỷ lệ hoàn/hủy, chất lượng phục vụ.
- **Chỉ báo dẫn dắt phù hợp:** lượng khách, tỷ lệ chuyển đổi, độ trễ giao hàng, nguồn hàng.
- **Độ tin cậy báo cáo:** tình trạng chốt kỳ, độ mới và mức đầy đủ dữ liệu.

Không nên đặt 15–20 KPI ngang hàng rồi gọi đó là tổng quan. Với màn hình đầu, thường cần **một số ít KPI trọng yếu** và khả năng điều hướng sang trang phân tích sâu hơn; số lượng cụ thể tùy mục tiêu và kích thước màn hình.

## 4. Bộ số liệu xuyên suốt: ba cửa hàng bán lẻ

Một doanh nghiệp bán lẻ **giả định** có ba cửa hàng và đang đánh giá **tháng 10/2026 đã chốt**. Dữ liệu được đối soát đầy đủ **3/3 cửa hàng**; các mục tiêu và số kỳ trước sử dụng **cùng định nghĩa giá trị thuần vận hành, cùng đơn vị triệu VND và cùng phạm vi cửa hàng**.

### 4.1. Mục tiêu và thực tế từng cửa hàng

| Cửa hàng | Vùng | Doanh thu kỳ trước (triệu VND) | Mục tiêu (triệu VND) | Thực tế (triệu VND) | Số đơn thực tế |
|---|---|---:|---:|---:|---:|
| N1 | Bắc | 420 | 480 | 450 | 380 |
| N2 | Bắc | 270 | 360 | 300 | 250 |
| C1 | Trung | 310 | 360 | 330 | 270 |
| **Tổng** | **Toàn doanh nghiệp** | **1.000** | **1.200** | **1.080** | **900** |

**Giả định:** số doanh thu là giá trị thuần vận hành sau các điều chỉnh đã được nghiệp vụ xác nhận; không tự coi là doanh thu kế toán. Kỳ trước là **tháng 09/2026 đã chốt**, còn kỳ đánh giá là **10/2026**; giả định các cửa hàng hoạt động đủ hai kỳ.

Các chỉ số bổ sung, độc lập về định nghĩa nhưng cùng phạm vi kỳ:

| Chỉ số | Thực tế | Mục tiêu/giới hạn | Hướng tốt |
|---|---:|---:|---|
| Số đơn thanh toán hợp lệ | 900 đơn | 1.000 đơn | Càng cao càng tốt |
| Biên lợi nhuận gộp | 27% | Tối thiểu 30% | Càng cao càng tốt |
| Tỷ lệ đơn hoàn theo cohort đủ điều kiện | 45/900 = 5% | Tối đa 3% | Càng thấp càng tốt |

Ở đây giả định **900 đơn trong mẫu tỷ lệ hoàn** chính là tập đơn đủ điều kiện được theo dõi đến cùng mốc chốt; **45 đơn** trong số này đã xác nhận hoàn theo quy tắc. Trong hệ thống thật, tập đơn dùng làm mẫu số tỷ lệ hoàn có thể khác số đơn thanh toán trong kỳ: cần ghi rõ **cohort, khoảng theo dõi và thời điểm ghi nhận hoàn** trước khi so sánh.

### 4.2. Các phép tính tổng quan

~~~text
Doanh thu thực tế             = 450 + 300 + 330 = 1.080 triệu VND
Doanh thu mục tiêu            = 480 + 360 + 360 = 1.200 triệu VND
Khoảng cách so với mục tiêu   = 1.080 - 1.200 = -120 triệu VND
Mức hoàn thành mục tiêu       = 1.080 / 1.200 = 90,00%
Mức thiếu so với mục tiêu     = 120 / 1.200 = 10,00%

Doanh thu kỳ trước            = 420 + 270 + 310 = 1.000 triệu VND
Chênh với kỳ trước            = 1.080 - 1.000 = +80 triệu VND
Tăng trưởng so với kỳ trước   = 80 / 1.000 = +8,00%

Số đơn thực tế / mục tiêu     = 900 / 1.000 = 90,00%
AOV toàn kỳ                   = 1.080 triệu / 900 đơn
                               = 1,20 triệu VND/đơn

Biên lợi nhuận gộp            = 27,00%, thấp hơn mục tiêu 3 điểm phần trăm
Tỷ lệ hoàn theo cohort        = 45 / 900 = 5,00%
Vượt giới hạn tỷ lệ hoàn      = 5,00% - 3,00% = +2 điểm phần trăm
~~~

**Thông điệp kinh doanh chính:** doanh thu **tăng 8% so với tháng trước nhưng vẫn thiếu 120 triệu VND so với mục tiêu**; số đơn thấp hơn kế hoạch; biên lợi nhuận gộp và tỷ lệ hoàn cũng cần theo dõi. Một thẻ chỉ hiển thị “+8%” màu xanh mà không có mục tiêu **90%** sẽ làm mất thông tin quản trị quan trọng.

### 4.3. Thời điểm và phạm vi của ví dụ

Giả định dữ liệu tháng 10 được chốt tại **23:59:59 ngày 31/10/2026**, được nhóm BI kiểm tra và công bố lúc **07:00 ngày 02/11/2026**, theo múi giờ **Asia/Ho_Chi_Minh**. Người xem mở báo cáo sau khi hoàn thành kiểm tra. Mốc này là dữ liệu tình huống học tập, **không phải trạng thái hệ thống thực tế**.

Những phép tính sau chỉ đúng khi target, actual và prior dùng **cùng phạm vi, cùng cách ghi nhận và cùng đơn vị**.

## 5. Từ bộ số liệu đến một thông điệp và ba ưu tiên

Trước khi bố trí các thẻ, thử viết bản tóm tắt bằng ngôn ngữ quản trị:

> “Tháng 10/2026 đã chốt: doanh thu đạt 1.080/1.200 triệu VND (90%), còn thiếu 120 triệu. Dù tăng 8% so với tháng 09, cửa hàng N2 đóng góp 50% khoảng thiếu; biên gộp 27% thấp hơn mục tiêu 30%, và tỷ lệ hoàn 5% vượt giới hạn 3%.”

Đoạn trên có bốn lớp:

1. **Bối cảnh:** tháng 10, đã chốt, phạm vi toàn doanh nghiệp.
2. **Kết quả:** 1.080 triệu; đạt 90%; thiếu 120 triệu.
3. **So sánh và chẩn đoán:** tăng 8% nhưng chưa đạt; N2 đóng góp khoảng thiếu lớn nhất.
4. **Chất lượng và hành động:** kiểm tra biên lợi nhuận, tỷ lệ hoàn, sau đó đi sâu vào N2.

Cần phân biệt **“N2 tạo 50% khoảng thiếu”** (một phép phân rã số học) với **“N2 là nguyên nhân gây ra 50% doanh thu toàn công ty sụt giảm”**. Việc xác định nguyên nhân phải kiểm tra giá, lượng bán, cơ cấu sản phẩm, tồn kho, thị trường và các giả thuyết khác; biểu đồ tổng quan chỉ giúp **ưu tiên nơi điều tra**.

## 6. Nguyên tắc cấu trúc: tổng quan → xu hướng → phân rã → hành động

Một bố cục tổng quan thường nên đi theo thứ tự đọc:

1. **Dải ngữ cảnh:** tên báo cáo, vai trò, kỳ, phạm vi cửa hàng, trạng thái chốt và thời điểm cập nhật.
2. **Dải KPI trọng yếu:** kết quả so với mục tiêu của các chỉ số có ảnh hưởng quyết định.
3. **Diễn biến:** xu hướng theo ngày/tuần/tháng và mức tiến độ so kế hoạch.
4. **Phân rã:** cửa hàng, vùng, sản phẩm hoặc kênh đóng góp chênh lệch.
5. **Ngoại lệ và hành động:** danh sách đối tượng cần kiểm tra, ngưỡng, chủ trách nhiệm và liên kết chi tiết.
6. **Giải thích:** định nghĩa số liệu, ngoại lệ dữ liệu, giới hạn và đường dẫn đến báo cáo kiểm chứng.

~~~mermaid
flowchart TD
    A["Bối cảnh & độ tin cậy dữ liệu"] --> B["KPI: actual, target, gap, status"]
    B --> C["Xu hướng qua thời gian"]
    C --> D["Phân rã theo vùng/cửa hàng/kênh"]
    D --> E["Danh sách ngoại lệ được ưu tiên"]
    E --> F["Drill-down và hành động có chủ"]
~~~

Nguyên tắc này là **trình tự nhận thức**, không bắt buộc mọi màn hình có chính xác sáu khu vực. Với quản lý cấp cao, phân rã có thể ngắn hơn; với quản lý vận hành, khu vực ngoại lệ có thể được đặt sớm hơn.

### 6.1. Ưu tiên theo hành động, không theo số đẹp nhất

Khi một KPI tốt nhưng không đòi hỏi hành động (chẳng hạn tăng trưởng +8%), nó không nhất thiết cần chiếm vị trí lớn nhất. Một KPI đang lệch mục tiêu, có thể thay đổi bằng hành động cụ thể và đủ tin cậy thường cần được nhấn mạnh hơn.

**Ưu tiên giao diện ≠ mức độ lớn của con số**. Số doanh thu 1,08 tỷ lớn hơn tỷ lệ hoàn 5%, nhưng mức độ khẩn cấp của tỷ lệ hoàn có thể cao hơn nếu nó vi phạm giới hạn quản trị.

## 7. Wireframe tổng quan trên màn hình rộng

### 7.1. Sơ đồ bố cục 12 cột

Một phương án cho màn hình laptop/desktop có chiều ngang đủ lớn:

~~~text
┌──────────────────────────────────────────────────────────────────────────┐
│  KẾT QUẢ KINH DOANH | Tháng 10/2026 [ĐÃ CHỐT] | Toàn DN | Cập nhật 02/11│
│  Bộ lọc: [Kỳ] [Vùng] [Cửa hàng]       [Đặt lại] [Xuất] [Định nghĩa KPI]│
├──────────────────┬──────────────────┬─────────────────┬─────────────────┤
│ DOANH THU THUẦN  │ SỐ ĐƠN           │ BIÊN GỘP        │ TỶ LỆ HOÀN      │
│ 1.080 triệu VND  │ 900              │ 27,0%           │ 5,0%            │
│ Target 1.200     │ Target 1.000     │ Mức tối thiểu 30│ Giới hạn tối đa3│
│ Đạt 90% | -120   │ Đạt 90%          │ -3 điểm %       │ +2 điểm %       │
│ Theo dõi         │ Theo dõi         │ Cần can thiệp   │ Cần can thiệp   │
├────────────────────────────────────────────────┬─────────────────────────┤
│  XU HƯỚNG THỜI GIAN & ĐƯỜNG MỤC TIÊU           │  TÓM TẮT NGOẠI LỆ     │
│  Cột/đường actual và kế hoạch theo kỳ          │  N2 thiếu 60 triệu    │
│  Chú thích ngày chốt, kỳ tạm và bất thường     │  Biên gộp dưới mức   │
├──────────────────────────────────────┬─────────┴─────────────────────────┤
│  CHÊNH LỆCH THEO CỬA HÀNG            │  PHÂN RÃ KHOẢNG THIẾU              │
│  Thanh ngang: actual vs target       │  -120 = -30 N1 -60 N2 -30 C1     │
│  N2 nổi bật theo mức thiếu           │  Nơi ưu tiên điều tra: N2         │
├──────────────────────────────────────┴───────────────────────────────────┤
│  DANH SÁCH CẦN THEO DÕI / HÀNH ĐỘNG                                  │
│  Đối tượng | Gap | Mức ưu tiên | Nguyên nhân cần xác minh | Chủ xử lý │
├──────────────────────────────────────────────────────────────────────────┤
│  Nguồn | Định nghĩa chỉ số | Phiên bản | Phạm vi quyền | Hạn chế số liệu │
└──────────────────────────────────────────────────────────────────────────┘
~~~

**Đây là wireframe minh họa**, không phải tỷ lệ pixel bắt buộc. Trong thiết kế sản phẩm thật, cần kiểm tra chiều rộng tối thiểu, kích cỡ chữ, cách xuống dòng và khả năng thao tác.

### 7.2. Gợi ý tỷ lệ không gian

- **Header và bộ lọc:** đủ gọn để nhường không gian cho số liệu; nhãn kỳ và trạng thái luôn dễ thấy.
- **Các KPI chính:** đặt sớm, có cùng cấu trúc để dễ so, nhưng không bắt buộc bốn thẻ bằng nhau nếu có một KPI chủ đạo.
- **Xu hướng:** thường cần nhiều chiều ngang để đọc thời gian và so với đường mục tiêu.
- **Phân rã/ngoại lệ:** có thể đặt hai vùng song song vì chúng hỗ trợ trả lời “ở đâu?” và “cần làm gì?”.
- **Bảng chi tiết:** chỉ gồm số trường đủ phục vụ quyết định; các cột kỹ thuật đưa sang trang drill-down.
- **Ghi chú nguồn:** dễ tìm, không bắt người dùng cuộn quá xa mới thấy số liệu đang tạm.

Nếu biểu đồ bị thu nhỏ đến mức không đọc được nhãn, hãy **cắt bớt thành phần hoặc phân trang**, không cố giảm cỡ chữ liên tục.

## 8. Thiết kế thẻ KPI: hiểu nhanh mà không mất ngữ nghĩa

### 8.1. Cấu trúc đề xuất

Một thẻ KPI doanh thu có thể chứa:

~~~text
DOANH THU THUẦN              [THEO DÕI]
1.080 triệu VND
Mục tiêu: 1.200 triệu  |  Đạt: 90,0%
Thiếu mục tiêu: 120 triệu
So với tháng trước: +8,0%
Kỳ: 10/2026 · Đã chốt
~~~

Điều quan trọng là **thứ tự đọc**: tên chỉ số, giá trị, mốc so, tình trạng. Người dùng không cần suy ra đơn vị từ biểu đồ khác.

### 8.2. Không đặt nhiều mẫu so sánh trên một hàng không rõ nhãn

Ba quan hệ sau khác nhau:

- **So với mục tiêu:** (actual − target) / target = −10%.
- **So với kỳ trước:** (actual − prior) / prior = +8%.
- **Tỷ trọng thực tế trong tổng:** ví dụ N2 chiếm 300/1.080 ≈ 27,78%.

Nếu cùng hiển thị “−10%”, “+8%” và “27,78%” mà thiếu nhãn, người dùng dễ hiểu nhầm chúng là ba cách đánh giá mức hoàn thành.

Không sử dụng **màu xanh cho +8%** rồi bỏ nhãn **chưa đạt mục tiêu**. Một doanh nghiệp có thể đang tăng trưởng so kỳ trước **nhưng vẫn hụt kế hoạch**.

### 8.3. Định dạng nhất quán

| Quy ước | Ví dụ | Lý do |
|---|---|---|
| Có đơn vị trên thẻ | 1.080 triệu VND hoặc 1,08 tỷ VND | Tránh hiểu lầm với VND nguyên. |
| Chỉ định dấu âm/dương | −120 triệu VND | Phân biệt gap với tỷ lệ tăng trưởng. |
| Tỷ lệ có số chữ số phù hợp | 90,0%, 27,0%, 5,0% | Đủ phân biệt mà không tạo độ chính xác giả. |
| **Điểm phần trăm** cho chênh lệch hai tỷ lệ | 27% − 30% = −3 điểm phần trăm | Không nhầm chênh lệch tuyệt đối với phần trăm tương đối. |
| Xác định mốc kỳ | 10/2026, đã chốt | Phòng việc số tạm bị hiểu là số chính thức. |
| Nêu hướng tốt | “Giới hạn tối đa 3%” cho tỷ lệ hoàn | Tránh coi giá trị lớn luôn là tích cực. |

Với tiền tệ lớn, có thể rút gọn thành “triệu/tỷ VND” nhưng cần giữ cùng đơn vị trong các thẻ hoặc ghi rõ từng đơn vị và tránh phép cộng nhầm.

## 9. Tạo trạng thái đạt mục tiêu và ngưỡng cảnh báo

Một KPI cần cả **quy tắc số học** lẫn **quy tắc trạng thái**. Ngưỡng dưới đây **hoàn toàn minh họa**, không phải chuẩn ngành; ở dự án thật phải do người sở hữu KPI phê duyệt dựa trên tác động kinh doanh.

### 9.1. Chỉ số càng cao càng tốt

Với KPI doanh thu hoặc số đơn, ví dụ:

| Mức hoàn thành actual/target | Trạng thái | Ý nghĩa giao diện |
|---|---|---|
| **≥ 100%** | **Đạt mục tiêu** | Đã đáp ứng hoặc vượt kế hoạch. |
| **≥ 90% và dưới 100%** | **Cần theo dõi** | Chưa đạt; cần xem tiến độ và khoảng thiếu. |
| **Dưới 90%** | **Cần can thiệp** | Độ lệch lớn theo ngưỡng giả định, cần ưu tiên kiểm tra. |
| **Target không xác định, không hợp lệ hoặc dữ liệu chưa đủ** | **Chưa thể đánh giá** | Không tô đỏ/xanh bằng cách tự thay mẫu số thành 0. |

Đối với bộ số liệu ba cửa hàng:

| Cửa hàng | Thực tế/mục tiêu | Hoàn thành | Gap (triệu VND) | Trạng thái theo ngưỡng minh họa |
|---|---:|---:|---:|---|
| N1 | 450/480 | **93,75%** | **−30** | Cần theo dõi |
| N2 | 300/360 | **83,33%** | **−60** | Cần can thiệp |
| C1 | 330/360 | **91,67%** | **−30** | Cần theo dõi |
| Toàn doanh nghiệp | 1.080/1.200 | **90,00%** | **−120** | Cần theo dõi |

Quy tắc trên minh họa **ngưỡng được áp dụng giống nhau**, nhưng không thể coi cửa hàng nhỏ và lớn có cùng mức rủi ro chỉ từ tỷ lệ. Cần đọc thêm **gap tuyệt đối, tầm ảnh hưởng và khả năng xử lý**.

### 9.2. Chỉ số càng thấp càng tốt

Với **tỷ lệ hoàn**, giả sử doanh nghiệp phê duyệt quy tắc minh họa:

| Giá trị tỷ lệ hoàn | Trạng thái |
|---|---|
| **≤ 3%** | Trong giới hạn |
| **Trên 3% đến 4%** | Cần theo dõi |
| **Trên 4%** | Cần can thiệp |

Tỷ lệ hoàn thực tế **5%** vượt giới hạn **3%** là **+2 điểm phần trăm**, thuộc mức **cần can thiệp**. Không ghi “đạt 166,7% mục tiêu” rồi tô xanh vì phép chia 5/3 ≈ 166,7% có chiều ý nghĩa ngược.

Với **biên lợi nhuận gộp**, giả sử mức mục tiêu tối thiểu **30%**, vùng 28%–dưới 30% cần theo dõi và dưới 28% cần can thiệp. Thực tế **27%** thuộc mức cần can thiệp. Các khoảng này cần được lưu ở **metric/threshold catalog**, không gắn cứng trong từng biểu đồ mà không kiểm soát phiên bản.

### 9.3. Ngưỡng, hysteresis và cảnh báo lặp

Nếu KPI cập nhật gần thời gian thực quanh ngưỡng, một giá trị dao động 89,9%–90,1% có thể khiến thẻ nhấp nháy trạng thái. Có thể áp dụng **thời gian duy trì, ngưỡng trở về khác ngưỡng kích hoạt (hysteresis)** hoặc xác nhận nhiều kỳ trước khi phát cảnh báo, tùy quyết định kinh doanh.

**Không làm trễ cảnh báo trọng yếu tùy tiện.** Cơ chế giảm nhiễu phải được người quản trị rủi ro và chủ KPI duyệt.

## 10. Biểu đồ nào nên được ưu tiên trên trang tổng quan?

### 10.1. Ghép câu hỏi với hình thức hiển thị

| Câu hỏi | Loại biểu đồ/hiển thị thường phù hợp | Không nên dùng khi |
|---|---|---|
| Actual đang cách target bao xa? | **Thanh ngang actual/target**, bullet chart hoặc scorecard có gap. | Dùng gauge lớn chiếm nhiều diện tích cho mỗi cửa hàng. |
| Kết quả biến động theo thời gian thế nào? | **Line chart** hoặc cột theo ngày/tuần/tháng; thêm đường mục tiêu so sánh. | Kỳ chưa chốt bị nối vào đường dữ liệu đầy đủ mà không phân biệt. |
| Cửa hàng nào cần chú ý? | **Thanh ngang xếp theo gap** hoặc bảng có status. | Chỉ xếp theo doanh thu tuyệt đối, bỏ qua target quy mô khác nhau. |
| Khoảng thiếu đến từ đâu? | Bảng phân rã, thanh âm/dương, waterfall khi phù hợp. | Dùng waterfall cho các thành phần **không cộng được**. |
| Sản phẩm/kênh đóng góp bao nhiêu? | Bar chart có cùng đơn vị, đôi khi stacked bar. | Có quá nhiều nhóm nhỏ khiến nhãn không đọc được. |
| Tỷ lệ chuyển đổi theo các bước? | Bảng tỷ lệ/biểu đồ funnel với mẫu số từng bước rõ. | Các bước không thuộc cùng một luồng/cùng cohort. |
| Chỉ số nào vượt ngưỡng? | Bảng ngoại lệ, heatmap có chú giải chữ và mức độ. | Chỉ dùng màu mà không có giá trị, nhãn và phạm vi. |

**Không có loại biểu đồ nào tự động bảo đảm đúng nghĩa.** Việc chọn biểu đồ phải đi cùng xác định mẫu số, đơn vị, kỳ và thứ tự ưu tiên.

### 10.2. Cẩn trọng với gauge và biểu đồ tròn

Gauge dễ gây ấn tượng nhưng chiếm nhiều diện tích cho một phép so. Nếu có 30 cửa hàng, thanh ngang hoặc bảng chênh lệch thường dễ rà soát hơn 30 gauge.

Biểu đồ tròn có thể dùng khi có **ít nhóm, tổng bằng 100% và cùng một tổng thể**, nhưng khó so phần chênh nhỏ và không tốt cho so target qua nhiều kỳ. Không dùng biểu đồ tròn để thể hiện ba KPI có **mẫu số khác nhau**.

### 10.3. Trục và baseline

- **Bar chart** diễn tả độ dài nên thường bắt đầu trục giá trị từ **0**; cắt trục có thể phóng đại chênh lệch.
- **Line chart** thể hiện xu hướng có thể cần miền trục hẹp hơn để thấy biến động nhỏ, nhưng phải ghi trục rõ và không tạo ấn tượng sai.
- So actual/target bằng cùng hệ trục, cùng đơn vị và cùng kỳ.
- Hạn chế biểu đồ hai trục Y vì dễ gợi liên hệ giả; chỉ dùng khi có lý do rõ và nhãn nổi bật.
- Không dùng hiệu ứng 3D, phối cảnh hoặc vùng màu che khuất độ lớn.
- Với dữ liệu âm hoặc tỷ lệ có giới hạn tự nhiên, quy tắc trục phải phản ánh chính xác miền giá trị.

## 11. Xu hướng: đừng so kỳ chưa đủ với kỳ đã chốt

Một biểu đồ theo tháng cần thể hiện rõ **kỳ đang tính**, **ngày chốt**, và **thời điểm đủ dữ liệu**.

### 11.1. Actual vs target qua thời gian

Nếu mục tiêu tháng được phân bổ thành **kế hoạch lũy kế theo ngày**, có thể vẽ hai đường **Actual MTD** và **Target-to-date**, nhưng chỉ khi kế hoạch phân bổ có nguồn và phương pháp được phê duyệt.

Ví dụ minh họa **độc lập** với bộ dữ liệu tháng 10: mục tiêu tháng 30 ngày là **900 triệu VND**, kế hoạch đều **30 triệu/ngày**; tính đến cuối ngày 15, kế hoạch lũy kế là **450 triệu**, actual MTD đã đối soát là **420 triệu**, đạt **93,33% kế hoạch đến ngày 15**.

~~~text
Mục tiêu cả tháng:           900 triệu VND
Kế hoạch đến ngày 15:        30 × 15 = 450 triệu VND
Actual đã chốt đến ngày 15:  420 triệu VND
Mức đạt kế hoạch đến ngày 15 = 420/450 = 93,33%
~~~

**Không** lấy 420/900 = 46,67% rồi tự kết luận tháng không thể đạt. Cũng **không** giả định doanh thu phân bố đều nếu nhu cầu tập trung vào cuối tuần, ngày lương hoặc dịp khuyến mại. Phân bổ theo ngày phải dựa trên kế hoạch kinh doanh, không tự chia 1/30 cho mọi tình huống.

### 11.2. Diễn giải sự khác nhau của ba đường

- **Actual MTD:** tổng đã phát sinh và đủ điều kiện đến một mốc.
- **Target-to-date:** kế hoạch lũy kế đến cùng mốc, đã duyệt.
- **Forecast:** dự phóng kết quả cuối kỳ theo mô hình, **khác với actual**.

Nếu có forecast, phải gắn nhãn, ngày chạy, giả định và độ bất định; không kéo liền đường dự báo bằng cùng kiểu nét với dữ liệu đã chốt mà không phân biệt.

### 11.3. Cách xử lý kỳ trống hoặc chưa chốt

- **Không có giao dịch đã xác minh:** 0 có thể là đúng.
- **Nguồn chưa gửi:** để trống/cảnh báo, không điền 0.
- **Kỳ chưa đủ:** nếu hiển thị đường actual tạm, đánh dấu phần tạm riêng.
- **Refresh lỗi:** dùng bản cuối đã kiểm tra với nhãn **STALE**, không để người dùng tưởng số hiện tại.
- **Không có target:** hiển thị “chưa thiết lập mục tiêu”, không tạo đường target 0.

Một đồ thị tăng trưởng **cả tháng** không nên so tháng mới có nửa tháng dữ liệu với tháng trước đầy đủ mà không điều chỉnh phạm vi và cách diễn giải.

## 12. Phân rã khoảng cách và tìm điểm ưu tiên

### 12.1. Phân rã khoảng thiếu 120 triệu VND

Bảng tổng hợp của ba cửa hàng:

| Cửa hàng | Gap actual − target (triệu VND) | Phần thiếu tương ứng | Tỷ trọng trong tổng mức thiếu |
|---|---:|---:|---:|
| N1 | 450 − 480 = **−30** | 30 | **25%** |
| N2 | 300 − 360 = **−60** | 60 | **50%** |
| C1 | 330 − 360 = **−30** | 30 | **25%** |
| **Tổng** | **−120** | **120** | **100%** |

Tất cả ba cửa hàng đều thiếu mục tiêu, nên tổng các phần thiếu tuyệt đối **30 + 60 + 30 = 120** đúng bằng thiếu hụt toàn doanh nghiệp. Nếu có cửa hàng vượt mục tiêu, **tổng phần thiếu dương của các cửa hàng không còn bằng gap thuần toàn công ty**; phải thể hiện cả phần vượt và phần thiếu.

**Cách trình bày:** sắp theo **mức thiếu tuyệt đối giảm dần**, đưa N2 lên trước, rồi cho phép xem mức hoàn thành và diễn biến N2. Không chỉ sắp cửa hàng theo doanh thu thực tế, bởi cửa hàng có doanh thu cao vẫn có thể hụt mục tiêu đáng kể.

### 12.2. Phân rã “doanh thu tăng nhưng lợi nhuận thấp”

Giả sử biên lợi nhuận gộp **27%** được tính trên giá trị thuần thực tế **1.080 triệu VND**, và mục tiêu biên gộp **30%** áp dụng cho doanh thu mục tiêu **1.200 triệu VND**. Đây là giả định bổ sung để minh họa phép phân rã **lợi nhuận gộp kế hoạch vs thực tế**, không phải công thức bắt buộc của mọi doanh nghiệp.

~~~text
Lợi nhuận gộp mục tiêu
  = 1.200 × 30% = 360,0 triệu VND

Lợi nhuận gộp thực tế
  = 1.080 × 27% = 291,6 triệu VND

Gap lợi nhuận gộp
  = 291,6 − 360,0 = −68,4 triệu VND

Cầu nối đại số (lấy biên mục tiêu làm tham chiếu):
  Ảnh hưởng mức doanh thu = (1.080 − 1.200) × 30% = −36,0 triệu
  Ảnh hưởng chênh biên    = 1.080 × (27% − 30%)  = −32,4 triệu
  Tổng                                             −68,4 triệu
~~~

Cầu nối này đúng về số học nhờ **cách chọn điểm tham chiếu**. Nó không chứng minh nguyên nhân của việc hụt lợi nhuận là “do cửa hàng nào, sản phẩm nào, khuyến mại nào” nếu không có phân tích bổ sung. Dashboard nên ghi **“phân rã chênh lệch theo giả định”**, không dùng phép tính làm bằng chứng nhân quả.

### 12.3. Gắn ngoại lệ với hành động có thể kiểm chứng

| Ngoại lệ | Bằng chứng quan sát | Câu hỏi cần điều tra tiếp | Chủ phối hợp gợi ý |
|---|---|---|---|
| N2 hụt mục tiêu | −60 triệu, hoàn thành 83,33%. | Hụt số đơn, giá trị đơn, tồn kho, lượt khách hay cơ cấu mặt hàng? | Trưởng vùng + quản lý N2. |
| Biên gộp dưới mục tiêu | 27% so với 30%, −3 điểm %. | Mức giảm giá, giá vốn, mix sản phẩm thay đổi hay sai định nghĩa? | Tài chính/định giá + BI. |
| Tỷ lệ hoàn cao | 5% so với giới hạn 3%, +2 điểm %. | Nguyên nhân hàng lỗi, giao sai, chọn cohort hoặc thời điểm hoàn? | Vận hành/chăm sóc khách hàng. |
| Số đơn chưa đạt | 900/1.000, thiếu 100 đơn. | Traffic, tỷ lệ chuyển đổi, năng lực phục vụ và tính đúng nguồn? | Bán hàng/marketing + BI. |

**Không viết nguyên nhân khi chưa có bằng chứng.** Cụm “cần kiểm tra tồn kho” khác với “tồn kho là nguyên nhân”.

## 13. Thiết kế vùng cảnh báo và thứ tự ưu tiên

Không phải mọi chỉ số đỏ đều có cùng mức nghiêm trọng. Một vùng cảnh báo tốt thường gồm:

- **Tên đối tượng/KPI** có vấn đề.
- **Mức độ lệch** có đơn vị và hướng tốt/xấu.
- **Mốc thời gian, phạm vi** và tình trạng chốt.
- **Mức ưu tiên**, gắn với ngưỡng đã phê duyệt và tác động quyết định.
- **Người phụ trách** hoặc nhóm xử lý.
- **Hành động được phép**, ví dụ mở báo cáo chi tiết, xác minh dữ liệu, lập việc cần làm.
- **Trạng thái xử lý**, nếu có quy trình nhận việc; không hứa tự động tạo ticket nếu nền tảng chưa tích hợp.

### 13.1. Thứ tự ưu tiên minh họa

Có thể dùng quy tắc đa yếu tố, không chỉ dựa trên màu:

| Yếu tố | Câu hỏi |
|---|---|
| Độ lệch so ngưỡng | Lệch bao nhiêu, theo đơn vị hay điểm phần trăm? |
| Quy mô tác động | Khoảng thiếu tuyệt đối hoặc số người/đơn bị ảnh hưởng? |
| Khả năng hành động | Có người chịu trách nhiệm và hành động khả thi trong kỳ không? |
| Độ tin cậy | Dữ liệu đã chốt/đủ hay mới là tín hiệu tạm? |
| Tính cấp bách | Có vượt hạn quyết định hoặc thời gian khôi phục không? |

Chỉ nên gắn nhãn **“khẩn cấp”** khi tổ chức đã định nghĩa và người có thẩm quyền chấp thuận. Một sai lệch số liệu do **pipeline lỗi** phải được đánh dấu là **vấn đề chất lượng dữ liệu**, không đưa thẳng vào danh sách cửa hàng kinh doanh kém.

### 13.2. Giảm nhiễu cảnh báo

Nếu mỗi thẻ, biểu đồ và bảng đều tô đỏ cho cùng một sự việc, người dùng phải đọc một cảnh báo ba lần. Nên có **một vùng tổng hợp ngoại lệ ưu tiên** và dùng màu/trạng thái ở các vị trí khác như tín hiệu điều hướng. Đối với cập nhật thường xuyên, áp dụng quy tắc chống cảnh báo lặp được duyệt.

## 14. Tương tác: tổng quan vẫn phải giữ được ngữ cảnh

### 14.1. Bộ lọc nên đặt ở đâu?

Vị trí bộ lọc phổ biến là gần đầu trang, sau tiêu đề và trạng thái dữ liệu:

- **Kỳ báo cáo** (tháng/quý/năm hoặc ngày).
- **Vùng, cửa hàng** trong phạm vi người dùng được phép.
- **Kênh bán/sản phẩm**, nếu cần cho quyết định của trang.
- **Nút đặt lại** để trở về mặc định tổ chức.
- **Tóm tắt bộ lọc đang áp dụng** để biết số liệu hiện là của tập nào.

Không cho quá nhiều bộ lọc ngay trang đầu khiến người dùng không biết trạng thái chuẩn. Những bộ lọc kỹ thuật hoặc ít dùng có thể đặt trong vùng nâng cao hay trang chi tiết.

### 14.2. Hành vi click phải được định nghĩa

Ví dụ:

| Hành động | Kết quả mong đợi |
|---|---|
| Bấm thanh N2 trong biểu đồ cửa hàng | KPI/xu hướng trên trang chuyển sang phạm vi N2 **và hiển thị nhãn phạm vi**; hoặc mở drill-down nếu thiết kế chọn như vậy. |
| Chọn tháng 09 | Actual, target, so kỳ trước và tình trạng phải tính lại theo **cùng tháng 09**, không giữ target tháng 10. |
| Nhấn Reset | Trở về tháng hoàn chỉnh gần nhất và phạm vi quyền mặc định; không mở rộng quyền truy cập. |
| Chọn cửa hàng không có kết quả phù hợp | Giữ bộ lọc, hiển thị lý do trống phù hợp thay vì tự chuyển đối tượng. |
| Xuất PDF/Excel | Kèm kỳ, scope, units, as-of, trạng thái chốt và phiên bản KPI. |
| Mở bookmark cá nhân | Kiểm tra lại quyền truy cập hiện tại; không dùng cache để vượt quyền đã thu hồi. |

**Drill-down** (đi sâu theo cấp) khác **drill-through** (chuyển sang một trang khác với ngữ cảnh). Cần quy định rõ click sẽ làm gì, có lưu bộ lọc hay không, và cách quay lại tổng quan.

### 14.3. Tránh ngữ cảnh mơ hồ khi cross-filter

Nếu người dùng bấm vào N2 và một KPI doanh thu đổi từ **1.080** thành **300**, tiêu đề KPI nên chuyển sang **“Doanh thu thuần — N2”** hoặc ít nhất có chip “N2”. Nếu một visual không chịu bộ lọc do thiết kế, cần chú thích **“Toàn doanh nghiệp”**.

Với dữ liệu bảo mật, bộ lọc giao diện không phải hàng rào quyền; phải thực thi phân quyền tại tầng dữ liệu/semantic model thích hợp.

## 15. Bố cục cho laptop, màn hình lớn và thiết bị di động

### 15.1. Không thu nhỏ vô điều kiện

Một wireframe desktop gồm bốn thẻ cùng hàng có thể rất dễ đọc trên màn hình rộng, nhưng khó đọc trên điện thoại. Thiết kế đáp ứng nên **đổi thứ tự và số cột**, không chỉ giảm mọi thứ xuống 50%.

| Kích thước sử dụng | Ưu tiên đề xuất |
|---|---|
| Desktop rộng | Header + 3–4 KPI một hàng; xu hướng và ngoại lệ hai cột; phân rã + bảng. |
| Laptop hẹp | KPI chia 2 cột; xu hướng chiếm toàn hàng; phân rã và cảnh báo đặt tuần tự. |
| Điện thoại | Một cột: tên/kỳ/trạng thái → KPI chủ đạo → cảnh báo ưu tiên → xu hướng → liên kết chi tiết. |
| Bản in/PDF | Bố cục cố định có tiêu đề, kỳ, nguồn, chốt và nội dung tĩnh không cần hover. |

Đây là **gợi ý bố trí**, không phải breakpoint pixel chung cho mọi công cụ. Các nền tảng BI có cơ chế hỗ trợ mobile layout, responsive container hoặc layout cố định khác nhau; phải kiểm tra trên kích thước thiết bị thật.

### 15.2. Ưu tiên nội dung trên màn hình nhỏ

Trên điện thoại, một trang tổng quan theo dõi mục tiêu có thể ưu tiên:

1. **Kỳ và trạng thái dữ liệu**.
2. **Doanh thu so mục tiêu và gap**, kèm cảnh báo.
3. **Hai ngoại lệ cần can thiệp nhất**.
4. **Một biểu đồ xu hướng có thể đọc rõ**.
5. **Nút mở phân tích cửa hàng**.

Bảng 20 cột không nên ép vào chiều ngang điện thoại. Thay bằng danh sách thẻ ngắn hoặc điều hướng tới trang chi tiết; không lược bỏ **đơn vị, trạng thái chưa chốt hoặc phạm vi quyền** để lấy chỗ.

## 16. Màu, nhãn, khả năng tiếp cận và thứ bậc thị giác

### 16.1. Thiết kế hệ thống tín hiệu

Màu nên có **ý nghĩa nhất quán**:

- **Trung tính:** số liệu hoặc trạng thái bình thường không cần nhấn mạnh.
- **Đạt:** kết quả đạt mục tiêu hoặc trong giới hạn.
- **Theo dõi:** chưa đạt nhưng chưa vượt ngưỡng can thiệp.
- **Cần can thiệp:** vượt ngưỡng rủi ro hoặc có ngoại lệ quan trọng.
- **Thiếu dữ liệu/lỗi:** trạng thái chất lượng nguồn, không nhất thiết là hiệu suất kinh doanh xấu.

**Đừng chỉ dùng màu.** Mỗi tình trạng cần có **nhãn chữ, con số và hướng so sánh** vì nhiều người khó phân biệt màu, màn hình có độ tương phản khác nhau và báo cáo thường được in đơn sắc.

### 16.2. Trực quan nhất quán

- Nhãn KPI **ngắn, rõ, theo một hệ thuật ngữ**.
- Kích cỡ chữ tạo thứ bậc: tên trang → số chính → nhãn phụ → chú thích, không phóng to mọi thứ.
- Căn phải các số trong bảng và căn theo dấu thập phân khi cần so chi tiết.
- Mỗi visual có tiêu đề dạng câu hỏi/ý nghĩa, ví dụ **“Cửa hàng nào thiếu mục tiêu nhiều nhất?”**, không chỉ “Bar Chart 2”.
- Tránh nhồi quá nhiều màu và đường lưới; giữ khoảng trắng giúp quét nhóm thông tin.
- Không dùng biểu tượng tăng/giảm mà thiếu **hướng tốt** của metric: tỷ lệ hoàn **tăng** không phải tín hiệu tích cực.

### 16.3. Khả năng tiếp cận

Đảm bảo biểu đồ có bản tóm tắt văn bản/bảng khi cần, điều khiển được bằng bàn phím khi nền tảng hỗ trợ, tooltip không phải nơi duy nhất chứa thông tin quan trọng, nhãn bộ lọc rõ và độ tương phản phù hợp với chuẩn truy cập nội bộ. Một báo cáo dễ đọc với người dùng hạn chế thị giác cũng thường dễ hiểu hơn với người đang xem nhanh trong cuộc họp.

## 17. Độ tin cậy dữ liệu là một phần của bố cục

Một dashboard theo dõi mục tiêu có thể gây hậu quả nếu **báo lỗi nguồn thành KPI đỏ**. Vì thế trang cần công bố:

- **Kỳ nghiệp vụ và tình trạng chốt**: đã chốt, tạm thời, đang chờ, chưa đủ.
- **Mốc dữ liệu nguồn (as-of)** và thời gian phiên bản được kiểm tra.
- **Thời điểm refresh báo cáo**, khác với mốc sự kiện nguồn.
- **Phạm vi đầy đủ**: 3/3 cửa hàng, 2/3 cửa hàng hoặc số phân vùng đạt.
- **Phiên bản định nghĩa KPI/target** nếu có thay đổi đáng kể.
- **Trạng thái truy vấn/extract**: thành công, đang tải, lỗi hoặc chỉ có bản đã kiểm tra cuối cùng.

### 17.1. Ví dụ số liệu chưa đầy đủ

Giả sử kỳ kế tiếp chỉ nhận dữ liệu từ **N1 và C1**, còn N2 chưa gửi. Khi đó, không lấy:

~~~text
Doanh thu đã nhận của N1 và C1
-------------------------------- × 100%
    Mục tiêu cả 3 cửa hàng
~~~

để đặt nhãn **“% đạt mục tiêu toàn doanh nghiệp”** như số cuối kỳ. Chỉ có thể hiển thị **“Tiến độ tạm trên phần dữ liệu đã nhận”** với coverage và kỳ rõ ràng, hoặc **ẩn KPI chính thức** cho đến khi đủ điều kiện công bố.

### 17.2. Ma trận trạng thái giao diện

| Trạng thái | Hành vi phù hợp |
|---|---|
| **COMPLETE** | Hiện KPI, target, gap, status và so sánh trên cùng tập đã chốt. |
| **ZERO_CONFIRMED** | Hiện 0 với bằng chứng kỳ/phạm vi đầy đủ; không coi là thiếu dữ liệu. |
| **PARTIAL** | Gắn nhãn tạm, chỉ rõ coverage; hạn chế xếp hạng chính thức. |
| **NOT_YET_RECEIVED** | Hiện đang chờ nguồn, không tự điền 0. |
| **N/A / mẫu số bằng 0** | Không tính tỷ lệ; giải thích vì sao không áp dụng. |
| **STALE** | Nếu được phép giữ số cũ, ghi rõ kỳ/version cuối và tình trạng trễ. |
| **QUERY_ERROR** | Hiện lỗi tải; không biến thành biểu đồ “không có giao dịch”. |
| **ACCESS_DENIED** | Không lộ số liệu ngoài quyền, kể cả qua link hoặc export. |

Nhóm BI cần tách **trạng thái chất lượng dữ liệu** với **trạng thái kinh doanh**. Một thẻ doanh thu không xuất hiện vì lỗi ETL không được tô đỏ như cửa hàng mất doanh số.

## 18. Triển khai nhất quán trên Excel, Power BI, Tableau và Looker

### 18.1. Excel và bảng tính

- Dùng bảng dữ liệu chuẩn hóa và bảng target cùng độ hạt thích hợp; tránh gõ mục tiêu thủ công vào từng thẻ.
- Với PivotTable hoặc Data Model, tính gap và attainment từ **số đo được đối soát**, không cộng hoặc bình quân các tỷ lệ cửa hàng.
- Có thể tạo một trang **Overview** với KPI, thanh so target và danh sách ngoại lệ; trang dữ liệu chi tiết lưu riêng.
- Cố định header, định dạng số nhất quán, sử dụng các ô tham số kỳ/vùng được ghi nhãn.
- Khi xuất hoặc gửi file, thêm **kỳ chốt, đơn vị, phiên bản dữ liệu và thời gian cập nhật**. Một file Excel lưu lâu ngày không tự là số mới nhất.

### 18.2. Power BI

- Xây semantic measures cho actual, target, gap, attainment; dùng bảng chiều thời gian/cửa hàng nhất quán.
- Chọn card/KPI visual, bar chart, line chart và matrix phù hợp. Cân nhắc **tooltip, drill-through, bookmark, reset và mobile layout**.
- Kiểm tra RLS theo vai trò, tương tác giữa visual và ngữ cảnh filter cho từng measure.
- Dùng định dạng có điều kiện dựa trên **ngưỡng đã phê duyệt**, không lạm dụng màu dựa vào việc tăng/giảm.
- Với Import và DirectQuery, cần xác nhận **thời gian làm mới, hiệu năng và trạng thái lỗi** theo cách vận hành thực tế.

### 18.3. Tableau

- Dùng dashboard container/bố cục phù hợp, tạo calculated fields hoặc nguồn metric được quản trị.
- Kiểm tra **actions** (filter/highlight/URL), layout trên các thiết bị và hành vi khi người dùng đổi vùng.
- Phân biệt scope tổng hợp, LOD expressions và các bộ lọc: một tỷ lệ của vùng có thể đổi ý nghĩa nếu người dùng chọn một cửa hàng.
- Thiết kế tooltip có thông tin bổ trợ, nhưng không ẩn **kỳ, trạng thái tạm hoặc đơn vị** chỉ trong tooltip.

### 18.4. Looker

- Định nghĩa measures trong LookML hoặc semantic layer phù hợp, dùng Explores/dashboard có quyền và join đúng grain.
- Kiểm tra tác động của bộ lọc dashboard tới từng tile; xác định tile nào dùng cùng phạm vi và nguồn.
- Đối soát derived tables, lịch cập nhật, cache và quyền chia sẻ/xuất.
- Tránh để công thức KPI quan trọng chỉ sống trong một table calculation của một tile nếu nhiều báo cáo cần cùng định nghĩa.

**Công cụ quyết định cách thao tác, không quyết định ý nghĩa mục tiêu.** Target, grain, dữ liệu đủ kỳ và quy tắc cảnh báo phải được chốt độc lập với sản phẩm hiển thị.

## 19. Quy trình thiết kế từ bản yêu cầu tới dashboard có thể nghiệm thu

### Bước 1 — Phỏng vấn quyết định cần hỗ trợ

Hỏi người xem **sẽ hành động khác đi như thế nào** sau khi nhìn trang. Thu thập mốc ra quyết định, phạm vi dữ liệu, ba câu hỏi quan trọng nhất, ngoại lệ có thể can thiệp và loại cảnh báo hữu ích.

### Bước 2 — Chuẩn hóa các metric và mục tiêu

Ghi metric ID, actual, target, đơn vị, hướng tốt, cửa sổ thời gian, mốc chốt, chủ sở hữu và phép so sánh. Kiểm tra target theo **đúng kỳ/cửa hàng/nhóm** và không bị join nhân dòng.

### Bước 3 — Viết một câu thông điệp chính

Chẳng hạn: “Doanh thu +8% so tháng trước nhưng thiếu mục tiêu 120 triệu, N2 góp 50% khoảng thiếu”. Nếu dữ liệu chưa cho phép trả lời, đánh dấu **chưa có bằng chứng**, không điền câu suy đoán.

### Bước 4 — Vẽ wireframe trước khi làm đẹp

Đặt **ngữ cảnh → KPI → xu hướng → phân rã → hành động**. Với mỗi vùng, ghi câu hỏi nó trả lời, số liệu nào dùng và tương tác nào được phép.

### Bước 5 — Dùng dữ liệu mẫu có đáp án kiểm thử

Kiểm tra cả giá trị chính, kỳ trước, mục tiêu, gap, tỷ lệ, nhóm thấp nhất, trạng thái cảnh báo và trường hợp dữ liệu thiếu. Không chỉ chụp màn hình để đánh giá thiết kế.

### Bước 6 — Thử với người dùng thực tế

Cho người dùng thực hiện các tác vụ ngắn: **“Trong 10 giây, hãy nói KPI nào lệch mục tiêu lớn nhất và bạn sẽ mở mục nào để kiểm tra”**. Quan sát xem họ nhìn đúng kỳ, hiểu đơn vị, thấy cảnh báo dữ liệu và không nhầm màu/biểu đồ hay không.

### Bước 7 — Nghiệm thu và công bố

Chốt định nghĩa KPI, phân quyền, trạng thái nguồn, hành vi bộ lọc, bản export, màn hình nhỏ và hiệu năng. Lưu bản phát hành, người phê duyệt và kế hoạch hỗ trợ sau triển khai.

### Bước 8 — Theo dõi hiệu quả sử dụng

Sau phát hành, xem tỷ lệ người dùng tìm được ngoại lệ quan trọng, số lần hỏi lại định nghĩa, lỗi refresh, thời gian tải, phản hồi về nhầm mục tiêu và mức sử dụng trang chi tiết. Một dashboard ít được dùng không nên được đánh giá thành công chỉ vì có nhiều biểu đồ.

## 20. Kiểm thử bằng số liệu và hành vi

### 20.1. Ma trận kiểm thử minh họa

| ID | Kiểm thử | Kết quả kỳ vọng |
|---|---|---|
| T01 | Mở trang với tháng 10 đã chốt | Hiện **1.080 triệu**, target **1.200**, đạt **90%**, thiếu **120 triệu**. |
| T02 | Xem tăng trưởng so tháng 09 | **+8%**, không thay thành “đạt +8% kế hoạch”. |
| T03 | Xem số đơn và AOV | **900 đơn**, AOV **1,20 triệu VND/đơn**; số đơn đạt **90%** kế hoạch. |
| T04 | Xem biên gộp và tỷ lệ hoàn | **27% vs 30% (−3 điểm %)**; **5% vs 3% (+2 điểm %)**, trạng thái phù hợp hướng tốt. |
| T05 | Xem theo N2 | Actual **300**, target **360**, gap **−60**, đạt **83,33%**. |
| T06 | Xem phần đóng góp khoảng thiếu | N2 **50%**, N1 **25%**, C1 **25%**; tổng gap **−120**. |
| T07 | Chọn một cửa hàng khác | Các thẻ, xu hướng và bảng phụ thuộc được lọc **đúng phạm vi**; đơn vị/nhãn cập nhật. |
| T08 | Chọn kỳ không có target được duyệt | Hiện **chưa thể đánh giá mục tiêu**, không dùng target 0 để chia. |
| T09 | Chọn kỳ chưa đủ dữ liệu | Hiện PARTIAL/coverage; không tự hiển thị số tạm như kết quả chốt. |
| T10 | Bộ lọc tạo tập rỗng | Có thông điệp và hành động đặt lại; không tự đổi kỳ âm thầm. |
| T11 | Tài khoản chỉ được xem vùng Bắc | Không xem vùng Trung qua filter, bookmark, URL hoặc export. |
| T12 | Refresh/query thất bại | Hiện lỗi hoặc bản cuối có nhãn cũ; không hiển thị 0 giả. |
| T13 | Xuất PDF/Excel | Có scope, kỳ, đơn vị, as-of, trạng thái dữ liệu, phiên bản. |
| T14 | Mở trên điện thoại | KPI và cảnh báo đọc được; biểu đồ/bảng không bị chồng hoặc che nội dung. |
| T15 | Kiểm tra tương phản/bàn phím | Không chỉ dùng màu; nhãn, bộ lọc và hành động rõ ràng. |
| T16 | Dữ liệu bị join trùng hoặc thiếu cửa hàng | Kiểm tra số khóa, số dòng, tổng tiền và coverage **chặn công bố**. |

### 20.2. Acceptance criteria có thể quan sát

Một bản nghiệm thu nên yêu cầu ít nhất:

1. **Số liệu đúng:** tất cả KPI trọng yếu khớp bộ đối soát độc lập trên kỳ đã chốt.
2. **Mục tiêu đúng:** mọi phép so dùng target cùng kỳ, cùng phạm vi, cùng đơn vị.
3. **Tình trạng dễ hiểu:** có actual, gap và nhãn đạt/theo dõi/cần can thiệp theo ngưỡng được duyệt.
4. **Người dùng tìm được ưu tiên:** trong tác vụ thử nghiệm, có thể xác định N2 là cửa hàng hụt mục tiêu nhiều nhất và biết đường mở chi tiết.
5. **Giới hạn dữ liệu rõ:** phân biệt số tạm/đã chốt, zero/thiếu nguồn, lỗi truy vấn/không có giao dịch.
6. **Không vượt quyền:** mọi con đường lọc, export và bookmark tuân thủ phân quyền.
7. **Tải trang đáp ứng yêu cầu sử dụng:** giới hạn thời gian cần được xác định, đo trên dữ liệu và thiết bị thực tế, thay vì tự tuyên bố một con số chung.

## 21. Sai lầm thường gặp khi bố trí dashboard mục tiêu

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ đặt số actual thật lớn | Không biết đạt hay hụt mục tiêu. | Gắn target, gap, attainment và kỳ. |
| Chỉ dùng so kỳ trước | Tăng trưởng có thể tốt nhưng vẫn hụt kế hoạch. | Hiển thị đồng thời so mục tiêu và so kỳ trước, nhãn rõ. |
| Mọi thẻ đều màu xanh/đỏ theo dấu thay đổi | Tỷ lệ hoàn tăng bị tô xanh; ngưỡng không rõ. | Có hướng tốt và threshold riêng cho từng KPI. |
| Dùng % hoàn thành cho metric “càng thấp càng tốt” | Kết quả 5/3 bị hiểu thành vượt mục tiêu tốt. | Dùng actual, max allowed và chênh điểm phần trăm. |
| Tạo quá nhiều KPI cùng kích thước | Người dùng không tìm thấy điều quan trọng. | Ưu tiên vài KPI gắn quyết định, progressive disclosure. |
| Dùng gauge lớn cho hàng chục đối tượng | Lãng phí không gian, khó xếp thứ tự. | Dùng thanh ngang/bảng theo gap. |
| Chỉ xếp cửa hàng theo doanh thu | Bỏ qua khác biệt quy mô mục tiêu. | Xem cả mức hoàn thành, gap tuyệt đối và tác động. |
| Cộng các tỷ lệ/AOV cửa hàng | Số tổng bị sai vì khác mẫu số. | Tính tỷ lệ từ tổng tử số và mẫu số. |
| Join target ở sai grain | Target bị lặp theo dòng sản phẩm/đơn. | Chuẩn hóa target về grain và quan hệ đúng. |
| Vẽ số tạm như số chốt | Cảnh báo giả hoặc quyết định sai. | Gắn as-of, coverage, trạng thái chốt, hạn chế so KPI. |
| Ẩn mọi thông tin bộ lọc | Người xem tưởng đang nhìn toàn công ty. | Hiện scope và các chip lọc quan trọng. |
| Dashboard đẹp trên desktop nhưng hỏng trên mobile | Người dùng không thao tác được. | Kiểm thử layout/đọc hiểu trên thiết bị đích. |
| Chỉ dùng màu, không dùng nhãn | Khó tiếp cận và khó hiểu khi in. | Có text status, giá trị, ngưỡng và chiều tốt. |
| Đưa “nguyên nhân” khi chỉ có phân rã số học | Đánh đồng liên hệ/phân bổ với nhân quả. | Gọi là nơi cần điều tra; xác minh bằng dữ liệu bổ sung. |
| Không có người sở hữu ngoại lệ | Biết KPI đỏ nhưng không ai xử lý. | Gắn trách nhiệm và đường dẫn hành động. |

## 22. Bài tập vận dụng độc lập: dashboard quản lý hai chi nhánh

**Tình huống mới, không cộng dồn với ví dụ ba cửa hàng ở trên.** Một chuỗi cửa hàng có hai chi nhánh **A1** và **B1**, đang đánh giá **quý II/2026 đã chốt**. Doanh thu dùng **triệu VND**, các số cùng định nghĩa và cùng kỳ. Tổng số đơn thực tế của cả hai chi nhánh là **700**.

| Chi nhánh | Doanh thu quý trước | Mục tiêu quý II | Thực tế quý II | Số đơn thực tế |
|---|---:|---:|---:|---:|
| A1 | 300 | 360 | 330 | 400 |
| B1 | 260 | 300 | 270 | 300 |
| **Tổng** | **560** | **660** | **600** | **700** |

Thông tin chất lượng/kinh doanh bổ sung:

- Biên lợi nhuận gộp thực tế **28%**, ngưỡng tối thiểu được duyệt **30%**.
- Có **28 đơn hoàn** thuộc cohort **700 đơn** đủ điều kiện trong cùng khoảng quan sát; giới hạn tỷ lệ hoàn tối đa **3%**.
- Kỳ quý II **COMPLETE**, đã kiểm tra đủ **2/2 chi nhánh**.
- Người quản lý A1 chỉ được xem A1; người điều hành có quyền xem cả A1 và B1.
- Theo chính sách giả định cho bài tập, doanh thu đạt **≥100%** là đạt; từ **90% tới dưới 100%** là cần theo dõi; **dưới 90%** là cần can thiệp.
- Một kỳ quý III mới bắt đầu có dữ liệu từ A1 nhưng B1 chưa gửi: đó là **PARTIAL**, không phải zero của B1.

### Yêu cầu

1. Tính doanh thu thực tế toàn doanh nghiệp, mức hoàn thành target, gap và tăng trưởng so quý trước.
2. Tính AOV toàn quý; giải thích vì sao **không nên lấy trung bình AOV hai chi nhánh** nếu số đơn khác nhau.
3. Tính tỷ lệ hoàn, chênh lệch với giới hạn và chênh lệch biên gộp với mục tiêu bằng **điểm phần trăm**.
4. Tính gap của A1 và B1, tỷ trọng **phần thiếu** của mỗi chi nhánh. Theo ngưỡng bài tập, từng chi nhánh thuộc trạng thái nào?
5. Phác thảo **một bố cục 4 vùng**, nêu KPI nào đặt đầu trang, biểu đồ nào ở giữa và ngoại lệ nào dẫn đến hành động.
6. Nếu người quản lý A1 chọn “Tất cả chi nhánh”, dashboard nên hiển thị phạm vi nào?
7. Nêu cách xử lý khi mở quý III còn PARTIAL. Có nên hiển thị số thiếu B1 là 0 hoặc xếp B1 cuối bảng KPI không?
8. Đề xuất tối thiểu **năm ca kiểm thử** để nghiệm thu dashboard.

### Gợi ý tự đối chiếu

**Câu 1.**

~~~text
Actual = 330 + 270 = 600 triệu VND
Target = 360 + 300 = 660 triệu VND
Gap    = 600 - 660 = -60 triệu VND
Đạt    = 600/660 ≈ 90,91%

Quý trước = 300 + 260 = 560 triệu VND
Tăng trưởng = (600 - 560)/560 ≈ +7,14%
~~~

Doanh thu tăng so quý trước **nhưng chưa đạt mục tiêu**.

**Câu 2.** AOV toàn quý = **600 triệu / 700 đơn ≈ 0,85714 triệu VND/đơn**, tức khoảng **857.142,86 VND/đơn**. A1 có AOV 330/400 = **0,825 triệu**, B1 có 270/300 = **0,9 triệu**. Trung bình không trọng số là **0,8625 triệu**, khác AOV toàn quý vì mẫu số hai chi nhánh không bằng nhau.

**Câu 3.** Tỷ lệ hoàn = 28/700 = **4%**, cao hơn giới hạn 3% là **+1 điểm phần trăm**. Biên gộp thực tế 28% thấp hơn mục tiêu tối thiểu 30% là **−2 điểm phần trăm**.

**Câu 4.** A1: gap = 330−360 = **−30 triệu**, đạt **91,67%**, trạng thái **cần theo dõi**. B1: gap = 270−300 = **−30 triệu**, đạt **90,00%**, trạng thái **cần theo dõi**. Vì tổng thiếu **60 triệu**, mỗi chi nhánh chiếm **50% phần thiếu**. Trong tình huống này không có chi nhánh dưới 90%, nên không gán “cần can thiệp” theo quy tắc riêng của doanh thu, dù các KPI chất lượng khác vẫn cần xử lý.

**Câu 5.** Có thể bố trí: (1) Header kỳ/chốt/scope + thẻ doanh thu, số đơn/AOV, biên gộp, tỷ lệ hoàn; (2) xu hướng quý và target; (3) thanh gap A1/B1; (4) bảng ngoại lệ và hành động. Người phụ trách cần rà soát **biên gộp 28%** và **tỷ lệ hoàn 4%**, đồng thời kiểm tra gap doanh thu.

**Câu 6.** “Tất cả” với người quản lý A1 chỉ là **A1**, không được mở rộng sang B1. Giao diện cần nhãn phạm vi; tầng dữ liệu thực thi quyền.

**Câu 7.** Hiện **“Quý III chưa đủ dữ liệu, mới có A1”**, có thể xem dữ liệu tạm riêng nếu được phép; B1 là **NOT_YET_RECEIVED**, không phải 0. Không xếp hạng B1 như một chi nhánh có kết quả kinh doanh 0 khi nguồn chưa gửi.

**Câu 8.** Kiểm thử nên có: số tổng 600/660; tăng trưởng +7,14%; AOV đúng từ tổng; phần thiếu 30/30; trạng thái ở ngưỡng **90,00%**; tỷ lệ hoàn 4%; phân quyền A1; quý III PARTIAL; bản export giữ đơn vị/kỳ/as-of; và khả năng đọc trên điện thoại.

## 23. Checklist hoàn tất thiết kế tổng quan

- [ ] Xác định rõ người xem, quyết định, thời hạn và nhịp sử dụng dashboard.
- [ ] Mỗi KPI có **định nghĩa, grain, đơn vị, kỳ, target, hướng tốt và owner**.
- [ ] Bố cục trả lời theo thứ tự **mục tiêu → kết quả → xu hướng → phân rã → hành động**.
- [ ] Các thẻ quan trọng có actual, target, gap, trạng thái và mốc so sánh có nhãn.
- [ ] Các tỷ lệ/tổng trung bình được tính từ **tử số/mẫu số đúng phạm vi**, không cộng các tỷ lệ.
- [ ] Màu và trạng thái tôn trọng KPI càng cao/càng thấp càng tốt, ngưỡng được phê duyệt.
- [ ] Biểu đồ dùng đúng trục, đơn vị, loại so sánh và kỳ dữ liệu.
- [ ] Xác định rõ nhóm nào tạo chênh lệch và nhóm nào cần được điều tra, không tự suy diễn nguyên nhân.
- [ ] Có đường đi từ ngoại lệ đến **chi tiết và người chịu trách nhiệm**.
- [ ] Bộ lọc, reset, drill và cross-filter có hành vi được ghi thành quy tắc.
- [ ] “Tất cả” không vượt phạm vi phân quyền; URL, bookmark và bản xuất cũng được kiểm soát.
- [ ] Có nhãn **đã chốt, tạm, thiếu, lỗi, stale** và mốc dữ liệu thích hợp.
- [ ] Dashboard trên laptop/mobile/in ấn vẫn đọc rõ, không chỉ dùng màu để truyền tải tình trạng.
- [ ] Bảng target và actual không bị nhân bởi join sai độ hạt; có kiểm tra số khóa và tổng.
- [ ] Có bộ số nghiệm thu độc lập và ma trận test cho kỳ, vai trò, mục tiêu, ngưỡng, dữ liệu thiếu.
- [ ] Có nguồn, phiên bản KPI, người sở hữu, ngày áp dụng và quy trình tiếp nhận phản hồi.

**Ghi nhớ:** Dashboard tổng quan tốt giúp người dùng thấy **kết quả ở đâu so với mục tiêu**, **lệch bao nhiêu**, **khu vực nào đáng chú ý**, **dữ liệu có đáng tin không** và **bước tiếp theo là gì**. Bố cục cần ưu tiên quyết định chứ không ưu tiên trang trí; mọi màu, thẻ KPI và biểu đồ đều phải gắn với một định nghĩa chỉ số, một phạm vi dữ liệu và một hành động có thể kiểm chứng.
