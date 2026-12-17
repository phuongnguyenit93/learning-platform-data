# Tránh xem kết quả tùy tiện, dừng sớm và so sánh nhiều lần

> **Trọng tâm bài học:** Thiết kế trước lúc được xem hiệu quả, điều kiện dừng và họ kết luận cần kiểm chứng để kết quả A/B phục vụ quyết định sản phẩm đáng tin cậy. **Nguyên tắc cốt lõi:** Mức sai số được bảo vệ bởi toàn bộ quy trình phân tích, không bởi một ngưỡng p-value được lặp lại tùy ý; theo dõi an toàn không đồng nghĩa được phép tuyên bố chiến thắng.

## Mục tiêu học tập

- Phân biệt việc xem dữ liệu để theo dõi vận hành với việc dùng kết quả để dừng, gia hạn hoặc đổi giả thuyết.
- Lựa chọn giữa thiết kế mốc cuối cố định, tuần tự theo nhóm và phương pháp hợp lệ theo thời gian theo nhu cầu ra quyết định.
- Xác định họ so sánh xác nhận và áp dụng đúng Bonferroni hoặc từng bước Holm trong một ví dụ cụ thể.
- Kiểm tra cửa sổ trưởng thành, đơn vị phân tích và sai lệch khỏi kế hoạch trước khi diễn giải kết quả.
- Soạn biên bản quyết định tách bằng chứng xác nhận, phát hiện khám phá và điều kiện ra mắt hoặc rollback.

Một thử nghiệm A/B không chỉ gồm hai phiên bản và một phép kiểm định. Nó còn gồm **quy tắc về thời điểm nhìn dữ liệu, thời điểm dừng và tập hợp những kết luận được phép đưa ra**. Khi các quy tắc này thay đổi theo kết quả đang thấy, một con số có vẻ thuyết phục có thể không còn mang ý nghĩa thống kê mà nhóm sản phẩm tưởng nó có.

Trong quản lý sản phẩm, sai lầm này rất dễ xảy ra: nhóm muốn ra mắt nhanh, bảng điều khiển cập nhật liên tục, một phân khúc bất ngờ tăng mạnh, hoặc một biến thể vừa đạt `p < 0,05` đúng trước buổi họp lộ trình. Bài học này giúp giữ tốc độ học hỏi mà không biến việc kiểm chứng giả thuyết thành quá trình tìm một kết quả thuận lợi.

## 1. Ba hành vi khác nhau nhưng cùng làm sai lệch quyết định

### 1.1. Xem kết quả tùy tiện

“Xem” không tự động làm hỏng dữ liệu. Vấn đề là **dùng những lần xem không được tính vào thiết kế để thay đổi quyết định hoặc phép phân tích**.

Ví dụ, nhóm kiểm tra hằng sáng:

- Nếu `p < 0,05`, dừng và công bố biến thể mới thắng.
- Nếu chưa đạt, tiếp tục thu thập.
- Nếu gần đạt, gia hạn thêm vài ngày.
- Nếu chỉ một nhóm khách hàng đạt, đổi thông điệp thành “thắng ở nhóm này”.

Khi đó, phép kiểm định thực tế không còn là phép kiểm định duy nhất được dự kiến ban đầu. Nó là một quy trình lựa chọn dựa trên nhiều cơ hội nhìn thấy kết quả thuận lợi.

Ngược lại, theo dõi số lượt phân bổ, tình trạng ghi nhận sự kiện hoặc sự cố dịch vụ theo một quy trình đã thống nhất vẫn rất cần thiết. Cần kiểm soát cả việc ai được xem số đo hiệu quả và họ được phép làm gì với thông tin đó.

### 1.2. Dừng sớm có điều kiện

Dừng sớm là kết thúc trước mốc dự kiến. Có những lý do chính đáng:

- Một lỗi nghiêm trọng khiến người dùng không thể hoàn thành tác vụ.
- Dữ liệu bị mất hoặc phân bổ sai đến mức thử nghiệm không còn đáng tin cậy.
- Một ranh giới dừng hiệu quả hoặc tác hại đã được quy định trong thiết kế tuần tự được chạm tới.

Sai lầm thường gặp là dùng `p < 0,05` của phép kiểm định thông thường tại bất kỳ thời điểm nào để tuyên bố chiến thắng, trong khi cỡ mẫu và cách tính ban đầu dành cho **một lần phân tích cuối**. Dừng vì “đã đủ đẹp” và kéo dài vì “chưa đủ đẹp” đều là thay đổi quy tắc theo kết quả.

### 1.3. So sánh nhiều lần

Số cơ hội có kết quả thuận lợi tăng lên không chỉ theo thời gian mà còn theo:

- Số biến thể so với đối chứng.
- Số chỉ số được kiểm định.
- Số phân khúc, quốc gia, nền tảng hoặc nhóm khách hàng.
- Số cách định nghĩa một chỉ số, cửa sổ đo hoặc tiêu chí loại dữ liệu.

Một thử nghiệm “chỉ có A và B” vẫn có thể chứa hàng chục phép so sánh nếu nhóm thử nhiều chỉ số rồi chỉ báo cáo chỉ số thắng.

> Câu hỏi đúng không chỉ là “p-value này bằng bao nhiêu?” mà còn là “Nhóm đã có bao nhiêu cơ hội để chọn ra kết quả này, và quy trình đó đã được tính vào phân tích chưa?”.

## 2. Vì sao ngưỡng 5% không bảo vệ được mọi cách xem dữ liệu?

### 2.1. Mức ý nghĩa thuộc về cả quy trình kiểm định

Với một phép kiểm định hợp lệ, mức ý nghĩa `α = 0,05` có nghĩa là: khi giả thuyết không (H0) là đúng, tức không có hiệu ứng theo phát biểu đang được kiểm định, quy trình có xác suất bác bỏ nhầm không vượt quá mức đã thiết kế, dưới các giả định của phép kiểm định.

Nó **không** có nghĩa:

- Có 95% xác suất biến thể B tốt hơn A.
- Kết quả đạt ngưỡng sẽ có 95% khả năng lặp lại.
- Chỉ có 5% nguy cơ sai dù nhóm nhìn dữ liệu và lựa chọn kết quả theo bất kỳ cách nào.

Một p-value thông thường không tự “ghi nhớ” rằng nhóm đã kiểm tra cùng giả thuyết nhiều lần và sẽ dừng ở lần thuận lợi nhất. Vì vậy, một p-value nhỏ được chọn bằng quy tắc này không còn được diễn giải như kết quả của phép kiểm định cố định ban đầu.

### 2.2. Minh họa nhiều cơ hội báo động giả

Giả sử có `m` phép kiểm định độc lập, mọi giả thuyết không (H0) đều đúng, mỗi phép có xác suất báo động giả đúng bằng `α`. Khi đó:

```text
P(có ít nhất một báo động giả) = 1 - (1 - α)^m
```

Với `α = 0,05`:

| Số phép kiểm định độc lập | Xác suất có ít nhất một báo động giả |
|---|---:|
| 1 | 5,0% |
| 5 | Khoảng 22,6% |
| 10 | Khoảng 40,1% |
| 20 | Khoảng 64,2% |

Đây là minh họa cho các phép kiểm định độc lập, **không phải công thức tính trực tiếp rủi ro khi xem cùng một thử nghiệm mỗi ngày**. Những lần xem dữ liệu tích lũy có liên hệ rất mạnh với nhau; các chỉ số hoặc phân khúc cũng thường có tương quan. Rủi ro chính xác phụ thuộc thiết kế và phương pháp. Điều cần rút ra là không thể mặc định giữ nguyên bảo đảm 5% sau khi tăng số cơ hội tuyên bố thắng.

### 2.3. Khoảng tin cậy cũng chịu ảnh hưởng

Không thể sửa vấn đề bằng cách bỏ p-value và chỉ nhìn khoảng tin cậy thông thường. Nếu nhóm kiểm tra khoảng tin cậy 95% mỗi giờ rồi dừng khi khoảng không còn chứa 0, đó vẫn là một quy tắc dừng theo kết quả.

Khoảng tin cậy thông thường được tính tại mốc cuối cố định khác với **dải tin cậy tuần tự có giá trị đồng thời theo thời gian**. Chúng không thay thế cho nhau chỉ bằng cách đổi tên trên bảng điều khiển.

### 2.4. Người thắng được chọn có thể bị phóng đại

Ở cỡ mẫu nhỏ, ước lượng thường dao động lớn. Nếu chỉ dừng khi kết quả dương đủ mạnh, nhóm có xu hướng chọn những thời điểm mà hiệu ứng thật và nhiễu ngẫu nhiên cùng đẩy ước lượng lên. Tương tự, trong nhiều biến thể, biến thể có mức tăng quan sát cao nhất thường được hưởng lợi từ nhiễu thuận lợi.

Đó là một dạng “lời nguyền người thắng”: ước lượng được chọn có thể lạc quan quá mức. Hệ quả sản phẩm là dự báo doanh thu, ROI và phạm vi ra mắt bị đẩy lên cao hơn mức có thể duy trì. Dùng phương pháp tuần tự để kiểm soát sai số kiểm định cũng chưa tự động giải quyết mọi sai lệch của ước lượng; cần dùng cách ước lượng và khoảng tin cậy phù hợp với thiết kế.

## 3. Tách theo dõi an toàn khỏi kết luận hiệu quả

Một Product Manager không nên yêu cầu nhóm “không nhìn gì cho đến ngày cuối”. Cách tốt hơn là phân quyền và tách mục đích theo dõi.

| Nội dung theo dõi | Câu hỏi cần trả lời | Cách xử lý |
|---|---|---|
| Chất lượng phân bổ | Tỷ lệ phân bổ có bất thường so với thiết kế không? | Điều tra sai lệch tỷ lệ mẫu; không coi đó là bằng chứng thắng/thua |
| Chất lượng dữ liệu | Sự kiện có mất, trùng hoặc thay đổi định nghĩa không? | Tạm dừng diễn giải, sửa lỗi và đánh giá khả năng dùng dữ liệu |
| An toàn, vận hành | Có sự cố nghiêm trọng hoặc vi phạm ngưỡng bảo vệ không? | Theo quy tắc dừng an toàn và quy trình xử lý sự cố |
| Tiến độ | Đã đủ lượng mẫu, thời gian tuyển và thời gian theo dõi chưa? | Theo dõi mà không dùng mức tăng đang thấy để đổi kế hoạch |
| Hiệu quả sản phẩm | B có cải thiện mục tiêu theo tiêu chí đã chọn không? | Chỉ quyết định tại lần phân tích hợp lệ của thiết kế |

Những điểm cần thống nhất:

1. **Ngưỡng an toàn không phải ngưỡng tuyên bố chiến thắng.** Có thể rollback ngay khi xảy ra lỗi mất dữ liệu nghiêm trọng mà không chờ ý nghĩa thống kê. Điều đó không cho phép tuyên bố A tốt hơn B bằng phép kiểm định hiệu quả chưa hoàn tất.
2. **Nhiều kiểm tra an toàn cũng tạo gánh nặng báo động.** Nếu quyết định dựa vào các kiểm định thống kê lặp lại trên chỉ số bảo vệ, cần thiết kế cách kiểm soát báo động phù hợp. Ngưỡng sự cố vận hành và kết luận thống kê là hai loại quy tắc khác nhau.
3. **Không thấy tác hại có ý nghĩa thống kê không chứng minh an toàn.** Muốn kết luận một chỉ số không giảm quá mức chấp nhận được, cần xác định biên giảm cho phép và thiết kế phân tích đủ sức đánh giá biên đó.
4. **Kiểm tra được lên lịch trước vẫn có thể là xem tùy tiện.** Cuộc họp mỗi thứ Hai không làm cho `p < 0,05` thông thường trở thành quy tắc dừng hợp lệ.

Với tổ chức nhỏ, có thể ẩn chỉ số hiệu quả theo biến thể khỏi màn hình vận hành trong thời gian chạy. Nếu nhóm phân tích cần xem sâu để xử lý sự cố, ghi lại họ đã xem gì, vì sao và có thay đổi nào phát sinh.

Luồng dưới đây dành cho **thiết kế mốc cuối cố định**, không phải quy tắc dừng cho mọi phương pháp:

```mermaid
flowchart TD
    A["Chốt chỉ số, họ kết luận và quy tắc dừng"] --> B["Phân bổ ổn định theo đơn vị đã chọn"]
    B --> C["Theo dõi vận hành và chất lượng dữ liệu"]
    C --> D{"Có sự cố theo quy tắc đã chốt?"}
    D -->|Có| E["Dừng an toàn và ghi sai lệch; không tuyên bố thắng"]
    E --> J["Đánh giá khả năng dùng dữ liệu hoặc thiết kế lại"]
    D -->|Không| F{"Đã tới mốc cuối và đủ cửa sổ đo?"}
    F -->|Chưa| C
    F -->|Rồi| G["Phân tích toàn bộ họ xác nhận bằng phương pháp đã chọn"]
    G --> H["Đọc hiệu ứng, độ bất định và chỉ số bảo vệ"]
    H --> I["Ghi quyết định sản phẩm và giới hạn bằng chứng"]
```

## 4. Chọn thiết kế phù hợp trước khi thử nghiệm chạy

### 4.1. Phân tích tại mốc cuối cố định

Đây thường là lựa chọn dễ vận hành nhất khi nhóm không cần ra quyết định liên tục.

Chốt trước:

- Giả thuyết, đơn vị phân bổ và quần thể được phân tích.
- Chỉ số chính, hướng kiểm định và mức ý nghĩa.
- Cỡ mẫu dự kiến dựa trên tỷ lệ nền, hiệu ứng cần phát hiện và công suất.
- Lịch tuyển mẫu, thời gian tối thiểu để bao phủ chu kỳ hành vi và cửa sổ chờ kết quả.
- Quy tắc kết thúc, bao gồm trường hợp lưu lượng thấp hơn dự kiến.
- Họ các phép so sánh xác nhận và cách xử lý nhiều phép kiểm định.
- Quy tắc an toàn, dữ liệu lỗi, thiếu dữ liệu và thay đổi ngoài dự kiến.

Một thiết kế đơn giản là tuyển đối tượng trong một khoảng lịch cố định rồi chờ đủ cửa sổ đo trước khi phân tích. Nếu lượng mẫu thực tế thấp hơn kỳ vọng, báo cáo độ bất định lớn hơn, không âm thầm gia hạn sau khi thấy `p = 0,07`.

Cũng có thể lập kế hoạch kết thúc theo lượng mẫu hoặc kết hợp lượng mẫu với thời gian, nhưng phải quy định rõ từ đầu. Không nên để điều kiện kết thúc mơ hồ thành “chạy đến khi đủ dữ liệu tốt”.

**Ưu điểm:** dễ giải thích, ít yêu cầu hệ thống phân tích đặc biệt. **Đánh đổi:** có thể phải chờ đến mốc cuối dù tín hiệu nhìn sơ bộ rất hứa hẹn.

### 4.2. Thiết kế tuần tự theo nhóm

Khi doanh nghiệp thực sự cần khả năng dừng trước hạn, có thể thiết kế một số lần phân tích trung gian, chẳng hạn tại các mức thông tin đã định trước.

Quy trình này cần:

- Số lần xem và lịch xem, hoặc quy tắc chi tiêu mức ý nghĩa được hỗ trợ.
- Ranh giới dừng hiệu quả, tác hại và, nếu dùng, thiếu triển vọng.
- Cỡ mẫu hoặc lượng thông tin tối đa.
- Cách ước lượng, khoảng tin cậy và báo cáo sau khi dừng.

Các phương pháp chi tiêu alpha phân bổ “ngân sách sai số loại I” theo quá trình tích lũy thông tin. Một thiết kế có thể đòi hỏi bằng chứng rất mạnh ở lần xem sớm và ít khắt khe hơn ở lần cuối. **Không tự dùng lại ngưỡng 0,05 tại mọi lần xem.** Ranh giới cụ thể phải được tính cho thiết kế, không lấy một dãy ngưỡng tùy ý từ bài trình bày khác.

Nếu có cả nhiều biến thể lẫn nhiều lần xem, phải xử lý hai chiều này cùng nhau. Việc một công cụ hỗ trợ phân tích tuần tự không có nghĩa nó cũng tự động điều chỉnh mọi chỉ số và phân khúc mà nhóm tạo thêm.

### 4.3. Phương pháp hợp lệ khi theo dõi liên tục

Một số phương pháp được xây dựng để cho phép kiểm tra theo thời gian, ví dụ p-value có giá trị bất kỳ thời điểm nào, quá trình e-value hoặc dải tin cậy tuần tự. Chúng có bảo đảm khác với p-value và khoảng tin cậy thông thường.

Khi dùng, nhóm cần kiểm tra:

- Công cụ có thực sự dùng phương pháp đó hay chỉ cập nhật phép kiểm định thông thường liên tục?
- Giả định về dữ liệu, phụ thuộc, đơn vị phân bổ và loại chỉ số có được đáp ứng không?
- Cơ chế nhiều phép so sánh được hỗ trợ đến đâu?
- Quy tắc dừng và ý nghĩa của kết quả hiển thị là gì?

“Có bảng điều khiển thời gian thực” không đồng nghĩa “được phép dừng bất kỳ lúc nào”.

### 4.4. Phân tích Bayes không phải giấy phép dừng tùy ý

Có thể xây dựng một chính sách ra quyết định Bayes dựa trên phân bố hậu nghiệm, giá trị kỳ vọng hoặc tổn thất kinh doanh. Nhưng không nên đổi giữa chừng từ p-value sang “xác suất B thắng” chỉ vì cách mới cho kết luận đẹp hơn.

Cần chốt mô hình, tiên nghiệm, quy tắc dừng và tiêu chí ra quyết định; kiểm tra cách chính sách vận hành trong những tình huống thực tế. Một ngưỡng hậu nghiệm như 95% không tự động tương đương bảo đảm báo động giả 5% của kiểm định tần suất, đặc biệt khi có nhiều lần xem hoặc chọn người thắng giữa nhiều biến thể.

| Nhu cầu ra quyết định | Hướng thiết kế phù hợp để cân nhắc |
|---|---|
| Có thể đợi đến một mốc kết thúc rõ ràng | Phân tích cố định, ít chỉ số xác nhận |
| Chỉ cần vài cơ hội dừng trước hạn | Thiết kế tuần tự theo nhóm |
| Cần kiểm tra liên tục | Phương pháp hợp lệ theo thời gian và công cụ được kiểm chứng |
| Tối ưu theo tổn thất, lợi ích và niềm tin tiên nghiệm | Chính sách Bayes được thiết kế, đánh giá trước |

Không có lựa chọn nào loại bỏ nhu cầu định nghĩa đúng vấn đề người dùng và đo đúng giá trị sản phẩm.

## 5. Kiểm soát nhiều phép so sánh theo loại kết luận

### 5.1. Xác định “họ giả thuyết”

Họ giả thuyết là tập những kết luận được xét chung khi kiểm soát một loại sai số. Với một quyết định chọn tính năng để ra mắt, họ đó có thể là tất cả so sánh giữa các biến thể và đối chứng trên chỉ số chính.

Ví dụ:

- Một đối chứng A và bốn biến thể B, C, D, E tạo bốn so sánh với A.
- Nếu còn so mọi cặp giữa năm phiên bản, có mười cặp, không phải bốn.
- Nếu mỗi biến thể có thể được tuyên bố thắng nhờ bất kỳ một trong ba chỉ số, bài toán khác với chỉ có một chỉ số chính.

Không thể tùy ý chia thành các “họ nhỏ” sau khi nhìn dữ liệu để mỗi kết luận lại được hưởng mức 5%. Hãy xác định gia đình kết luận theo quyết định và thông điệp mà nhóm muốn bảo vệ, trước khi có kết quả.

### 5.2. FWER: hạn chế khả năng có ít nhất một kết luận dương giả

FWER là xác suất bác bỏ nhầm ít nhất một giả thuyết không (H0) vốn đúng trong họ kiểm định, nghĩa là ít nhất một kết luận dương giả trong tập kết luận đang xét.

**Bonferroni** là cách đơn giản: với `m` phép kiểm định, mỗi phép dùng ngưỡng `α/m`. Nếu mỗi p-value thành phần hợp lệ, phương pháp kiểm soát FWER mà không cần các phép kiểm định độc lập. Đánh đổi là có thể bảo thủ, nhất là khi các phép so sánh có liên hệ mạnh.

Ví dụ, nếu có bốn so sánh và `α = 0,05`, ngưỡng cho từng phép là `0,0125`. Một kết quả `p = 0,018` không vượt qua ngưỡng này dù thấp hơn 0,05.

**Holm** là thủ tục từng bước, thường ít bảo thủ hơn Bonferroni:

1. Sắp xếp `m` p-value từ nhỏ đến lớn.
2. Ở vị trí `i`, so p-value với `α / (m - i + 1)`.
3. Nếu vượt ngưỡng, dừng thủ tục; kết quả đó và các kết quả phía sau không được bác bỏ theo thủ tục.
4. Nếu không vượt ngưỡng, bác bỏ giả thuyết tương ứng và chuyển sang vị trí kế tiếp.

Ví dụ minh họa bốn phép so sánh đã định trước, với các p-value hợp lệ tại mốc phân tích cố định:

| Thứ tự sau sắp xếp | p-value chưa điều chỉnh | Ngưỡng Holm khi α = 0,05 | Kết luận theo thủ tục |
|---|---:|---:|---|
| 1 | 0,004 | 0,0125 | Bác bỏ giả thuyết không tương ứng |
| 2 | 0,018 | Khoảng 0,0167 | Không bác bỏ; dừng thủ tục |
| 3 | 0,041 | 0,0250 nếu đến bước này | Không bác bỏ do đã dừng |
| 4 | 0,220 | 0,0500 nếu đến bước này | Không bác bỏ do đã dừng |

Không được bỏ kết quả thứ hai rồi tiếp tục “thử vận may” với kết quả thứ ba. Bonferroni và Holm ở đây xử lý họ so sánh đã nêu; chúng không tự chữa p-value đầu vào đã bị chọn qua các lần xem tùy tiện.

### 5.3. FDR: phù hợp với một số mục tiêu khám phá

FDR là kỳ vọng của tỷ lệ kết luận dương giả trong số các kết luận được chọn, với tỷ lệ được quy ước bằng 0 khi không chọn kết luận nào. Nó khác FWER: cho phép một mức sai trong danh sách phát hiện thay vì tập trung vào xác suất có bất kỳ sai nào.

Các thủ tục như Benjamini–Hochberg có thể hữu ích khi sàng lọc nhiều giả thuyết để nghiên cứu tiếp. Bảo đảm của thủ tục tiêu chuẩn cần những điều kiện về tính hợp lệ của p-value và cấu trúc phụ thuộc, chẳng hạn độc lập hoặc một số dạng phụ thuộc dương.

FDR 5% **không** có nghĩa mỗi kết luận có xác suất sai 5%, cũng không có nghĩa trong mọi lần chạy chính xác 5% kết quả được chọn sẽ sai. Không nên tự chọn FDR cho một quyết định ra mắt rủi ro cao chỉ vì nó cho nhiều kết quả đạt hơn.

### 5.4. Giảm số kết luận xác nhận trước khi tăng độ phức tạp

Trong thực tế sản phẩm, cách hiệu quả thường là:

- Chọn một chỉ số chính gắn trực tiếp với giả thuyết giá trị.
- Giữ chỉ số bảo vệ để kiểm tra các tổn hại không chấp nhận được, với quy tắc rõ ràng.
- Ghi nhãn chỉ số phụ và phân tích phân khúc là xác nhận hoặc khám phá.
- Nếu có thứ tự kiểm định phân cấp, định nghĩa cả thứ tự và điều kiện chuyển bước bằng một phương pháp hợp lệ.
- Dùng phát hiện khám phá để thiết kế thử nghiệm tiếp theo, thay vì trình bày như bằng chứng đã xác nhận.

Một bảng có cột p-value điều chỉnh nhưng chỉ hiển thị các hàng thuận lợi vẫn không minh bạch. Báo cáo phải giữ được tập kết luận ban đầu và các phân tích bổ sung đã thực hiện.

## 6. Sản phẩm mẫu: biên bản quyết định onboarding cho ứng dụng cộng tác

### 6.1. Giả thuyết và kế hoạch ban đầu

Một sản phẩm cộng tác muốn giúp nhóm mới nhận ra giá trị sớm hơn. Biến thể B thêm hướng dẫn tạo dự án và lời nhắc mời đồng đội.

Kế hoạch minh họa:

| Thành phần | Quy định trước khi chạy |
|---|---|
| Vấn đề người dùng | Nhóm mới chưa biết bước tiếp theo sau khi đăng ký |
| Giả thuyết | Hướng dẫn mới tăng tỷ lệ nhóm hoàn thành thiết lập cộng tác |
| Đơn vị phân bổ | Workspace mới; một workspace giữ nguyên một phiên bản |
| Chỉ số chính | Tỷ lệ workspace tạo dự án và mời ít nhất một đồng đội trong 7 ngày từ lúc được phân bổ |
| Mẫu số | Toàn bộ workspace đủ điều kiện đã được phân bổ, theo quy tắc định trước |
| So sánh xác nhận | Một so sánh B với A trên chỉ số chính |
| Thiết kế | Phân tích cố định, kiểm định hai phía ở mức 0,05 |
| Lịch minh họa | Tuyển trong 21 ngày liên tiếp, sau đó chờ workspace cuối cùng đủ 7 ngày theo dõi |
| Chỉ số bảo vệ | Lỗi tạo dự án và yêu cầu hỗ trợ liên quan onboarding, có định nghĩa và ngưỡng riêng |
| Phân tích khám phá | Kết quả theo kênh thu hút và quy mô nhóm |

Cỡ mẫu phải được lập kế hoạch bằng dữ liệu nền và giả định phù hợp trước khi chạy. Lịch 21 ngày trong ví dụ không bảo đảm tự động đủ công suất cho mọi sản phẩm. Nếu không đủ mẫu vào ngày kết thúc, nhóm vẫn phân tích và báo cáo độ bất định theo kế hoạch, thay vì kéo dài chỉ vì kết quả chưa đạt ngưỡng.

Đơn vị phân tích phải tôn trọng phân bổ theo workspace. Đếm nhiều thành viên trong cùng workspace như các quan sát độc lập sẽ tạo một sai số khác mà điều chỉnh nhiều phép kiểm định không sửa được.

### 6.2. Cám dỗ ở giữa thử nghiệm

Trong ví dụ giả định, p-value thông thường trên bảng điều khiển thay đổi như sau:

| Lần xem ngoài kế hoạch | p-value hiển thị | Phản ứng dễ mắc |
|---|---:|---|
| Sau vài ngày đầu | 0,031 | “Đã thắng, ra mắt ngay” |
| Giữa giai đoạn tuyển | 0,110 | “Chắc cần thêm mẫu” |
| Gần cuối giai đoạn tuyển | 0,048 | “Chốt trước khi nó tăng lại” |

Các giá trị chỉ minh họa sự dao động, không phải dữ liệu dùng để tính lại kết quả của ví dụ. Điều sai không phải p-value tăng hay giảm, mà là lựa chọn thời điểm quyết định theo đường đi của p-value.

Hơn nữa, chỉ số cần 7 ngày để trưởng thành. Nhóm không được coi workspace mới tham gia hôm qua là “không kích hoạt trong 7 ngày”, hoặc thay chỉ số thành kích hoạt trong 1 ngày khi thấy kết quả nhanh hơn có lợi. Nếu cần quyết định sớm hơn dựa trên một chỉ số dẫn dắt, mối liên hệ và vai trò của chỉ số đó phải được xác định riêng.

### 6.3. Diễn giải kết quả cuối đúng mức

Giả sử đến mốc phân tích hợp lệ, mỗi nhánh có 6.000 workspace đã đủ thời gian theo dõi:

| Nhánh | Workspace đạt chỉ số chính | Tổng workspace | Tỷ lệ |
|---|---:|---:|---:|
| A | 1.200 | 6.000 | 20,0% |
| B | 1.320 | 6.000 | 22,0% |

Ước lượng chênh lệch là `22% - 20% = 2 điểm phần trăm`, tương đương tăng tương đối 10% so với A. Với xấp xỉ chuẩn đơn giản cho hai tỷ lệ độc lập, khoảng tin cậy 95% cho chênh lệch xấp xỉ từ **0,54 đến 3,46 điểm phần trăm**.

Phép tính minh họa:

```text
SE = sqrt[0,20 × 0,80 / 6000 + 0,22 × 0,78 / 6000]
   ≈ 0,00743

Khoảng tin cậy ≈ 0,02 ± 1,96 × 0,00743
              ≈ [0,0054; 0,0346]
```

Đây là khoảng tin cậy thông thường cho ví dụ một lần phân tích cuối hợp lệ, giả định workspace độc lập và dữ liệu đáp ứng thiết kế. Không áp dụng nguyên khoảng này cho một quy trình dừng tùy ý hay nhiều so sánh chưa điều chỉnh.

Kết quả cho thấy bằng chứng cải thiện so với 0 trong thiết kế minh họa, nhưng còn ba câu hỏi kinh doanh:

- Mức cải thiện có xứng đáng với chi phí xây dựng và duy trì không?
- Chỉ số bảo vệ đã được đánh giá đủ để tránh gây tổn hại chưa?
- Cải thiện thiết lập cộng tác có dẫn đến giá trị lâu dài, hay chỉ tăng hành động nhất thời?

Nếu doanh nghiệp cần bằng chứng rằng tác động thật vượt **2 điểm phần trăm**, khoảng trên chưa đủ để khẳng định điều đó vì cận dưới còn thấp hơn 2. Cũng cần phân biệt hiệu ứng tối thiểu dùng để lập kế hoạch công suất với ngưỡng giá trị kinh doanh dùng để ra mắt; hai khái niệm không tự động giống nhau.

### 6.4. Không cứu kết quả bằng phân khúc thắng

Giả sử kết quả tổng thể chưa rõ nhưng nhóm tìm thấy `p < 0,05` ở workspace nhỏ từ một kênh thu hút sau khi thử nhiều cách chia. Kết luận phù hợp là có một **giả thuyết phân khúc đáng kiểm chứng**, không phải đã xác nhận chỉ nên ra mắt cho phân khúc đó.

“Có ý nghĩa ở nhóm nhỏ” và “không có ý nghĩa ở nhóm lớn” cũng không tự chứng minh hai hiệu ứng khác nhau. Muốn khẳng định khác biệt giữa các phân khúc, cần phân tích tương tác hoặc so sánh hiệu ứng phù hợp, cùng quy tắc nhiều phép kiểm định nếu có nhiều phân khúc.

### 6.5. Đầu ra hoàn chỉnh và nhánh ngoại lệ

Để khép kín tình huống, dùng đúng dữ liệu cuối ở mục 6.3 và bổ sung **giả định minh họa**: người phân tích xác nhận đơn vị workspace, phân bổ và ghi sự kiện không có vấn đề đã biết; các lần xem ở mục 6.2 đã được ghi nhận nhưng không dẫn đến dừng, gia hạn hay thay đổi phân tích. Báo cáo chỉ số bảo vệ theo quy tắc riêng chưa được ký xác nhận. Đây là ca giả định, không phải kết quả của một sản phẩm thực tế.

**Biên bản quyết định đã điền**:

| Trường | Nội dung chốt trong biên bản |
|---|---|
| Quyết định được hỗ trợ | Có đưa hướng dẫn onboarding B vào kế hoạch ra mắt hay không |
| Thiết kế thực tế | Tuyển workspace mới trong 21 ngày; chờ workspace cuối đủ 7 ngày; phân tích cuối cố định, hai phía, α = 0,05 |
| Họ kết luận xác nhận | Chỉ B với A trên tỷ lệ workspace tạo dự án và mời ít nhất một đồng đội trong 7 ngày; không thêm kết luận xác nhận từ phân khúc |
| Kết quả chính | A: 1.200/6.000 = 20%; B: 1.320/6.000 = 22%; chênh lệch +2 điểm phần trăm, khoảng tin cậy 95% xấp xỉ [0,54; 3,46] điểm phần trăm |
| Kết luận được phép | Có bằng chứng cải thiện so với 0 theo thiết kế minh họa; chưa chứng minh tác động thật vượt +2 điểm phần trăm |
| Kết quả khám phá | Theo kênh thu hút và quy mô nhóm; chỉ dùng để đề xuất giả thuyết tiếp theo, không đổi kết luận xác nhận |
| Quyết định hiện tại | **HOLD triển khai rộng**: giữ nguyên phương án hiện hành vì còn thiếu xác nhận chỉ số bảo vệ và đánh giá giá trị so với chi phí |
| Người xử lý bước tiếp | Nhà phân tích hoàn tất báo cáo bảo vệ; PM đối chiếu chi phí và ngưỡng giá trị đã chốt; người phụ trách vận hành xác nhận khả năng rollback |
| Điều kiện mở lại quyết định | Có đủ ba xác nhận trên; dùng cùng kết quả cuối đã khóa, không thu thêm mẫu chỉ để làm cận dưới hoặc p-value đẹp hơn |

**Bảng quy tắc nghiệm thu biên bản**, đọc theo thứ tự ưu tiên từ trên xuống:

| Given: điều kiện đầu vào | When: sự kiện cần xử lý | Then: hành động và phát biểu được phép |
|---|---|---|
| Có sự cố nghiêm trọng theo quy tắc vận hành | Phát hiện trước hoặc sau mốc phân tích | Rollback/tạm dừng theo quyền đã giao; ghi sự cố, không gọi đây là bằng chứng thống kê A thắng |
| Không có sự cố nghiêm trọng nhưng dữ liệu hoặc phân bổ chưa được xác nhận | Đội yêu cầu kết luận A/B | Hoãn kết luận hiệu quả để điều tra; không chuyển thẳng sang xem p-value |
| Dữ liệu hợp lệ nhưng chưa tới mốc cuối hoặc chưa đủ 7 ngày theo dõi | Bảng hiệu quả có tín hiệu tốt | Tiếp tục theo kế hoạch; không dừng sớm theo p-value thông thường |
| Đã tới mốc cuối, dữ liệu hợp lệ và có kết quả như mục 6.3, nhưng báo cáo bảo vệ còn thiếu | Họp quyết định ra mắt | Ghi bằng chứng chính là dương nhưng giữ HOLD triển khai rộng; yêu cầu hoàn tất điều kiện còn thiếu |
| Đã tới mốc cuối, dữ liệu hợp lệ, đủ xác nhận bảo vệ, giá trị và rollback | Họp lại trên kết quả đã khóa | PM quyết định phạm vi triển khai theo các điều kiện đã chốt; không tự nâng phát biểu thành tác động chắc chắn vượt 2 điểm phần trăm |

**Vì sao thiết kế như vậy?**

1. **Một workspace là một đơn vị:** thành viên cùng nhóm tác động lẫn nhau, nên giữ phân bổ và phân tích ở workspace để không phóng đại số quan sát độc lập.
2. **Chờ trọn cửa sổ 7 ngày:** cho mọi workspace cơ hội đạt chỉ số như nhau; lịch tuyển 21 ngày không đồng nghĩa được tính ngay tỷ lệ 7 ngày cho lượt tuyển cuối.
3. **Một họ xác nhận nhỏ, khóa trước:** giả thuyết giá trị nói về thiết lập cộng tác tổng thể, nên không dùng kênh thu hút thuận lợi để thay kết luận đã hứa kiểm chứng.
4. **Tách bằng chứng khỏi quyền ra mắt:** hiệu ứng chính dương không thay cho xác nhận vận hành, chỉ số bảo vệ hay lợi ích kinh doanh; HOLD là một quyết định hoàn chỉnh khi thiếu các đầu vào đó.

**Ngoại lệ quan trọng:** nếu nhật ký cho thấy đội thật sự đã dừng ở lần xem có p-value 0,031, không dùng biên bản kết luận xác nhận ở trên dù sau đó có đủ 6.000 workspace mỗi nhánh. Phải mô tả chính xác quy trình đã thay đổi, hạ kết quả về khám phá nếu chưa có suy luận hợp lệ và lập thử nghiệm xác nhận mới. Thu thêm mẫu sau một quyết định sai không tự khôi phục thiết kế ban đầu.

## 7. Nếu nhóm đã xem nhiều lần hoặc dừng sai thì làm gì?

Không thể xóa lịch sử ra quyết định bằng cách đổi tên báo cáo thành “phân tích cuối”. Cách khắc phục phụ thuộc việc gì đã xảy ra.

### Trường hợp A: Đã xem, nhưng không đổi thiết kế hoặc quyết định

Ghi lại những lần xem và xác nhận:

- Không dừng hoặc gia hạn dựa trên hiệu quả quan sát.
- Không thay chỉ số, quần thể, hướng kiểm định hay cách lọc.
- Phân tích cuối vẫn tuân thủ kế hoạch ban đầu.

Việc một người nhìn thấy dữ liệu không tự động làm phép phân tích cuối vô hiệu nếu quy trình thực tế vẫn cố định. Tuy nhiên, cần kiểm tra thay vì chỉ tuyên bố rằng việc xem “không ảnh hưởng”.

### Trường hợp B: Đã dừng, gia hạn hoặc chọn chỉ số theo kết quả

Không tiếp tục gắn ý nghĩa ban đầu cho p-value thông thường. Báo cáo rõ sai lệch và coi kết quả là bằng chứng khám phá, trừ khi nhóm phân tích xác định được một cách suy luận hợp lệ phản ánh đầy đủ quy trình đã diễn ra.

Một hướng chắc chắn hơn thường là:

1. Dùng dữ liệu hiện có để hiểu vấn đề, ước lượng thận trọng và xây giả thuyết.
2. Chốt một thiết kế xác nhận mới trước khi thu thập dữ liệu xác nhận.
3. Dùng dữ liệu mới, có tính độc lập phù hợp với thử nghiệm cũ và hành vi người dùng.
4. Không gộp dữ liệu cũ đã được dùng để chọn giả thuyết vào phép kiểm định mới như thể đó là dữ liệu chưa từng được xem.

“Chạy thêm đến khi không còn ý nghĩa” không phải cách sửa. Cũng không nên tự chọn một mức alpha nhỏ hơn sau khi thấy kết quả rồi khẳng định đã kiểm soát toàn bộ sai số. Những hiệu chỉnh hậu kiểm chỉ có ý nghĩa khi phản ánh đúng cơ chế lựa chọn và có cơ sở phương pháp rõ ràng.

### Trường hợp C: Kinh doanh buộc phải ra mắt trước khi có bằng chứng đủ mạnh

Có thể ra quyết định trong bất định, nhưng phải gọi đúng tên:

- “Ra mắt có kiểm soát để giải quyết vấn đề vận hành hoặc tận dụng cơ hội”, không phải “A/B đã chứng minh thắng”.
- Nêu bằng chứng hiện có, điều chưa biết và tổn thất có thể xảy ra.
- Giới hạn phạm vi, có cách rollback và tiếp tục theo dõi tác hại.
- Ghi nhận rằng thay đổi phạm vi triển khai có thể kết thúc khả năng rút ra kết luận nhân quả theo thử nghiệm ban đầu.

Quản lý sản phẩm là ra quyết định với ràng buộc thực tế, không phải buộc mọi quyết định phải đợi một ngưỡng thống kê. Nhưng tính cấp bách không làm bằng chứng mạnh lên.

## 8. Mẫu quy ước ra quyết định trước khi chạy

Có thể đưa nội dung sau vào bản thiết kế thử nghiệm. Đây là mẫu cần điền, không phải kế hoạch áp dụng nguyên xi cho mọi sản phẩm.

```text
Quyết định cần hỗ trợ:
Vấn đề người dùng và giả thuyết giá trị:
Đơn vị phân bổ; quần thể và quy tắc đưa vào phân tích:
Chỉ số chính; tử số, mẫu số, cửa sổ trưởng thành:
Họ kết luận xác nhận; chỉ số/phân khúc chỉ dùng để khám phá:
Thiết kế: cố định / tuần tự theo nhóm / hợp lệ theo thời gian / khác:
Mức ý nghĩa hoặc tiêu chí ra quyết định; hướng kiểm định:
Cỡ mẫu, giả định công suất và mức tác động dùng khi lập kế hoạch:
Lịch tuyển, mốc phân tích, lượng thông tin tối đa và quy tắc thiếu mẫu:
Cách điều chỉnh nhiều phép so sánh:
Ngưỡng và người có quyền dừng vì an toàn/chất lượng dữ liệu:
Ai được xem hiệu quả theo biến thể; được phép hành động thế nào:
Ngưỡng giá trị kinh doanh; điều kiện ra mắt và rollback:
Cách ghi nhận, phê duyệt và báo cáo sai lệch khỏi kế hoạch:
```

Khi viết kết luận, nên trả lời ngắn gọn bốn điều:

1. **Thiết kế nào đã thực sự được thực hiện?** Có sai lệch nào không?
2. **Kết quả nào là xác nhận?** Ước lượng, độ bất định và điều chỉnh tương ứng là gì?
3. **Kết quả nào chỉ là khám phá?** Cần kiểm chứng thêm điều gì?
4. **Quyết định sản phẩm là gì?** Ra mắt, thử tiếp, sửa giả thuyết hay không đầu tư, và vì sao?

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dừng ngay ở ngày đầu thấy p-value thông thường dưới 0,05 | Chọn thời điểm thuận lợi làm mất bảo đảm của kiểm định một lần cuối; dễ đầu tư vào tín hiệu nhiễu | Sai: “thấy 0,04 là dừng”. Đúng: ra quyết định đúng mốc cố định, hoặc thiết kế trước ranh giới tuần tự hợp lệ |
| Thấy p = 0,07 ở mốc cuối rồi gia hạn thêm một tuần | Mốc dừng bị điều kiện hóa theo kết quả; báo cáo cuối che giấu một lần thử lại | Khóa kết quả theo lịch đã chốt và báo độ bất định; nếu cần thêm bằng chứng, lập kế hoạch mới thay vì âm thầm nối dữ liệu |
| Bỏ p-value nhưng dừng khi khoảng tin cậy 95% thông thường không chứa 0 | Đổi cách hiển thị mà giữ cùng cơ chế lựa chọn thời điểm; khoảng cố định không bảo đảm bao phủ đồng thời theo thời gian | Dùng khoảng tại lần phân tích cố định hoặc dải tin cậy tuần tự phù hợp; ghi rõ loại khoảng trong báo cáo |
| Điều chỉnh Bonferroni cho bốn biến thể rồi vẫn kiểm tra mỗi giờ để chọn lúc thắng | Chỉ xử lý chiều nhiều biến thể, bỏ sót chiều nhiều lần xem; p-value đầu vào không còn như giả định | Liệt kê cả hai chiều trong thiết kế và dùng phương pháp xử lý chung; không lấy điều chỉnh số biến thể thay cho thiết kế tuần tự |
| Chọn phân khúc có p = 0,02 sau khi xem nhiều nhóm, rồi gọi đó là họ xác nhận duy nhất | Chọn họ sau kết quả che giấu số cơ hội phát hiện; kế hoạch ra mắt nhắm sai nhóm | Giữ tập so sánh ban đầu trong báo cáo; đánh dấu phân khúc là khám phá và xác nhận bằng thiết kế cùng dữ liệu mới phù hợp |
| Không thấy chỉ số bảo vệ giảm có ý nghĩa thống kê nên ghi “đã chứng minh an toàn” | Thiếu công suất hoặc cửa sổ đo có thể che tác hại; không bác bỏ H0 không chứng minh không có hại | Nêu biên giảm chấp nhận được, thời gian đo và phân tích đủ sức đánh giá biên; nếu thiếu, ghi chưa đủ bằng chứng và hạn chế triển khai |
| Coi workspace mới tham gia một ngày là không đạt kích hoạt trong 7 ngày | Mẫu chưa trưởng thành làm sai định nghĩa tử số và cơ hội đạt chỉ số; kết luận sớm không cùng đối tượng với kế hoạch | Chờ lượt tuyển cuối đủ 7 ngày rồi dùng đúng mẫu số đã định; không lọc theo kết quả hay đổi sang cửa sổ 1 ngày sau khi xem |

## Bài thực hành

Các bài độc lập; số liệu đều giả định. Mỗi bài cần ghi rõ kết luận được phép và điều không thể suy ra.

**Bài 1. Phân loại quy tắc xem và dừng.** Một nhóm lên kế hoạch chạy A/B trong ba tuần, phân tích cố định ở cuối. Mỗi ngày nhóm xem p-value thông thường và dừng ngay khi nhỏ hơn 0,05. Nhóm nói: “Ngưỡng của chúng tôi luôn là 5%, nên nguy cơ kết luận nhầm vẫn là 5%.” Đầu ra: chỉ ra chỗ sai trong 2–3 câu; đề xuất hai thiết kế thay thế và ghi một việc theo dõi vận hành vẫn được phép trong mỗi thiết kế.

**Bài 2. Tính Holm đúng từng bước.** Có bốn so sánh xác nhận H1–H4 với đối chứng, đã khóa trước và chỉ phân tích một lần cuối. Các p-value hợp lệ tương ứng là `0,003; 0,021; 0,034; 0,200`. Dùng Holm với `α = 0,05`. Đầu ra: bảng bốn hàng gồm giả thuyết, p-value, ngưỡng tại bước nếu được đi tới và quyết định; chỉ rõ điểm dừng thủ tục. Không dùng quy tắc “p < 0,05 thì đạt” cho từng hàng.

**Bài 3. Xử lý cửa sổ chưa trưởng thành.** Chỉ số chính là mua hàng trong 14 ngày sau phân bổ; thử nghiệm mới bắt đầu tuyển từ ngày 1 và vẫn đang tuyển vào ngày 10. Nhóm muốn dừng ngày 10 vì tỷ lệ hiện tại của B cao hơn A. Kế hoạch là tuyển hết ngày 21 và chờ lượt cuối đủ 14 ngày. Đầu ra: nêu ít nhất hai vấn đề ngoài việc xem nhiều lần, xác định mốc sớm nhất để mọi đối tượng có đủ cửa sổ theo lịch này, và viết hướng xử lý không thay chỉ số theo kết quả.

**Bài 4. Soạn hướng xác nhận phân khúc.** Một A/B dùng tỷ lệ kích hoạt 7 ngày, đơn vị workspace, kế hoạch cố định đã kết thúc với kết quả tổng thể chưa rõ ràng. Nhóm đã khám phá 12 phân khúc không định trước, thấy phân khúc X có p-value thông thường 0,02 và muốn ra mắt với thông điệp “Đã chứng minh hiệu quả cho phân khúc này”. Chưa có dữ liệu nền riêng của X và chưa có kiểm tra khác biệt hiệu ứng giữa X với phần còn lại. Đầu ra: viết lại kết luận trong hai câu; lập bản thiết kế xác nhận ngắn gồm quần thể, chỉ số, họ so sánh, phương pháp xem/dừng, dữ liệu cần để tính cỡ mẫu và điều kiện chưa được ra mắt. Nêu riêng phải làm gì nếu muốn tuyên bố hiệu quả khác nhau giữa các phân khúc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ngưỡng cho một lần phân tích không kiểm soát tự động quy trình dừng ở lần thuận lợi. Đó là lựa chọn cỡ mẫu theo dữ liệu, không còn là thiết kế cố định ban đầu. Hai cách thay thế: (a) giữ lịch cố định, chỉ kết luận ở mốc cuối và tiếp tục theo dõi mất sự kiện mỗi ngày; (b) thiết kế trước phương pháp tuần tự với lịch/lượng thông tin, ranh giới dừng và phân tích phù hợp, đồng thời theo dõi lỗi dịch vụ theo quy tắc an toàn riêng. Cả hai đều cho phép bảo vệ vận hành mà không dùng p-value thông thường làm lệnh thắng bất kỳ lúc nào.

**Bài 2.** Các p-value đã có thứ tự tăng dần:

| Giả thuyết | p-value | Ngưỡng Holm | Quyết định |
|---|---:|---:|---|
| H1 | 0,003 | 0,0125 | Bác bỏ H1 |
| H2 | 0,021 | Khoảng 0,0167 | Không bác bỏ; dừng thủ tục |
| H3 | 0,034 | 0,025 nếu đến bước này | Không bác bỏ vì đã dừng ở H2 |
| H4 | 0,200 | 0,05 nếu đến bước này | Không bác bỏ vì đã dừng ở H2 |

Chỉ H1 được bác bỏ. Không bỏ qua H2 để tìm kết quả thuận lợi phía sau; Holm đòi các bước trước đều vượt qua thì mới xét bước tiếp.

**Bài 3.** Ngày 10 chưa đối tượng nào có trọn cửa sổ 14 ngày; người tuyển sau còn có thời gian theo dõi ngắn hơn người tuyển trước. Nếu coi mọi người chưa mua là không mua trong 14 ngày thì chỉ số đã bị thay đổi; mẫu và chu kỳ hành vi cũng có thể chưa đủ theo thiết kế. Dừng tuyển hết ngày 21 thì phải chờ thêm đủ 14 ngày kể từ thời điểm phân bổ cuối, xấp xỉ hết ngày 35 nếu chốt cuối ngày 21. Mốc chính xác dùng dấu thời gian và múi giờ đã chốt. Tiếp tục theo kế hoạch, kiểm tra chất lượng dữ liệu và an toàn riêng; không đổi sang mua trong 1 hoặc 7 ngày để chốt nhanh. Mô hình thời gian đến sự kiện chỉ là lựa chọn khác khi được thiết kế phù hợp, không là cách tự cứu kết quả sau khi xem.

**Bài 4.** Kết luận có thể là: “Phân tích khám phá gợi ý khả năng cải thiện kích hoạt ở phân khúc X. Thử nghiệm hiện tại chưa xác nhận hiệu quả riêng cho X và chưa chứng minh tác động ở X khác các nhóm khác.” Bản thiết kế xác nhận hợp lý:

- Khóa định nghĩa X dựa trên đặc điểm có trước phân bổ, rồi phân bổ workspace mới đủ điều kiện vào A/B; không chọn X theo hành vi sau tác động.
- Chỉ số chính là kích hoạt trong 7 ngày, mẫu số là toàn bộ workspace đã phân bổ đủ điều kiện theo quy tắc chốt trước.
- Nếu chỉ xác nhận giá trị trong X, họ xác nhận chỉ gồm một so sánh B với A trong X; không tiếp tục lựa chọn lại giữa 12 nhóm bằng cùng dữ liệu. Dữ liệu mới phải có tính độc lập phù hợp và xử lý ảnh hưởng tồn dư nếu có.
- Chọn mốc cuối cố định với α hai phía 0,05; định trước lịch tuyển và chờ đủ 7 ngày, quy tắc thiếu mẫu và theo dõi an toàn; không quyết định theo p-value hằng ngày.
- Thu thập tỷ lệ nền của X, hiệu ứng cần phát hiện, công suất mong muốn và lưu lượng workspace độc lập để tính cỡ mẫu/lịch. Đề chưa có các đầu vào đó nên không thể chốt số mẫu đáng tin cậy.
- Chưa ra mắt chỉ vì p = 0,02 khám phá; cần bằng chứng xác nhận phù hợp, chỉ số bảo vệ và giá trị so với chi phí theo tiêu chí đã chốt. Nếu muốn tuyên bố khác biệt tác động giữa X và phần còn lại, phải thiết kế kiểm định tương tác/so sánh hiệu ứng, đủ mẫu ở các nhóm và xử lý họ kết luận tương ứng; so hai nhãn có/không có ý nghĩa là không đủ.

</details>

## Câu hỏi tự kiểm tra

1. Một nhà phân tích nhìn hiệu quả mỗi ngày nhưng không đổi kế hoạch, mẫu hay quyết định; điều đó có tự động làm kiểm định cuối cố định vô hiệu không? Vì sao?
2. Khoảng tin cậy 95% tại một mốc khác dải tin cậy tuần tự ở bảo đảm nào?
3. Vì sao phải xác định họ giả thuyết theo quyết định cần bảo vệ thay vì tách mỗi hàng thuận lợi thành một họ?
4. Bonferroni và Holm có bắt buộc các phép kiểm định độc lập không? Chúng có tự chữa các p-value bị chọn qua thời điểm dừng tùy ý không?
5. FDR 5% có nghĩa là mỗi phát hiện riêng lẻ có xác suất sai 5% hay không? Nó khác FWER ở đâu?
6. Nếu đổi sang chính sách Bayes với ngưỡng hậu nghiệm 95%, có thể mặc định gọi đó là bảo đảm báo động giả 5% và giữ mọi quy tắc dừng cũ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không tự động.** Bảo đảm phụ thuộc quy trình thực tế; nếu thiết kế cố định được giữ nguyên, chỉ nhìn không tự thay quy tắc chọn mẫu hay kết luận. Tuy vậy cần nhật ký và kiểm tra không có ảnh hưởng ngầm như đổi hướng kiểm định hoặc gia hạn.
2. **Khoảng cố định bảo đảm bao phủ tại mốc được thiết kế; dải tuần tự bảo đảm đồng thời qua các mốc theo giả định của phương pháp.** Vì vậy không thể nhìn khoảng cố định liên tục và dừng khi thuận lợi rồi diễn giải như dải tuần tự.
3. **Vì sai số cần kiểm soát gắn với toàn bộ tập cơ hội đưa ra thông điệp hoặc chọn tính năng.** Chia họ sau khi xem kết quả che giấu cơ chế lựa chọn, nên không còn bảo vệ quyết định như đã hứa.
4. **Không cần độc lập để Bonferroni hoặc Holm kiểm soát FWER khi các p-value thành phần hợp lệ.** Chúng không tự sửa p-value đã mất tính hợp lệ do chọn thời điểm dừng; nhiều so sánh và nhiều lần xem phải được xử lý phù hợp cùng nhau.
5. **Không.** FDR kiểm soát kỳ vọng tỷ lệ phát hiện sai trong các phát hiện được chọn, không phải xác suất sai cho từng phát hiện; FWER kiểm soát xác suất có ít nhất một bác bỏ nhầm trong họ. Hai mục tiêu dẫn tới đánh đổi khác nhau.
6. **Không.** Hậu nghiệm và xác suất báo động giả là hai đại lượng khác nhau; chính sách Bayes cần mô hình, tiên nghiệm, tổn thất và quy tắc ra quyết định đã xác định. Muốn hứa về báo động giả phải đánh giá bảo đảm đó cho toàn bộ chính sách, không đổi nhãn 95% thành 5%.

</details>

## Checklist trước khi xuất bản

- [ ] Có bản kế hoạch được khóa trước khi xem hiệu quả, ghi người phê duyệt và thời điểm, không chỉ là ghi nhớ sau thử nghiệm.
- [ ] Đơn vị phân bổ và phân tích khớp nhau; các phụ thuộc như thành viên cùng workspace đã được xử lý đúng.
- [ ] Chỉ số chính có tử số, mẫu số, điều kiện đủ tiêu chuẩn và cửa sổ trưởng thành kiểm chứng được.
- [ ] Lịch tuyển, mốc cuối hoặc lượng thông tin tối đa và cách xử lý thiếu mẫu đã được nêu rõ, không phụ thuộc kết quả đang thấy.
- [ ] Quyền xem hiệu quả, những hành động được phép và phương pháp cố định/tuần tự được ghi đúng với hệ thống thực tế.
- [ ] Toàn bộ họ kết luận xác nhận, số so sánh và phương pháp điều chỉnh đã được liệt kê; phần khám phá được dán nhãn riêng.
- [ ] Có quy tắc an toàn/chất lượng dữ liệu riêng và người được quyền dừng; không dùng “không có ý nghĩa” để tuyên bố an toàn.
- [ ] Mẫu đã đủ cửa sổ đo tại lần phân tích hợp lệ; nếu không, báo cáo ghi đúng giới hạn thay vì thay định nghĩa chỉ số.
- [ ] Báo cáo giữ cả kết quả thuận lợi lẫn không thuận lợi, nêu hiệu ứng, độ bất định, đơn vị điểm phần trăm hoặc tăng tương đối và điều chỉnh tương ứng.
- [ ] Nhật ký sai lệch đã được đối chiếu; quyết định ra mắt, HOLD hoặc thử lại nêu điều kiện giá trị, chỉ số bảo vệ, rollback và nhu cầu dữ liệu mới.

## Kết luận

Để một thử nghiệm hỗ trợ định vị sản phẩm, ưu tiên tính năng và quyết định ra mắt, nhóm cần bảo vệ **quy trình tạo bằng chứng**, không chỉ chọn một ngưỡng trên báo cáo. Chốt trước cách xem, cách dừng và họ kết luận; dùng phương pháp phù hợp nếu muốn quyết định tuần tự; tách kết quả xác nhận khỏi khám phá; luôn đọc mức tác động cùng độ bất định và giá trị kinh doanh. Khi quy trình đã thay đổi theo kết quả, hãy nói rõ giới hạn thay vì tìm một con số đẹp để hợp thức hóa quyết định.

## Tài liệu tham khảo

1. [NIST/SEMATECH e-Handbook — Bonferroni's method](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm). Tra bất đẳng thức Bonferroni và cách bảo vệ đồng thời một tập so sánh đã xác định trước; ví dụ NIST dùng bối cảnh so sánh trung bình.
2. [R stats — Adjust P-values for Multiple Comparisons](https://stat.ethz.ch/R-manual/R-devel/library/stats/help/p.adjust.html). Tra các phương pháp Bonferroni, Holm, BH/BY, mục tiêu FWER so với FDR và tài liệu gốc của các thủ tục.
3. [Johari, Pekelis và Walsh — Always Valid Inference: Bringing Sequential Analysis to A/B Testing](https://arxiv.org/abs/1512.04922). Tra vấn đề chọn cỡ mẫu bằng việc theo dõi liên tục và nền tảng p-value/khoảng tin cậy hợp lệ theo thời gian cho A/B.
4. [Howard, Ramdas, McAuliffe và Sekhon — Time-uniform, nonparametric, nonasymptotic confidence sequences](https://arxiv.org/abs/1810.08240). Tra định nghĩa và bảo đảm bao phủ đồng thời theo thời gian của dải tin cậy tuần tự, cùng các giả định cần kiểm tra.
