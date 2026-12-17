# Xác định kết quả phân tích sẽ thay đổi quyết định như thế nào

> **Câu hỏi định hướng:** “Nếu kết quả phân tích là A, chúng ta sẽ làm gì; nếu kết quả là B, chúng ta sẽ làm khác đi như thế nào?” Nếu không trả lời được, bài toán phân tích có thể chưa được kết nối với một quyết định thực tế.

Trong chương **Câu hỏi kinh doanh** của module **DATA_ANALYTICS**, mục tiêu là chuyển một nhu cầu kinh doanh thành kế hoạch phân tích dữ liệu có thể hành động. Python hoặc R giúp khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo; nhưng giá trị của kết quả chỉ xuất hiện khi nó giúp người ra quyết định lựa chọn, thay đổi hoặc giữ nguyên một hành động trên cơ sở bằng chứng.

Sau bài này, người học có thể: xác định quyết định và các phương án trước khi phân tích; viết quy tắc nối kết quả với hành động; quy đổi độ lớn tác động thành lợi ích/chi phí; diễn giải bất định và điều kiện bảo vệ; cuối cùng trình bày một khuyến nghị rõ ràng mà không vượt quá bằng chứng.

## 1. Bắt đầu từ quyết định, rồi mới xác định thông tin cần có

Ba câu hỏi sau nghe tương tự nhau nhưng phục vụ các quyết định khác nhau:

| Câu hỏi ban đầu | Quyết định cần hỗ trợ | Kết quả phân tích có thể thay đổi hành động |
|---|---|---|
| “Vì sao người dùng không hoàn tất đặt chỗ?” | Ưu tiên sửa bước nào trong hành trình đặt chỗ? | Bước có tỷ lệ rơi cao, lượng người bị ảnh hưởng lớn và nguyên nhân có thể can thiệp là ứng viên ưu tiên kiểm tra. |
| “Thông báo nhắc đặt chỗ có hiệu quả không?” | Triển khai thông báo cho tất cả người dùng đủ điều kiện, thử tiếp hay dừng? | Ước lượng **tác động tăng thêm** lên đặt chỗ, kèm chi phí, bất định và chỉ số rủi ro. |
| “Tháng tới cần bao nhiêu nhân viên hỗ trợ?” | Phân bổ nhân sự theo thành phố và ca trực thế nào? | Dự báo lượng yêu cầu theo thời gian và mức phục vụ, quy đổi thành năng lực xử lý cần thiết. |

Một báo cáo nói “chuyển đổi tăng 15%” vẫn thiếu ý nghĩa nếu không làm rõ **15% là mức tăng tương đối hay 15 điểm phần trăm**, so với phương án nào, diễn ra ở nhóm nào và có đủ lớn để bù chi phí hay không.

### Quy trình từ câu hỏi đến hành động

```mermaid
flowchart TD
    A[Quyết định kinh doanh cần đưa ra] --> B[Liệt kê các phương án khả thi]
    B --> C[Thông tin nào khiến ta chọn phương án khác?]
    C --> D[Định nghĩa chỉ số và ngưỡng hành động]
    D --> E[Chọn thiết kế và phương pháp phân tích]
    E --> F{Kết quả và mức bất định}
    F -->|Ủng hộ phương án 1| G[Thực hiện phương án 1]
    F -->|Ủng hộ phương án 2| H[Thực hiện phương án 2]
    F -->|Chưa phân biệt được| I[Thử nghiệm hoặc thu thập thêm]
    G --> J[Theo dõi chỉ số sau quyết định]
    H --> J
    I --> D
```

Không phải mọi phân tích đều cần tạo ra hành động mới. **Giữ nguyên hiện trạng** cũng là một quyết định hợp lệ khi thay đổi không đủ lợi ích, không đáp ứng điều kiện bảo vệ hoặc bằng chứng còn yếu. Điều quan trọng là phải giải thích vì sao đó là lựa chọn phù hợp.

## 2. Soạn “hợp đồng ra quyết định” trước khi xem kết quả

Thống nhất trước giữa người yêu cầu, người phân tích và người chịu trách nhiệm thực thi:

| Thành phần | Câu hỏi cần trả lời | Ví dụ tại nền tảng cho thuê |
|---|---|---|
| **Người quyết định và thời hạn** | Ai có quyền quyết định và trước ngày nào? | Trưởng nhóm sản phẩm chọn chính sách nhắc đặt chỗ trước kế hoạch triển khai tháng tới. |
| **Tập phương án** | Các lựa chọn có thể thực thi là gì? | Triển khai rộng, mở rộng thử nghiệm hoặc dừng. |
| **Đối tượng** | Quyết định áp dụng cho ai, ở đâu và lúc nào? | Người dùng đủ điều kiện nhận thông báo tại Việt Nam. |
| **Kết quả quan trọng** | Chỉ số nào phản ánh mục tiêu? | Tỷ lệ người dùng đặt chỗ trong 7 ngày sau khi đủ điều kiện. |
| **Giá trị và chi phí** | Một đơn vị thay đổi đem lại bao nhiêu lợi ích ròng? | Lợi nhuận đóng góp từ đặt chỗ tăng thêm trừ chi phí thông báo. |
| **Ngưỡng và mức bất định** | Kết quả phải mạnh tới mức nào để đổi quyết định? | Ước lượng lợi ích vượt hòa vốn và đủ chắc chắn theo quy tắc đã thống nhất. |
| **Chỉ số bảo vệ** | Điều gì không được xấu đi? | Tỷ lệ khiếu nại, hủy đặt chỗ, lỗi thanh toán và trải nghiệm người dùng. |
| **Người theo dõi hậu kiểm** | Ai đo tác động thực tế sau khi áp dụng? | Nhóm phân tích phối hợp với sản phẩm và vận hành. |

Một câu mô tả quyết định tốt có dạng:

> “Đến thời điểm [T], [người quyết định] sẽ chọn [phương án A/B/C] cho [đối tượng], dựa trên [chỉ số chính], [chi phí và ngưỡng giá trị], [mức bất định chấp nhận được] và [điều kiện bảo vệ]; sau triển khai sẽ theo dõi [chỉ số hậu kiểm].”

Việc chốt tiêu chí trước khi xem kết quả giúp tránh thay chỉ số, ngưỡng thành công hoặc nhóm đối tượng chỉ vì kết quả tình cờ thuận lợi.

## 3. Phân biệt loại kết quả với sức mạnh của quyết định

Không phải phương pháp nào cũng cho phép cùng một loại hành động:

| Loại phân tích | Kết quả trả lời được | Quyết định thường phù hợp | Điều không được suy diễn |
|---|---|---|---|
| **Mô tả / khám phá** | Hiện tượng xảy ra bao nhiêu, ở đâu, lúc nào? | Ưu tiên điều tra, kiểm tra chất lượng dữ liệu hoặc tăng giám sát. | Không tự khẳng định nguyên nhân. |
| **Chẩn đoán / phân rã** | Sự thay đổi tập trung ở bước hay phân khúc nào? | Chọn nơi cần nghiên cứu, sửa lỗi hoặc chạy thử nghiệm. | Phân khúc có kết quả xấu nhất chưa chắc là nơi can thiệp có hiệu quả nhất. |
| **Kiểm định giả thuyết / so sánh** | Có bằng chứng về khác biệt giữa nhóm không; khác biệt lớn bao nhiêu? | Quyết định có cần tìm hiểu sâu hoặc thử nghiệm tiếp không. | Khác biệt quan sát giữa nhóm không mặc nhiên là tác động nhân quả. |
| **Thử nghiệm A/B** | Một thay đổi được phân ngẫu nhiên có tạo ra tác động tăng thêm không? | Triển khai, dừng hoặc thử tiếp dựa trên tác động, bất định, chi phí và rủi ro. | Không mặc định hiệu quả thử nghiệm luôn chuyển nguyên vẹn sang nhóm hoặc thời điểm khác. |
| **Phân khúc** | Các nhóm có nhu cầu/hành vi khác nhau thế nào? | Thiết kế thử chính sách cho các nhóm có thể nhận diện và tiếp cận. | Cụm thuật toán không tự chứng minh chính sách cá nhân hóa có ích. |
| **Dự đoán / dự báo** | Người dùng nào có nguy cơ cao; nhu cầu tương lai có thể là bao nhiêu? | Phân bổ nguồn lực, lập lịch và ưu tiên kiểm tra. | Dự đoán chính xác không chứng minh can thiệp vào biến dự báo sẽ thay đổi kết quả. |

Ví dụ, dự báo lượng yêu cầu hỗ trợ tăng 20% chỉ trở thành đầu vào quyết định khi biết **một nhân viên xử lý được bao nhiêu yêu cầu**, mức phục vụ cam kết và chi phí thiếu hoặc dư nhân sự. Nếu không có bước quy đổi này, dự báo có thể chính xác nhưng kế hoạch vận hành vẫn thiếu căn cứ.

## 4. Chuyển kết quả thành quy tắc ra quyết định

Một quy tắc hành động tốt nêu rõ **kết quả quan sát**, **ngưỡng**, **mức chắc chắn**, **điều kiện bảo vệ** và **hành động tương ứng**.

Ví dụ khung cho một thay đổi sản phẩm:

| Bằng chứng quan sát được | Điều kiện thêm | Hành động đã thống nhất |
|---|---|---|
| Tác động ước lượng đủ lớn, khoảng bất định vẫn ủng hộ lợi ích vượt ngưỡng kinh doanh | Chỉ số bảo vệ đạt; dữ liệu đáng tin cậy | Triển khai theo phạm vi đã duyệt, tiếp tục giám sát. |
| Bằng chứng cho thấy lợi ích nhỏ hơn ngưỡng cần thiết, kể cả ở mức lạc quan hợp lý | Dữ liệu và thiết kế đủ tin cậy | Dừng thay đổi hoặc giữ phương án hiện tại. |
| Khoảng bất định bao gồm cả kết quả có lợi và không có lợi | Có thể thu thập thêm dữ liệu với chi phí chấp nhận được | Thử nghiệm tiếp, mở rộng mẫu hoặc rút gọn phạm vi quyết định. |
| Chỉ số chính tích cực nhưng phát hiện sự cố nghiêm trọng ở chỉ số bảo vệ | Có nguy cơ ảnh hưởng người dùng hoặc vận hành | Tạm dừng triển khai, điều tra nguyên nhân và khắc phục. |
| Dữ liệu thiếu, sai mẫu số, ghi nhận sự kiện không nhất quán | Chưa đáp ứng điều kiện đo lường | Sửa phép đo trước khi dùng kết quả để quyết định. |

Các nhánh trên phải được điều chỉnh theo mức rủi ro và chi phí thực tế. Chúng **không phải** một quy tắc thống kê áp dụng cho mọi tổ chức. Chẳng hạn, khi thay đổi khó đảo ngược hoặc có tác động lớn đến người dùng, người quyết định có thể yêu cầu bằng chứng thận trọng hơn.

### Ngưỡng hành động và ngưỡng thống kê là hai thứ khác nhau

Giả sử một chiến dịch chỉ hòa vốn nếu tỷ lệ đặt chỗ tăng ít nhất **0,67 điểm phần trăm**. Mức tăng **0,2 điểm phần trăm** có thể khác 0 theo nghĩa thống kê khi mẫu đủ lớn, nhưng vẫn **không đủ lợi ích kinh doanh**. Ngược lại, mức tăng 2 điểm phần trăm trên một mẫu nhỏ có thể hứa hẹn nhưng khoảng bất định quá rộng để quyết định triển khai diện rộng.

Vì vậy, cần báo cáo đồng thời:

1. **Ước lượng hiệu ứng:** khác biệt tuyệt đối và, khi hữu ích, khác biệt tương đối.
2. **Bất định:** khoảng tin cậy, khoảng dự báo hoặc kết quả phân tích độ nhạy phù hợp.
3. **Giá trị kinh doanh:** lợi ích tăng thêm, chi phí, điểm hòa vốn và ràng buộc nguồn lực.
4. **Chỉ số bảo vệ:** tác động tới chất lượng, an toàn, trải nghiệm, pháp lý hoặc vận hành.

## 5. Ví dụ xuyên suốt: Có nên gửi thông báo nhắc hoàn tất đặt chỗ?

**Tình huống giả định dùng để học, không phải dữ liệu thực của doanh nghiệp.** Một nền tảng cho thuê cân nhắc tự động gửi một thông báo nhắc đặt chỗ cho người dùng đủ điều kiện. Nhóm sản phẩm có ba lựa chọn: triển khai cho toàn bộ nhóm đủ điều kiện, thử tiếp hoặc dừng.

### Bước 1 — Định nghĩa tác động và giả định kinh tế

- **Mẫu mục tiêu:** 10.000 người dùng đủ điều kiện mỗi tháng.
- **Chỉ số chính:** Tỷ lệ người dùng hoàn tất ít nhất một đặt chỗ trong 7 ngày kể từ lúc đủ điều kiện.
- **Đơn vị phân nhóm và phân tích:** người dùng; mỗi người được gán duy nhất vào một nhóm trước khi gửi thông báo.
- **Biến thể A:** không gửi thông báo; **biến thể B:** gửi một thông báo.
- **Lợi nhuận đóng góp giả định:** 150.000 đồng cho mỗi **đặt chỗ tăng thêm**. Để tính ví dụ theo số người chuyển đổi, giả định mỗi người chuyển đổi tăng thêm tương ứng đúng một đặt chỗ có lợi nhuận đóng góp này.
- **Chi phí gửi:** 1.000 đồng cho mỗi người dùng thuộc chính sách gửi, kể cả họ không hoàn tất đặt chỗ.
- **Giả định để tính nhanh:** lợi nhuận đóng góp đã trừ các chi phí biến đổi thông thường của đặt chỗ, nhưng **chưa tính** chi phí phát triển hệ thống, giám sát hoặc khiếu nại phát sinh.

Trong các giả định này, điểm hòa vốn về **mức tăng tuyệt đối của tỷ lệ chuyển đổi** là:

\[
\Delta_{\text{hòa vốn}}
=\frac{1.000}{150.000}
=0{,}00667
\approx \mathbf{0{,}67\ \text{điểm phần trăm}}.
\]

Tức là, cứ 10.000 người được gửi thông báo, chính sách cần tạo ra khoảng **67 người chuyển đổi tăng thêm** để bù 10 triệu đồng chi phí gửi; mức hòa vốn chính xác tương ứng khoảng 66,7 người theo kỳ vọng. Quy tắc này chỉ đúng nếu giả định doanh thu và chi phí ở trên phù hợp thực tế.

### Bước 2 — Thu thập bằng chứng phù hợp

Giả sử thử nghiệm A/B ngẫu nhiên chạy đủ thời gian quan sát cho cả hai nhóm và ghi nhận:

| Kết quả thử nghiệm | A — Không gửi | B — Gửi thông báo |
|---|---:|---:|
| Người dùng được phân nhóm | 5.000 | 5.000 |
| Người dùng đặt chỗ trong 7 ngày | 500 | 575 |
| Tỷ lệ chuyển đổi | 10,0% | 11,5% |

Chênh lệch ước lượng:

\[
\widehat{\Delta}=11{,}5\%-10{,}0\%=\mathbf{+1{,}5\ \text{điểm phần trăm}}.
\]

Đây là **15% tăng tương đối** so với tỷ lệ đối chứng 10%, không phải tăng 15 điểm phần trăm. Với giả định các đơn vị độc lập và dùng khoảng tin cậy chuẩn xấp xỉ cho hai tỷ lệ, **khoảng tin cậy 95%** của chênh lệch xấp xỉ **+0,3 đến +2,7 điểm phần trăm**. Đây là ước lượng minh họa; thiết kế và quy trình kiểm định thực tế cần tính đến việc xem kết quả nhiều lần, phân tích nhiều chỉ số và sự phụ thuộc giữa các quan sát nếu có.

### Bước 3 — Quy đổi hiệu ứng thành tác động kinh doanh

Nếu triển khai cho **10.000 người đủ điều kiện mỗi tháng** và hiệu ứng thử nghiệm áp dụng được cho tập này, tác động ước tính theo công thức:

\[
\text{Lợi ích ròng/tháng}
=10.000\times\widehat{\Delta}\times150.000
-10.000\times1.000.
\]

| Kịch bản hiệu ứng | Số người chuyển đổi tăng thêm/tháng, xấp xỉ | Lợi nhuận đóng góp tăng thêm | Chi phí gửi | Lợi ích ròng/tháng |
|---|---:|---:|---:|---:|
| Biên thấp của khoảng 95%: +0,3 điểm % | 30 | 4,5 triệu đồng | 10 triệu đồng | **−5,5 triệu đồng** |
| Ước lượng trung tâm: +1,5 điểm % | 150 | 22,5 triệu đồng | 10 triệu đồng | **+12,5 triệu đồng** |
| Biên cao của khoảng 95%: +2,7 điểm % | 270 | 40,5 triệu đồng | 10 triệu đồng | **+30,5 triệu đồng** |

Các số biên được làm tròn. Đây là **biên của khoảng bất định trong hiệu ứng**, không phải ba kịch bản có xác suất ngang nhau. Chúng chưa bao gồm chi phí cố định và tổn thất ngoài giả định. Lợi ích ròng ước lượng dương **không tự động đồng nghĩa** nên triển khai.

### Bước 4 — Viết quyết định dựa trên kết quả

Giả sử các bên đã thống nhất trước quy tắc thận trọng: chỉ triển khai rộng khi **cận dưới khoảng tin cậy 95% cho mức tăng chuyển đổi vượt ngưỡng hòa vốn 0,67 điểm phần trăm**, đồng thời các chỉ số bảo vệ đều đạt ngưỡng định trước.

Với ví dụ này, cận dưới **+0,3 điểm phần trăm thấp hơn ngưỡng hòa vốn**, trong khi cận trên cao hơn. Chưa có dữ liệu về khiếu nại hoặc hủy đặt chỗ. Vì vậy, **khuyến nghị theo quy tắc đã nêu là tiếp tục thử nghiệm và bổ sung đo lường chỉ số bảo vệ trước khi triển khai rộng**.

Đây là cách kết quả thực sự thay đổi hành động: trước phân tích, nhóm đang cân nhắc triển khai cho tất cả; sau phân tích, nhóm nhận ra giá trị kỳ vọng có thể dương nhưng bằng chứng chưa đủ để vượt tiêu chí triển khai. Nếu việc chờ đợi quá tốn kém, người quyết định có thể xem xét một thử nghiệm tiếp theo có thời hạn hoặc phạm vi nhỏ hơn, kèm giới hạn rủi ro và điều kiện dừng rõ ràng.

### Bước 5 — Minh họa quy tắc bằng Python

Đoạn mã sau minh họa cách **thực thi quy tắc đã được xác định từ trước**. Nó không thay thế việc thiết kế thử nghiệm, kiểm tra chất lượng dữ liệu hoặc lựa chọn phương pháp thống kê phù hợp.

```python
from math import sqrt

# Dữ liệu giả định từ thử nghiệm: (người chuyển đổi, người được phân nhóm).
booked_a, assigned_a = 500, 5_000
booked_b, assigned_b = 575, 5_000

margin_per_incremental_booking = 150_000  # VND
message_cost_per_user = 1_000             # VND
monthly_eligible_users = 10_000

p_a = booked_a / assigned_a
p_b = booked_b / assigned_b
uplift = p_b - p_a  # Chênh lệch tuyệt đối, đơn vị tỷ lệ.

# Wald 95% CI: minh họa với nhóm độc lập, không hiệu chỉnh phân tích tuần tự.
se = sqrt(p_a * (1 - p_a) / assigned_a +
          p_b * (1 - p_b) / assigned_b)
ci_low = uplift - 1.96 * se
ci_high = uplift + 1.96 * se

break_even_uplift = message_cost_per_user / margin_per_incremental_booking
net_monthly = monthly_eligible_users * (
    uplift * margin_per_incremental_booking - message_cost_per_user
)

# Chưa có dữ liệu nên không được mặc định các chỉ số bảo vệ đều đạt.
guardrails_passed = False

if ci_low > break_even_uplift and guardrails_passed:
    decision = "Triển khai theo phạm vi được phê duyệt"
elif ci_high < break_even_uplift:
    decision = "Dừng vì lợi ích chưa vượt ngưỡng hòa vốn"
else:
    decision = "Thử tiếp hoặc bổ sung bằng chứng"

print(f"Uplift: {uplift * 100:.2f} điểm phần trăm")
print(f"95% CI: [{ci_low * 100:.2f}, {ci_high * 100:.2f}] điểm %")
print(f"Điểm hòa vốn: {break_even_uplift * 100:.2f} điểm %")
print(f"Lợi ích ròng ước tính: {net_monthly:,.0f} VND/tháng")
print(f"Quyết định: {decision}")
```

**Lưu ý thiết kế:** Phân tích dựa trên tất cả người dùng được phân vào từng biến thể theo nguyên tắc *intention-to-treat*, thay vì chỉ giữ những người đã mở thông báo. Trong ứng dụng thực tế, cần xác minh lỗi phân nhóm, cửa sổ theo dõi, sai lệch mẫu và khả năng áp dụng kết quả thử nghiệm cho dân số sẽ triển khai.

## 6. Hai ví dụ khác về “kết quả → quyết định”

### Ví dụ A — Phân khúc để ưu tiên xử lý sự cố

Một báo cáo chỉ ra tỷ lệ hoàn tất đặt chỗ trên thiết bị di động thấp hơn máy tính. Kết quả mô tả này hữu ích để **ưu tiên kiểm tra luồng di động**, nhưng chưa đủ để khẳng định thiết bị gây ra chênh lệch hay rằng sửa giao diện sẽ cải thiện chuyển đổi.

Cần xác định thêm lượng người bị ảnh hưởng, bước mất người dùng, tình trạng ghi nhận sự kiện, các khác biệt giữa nguồn truy cập và nhóm khách hàng. Nhóm có thể ưu tiên một lỗi đã được tái hiện, thiết kế thí nghiệm cải tiến giao diện, rồi đo tác động. Nếu chênh lệch đến từ cơ cấu người dùng chứ không phải lỗi giao diện, quyết định có thể là thay đổi giả thuyết và cách điều tra.

Một phân khúc có tỷ lệ xấu nhất **không nhất thiết** mang lại lợi ích lớn nhất khi can thiệp: nhóm đó có thể rất nhỏ, khó tiếp cận hoặc có chi phí cải thiện cao.

### Ví dụ B — Dự báo để thay đổi lịch nhân sự

Giả sử mô hình dự báo trung tâm thành phố X sẽ có **1.200 yêu cầu hỗ trợ tuần tới**, còn một nhân viên có thể xử lý **150 yêu cầu/tuần** ở mức phục vụ yêu cầu. Ước lượng sơ bộ theo kỳ vọng là:

\[
\text{Số nhân viên tương đương}=1.200/150=\mathbf{8}.
\]

Nếu mức cao hợp lý trong khoảng dự báo là 1.500 yêu cầu, nhu cầu có thể lên tới **10 nhân viên tương đương**. Quyết định thực tế phải tính thêm thời gian nghỉ, ca trực, năng lực theo từng loại yêu cầu, thời gian phản hồi và chi phí tăng cường nhân sự.

Kết quả “1.200 yêu cầu” chỉ có giá trị khi chuyển thành lựa chọn **8 nhân viên, 10 nhân viên, hay 8 nhân viên và nguồn lực dự phòng**, kèm giải thích rủi ro của mỗi lựa chọn. Mô hình tốt cần được đánh giá cả sai số dự báo lẫn **chi phí vận hành của quyết định** tạo ra từ dự báo.

## 7. Khi nào nên thu thập thêm bằng chứng?

Không phải sự mơ hồ nào cũng cần thêm một khảo sát, mô hình hoặc thử nghiệm lớn. Câu hỏi là liệu **thông tin bổ sung có khả năng làm thay đổi lựa chọn đủ nhiều để đáng bỏ chi phí và thời gian hay không**.

Hãy so sánh:

- **Chi phí quyết định sai:** triển khai gây lỗ, mất trải nghiệm, hoặc bỏ lỡ lợi ích lớn.
- **Khả năng quyết định sẽ đổi:** khoảng bất định có giao qua ngưỡng hòa vốn, giới hạn nguồn lực hoặc ngưỡng rủi ro không?
- **Chi phí học thêm:** thêm mẫu, thời gian chờ, công sức đo lường và cơ hội bị bỏ lỡ.
- **Tính đảo ngược:** có thể triển khai theo giai đoạn, bật/tắt nhanh và giám sát an toàn không?

Nếu toàn bộ khoảng hiệu ứng hợp lý nằm **cao hơn** ngưỡng ra quyết định và dữ liệu đáng tin cậy, thêm bằng chứng có thể ít giá trị. Nếu toàn bộ nằm **thấp hơn** ngưỡng, nên cân nhắc dừng. Nếu khoảng cắt qua ngưỡng và quyết định khó đảo ngược, bằng chứng bổ sung thường có giá trị hơn.

Đây là trực giác của **giá trị thông tin** (*value of information*). Không nên dùng riêng độ hẹp của khoảng tin cậy để quyết định thu thập thêm dữ liệu; hãy gắn nó với rủi ro và lợi ích của **những hành động sẽ thay đổi**.

## 8. Trình bày kết quả theo cấu trúc ra quyết định

Một bản tóm tắt cho người ra quyết định nên trả lời được các câu sau trong khoảng một trang:

| Mục | Nội dung cần báo cáo |
|---|---|
| **Quyết định** | Cần chọn phương án nào, cho đối tượng nào, vào thời điểm nào? |
| **Phương án so sánh** | Hiện trạng, lựa chọn thay đổi và lựa chọn trì hoãn/thử tiếp. |
| **Bằng chứng chính** | Chỉ số được định nghĩa rõ, hiệu ứng hoặc dự báo, mẫu số, khoảng thời gian. |
| **Ý nghĩa kinh doanh** | Lợi ích/chi phí ròng, ngưỡng hòa vốn hoặc hiệu quả nguồn lực. |
| **Độ tin cậy** | Thiết kế, bất định, giả định và giới hạn suy luận. |
| **Ràng buộc** | Chỉ số bảo vệ, ngân sách, năng lực vận hành, quy định. |
| **Khuyến nghị** | Hành động cụ thể và lý do ưu tiên so với phương án khác. |
| **Bước tiếp theo** | Người chịu trách nhiệm, điều kiện dừng, thời gian và tiêu chí hậu kiểm. |

**Ví dụ câu kết luận chưa đủ:** “Nhóm nhận thông báo chuyển đổi tốt hơn, có ý nghĩa thống kê; nên triển khai.”

**Ví dụ câu kết luận hữu ích hơn:** “Thử nghiệm cho thấy mức tăng ước lượng 1,5 điểm phần trăm, tương ứng lợi ích ròng khoảng 12,5 triệu đồng/tháng nếu triển khai tới 10.000 người dùng theo các giả định hiện tại. Khoảng tin cậy 95% xấp xỉ 0,3–2,7 điểm phần trăm vẫn bao gồm mức tăng thấp hơn điểm hòa vốn 0,67 điểm; chưa có xác nhận chỉ số khiếu nại và hủy. Theo tiêu chí đã chốt, đề xuất tiếp tục thử nghiệm, bổ sung chỉ số bảo vệ và đánh giá lại trước triển khai rộng.”

Đoạn kết sau cho thấy **đã học được gì, điều gì còn bất định và bước tiếp theo là gì**; không đồng nhất “có tín hiệu tốt” với “đã đủ căn cứ để triển khai”.

## 9. Những lỗi khiến kết quả không dẫn đến hành động

| Lỗi thường gặp | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ hỏi “có gì thú vị trong dữ liệu?” | Nhiều biểu đồ nhưng thiếu người sử dụng kết quả. | Xác định quyết định và phương án cần lựa chọn trước. |
| Chọn ngưỡng sau khi đã xem kết quả | Dễ làm kết luận thuận lợi một cách chủ quan. | Chốt chỉ số chính, ngưỡng lợi ích, mức bất định và ràng buộc trước phân tích. |
| Dùng tương quan để khẳng định can thiệp có tác dụng | Rủi ro triển khai một chính sách không hiệu quả. | Phân biệt chẩn đoán, dự báo và nhân quả; dùng thiết kế thích hợp. |
| Không xác định mẫu số hoặc thời gian theo dõi | Các nhóm/kỳ không so sánh được. | Chốt đơn vị phân tích, định nghĩa chỉ số và cửa sổ đo lường. |
| Chỉ nói “tăng 15%” không có mức cơ sở | Không biết quy mô lợi ích thực. | Báo cáo cả mức cơ sở, chênh lệch điểm phần trăm và số lượng tăng thêm. |
| Bỏ qua chi phí và tác dụng phụ | Một thay đổi tăng chuyển đổi vẫn có thể gây lỗ hoặc giảm chất lượng. | Tính lợi ích ròng và giám sát chỉ số bảo vệ. |
| Lấy dự đoán chính xác làm bằng chứng nhân quả | Can thiệp vào đối tượng điểm cao có thể không tạo tác động. | Đánh giá hiệu quả can thiệp riêng, lý tưởng bằng thử nghiệm. |
| Không quy định hành động khi bằng chứng chưa đủ | Nhóm kéo dài phân tích hoặc tranh luận lại tiêu chí. | Định trước trường hợp triển khai, dừng và thử tiếp cùng chi phí thời gian. |
| Không hậu kiểm sau khi triển khai | Không biết hiệu quả ngoài thử nghiệm có được duy trì. | Giao người theo dõi, mốc thời gian, cảnh báo và điều kiện đảo ngược. |

## 10. Mẫu thực hành: “Nếu… thì…” trước khi phân tích

Sử dụng khung sau để điền cho một câu hỏi kinh doanh của chính bạn:

```text
QUYẾT ĐỊNH:
Người chịu trách nhiệm:
Thời hạn cần quyết định:
Đối tượng và phạm vi:
Các phương án có thể thực hiện:

BẰNG CHỨNG CẦN CÓ:
Chỉ số chính, định nghĩa và đơn vị:
Thiết kế/method đáp ứng câu hỏi:
Đối chứng hoặc baseline:
Ngưỡng lợi ích/chi phí cần vượt:
Chỉ số bảo vệ:
Mức bất định chấp nhận được:

QUY TẮC:
Nếu kết quả ủng hộ lợi ích vượt ngưỡng và bảo vệ đạt -> ...
Nếu kết quả cho thấy lợi ích không đủ -> ...
Nếu kết quả chưa đủ chắc chắn -> ...
Nếu chất lượng dữ liệu có lỗi -> ...

HẬU KIỂM:
Ai thực hiện:
Kiểm tra sau bao lâu:
Điều kiện tạm dừng hoặc điều chỉnh:
```

### Bài tập tự kiểm tra

**Bài 1.** Một thử nghiệm cho thấy tỷ lệ chuyển đổi tăng 0,4 điểm phần trăm với khoảng tin cậy 95% từ +0,1 đến +0,7 điểm phần trăm. Phân tích chi phí cho thấy phải tăng ít nhất 0,6 điểm phần trăm mới hòa vốn. Có nên tuyên bố thành công và triển khai ngay không?

**Bài 2.** Một mô hình dự đoán xác định rất chính xác nhóm khách có nguy cơ hủy đặt chỗ cao. Nhóm tiếp thị muốn dùng mô hình làm bằng chứng rằng gửi phiếu ưu đãi cho nhóm này sẽ giảm hủy. Cần thay đổi kế hoạch phân tích như thế nào?

**Bài 3.** Bộ phận vận hành chỉ nhận được dự báo “nhu cầu tăng 30% tháng tới”. Cần hỏi thêm những gì để biến dự báo thành quyết định phân ca?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Chưa đủ theo ngưỡng hòa vốn: chênh lệch trung tâm 0,4 điểm phần trăm còn thấp hơn 0,6, còn khoảng bất định giao qua 0,6. Có thể tiếp tục thử nghiệm hoặc dừng tùy chi phí học thêm, chi phí trì hoãn, rủi ro và tiêu chí chốt trước; không thể kết luận “có ý nghĩa thống kê” đồng nghĩa “đủ lợi nhuận”.
- **Bài 2:** Mô hình dự đoán xác định người có nguy cơ, không chứng minh phiếu ưu đãi tạo tác động. Cần đo **tác động tăng thêm** của ưu đãi so với không ưu đãi, lý tưởng bằng A/B trong nhóm đủ điều kiện; tính cả chi phí ưu đãi, hành vi khách hàng và tác động tới lợi nhuận.
- **Bài 3:** Cần mức nhu cầu gốc, đơn vị đo, phân bổ theo thành phố/ca/kênh, khoảng dự báo, năng suất xử lý mỗi nhân viên, mức phục vụ, lịch nghỉ, ngân sách và phương án dự phòng. Sau đó mới quy đổi dự báo thành số nhân sự và lịch phân ca.

</details>

## Ghi nhớ

- **Quyết định → phương án → bằng chứng cần có → quy tắc hành động → phương pháp → công cụ.**
- Một chỉ số chỉ có giá trị cho quyết định khi có **đối tượng, đơn vị, mức cơ sở, ngưỡng kinh doanh và ràng buộc** rõ ràng.
- Báo cáo độ lớn tác động và bất định; không dùng riêng giá trị `p`, độ chính xác mô hình hay biểu đồ trực quan để tuyên bố nên triển khai.
- **Triển khai, giữ nguyên, dừng hoặc thu thập thêm bằng chứng** đều là những lựa chọn cần được giải thích bằng lợi ích, chi phí và rủi ro.
- Sau khi hành động, cần hậu kiểm để biết kết quả có chuyển thành giá trị thực tế hay không.
