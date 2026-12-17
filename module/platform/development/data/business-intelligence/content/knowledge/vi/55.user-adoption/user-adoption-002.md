# Đào tạo kiến thức dữ liệu và ý nghĩa chỉ số cho người dùng

## 1. Vì sao cần đào tạo kiến thức dữ liệu?

Một dashboard chỉ tạo ra giá trị khi người dùng hiểu số liệu đang nói gì, được tính như thế nào và có thể dùng nó để trả lời câu hỏi công việc. Nếu chỉ hướng dẫn cách mở báo cáo, chọn bộ lọc hoặc tải Excel, người dùng vẫn có thể đọc sai KPI, so sánh hai kỳ không tương đương hoặc đưa ra quyết định từ dữ liệu chưa cập nhật.

Đào tạo kiến thức dữ liệu giúp người dùng:

- Hiểu nguồn, phạm vi và thời điểm dữ liệu mà báo cáo phản ánh.
- Phân biệt chỉ số, chiều phân tích, bộ lọc và mức chi tiết của dữ liệu.
- Diễn giải KPI theo định nghĩa đã thống nhất.
- Nhận biết giới hạn của so sánh, tỷ lệ và số liệu tổng hợp.
- Đặt câu hỏi phù hợp và biết khi nào cần xác minh với chủ sở hữu dữ liệu.
- Sử dụng Excel, Power BI, Tableau hoặc Looker đúng mục đích và đúng quyền.

Đào tạo không chỉ là một buổi giới thiệu công cụ. Đây là một phần của quản trị BI và quá trình tiếp nhận sử dụng: người dùng cần kiến thức, thực hành theo nhiệm vụ và hỗ trợ khi áp dụng vào công việc.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp xây dựng hệ thống báo cáo để hỗ trợ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính và dashboard. Bài học thuộc chương **Tiếp nhận sử dụng**, tập trung đào tạo kiến thức dữ liệu và ý nghĩa chỉ số cho người dùng.

Sau bài học, người học có thể:

1. Xác định người dùng mục tiêu và kiến thức cần có theo vai trò.
2. Hiểu grain, dimension, measure, filter và thời điểm dữ liệu.
3. Đọc metric dictionary và giải thích đúng các KPI phổ biến.
4. Phân biệt tổng, trung bình, tỷ lệ và distinct count.
5. Đọc dashboard có xét bộ lọc, kỳ, đơn vị và freshness.
6. Thực hiện tác vụ phân tích cơ bản trong công cụ BI phù hợp.
7. Nhận biết kết quả bất thường và biết cách xác minh.
8. Đánh giá hiệu quả đào tạo bằng khả năng hoàn thành công việc.

## 2. Bắt đầu từ người dùng và quyết định họ cần thực hiện

Không nên dạy tất cả người dùng cùng một nội dung hoặc cùng độ sâu. Hãy xác định họ dùng báo cáo để quyết định điều gì, mức chi tiết cần xem và hành động nào được phép thực hiện.

### 2.1. Nhóm người dùng điển hình

| Nhóm | Câu hỏi thường gặp | Năng lực cần đào tạo |
| --- | --- | --- |
| Lãnh đạo | Doanh thu, lợi nhuận và mục tiêu có đạt không? | Đọc KPI, xu hướng, sai lệch và giới hạn số liệu |
| Quản lý kinh doanh | Vùng hoặc kênh nào cần can thiệp? | Bộ lọc, so sánh kỳ, phân rã theo dimension |
| Nhân viên vận hành | Đơn nào đang chậm hoặc cần xử lý? | Đọc trạng thái, tìm bản ghi và thực hiện quy trình |
| Tài chính | Số liệu có khớp quy tắc chốt sổ không? | Định nghĩa doanh thu, hoàn tiền, kỳ và đối soát |
| Chuyên viên phân tích | Vì sao KPI thay đổi? | Grain, quan hệ, tổng hợp, drill-down và kiểm tra giả thuyết |
| Người tạo báo cáo | Làm sao xây dựng báo cáo nhất quán? | Metric dictionary, model, quyền, kiểm thử và tài liệu |

### 2.2. Ma trận năng lực theo vai trò

| Năng lực | Lãnh đạo | Quản lý | Vận hành | Phân tích |
| --- | --- | --- | --- | --- |
| Hiểu KPI và đơn vị | Cần | Cần | Cần | Thành thạo |
| Đọc filter và kỳ | Cơ bản | Thành thạo | Thành thạo | Thành thạo |
| Hiểu grain và dimension | Nhận biết | Cơ bản | Cơ bản | Thành thạo |
| Đối chiếu số liệu | Biết điểm cần hỏi | Cơ bản | Theo checklist | Thành thạo |
| Tự phân tích sâu | Không bắt buộc | Theo nhu cầu | Không bắt buộc | Cần |
| Tạo hoặc sửa model | Không | Không | Không | Theo phân quyền |

Ma trận này là điểm khởi đầu. Hãy điều chỉnh theo công việc, kỹ năng hiện có và mức độ rủi ro của quyết định. Người dùng không cần học mọi tính năng của nền tảng nếu họ chỉ cần hoàn thành một vài tác vụ thường xuyên.

### 2.3. Viết mục tiêu học tập theo tác vụ

Mục tiêu tốt mô tả hành vi có thể quan sát:

- “Người quản lý có thể xác định ba vùng có doanh thu thuần giảm mạnh nhất trong tháng.”
- “Nhân viên vận hành có thể tìm đơn quá hạn theo trạng thái và ngày tạo.”
- “Chuyên viên tài chính có thể giải thích chênh lệch giữa doanh thu trước hoàn tiền và doanh thu thuần.”

Mục tiêu yếu thường chỉ nói “biết Power BI” hoặc “hiểu dashboard”. Những mô tả này khó đo và không chỉ ra người học phải làm được việc gì.

## 3. Nền tảng kiến thức dữ liệu người dùng cần hiểu

### 3.1. Bản ghi và grain

Grain là mức chi tiết mà mỗi dòng trong một bảng đại diện. Ví dụ:

- Một dòng cho mỗi đơn hàng.
- Một dòng cho mỗi sản phẩm trong đơn hàng.
- Một dòng cho mỗi giao dịch thanh toán.
- Một dòng cho mỗi khách hàng trong mỗi tháng.

Grain ảnh hưởng trực tiếp đến cách đếm và cộng. Nếu bảng có một dòng cho mỗi sản phẩm trong đơn hàng, đếm số dòng không đồng nghĩa đếm số đơn hàng.

Ví dụ một đơn có ba sản phẩm tạo ra ba dòng chi tiết. Nếu cộng trường giá trị đơn hàng đã lặp lại trên cả ba dòng, tổng doanh thu có thể bị nhân ba. Người dùng cần biết đang xem dữ liệu ở mức đơn hàng hay mức dòng sản phẩm.

### 3.2. Dimension và measure

- **Dimension** mô tả cách phân nhóm dữ liệu: ngày, vùng, kênh, sản phẩm, trạng thái.
- **Measure** là giá trị được tính hoặc tổng hợp: doanh thu, số đơn, số lượng, chi phí.
- **Filter** giới hạn phạm vi dữ liệu đang hiển thị.
- **Metric/KPI** là chỉ số có định nghĩa nghiệp vụ, công thức, phạm vi và cách diễn giải được thống nhất.

Một measure có thể được tổng hợp theo nhiều dimension. Ví dụ doanh thu có thể xem theo ngày, vùng hoặc kênh. Tuy nhiên, kết quả chỉ có ý nghĩa khi các dimension và filter phù hợp với câu hỏi.

### 3.3. Nguồn và thời điểm dữ liệu

Người dùng cần phân biệt:

- Thời điểm sự kiện xảy ra trong nghiệp vụ (event time).
- Thời điểm dữ liệu được nạp vào kho (load time).
- Thời điểm model hoặc extract được refresh.
- Kỳ mà báo cáo tuyên bố đang phản ánh (as-of time).

Một dashboard vừa mở có thể vẫn chứa dữ liệu cũ. Hãy đọc nhãn “Dữ liệu cập nhật đến…” hoặc trạng thái freshness trước khi dùng số liệu cho quyết định nhạy cảm về thời gian.

### 3.4. Bộ lọc và ngữ cảnh

Kết quả trên dashboard phụ thuộc các bộ lọc có hiệu lực:

- Bộ lọc toàn báo cáo, toàn trang hoặc từng visual.
- Bộ lọc do người dùng chọn.
- Tương tác chọn một cột hoặc điểm trên biểu đồ.
- Phạm vi bảo mật theo người dùng như RLS hoặc access filter.
- Kỳ dữ liệu và timezone.

Khi hai người nhìn thấy hai con số khác nhau, hãy kiểm tra filter, quyền dữ liệu và as-of time trước khi kết luận một trong hai báo cáo sai.

## 4. Hiểu metric dictionary trước khi diễn giải KPI

### 4.1. Một định nghĩa KPI đầy đủ cần gì?

Metric dictionary nên ghi tối thiểu:

| Thành phần | Câu hỏi |
| --- | --- |
| Tên chỉ số | Chỉ số được gọi là gì? |
| Mục đích | Chỉ số hỗ trợ quyết định nào? |
| Định nghĩa nghiệp vụ | Sự kiện hoặc đối tượng nào được tính? |
| Công thức | Tử số, mẫu số và phép tính là gì? |
| Grain | Đếm theo đơn, khách hàng, dòng hàng hay phiên? |
| Phạm vi | Bao gồm/exclude trạng thái, kênh hoặc đơn vị nào? |
| Thời gian | Dùng ngày tạo, ngày hoàn tất hay ngày ghi nhận? |
| Đơn vị | Đồng, nghìn đồng, %, số lượng hay ngày? |
| Tổng hợp | Sum, average, distinct count hay tỷ lệ tính lại? |
| Owner | Ai xác nhận định nghĩa và thay đổi? |
| Freshness | Dữ liệu cập nhật theo lịch nào? |
| Giới hạn | Trường hợp nào không nên dùng chỉ số? |

Không chỉ học thuộc tên KPI. Người dùng cần hiểu điều kiện làm thay đổi kết quả và giới hạn khi so sánh.

### 4.2. Ví dụ: doanh thu trước hoàn tiền và doanh thu thuần

Giả sử trong một kỳ:

- Doanh thu từ các đơn hoàn tất trước hoàn tiền: 2.400.000.000 đồng.
- Khoản hoàn tiền được ghi nhận trong kỳ: 100.000.000 đồng.

Doanh thu thuần theo định nghĩa của ví dụ:

Doanh thu thuần = Doanh thu trước hoàn tiền − Hoàn tiền

= 2.400.000.000 − 100.000.000

= **2.300.000.000 đồng**.

Người dùng cần biết KPI đang hiển thị là doanh thu trước hoàn tiền hay doanh thu thuần. Cũng cần kiểm tra chính sách kế toán quy định hoàn tiền được ghi nhận theo ngày nào; không tự giả định mọi hoàn tiền đều thuộc ngày tạo đơn ban đầu.

### 4.3. Ví dụ: số đơn và số khách hàng

- **Số đơn:** thường là số lượng order_id duy nhất thỏa điều kiện trạng thái và kỳ.
- **Số khách hàng:** thường là số customer_id duy nhất trong phạm vi đã chọn.

Một khách hàng có thể tạo nhiều đơn. Vì vậy số đơn và số khách hàng không thể thay thế nhau. Nếu một khách hàng mua nhiều lần, distinct count khách hàng vẫn chỉ tăng một trong kỳ được xét.

### 4.4. Ví dụ: giá trị đơn hàng trung bình

Nếu doanh thu thuần là 2.300.000.000 đồng và có 1.000 đơn hoàn tất theo định nghĩa được duyệt:

Giá trị đơn hàng trung bình (AOV) = Doanh thu thuần / Số đơn hoàn tất

= 2.300.000.000 / 1.000 = **2.300.000 đồng/đơn**.

Khi so sánh AOV, cần bảo đảm tử số và mẫu số cùng kỳ, cùng phạm vi đơn hàng và cùng quy tắc hoàn tiền.

## 5. Phân biệt tổng, trung bình, tỷ lệ và distinct count

### 5.1. Chỉ số cộng gộp và không cộng gộp

| Loại chỉ số | Cách tổng hợp | Ví dụ |
| --- | --- | --- |
| Additive | Có thể cộng qua các chiều phù hợp | Doanh thu, số lượng bán |
| Semi-additive | Chỉ cộng qua một số chiều, không cộng qua chiều thời gian | Số dư tồn kho tại cuối ngày |
| Non-additive | Không cộng trực tiếp các giá trị đã tổng hợp | Tỷ lệ chuyển đổi, AOV, biên lợi nhuận |

Ví dụ, số dư tồn kho cuối ngày của thứ Hai và thứ Ba không nên cộng để thành “tồn kho hai ngày”. Có thể xem số cuối kỳ hoặc mức trung bình theo phương pháp đã định nghĩa.

### 5.2. Không lấy trung bình đơn giản của các tỷ lệ

Giả sử:

- Vùng North có 20 phiên tạo ít nhất một đơn thành công trên 100 phiên đủ điều kiện: tỷ lệ 20%.
- Vùng South có 90 phiên tạo ít nhất một đơn thành công trên 300 phiên đủ điều kiện: tỷ lệ 30%.

Trung bình đơn giản của hai tỷ lệ = (20% + 30%) / 2 = 25%.

Tỷ lệ chung đúng theo tổng tử số và mẫu số = (20 + 90) / (100 + 300) = **27,5%**.

Nếu quy mô các nhóm khác nhau, trung bình tỷ lệ đơn giản có thể gây hiểu nhầm. Hãy tính lại tỷ lệ từ tổng tử số và mẫu số, hoặc dùng trọng số được định nghĩa rõ.

### 5.3. Distinct count không cộng được tùy tiện

North có 100 khách hàng duy nhất và South có 80 khách hàng duy nhất. Nếu 20 khách hàng mua ở cả hai vùng, tổng khách hàng duy nhất toàn công ty là:

100 + 80 − 20 = **160 khách hàng**, không phải 180.

Distinct count theo từng nhóm có thể trùng nhau. Khi tổng hợp lên cấp cao hơn, cần tính distinct count lại trên tập dữ liệu ở phạm vi mới.

### 5.4. Hiểu tỷ lệ phần trăm

Khi đọc một tỷ lệ, hãy hỏi:

- Tử số là gì?
- Mẫu số là gì?
- Mẫu số có loại trừ bản ghi không đủ điều kiện không?
- Hai nhóm có cùng quy tắc và khoảng thời gian không?
- Tỷ lệ đang tính theo số bản ghi, người dùng, đơn hàng hay giá trị tiền?

Ví dụ “tỷ lệ hoàn tất 95%” chưa đủ rõ nếu không biết đó là 95/100 đơn, 950/1.000 tác vụ hay 95% giá trị tiền.

## 6. Đọc dashboard theo một trình tự nhất quán

### 6.1. Trình tự sáu bước

1. **Xác định câu hỏi:** bạn đang cần trả lời quyết định nào?
2. **Kiểm tra phạm vi:** kỳ, timezone, đơn vị, vùng, kênh và trạng thái.
3. **Kiểm tra freshness:** dữ liệu cập nhật đến thời điểm nào?
4. **Đọc KPI tổng quan:** giá trị hiện tại, mục tiêu và chênh lệch.
5. **Phân rã có chủ đích:** dùng dimension để tìm nhóm đóng góp vào thay đổi.
6. **Xác minh trước hành động:** kiểm tra định nghĩa, nguồn và các nguyên nhân có thể có.

### 6.2. Đọc so sánh theo thời gian

So sánh tháng này với tháng trước chỉ hợp lý khi:

- Cùng độ dài kỳ hoặc có điều chỉnh phù hợp.
- Cùng timezone và cutoff.
- Cùng định nghĩa KPI.
- Dữ liệu hai kỳ đã hoàn tất hoặc trạng thái sơ bộ được ghi rõ.
- Không có thay đổi phạm vi lớn chưa được giải thích.

Nếu tháng hiện tại mới có 10 ngày còn tháng trước có đủ 30 ngày, không nên so tổng doanh thu tuyệt đối mà không chuẩn hóa kỳ. Có thể so cùng số ngày đã hoàn tất, tốc độ bình quân hoặc cùng ngày trong tháng, nhưng phải ghi rõ phương pháp.

### 6.3. Đọc biểu đồ và tránh suy diễn

- Biểu đồ cột giúp so sánh giá trị giữa nhóm.
- Biểu đồ đường phù hợp để xem xu hướng theo thời gian.
- Biểu đồ phân tán giúp quan sát quan hệ giữa hai biến.
- Bảng chi tiết phù hợp khi cần tìm bản ghi hoặc xác minh số liệu.

Trục không bắt đầu từ 0, khoảng thời gian bị thiếu hoặc nhóm có quy mô khác nhau có thể làm thay đổi cảm nhận về mức chênh lệch. Hãy đọc trục, đơn vị, chú giải và nguồn trước khi kết luận.

### 6.4. Phân biệt tương quan và nguyên nhân

Nếu doanh thu giảm cùng lúc với số phiên truy cập, chưa thể kết luận lượng truy cập giảm là nguyên nhân duy nhất. Cần kiểm tra thêm tỷ lệ chuyển đổi, giá trị đơn, tồn kho, chiến dịch, mùa vụ và thay đổi tracking.

Dashboard cho biết điều gì đã xảy ra và ở đâu; việc giải thích nguyên nhân cần giả thuyết, dữ liệu bổ sung và kiểm chứng.

## 7. Hiểu bộ lọc, drill-down và ngữ cảnh người dùng

### 7.1. Filter khác với thay đổi dữ liệu

Bộ lọc chỉ thay đổi phạm vi đang quan sát. Khi chọn vùng North, dashboard hiển thị dữ liệu North trong phạm vi quyền được cấp; dữ liệu nguồn không bị xóa hoặc sửa.

Người dùng cần phân biệt:

- Filter: giới hạn bản ghi.
- Drill-down: đi từ mức tổng hợp xuống mức chi tiết hơn.
- Drill-through: chuyển sang trang hoặc báo cáo chi tiết theo ngữ cảnh đã chọn.
- Cross-filter/highlight: chọn một visual để ảnh hưởng visual khác.
- Sort: thay đổi thứ tự hiển thị, không thay đổi giá trị.

### 7.2. Kiểm tra bộ lọc trước khi chia sẻ ảnh hoặc số liệu

Trước khi chụp màn hình hoặc gửi một con số:

- Kiểm tra tất cả filter cấp báo cáo và cấp trang.
- Xác nhận có lựa chọn điểm dữ liệu hoặc cross-filter đang bật không.
- Kiểm tra kỳ và as-of time.
- Nêu rõ vùng/kênh/trạng thái nếu chúng làm thay đổi kết quả.
- Không gửi dữ liệu vượt quyền hoặc chụp phần màn hình có thông tin nhạy cảm.

### 7.3. Quyền theo người dùng

Hai người có thể mở cùng một dashboard nhưng thấy các hàng khác nhau do RLS, user attributes hoặc access filters. Đây có thể là hành vi đúng theo thiết kế bảo mật. Nếu nghi ngờ quyền sai, hãy ghi lại tài khoản, vai trò, phạm vi mong đợi và gửi yêu cầu tới owner; không tìm cách vượt bộ lọc bảo mật.

## 8. Đọc trạng thái dữ liệu và xử lý số liệu bất thường

### 8.1. Nhận biết trạng thái

| Trạng thái | Ý nghĩa với người dùng |
| --- | --- |
| Fresh / Updated | Dữ liệu đã cập nhật trong ngưỡng công bố |
| Delayed | Dữ liệu trễ so với lịch hoặc SLA |
| Preliminary | Số liệu tạm tính, có thể điều chỉnh |
| Reconciled | Đã đối soát theo quy trình được công bố |
| Restated | Kỳ trước đã được cập nhật lại |
| Unavailable | Không có dữ liệu hoặc dịch vụ chưa sẵn sàng |

Không nên xem dữ liệu Preliminary như số đã khóa sổ. Khi báo cáo được restate, cần kiểm tra kỳ và phiên bản trước khi so sánh với bản đã lưu.

### 8.2. Checklist khi KPI thay đổi bất thường

1. Kiểm tra kỳ, timezone và freshness.
2. Kiểm tra filter, phạm vi và quyền.
3. Kiểm tra định nghĩa KPI và thay đổi gần đây.
4. Xem phân rã theo ngày, vùng, kênh hoặc trạng thái.
5. Kiểm tra số dòng, bản ghi trùng, NULL và dữ liệu đến trễ nếu có quyền.
6. So sánh với nguồn chuẩn hoặc báo cáo đối soát.
7. Ghi nhận bằng chứng và gửi ticket tới đúng owner.

Không tự sửa file nguồn hoặc thay công thức KPI trong bản sao cá nhân rồi gửi lại như số liệu chính thức.

### 8.3. Cách đặt câu hỏi có ích

Thay vì hỏi “Số liệu sai phải không?”, hãy cung cấp:

- Tên báo cáo và KPI.
- Kỳ, filter và thời điểm dữ liệu.
- Giá trị đang thấy và giá trị mong đợi.
- Nguồn hoặc báo cáo dùng để đối chiếu.
- Bước thao tác để tái hiện.
- Ảnh chụp đã loại thông tin nhạy cảm nếu cần.

Thông tin cụ thể giúp BI owner tái hiện vấn đề nhanh hơn.

## 9. Chương trình đào tạo theo vai trò

### 9.1. Lộ trình cho lãnh đạo

- Hiểu mục đích và giới hạn của các KPI chính.
- Đọc mục tiêu, xu hướng và chênh lệch.
- Kiểm tra kỳ, đơn vị và freshness.
- Đặt câu hỏi về nguyên nhân và mức độ chắc chắn.
- Xác định quyết định hoặc hành động tiếp theo.

Lãnh đạo không cần học chi tiết cách xây model; họ cần hiểu định nghĩa và giới hạn để tránh dùng KPI sai bối cảnh.

### 9.2. Lộ trình cho quản lý

- Hiểu metric dictionary của nhóm.
- Dùng filter, drill-down và so sánh kỳ.
- Phân tích đóng góp theo vùng, kênh hoặc sản phẩm.
- Phân biệt biến động về số lượng, giá trị và tỷ lệ.
- Chuyển phát hiện thành hành động và theo dõi kết quả.

### 9.3. Lộ trình cho người dùng vận hành

- Tìm báo cáo đúng và kiểm tra as-of time.
- Lọc theo trạng thái, ngày và đối tượng.
- Tìm bản ghi cần xử lý.
- Hiểu trạng thái và bước tiếp theo của quy trình.
- Báo lỗi với đủ thông tin và không chia sẻ dữ liệu vượt quyền.

### 9.4. Lộ trình cho chuyên viên phân tích

- Hiểu grain, quan hệ và cách tổng hợp.
- Dùng distinct count, weighted ratio và semi-additive measures.
- Đối chiếu nguồn, kiểm tra filter context và tính nhất quán.
- Tìm nguyên nhân thay đổi bằng phân rã và giả thuyết.
- Ghi rõ phương pháp, giả định và giới hạn trong kết quả phân tích.

## 10. Thiết kế buổi đào tạo hiệu quả

### 10.1. Cấu trúc một buổi học

| Giai đoạn | Hoạt động | Kết quả |
| --- | --- | --- |
| Trước buổi học | Khảo sát nhiệm vụ, kiến thức nền và quyền truy cập | Biết nhu cầu và điểm xuất phát |
| Giới thiệu | Giải thích KPI, nguồn, grain và phạm vi | Hiểu ngữ cảnh |
| Làm mẫu | Người hướng dẫn thực hiện một tác vụ thực tế | Thấy cách làm đúng |
| Thực hành có hướng dẫn | Người học làm trên dữ liệu mẫu | Được sửa sai ngay |
| Thực hành độc lập | Hoàn thành nhiệm vụ không có gợi ý từng bước | Kiểm tra khả năng áp dụng |
| Đánh giá | Bài kiểm tra hoặc nhiệm vụ tình huống | Có bằng chứng năng lực |
| Sau buổi học | Tài liệu ngắn, video, giờ hỗ trợ và khảo sát | Củng cố và duy trì |

### 10.2. Dạy bằng câu hỏi nghiệp vụ

Mỗi bài thực hành nên bắt đầu bằng một câu hỏi:

- Doanh thu thuần tuần này giảm ở vùng nào?
- Tỷ lệ hoàn tất giảm vì số đơn hay vì số đơn đủ điều kiện thay đổi?
- Tồn kho cuối kỳ có đáp ứng kế hoạch không?
- Chỉ số khách hàng hoạt động có thay đổi do định nghĩa hay do hành vi?

Sau đó mới hướng dẫn người học chọn dashboard, filter, dimension và cách xác minh.

### 10.3. Dùng dữ liệu an toàn

- Dùng dữ liệu mẫu hoặc dữ liệu đã được phê duyệt cho đào tạo.
- Ẩn danh hoặc tổng hợp thông tin cá nhân khi không cần.
- Cấp tài khoản thực hành với quyền tối thiểu.
- Không dùng file export thật chứa thông tin nhạy cảm trong lớp đông người.
- Xóa hoặc lưu trữ dữ liệu bài tập theo chính sách.

### 10.4. Tài liệu hỗ trợ

Một bộ tài liệu hữu ích thường gồm:

- Metric dictionary có phiên bản.
- Hướng dẫn đọc dashboard theo vai trò.
- Video ngắn cho tác vụ thường gặp.
- FAQ và cách xử lý lỗi phổ biến.
- Mẫu yêu cầu hỗ trợ.
- Bài tập thực hành có đáp án giải thích.
- Danh sách owner và kênh hỗ trợ.

Tài liệu cần có ngày cập nhật, owner và phiên bản. Khi định nghĩa KPI thay đổi, cập nhật cả nội dung đào tạo liên quan.

## 11. Thực hành trên Excel, Power BI, Tableau và Looker

Các nền tảng có giao diện khác nhau nhưng nguyên tắc đọc dữ liệu giống nhau: xác định câu hỏi, phạm vi, KPI, filter, freshness và bằng chứng.

### 11.1. Excel

- Đọc tiêu đề, đơn vị, kỳ và nguồn dữ liệu.
- Kiểm tra filter của Table hoặc PivotTable.
- Hiểu sự khác nhau giữa tổng dòng và distinct count.
- Không sửa công thức hoặc dữ liệu nguồn nếu không được giao.
- Kiểm tra workbook có refresh connection hay chỉ là bản chụp tĩnh.

### 11.2. Power BI

- Kiểm tra slicer, filter pane và filter cấp visual/page/report.
- Dùng drill-down để xem chi tiết theo dimension.
- Đọc tooltip, định nghĩa measure và thời điểm refresh.
- Phân biệt quyền xem report với quyền truy cập semantic model và export.
- Dùng tài khoản đúng vai trò để kiểm tra RLS.

### 11.3. Tableau

- Kiểm tra filter, parameter và tác động của tương tác giữa worksheet.
- Phân biệt view summary với dữ liệu chi tiết được phép tải.
- Đọc tooltip và định nghĩa calculated field đã được tài liệu hóa.
- Kiểm tra extract refresh và thời điểm dữ liệu.
- Không giả định user filter có thể bị thay thế bằng một filter thông thường.

### 11.4. Looker

- Hiểu Explore, dimension, measure và filter.
- Kiểm tra giới hạn model, access filter và user attribute.
- Đọc định nghĩa measure trong semantic layer nếu được cấp quyền.
- Phân biệt Look/dashboard với file export.
- Xác nhận thời điểm dữ liệu và trạng thái schedule.

Người dùng nên được đào tạo trên công cụ mà họ thực sự sử dụng. Không cần dạy sâu cả bốn nền tảng trong một khóa cơ bản nếu công việc chỉ dùng một nền tảng.

## 12. Đánh giá mức độ hiểu và hiệu quả đào tạo

### 12.1. Đánh giá trước và sau

Có thể dùng:

- Pre-assessment để biết người học đang hiểu KPI và filter đến đâu.
- Quiz ngắn để kiểm tra thuật ngữ và định nghĩa.
- Bài tập thực hành để đo khả năng hoàn thành tác vụ.
- Quan sát hoặc phỏng vấn để biết người học diễn giải kết quả thế nào.
- Follow-up sau vài tuần để kiểm tra khả năng áp dụng vào công việc.

Không chỉ dùng số người tham dự hoặc số lượt xem video làm bằng chứng đã học thành công.

### 12.2. Chỉ số đánh giá

| Chỉ số | Cách đo | Giới hạn cần lưu ý |
| --- | --- | --- |
| Completion rate | Người hoàn tất / người đăng ký hoặc được giao học | Hoàn tất không đồng nghĩa hiểu |
| Assessment pass rate | Người đạt chuẩn / người làm bài | Cần bài đánh giá phù hợp |
| Task success rate | Tác vụ hoàn thành đúng / tổng tác vụ kiểm tra | Cần kịch bản và tiêu chí rõ |
| Time to proficiency | Thời gian từ bắt đầu học đến khi tự làm được việc | Cần định nghĩa mức thành thạo |
| Help request rate | Số yêu cầu hỗ trợ trên nhóm người dùng/kỳ | Giảm có thể do người dùng bỏ cuộc; cần đọc cùng dữ liệu khác |
| Adoption rate | Người dùng mục tiêu có hành động có ý nghĩa / audience mục tiêu | Cần loại bot và service account |
| Returning user rate (retention) | Người dùng hoạt động ở cả kỳ hiện tại và kỳ trước / người dùng hoạt động kỳ trước | Ghi rõ cohort và độ dài kỳ |
| Decision quality indicator | Tỷ lệ quyết định/quy trình đạt tiêu chí đã định | Không quy toàn bộ thay đổi cho khóa học nếu có yếu tố khác |

### 12.3. Ví dụ đánh giá

Có 40 người tham gia đào tạo:

- 36 người hoàn thành khóa.
- 30 người đạt bài kiểm tra.
- 32 người hoàn thành đúng tác vụ lọc và giải thích KPI trong bài thực hành.

Completion rate = 36/40 = **90%**.

Assessment pass rate trên người hoàn thành = 30/36 = **83,3%**.

Task success rate trên toàn bộ người tham gia được giao bài = 32/40 = **80%**.

Phải nêu rõ mẫu số. Nếu chỉ báo cáo 30/30 người làm bài đạt mà bỏ qua 10 người không làm, kết quả sẽ gây hiểu nhầm.

## 13. Củng cố kiến thức sau đào tạo

Kiến thức dễ mai một nếu người dùng không áp dụng thường xuyên. Hãy hỗ trợ họ trong quy trình làm việc:

- Đặt liên kết tới metric dictionary ngay trong báo cáo.
- Thêm mô tả ngắn cho KPI và tooltip giải thích.
- Hiển thị kỳ, đơn vị và as-of time rõ ràng.
- Cung cấp hướng dẫn theo vai trò ngay tại nơi sử dụng.
- Tổ chức giờ hỗ trợ hoặc nhóm champions ở các bộ phận.
- Cập nhật tài liệu khi KPI, nguồn hoặc dashboard thay đổi.
- Gửi nhắc học lại khi có thay đổi ảnh hưởng cách diễn giải.

Một KPI quan trọng nên có một định nghĩa chuẩn được quản lý. Tránh tạo nhiều tài liệu riêng với công thức khác nhau nhưng cùng tên.

## 14. Phản hồi và cải tiến chương trình đào tạo

Thu thập phản hồi để biết người học còn vướng ở đâu:

- KPI nào khó hiểu nhất?
- Filter hoặc thao tác nào thường bị dùng sai?
- Tác vụ nào còn mất nhiều thời gian?
- Tài liệu nào thiếu hoặc khó tìm?
- Báo cáo có giúp người dùng đưa ra hành động phù hợp không?
- Có trường hợp nào số liệu được hiểu sai hoặc chia sẻ sai phạm vi không?

Phân loại phản hồi thành:

1. **Knowledge gap:** cần giải thích hoặc đào tạo lại.
2. **Metric/documentation gap:** định nghĩa hoặc mô tả KPI chưa rõ.
3. **Product/usability gap:** dashboard khó dùng hoặc thiếu chức năng.
4. **Data quality gap:** dữ liệu sai, thiếu hoặc trễ.
5. **Access/support gap:** quyền hoặc kênh hỗ trợ chưa phù hợp.

Không xử lý mọi vấn đề bằng cách tổ chức thêm lớp học. Nếu nguyên nhân là KPI chưa được thống nhất hoặc dữ liệu sai, cần chuyển tới owner tương ứng.

## 15. Lỗi thường gặp khi đào tạo người dùng BI

| Triệu chứng | Nguyên nhân có thể | Cách cải thiện |
| --- | --- | --- |
| Người học nhớ nút bấm nhưng không giải thích được KPI | Đào tạo theo giao diện, thiếu ngữ cảnh nghiệp vụ | Bắt đầu từ metric dictionary và câu hỏi quyết định |
| Hai nhóm hiểu cùng KPI khác nhau | Định nghĩa thiếu phạm vi hoặc owner | Chuẩn hóa metric và công bố phiên bản |
| Người dùng cộng tỷ lệ giữa các vùng | Chưa hiểu weighted ratio | Dạy tính lại từ tử số và mẫu số |
| Số khách hàng tổng lớn hơn kỳ vọng | Cộng distinct count theo nhóm | Tính distinct count lại ở phạm vi tổng |
| Dashboard bị cho là sai vì mỗi người thấy số khác | Filter, timezone hoặc RLS khác nhau | Kiểm tra ngữ cảnh và danh tính |
| Adoption thấp dù lớp học có đông người | Nội dung không gắn với công việc hoặc thiếu quyền truy cập | Đào tạo theo tác vụ, kiểm tra quyền và hỗ trợ |
| Người dùng không dám dùng báo cáo | Thiếu tin cậy, không rõ freshness hoặc owner | Hiển thị trạng thái dữ liệu và kênh xác minh |
| Tài liệu nhanh lỗi thời | KPI hoặc dashboard thay đổi nhưng tài liệu không cập nhật | Gắn owner, version và review trigger |
| Nhiều ticket cùng một câu hỏi | FAQ hoặc tooltip không đáp ứng nhu cầu | Cải thiện tài liệu và thiết kế sản phẩm |

## 16. Quy trình xây dựng chương trình đào tạo kiến thức dữ liệu

1. Xác định nhóm người dùng và quyết định họ cần hỗ trợ.
2. Khảo sát kiến thức nền và tác vụ hiện tại.
3. Chọn KPI, dimension, filter và khái niệm cần dạy.
4. Chuẩn hóa metric dictionary và ví dụ dữ liệu.
5. Viết mục tiêu học tập theo hành vi có thể quan sát.
6. Thiết kế nội dung theo vai trò và công cụ thực tế.
7. Chuẩn bị môi trường, quyền và dữ liệu an toàn.
8. Làm mẫu, thực hành có hướng dẫn và thực hành độc lập.
9. Đánh giá bằng quiz và tác vụ thực tế.
10. Theo dõi adoption, task success và yêu cầu hỗ trợ sau đào tạo.
11. Phân loại phản hồi và chuyển vấn đề tới đúng owner.
12. Cập nhật tài liệu khi định nghĩa, nguồn hoặc dashboard thay đổi.

## 17. Bài thực hành: đào tạo đội kinh doanh đọc báo cáo doanh thu

**Tình huống:** doanh nghiệp đào tạo 40 nhân viên kinh doanh sử dụng dashboard doanh thu. Dashboard có các KPI: doanh thu trước hoàn tiền, hoàn tiền, doanh thu thuần, số đơn hoàn tất và AOV. Người học có thể lọc theo tháng, vùng và kênh. Dữ liệu mẫu trong tháng như sau:

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Doanh thu trước hoàn tiền | 2.400.000.000 đồng |
| Hoàn tiền ghi nhận trong kỳ | 100.000.000 đồng |
| Số đơn hoàn tất | 1.000 |
| Người dùng mục tiêu | 40 |
| Người hoàn thành khóa | 36 |
| Người đạt bài đánh giá | 30 |
| Người hoàn thành tác vụ thực hành | 32 |

Quy ước của bài: doanh thu thuần = doanh thu trước hoàn tiền − hoàn tiền; AOV = doanh thu thuần / số đơn hoàn tất. Tỷ lệ hoàn thành khóa và tỷ lệ đạt bài đánh giá dùng đúng mẫu số được nêu trong yêu cầu.

**Yêu cầu:**

1. Tính doanh thu thuần và AOV.
2. Giải thích sự khác nhau giữa doanh thu trước hoàn tiền và doanh thu thuần.
3. Nêu ba thông tin cần kiểm tra trước khi so sánh doanh thu giữa hai vùng.
4. Giải thích vì sao không thể cộng distinct count khách hàng từ từng vùng để có tổng toàn công ty.
5. Tính completion rate trên 40 người được giao học.
6. Tính assessment pass rate trên 36 người hoàn thành.
7. Tính task success rate trên 40 người được giao thực hành.
8. Đề xuất một bài thực hành giúp người học phát hiện doanh thu giảm do số đơn hay do AOV.
9. Xác định dữ kiện cần có khi người dùng báo KPI khác với kỳ vọng.
10. Đề xuất cách củng cố kiến thức sau khóa học.

### 17.1. Phần tự đối chiếu

- Doanh thu thuần = 2.400.000.000 − 100.000.000 = **2.300.000.000 đồng**.
- AOV = 2.300.000.000 / 1.000 = **2.300.000 đồng/đơn**.
- Completion rate = 36/40 = **90%**.
- Assessment pass rate = 30/36 = **83,3%**.
- Task success rate = 32/40 = **80%**.
- Khi so sánh hai vùng, cần kiểm tra cùng kỳ/timezone, cùng định nghĩa KPI và cùng filter/phạm vi dữ liệu.
- Distinct count có thể trùng người giữa các vùng; cần tính lại trên tập khách hàng toàn công ty.
- Để giải thích doanh thu giảm, phân rã theo số đơn và giá trị đơn trung bình, sau đó kiểm tra trạng thái, hoàn tiền, vùng và kênh.
- Ticket cần tên KPI, kỳ, filter, as-of time, giá trị thực tế, giá trị mong đợi và nguồn đối chiếu.

**Ghi nhớ:** Đào tạo BI hiệu quả giúp người dùng hiểu dữ liệu và hoàn thành tác vụ, không chỉ nhớ thao tác công cụ. Hãy dạy từ grain, metric definition, filter và freshness; thực hành theo vai trò; đánh giá bằng nhiệm vụ có thể quan sát; và cập nhật kiến thức khi nguồn, KPI hoặc báo cáo thay đổi.
