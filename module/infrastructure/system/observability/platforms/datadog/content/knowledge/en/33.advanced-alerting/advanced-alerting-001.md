# Change alert và so sánh biến động theo thời gian

Một giá trị có thể chưa vượt ngưỡng tuyệt đối nhưng đã thay đổi rất mạnh so với trước. Lưu lượng từ 800 request/giây xuống 300 request/giây có thể cần được điều tra, dù 300 vẫn cao hơn ngưỡng “quá ít request” đang đặt. Ngược lại, một giá trị tăng theo lịch vận hành bình thường không nhất thiết là sự cố.

Change alert trong Datadog giúp phát hiện mức thay đổi của metric so với chính chuỗi dữ liệu đó ở một thời điểm được dịch về quá khứ. Để cấu hình đúng, cần biết đang so sánh dữ liệu nào, theo đơn vị hay phần trăm, trong cửa sổ bao lâu và với khoảng dịch nào. Bài học dùng số liệu giả định; mọi tên metric, tên dịch vụ và ngưỡng đều phục vụ minh họa.

## 1. Chọn Change alert khi câu hỏi là mức biến động

Ba câu hỏi gần nhau nhưng không giống nhau:

| Câu hỏi | Hướng phát hiện phù hợp để cân nhắc |
|---|---|
| Giá trị hiện tại có vượt một mức đã biết không? | Threshold alert |
| Giá trị đã tăng hoặc giảm bao nhiêu so với một khoảng trước? | Change alert |
| Giá trị có lệch khỏi hành vi kỳ vọng theo lịch sử và chu kỳ không? | Anomaly alert |

Threshold hữu ích khi có một ranh giới vận hành rõ, chẳng hạn độ sâu queue không nên quá mức đã xác định. Change alert hữu ích khi cần phát hiện sự thay đổi tương đối với một mốc trước đó. Anomaly monitor dùng lịch sử và có thể tính đến xu hướng, thời điểm trong ngày hoặc ngày trong tuần; nó không chỉ là một phép trừ với đúng một khoảng quá khứ. [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

Một yêu cầu Change alert rõ ràng có thể là:

```text
Phát hiện lưu lượng checkout giảm mạnh so với 30 phút trước,
đánh giá biến động trong 5 phút gần nhất, riêng theo region.
Người nhận kiểm tra routing, lỗi dịch vụ và nhu cầu thực tế.
```

Câu trên còn cần định nghĩa metric, phép tổng hợp và ngưỡng. Tuy vậy, nó đã thể hiện đúng mục tiêu: phát hiện thay đổi so với quá khứ, thay vì chỉ kiểm tra một mức lưu lượng cố định.

Không dùng Change alert để suy ra nguyên nhân. Lưu lượng giảm có thể do routing hỏng, dịch vụ ngừng nhận request, lịch batch kết thúc hoặc nhu cầu người dùng giảm. Cảnh báo cung cấp tín hiệu cần điều tra.

## 2. Change là chênh lệch có dấu; % Change là thay đổi tương đối

Gọi `a` là giá trị hiện tại và `b` là giá trị quá khứ được ghép để so sánh:

```text
Change   = a - b
% Change = ((a - b) / b) × 100
```

Cả hai đều có thể dương hoặc âm. Tên “absolute change” trong tài liệu nghĩa là thay đổi theo đơn vị gốc, không có nghĩa lấy trị tuyệt đối `abs(a - b)`. [Change và % Change](https://docs.datadoghq.com/monitors/types/metric/?tab=change)

| Giá trị trước b | Giá trị sau a | Change | % Change |
|---:|---:|---:|---:|
| 100 | 150 | +50 | +50% |
| 100 | 60 | −40 | −40% |
| 20 | 40 | +20 | +100% |
| 1.000 | 1.020 | +20 | +2% |
| 40 | 20 | −20 | −50% |

Hai dòng có Change bằng +20 nhưng tác động tương đối khác nhau. Chọn loại thay đổi theo câu hỏi vận hành, không chỉ theo cách nào tạo biểu đồ dễ nhìn hơn.

### 2.1. Chọn đúng dấu và toán tử

Nếu muốn phát hiện giảm hơn 40% so với trước, kết quả phần trăm cần nhỏ hơn −40. Điều kiện lớn hơn −40 lại bao gồm nhiều trường hợp giảm ít, không đổi hoặc tăng.

```text
Tăng hơn 50%:   % Change > 50
Giảm hơn 40%:   % Change < -40
Tăng hơn 200:   Change > 200, với đơn vị của metric
Giảm hơn 200:   Change < -200, với đơn vị của metric
```

Phân biệt `>` với `>=`, và `<` với `<=`, nếu giá trị đúng bằng ranh giới có ý nghĩa trong thiết kế. Một câu mô tả mơ hồ như “biến động 40%” chưa cho biết hướng nào cần phát hiện.

Nếu cần cả tăng lẫn giảm, xác định rõ hai hướng và cách phản ứng. Không mặc định `Change > 40` sẽ phát hiện cả giá trị −50 vì độ lớn biến động là 50.

### 2.2. Giữ đơn vị của Change và % Change

Nếu metric là request/giây, Change có đơn vị request/giây. Nếu metric là số tác vụ chờ, Change có đơn vị tác vụ. % Change là phần trăm tương đối với giá trị nền, không còn mang đơn vị gốc.

Với metric vốn biểu diễn tỷ lệ, cần phân biệt điểm phần trăm và phần trăm tương đối. Ví dụ tỷ lệ lỗi từ 2% lên 3%:

```text
Chênh lệch: +1 điểm phần trăm.
Thay đổi tương đối: (3 - 2) / 2 × 100 = +50%.
```

Nếu nguồn lưu tỷ lệ dưới dạng 0,02 và 0,03, Change là +0,01; nếu lưu dạng 2 và 3, Change là +1. Không đặt ngưỡng theo nhãn hiển thị mà quên kiểm tra thang số thật của metric.

## 3. Cửa sổ đánh giá và khoảng dịch so sánh là hai tham số

Đặt:

```text
T = mốc kết thúc cửa sổ hiện tại dùng để đánh giá
W = độ dài cửa sổ đánh giá
S = khoảng dịch về quá khứ để so sánh
```

Hai khoảng dữ liệu được xét về mặt thời gian là:

```text
Cửa sổ hiện tại:  T - W       đến T
Cửa sổ quá khứ:   T - S - W   đến T - S
```

Đây là mô hình cửa sổ trượt để hiểu phạm vi timestamp. Khi có evaluation delay hoặc lịch tùy chỉnh, cần xác định lại `T` theo cấu hình thực tế.

### 3.1. Ví dụ W = 5 phút, S = 30 phút

Giả sử mốc kết thúc là 14:30 UTC+07:00:

| Khoảng | Bắt đầu | Kết thúc |
|---|---|---|
| Hiện tại | 14:25 | 14:30 |
| Quá khứ | 13:55 | 14:00 |

```text
13:55 ├── cửa sổ quá khứ ──┤ 14:00
14:25 ├── cửa sổ hiện tại ─┤ 14:30
       hai cửa sổ cùng dài 5 phút, dịch nhau 30 phút
```

“Compared to 30 minutes ago” không có nghĩa lấy trung bình của toàn bộ 30 phút trước rồi so với một điểm hiện tại. Khoảng dịch và độ dài dữ liệu được đánh giá phải được đọc riêng.

### 3.2. Cửa sổ có thể chồng lấp

Nếu W dài hơn S, hai cửa sổ thời gian có thể chồng lấp. Ví dụ W là 1 giờ còn S là 5 phút, phần lớn phạm vi hai cửa sổ nằm gần nhau.

Điều đó không tự làm cấu hình sai, nhưng câu hỏi được trả lời sẽ khác việc so sánh hai khối giờ tách biệt. Cần giải thích vì sao khoảng dịch ngắn là phù hợp với hiện tượng đang tìm. Không gọi mọi cấu hình W = 1 giờ là “so sánh giờ này với giờ trước”.

### 3.3. Chọn khoảng dịch có bối cảnh tương đương

Một dịch vụ có traffic buổi sáng tăng đều có thể tăng mạnh so với 30 phút trước mà vẫn hoàn toàn bình thường. So với cùng khung giờ ngày trước có thể gần ý nghĩa nghiệp vụ hơn, nhưng ngày trước cũng có thể là ngày nghỉ, có chiến dịch hoặc đang gặp sự cố.

Do đó, chọn mốc so sánh cần dựa vào lịch vận hành, không chỉ vào khoảng có sẵn trong giao diện. Khi cần hành vi theo nhiều chu kỳ lịch sử thay vì một mốc dịch cố định, cân nhắc liệu Anomaly alert phù hợp hơn.

## 4. Thứ tự tính toán ảnh hưởng kết quả

Hướng dẫn Change Alert của Datadog mô tả việc lấy chuỗi hiện tại, lấy chuỗi dịch về quá khứ, tạo chuỗi chênh lệch rồi tổng hợp chuỗi kết quả để so với ngưỡng. [Cơ chế Change Alert](https://docs.datadoghq.com/monitors/types/change-alert/)

Vì thế, với phép phần trăm, không được mặc định mọi cấu hình đều tương đương “tính hai giá trị trung bình rồi chia”. Xét hai cặp điểm đã căn chỉnh trong một ví dụ tính tay:

| Cặp điểm | b quá khứ | a hiện tại | % Change của cặp |
|---|---:|---:|---:|
| 1 | 10 | 20 | 100% |
| 2 | 100 | 100 | 0% |

Hai phép tính sau cho kết quả khác nhau:

```text
Trung bình của % Change từng cặp:
(100% + 0%) / 2 = 50%.

% Change giữa hai giá trị trung bình:
avg(a) = 60; avg(b) = 55.
(60 - 55) / 55 × 100 ≈ 9,09%.
```

Đây là ví dụ toán học để phân biệt thứ tự tính, không phải một bản chụp đánh giá thật. Khi tái lập monitor, phải theo đúng metric type, modifiers, rollup, phép toán và đường đánh giá của truy vấn.

Datadog có đường đánh giá riêng với `as_count()` làm thay đổi thứ tự phép toán và tổng hợp; tài liệu còn mô tả tác động đối với gauge kết hợp `pct_change()`. Không thêm modifier chỉ để làm con số “đẹp hơn”; cần kiểm tra ý nghĩa đơn vị và phép tổng hợp hợp lệ của đường đánh giá đó. [as_count() trong monitor evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

### 4.1. Average, maximum và minimum trả lời các câu hỏi khác nhau

Giả sử chuỗi thay đổi đã tính được là:

```text
-2%, -30%, -5%
```

Trung bình khoảng −12,33%; minimum là −30%; maximum là −2%. Nếu điều kiện là nhỏ hơn −20%, các phép tổng hợp có kết quả khác nhau.

Với ý định phát hiện một lần giảm mạnh, chọn phép tổng hợp phải giữ được sự giảm đó. Với ý định phát hiện giảm kéo dài, cần mô tả rõ cách cửa sổ và phép tổng hợp thể hiện yêu cầu; không suy từ tên “5 phút” rằng mọi điểm đã giảm quá ngưỡng liên tục.

Tương tự, `sum` của các giá trị phần trăm không mặc nhiên là phần trăm thay đổi tổng thể giữa hai cửa sổ. Nó phụ thuộc số điểm và cách tạo chuỗi kết quả. Trước khi chọn, hãy thử tính tay một tập điểm nhỏ có cùng thứ tự phép toán.
## 5. Cấu hình minh họa: lưu lượng checkout giảm theo region

Giả sử ứng dụng đã gửi gauge `learning.checkout.request_rate`, đơn vị request/giây. Mỗi instance báo phần lưu lượng riêng không trùng nhau, có tag `env`, `service`, `region`; cộng các nguồn cùng region có ý nghĩa là lưu lượng region.

Tên metric này do bài học tự đặt. Chỉ nhập tên vào editor không làm metric xuất hiện; cần nguồn thu thập đã gửi dữ liệu thật.

### 5.1. Viết yêu cầu trước khi mở giao diện

```text
Mục tiêu: phát hiện lưu lượng checkout giảm mạnh theo region.
Nguồn: learning.checkout.request_rate, đơn vị request/giây.
Phạm vi: env=prod, service=checkout-api.
Gộp series: sum theo region, vì các nguồn báo phần lưu lượng không trùng.
Thay đổi: % Change.
Cửa sổ đánh giá: 5 phút.
Khoảng dịch so sánh: 30 phút về trước.
Tổng hợp kết quả thay đổi: average.
Điều kiện minh họa: nhỏ hơn -40%.
Hành động đầu tiên: xác minh ảnh hưởng, routing, lỗi và nhu cầu thực tế.
```

Cấu hình trên là một thiết kế học tập. Trước khi áp dụng, phải xác nhận cách tính request rate, tính đầy đủ của nguồn và liệu giảm 40% có thật sự cần can thiệp.

### 5.2. Tạo cấu hình trong Datadog

Từ khu vực tạo monitor, chọn `Change` hoặc phương thức phát hiện Change trong editor metric được giao diện cung cấp. Chọn metric, phạm vi và các tham số theo yêu cầu đã viết. [Tạo Change Alert](https://docs.datadoghq.com/monitors/types/change-alert/#monitor-creation)

Truy vấn metric nền minh họa:

```text
sum:learning.checkout.request_rate{env:prod,service:checkout-api} by {region}
```

Đây là truy vấn dữ liệu nền, chưa phải toàn bộ biểu thức monitor Change. Hãy dùng editor để chọn cửa sổ, khoảng dịch, loại thay đổi, phép tổng hợp và ngưỡng, rồi đọc lại biểu thức đã được lưu. Nếu dùng API, đối chiếu cú pháp được hỗ trợ trong tài liệu hiện tại thay vì chuyển nguyên một công thức dashboard thành payload monitor. [Cú pháp metric và change query trong Monitor API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Giữ nhóm theo region nếu cần phát hiện và xử lý ảnh hưởng cục bộ. Nếu chỉ lấy tổng toàn dịch vụ, mức tăng ở region này có thể bù mức giảm ở region khác. Chọn mức thông báo phù hợp với đơn vị xử lý, nhưng không bỏ nhóm truy vấn chỉ để giảm số tin nhắn mà chưa xem lại ý nghĩa phép tính.

### 5.3. Đọc kết quả theo quy mô và phạm vi

Bảng sau dùng các giá trị ổn định trong từng cửa sổ để đơn giản hóa phép tính:

| Region giả định | Lưu lượng trước | Lưu lượng hiện tại | % Change | Nhận xét ban đầu |
|---|---:|---:|---:|---|
| ap-southeast-1 | 800 | 300 | −62,5% | Giảm lớn, cần điều tra |
| eu-west-1 | 400 | 420 | +5% | Không thỏa điều kiện giảm dưới −40% |
| test-small | 20 | 5 | −75% | Tỷ lệ giảm lớn nhưng cần xem quy mô và vai trò |

Các giá trị trước/hiện tại trong bảng là request/giây và được giả sử ổn định để hai cách diễn giải không lẫn thứ tự tính. Với dữ liệu dao động thật, cần tái lập đúng phép đánh giá thay vì tính nhanh từ hai số tóm tắt.

Region `test-small` trong ví dụ không nhất thiết phải có cùng chính sách với region phục vụ khách hàng. Không loại nó chỉ vì lưu lượng nhỏ; hãy xác định mức quan trọng và phạm vi thật cần bảo vệ. Một đối tượng ít traffic vẫn có thể xử lý công việc quan trọng.

## 6. Chọn mốc quá khứ và kiểm tra chất lượng baseline

Baseline trong bài là dữ liệu quá khứ được chọn để so sánh. Một phép tính chính xác với baseline không phù hợp vẫn có thể tạo cảnh báo khó hành động.

### 6.1. Baseline thấp làm phần trăm rất nhạy

Từ 1 lên 3 là tăng 200%, nhưng chỉ thêm 2 đơn vị. Từ 10.000 lên 11.000 là tăng 10%, nhưng thêm 1.000 đơn vị.

Do đó, khi chọn % Change, kiểm tra cả quy mô gốc. Nếu mục tiêu là phát hiện tác động đủ lớn để can thiệp, có thể cần một thiết kế xét thêm mức giá trị hoặc lưu lượng tối thiểu phù hợp. Đừng tự coi ngưỡng phần trăm đã bao gồm điều kiện quy mô.

Có thể ghi hai câu hỏi riêng:

```text
Biến động tương đối có bất thường không?
Mức giá trị hoặc số đối tượng bị ảnh hưởng có đủ để hành động không?
```

Việc kết hợp chúng thành monitor hoặc chính sách vận hành cần được thiết kế và thử riêng, không phải thêm một điều kiện tưởng tượng vào Change alert đang có.

### 6.2. Baseline bằng 0, âm hoặc không có dữ liệu

Với công thức `(a - b) / b`, `b = 0` không cho một tỷ lệ thay đổi hữu hạn có nghĩa thông thường. Không gọi một giá trị mới từ 0 lên dương là “tăng 100%”. Trong nhiều tình huống, thay đổi theo đơn vị gốc hoặc một cảnh báo sự xuất hiện phù hợp sẽ rõ nghĩa hơn.

Nếu baseline âm, phần trăm có thể đảo cảm giác tăng/giảm. Ví dụ từ −10 lên −5 là Change +5 nhưng % Change bằng −50%. Chọn phép đo có ý nghĩa với miền dữ liệu thay vì chỉ dựa vào dấu của phần trăm.

“Không có điểm baseline” lại là một trường hợp khác. Nó có thể do metric mới, nhóm mới, sai tag, khoảng quá khứ không được lưu hoặc nguồn chưa hoạt động. Không thay nó bằng 0 chỉ để công thức có kết quả.

| Baseline | Cách cân nhắc |
|---|---|
| Dương và đủ lớn | % Change thường dễ diễn giải hơn, vẫn cần kiểm tra độ ổn định |
| Dương nhưng rất nhỏ | Xem cả quy mô; tránh chỉ phản ứng với tỷ lệ lớn |
| Bằng 0 | Cân nhắc Change theo đơn vị hoặc mục tiêu “xuất hiện” |
| Âm | Kiểm tra ý nghĩa tỷ lệ; Change theo đơn vị có thể rõ hơn |
| Thiếu dữ liệu | Điều tra độ bao phủ và hành vi thiếu dữ liệu |

### 6.3. Baseline đang gặp sự cố hoặc chiến dịch

Nếu 30 phút trước đã có traffic tăng đột biến vì một chiến dịch, traffic hiện tại quay về bình thường có thể trông như sụt giảm nghiêm trọng. Ngược lại, nếu 30 phút trước hệ thống đã lỗi và lưu lượng thấp, tình trạng hiện tại vẫn thấp có thể có Change gần 0.

Khi đánh giá chất lượng cấu hình, xem nhiều cửa sổ: bình thường, có chiến dịch, deploy, sự cố bắt đầu, sự cố kéo dài và sau phục hồi. Một ví dụ phát hiện đúng chưa chứng minh baseline phù hợp cho mọi lịch vận hành.

### 6.4. Chu kỳ, múi giờ và so sánh theo lịch

So với “một số giây trước” và so với một khoảng tương đương theo lịch là hai khái niệm cần phân biệt. Datadog có `timeshift()` cho dịch theo giây và `calendar_shift()` với mốc lịch cùng múi giờ trong các biểu đồ hỗ trợ. Điều này giúp phân tích chu kỳ nhưng không có nghĩa mọi tùy chọn lịch của dashboard đều được Change monitor hỗ trợ giống hệt. [Timeshift và Calendar shift](https://docs.datadoghq.com/dashboards/functions/timeshift/)

Nếu hệ thống phục vụ nhiều múi giờ, cùng một mốc UTC có thể rơi vào giờ làm việc khác nhau của người dùng. Với khu vực có đổi giờ theo mùa, “24 giờ trước” cũng cần được diễn giải cẩn thận khi mục tiêu là cùng giờ địa phương.

Hãy ghi múi giờ và mốc thời gian cụ thể trong quá trình kiểm tra. Không dùng một nhãn “so với hôm qua” để thay thế mô tả kỹ thuật của truy vấn thực tế.

## 7. Change alert có thể hết vi phạm khi mức giá trị vẫn xấu

Xét một dịch vụ có traffic ổn định 900 request/giây rồi giảm xuống 300 và giữ nguyên. Khi cửa sổ hiện tại ở mức 300 còn cửa sổ dịch quá khứ vẫn ở 900, thay đổi khoảng −66,67%.

Sau khi đủ thời gian trôi qua, cả hai cửa sổ đều có thể nằm trong giai đoạn 300. Khi đó thay đổi gần 0 dù lưu lượng chưa trở về 900.

```text
Trước sự cố:          hiện tại 900, baseline 900 → gần 0%.
Sau khi giảm:         hiện tại 300, baseline 900 → khoảng -66,67%.
Sự cố kéo dài đủ lâu: hiện tại 300, baseline 300 → gần 0%.
```

Đây là hệ quả của mốc quá khứ dịch theo thời gian, không phải bằng chứng phục hồi của dịch vụ. Trạng thái khôi phục của monitor có thể còn phụ thuộc điều kiện cấu hình, nhưng việc Change không còn vi phạm chỉ nói về mức biến động đang được đánh giá.

Nếu cần bảo vệ cả mức giá trị duy trì, thiết kế thêm tín hiệu có ý nghĩa như threshold về mức phục vụ, chỉ số thành công hoặc mục tiêu dịch vụ. Phải viết rõ vai trò của từng cảnh báo để tránh nhiều thông báo trùng nhau mà không giúp quyết định hành động khác.

Thông báo khôi phục nên nói đúng phạm vi:

```text
Mức biến động so với mốc quá khứ không còn vi phạm điều kiện monitor.
Cần kiểm tra mức lưu lượng hiện tại và ảnh hưởng dịch vụ trước khi
kết luận sự cố đã được khắc phục hoàn toàn.
```

Không viết “traffic đã trở lại bình thường” nếu monitor chỉ xác minh độ thay đổi tương đối đã giảm.

## 8. Dữ liệu trễ, thiếu điểm và thay đổi tập nhóm

Change alert cần dữ liệu cho cả phần hiện tại lẫn phần quá khứ. Một bên đủ dữ liệu không bảo đảm phép so sánh hợp lệ.

Những câu hỏi cần kiểm tra:

- Cùng metric và cùng cách tổng hợp có còn đúng ở cả hai khoảng không?
- Các tag nhận diện nhóm có tồn tại ở cả hai khoảng không?
- Dữ liệu ở cửa sổ hiện tại đã khả dụng đầy đủ chưa?
- Rollup, interpolation hoặc modifier có làm thay đổi cách căn chỉnh điểm không?
- Metric có đổi đơn vị hoặc cách báo trong khoảng giữa hai cửa sổ không?

Ví dụ, nhóm theo `version` có thể làm phiên bản vừa triển khai không có baseline 30 phút trước. Nếu mục tiêu là quan sát toàn dịch vụ xuyên qua deploy, nhóm theo một tag ổn định hơn có thể phù hợp. Nếu mục tiêu là so phiên bản, cần thiết kế baseline và tập đối tượng đúng cho yêu cầu đó; không ép dữ liệu thiếu thành 0.

Với một counter tích lũy có reset khi tiến trình khởi động, phép trừ trực tiếp có thể phản ánh reset thay vì suy giảm hoạt động. Chọn metric count/rate hoặc cách biến đổi theo đúng nguồn và ý nghĩa nghiệp vụ. Không thêm `as_count()` vào mọi gauge như một mẹo chung vì modifier có thể thay đổi cả đường đánh giá.

Nếu dữ liệu tới trễ, evaluation delay có thể giúp cửa sổ kết thúc xa hiện tại hơn để điểm có thời gian xuất hiện. Nếu metric thưa, require full window cũng cần được kiểm tra. Những tùy chọn này không tạo baseline chưa từng được gửi hoặc sửa tag sai. [Điều chỉnh đánh giá metric thưa hoặc tới trễ](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)
## 9. Tái lập một lần đánh giá bằng Notebook

Khi monitor cho kết quả khác dự đoán, chọn một lần đánh giá cụ thể và dựng lại các thành phần. Không chỉ nhìn hai điểm nổi bật trên biểu đồ rồi tính phần trăm từ chúng.

### Bước 1: Ghi cấu hình và mốc đánh giá

```text
Monitor và nhóm cần kiểm tra:
Thời điểm đánh giá, múi giờ:
Metric, đơn vị và loại dữ liệu:
Bộ lọc và phép gộp series:
Window W:
Khoảng dịch S:
Change hoặc % Change:
Phép tổng hợp kết quả:
Modifiers, rollup và evaluation delay:
Ngưỡng và toán tử:
```

Nếu đang kiểm tra kết quả lịch sử, phân biệt cấu hình tại thời điểm đó với cấu hình hiện tại. Một thay đổi filter hoặc nhóm có thể làm biểu đồ hôm nay không còn tái hiện đúng monitor lúc xảy ra sự cố.

### Bước 2: Dựng chuỗi nền cùng phạm vi

Trong Notebook hoặc biểu đồ hỗ trợ, tạo query nền và đặt alias, chẳng hạn `a`:

```text
sum:learning.checkout.request_rate{env:prod,service:checkout-api} by {region}
```

Chọn đúng region đang điều tra. Giữ các modifiers và cách tổng hợp giống monitor. Không tự thêm rollup chỉ để đồ thị mượt hơn trong lúc cần so kết quả chính xác.

### Bước 3: Dựng chuỗi quá khứ bằng timeshift

Với S = 30 phút = 1.800 giây, dùng thành phần timeshift tương ứng. Tài liệu Datadog hướng dẫn dùng thời lượng âm để tái lập phần quá khứ của Change alert. [Tái lập Change Alert trong Notebook](https://docs.datadoghq.com/monitors/types/change-alert/#reconstructing-the-query)

Cách viết công thức với alias minh họa:

```text
b = timeshift(a, -1800)
change = a - b
pct = ((a - b) / b) * 100
```

Các dòng có dấu `=` diễn tả tên thành phần trong quá trình dựng đồ thị, không phải một payload monitor hoặc một script cần chạy. Trong editor thực tế, tạo query/formula theo cơ chế alias được hỗ trợ.

Có thể dùng trực tiếp công thức phần trăm được diễn đạt từ một query `a`:

```text
((a - timeshift(a, -1800)) / timeshift(a, -1800)) * 100
```

Trước khi xem phần trăm, hiển thị cả hai chuỗi gốc. Nếu chuỗi quá khứ không có điểm hoặc khác phạm vi, một đường phần trăm trống hay bất thường chưa đủ để kết luận lưu lượng đã giảm.

### Bước 4: Khóa đúng cửa sổ và áp đúng thứ tự tổng hợp

Với ví dụ kết thúc lúc 14:30, W = 5 phút và không có evaluation delay, kiểm tra cửa sổ hiện tại 14:25–14:30. Chuỗi timeshift đưa phần quá khứ tương ứng lên cùng trục để so sánh.

Sau khi tạo chuỗi Change hoặc % Change, áp phép tổng hợp đúng như monitor đang dùng và đối chiếu đường đánh giá phù hợp. Nếu truy vấn có `as_count()` hoặc công thức phức tạp, đọc lại quy tắc riêng của nó; không chỉ lấy một average bất kỳ trên dashboard rồi coi là cùng phép tính.

Một bản ghi đối chiếu có thể là:

```text
Nhóm: region ap-southeast-1.
Tập dữ liệu hiện tại và quá khứ: đã kiểm tra cùng đơn vị và bộ lọc.
Cửa sổ: 14:25–14:30 UTC+07:00; shift 30 phút.
Thứ tự tính: ghi đúng đường đánh giá của truy vấn đã lưu.
Kết quả dựng lại:
Kết quả Evaluated Data:
Sai khác và giả thuyết giải thích, nếu có:
```

### Bước 5: So với dữ liệu đánh giá và chuyển trạng thái

Trang trạng thái monitor phân biệt dữ liệu nguồn với kết quả đã tổng hợp theo cấu hình đánh giá. Dùng các chế độ xem và bộ lọc nhóm để đối chiếu đúng đối tượng và thời gian. [Status Graphs của monitor](https://docs.datadoghq.com/monitors/status/graphs/)

Một kết quả số vượt ngưỡng và một thông báo gửi tới người nhận là hai bước khác nhau. Nếu giá trị đánh giá đúng nhưng không có tin nhắn, xem chuyển trạng thái, downtime/mute, người nhận và chính sách nhắc lại. Không sửa dấu của % Change để giải quyết một lỗi ở đường thông báo.

Nếu dựng lại không khớp, thu hẹp từng thành phần: bỏ công thức để xem `a`, xem riêng dữ liệu quá khứ, kiểm tra điểm thiếu, rồi bổ sung lại phép biến đổi theo đúng thứ tự. Giữ bản ghi cấu hình thay vì thay nhiều tham số cùng lúc.

## 10. Chọn cửa sổ và ngưỡng để cảnh báo có thể hành động

Một cửa sổ ngắn thường phản ứng nhanh hơn với thay đổi nhưng nhạy hơn với dao động. Cửa sổ dài có thể làm kết quả ổn định hơn trong một số tình huống, đồng thời kéo dài thời gian quan sát và làm mờ biến động ngắn.

Khoảng dịch ngắn có thể bám sát xu hướng gần đây, nhưng baseline cũng có thể sớm đi vào cùng giai đoạn lỗi. Khoảng dịch dài hơn có thể tránh một số hiệu ứng đó, nhưng tăng khả năng khác bối cảnh vận hành.

Đừng tối ưu chỉ theo số cảnh báo ít nhất. Hãy kiểm tra bốn câu hỏi:

1. Những sự cố có ý nghĩa đã biết có được phát hiện không?
2. Những thay đổi bình thường theo lịch có tạo cảnh báo không cần hành động không?
3. Thời gian phát hiện có phù hợp với mức ảnh hưởng không?
4. Sau khi Change hết vi phạm, mức giá trị thực tế có còn cần xử lý không?

Thông điệp cảnh báo nên nêu rõ câu hỏi đang đo:

```text
Lưu lượng checkout của nhóm region đang giảm mạnh so với dữ liệu dịch
30 phút về trước, theo điều kiện đánh giá trong 5 phút.

Kiểm tra:
- Lưu lượng hiện tại và quy mô bị ảnh hưởng.
- Routing, lỗi request và thay đổi gần đây.
- Tình trạng nguồn metric và baseline trong khoảng so sánh.
- Nhu cầu thực tế hoặc lịch hoạt động có giải thích được mức giảm không.
```

Thêm region, dashboard, runbook và người nhận thật khi đã thống nhất trong môi trường vận hành. Không ghi nguyên nhân gốc vào tiêu đề nếu Change alert chỉ cho biết đã có một biến động.

## 11. Bài thực hành: từ yêu cầu đến kết quả có thể giải thích

Dùng metric đã có trong môi trường học hoặc một bảng dữ liệu mô phỏng. Không cần tạo sự cố production hay gửi cảnh báo vào kênh trực thật để hoàn thành bài tập.

### 11.1. Viết một yêu cầu tăng và một yêu cầu giảm

Ví dụ:

```text
Yêu cầu A: backlog tăng theo đơn vị tác vụ so với 30 phút trước.
Yêu cầu B: lưu lượng giảm theo phần trăm so với 30 phút trước.
```

Với mỗi yêu cầu, ghi metric, đơn vị, miền giá trị, nhóm, người xử lý và hành động đầu tiên. Nếu không biết dữ liệu có được gửi khi giá trị bằng 0 hay không, ghi đây là thông tin cần xác minh.

### 11.2. Tính tay để kiểm tra dấu và đơn vị

Dùng các cặp giá trị ổn định sau làm bài tập toán học:

| Trường hợp | b | a | Điều cần giải thích |
|---|---:|---:|---|
| Tăng | 100 | 170 | Change và % Change khác đơn vị thế nào? |
| Giảm | 100 | 45 | Toán tử và dấu nào phát hiện mức giảm? |
| Baseline nhỏ | 2 | 6 | Vì sao phần trăm lớn nhưng quy mô nhỏ? |
| Baseline 0 | 0 | 5 | Vì sao không gọi đây là tăng 100%? |
| Mức xấu không đổi | 30 | 30 | Vì sao Change gần 0 chưa chứng minh khỏe? |
| Tỷ lệ từ 1% lên 2% | 1 | 2 | Điểm phần trăm khác phần trăm tương đối thế nào? |

Sau đó dùng ít nhất hai cặp điểm dao động trong cùng cửa sổ để chứng minh “trung bình phần trăm từng cặp” và “phần trăm giữa hai trung bình” có thể khác nhau.

### 11.3. Đánh dấu hai cửa sổ trên trục thời gian

Chọn một T, W và S cụ thể. Viết cả thời gian hiện tại lẫn quá khứ với múi giờ rõ ràng.

Thử đổi W nhưng giữ S, rồi đổi S nhưng giữ W. Giải thích sự khác nhau bằng những khoảng timestamp được lấy, không chỉ bằng tên nút trong giao diện.

Nếu thêm evaluation delay, xác định lại mốc kết thúc cửa sổ dùng để đánh giá. Không đổi cả delay, window và threshold cùng lúc trong một thử nghiệm muốn tìm nguyên nhân.

### 11.4. Dựng cấu hình và xem trước

Tạo cấu hình trong khu vực thử nghiệm hoặc mô tả cấu hình nếu chỉ dùng dữ liệu mô phỏng. Kiểm tra metric nền, nhóm, loại thay đổi, phép tổng hợp, hai tham số thời gian và ngưỡng có đúng yêu cầu không.

Dùng preview và dữ liệu lịch sử để xem cả giai đoạn bình thường lẫn một biến động có ý nghĩa. Preview theo cấu hình hiện tại giúp kiểm tra ý nghĩa truy vấn, nhưng với dữ liệu backfill cần nhớ rằng lịch sử đang thấy có thể chứa điểm tới sau lần đánh giá gốc. [Preview khi cấu hình monitor](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Nếu thực sự kiểm thử thông báo, dùng một monitor học tập và kênh đã được thống nhất. Test message thành công chưa chứng minh phép so sánh thời gian đang đúng.

### 11.5. Kiểm tra ít nhất năm tình huống

| Tình huống | Kết quả cần xác minh |
|---|---|
| Dữ liệu ổn định bình thường | Change gần mức mong đợi, không vi phạm ngoài ý muốn |
| Giảm mạnh ở một region | Đúng nhóm và đúng hướng giảm được phát hiện |
| Mức giảm kéo dài đến khi baseline cũng thấp | Hiểu vì sao Change có thể trở về gần 0 |
| Baseline thiếu hoặc bằng 0 | Không bị diễn giải sai thành mức tăng/giảm hợp lệ |
| Nhóm mới hoặc tag đổi sau deploy | Phạm vi so sánh và độ bao phủ được ghi rõ |

Bổ sung kiểm tra chu kỳ bình thường nếu dịch vụ có traffic theo giờ hoặc ngày. Nếu chưa có dữ liệu đại diện, ghi rõ giới hạn thay vì tuyên bố cấu hình đã được kiểm chứng cho mọi tình huống.

### 11.6. Lưu quyết định dưới dạng ngắn

```text
Câu hỏi vận hành:
Metric và đơn vị:
Phạm vi và nhóm:
Change hoặc % Change, cùng lý do:
Cửa sổ W:
Khoảng dịch S:
Phép tổng hợp và đường đánh giá:
Ngưỡng, toán tử và hướng biến động:
Lý do baseline phù hợp:
Cách xử lý baseline thấp, 0 hoặc thiếu:
Cách kiểm tra mức giá trị duy trì:
Kết quả tái lập và kiểm thử:
Giới hạn chưa kiểm chứng:
```

Mục tiêu là một người khác có thể đọc cấu hình, xác định hai cửa sổ và giải thích vì sao monitor báo hoặc không báo trong một trường hợp cụ thể.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Absolute change luôn là số dương | Change là `a - b`, có dấu tăng hoặc giảm |
| “Giảm 40%” dùng điều kiện lớn hơn −40 | Giảm hơn 40% thường cần kết quả nhỏ hơn −40 |
| Từ 0 lên một giá trị dương là tăng 100% | Công thức phần trăm có mẫu số 0, không cho tỷ lệ hữu hạn thông thường |
| Cửa sổ 5 phút, compare 30 phút là so với trung bình 30 phút | Hai khoảng dài 5 phút được dịch nhau 30 phút trong mô hình này |
| Trung bình phần trăm luôn bằng phần trăm giữa hai trung bình | Thứ tự phép toán có thể tạo kết quả khác nhau |
| Change hết vi phạm nghĩa là giá trị đã trở lại bình thường | Baseline có thể đã đi vào cùng giai đoạn mức xấu |
| Nhóm phiên bản mới không có baseline thì dùng 0 | Thiếu dữ liệu phải được kiểm tra và xử lý theo thiết kế |
| % Change lớn luôn là ảnh hưởng lớn | Cần xem quy mô baseline và đối tượng bị ảnh hưởng |
| Thêm modifier hoặc rollup không đổi ý nghĩa | Nó có thể đổi đơn vị, điểm dữ liệu và đường đánh giá |
| Change alert tự biết chu kỳ bình thường | Nó dùng phép so sánh đã cấu hình; hành vi theo chu kỳ cần được cân nhắc riêng |

Một Change alert hữu ích có mốc so sánh phù hợp, đơn vị rõ và phép tính có thể tái lập. Giữ riêng mức biến động với mức giá trị đang duy trì giúp bạn dùng cảnh báo này để phát hiện thay đổi sớm mà vẫn đánh giá đúng ảnh hưởng thực tế của hệ thống.