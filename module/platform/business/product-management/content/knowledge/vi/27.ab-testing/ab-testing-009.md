# Diễn giải khoảng tin cậy, ý nghĩa thống kê và ý nghĩa kinh doanh

> **Trọng tâm bài học:** Đọc đồng thời độ lớn tác động, khoảng tin cậy và ngưỡng giá trị để chuyển kết quả A/B thành quyết định sản phẩm có căn cứ. **Nguyên tắc cốt lõi:** Có ý nghĩa thống kê không đồng nghĩa đáng triển khai; chỉ quyết định sau khi kiểm tra tính hợp lệ, giá trị kinh doanh và chỉ số bảo vệ theo quy tắc đã định trước.

## Mục tiêu học tập

- Tính và phân biệt chênh lệch tuyệt đối theo điểm phần trăm với mức tăng tương đối.
- Diễn giải đúng khoảng tin cậy 95% và p-value, đồng thời bác bỏ các cách đọc thành xác suất “B thắng”.
- Đối chiếu cả khoảng tác động với 0, điểm hòa vốn và ngưỡng kinh doanh để phân loại kết quả.
- Chuyển khoảng tác động sang khoảng lợi ích ròng có điều kiện, nêu rõ các giả định còn cố định.
- Viết biên bản quyết định có điều kiện bảo vệ, nhánh chưa đủ bằng chứng và hành động tiếp theo không làm sai kế hoạch phân tích.

Một thử nghiệm A/B có thể cho kết quả “có ý nghĩa thống kê” nhưng vẫn không đáng triển khai. Ngược lại, kết quả chưa có ý nghĩa thống kê có thể đang che giấu cả một cơ hội lớn lẫn một rủi ro lớn. Người làm quản lý sản phẩm cần đọc được cả **độ lớn tác động, mức bất định và giá trị của quyết định**, thay vì chỉ nhìn màu xanh của công cụ thử nghiệm.

Bài học này tập trung vào cách chuyển kết quả thử nghiệm thành quyết định sản phẩm: giả thuyết nào được dữ liệu hỗ trợ, điều gì còn chưa rõ, lợi ích có đủ bù chi phí không và nên đưa kết quả vào lộ trình như thế nào. Tất cả số liệu tình huống bên dưới là dữ liệu giả định để học, không phải kết quả của một sản phẩm thực tế.

## Từ giả thuyết sản phẩm đến đại lượng cần diễn giải

Giả sử một nhóm thương mại điện tử muốn giảm khó khăn ở bước thanh toán. Nhóm thử nghiệm giao diện hiện tại A với giao diện mới B.

Giả thuyết sản phẩm:

> Làm rõ tổng tiền và phí giao hàng trước khi xác nhận giúp nhiều người hoàn tất thanh toán hơn, mà không làm tăng hoàn tiền hoặc chi phí phục vụ quá mức.

Để diễn giải kết quả, cần chốt trước:

- **Đối tượng:** người dùng đủ điều kiện vào thử nghiệm, không chỉ người đã mua hàng.
- **Đơn vị phân nhóm:** người dùng; cùng một người được giữ ở cùng một biến thể.
- **Kết quả chính:** mỗi người có hoặc không có ít nhất một đơn thanh toán thành công trong cửa sổ theo dõi đã định trước.
- **Đại lượng tác động:** chênh lệch tỷ lệ chuyển đổi giữa B và A, tính theo điểm phần trăm.
- **Thời điểm phân tích:** sau khi đạt kế hoạch mẫu, thời lượng và cửa sổ theo dõi, không dừng tùy ý khi thấy kết quả thuận lợi.
- **Chỉ số bảo vệ:** chẳng hạn tỷ lệ hoàn tiền và lỗi thanh toán, với giới hạn chấp nhận được đã định trước.

Chỉ số chính trả lời về một kết quả cụ thể. Nó không tự chứng minh giao diện được yêu thích hơn, tăng giữ chân dài hạn hay cải thiện định vị sản phẩm.

Ký hiệu:

```text
pA = xác suất chuyển đổi của người dùng thuộc nhóm A
pB = xác suất chuyển đổi của người dùng thuộc nhóm B
Δ  = pB − pA: tác động thật cần ước lượng
Δ̂  = tỷ lệ chuyển đổi quan sát ở B − tỷ lệ quan sát ở A
```

Trong bài này, Δ dương là tốt cho chuyển đổi. Với thời gian tải trang hoặc tỷ lệ lỗi, chiều tốt có thể ngược lại, nên không được áp dụng máy móc quy tắc “dương là thắng”.

## Đọc độ lớn tác động trước khi đọc p-value

Kết quả giả định sau khi kết thúc thử nghiệm đúng kế hoạch:

| Đại lượng | A: hiện tại | B: giao diện mới |
|---|---:|---:|
| Người dùng được phân vào nhóm và đủ điều kiện phân tích | 20.000 | 20.000 |
| Người có ít nhất một thanh toán thành công | 2.000 | 2.160 |
| Tỷ lệ chuyển đổi | 10,0% | 10,8% |

Tác động tuyệt đối:

```text
Δ̂ = 10,8% − 10,0% = +0,8 điểm phần trăm
```

Tác động tương đối:

```text
Uplift tương đối = (10,8% − 10,0%) / 10,0% = +8%
```

Hai cách nói này cùng mô tả một ước lượng nhưng không cùng đơn vị:

- **+0,8 điểm phần trăm:** tỷ lệ tăng từ 10,0% lên 10,8%.
- **+8% tương đối:** mức tăng bằng 8% tỷ lệ ban đầu.
- **+8 điểm phần trăm:** sẽ là từ 10,0% lên 18,0%, hoàn toàn khác dữ liệu trên.

Trong một triệu lượt xem, +8% tương đối có thể nghe rất lớn. Tuy nhiên, nếu tỷ lệ gốc rất nhỏ thì số chuyển đổi tăng thêm vẫn có thể thấp. Khi báo cáo, nên đưa cả tỷ lệ gốc, tác động tuyệt đối và tác động tương đối.

Không dùng riêng “B tốt hơn 8%” vì người đọc không biết đó là điểm phần trăm, phần trăm tương đối, hay một mức tăng đã chắc chắn đạt được.

## Khoảng tin cậy cho biết điều gì?

### Một ước lượng điểm không đủ để ra quyết định

Nếu thực hiện lại thử nghiệm trên một tập người dùng ngẫu nhiên khác, tỷ lệ quan sát có thể thay đổi. Chênh lệch +0,8 điểm phần trăm là ước lượng từ một mẫu, không phải con số thật được biết chính xác.

Khoảng tin cậy biểu diễn mức bất định do lấy mẫu theo một phương pháp thống kê nhất định. Với ví dụ trên, một khoảng tin cậy 95% xấp xỉ cho Δ là:

```text
Tác động ước lượng: +0,80 điểm phần trăm
Khoảng tin cậy 95%: [+0,20; +1,40] điểm phần trăm
```

Cách đọc hữu ích cho công việc:

> Dữ liệu cho thấy tác động dương. Tuy nhiên, với phương pháp và giả định phân tích đã dùng, dữ liệu vẫn tương thích với tác động nhỏ khoảng +0,20 điểm phần trăm hoặc lớn khoảng +1,40 điểm phần trăm.

“Tương thích” không có nghĩa mọi giá trị trong khoảng có xác suất như nhau, cũng không có nghĩa mọi giá trị ngoài khoảng đều bất khả thi.

### Ý nghĩa chính xác của mức 95%

Trong cách tiếp cận tần suất, nếu lặp lại toàn bộ quy trình lấy mẫu và dựng khoảng rất nhiều lần dưới các giả định đúng, khoảng 95% các khoảng được dựng theo phương pháp đó sẽ chứa tác động thật. Khoảng cụ thể đã tính được hoặc chứa tác động thật, hoặc không; tác động thật không trở thành một biến ngẫu nhiên chỉ vì đã dựng khoảng.

Vì vậy, không diễn giải khoảng tin cậy tần suất thành:

- “Có 95% xác suất tác động thật nằm trong khoảng này.”
- “95% người dùng sẽ tăng chuyển đổi từ 0,20 đến 1,40 điểm phần trăm.”
- “95% các lần triển khai sau sẽ cho kết quả trong khoảng này.”
- “Có 95% xác suất B thắng A.”

Phát biểu xác suất về tham số cần một khuôn khổ khác, chẳng hạn phân tích Bayes với mô hình và phân bố tiên nghiệm được nêu rõ. Không đổi tên khoảng tin cậy thành khoảng xác suất để làm báo cáo dễ nghe hơn.

### Khoảng được tính như thế nào trong ví dụ?

Với hai nhóm người dùng độc lập, mỗi người có một kết quả nhị phân và số lượng thành công, không thành công đều lớn, có thể minh họa bằng xấp xỉ chuẩn:

```text
SE(Δ̂) ≈ √[p̂A(1 − p̂A)/nA + p̂B(1 − p̂B)/nB]
        ≈ 0,003052 theo thang tỷ lệ
        ≈ 0,3052 điểm phần trăm

Khoảng 95% ≈ Δ̂ ± 1,96 × SE
            ≈ 0,80 ± 0,60 điểm phần trăm
            ≈ [+0,20; +1,40] điểm phần trăm
```

Đây là khoảng Wald xấp xỉ để hiểu cơ chế, không phải công thức phù hợp cho mọi thử nghiệm. Khi mẫu nhỏ, sự kiện hiếm hoặc tỷ lệ gần 0 hay 1, cần phương pháp thích hợp hơn cho chênh lệch tỷ lệ. Nếu phân nhóm theo cửa hàng, hộ gia đình hoặc doanh nghiệp, phải tính đến cấu trúc cụm; không coi mọi dòng sự kiện là một quan sát độc lập.

Với doanh thu trên người dùng, dữ liệu thường lệch và có ngoại lệ lớn. Công thức cho tỷ lệ nhị phân ở trên không áp dụng trực tiếp. Người quản lý sản phẩm cần biết công cụ đang dùng đại lượng và phương pháp nào, không nhất thiết tự thay thế nhà phân tích bằng một bảng tính.

### Độ rộng khoảng quan trọng không kém vị trí khoảng

- **Khoảng hẹp:** ước lượng chính xác hơn theo mô hình phân tích, nhưng vẫn có thể chính xác quanh một tác động quá nhỏ để đáng làm.
- **Khoảng rộng:** còn nhiều tác động rất khác nhau tương thích với dữ liệu; khó quyết định hơn.
- **Khoảng lệch về phía có lợi:** hỗ trợ tác động tích cực, nhưng phải so với ngưỡng kinh doanh và rủi ro.

Khi các điều kiện khác giữ nguyên, tăng cỡ mẫu thường làm sai số chuẩn giảm xấp xỉ theo căn bậc hai của cỡ mẫu. Muốn giảm một nửa độ rộng khoảng có thể cần khoảng bốn lần số quan sát độc lập. Đây là đánh đổi về thời gian và chi phí cơ hội, không phải lý do mặc định để kéo dài mọi thử nghiệm.

Khoảng hẹp không sửa được lỗi ghi nhận chuyển đổi, sai lệch phân nhóm hoặc chọn đối tượng sau khi đã chịu tác động của B.

## Ý nghĩa thống kê trả lời câu hỏi nào?

### Giả thuyết không và p-value

Một kiểm định hai phía thường đặt:

```text
H0: Δ = 0
H1: Δ ≠ 0
Mức ý nghĩa α = 0,05, được chọn trước khi xem kết quả
```

P-value là xác suất, **nếu H0 và các giả định phân tích đúng**, thu được thống kê kiểm định ít nhất cực đoan như kết quả đã quan sát. Với kiểm định hai phía, tính cả hai hướng khác biệt theo quy tắc của kiểm định.

Trong ví dụ thanh toán, kiểm định z hai tỷ lệ dùng ước lượng gộp dưới H0 cho p-value xấp xỉ **0,009**. Với α = 0,05, nhóm có thể bác bỏ H0 theo kế hoạch phân tích này.

Điều đó không có nghĩa:

- Xác suất H0 đúng là 0,9%.
- Có 99,1% xác suất B tốt hơn.
- Chỉ có 0,9% khả năng kết quả là do ngẫu nhiên, theo nghĩa bao trùm mọi nguyên nhân.
- Có 99,1% khả năng lần thử tiếp theo cũng thành công.
- Lợi ích kinh doanh chắc chắn dương.

P-value không đo độ lớn tác động và không đưa ra xác suất trực tiếp cho một quyết định triển khai.

### Mức ý nghĩa là đặc tính của quy trình

Với một kiểm định hợp lệ ở α = 0,05, khi H0 đúng và lặp lại quy trình nhiều lần, tỷ lệ bác bỏ sai H0 được kiểm soát ở mức tương ứng. Đây là rủi ro sai lầm loại I của quy trình, không phải xác suất “kết luận hiện tại sai 5%”.

Nếu xem kết quả mỗi ngày rồi dừng ngay khi p < 0,05, quy trình đã khác kiểm định một lần ở cuối kỳ. Nếu chọn kết quả đẹp nhất trong hàng chục chỉ số, phân khúc hoặc biến thể mà không hiệu chỉnh, rủi ro kết luận sai cũng không còn được mô tả bởi mức 5% ban đầu.

Kiểm định một phía có thể hợp lý cho một câu hỏi và hướng tác động đã xác định trước. Không chuyển từ hai phía sang một phía sau khi thấy kết quả để đạt ngưỡng.

### Liên hệ giữa khoảng tin cậy và kiểm định

Với khoảng tin cậy hai phía 95% và kiểm định hai phía α = 0,05 **được xây dựng tương ứng bằng cùng một phương pháp**, việc khoảng không chứa 0 tương đương với việc bác bỏ H0: Δ = 0.

Trong thực tế, công cụ có thể dùng phương pháp khác nhau cho khoảng và p-value, nên có thể thấy chênh lệch nhỏ gần ngưỡng. Ví dụ trong bài dùng khoảng Wald không gộp và kiểm định z gộp để minh họa; hai kết quả cùng hỗ trợ kết luận dương nhưng không phải cặp đảo ngược chính xác trong mọi bộ dữ liệu.

Không so hai khoảng tin cậy riêng của tỷ lệ A và B rồi suy ra kết luận bằng cách nhìn chúng có chồng lấp hay không. Cần khoảng cho **chênh lệch B − A**, hoặc phép kiểm định đúng cho chênh lệch đó.

Một p-value 0,049 và một p-value 0,051 không tạo thành hai thế giới sản phẩm trái ngược. Cần nhìn thêm ước lượng, khoảng tin cậy, thiết kế thử nghiệm và hậu quả của quyết định.

## Chưa có ý nghĩa thống kê không đồng nghĩa “không có tác động”

Giả sử tác động quan sát là +0,3 điểm phần trăm với khoảng 95% từ −0,4 đến +1,0 điểm phần trăm. Khoảng chứa 0 nên chưa bác bỏ H0 theo kiểm định tương ứng, nhưng cũng chứa cả:

- Tác động âm đáng quan tâm.
- Gần như không có tác động.
- Tác động dương có thể đáng đầu tư.

Kết luận phù hợp là **chưa đủ rõ để phân biệt các khả năng quan trọng đối với quyết định**, không phải “hai giao diện giống nhau”.

Ngược lại, nếu khoảng rất hẹp, chẳng hạn [−0,10; +0,15] điểm phần trăm, trong khi chỉ mức tăng từ +0,60 điểm phần trăm mới đáng làm, thì dữ liệu đã giúp loại trừ mức cải thiện tối thiểu mong muốn theo độ tin cậy và phương pháp đang dùng. Đây là thông tin có giá trị dù p-value không nhỏ.

Muốn khẳng định tương đương thực tế, cần xác định trước một vùng chênh lệch đủ nhỏ để coi là không đáng kể và dùng phương pháp kiểm định tương đương phù hợp. Muốn khẳng định không kém hơn, cần một biên không kém hơn được chấp nhận trước. Không dùng “p > 0,05” thay cho hai mục tiêu này.

Công suất kiểm định và cỡ mẫu được lên kế hoạch để có khả năng phát hiện một tác động mục tiêu. Mức tác động tối thiểu có thể phát hiện theo thiết kế, thường gọi là MDE, không tự động là ngưỡng tác động tối thiểu đáng triển khai. Một công cụ có thể phát hiện rất tốt mức tăng không đủ trả chi phí vận hành.

## Ý nghĩa kinh doanh bắt đầu từ một ngưỡng cụ thể

### Chuyển tác động sang kết quả kinh tế

Tiếp tục ví dụ thanh toán, giả sử nhóm có các giả định phục vụ quyết định:

| Đầu vào | Giá trị giả định |
|---|---:|
| Người dùng đủ điều kiện mỗi tháng sau khi triển khai toàn bộ | 100.000 |
| Lợi nhuận đóng góp trung bình cho mỗi người chuyển đổi tăng thêm | 30.000 đồng |
| Chi phí vận hành tăng thêm của phương án B | 12.000.000 đồng/tháng |
| Lợi ích ròng tối thiểu nhóm muốn đạt | 6.000.000 đồng/tháng |

Trong mô hình đơn giản này, 30.000 đồng đã trừ các chi phí biến đổi liên quan đến một chuyển đổi; 12 triệu đồng là chi phí tăng thêm riêng khi duy trì B. Không tính cùng một chi phí hai lần.

```text
Chuyển đổi tăng thêm/tháng = người dùng đủ điều kiện × Δ

Lợi nhuận đóng góp tăng thêm/tháng
    = người dùng đủ điều kiện × Δ × 30.000 đồng

Lợi ích ròng/tháng
    = lợi nhuận đóng góp tăng thêm − 12.000.000 đồng
```

Với ước lượng Δ̂ = 0,008:

```text
Chuyển đổi tăng thêm ≈ 100.000 × 0,008 = 800 người/tháng
Lợi nhuận đóng góp tăng thêm ≈ 800 × 30.000 = 24 triệu đồng/tháng
Lợi ích ròng ≈ 24 − 12 = 12 triệu đồng/tháng
```

Ước lượng điểm trông hấp dẫn. Nhưng quyết định chỉ nhìn 12 triệu đồng đã bỏ qua bất định của tác động.

### Điểm hòa vốn khác với ngưỡng đáng đầu tư

Để hòa vốn về chi phí tăng thêm:

```text
Δ_hòa_vốn = 12.000.000 / (100.000 × 30.000)
           = 0,004 = +0,40 điểm phần trăm
```

Để đạt thêm ít nhất 6 triệu đồng lợi ích ròng mỗi tháng:

```text
δ_kinh_doanh = (12.000.000 + 6.000.000) / (100.000 × 30.000)
             = 0,006 = +0,60 điểm phần trăm
```

Nhóm có thể dùng +0,60 điểm phần trăm làm ngưỡng tác động tối thiểu đáng triển khai trong tình huống này. Ngưỡng phải phản ánh chi phí, lựa chọn thay thế, rủi ro và mục tiêu sản phẩm, không được chọn lại sau khi thấy khoảng tin cậy.

Chi phí phát triển đã chi là chi phí chìm trong quyết định tiếp tục hay không tại thời điểm hiện tại. Khi đánh giá toàn bộ khoản đầu tư hoặc lựa chọn dự án từ đầu, vẫn phải tính chi phí phát triển và thời gian thu hồi vốn thích hợp. Hai câu hỏi kinh tế này không nên bị trộn lẫn.

### Đưa cả khoảng tác động vào mô hình kinh tế

Ánh xạ khoảng tác động đã làm tròn [+0,20; +1,40] điểm phần trăm qua cùng mô hình:

| Kịch bản tác động | Người chuyển đổi tăng thêm/tháng | Lợi nhuận đóng góp tăng thêm | Lợi ích ròng sau chi phí 12 triệu |
|---|---:|---:|---:|
| Cận dưới, khoảng +0,20 điểm phần trăm | Khoảng 200 | Khoảng 6 triệu đồng | Khoảng −6 triệu đồng |
| Ước lượng điểm, +0,80 điểm phần trăm | 800 | 24 triệu đồng | 12 triệu đồng |
| Cận trên, khoảng +1,40 điểm phần trăm | Khoảng 1.400 | Khoảng 42 triệu đồng | Khoảng 30 triệu đồng |

Đây không phải ba kịch bản có xác suất bằng nhau. Cận dưới cũng không phải trường hợp xấu nhất tuyệt đối.

Nếu coi lượng người dùng, lợi nhuận trên chuyển đổi, chi phí và khả năng chuyển tác động từ thử nghiệm sang triển khai là cố định, phép biến đổi này cho một khoảng bất định do riêng ước lượng Δ. Trong thực tế, các đầu vào kinh doanh cũng bất định, nên bảng không phải khoảng dự báo đầy đủ cho lợi nhuận tháng tới.

Các giả định cần kiểm tra gồm:

- Đối tượng sau triển khai có giống đối tượng thử nghiệm không?
- Người chuyển đổi tăng thêm có cùng mức lợi nhuận đóng góp không?
- Có giảm giá, hoàn tiền hoặc chi phí hỗ trợ chưa được tính không?
- Tác động có bền sau hiệu ứng mới lạ hay thay đổi mùa vụ không?
- Giới hạn tồn kho hoặc năng lực phục vụ có làm lợi ích không còn tăng tuyến tính không?

### Kết luận đúng cho ví dụ chính

Khoảng [+0,20; +1,40] nằm hoàn toàn trên 0 nhưng vẫn đi qua ngưỡng kinh doanh +0,60 điểm phần trăm và mức hòa vốn +0,40 điểm phần trăm.

Vì vậy:

1. Có bằng chứng thống kê về tác động chuyển đổi dương theo phép phân tích đã định.
2. Ước lượng điểm vượt ngưỡng kinh doanh.
3. Chưa có mức chắc chắn tương ứng rằng tác động vượt ngưỡng kinh doanh; dải tác động còn tương thích bao gồm cả mức không đủ hòa vốn.
4. Chưa thể kết luận triển khai toàn bộ chỉ từ p-value 0,009.

Nếu tiêu chuẩn quyết định đã định trước yêu cầu cận dưới của khoảng phù hợp vượt +0,60 điểm phần trăm, thử nghiệm chưa đạt tiêu chuẩn đó. Một kiểm định nhằm chứng minh Δ > 0,60 điểm phần trăm là câu hỏi khác với kiểm định Δ = 0. Mức ý nghĩa, hướng kiểm định và cách xử lý nhiều mục tiêu phải được thiết kế tương ứng, không chọn lại sau khi xem kết quả.

Một nhóm chấp nhận rủi ro cao hơn có thể vẫn triển khai tăng dần nếu thay đổi dễ đảo ngược, chi phí cơ hội thấp và chỉ số bảo vệ đạt yêu cầu. Đây là lựa chọn chính sách kinh doanh dưới bất định, không phải bằng chứng rằng tác động đã chắc chắn vượt ngưỡng.

## Đọc kết quả theo cả 0 và ngưỡng kinh doanh

Giả sử chỉ số càng cao càng tốt, ngưỡng đáng triển khai là +0,60 điểm phần trăm và các khoảng sau là khoảng 95% thích hợp cho từng thử nghiệm độc lập. Bảng minh họa không phải nhiều kết quả để chọn người thắng trong cùng một thử nghiệm.

| Ước lượng tác động | Khoảng tin cậy, điểm phần trăm | Điều dữ liệu hỗ trợ | Hướng quyết định cần cân nhắc |
|---:|---:|---|---|
| +0,80 | [+0,20; +1,40] | Dương so với 0, chưa rõ vượt +0,60 | Chưa đạt tiêu chuẩn thận trọng dựa trên cận dưới; cân nhắc giá trị của thông tin bổ sung |
| +0,30 | [−0,40; +1,00] | Chưa phân biệt rõ tác động âm, gần 0 và hữu ích | Chưa đủ kết luận; không gọi A và B tương đương |
| +0,025 | [−0,10; +0,15] | Dải hẹp quanh 0, không hỗ trợ mức tăng +0,60 | Thường không ưu tiên triển khai vì chuyển đổi, nếu không có lợi ích khác |
| +0,90 | [+0,75; +1,05] | Toàn khoảng trên 0 và trên +0,60 | Có cơ sở mạnh hơn về giá trị; vẫn cần kiểm tra chỉ số bảo vệ và khả năng triển khai |
| −0,50 | [−0,90; −0,10] | B làm giảm chuyển đổi theo phân tích này | Không triển khai vì mục tiêu tăng chuyển đổi; tìm nguyên nhân và cập nhật giả thuyết |

Không có một hàng nào tự động trả lời mọi mục tiêu của sản phẩm. Nếu một thay đổi bắt buộc vì tuân thủ hoặc tiếp cận, nhóm có thể tối ưu chi phí và giới hạn thiệt hại thay vì đòi tăng chuyển đổi. Mục tiêu đó phải rõ từ đầu, không được thêm vào để cứu một kết quả không thuận lợi.

## Chỉ số bảo vệ: “không có ý nghĩa” chưa đủ để gọi là an toàn

Giả sử B tăng chuyển đổi nhưng có thể tăng hoàn tiền. Đặt:

```text
Δ_hoàn_tiền = tỷ lệ hoàn tiền ở B − tỷ lệ ở A
Chiều dương: xấu hơn
Biên tăng tối đa chấp nhận: +0,10 điểm phần trăm
```

Nếu ước lượng là +0,12 điểm phần trăm và khoảng 95% là [−0,01; +0,25], khoảng chứa 0. Không được viết “hoàn tiền không bị ảnh hưởng” chỉ vì kiểm định khác biệt so với 0 chưa có ý nghĩa thống kê.

Dữ liệu vẫn tương thích với mức tăng vượt biên +0,10. Nếu quy tắc đã định yêu cầu cận trên của khoảng thích hợp thấp hơn biên chấp nhận, chỉ số này chưa qua điều kiện bảo vệ. Một thiết kế không kém hơn có thể dùng cận một phía với mức tin cậy định trước; không tùy ý chọn cận một phía hay hai phía sau khi đã xem số liệu.

Ngoài ra, tỷ lệ hoàn tiền trong số đơn đã mua có mẫu số chịu ảnh hưởng của thử nghiệm. Cần xác định rõ đang đo chất lượng đơn hàng hay tổng thiệt hại trên người dùng được phân nhóm. Hai cách đo trả lời hai câu hỏi khác nhau. Chỉ số đến chậm như hoàn tiền cần đủ thời gian quan sát trước khi kết luận.

## Những điều làm kết luận trông chắc hơn thực tế

### Dữ liệu hoặc phân nhóm không đáng tin

Trước khi đọc p-value, cần xác nhận log, phân nhóm và tiêu chí loại trừ. Chênh lệch bất thường giữa tỷ lệ phân nhóm thực tế và tỷ lệ dự kiến, thường gọi là sample ratio mismatch, là tín hiệu cần điều tra. Không coi mọi mất cân bằng nhỏ do ngẫu nhiên là lỗi, nhưng cũng không bỏ qua một cảnh báo nghiêm trọng.

Đặc biệt tránh:

- Một người xuất hiện ở cả A và B vì đổi thiết bị hoặc mất định danh.
- B ghi nhận sự kiện thanh toán khác A.
- Chỉ phân tích người đã bấm nút mà chính B làm họ dễ bấm hơn.
- Loại người dùng sau khi biết kết quả mua hàng của họ.
- Đếm nhiều phiên của một người như nhiều người độc lập trong thiết kế phân nhóm theo người dùng.

Khoảng tin cậy mô tả bất định theo mô hình, không bao gồm tự động mọi sai lệch hệ thống.

### Xem lặp lại và chọn kết quả thuận lợi

Không mở dashboard nhiều lần rồi coi lần p-value đầu tiên dưới 0,05 là kết quả cuối của kiểm định cố định. Nếu công việc yêu cầu quyết định liên tục, dùng thiết kế tuần tự hoặc phương pháp theo dõi hợp lệ được thống nhất trước.

Nếu kết quả chính không thuận lợi nhưng một phân khúc nhỏ lại rất tốt, hãy phân biệt khám phá với xác nhận. “Có ý nghĩa trong nhóm mới nhưng không có ý nghĩa trong nhóm cũ” chưa chứng minh tác động giữa hai nhóm khác nhau. Cần phân tích tương tác phù hợp, xử lý vấn đề nhiều phép thử và thường cần một lần kiểm chứng mới.

### Thời gian và phạm vi tác động bị bỏ qua

Một thay đổi làm tăng thanh toán hôm nay có thể chỉ đẩy sớm giao dịch vốn xảy ra tuần sau. Tác động ngắn hạn không tự chứng minh tăng giá trị vòng đời. Đồng thời, thử nghiệm đủ số người nhưng chưa đủ chu kỳ hành vi hoặc chưa chờ kết quả đến chậm vẫn có thể trả lời sai câu hỏi sản phẩm.

Không ngoại suy mức tăng sang thị trường, kênh thu hút hoặc nhóm người dùng chưa tham gia mà không nói rõ giả định. Quy mô mẫu lớn không bảo đảm tính đại diện cho mọi đối tượng tương lai.

## Quy trình ra quyết định dành cho người quản lý sản phẩm

Sơ đồ dưới đây minh họa **chính sách thận trọng dùng trong bài**, không phải quy tắc triển khai duy nhất cho mọi sản phẩm. Nhánh “chưa đạt” khác với kết luận “không có tác động”.

```mermaid
flowchart TD
    A["Chốt chỉ số, ngưỡng kinh doanh và biên bảo vệ trước thử nghiệm"] --> B["Kết thúc theo kế hoạch mẫu và cửa sổ đo"]
    B --> C{"Dữ liệu và phân nhóm hợp lệ?"}
    C -->|Không| D["Tạm khóa kết luận; điều tra đo lường và phân nhóm"]
    C -->|Có| E["Đọc ước lượng và khoảng cho chênh lệch B trừ A"]
    E --> F{"Cận dưới vượt ngưỡng kinh doanh?"}
    F -->|Không| G["Giữ A; cân nhắc thử nghiệm xác nhận hoặc thay giả thuyết"]
    F -->|Có| H{"Dữ liệu bảo vệ đủ và đạt biên đã định?"}
    H -->|Không| I["Chưa triển khai toàn bộ; xử lý rủi ro hoặc chờ đủ cửa sổ đo"]
    H -->|Có| J["Kiểm tra chi phí, phạm vi ngoại suy và khả năng quay lui"]
    J --> K["Ghi quyết định, người phụ trách và kế hoạch giám sát"]
```

### Trước khi chạy

Viết ngắn gọn giả thuyết vấn đề, thay đổi dự kiến và cơ chế tạo giá trị. Chọn một chỉ số chính phù hợp với mục tiêu, xác định chỉ số bảo vệ và ghi rõ:

- Đơn vị phân nhóm, đối tượng, mẫu số và cửa sổ đo.
- Ngưỡng tác động tối thiểu đáng làm và căn cứ kinh tế hoặc chiến lược.
- MDE, công suất, mức ý nghĩa, phương pháp và kế hoạch mẫu phù hợp.
- Điều kiện kết thúc, phân tích tuần tự nếu có và cách xử lý nhiều phép thử.
- Tiêu chuẩn triển khai, chưa kết luận, không triển khai và dừng vì rủi ro.

Ngưỡng kinh doanh giúp chọn thiết kế đủ hữu ích. Không nên chạy một thử nghiệm mà độ rộng khoảng dự kiến quá lớn để phân biệt các quyết định quan trọng.

### Khi có kết quả

1. **Kiểm tra tính hợp lệ.** Nếu có lỗi đo hoặc phân nhóm, ưu tiên sửa lỗi; không chọn kết quả đẹp để bù.
2. **Đọc ước lượng và đơn vị.** Tăng bao nhiêu điểm phần trăm, từ mức gốc nào, trên nhóm nào?
3. **Đọc toàn khoảng.** Tác động âm, gần 0, không đủ giá trị hay vượt ngưỡng đều còn khả dĩ đến đâu theo khoảng?
4. **Đặt p-value đúng vai trò.** Nó hỗ trợ câu hỏi kiểm định đã định, không thay thế câu hỏi kinh doanh.
5. **Kiểm tra chỉ số bảo vệ.** Chưa đủ bằng chứng gây hại không đồng nghĩa đã đủ bằng chứng không kém hơn.
6. **Đổi sang giá trị và chi phí.** Nêu giả định, kiểm tra độ nhạy, không chỉ lấy ước lượng điểm nhân quy mô toàn bộ.
7. **Chọn hành động và ghi lý do.** Phân biệt rõ kết luận dữ liệu với mức rủi ro mà nhóm chấp nhận.

### Khi chưa đủ rõ

Không mặc định “chạy thêm cho đến khi có ý nghĩa”. Những lựa chọn có thể hợp lý gồm:

- Dừng và giữ A nếu lợi ích thông tin bổ sung thấp hơn thời gian, chi phí và cơ hội bị chiếm dụng.
- Thực hiện một thử nghiệm xác nhận mới hoặc theo quy trình bổ sung dữ liệu hợp lệ được thiết kế rõ ràng, nếu quyết định đủ giá trị.
- Thiết kế một biến thể có cơ chế tác động mạnh hơn thay vì chỉ tăng mẫu cho một thay đổi yếu.
- Triển khai giới hạn với giám sát và khả năng quay lui nếu chính sách rủi ro cho phép; không gọi đây là kết quả đã được chứng minh chắc chắn.

Nếu kéo dài một thử nghiệm cố định sau khi xem kết quả mà không có phương pháp phù hợp, không tiếp tục báo p-value và khoảng như thể thời điểm kết thúc đã được cố định từ đầu.

## Sản phẩm mẫu: biên bản quyết định cho thử nghiệm thanh toán

Một bản kết luận nên tách bốn lớp: quan sát, suy luận thống kê, diễn giải kinh doanh và quyết định.

**Đầu vào của ca đầu-cuối:** Giả thuyết là làm rõ tổng tiền và phí giao hàng giúp người dùng hoàn tất thanh toán. Dùng đúng dữ liệu của ví dụ chính: A có 2.000/20.000 người chuyển đổi, B có 2.160/20.000; khoảng tác động [+0,20; +1,40] điểm phần trăm, p xấp xỉ 0,009; ngưỡng kinh doanh +0,60 điểm phần trăm. Để minh họa quy trình bàn giao, giả sử kiểm tra đo lường và phân nhóm đã đạt nhưng **chưa hoàn tất cửa sổ đo chỉ số bảo vệ**. Đây là giả định riêng của ca mẫu, không phải kết quả kiểm tra thực tế.

**Báo cáo đầu ra:**

> Thử nghiệm giao diện thanh toán B có 20.000 người dùng mỗi nhóm. Tỷ lệ chuyển đổi là 10,0% ở A và 10,8% ở B, chênh lệch +0,80 điểm phần trăm, tương đương +8% tương đối. Khoảng tin cậy 95% xấp xỉ cho chênh lệch là [+0,20; +1,40] điểm phần trăm; kiểm định hai phía cho p xấp xỉ 0,009. Kết quả hỗ trợ tác động chuyển đổi dương nhưng chưa đáp ứng tiêu chuẩn yêu cầu cận dưới vượt ngưỡng kinh doanh +0,60 điểm phần trăm. Với giả định 100.000 người dùng đủ điều kiện/tháng, lợi nhuận đóng góp 30.000 đồng trên chuyển đổi tăng thêm và chi phí vận hành 12 triệu đồng/tháng, lợi ích ròng ước lượng là 12 triệu đồng/tháng; khoảng tác động ánh xạ sang khoảng −6 đến +30 triệu đồng nếu các đầu vào khác cố định. Chưa đề xuất triển khai toàn bộ theo tiêu chuẩn này. Cần hoàn tất đánh giá chỉ số bảo vệ và quyết định liệu một thử nghiệm xác nhận có đáng chi phí hay không.

Mẫu báo cáo cần có thêm thông tin vận hành thực tế khi dùng trong công việc: thời gian chạy, phiên bản, tiêu chí đối tượng, phương pháp, kiểm tra chất lượng dữ liệu và người chịu trách nhiệm bước tiếp theo. Không bịa các thông tin đó khi dữ liệu chưa có.

**Phiếu quyết định bàn giao trong ca mẫu:**

| Trường | Nội dung đã điền |
|---|---|
| Mục tiêu quyết định | Chọn có triển khai toàn bộ giao diện B vì tăng chuyển đổi hay không |
| Bằng chứng chính | +0,80 điểm phần trăm, khoảng [+0,20; +1,40]; có bằng chứng dương so với 0, chưa vượt tiêu chuẩn cận dưới > +0,60 |
| Kinh tế có điều kiện | Với 100.000 người/tháng, 30.000 đồng/chuyển đổi tăng thêm và chi phí 12 triệu/tháng: ước lượng ròng 12 triệu; ánh xạ khoảng tác động thành khoảng −6 đến +30 triệu đồng/tháng |
| Chỉ số bảo vệ | Chưa đủ cửa sổ đo; chưa được đánh dấu đạt, dù không có cảnh báo sớm |
| Quyết định hiện tại | Giữ A; không triển khai toàn bộ B theo chính sách thận trọng đã chọn |
| Việc nhà phân tích cần làm | Hoàn tất dữ liệu bảo vệ theo cửa sổ đã định; kiểm tra khả năng thiết kế thử nghiệm xác nhận mới nếu thông tin bổ sung đáng chi phí |
| Việc người quản lý sản phẩm cần làm | Đánh giá chi phí cơ hội của thử nghiệm mới so với thay đổi khác trong lộ trình; chỉ mở lại quyết định khi có bằng chứng mới hợp lệ |
| Điều không được làm | Không kéo dài thử nghiệm cố định tùy ý, đổi chỉ số chính hoặc hạ ngưỡng để biến kết quả này thành “thắng” |

Các vai trò trên là phân công trong tình huống học; khi dùng thật phải gắn người phụ trách cụ thể với hồ sơ thử nghiệm. Không cần điền tên, ngày hay phiên bản giả để có một quyết định hiện tại rõ ràng.

**Bộ quy tắc nghiệm thu Given–When–Then:** Áp dụng theo thứ tự từ trên xuống; “vượt” và “thấp hơn” là so sánh nghiêm ngặt đã chốt trước.

| Given: điều kiện đã biết | When: kiểm tra quyết định | Then: đầu ra bắt buộc |
|---|---|---|
| Có lỗi đo lường hoặc phân nhóm chưa giải quyết | Chuẩn bị kết luận về B | Chặn suy luận tác động; chuyển điều tra dữ liệu, không công bố B thắng |
| Dữ liệu hợp lệ; cận dưới chuyển đổi ≤ +0,60 điểm phần trăm | Xét triển khai vì chuyển đổi | Ghi “chưa đạt tiêu chuẩn giá trị”; không triển khai toàn bộ theo chính sách này |
| Cận dưới > +0,60; chỉ số bảo vệ chưa đủ cửa sổ đo | Xét an toàn triển khai | Ghi “chưa đủ dữ liệu bảo vệ”; chờ đúng kế hoạch, không suy ra an toàn từ im lặng |
| Cận dưới > +0,60; dữ liệu bảo vệ đủ; cận trên hoàn tiền ≥ +0,10 điểm phần trăm | Đối chiếu biên bảo vệ | Ghi “chưa đạt bảo vệ”; không triển khai toàn bộ, dù chỉ số chính đạt |
| Cận dưới > +0,60; dữ liệu bảo vệ đủ; cận trên hoàn tiền < +0,10 và các điều kiện triển khai khác đều đạt | Phê duyệt bước triển khai | Cho phép triển khai tăng dần có giám sát và khả năng quay lui theo kế hoạch |

**Vì sao thiết kế như vậy?**

1. **Tách kết luận dữ liệu khỏi quyết định:** Cùng một khoảng có thể hỗ trợ tác động dương nhưng chưa vượt ngưỡng kinh doanh; hai trường riêng tránh để nhãn “có ý nghĩa” thay thế mọi điều kiện.
2. **Dùng khoảng thay cho riêng ước lượng điểm:** Khoảng lợi ích ròng còn đi qua mức âm, nên phiếu không biến 12 triệu đồng ước lượng thành một cam kết ngân sách chắc chắn.
3. **Chặn theo thứ tự hợp lệ → giá trị → bảo vệ:** Một p-value nhỏ không bù được log sai hoặc chỉ số bảo vệ chưa trưởng thành. Phân công riêng cũng giúp nhóm biết việc gì đang chặn triển khai.
4. **Gắn hành động với chi phí thông tin:** Thử nghiệm xác nhận chỉ là lựa chọn cần đánh giá, không phải lệnh chạy thêm đến khi p-value nhỏ.

**Ngoại lệ và biên:** Nếu cận dưới đúng bằng +0,60, ca không qua điều kiện “vượt +0,60”; không làm tròn số hiển thị để đổi kết quả. Tương tự, cận trên hoàn tiền đúng +0,10 chưa qua điều kiện “thấp hơn +0,10”. Nếu phát hiện lỗi ghi nhận sau khi đã lập phiếu, mở lại trạng thái tính hợp lệ trước, thay vì tiếp tục dùng kết luận cũ. Chờ đủ chỉ số bảo vệ cũng không tự giải quyết việc chỉ số chính của ca mẫu chưa đạt ngưỡng.

Tránh viết “B thắng, tăng 8%, triển khai ngay”. Câu này xóa mất mức gốc, bất định, ngưỡng giá trị và rủi ro vận hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết từ 10,0% lên 10,8% là “tăng 8 điểm phần trăm” | Trộn đơn vị tuyệt đối và tương đối, làm phóng đại quy mô giá trị | Sai: +8 điểm phần trăm → Đúng: +0,8 điểm phần trăm, tương đương +8% so với mức gốc 10,0% |
| Đọc p = 0,009 thành “99,1% xác suất B thắng” | Đảo điều kiện xác suất; biến kiểm định H0 thành xác suất của giả thuyết hoặc quyết định | Báo p-value có điều kiện theo H0 và phương pháp; kèm tác động, khoảng và ngưỡng kinh doanh, không lấy 1 − p làm xác suất thắng |
| Gọi khoảng tin cậy 95% là khoảng tác động của 95% người dùng | Nhầm bất định của tham số trung bình với khác biệt cá nhân | Nói khoảng được dựng bằng quy trình có độ bao phủ 95% theo giả định; nếu cần tác động theo nhóm, thiết kế phân tích dị biệt riêng |
| Thấy khoảng chứa 0 rồi viết “hai phương án như nhau” | Bỏ qua khả năng khoảng còn rất rộng, chứa cả hại lẫn lợi đáng kể | Đối chiếu toàn khoảng với vùng tương đương đã định; muốn kết luận tương đương phải dùng thiết kế và kiểm định tương ứng |
| Chỉ nhân ước lượng điểm với quy mô toàn bộ và cam kết lợi nhuận | Bỏ bất định tác động, chi phí hoặc giới hạn ngoại suy; khiến lộ trình dựa vào lợi ích chưa chắc đạt | Tính lợi ích tại cận dưới, điểm và cận trên; ghi đầu vào kinh tế cố định, kiểm tra độ nhạy và không gọi đó là dự báo lợi nhuận đầy đủ |
| Dừng lần đầu p < 0,05 hoặc đổi sang phân khúc đang đẹp | Chọn theo kết quả làm sai mức rủi ro của quy trình phân tích đã công bố | Với thiết kế cố định, theo điểm kết thúc đã chốt; nếu cần xem liên tục, định trước phương pháp tuần tự hợp lệ và xử lý nhiều phép thử |
| Ghi “hoàn tiền an toàn” vì kiểm định so với 0 không có ý nghĩa | Không loại trừ được mức hại vượt biên, nhất là khi hoàn tiền đến chậm | Chờ đủ cửa sổ đo và so cận thích hợp với biên bảo vệ định trước; ví dụ cận trên +0,25 không qua biên +0,10 điểm phần trăm |

## Bài thực hành

Các bài độc lập, dữ liệu giả định; không cộng gộp mẫu hay tác động giữa các bài. Với bài 2–4, dùng đúng các khoảng đã cho, không cần tự dựng lại khoảng từ dữ liệu chưa cung cấp.

### Bài 1. Chuẩn hóa đơn vị trong báo cáo

**Đầu vào:** A có 200/5.000 người chuyển đổi, B có 210/5.000. Một bản nháp viết: “B tăng 5 điểm phần trăm và chắc chắn đáng triển khai.” Chưa có khoảng tin cậy, ngưỡng kinh doanh hoặc dữ liệu bảo vệ.

**Đầu ra:** Tính tỷ lệ A, tỷ lệ B, chênh lệch điểm phần trăm và mức tăng tương đối; viết lại báo cáo bằng hai câu. Nêu ít nhất hai thông tin thiếu khiến chưa thể ra quyết định triển khai.

### Dữ kiện cho ba bài tiếp theo

Ba tình huống dưới đây là các ca độc lập, không cộng gộp dữ liệu. Giả sử thiết kế và đo lường hợp lệ; mỗi ca có một phép so sánh chính được định trước. Chỉ số chính là chuyển đổi, càng cao càng tốt; ngưỡng đáng triển khai của cả ba ca là **+0,50 điểm phần trăm**. Các khoảng được cho là khoảng hai phía 95% và đã phù hợp với phương pháp phân tích của từng ca.

| Ca | Tác động ước lượng | Khoảng 95%, điểm phần trăm |
|---|---:|---:|
| X | +0,18 điểm phần trăm | [+0,05; +0,31] |
| Y | +0,65 điểm phần trăm | [−0,15; +1,45] |
| Z | +0,80 điểm phần trăm | [+0,65; +0,95] |

Riêng ca Z có thêm chỉ số hoàn tiền: chênh lệch +0,12 điểm phần trăm, khoảng 95% [−0,01; +0,25]. Quy tắc bảo vệ đã định cho ca này là cận trên của khoảng được dùng phải thấp hơn +0,10 điểm phần trăm.

### Bài 2. Tác động dương nhưng chưa đủ giá trị

**Đầu vào:** Chỉ dùng ca X trong bảng. Mục tiêu quyết định duy nhất là tăng chuyển đổi; quy tắc yêu cầu cận dưới vượt +0,50 điểm phần trăm và chỉ số bảo vệ đã đạt.

**Đầu ra:** Nêu khoảng có hỗ trợ tác động dương không, có đạt ngưỡng giá trị không, và viết một câu khuyến nghị. Giải thích vì sao nhãn “có ý nghĩa thống kê” chưa đủ để ưu tiên triển khai X.

### Bài 3. Chưa rõ tác động, không được kéo dài tùy ý

**Đầu vào:** Chỉ dùng ca Y. Thử nghiệm cố định đã kết thúc đúng kế hoạch; không có thiết kế phân tích tuần tự. Quản lý đề xuất “giữ nguyên thử nghiệm, chạy thêm cho đến khi khoảng không chứa 0”.

**Đầu ra:** Phân loại các tác động âm, 0 và vượt ngưỡng còn nằm trong khoảng; đánh giá đề xuất chạy thêm; đưa ra hai hành động thay thế hợp lệ và điều kiện chọn giữa chúng. Viết một câu kết luận không đồng nhất “chưa rõ” với “vô hiệu”.

### Bài 4. Quyết định tổng hợp và xử lý biên bảo vệ

**Đầu vào:** Chỉ dùng ca Z cùng dữ liệu hoàn tiền đã cho. Quy tắc thận trọng đã định yêu cầu đồng thời cận dưới chuyển đổi > +0,50 và cận trên hoàn tiền < +0,10 điểm phần trăm. Giả sử dữ liệu bảo vệ đã đủ cửa sổ đo và không có trở ngại triển khai nào khác.

**Đầu ra:** Lập bảng ba dòng quyết định gồm: (a) dữ liệu Z gốc; (b) một ca giả định độc lập giữ nguyên khoảng chuyển đổi nhưng cận trên hoàn tiền đúng +0,10; (c) một ca giả định độc lập giữ nguyên khoảng chuyển đổi nhưng cận trên hoàn tiền là +0,08. Với mỗi dòng, ghi đạt/chưa đạt ở hai điều kiện và hành động tương ứng. Viết một câu kết luận cho Z gốc, giải thích vì sao khoảng hoàn tiền chứa 0 không chứng minh an toàn. Không thay cận của Z gốc bằng một cận đẹp hơn rồi gọi đó là cùng kết quả.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

1. **Bài 1:** A = 4,0%; B = 4,2%; chênh lệch = +0,20 điểm phần trăm; mức tăng tương đối = 0,20/4,0 = +5%. Có thể viết: “Tỷ lệ chuyển đổi quan sát tăng từ 4,0% ở A lên 4,2% ở B, chênh lệch +0,20 điểm phần trăm, tương đương +5% tương đối. Chưa quyết định triển khai vì chưa có khoảng bất định, ngưỡng giá trị và đánh giá chỉ số bảo vệ.” Số liệu quan sát cho độ lớn ước lượng, chưa cung cấp đủ cơ sở suy luận hoặc kinh tế để nói “chắc chắn”.
2. **Bài 2 — X:** Khoảng [+0,05; +0,31] nằm trên 0 nên hỗ trợ tác động dương theo kiểm định tương ứng. Tuy nhiên, cả khoảng thấp hơn ngưỡng +0,50; X không đạt quy tắc triển khai dù chỉ số bảo vệ đạt. Kết luận: “Có bằng chứng tăng chuyển đổi, nhưng chưa đạt mức tăng tối thiểu đáng làm; giữ A theo tiêu chuẩn đã chọn.” Không nên ưu tiên triển khai chỉ vì có ý nghĩa thống kê; nếu muốn triển khai vì lợi ích khác, cần nêu và đánh giá lợi ích đó riêng, không thêm lý do hậu nghiệm để cứu kết quả.
3. **Bài 3 — Y:** Khoảng [−0,15; +1,45] chứa tác động âm, 0, mức dương dưới +0,50 và mức dương vượt +0,50; ước lượng điểm +0,65 không loại bỏ các khả năng còn lại. Đề xuất chạy đến khi khoảng đẹp làm thay đổi quy tắc kết thúc và không giữ nguyên được diễn giải của phân tích cố định ban đầu. Hai lựa chọn là **giữ A, dừng hướng thay đổi này** nếu thông tin bổ sung không đáng chi phí cơ hội; hoặc **lập thử nghiệm xác nhận mới với kế hoạch mẫu và phân tích định trước** nếu quyết định đủ giá trị và có thiết kế khả thi để giảm bất định. Cũng có thể thiết kế biến thể mạnh hơn để kiểm tra giả thuyết khác, thay vì kéo dài cùng phép thử. Kết luận: “Chưa đủ bằng chứng phân biệt tác động âm với mức tăng hữu ích; chưa gọi B hiệu quả hay vô hiệu.”
4. **Bài 4 — Z:** Khoảng chuyển đổi [+0,65; +0,95] nằm hoàn toàn trên +0,50, nên đáp ứng phần bằng chứng giá trị ở cả ba ca độc lập dưới đây.

| Ca độc lập | Điều kiện chuyển đổi | Điều kiện hoàn tiền | Hành động theo quy tắc |
|---|---|---|---|
| Z gốc: cận trên hoàn tiền +0,25 | Đạt: +0,65 > +0,50 | Chưa đạt: +0,25 không < +0,10 | Không triển khai toàn bộ; xử lý hoặc kiểm chứng rủi ro |
| Ca biên giả định: cận trên +0,10 | Đạt | Chưa đạt: bằng biên, không thấp hơn biên | Không triển khai toàn bộ; không đổi phép so sánh sau khi đọc kết quả |
| Ca giả định khác: cận trên +0,08 | Đạt | Đạt: +0,08 < +0,10 | Đủ điều kiện chuyển sang triển khai tăng dần và giám sát theo kế hoạch |

Với Z gốc, khoảng hoàn tiền [−0,01; +0,25] chứa 0 nhưng vẫn chứa mức hại vượt +0,10; chưa có bằng chứng đạt biên bảo vệ, không phải đã chứng minh có hại. Một câu kết luận tốt là: “B có bằng chứng tăng chuyển đổi vượt mức tối thiểu đáng làm, nhưng chưa đạt tiêu chuẩn bảo vệ về hoàn tiền; chưa triển khai toàn bộ theo quy tắc hiện tại.” Không được coi chỉ số chính đẹp là lý do bỏ qua điều kiện bảo vệ.

</details>

## Câu hỏi tự kiểm tra

1. Mức 95% trong khoảng tin cậy tần suất mô tả đặc tính của điều gì, và vì sao không phải tỷ lệ người dùng có tác động trong khoảng đó?
2. P-value nhỏ có cho biết độ lớn tác động hoặc xác suất H0 đúng không? Vì sao?
3. Khi nào kết luận “khoảng 95% không chứa 0” tương ứng với kiểm định hai phía ở mức 0,05? Vì sao chỉ nhìn hai khoảng riêng của A và B là không đủ?
4. MDE của thiết kế khác ngưỡng tác động tối thiểu đáng triển khai ở điểm nào?
5. Vì sao khoảng lợi ích ròng thu được bằng cách nhân khoảng tác động với lưu lượng cố định chưa phải khoảng dự báo lợi nhuận tháng tới?
6. Nếu một phân khúc có ý nghĩa thống kê còn phân khúc kia không có, đã chứng minh tác động hai phân khúc khác nhau chưa? Cần làm gì tiếp?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** 95% là độ bao phủ dài hạn của quy trình dựng khoảng qua các mẫu lặp lại dưới giả định đúng. Khoảng này dành cho đại lượng tác động cần ước lượng, không phải phân bố tác động cá nhân; do đó không mô tả 95% người dùng và không cho phép gán xác suất 95% rằng tác động thật nằm trong khoảng cụ thể đã tính.
2. **Câu 2:** Không. P-value đo độ cực đoan của thống kê nếu H0 và giả định đúng, chứ không đo độ lớn hay xác suất của H0. Mẫu rất lớn có thể cho p-value nhỏ với tác động quá nhỏ để bù chi phí.
3. **Câu 3:** Sự tương ứng đòi hỏi khoảng và kiểm định được xây dựng bằng các phương pháp đối ứng, cùng giả thuyết, mức ý nghĩa và giả định. Hai khoảng riêng không trực tiếp biểu diễn bất định của chênh lệch; mức chồng lấp của chúng không thay thế khoảng hoặc kiểm định cho B − A.
4. **Câu 4:** MDE gắn với khả năng phát hiện của thiết kế ở cỡ mẫu, mức ý nghĩa và công suất đã chọn; ngưỡng kinh doanh gắn với mức giá trị đủ bù chi phí và rủi ro. Thiết kế phát hiện được một tác động không có nghĩa tác động đó đáng triển khai.
5. **Câu 5:** Phép biến đổi chỉ truyền bất định của tác động khi các đầu vào khác cố định. Lưu lượng tương lai, lợi nhuận trên chuyển đổi, chi phí, mùa vụ và khả năng chuyển tác động sang triển khai đều có thể biến động; phải mô hình hóa thêm mới hướng tới một khoảng dự báo đầy đủ.
6. **Câu 6:** Chưa. “Có ý nghĩa ở nhóm này” và “không có ý nghĩa ở nhóm kia” không phải phép kiểm định sự khác nhau giữa hai tác động. Cần phân tích tương tác phù hợp, xử lý nhiều phép thử, phân biệt khám phá với xác nhận và thường kiểm chứng bằng thử nghiệm mới trước khi ưu tiên lộ trình riêng cho nhóm đó.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi rõ đối tượng, đơn vị phân nhóm, mẫu số và cửa sổ theo dõi; không chỉ chọn người đã chuyển đổi hoặc đã bấm nút.
- [ ] Đã kiểm tra lỗi đo lường, trùng định danh và cảnh báo phân nhóm; vấn đề chưa giải quyết được ghi là chặn kết luận.
- [ ] Báo cáo có tỷ lệ gốc A/B, tác động tuyệt đối đúng đơn vị và mức tăng tương đối với mẫu số rõ ràng.
- [ ] Khoảng được tính cho chênh lệch cần quyết định; phương pháp phù hợp loại chỉ số và cấu trúc độc lập/cụm của dữ liệu.
- [ ] Diễn giải p-value và khoảng tin cậy không dùng 1 − p làm xác suất thắng, không gọi khoảng chứa 0 là tương đương.
- [ ] Ngưỡng kinh doanh có căn cứ chi phí và mục tiêu; hồ sơ không nhầm ngưỡng này với MDE hoặc thay ngưỡng sau khi có kết quả.
- [ ] Đã đối chiếu cả hai cận với 0 và ngưỡng; nêu rõ cách xử lý khi cận đúng bằng biên, dùng giá trị chưa làm tròn để đánh giá.
- [ ] Chỉ số bảo vệ đủ cửa sổ đo và được so với biên chấp nhận đã định; thiếu dữ liệu không được đánh dấu an toàn.
- [ ] Mô hình kinh tế không đếm hai lần chi phí; báo rõ giả định cố định và không gắn nhãn khoảng tác động ánh xạ thành dự báo lợi nhuận đầy đủ.
- [ ] Quy tắc kết thúc, nhiều phép thử và phân tích phân khúc được tuân thủ; không kéo dài tùy ý hoặc chọn lại kết quả đẹp.
- [ ] Biên bản tách quan sát, suy luận, giá trị và hành động; có người phụ trách bước tiếp theo, điều kiện mở lại quyết định và kế hoạch quay lui nếu triển khai.

## Ghi nhớ khi sử dụng kết quả thử nghiệm

- **Ước lượng điểm** cho biết mức tác động quan sát được.
- **Khoảng tin cậy** cho biết độ bất định theo phương pháp và giả định phân tích.
- **Ý nghĩa thống kê** trả lời một câu hỏi kiểm định đã định, thường là khác 0 hay không.
- **Ý nghĩa kinh doanh** đòi hỏi so tác động với chi phí, ngưỡng giá trị, rủi ro và các lựa chọn khác.
- **Quyết định sản phẩm** phải tính cả chất lượng dữ liệu, chỉ số bảo vệ và khả năng đảo ngược.

Mục tiêu của người quản lý sản phẩm không phải gom thật nhiều kết quả p < 0,05. Mục tiêu là giảm bất định đủ để đưa nguồn lực vào thay đổi có giá trị cho người dùng và cho sản phẩm.

## Tài liệu tham khảo

- [American Statistical Association — The ASA Statement on p-Values: Context, Process, and Purpose](https://doi.org/10.1080/00031305.2016.1154108)
  - Tra cứu các nguyên tắc diễn giải p-value, giới hạn của ngưỡng có ý nghĩa thống kê và lý do không dùng p-value làm thước đo tầm quan trọng của kết quả.
- [NIST/SEMATECH — e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/)
  - Tra cứu phần so sánh quá trình/sản phẩm, ước lượng khoảng và kiểm định giả thuyết; đối chiếu giả định thống kê và cách dựng khoảng phù hợp thay vì áp dụng một công thức cho mọi chỉ số.
- [Microsoft Research — các công trình của Experimentation Platform (ExP)](https://www.microsoft.com/en-us/research/)
  - Từ cổng chính thức, tra cứu nhóm ExP và công trình “Online Controlled Experiments: Lessons from Running A/B Tests for 12 Months”; dùng để tìm hiểu rủi ro diễn giải và điều kiện vận hành thử nghiệm sản phẩm đáng tin cậy.
