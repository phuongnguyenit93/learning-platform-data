# Phân biệt số đo, chỉ số, KPI, mục tiêu và ngưỡng cảnh báo

## 1. Vì sao cần phân biệt năm khái niệm?

Trong một dự án **Business Intelligence (BI)**, người dùng có thể yêu cầu: “Hãy hiển thị KPI doanh thu 360 triệu, mục tiêu 350 triệu và cảnh báo khi giảm dưới 95%.” Câu này chứa nhiều khái niệm có quan hệ với nhau nhưng thực hiện các vai trò khác nhau. Nếu gọi tất cả là “KPI”, nhóm triển khai dễ nhầm lẫn giữa **dữ liệu quan sát**, **định nghĩa phép tính**, **thước đo thành công**, **giá trị kỳ vọng** và **điều kiện cần hành động**.

Bài học thuộc chương **Chỉ số kinh doanh** của module `BUSINESS_INTELLIGENCE`, tập trung cách đặt tên, định nghĩa và sử dụng các thước đo trong báo cáo phục vụ quyết định kinh doanh. Những nguyên tắc này áp dụng khi chuẩn hóa chỉ số, xây mô hình dữ liệu, bảng tính và dashboard trong **Excel, Power BI, Tableau hoặc Looker**.

Sau bài này, người học có thể:

1. Giải thích rõ **số đo (measure)**, **chỉ số (metric)**, **KPI**, **mục tiêu (target)** và **ngưỡng cảnh báo (alert threshold)** bằng cùng một tình huống nghiệp vụ.
2. Xác định **đơn vị, phạm vi, kỳ đo, độ hạt, công thức, chiều tốt/xấu và nguồn dữ liệu** cho một chỉ số.
3. Tính giá trị thực tế, tỷ lệ hoàn thành mục tiêu, độ lệch và trạng thái cảnh báo; tránh lỗi cộng/trung bình sai khi tổng hợp.
4. Viết quy tắc cảnh báo gắn với người xử lý, tính đúng hạn và chất lượng dữ liệu.
5. Lập một bản định nghĩa chỉ số đủ rõ để các nhóm nghiệp vụ và kỹ thuật đối soát trên nhiều công cụ.

## 2. Năm khái niệm và mối quan hệ

### 2.1. Bảng phân biệt nhanh

| Khái niệm | Bản chất | Câu hỏi trả lời | Ví dụ trong bán lẻ |
|---|---|---|---|
| **Số đo (measure)** | Một đại lượng có thể quan sát hoặc tính từ dữ liệu ở độ hạt nhất định. Trong công cụ BI, *measure* cũng có thể là phép tính tổng hợp động. | **Đang đo bao nhiêu, bằng đơn vị gì?** | Số lượng bán, số tiền bán ghi nhận, số đơn hàng. |
| **Chỉ số (metric)** | Thước đo kinh doanh được **định nghĩa thống nhất** về công thức, phạm vi, kỳ tính và cách diễn giải; có thể trực tiếp hoặc suy ra từ nhiều số đo. | **Con số này nói lên điều gì trong nghiệp vụ?** | Doanh thu thuần theo tuần, giá trị đơn hàng trung bình, tỷ lệ giao đúng hẹn. |
| **KPI (Key Performance Indicator)** | Một **chỉ số trọng yếu** được chọn để theo dõi kết quả đối với mục tiêu kinh doanh cụ thể, có người chịu trách nhiệm và chu kỳ đánh giá. | **Chỉ số quan trọng nào thể hiện mức đạt mục tiêu?** | Tỷ lệ giao đúng hẹn là KPI của bộ phận vận hành giao hàng. |
| **Mục tiêu (target)** | Giá trị hoặc khoảng giá trị **mong muốn đạt được** của một chỉ số/KPI trong phạm vi và thời hạn xác định. | **Cần đạt mức nào, tới khi nào?** | Doanh thu thuần của cửa hàng A tuần này ít nhất 150 triệu đồng. |
| **Ngưỡng cảnh báo (alert threshold)** | Ranh giới hoặc điều kiện dùng để **phát hiện trạng thái đáng chú ý và kích hoạt kiểm tra/hành động**. | **Khi nào phải chú ý hoặc can thiệp?** | Nếu tỷ lệ hoàn thành kế hoạch tuần dưới 95% sau khi chốt số liệu, yêu cầu phân tích nguyên nhân. |

Các thuật ngữ không tạo thành năm loại cột bắt buộc trong cơ sở dữ liệu. **Metric và measure có thể trùng tên hoặc được dùng thay nhau ở một số công cụ**; điều quan trọng là thống nhất rõ khái niệm ở cấp nghiệp vụ. Tương tự, một chỉ số có thể trở thành KPI ở bộ phận này nhưng chỉ là số liệu tham khảo ở bộ phận khác.

Ví dụ, **số đơn hàng** là số đo của hoạt động bán hàng. Khi doanh nghiệp thống nhất “đơn hợp lệ” là gì và tính theo ngày đặt hàng hay ngày hoàn tất, nó trở thành một chỉ số có định nghĩa. Nếu tăng số đơn hợp lệ là kết quả trọng tâm của đội kinh doanh trong quý, chỉ số đó được chọn thành KPI. Mục tiêu của KPI có thể là 20.000 đơn/quý; ngưỡng yêu cầu đánh giá có thể là tiến độ thấp hơn mức kế hoạch lũy kế của quý. **Chọn KPI không tự động tạo ra mục tiêu hoặc ngưỡng cảnh báo**: từng nội dung phải được quyết định riêng.

### 2.2. Sơ đồ đi từ dữ liệu đến hành động

```mermaid
flowchart LR
    A["Dữ liệu sự kiện và số đo"] --> B["Chỉ số với định nghĩa thống nhất"]
    B --> C["KPI được chọn theo mục tiêu kinh doanh"]
    D["Mục tiêu và kỳ đánh giá"] --> E["Đối chiếu thực tế với kỳ vọng"]
    C --> E
    F["Ngưỡng và điều kiện cảnh báo"] --> G["Phát hiện ngoại lệ"]
    E --> G
    G --> H["Người chịu trách nhiệm xác minh và hành động"]
```

Không phải chỉ số nào cũng cần trở thành KPI; không phải độ lệch nào cũng cần phát cảnh báo. Nhóm BI nên bắt đầu từ quyết định cần hỗ trợ, rồi xác định đại lượng cần đo và cách phản ứng trước kết quả.

## 3. Số đo (measure): đang ghi nhận đại lượng gì?

**Số đo** là giá trị định lượng gắn với một đối tượng hoặc sự kiện. Trong mô hình bán hàng, một dòng dữ liệu có thể chứa: `so_luong_ban = 2` (sản phẩm), `tien_sau_chiet_khau = 480000` (VND), `thoi_gian_xu_ly = 36` (phút). Những giá trị này chỉ có ý nghĩa khi biết **đối tượng, thời điểm và đơn vị**.

Ví dụ, `480000` không thể diễn giải nếu chưa biết là VND hay nghìn VND, trước hay sau khuyến mãi, một đơn hàng hay một dòng đơn hàng. Nếu bảng có **một dòng cho mỗi sản phẩm trong đơn**, việc cộng một trường “tổng tiền đơn” lặp lại trên từng dòng sẽ khiến doanh thu bị nhân lên. Vì thế phải xác định **độ hạt** (grain) trước khi viết công thức tổng hợp.

### 3.1. Ba tính chất khi tổng hợp số đo

| Loại | Đặc điểm | Ví dụ | Cảnh báo |
|---|---|---|---|
| **Cộng được (additive)** | Có thể cộng theo các chiều phù hợp nếu mỗi sự kiện được ghi một lần. | Số lượng sản phẩm bán; giá trị giao dịch đã phân bổ đúng theo dòng. | Vẫn phải tránh bản ghi trùng và kiểm tra đơn vị/đồng tiền. |
| **Cộng được một phần (semi-additive)** | Cộng được theo một số chiều nhưng không cộng trực tiếp theo thời gian. | Số dư tiền tại ngày chốt; tồn kho cuối ngày. | Tổng tồn cuối thứ Hai + tổng tồn cuối thứ Ba không phải “tồn của hai ngày”. |
| **Không cộng trực tiếp (non-additive)** | Không thể cộng các giá trị như số đếm thông thường. | Tỷ lệ hoàn tất, giá bán trung bình, biên lợi nhuận %. | Cần giữ tử số/mẫu số hoặc dữ liệu thành phần để tổng hợp lại. |

Số đo có thể xuất hiện dưới dạng **cột dữ liệu** hoặc **phép tính động**. Chẳng hạn trong Power BI, từ *measure* thường chỉ biểu thức DAX được tính theo ngữ cảnh lọc, ví dụ `SUM(Sales[NetAmount])`; trong Tableau hoặc Looker, cách khai báo khác nhau. Dù triển khai bằng công cụ nào, nhóm nghiệp vụ vẫn phải thống nhất ý nghĩa của số tiền được cộng.

### 3.2. Kiểm tra độ hạt trước khi cộng

Trước khi sử dụng một số đo, hãy hỏi:

1. **Một dòng đại diện cho điều gì?** Một đơn, một dòng đơn, một lần giao hay một ảnh chụp tồn kho?
2. **Giá trị phát sinh tại thời điểm nào?** Thời điểm đặt, thanh toán, giao hay hoàn tiền?
3. **Có thể cộng trên chiều nào?** Cửa hàng, sản phẩm, ngày, loại tiền tệ?
4. **Có dữ liệu lặp hoặc thay đổi trạng thái không?** Một đơn có nhiều lần cập nhật, nhiều mặt hàng, nhiều khoản hoàn?
5. **Giá trị thiếu và giá trị 0 có cùng ý nghĩa không?** “Chưa nhận dữ liệu” không đồng nghĩa “không có doanh thu”.

Độ hạt sai là nguyên nhân phổ biến của dashboard có hình thức đúng nhưng kết quả cộng dồn sai.

## 4. Chỉ số (metric): định nghĩa để tất cả hiểu giống nhau

**Chỉ số kinh doanh** là hợp đồng diễn giải một phép đo. Ví dụ “doanh thu” có thể được hiểu là doanh thu đặt hàng, thanh toán, giao thành công, doanh thu sau chiết khấu hoặc sau hoàn trả. Một cái tên chung không bảo đảm hai báo cáo có cùng giá trị.

Một định nghĩa chỉ số tối thiểu phải trả lời được: **đo đối tượng nào, trong kỳ nào, lấy nguồn nào, công thức gì, bao gồm/loại trừ bản ghi nào, đơn vị gì và xử lý dữ liệu thiếu ra sao**.

### 4.1. Ví dụ ba chỉ số thường gặp

| Chỉ số | Công thức ở cấp nghiệp vụ | Đơn vị | Điều kiện quan trọng |
|---|---|---|---|
| **Doanh thu bán thuần vận hành** | Tổng giá trị bán đã xác nhận, sau chiết khấu và các khoản hoàn/điều chỉnh theo quy tắc đã duyệt. | VND/kỳ | Phải chốt sự kiện ghi nhận và cách đưa khoản hoàn vào kỳ; chưa mặc định đồng nhất với doanh thu kế toán. |
| **Giá trị đơn hàng trung bình (AOV)** | Doanh thu của tập đơn đủ điều kiện / số đơn đủ điều kiện cùng kỳ. | VND/đơn | Tử số, mẫu số phải cùng tập đơn, cùng thời điểm và cách xử lý hoàn/hủy. |
| **Tỷ lệ phiên có chuyển đổi** | Số phiên đủ điều kiện có ít nhất một chuyển đổi / tổng số phiên đủ điều kiện. | % | “Phiên”, “chuyển đổi”, thời gian gán và dữ liệu tracking phải thống nhất. |

Ví dụ minh họa cho chỉ số tỷ lệ phiên có chuyển đổi: 150 phiên có ít nhất một đơn hợp lệ trong tổng 6.000 phiên đủ điều kiện cho kết quả:

\[
\text{Tỷ lệ chuyển đổi} = \frac{150}{6.000}\times100\%=2{,}5\%.
\]

Không thay tử số bằng **tổng số đơn** nếu một phiên có thể có nhiều đơn và định nghĩa đang đo **tỷ lệ phiên có chuyển đổi**. Một chỉ số có thể có nhiều định nghĩa hợp lệ cho những câu hỏi khác nhau; chúng cần **tên và mô tả phân biệt được**, không gộp âm thầm.

### 4.2. Ngữ cảnh đo là một phần của định nghĩa

Đối với cùng chỉ số, các bộ lọc và thời gian đo có thể làm thay đổi kết quả:

- **Phạm vi:** toàn công ty, cửa hàng, kênh online, nhóm khách hàng hoặc chiến dịch.
- **Kỳ đo:** ngày lịch, tuần theo ISO, tháng tài chính, 7 ngày trượt; múi giờ chốt.
- **Thời điểm ghi nhận:** ngày tạo đơn, ngày thanh toán, ngày giao, ngày ghi sổ.
- **Đối tượng hợp lệ:** trạng thái đơn, ngoại lệ nghiệp vụ, đơn test, khoản hoàn/huỷ.
- **Đơn vị và quy đổi:** VND hay triệu VND; nếu có nhiều tiền tệ cần nguồn và ngày tỷ giá thống nhất.
- **Phiên bản quy tắc:** thay đổi định nghĩa trong tương lai cần ngày hiệu lực và cách so sánh lịch sử.

Một chỉ số chỉ có “công thức toán học” nhưng thiếu các quy tắc này vẫn chưa đủ để hai nhóm tự tính ra cùng kết quả.

### 4.3. Giá trị thực tế khác với chất lượng dữ liệu

Hãy phân biệt **chỉ số nghiệp vụ giảm** với **dữ liệu đầu vào đến muộn**. Nếu dữ liệu cửa hàng A thiếu hai ngày, tổng doanh thu ghi nhận có thể thấp hơn thực tế. Nhóm BI cần hiển thị **thời điểm cập nhật, trạng thái hoàn tất và ngoại lệ dữ liệu** trước khi người dùng kết luận cửa hàng hoạt động kém.

Một giải pháp thực tế là có thêm các chỉ số kỹ thuật như tỷ lệ bản ghi cập nhật đúng hạn và tỷ lệ dữ liệu hợp lệ. Chúng có thể là KPI vận hành dữ liệu của nhóm BI, nhưng không nên trộn vào KPI doanh thu của bộ phận bán hàng.

## 5. KPI: chọn chỉ số trọng yếu gắn với kết quả kinh doanh

**KPI là một metric được chủ đích chọn làm tín hiệu đánh giá thành công** đối với một mục tiêu đã thống nhất. Số liệu hay được xem chưa chắc là KPI. Một KPI tốt có **mục đích kinh doanh**, **chủ chịu trách nhiệm**, **cách đo tin cậy**, **nhịp đánh giá**, **khả năng tác động** và **cách diễn giải hướng tốt/xấu**.

Ví dụ, mục tiêu của đội vận hành là “giảm giao trễ trong quý”. Tỷ lệ giao đúng hẹn có thể là KPI; số lượt đăng nhập vào dashboard giao hàng chỉ là chỉ số sử dụng sản phẩm, trừ khi việc sử dụng dashboard là một mục tiêu riêng cần đánh giá.

### 5.1. Chuỗi mục tiêu → KPI → hành động

| Thành phần | Ví dụ của đội giao hàng |
|---|---|
| Mục tiêu kinh doanh | Cải thiện tính đúng hẹn của giao hàng. |
| KPI | Tỷ lệ đơn giao đúng thời điểm cam kết. |
| Định nghĩa rút gọn | Số đơn trong tập đến hạn đã giao không trễ / tổng số đơn thuộc tập đến hạn hợp lệ. |
| Thời điểm/độ hạt | Đánh giá theo tuần; có thể xem theo vùng, đơn vị vận chuyển, loại đơn. |
| Người chịu trách nhiệm | Trưởng bộ phận vận hành giao hàng. |
| Quyết định cần hỗ trợ | Xác định tuyến hoặc đối tác cần điều chỉnh năng lực/xử lý sự cố. |
| Hành động | Rà soát đơn trễ, nguyên nhân và kế hoạch cải thiện; không quy lỗi chỉ từ tỷ lệ. |

Với ví dụ này, mẫu số phải xác định cùng tập **đơn có hạn giao nằm trong kỳ đã kết thúc**; đơn chưa đến hạn không được tự động tính là trễ, còn đơn đã đến hạn nhưng chưa giao cần được xử lý nhất quán theo quy tắc nghiệp vụ. Nếu chỉ tính trên **các đơn đã giao**, kết quả có thể đẹp giả tạo vì những đơn trễ chưa giao bị loại khỏi mẫu số.

### 5.2. Cách chọn KPI phù hợp

Có thể kiểm tra sáu câu hỏi:

1. **Liên quan mục tiêu:** KPI có phản ánh trực tiếp kết quả cần cải thiện không?
2. **Có thể tác động:** người chịu trách nhiệm có đòn bẩy thực tế để cải thiện không?
3. **Định nghĩa nhất quán:** các nhóm có tính được cùng con số với cùng dữ liệu không?
4. **Đến đúng hạn:** dữ liệu có sẵn trước cuộc họp hoặc thời điểm quyết định không?
5. **Tránh động cơ sai:** chạy theo KPI có thể khiến nhóm bỏ quên chất lượng, khách hàng hoặc chi phí khác không?
6. **Giải thích được:** khi KPI biến động, có dữ liệu thành phần để tìm nguyên nhân không?

KPI có thể là **kết quả sau cùng** (*lagging*, ví dụ doanh thu thuần đã chốt) hoặc **tín hiệu dẫn dắt** (*leading*, ví dụ tỷ lệ cơ hội bán hàng đủ điều kiện, nếu có cơ sở cho thấy liên hệ với kết quả). Không gán một chỉ số là “dẫn dắt” chỉ vì nó xuất hiện sớm hơn; mối liên hệ với kết quả cần được kiểm chứng.

### 5.3. KPI cần chiều đánh giá

Các chỉ số có hướng “tốt” khác nhau:

| Hướng đánh giá | Ví dụ | Diễn giải cần lưu ý |
|---|---|---|
| **Càng cao càng tốt** | Tỷ lệ giao đúng hẹn. | Cần kiểm tra đánh đổi với chi phí và chất lượng. |
| **Càng thấp càng tốt** | Tỷ lệ lỗi sản phẩm. | Giá trị 0 có thể là thật hoặc do không ghi nhận lỗi. |
| **Trong khoảng là tốt** | Tỷ lệ sử dụng công suất trong khoảng vận hành an toàn. | Vượt cao hay thấp đều có thể cần xử lý. |
| **So với kế hoạch** | Doanh thu đạt bao nhiêu phần trăm kế hoạch. | Phải thống nhất kế hoạch theo cùng phạm vi và kỳ đo. |

Không thể áp dụng chung quy tắc “chênh lệch dương là tốt” cho mọi KPI. Với tỷ lệ lỗi, tăng từ 1% lên 2% là xấu dù phép trừ cho số dương.

## 6. Mục tiêu (target): giá trị kỳ vọng theo một kỳ xác định

**Mục tiêu** là giá trị muốn đạt, có thể đặt cho một kỳ, vùng, đội, sản phẩm hoặc một phân khúc. Target thường là con số cụ thể, đôi khi là khoảng mong muốn; nó không tự động xuất hiện từ dữ liệu thực tế và phải có nguồn phê duyệt.

Với một KPI “càng cao càng tốt”, các phép đối chiếu thường dùng gồm:

```text
Chênh lệch tuyệt đối = Thực tế - Mục tiêu
Tỷ lệ hoàn thành (%) = Thực tế / Mục tiêu × 100
Chênh lệch theo % mục tiêu = (Thực tế - Mục tiêu) / Mục tiêu × 100
```

Chỉ dùng các phép chia khi **mục tiêu có mẫu số phù hợp và khác 0**. Với KPI “càng thấp càng tốt”, tỷ lệ `Thực tế / Mục tiêu` có thể vẫn hữu ích để so sánh nhưng **trên 100% thường là không đạt**; không được tô xanh theo cùng quy tắc với doanh thu. Nếu target bằng 0, âm hoặc là một khoảng, cần quy tắc riêng phù hợp với ý nghĩa nghiệp vụ.

### 6.1. Ba loại mục tiêu thường gặp

| Loại | Ví dụ | Điều cần chú ý |
|---|---|---|
| Giá trị tối thiểu | Doanh thu thuần tuần ≥ 150 triệu VND. | Có thể vượt mục tiêu; xác định cách đánh giá tăng trưởng và chất lượng. |
| Giá trị tối đa | Tỷ lệ lỗi sản phẩm ≤ 1%. | Giá trị thấp hơn là tốt; phải thống nhất tử số/mẫu số. |
| Khoảng mục tiêu | Mức sử dụng công suất từ 75% đến 85%. | Cả dưới 75% và trên 85% đều ngoài phạm vi mong muốn. |

Target có thể được lập theo ngân sách, năng lực, mùa vụ, kết quả lịch sử hoặc cam kết kinh doanh. Bài này không quy định một phương pháp lập kế hoạch duy nhất; điều cốt lõi là **truy vết được người chốt, phiên bản, ngày hiệu lực và giả định**. Target của tháng đã được duyệt không nên tự thay đổi theo giá trị thực tế để tránh “dời cột mốc” khi báo cáo kém.

### 6.2. Mục tiêu phải cùng độ hạt và thời gian với số thực tế

Ví dụ, doanh thu thực tế theo cửa hàng/tuần chỉ nên so với target theo **cùng cửa hàng và cùng tuần**. Nếu target được giao cho cả tháng, việc phân bổ đều cho bốn tuần có thể sai khi tháng có số ngày khác nhau hoặc nhu cầu biến động theo cuối tuần, lễ/tết. Nhóm BI cần dùng **kế hoạch phân bổ đã phê duyệt**, hoặc ghi rõ đây chỉ là một giả định nội suy.

Mục tiêu thường nằm trong bảng kế hoạch với độ hạt khác dữ liệu giao dịch. Nếu bảng target có một dòng mỗi cửa hàng/tuần còn bảng bán hàng có một dòng mỗi đơn, **join trực tiếp rồi cộng target theo từng đơn sẽ làm mục tiêu bị lặp**. Hãy tổng hợp hai phía về cùng mức so sánh hoặc thiết kế mô hình quan hệ phù hợp trước khi tính tỷ lệ hoàn thành.

## 7. Ngưỡng cảnh báo: điều kiện cần chú ý, không đồng nghĩa mục tiêu

**Ngưỡng cảnh báo** là ranh giới hoặc tổ hợp điều kiện để hệ thống phát hiện ngoại lệ và báo cho người phù hợp. Nó có thể dựa trên:

- **Giá trị tuyệt đối:** tồn khả dụng dưới 10 đơn vị cho mặt hàng đã chọn.
- **Độ lệch với mục tiêu:** hoàn thành dưới 95% target sau khi kỳ đo kết thúc.
- **Biến động:** số lỗi tăng quá mức đã thống nhất so với nền so sánh phù hợp.
- **Diễn biến kéo dài:** tỷ lệ lỗi vượt ngưỡng trong ba ngày liên tiếp.
- **Dữ liệu vận hành:** tệp cập nhật trễ hơn thời hạn hoặc tỷ lệ dòng lỗi vượt mức cho phép.

Ngưỡng cảnh báo không nhất thiết bằng target. **Target 100%** nghĩa là cần đạt kế hoạch; **ngưỡng 95%** có thể được chọn để tập trung rà soát các trường hợp lệch đáng kể. Giá trị 98% vẫn *không đạt target* nhưng có thể *chưa chạm mức cảnh báo*. Cần thể hiện hai thông tin riêng để không gây hiểu lầm rằng “không có cảnh báo” nghĩa là “đạt mục tiêu”.

### 7.1. Quy tắc cảnh báo phải có đủ điều kiện

Ví dụ minh họa, quy tắc cảnh báo doanh thu sau chốt tuần:

```text
KPI/chỉ số: Tỷ lệ hoàn thành doanh thu thuần theo cửa hàng - tuần
Điều kiện kiểm tra: Đã chốt tuần; dữ liệu bán hàng được xác nhận đủ
Ngưỡng: Tỷ lệ hoàn thành < 95%
Mức độ: Cần phân tích nguyên nhân
Đối tượng nhận: Trưởng vùng phụ trách cửa hàng
Hành động: Kiểm tra cấu phần doanh thu và lập phương án hỗ trợ tuần kế tiếp
Khử lặp: Một cảnh báo chính cho một cửa hàng/kỳ; cập nhật trạng thái khi được xử lý
Ngoại lệ: Target thiếu, bằng 0 hoặc dữ liệu chưa đủ -> báo trạng thái dữ liệu,
          không suy diễn thành cảnh báo doanh thu kém
```

**95% là ngưỡng giả định của tình huống học tập**, không phải khuyến nghị áp dụng mọi doanh nghiệp. Trưởng đơn vị kinh doanh và người chịu trách nhiệm dữ liệu phải phê duyệt tiêu chí phù hợp sau khi xem phân bố lịch sử và chi phí xử lý cảnh báo.

### 7.2. Cần phân biệt ngưỡng với thời điểm quyết định

Nếu chờ đến khi **chốt tuần** mới phát cảnh báo, nó chủ yếu giúp **phân tích tuần vừa qua và ra quyết định cho tuần tiếp theo**. Để can thiệp *trong tuần*, cần target lũy kế theo ngày hoặc mô hình dự báo kỳ vọng đã thống nhất; so doanh thu sáng thứ Hai với **toàn bộ target tuần** rồi báo “dưới 95%” sẽ gây báo động giả.

Khi triển khai quy tắc, cần cân nhắc:

| Vấn đề | Cách thiết kế |
|---|---|
| **Nhiễu và dao động quanh ngưỡng** | Có thể đòi hỏi nhiều kỳ liên tiếp hoặc dùng ngưỡng kích hoạt/giải trừ khác nhau (*hysteresis*), nếu nghiệp vụ đồng ý. |
| **Mẫu quá nhỏ** | Chỉ phát cảnh báo tỷ lệ khi số lượng quan sát đạt mức tối thiểu đã chốt; nếu chưa đủ thì hiển thị thiếu cơ sở. |
| **Mùa vụ** | So sánh với kế hoạch hoặc nền phù hợp theo ngày trong tuần, mùa vụ và chiến dịch. |
| **Dữ liệu đến chậm** | Có trạng thái dữ liệu trễ/chưa đủ riêng; không biến lỗi nguồn thành cảnh báo hiệu quả kinh doanh. |
| **Quá nhiều cảnh báo** | Gom theo chủ xử lý, tránh gửi trùng, lưu trạng thái đã xem/đang xử lý/đã đóng. |
| **Không ai hành động** | Chỉ định chủ nhận, hạn xử lý và bước tiếp theo; đo tỷ lệ cảnh báo có xử lý hữu ích. |

Một dashboard có thể dùng màu để thể hiện mức độ, nhưng **màu không thay thế văn bản giải thích và điều kiện tính**. Đặc biệt, trạng thái *chưa có dữ liệu* cần tách khỏi “đạt” và “không đạt”.

## 8. Ví dụ tính toán xuyên suốt: doanh thu hai cửa hàng

Giả sử một doanh nghiệp bán lẻ dùng **doanh thu thuần vận hành đã đối soát trong tuần** làm metric. Trưởng vùng chọn chỉ số này làm KPI đánh giá mức hoàn thành kế hoạch của từng cửa hàng. Dữ liệu sau đây là **giả định minh họa**, dùng đơn vị **triệu VND**, và ba cột doanh thu cùng tuân thủ một định nghĩa nghiệp vụ:

| Cửa hàng | Thực tế tuần này | Mục tiêu tuần này | Thực tế tuần trước |
|---|---:|---:|---:|
| A | 140 | 150 | 120 |
| B | 220 | 200 | 210 |
| **Toàn vùng** | **360** | **350** | **330** |

### 8.1. Tính kết quả và đối chiếu

Tỷ lệ hoàn thành mục tiêu = thực tế / mục tiêu × 100%. Tăng trưởng so tuần trước = (thực tế tuần này − thực tế tuần trước) / thực tế tuần trước × 100%, khi giá trị kỳ trước khác 0.

| Cửa hàng | Chênh lệch với mục tiêu | Hoàn thành mục tiêu | Tăng trưởng so tuần trước |
|---|---:|---:|---:|
| A | 140 − 150 = **−10 triệu** | 140 / 150 = **93,33%** | (140 − 120) / 120 = **16,67%** |
| B | 220 − 200 = **+20 triệu** | 220 / 200 = **110,00%** | (220 − 210) / 210 = **4,76%** |
| **Toàn vùng** | 360 − 350 = **+10 triệu** | 360 / 350 = **102,86%** | (360 − 330) / 330 = **9,09%** |

Diễn giải đúng:

- **A chưa đạt target** vì 93,33% thấp hơn 100%, dù doanh thu tăng 16,67% so tuần trước.
- **B vượt target** ở mức 110% và tăng nhẹ so tuần trước.
- **Toàn vùng vượt target** với 102,86%, nhưng kết quả này **không xóa đi** vấn đề cần xem xét ở A.

Nếu áp dụng ngưỡng sau chốt tuần **hoàn thành dưới 95%**, cửa hàng A phát cảnh báo “cần phân tích nguyên nhân”; cửa hàng B không. Cảnh báo này chưa chứng minh A vận hành kém: cần xem biến động sản phẩm, tồn kho, chương trình khuyến mãi và tính khả thi của target.

### 8.2. Không lấy trung bình đơn giản các tỷ lệ

Trung bình cộng tỷ lệ hoàn thành của A và B là `(93,33% + 110%)/2 ≈ 101,67%`. Con số này **không bằng** tỷ lệ hoàn thành toàn vùng, do target của hai cửa hàng khác nhau:

\[
\text{Tỷ lệ hoàn thành toàn vùng}
=\frac{140+220}{150+200}\times100\%
=102{,}86\%.
\]

Muốn tính đúng tỷ lệ ở cấp toàn vùng, phải **cộng doanh thu và target rồi mới chia**. Đây là phép trung bình có trọng số theo target, không phải trung bình không trọng số của hai tỷ lệ.

Quy tắc tương tự áp dụng cho tỷ lệ hoàn tất đơn, tỷ lệ chuyển đổi hoặc giá bán trung bình: trong phần lớn trường hợp phải lấy **tổng tử số chia tổng mẫu số đúng phạm vi**. Tuy nhiên phải kiểm tra các tập dữ liệu có trùng đối tượng hay không; ví dụ người dùng duy nhất trên hai kênh không thể tự động cộng nếu một người xuất hiện ở cả hai kênh.

### 8.3. Một bảng điều khiển cần hiển thị gì?

Với mục tiêu giúp trưởng vùng quyết định nơi cần kiểm tra sau mỗi kỳ, một thiết kế tối thiểu có thể gồm:

| Thành phần | Giá trị minh họa | Công dụng quyết định |
|---|---|---|
| Số đo/thực tế | 140 triệu VND của A | Biết quy mô thực tế trong kỳ. |
| Metric/KPI | Doanh thu thuần vận hành theo định nghĩa chung | So sánh nhất quán giữa các cửa hàng. |
| Target | 150 triệu VND cho A/tuần | Biết kỳ vọng đã duyệt. |
| Mức hoàn thành | 93,33% | Đánh giá đạt hay chưa đạt. |
| Ngưỡng cảnh báo | Dưới 95% sau chốt tuần | Kích hoạt kiểm tra sâu cho A. |
| Trạng thái dữ liệu | Đã đối soát; thời điểm chốt cụ thể | Biết có thể tin cậy để ra quyết định hay không. |
| Bước tiếp theo | Trưởng vùng rà soát A, xác minh nguyên nhân | Biến phát hiện thành hành động có người sở hữu. |

Chỉ tô màu một con số `93,33%` mà không ghi KPI, target, ngưỡng, kỳ và người xử lý sẽ khiến thông tin khó sử dụng, nhất là khi các kỳ có target khác nhau.

## 9. Viết một định nghĩa chỉ số dùng chung cho Excel, Power BI, Tableau, Looker

Một **từ điển chỉ số** (*metric dictionary*) giúp ngăn các nhóm tạo nhiều “phiên bản sự thật” khi làm báo cáo trên các công cụ khác nhau. Dưới đây là mẫu rút gọn cho chỉ số của tình huống trên:

| Trường định nghĩa | Ví dụ điền |
|---|---|
| Mã và tên | `NET_SALES_WEEKLY` — Doanh thu thuần vận hành theo tuần. |
| Mục đích | Đánh giá mức thực hiện kế hoạch doanh thu tại từng cửa hàng. |
| Vai trò | Metric được chọn làm KPI cho trưởng vùng. |
| Đơn vị/định dạng | VND; giao diện có thể trình bày triệu VND, làm tròn khi hiển thị. |
| Độ hạt so sánh | Một cửa hàng × một tuần kinh doanh. |
| Công thức nghiệp vụ | Tổng các khoản doanh thu bán hàng hợp lệ đã điều chỉnh chiết khấu/hoàn theo chính sách ghi nhận được phê duyệt. |
| Bộ lọc và loại trừ | Đơn thử nghiệm, đơn hủy và khoản điều chỉnh được xử lý theo quy tắc có văn bản; không suy diễn từ tên trạng thái. |
| Nguồn và thời điểm | Hệ thống bán hàng và luồng điều chỉnh; thời điểm chốt/đối soát tuần được công bố. |
| Chiều phân tích | Tuần, vùng, cửa hàng, kênh; sản phẩm nếu phép phân bổ được thống nhất. |
| Target | Mục tiêu doanh thu đã duyệt theo cửa hàng/tuần; có phiên bản và ngày hiệu lực. |
| Chiều đánh giá | Càng cao càng tốt trong phạm vi kế hoạch, có kiểm tra đánh đổi khác nếu cần. |
| Quy tắc cảnh báo | Sau chốt, hoàn thành dưới 95%; target không hợp lệ hoặc dữ liệu thiếu phải gắn trạng thái khác. |
| Người sở hữu | Trưởng vùng xác nhận KPI và ngưỡng; chủ dữ liệu xác nhận định nghĩa; BI triển khai tính toán. |
| Kiểm thử | A = 140/150 = 93,33%, B = 220/200 = 110%, toàn vùng = 360/350 = 102,86%. |
| Quản lý thay đổi | Ghi mã phiên bản, ngày phê duyệt và ảnh hưởng đến báo cáo lịch sử. |

### 9.1. Phân tách công thức và hiển thị

Có thể hình dung phép tính logic như sau (mô tả nghiệp vụ, không phụ thuộc một cú pháp công cụ):

```text
ActualNetSales = SUM(NetSalesAmount của các giao dịch hợp lệ trong kỳ)
PlannedNetSales = TARGET đã duyệt ở cùng cửa hàng và cùng kỳ

if ActualNetSales chưa đầy đủ hoặc PlannedNetSales không hợp lệ:
    Attainment = không xác định; trạng thái = cần kiểm tra dữ liệu/kế hoạch
else:
    Attainment = ActualNetSales / PlannedNetSales
    MeetsTarget = Attainment >= 1.00
    NeedsReview = dữ liệu đã chốt AND Attainment < 0.95
```

Trong Excel, logic có thể được xây từ bảng dữ liệu và công thức có điều kiện; trong Power BI bằng model và DAX; trong Tableau hoặc Looker bằng semantic layer/các trường tính toán tương ứng. **Cách triển khai có thể khác**, nhưng tên KPI, tập bản ghi hợp lệ, độ hạt, cách tính target và quy tắc cảnh báo cần được đối soát để cùng bộ dữ liệu mẫu cho cùng kết quả.

### 9.2. Kiểm thử trước khi công bố

Một bộ kiểm thử nhỏ nên chứa tối thiểu:

1. **Trường hợp bình thường:** một cửa hàng đạt target, một cửa hàng không đạt.
2. **Trường hợp cộng gộp:** tổng vùng tính bằng tổng tử số/tổng mẫu số, không lấy trung bình các phần trăm.
3. **Trường hợp target lỗi:** không có kế hoạch, kế hoạch bằng 0 hoặc bị lặp do join.
4. **Trường hợp dữ liệu muộn:** chưa đủ ngày/kỳ hoặc chưa đối soát; không kết luận bằng số thiếu.
5. **Trường hợp thời gian:** đầu/cuối kỳ, thay đổi lịch tuần, múi giờ và ngày chốt.
6. **Trường hợp phân quyền:** người dùng chỉ xem phần dữ liệu được phép và vẫn nhận đúng target tương ứng.

Để kiểm thử có ý nghĩa, nghiệp vụ phải xác nhận **kết quả kỳ vọng độc lập** với báo cáo đang xây; không chỉ chụp lại kết quả của chính công thức trong dashboard rồi coi là đúng.

## 10. Những lỗi phổ biến và cách phát hiện

| Nhầm lẫn | Biểu hiện | Cách sửa |
|---|---|---|
| Gọi mọi chỉ số là KPI | Dashboard có hàng chục “KPI” nhưng không ai chịu trách nhiệm. | Chỉ chọn vài metric gắn với mục tiêu/đơn vị chịu trách nhiệm rõ ràng. |
| Nhầm target với ngưỡng | 98% được coi là đạt vì cảnh báo chỉ bật dưới 95%. | Hiển thị độc lập trạng thái **đạt mục tiêu** và **cần cảnh báo**. |
| Không chốt chiều đánh giá | Tỷ lệ lỗi tăng được tô xanh như doanh thu tăng. | Khai báo chiều tốt/xấu, khoảng mục tiêu và quy tắc màu. |
| Lấy trung bình phần trăm | Tỷ lệ toàn vùng khác tỷ lệ tổng tử số/tổng mẫu số. | Tổng hợp dữ liệu thành phần trước khi chia. |
| Cộng số đo dạng tồn kho theo ngày | “Tồn tháng” tăng vô lý do cộng tồn mỗi ngày. | Dùng giá trị ảnh chụp phù hợp hoặc chỉ số tồn bình quân được định nghĩa. |
| Join target vào từng giao dịch | Target tổng bị nhân theo số dòng đơn hàng. | Đưa hai tập về cùng độ hạt hoặc xử lý bằng mô hình quan hệ đúng. |
| So hai kỳ lệch phạm vi | Doanh thu tuần này so với target tháng hoặc có cửa hàng mới khác phạm vi. | Ghi rõ kỳ, tập đối tượng và phương pháp quy đổi/phân bổ. |
| Biến dữ liệu trễ thành cảnh báo hiệu suất | Cửa hàng bị đánh giá kém khi nguồn thiếu. | Cảnh báo chất lượng dữ liệu riêng trước khi kết luận KPI. |
| Dùng một ngưỡng không xét mẫu/dao động | Nhiều cảnh báo giả, người dùng bỏ qua. | Xác nhận quy tắc tối thiểu mẫu, độ kéo dài và ngưỡng theo bối cảnh. |
| Đổi công thức mà không lưu phiên bản | Số lịch sử thay đổi không giải thích được. | Quản lý định nghĩa, ngày hiệu lực và báo cáo ảnh hưởng. |

## 11. Bài tập vận dụng

**Tình huống độc lập:** Bộ phận vận hành của một sàn thương mại điện tử đặt mục tiêu nâng tỷ lệ đơn giao đúng hẹn. Trong tuần đã kết thúc, có **1.000 đơn đủ điều kiện đến hạn**, trong đó **930 đơn giao đúng hoặc trước thời hạn cam kết**. Bộ phận đã phê duyệt **target tỷ lệ giao đúng hẹn ít nhất 96%** và **ngưỡng yêu cầu điều tra dưới 94%**. Giả sử tất cả 1.000 đơn đã được kiểm tra tình trạng, không trùng lặp và không có dữ liệu thiếu.

Hãy thực hiện:

1. Xác định số đo, metric, KPI, target và ngưỡng cảnh báo trong tình huống.
2. Tính tỷ lệ giao đúng hẹn, mức lệch so với target theo **điểm phần trăm** và kết luận đạt/chưa đạt.
3. Kiểm tra quy tắc cảnh báo có được kích hoạt không, và ai cần thực hiện bước tiếp theo.
4. Giả sử 60 đơn trong mẫu số bị ghi lặp do lỗi tích hợp, hãy cho biết vì sao không nên tiếp tục dùng tỷ lệ vừa tính để đánh giá.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Số đo:** 1.000 đơn đủ điều kiện đến hạn, 930 đơn đúng hẹn. **Metric:** tỷ lệ giao đúng hẹn với mẫu số là tập đơn đủ điều kiện đến hạn trong kỳ. **KPI:** chính metric này khi được bộ phận vận hành chọn để đánh giá mục tiêu cải thiện giao hàng. **Target:** ≥ 96%. **Ngưỡng cảnh báo:** dưới 94%.
- **Giá trị thực tế:** `930 / 1.000 × 100% = 93%`. **Chênh so target:** `93% − 96% = −3 điểm phần trăm`; chưa đạt target. Không viết “giảm 3%” nếu đang muốn biểu diễn **3 điểm phần trăm**.
- **Cảnh báo:** 93% dưới 94%, nên kích hoạt điều tra theo quy tắc đã duyệt; trưởng vận hành hoặc chủ KPI được chỉ định kiểm tra nhóm đơn trễ, nguyên nhân và hành động cải thiện.
- **Dữ liệu bị lặp:** mẫu số và có thể cả tử số không còn biểu thị một tập đơn duy nhất. Phải làm sạch/đối soát và tính lại, không suy đoán kết quả bằng cách trừ 60 ở một bên nếu chưa biết 60 bản ghi lặp thuộc nhóm nào.

</details>

## 12. Ghi nhớ để triển khai báo cáo đáng tin cậy

Hãy luôn xác nhận theo đúng thứ tự câu hỏi: **“Đang đo gì?”** (số đo) → **“Định nghĩa phép đo ra sao?”** (metric) → **“Nó có phải chỉ số trọng yếu của mục tiêu này không?”** (KPI) → **“Cần đạt mức nào trong kỳ nào?”** (target) → **“Khi nào ai phải xem xét hoặc hành động?”** (ngưỡng cảnh báo). Một báo cáo BI sử dụng tốt phải giữ được mối liên hệ này, đồng thời trình bày rõ kỳ tính, đơn vị, chất lượng dữ liệu và trách nhiệm xử lý.
