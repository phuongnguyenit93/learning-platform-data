# Kiểm tra triển khai bằng A/A test và phát hiện sample ratio mismatch

> **Trọng tâm bài học:** Dùng A/A để kiểm tra toàn bộ đường triển khai thử nghiệm và dùng SRM để phát hiện mất cân đối số đơn vị so với tỷ lệ phân bổ đã chốt. **Nguyên tắc cốt lõi:** Chưa diễn giải mức tăng sản phẩm khi chất lượng phân nhóm hoặc dữ liệu còn bất thường chưa được giải thích; không có cảnh báo cũng chưa chứng minh hệ thống hoàn toàn đúng.

## Mục tiêu học tập

- Phân biệt A/A test, kiểm tra SRM và kiểm định chênh lệch chỉ số sản phẩm.
- Xác định đơn vị ngẫu nhiên hóa, tập kiểm tra và các tầng assignment, trigger, exposure, outcome cho một thử nghiệm.
- Tính số kỳ vọng và thống kê chi-bình phương cho tỷ lệ phân bổ đã định, rồi đối chiếu ngưỡng cảnh báo đúng kế hoạch.
- Khoanh vùng tầng đầu tiên xuất hiện bất thường và chọn bằng chứng để kiểm tra giả thuyết nguyên nhân.
- Lập quyết định tiếp tục, chờ dữ liệu hoặc sửa và chạy lại mà không đánh đồng p lớn với bằng chứng tương đương.

Một nhóm sản phẩm chuẩn bị thử nghiệm luồng đặt lịch mới. Bảng kết quả cho thấy nhóm B có tỷ lệ hoàn tất cao hơn A, nhưng B cũng có ít người dùng được ghi nhận hơn đáng kể. Trước khi đưa thay đổi vào lộ trình ra mắt, Product Manager cần trả lời một câu hỏi nền tảng: chênh lệch đến từ trải nghiệm sản phẩm, hay từ hệ thống chia nhóm và thu thập dữ liệu?

A/A test giúp kiểm tra hệ thống khi hai nhóm nhận cùng trải nghiệm. Kiểm tra sample ratio mismatch, viết tắt là SRM, giúp phát hiện số đơn vị được quan sát ở các nhóm không phù hợp với tỷ lệ phân bổ đã định. Đây là các bước bảo vệ chất lượng bằng chứng trước khi dùng số liệu để ưu tiên tính năng hoặc điều chỉnh hướng phát triển sản phẩm.

## 1. A/A test kiểm tra điều gì?

### 1.1. Hai nhãn thử nghiệm, cùng một trải nghiệm

Trong A/A test, người dùng vẫn được phân ngẫu nhiên vào hai nhãn, chẳng hạn `A1` và `A2`, nhưng cả hai nhãn trỏ tới cùng giao diện, quy tắc nghiệp vụ và cấu hình sản phẩm. Việc gán nhóm, ghi nhận sự kiện, xử lý dữ liệu và tính chỉ số phải đi qua đường triển khai gần với A/B thật nhất có thể.

Ví dụ, cả `A1` và `A2` đều nhận luồng đặt lịch hiện hành. Không có nhóm nào nhận luồng mới. Nếu báo cáo liên tục cho thấy `A2` vượt trội, nhóm cần điều tra cách phân bổ hoặc đo lường thay vì kết luận luồng hiện hành tự tạo ra hai hiệu quả khác nhau.

Một A/A test có thể giúp phát hiện:

- Một người dùng bị đổi nhóm giữa các lần truy cập.
- Hai nhánh có điều kiện đủ tư cách tham gia khác nhau ngoài chủ đích.
- Một nhánh thiếu sự kiện hoặc gửi trùng sự kiện.
- Việc ghép dữ liệu làm mất bản ghi không cân xứng.
- Cách tính sai số không phù hợp với đơn vị phân nhóm.
- Quy trình đọc kết quả tạo quá nhiều kết luận dương tính giả.

A/A là một thành phần xây dựng độ tin cậy của nền tảng thử nghiệm, chứ không chỉ là thao tác kiểm tra giao diện giống nhau. Xem thêm phần giới thiệu của các tác giả trong [The A/A Test](https://www.cambridge.org/core/books/abs/trustworthy-online-controlled-experiments/aa-test/D0779D2FB153D36DD4C624BA207E41C2).

### 1.2. A/A và SRM có vai trò khác nhau

| Kiểm tra | Câu hỏi chính | Điều chưa thể kết luận khi kiểm tra đạt |
| --- | --- | --- |
| A/A test | Khi không có thay đổi sản phẩm, toàn bộ quy trình có tạo ra kết quả bất thường không? | Mọi A/B sau này đều đúng; các lỗi chỉ xuất hiện với tính năng mới không còn tồn tại |
| SRM | Số đơn vị được quan sát theo nhóm có phù hợp với tỷ lệ phân bổ kỳ vọng không? | Sự kiện, doanh thu và cách tính chỉ số đều chính xác |
| Kiểm tra chỉ số trong A/A | Chênh lệch chỉ số có phù hợp với dao động ngẫu nhiên và độ nhạy dự kiến không? | Hai trải nghiệm chắc chắn tương đương ở mọi mức sai khác |
| Kiểm thử chức năng | Cấu hình và phần mềm có hoạt động đúng theo đặc tả không? | Phân bổ người dùng và dữ liệu phân tích không bị lệch |

SRM được kiểm tra cả trong A/A lẫn A/B. Không cần chờ kết thúc một A/A test mới có thể phát hiện lỗi phân bổ rõ ràng. Ngược lại, một A/A không có SRM vẫn có thể tính sai doanh thu giống nhau ở cả hai nhóm.

## 2. Chốt đơn vị phân nhóm và chuỗi dữ liệu trước khi chạy

### 2.1. Đơn vị nào được ngẫu nhiên hóa?

Đơn vị phân nhóm có thể là người dùng, tài khoản doanh nghiệp, hộ gia đình hoặc cụm địa lý. Đơn vị này quyết định cách đếm mẫu SRM và cách ước lượng sai số của chỉ số.

Nếu ngẫu nhiên hóa theo `user_id`, một người dùng có 30 phiên vẫn là một đơn vị trong phép kiểm tra phân bổ. Đếm số phiên thay cho số người sẽ đặt câu hỏi khác, vì số phiên có thể thay đổi do hành vi hoặc do tác động thật của sản phẩm.

Nếu ngẫu nhiên hóa theo tài khoản doanh nghiệp, không được mặc định số nhân viên ở hai nhánh phải chia đúng 50/50. Hai nhánh có thể có số tài khoản cân bằng nhưng quy mô tài khoản khác nhau. Khi đó cần kiểm tra phân bổ tài khoản theo thiết kế; phần phân tích chỉ số phải tính đến việc người dùng nằm chung một cụm.

Với một thử nghiệm theo người dùng, cần thống nhất:

- Khóa phân nhóm ổn định, không dùng thông tin nhận dạng trực tiếp nếu không cần thiết.
- Cách xử lý người chưa đăng nhập rồi đăng nhập.
- Cách xử lý nhiều thiết bị, xóa bộ nhớ trình duyệt và cài lại ứng dụng.
- Nguyên tắc giữ nguyên nhóm trong cùng phiên bản cấu hình thử nghiệm.
- Chính sách với bản ghi có nhiều nhãn nhóm, thiếu khóa hoặc thiếu thời điểm gán.

Không tự chọn bản ghi cuối cùng để che việc một đơn vị xuất hiện ở cả A và B. Đây là dấu hiệu cần đo lường và điều tra.

### 2.2. Phân biệt các tầng dữ liệu

```mermaid
flowchart TD
    E["Đủ điều kiện tham gia"] --> A["Gán nhóm và lưu assignment"]
    A --> T["Đạt trigger chung đã định"]
    T --> X["Phục vụ trải nghiệm và ghi exposure"]
    X --> O["Phát sinh sự kiện hành vi"]
    O --> P["Lọc, khử trùng lặp và ghép dữ liệu"]
    P --> M["Bảng phân tích chỉ số"]
    A -.-> C["Đối soát số đơn vị ở từng tầng"]
    T -.-> C
    X -.-> C
    M -.-> C
    C --> D["Khoanh vùng tầng đầu tiên lệch và điều tra"]
```

- **Assignment:** quyết định gán một đơn vị vào nhãn thử nghiệm.
- **Trigger:** điều kiện xác định đơn vị nằm trong phạm vi liên quan đến thử nghiệm, chẳng hạn mở trang đặt lịch.
- **Exposure:** bản ghi về việc trải nghiệm đã được phục vụ hoặc hiển thị theo định nghĩa của nhóm. Phải nói rõ đó là phản hồi máy chủ hay hiển thị thành công trên thiết bị.
- **Outcome:** kết quả cần đo, chẳng hạn hoàn tất đặt lịch trong một cửa sổ thời gian xác định.

Một nhãn `exposed` không tự bảo đảm người dùng đã nhìn thấy nội dung. Sự kiện do máy chủ phát khi trả phản hồi và sự kiện do thiết bị phát sau khi dựng giao diện có thể khác nhau. Nhóm cần định nghĩa chính xác rồi kiểm tra từng tầng.

### 2.3. Hợp đồng dữ liệu tối thiểu

Trước khi chạy, PM cùng kỹ sư và người phân tích nên thống nhất các trường sau:

| Nhóm dữ liệu | Trường hoặc quy tắc cần có | Công dụng |
| --- | --- | --- |
| Nhận diện thử nghiệm | Mã thử nghiệm, phiên bản cấu hình | Không trộn dữ liệu của các lần sửa cấu hình |
| Phân bổ | Khóa đơn vị, nhãn nhóm, thời điểm gán | Đếm đúng đơn vị và phát hiện đổi nhóm |
| Tỷ lệ dự kiến | Tỷ lệ từng nhóm, thời điểm có hiệu lực | Tính số lượng kỳ vọng đúng |
| Tiếp xúc | Mã sự kiện, thời điểm, định nghĩa exposure | Kiểm tra mất hoặc trùng sự kiện |
| Chẩn đoán | Nền tảng, phiên bản ứng dụng, khu vực nếu cần | Khoanh vùng bất thường |
| Chỉ số | Tử số, mẫu số, cửa sổ ghi nhận | Tránh mỗi nhóm tính theo một quy tắc |

Chỉ thu thập những thuộc tính cần cho mục tiêu phân tích, theo chính sách dữ liệu của tổ chức. Nhật ký phục vụ điều tra cũng cần được giới hạn quyền truy cập.

## 3. Thiết kế một A/A test có thể dùng để ra quyết định

### 3.1. Xác định phạm vi kiểm tra

A/A nên đi qua cùng hệ thống phân nhóm, cờ tính năng, bộ ghi sự kiện và đường xử lý dữ liệu sẽ dùng cho A/B. Nếu dùng một đường ghi log riêng đã được đơn giản hóa, kết quả chỉ xác nhận đường riêng đó.

Hai nhánh phải giống nhau cả về nội dung lẫn các cấu hình có thể ảnh hưởng hành vi: giá, ưu đãi, quyền truy cập, dữ liệu trả về, thời gian chờ hoặc cơ chế lưu đệm. Nếu một nhánh thực sự chậm hơn do cách triển khai, đây là tác động cần phát hiện, không thể bỏ qua chỉ vì giao diện giống nhau.

Có thể chia ngẫu nhiên dữ liệu lịch sử để kiểm tra mã tính toán, nhưng cách này không đi qua hệ thống phân phối đang hoạt động. Nó không thay thế A/A trực tiếp khi cần kiểm tra gán nhóm, cờ tính năng và ghi nhận exposure.

### 3.2. Viết kế hoạch trước khi xem kết quả

Kế hoạch tối thiểu cần trả lời:

1. Ai đủ điều kiện, ai bị loại, và quy tắc đó được áp dụng ở thời điểm nào?
2. Đơn vị phân nhóm là gì, tỷ lệ dự kiến bao nhiêu, phiên bản cấu hình nào được sử dụng?
3. Hai nhánh được xác nhận có cùng trải nghiệm bằng cách nào?
4. Những chỉ số nào dùng để phát hiện lỗi đo lường và lỗi tác động ngoài ý muốn?
5. Chạy bao lâu để có đủ mẫu, đủ thời gian ghi nhận chỉ số và phủ các biến động vận hành liên quan?
6. Độ lệch nhỏ nhất cần phát hiện là bao nhiêu? Cỡ mẫu có đủ cho độ nhạy đó không?
7. Khi nào đọc kết quả chính thức, ngưỡng cảnh báo nào áp dụng và ai nhận cảnh báo?
8. Điều kiện nào cho phép chuyển sang A/B, điều kiện nào buộc điều tra hoặc chạy lại?

Không có một số ngày hoặc một cỡ mẫu đúng cho mọi A/A. Chỉ số hiếm cần nhiều mẫu hơn; chỉ số có cửa sổ bảy ngày cần chờ đủ thời gian trưởng thành của dữ liệu. Thời gian chạy dài không tự sửa được thiên lệch hệ thống.

### 3.3. Tách cổng chất lượng khỏi mục tiêu kinh doanh

Đối với A/A, mục tiêu không phải làm chỉ số kinh doanh tăng. Một bảng kiểm khả thi có thể gồm:

| Cổng | Điều kiện đã thống nhất trước |
| --- | --- |
| Trải nghiệm | Cùng cấu hình nghiệp vụ; không có khác biệt chức năng ngoài chủ đích |
| Gán nhóm | Không có trường hợp đổi nhóm trái chính sách; khóa và phiên bản cấu hình hợp lệ |
| Phân bổ | Không còn SRM chưa giải thích ở tập phân tích phù hợp |
| Ghi nhận | Không còn mất, trùng hoặc sai nhãn bất đối xứng chưa xử lý |
| Chỉ số | Định nghĩa tử số, mẫu số và thời gian ghi nhận thống nhất |
| Độ nhạy | Đủ mẫu để đánh giá các sai khác có ý nghĩa đối với mục tiêu kiểm tra |
| Vận hành | Có người chịu trách nhiệm, cảnh báo và phương án ngừng thử nghiệm |

Ngưỡng cho tỷ lệ thiếu log hoặc bản ghi lỗi phải gắn với rủi ro và hệ thống cụ thể. Không nên sao chép một tỷ lệ chung rồi xem đó là tiêu chuẩn an toàn tuyệt đối.

## 4. Phát hiện sample ratio mismatch đúng cách

### 4.1. Sai khác quan sát được chưa đồng nghĩa có SRM

Tỷ lệ cấu hình 50/50 không yêu cầu mọi thời điểm đều có số người dùng bằng nhau. Phân nhóm ngẫu nhiên thường tạo ra dao động. SRM là tín hiệu cho thấy mức lệch quan sát khó giải thích chỉ bằng dao động theo mô hình phân bổ dự kiến.

Microsoft mô tả SRM như một dấu hiệu về độ tin cậy cần được chẩn đoán và giải quyết trước khi tin vào hiệu quả A/B. Đây là lý do kiểm tra này nên đứng trước việc diễn giải mức tăng chỉ số. Xem [Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/).

### 4.2. Kiểm định độ phù hợp chi-bình phương

Giả sử có `k` nhóm, các đơn vị được phân nhóm độc lập theo xác suất đã định và mỗi đơn vị chỉ được đếm một lần trong tập kiểm tra:

- `O_i`: số đơn vị quan sát ở nhóm `i`.
- `p_i`: xác suất phân bổ đã định cho nhóm `i`, tổng các `p_i` bằng 1.
- `N`: tổng số đơn vị quan sát qua các nhóm.
- `E_i = N × p_i`: số đơn vị kỳ vọng của nhóm `i`.

Thống kê Pearson:

```text
χ² = Σ [(O_i − E_i)² / E_i]
```

Nếu xác suất được chốt trước, không ước lượng từ chính số đếm đang kiểm tra, số bậc tự do là `k − 1`. Với hai nhóm, số bậc tự do là 1. Giá trị p là xác suất thu được thống kê ít nhất lớn như đã quan sát nếu mô hình phân bổ đúng.

Các điểm cần giữ rõ:

- Giá trị p nhỏ là bằng chứng chống lại mô hình phân bổ đang giả định. Nó không cho biết xác suất hệ thống có lỗi là bao nhiêu.
- Giá trị p lớn chưa chứng minh hệ thống đúng. Mẫu có thể quá ít hoặc lỗi không làm lệch số lượng nhóm.
- Phải dùng tỷ lệ cấu hình, không lấy tỷ lệ quan sát để làm tỷ lệ kỳ vọng. Làm vậy sẽ khiến phép kiểm tra mất ý nghĩa.
- Số đếm phải là các nhóm loại trừ nhau. Các đơn vị có nhiều nhãn cần được điều tra trước khi đưa vào một bảng kiểm định đơn giản.
- Xấp xỉ chi-bình phương cần số kỳ vọng đủ lớn. Khi nhánh nhỏ có rất ít đơn vị, cần phương pháp thích hợp hơn, chẳng hạn kiểm định nhị thức chính xác cho hai nhóm, theo kế hoạch của người phân tích.

### 4.3. Ví dụ tính tay

Một A/A phân bổ 50/50 thu được tổng cộng 10.000 người dùng độc lập:

| Nhóm | Quan sát `O` | Kỳ vọng `E` | Đóng góp vào `χ²` |
| --- | ---: | ---: | ---: |
| A1 | 5.250 | 5.000 | 12,5 |
| A2 | 4.750 | 5.000 | 12,5 |
| Tổng | 10.000 | 10.000 | 25 |

```text
χ² = (5.250 − 5.000)² / 5.000
   + (4.750 − 5.000)² / 5.000
   = 25
```

Với một bậc tự do, giá trị p xấp xỉ `5,73 × 10⁻⁷`. Nếu kế hoạch đã chọn ngưỡng cảnh báo SRM là `0,001`, trường hợp này phát cảnh báo.

Để thấy vì sao không thể chỉ nhìn tỷ lệ lệch:

| A1 / A2 | Tỷ lệ A1 | `χ²` theo 50/50 | Giá trị p xấp xỉ | Cảnh báo ở ngưỡng `0,001` |
| --- | ---: | ---: | ---: | --- |
| 525 / 475 | 52,5% | 2,5 | 0,114 | Không |
| 5.250 / 4.750 | 52,5% | 25 | 0,000000573 | Có |
| 5.100 / 4.900 | 51,0% | 4 | 0,0455 | Không |

Cùng tỷ lệ 52,5/47,5 nhưng bằng chứng khác nhau khi cỡ mẫu khác nhau. Dòng cuối không phát cảnh báo theo ngưỡng đã chọn, nhưng cũng không cấp chứng nhận rằng dữ liệu hoàn hảo.

Ngưỡng `0,001` ở đây là lựa chọn minh họa, không phải quy chuẩn bắt buộc. Tổ chức cần cân nhắc số lần kiểm tra, chi phí điều tra, độ nhạy mong muốn và mức rủi ro chấp nhận được.

### 4.4. Tỷ lệ không phải lúc nào cũng là 50/50

Nếu thiết kế là 90/10 và có 20.000 đơn vị, số kỳ vọng là 18.000 và 2.000. Kiểm định theo 50/50 sẽ phát hiện một “bất thường” do chính người phân tích tạo ra.

Khi thay đổi tỷ lệ trong quá trình tăng dần lưu lượng, cần giữ lịch sử cấu hình. Có thể kiểm tra riêng các giai đoạn đồng nhất theo thiết kế. Với những đơn vị mới được gán ở mỗi giai đoạn, số kỳ vọng gộp có thể tính bằng:

```text
E_i = Σ_giai_đoạn (N_giai_đoạn × p_i,giai_đoạn)
```

Công thức này không cho phép nhân bản cùng một người dùng qua nhiều giai đoạn rồi coi họ là các đơn vị độc lập. Người đã được gán và giữ nguyên nhóm phải được xử lý theo quy tắc phân bổ ban đầu. Các thiết kế phân tầng, phân cụm hoặc có quota cần phép kiểm tra phù hợp; không mặc định mọi bảng số đếm đều tuân theo mô hình chia ngẫu nhiên độc lập đơn giản.

## 5. Đọc chỉ số A/A mà không hiểu nhầm thống kê

### 5.1. Không có khác biệt thật vẫn có kết quả “có ý nghĩa”

Nếu kiểm định được hiệu chỉnh đúng, giả thuyết không là đúng và dùng ngưỡng `0,05` cho một lần đọc đã định, vẫn có khoảng 5% khả năng bác bỏ nhầm giả thuyết không. Vì vậy, một chỉ số A/A có `p < 0,05` chưa tự nó chứng minh có lỗi triển khai.

Nếu kiểm tra 20 chỉ số độc lập, đều không có khác biệt thật, xác suất xuất hiện ít nhất một kết quả dương tính giả ở ngưỡng 5% là:

```text
1 − (1 − 0,05)^20 ≈ 64,2%
```

Các chỉ số sản phẩm thường có tương quan nên con số 64,2% không áp dụng nguyên xi cho mọi bảng kết quả. Bài học là cần chốt trước bộ chỉ số chính và cách xử lý nhiều phép kiểm định. Không lựa chỉ số có p nhỏ nhất rồi tuyên bố A/A đã hỏng.

### 5.2. Không có ý nghĩa thống kê chưa phải chứng minh tương đương

Giả sử mức chênh lệch tỷ lệ hoàn tất của `A2 − A1` là `+0,1 điểm phần trăm`, với khoảng tin cậy 95% từ `−0,7` đến `+0,9 điểm phần trăm`. Khoảng này chứa 0, nên chưa có bằng chứng rõ về khác biệt theo phép kiểm định tương ứng. Nhưng nếu nhóm muốn loại trừ sai khác lớn hơn `±0,3 điểm phần trăm`, dữ liệu hiện tại chưa đủ chính xác.

Cần phân biệt:

- **Kiểm định khác biệt:** có bằng chứng cho thấy chênh lệch khác 0 không?
- **Đánh giá độ chính xác:** khoảng ước lượng còn cho phép những sai khác lớn đến đâu?
- **Kiểm định tương đương:** với biên tương đương định trước và phương pháp thích hợp, có đủ bằng chứng sai khác nằm trong biên đó không?

Không tự đổi một kết quả `p > 0,05` thành kết luận “hai nhóm giống hệt nhau”. Cũng không tùy ý nới biên tương đương sau khi thấy khoảng tin cậy.

### 5.3. Đọc lặp lại cần một cơ chế đã định

Mở bảng kết quả mỗi giờ rồi dừng ở lần đầu `p < 0,05` sẽ không còn giữ đặc tính sai số của một kiểm định cố định duy nhất. Theo dõi SRM ở nhiều thời điểm và nhiều phân khúc cũng có vấn đề nhiều phép kiểm tra.

Cách tổ chức thực tế:

- Tách cảnh báo vận hành sớm khỏi lần kết luận thống kê chính thức.
- Chốt lịch đọc hoặc dùng phương pháp tuần tự phù hợp, được người phân tích thiết kế.
- Ghi rõ tập phân khúc giám sát chính, tránh đào tùy ý hàng trăm lát cắt rồi diễn giải một p nhỏ như bằng chứng chắc chắn.
- Khi có tín hiệu kỹ thuật rõ như mất sự kiện hàng loạt, điều tra và bảo vệ người dùng ngay; không cần đợi đến lịch kết luận hiệu quả kinh doanh.

Nếu chạy nhiều A/A để kiểm tra độ hiệu chỉnh của nền tảng, cần đánh giá cả quy trình trên nhiều lần chạy phù hợp, thay vì yêu cầu mọi lần đều có p lớn. Những lần chạy hoặc chỉ số phụ thuộc nhau không được xem là các phép thử độc lập để suy luận đơn giản.

## 6. Điều tra SRM theo tầng, từ nguyên nhân đến ảnh hưởng

### 6.1. Bắt đầu từ mẫu số và cấu hình

Khi nhận cảnh báo, kiểm tra trước:

1. Mã thử nghiệm và phiên bản cấu hình có đúng không?
2. Tỷ lệ kỳ vọng có khớp cấu hình tại thời điểm gán không?
3. Đang đếm người dùng, tài khoản, phiên hay sự kiện?
4. Mỗi đơn vị có xuất hiện đúng một nhãn không?
5. Thời gian lấy dữ liệu, múi giờ và độ trễ dữ liệu có đồng nhất không?
6. Bộ lọc người dùng nội bộ, bot và bản ghi lỗi có áp dụng giống nhau không?
7. Có thay đổi cấu hình, nền tảng hoặc pipeline trùng thời điểm bất thường không?

Sai cấu hình truy vấn có thể tạo cảnh báo dù hệ thống phân nhóm hoạt động đúng. Ngược lại, tổng số cân bằng không đủ để loại trừ lỗi theo nền tảng: hai lệch ngược chiều có thể triệt tiêu nhau khi gộp.

### 6.2. Tìm tầng đầu tiên xuất hiện mất cân đối

| Quan sát | Giả thuyết nên kiểm tra | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Assignment đã lệch | Phân nhóm sai, khóa không ổn định, cấu hình tỷ lệ bị thay đổi | Nhật ký quyết định gán, phiên bản cấu hình, phân bố khóa |
| Assignment ổn nhưng trigger lệch trong A/A | Điều kiện kích hoạt khác nhau, ghi trigger thiếu | Đặc tả trigger, vị trí phát sự kiện, nhật ký hai nhánh |
| Trigger ổn nhưng exposure lệch | Mất log, lỗi tải hoặc hiển thị ở một nhánh | Log máy chủ, log thiết bị, nền tảng và phiên bản |
| Exposure ổn nhưng bảng phân tích lệch | Ghép bảng làm rơi hàng, lọc bất đối xứng, trễ dữ liệu | Số bản ghi qua từng bước xử lý, khóa join, thời gian đến |
| Tổng thể ổn nhưng một phân khúc lệch | Lỗi chỉ xảy ra ở phân khúc đó hoặc dao động do nhiều phép kiểm tra | Lịch triển khai, cỡ mẫu, kiểm tra lại giả thuyết kỹ thuật |
| Không có SRM nhưng chỉ số A/A chênh rõ | Sai định nghĩa chỉ số, khác trải nghiệm ngoài ý muốn, sai mô hình sai số | Payload, tử số/mẫu số, cách tổng hợp theo đơn vị, khoảng tin cậy |

Bảng này là danh sách giả thuyết điều tra, không phải ánh xạ chắc chắn một triệu chứng sang một nguyên nhân.

### 6.3. Không áp tỷ lệ phân bổ lên mọi tập con sau tác động

Trong A/B thật, nếu B làm người dùng bấm nút nhiều hơn, tập “người đã bấm nút” có thể nghiêng về B một cách hợp lệ. Đếm riêng người đã chuyển đổi rồi yêu cầu họ phải chia 50/50 sẽ nhầm kết quả sản phẩm với lỗi phân bổ.

Muốn kiểm tra SRM trên tập được kích hoạt, điều kiện kích hoạt phải bảo toàn tính so sánh theo thiết kế. Một điều kiện chung trước khi tính năng có thể tác động thường dễ diễn giải hơn. Nếu điều kiện nằm sau điểm tác động, cần thiết kế ghi nhận phản thực phù hợp: với nhóm đối chứng, xác định ai đáng lẽ đủ điều kiện thấy thay đổi nếu họ ở nhánh thử nghiệm. Không dùng tùy tiện một hành vi bị tính năng tác động làm điều kiện chọn mẫu.

Cần phân biệt hai câu hỏi:

- Số người phân vào nhóm có đúng tỷ lệ thiết kế không?
- Một kết quả sau phân nhóm có xảy ra thường xuyên hơn ở một nhánh không?

SRM trả lời câu hỏi thứ nhất trên một tập quan sát được xác định hợp lệ. Phân tích hiệu quả sản phẩm trả lời câu hỏi thứ hai bằng chỉ số và phương pháp tương ứng.

### 6.4. Không “sửa số” để xóa cảnh báo

Các cách xử lý sau không giải quyết nguyên nhân:

- Xóa ngẫu nhiên người dùng ở nhóm đông hơn để hai nhóm bằng nhau.
- Đổi tỷ lệ kỳ vọng thành tỷ lệ vừa quan sát.
- Loại phân khúc bất lợi chỉ vì nó gây SRM hoặc làm kết quả kém đẹp.
- Ghép lại nhóm, đổi nhãn hoặc chỉ giữ lần truy cập cuối mà không có lý do theo thiết kế.
- Tiếp tục thu thập với hy vọng một lỗi hệ thống sẽ tự biến mất khi mẫu lớn hơn.

Nếu thiếu dữ liệu có liên quan đến hành vi, cân bằng lại số lượng không khôi phục được những kết quả đã mất. Cần xác định nguyên nhân, phạm vi tác động và khả năng khôi phục. Chỉ dùng lại dữ liệu nếu chứng minh được cách sửa khôi phục đúng tập phân tích và giữ được giá trị suy luận; nếu không, chạy lại thường là lựa chọn đáng tin cậy hơn.

## 7. Sản phẩm mẫu: kiểm tra trước khi thử luồng đặt lịch mới

Toàn bộ số liệu trong tình huống này là giả lập để học cách ra quyết định, không phải kết quả của một sản phẩm đang vận hành.

### 7.1. Kế hoạch

Một nền tảng đặt lịch dịch vụ định thử rút gọn bước xác nhận. Trước A/B, nhóm chạy A/A trên luồng hiện hành:

- Phân nhóm theo người dùng đã đăng nhập, tỷ lệ 50/50.
- Hai nhãn `A1` và `A2` nhận cùng trải nghiệm.
- Mỗi người giữ nguyên nhãn trong phiên bản thử nghiệm.
- Trigger chung là mở trang xác nhận, được ghi trước phần mã hiển thị của hai nhánh.
- Exposure là sự kiện thiết bị xác nhận dựng xong trang.
- Chỉ số dự kiến cho A/B là hoàn tất đặt lịch trong 24 giờ sau trigger đầu tiên.
- Dữ liệu chỉ được đọc sau cửa sổ 24 giờ và khoảng đệm tiếp nhận sự kiện đã định.
- Ngưỡng SRM minh họa là `0,001` tại lần đọc đã chốt.

### 7.2. Số liệu ghi nhận

| Tầng, đếm người dùng duy nhất | A1 | A2 | Diễn giải ban đầu |
| --- | ---: | ---: | --- |
| Assignment | 10.000 | 10.000 | Không có lệch số lượng tại tầng gán |
| Đạt trigger chung | 9.600 | 9.600 | Chưa thấy lệch ở tầng trước hiển thị |
| Có log exposure | 9.600 | 8.400 | Bắt đầu xuất hiện mất cân đối |
| Có đặt lịch hoàn tất, ghép được với exposure | 960 | 924 | Chưa đủ cơ sở dùng để kết luận hiệu quả |

Với số exposure, tổng mẫu quan sát là 18.000. Dưới kỳ vọng 50/50:

```text
E_A1 = E_A2 = 9.000
χ² = (9.600 − 9.000)² / 9.000
   + (8.400 − 9.000)² / 9.000
   = 80
```

Thống kê này cho giá trị p nhỏ hơn rất nhiều ngưỡng `0,001`. Trong thiết kế A/A và trigger chung của tình huống, đây là tín hiệu mạnh cần điều tra tầng ghi exposure hoặc khả năng phục vụ trải nghiệm.

Nếu chỉ chia số đặt lịch ghép được cho số người có exposure:

```text
A1: 960 / 9.600 = 10,0%
A2: 924 / 8.400 = 11,0%
Chênh lệch: +1,0 điểm phần trăm
Mức tăng tương đối biểu kiến: 11,0% / 10,0% − 1 = 10,0%
```

Mức tăng biểu kiến này không phải bằng chứng về hiệu quả của luồng mới, vì chưa hề có luồng mới trong A/A. Hơn nữa, mẫu số của A2 đang có dấu hiệu thiếu dữ liệu. Nhóm phải tránh đưa con số `+10%` vào quyết định ưu tiên tính năng hoặc cam kết ngày ra mắt.

### 7.3. Hướng điều tra và quyết định

Nhóm so sánh thời điểm triển khai, nền tảng và phiên bản ứng dụng, rồi phát hiện một phiên bản thiết bị của A2 gửi sai tên sự kiện exposure. Đây là kết quả điều tra giả định của tình huống, không phải điều có thể suy ra chỉ từ bảng số đếm.

Cách xử lý:

1. Lưu lại cấu hình, truy vấn và thời điểm phát hiện để bảo toàn dấu vết điều tra.
2. Dừng việc kết luận hiệu quả và chưa bắt đầu A/B trên đường đo lường này.
3. Sửa ánh xạ sự kiện, kiểm thử tên sự kiện và đối soát với trigger chung.
4. Đánh giá log gốc có đủ để khôi phục exposure chính xác hay không. Không tự xem mọi người có trigger đều đã có exposure.
5. Nếu không thể khôi phục đáng tin cậy, loại giai đoạn lỗi khỏi dữ liệu dùng để kết luận; ghi rõ lý do và chạy A/A lại với phiên bản cấu hình mới.
6. Chỉ chuyển sang A/B sau khi cổng chất lượng và độ nhạy đã định được đáp ứng trên dữ liệu hợp lệ.

Ngay cả khi sau sửa lỗi số exposure trở về gần 50/50, vẫn cần kiểm tra tử số, cách ghép đặt lịch, cửa sổ 24 giờ và các bản ghi trùng. Xóa được cảnh báo SRM chưa hoàn tất mọi kiểm tra dữ liệu.

### 7.4. Đầu ra hoàn chỉnh: quyết định chặn A/B và điều kiện mở lại

Nhóm lập hồ sơ nghiệm thu dưới đây từ đúng dữ kiện tình huống. Các mã và quy tắc bổ sung là giả định minh họa của hồ sơ, không phải chuẩn dùng chung cho mọi sản phẩm.

| Trường quyết định | Nội dung đã điền |
| --- | --- |
| Mã và phạm vi | `booking-confirm-aa`, cấu hình `v1`; người dùng đã đăng nhập được gán lần đầu trong đợt A/A, mỗi người một nhãn |
| Thiết kế | A1/A2 cùng luồng hiện hành, tỷ lệ 50/50; trigger trước mã hiển thị; exposure sau khi thiết bị dựng xong trang |
| Mốc đóng dữ liệu | Đóng tập người đạt trigger trong khoảng tuyển đã chốt; chờ đủ 24 giờ sau trigger đầu tiên muộn nhất của tập này và đệm tiếp nhận theo độ trễ pipeline đã đo trước khi đọc chính thức |
| Chất lượng quan sát | Assignment 10.000/10.000; trigger 9.600/9.600; exposure 9.600/8.400; chi-bình phương exposure bằng 80 cho p nhỏ hơn 0,001, phát cảnh báo theo ngưỡng đã định |
| Nguyên nhân đã xác nhận | Sai tên sự kiện exposure ở một phiên bản thiết bị của A2; không suy nguyên nhân chỉ từ p nhỏ |
| Quyết định hiện tại | `BLOCK_AB`: chưa mở A/B; không dùng mức tăng biểu kiến 10% để ưu tiên luồng mới |
| Hành động và người chịu trách nhiệm | Kỹ sư sửa tên sự kiện và kiểm thử hai nhánh; người phân tích đối soát log gốc với trigger, kiểm tra cách ghép outcome; PM giữ phụ thuộc chất lượng dữ liệu trong kế hoạch ra mắt |
| Phạm vi dữ liệu được dùng lại | Chỉ dùng lại nếu có bằng chứng khôi phục đúng exposure từ log gốc cho toàn bộ phạm vi bị ảnh hưởng; nếu không, đánh dấu đợt v1 không đủ tin cậy và thu mới ở v2 |
| Điều kiện ký mở A/B | Đường ghi nhận đã đối soát đạt; không còn đổi nhóm, mất/trùng/sai nhãn chưa giải thích; kiểm tra SRM theo kế hoạch; chỉ số đủ cửa sổ và đạt độ nhạy đã chốt; người phân tích xác nhận bằng chứng và PM ký quyết định |

Quy tắc chuyển trạng thái của hồ sơ:

| Điều kiện quan sát | Trạng thái | Hành động bắt buộc |
| --- | --- | --- |
| Có lỗi dữ liệu hoặc khác trải nghiệm chưa được giải thích | `BLOCK_AB` | Khoanh vùng, giao người điều tra, chưa kết luận hiệu quả |
| Đã sửa lỗi nhưng chưa đủ dữ liệu trưởng thành hoặc độ nhạy | `WAIT_DATA` | Thu thập theo kế hoạch mới, ghi rõ phần còn thiếu; chưa mở A/B |
| Không thể khôi phục đúng dữ liệu v1 | `RERUN_AA` | Lưu dấu vết v1, dùng cấu hình v2 đã kiểm thử để chạy lại; không trộn hai đợt như chưa có lỗi |
| Mọi cổng chất lượng và độ nhạy đã định đều đạt trên dữ liệu hợp lệ | `READY_FOR_AB` | Lưu bằng chứng nghiệm thu; mở A/B theo một kế hoạch riêng |

Tiêu chí nghiệm thu dạng Given–When–Then:

1. **Given** cùng một người dùng và cùng cấu hình v2, **When** truy cập bằng các thiết bị đã được liên kết đúng danh tính, **Then** assignment giữ một nhãn; nếu có hai nhãn thì chặn nghiệm thu và điều tra khóa phân nhóm.
2. **Given** thiết bị dựng xong trang trong mỗi nhánh, **When** kiểm tra log thô và bảng xử lý, **Then** sự kiện exposure đúng tên, đúng mã thử nghiệm và được khử trùng lặp theo cùng quy tắc ở cả hai nhánh.
3. **Given** dữ liệu exposure v1 không thể khôi phục chính xác, **When** chuẩn bị báo cáo mở A/B, **Then** ghi rõ v1 không đủ tin cậy, không thay exposure bằng trigger và chỉ đánh giá cổng mở lại trên đợt dữ liệu hợp lệ.
4. **Given** A/A v2 không cảnh báo SRM nhưng khoảng ước lượng còn quá rộng, **When** PM xét cổng độ nhạy, **Then** giữ `WAIT_DATA` thay vì ký `READY_FOR_AB`.

### 7.5. Vì sao chọn thiết kế này và xử lý ngoại lệ

- **Giữ assignment và trigger làm điểm đối soát riêng:** Hai tầng trước exposure đang cân bằng giúp khoanh vùng lỗi xuất hiện sau trigger. Chúng không chứng minh mọi người có trigger đều đã nhìn thấy trang.
- **Tách quyết định chất lượng khỏi hiệu quả:** Hồ sơ chặn A/B dựa trên lỗi đã xác nhận, không chọn A1 hay A2 làm nhóm thắng. PM tránh đưa sai lệch đo lường thành luận cứ ưu tiên tính năng.
- **Gắn dữ liệu với phiên bản và cửa sổ:** V1 và v2 có dấu vết riêng; chờ đủ 24 giờ và đệm dữ liệu giúp tránh so người đã đủ cơ hội hoàn tất với người chưa đủ thời gian.
- **Yêu cầu bằng chứng khôi phục trước khi dùng lại:** Việc sửa mã chỉ sửa các sự kiện tương lai; quyết định lưu hay bỏ giai đoạn cũ phải dựa trên độ đầy đủ của log gốc và khả năng dựng lại đúng tập phân tích.

**Nhánh ngoại lệ:** Nếu log cho thấy thiết bị A2 thực sự không dựng được trang thay vì chỉ gửi sai tên sự kiện, phải xử lý như lỗi phục vụ trải nghiệm. Kỹ sư và vận hành đánh giá ảnh hưởng, dừng hoặc hoàn nguyên theo cơ chế an toàn đã định; không gắn nhãn lại trigger thành exposure để xóa SRM. Sau sửa, chạy lại đường kiểm tra trên bản mới trước khi xem xét A/B. Nếu chỉ một phân khúc bị lỗi, cần xác định và ghi rõ phạm vi bằng bằng chứng kỹ thuật, không tự loại phân khúc chỉ vì số liệu của nó bất lợi.

## 8. Đưa kết quả kiểm tra vào quyết định sản phẩm

### 8.1. Bốn trạng thái kết luận hữu ích

| Trạng thái | Ý nghĩa | Quyết định phù hợp |
| --- | --- | --- |
| Đủ điều kiện tiếp tục | Không còn lỗi chất lượng chưa giải thích; dữ liệu đủ cho tiêu chí đã định | Có thể triển khai A/B theo kế hoạch riêng |
| Chưa đủ dữ liệu | Không có lỗi rõ, nhưng mẫu nhỏ hoặc cửa sổ chỉ số chưa trưởng thành | Thu thập thêm theo kế hoạch, chưa tuyên bố hệ thống đã được xác nhận đầy đủ |
| Có bất thường cần điều tra | SRM, đổi nhóm, mất log hoặc khác biệt chưa giải thích | Chặn kết luận trên phần dữ liệu liên quan; giao người xử lý |
| Phải sửa và chạy lại | Lỗi đã xác nhận làm mất giá trị suy luận, không thể khôi phục tin cậy | Sửa lỗi, tạo phiên bản phù hợp và lấy dữ liệu mới |

Trong A/A, không dùng “nhóm thắng” làm trạng thái kết luận. Nếu phải dừng vì ảnh hưởng thực tới người dùng, ưu tiên an toàn vận hành và phương án hoàn nguyên đã định.

### 8.2. Phân công trách nhiệm

- **PM:** xác định rủi ro đối với quyết định sản phẩm, chốt điều kiện chuyển sang A/B, cập nhật phụ thuộc trong lộ trình ra mắt.
- **Kỹ sư:** xác minh phân nhóm, cờ tính năng, nội dung thực tế và đường ghi nhận sự kiện.
- **Người phân tích dữ liệu:** xác định tập mẫu, tỷ lệ kỳ vọng, cách kiểm định, độ nhạy và giới hạn suy luận.
- **Người phụ trách vận hành thử nghiệm:** theo dõi cảnh báo, lưu lịch sử cấu hình và bảo đảm có người xử lý sự cố.

Một người có thể kiêm nhiều vai trò, nhưng từng quyết định vẫn cần có chủ sở hữu rõ ràng.

### 8.3. Mẫu ghi nhận quyết định

```text
Mục đích: Kiểm tra đường triển khai trước thử nghiệm luồng đặt lịch mới.
Thiết kế: A/A, cùng trải nghiệm, phân nhóm theo người dùng, tỷ lệ 50/50.
Phạm vi: Phiên bản cấu hình, khoảng thời gian và tập đủ điều kiện đã xác định.
Kết quả phân bổ: Assignment và trigger không lệch; exposure có cảnh báo SRM.
Ảnh hưởng: Chỉ số dựa trên exposure chưa đáng tin cậy.
Nguyên nhân: Đã xác nhận sai tên sự kiện ở một phiên bản thiết bị của A2.
Quyết định: Chưa bắt đầu A/B; sửa log và chạy lại nếu không khôi phục được dữ liệu.
Điều kiện mở lại: Đối soát sự kiện đạt, không còn lỗi chưa giải thích,
                  đáp ứng tiêu chí dữ liệu và độ nhạy đã định.
Chủ sở hữu và mốc kiểm tra tiếp: Ghi theo phân công thực tế.
```

Bản ghi nên phân biệt “đã xác nhận” với “đang nghi ngờ”. Không ghi nguyên nhân chắc chắn khi nhóm mới chỉ thấy một biểu đồ lệch.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Kiểm tra thử nghiệm 90/10 bằng kỳ vọng 50/50 | Dùng tỷ lệ quen thuộc thay cho cấu hình, gây cảnh báo giả | Sai: kỳ vọng 10.000/10.000 trên 20.000 người. Đúng: dùng 18.000/2.000 và đối chiếu phiên bản, thời điểm hiệu lực |
| Đếm phiên dù gán theo người dùng | Một người có nhiều phiên, vi phạm mô hình các đơn vị độc lập và làm nặng người dùng hoạt động nhiều | Khử trùng lặp theo khóa ngẫu nhiên hóa trong tập kiểm tra; báo số phiên riêng như dữ liệu hành vi |
| Chỉ kiểm tra người mua rồi buộc họ chia 50/50 | Chọn mẫu theo kết quả có thể bị tính năng tác động, nhầm tác động thật với lỗi phân bổ | Kiểm tra assignment hoặc trigger hợp lệ trước tác động; tính tỷ lệ mua trên mẫu số đã định |
| Thấy p lớn liền kết luận hai nhóm tương đương | Bỏ qua cỡ mẫu và khoảng ước lượng, nên có thể bỏ sót sai khác quan trọng | Báo khoảng ước lượng và so với biên quan trọng đã chốt; thu thêm theo kế hoạch hoặc dùng kiểm định tương đương phù hợp |
| Mở hàng trăm lát cắt, dừng ở p nhỏ đầu tiên | Nhiều phép kiểm tra và đọc lặp làm tăng báo động giả | Chốt tập phân khúc, lịch đọc và phương pháp kiểm soát sai số; tách cảnh báo kỹ thuật cần xử lý ngay khỏi kết luận thống kê |
| Xóa người ở nhánh đông hơn hoặc đổi tỷ lệ kỳ vọng theo kết quả | Cân bằng hình thức che nguyên nhân; không khôi phục các outcome đã mất | Giữ nguyên dữ liệu gốc, điều tra tầng đầu tiên lệch; chỉ sửa pipeline có dấu vết hoặc chạy lại khi không khôi phục được |
| Sau sửa tên log, gộp toàn bộ v1/v2 và tuyên bố đã đạt | Dữ liệu lịch sử vẫn có thể thiếu và người mới có thể chưa đủ cửa sổ outcome | Đánh giá khả năng khôi phục từng phạm vi; phân biệt cấu hình, khử trùng lặp đúng và chỉ nghiệm thu dữ liệu đã trưởng thành |

## Bài thực hành

Các bài độc lập; số liệu là giả lập. Trình bày phép tính, tập quan sát và giới hạn kết luận thay vì chỉ ghi “đạt/không đạt”.

**Bài 1. Đúng tỷ lệ kỳ vọng**

Một A/A chia 80/20 theo người dùng. Sau khi khử trùng lặp có 8.100 người ở A1 và 1.900 người ở A2. Ngưỡng cảnh báo ở lần đọc duy nhất đã chốt là 0,001; với một bậc tự do, cho sẵn p tương ứng bằng 0,0124. Hãy lập bảng số quan sát/kỳ vọng, tính thống kê chi-bình phương và viết hai câu kết luận: có phát cảnh báo không, cần kiểm tra giả định nào trước khi dùng kết quả?

**Bài 2. Chọn đúng đơn vị**

Một thử nghiệm chia 50/50 theo người dùng có 5.000 người mỗi nhóm. Nhóm A1 tạo 20.000 phiên, A2 tạo 24.000 phiên. Có thể dùng số phiên để khẳng định hệ thống gán người dùng có SRM không? Viết kết luận tối đa ba câu và liệt kê ba bằng chứng cần kiểm tra tiếp, có phân biệt đếm đơn vị phân nhóm với đo hành vi.

**Bài 3. Không nhầm kết quả với chọn mẫu**

Trong A/B, mỗi nhóm có 10.000 người được gán hợp lệ. Có 400 người A mua hàng và 500 người B mua hàng trong cùng cửa sổ đã trưởng thành. Một đồng nghiệp yêu cầu số người mua phải chia 50/50 rồi kết luận có SRM. Hãy viết đoạn phản hồi 3–4 câu, tính hai tỷ lệ mua và chênh lệch điểm phần trăm; chỉ rõ phép phân tích nào còn cần trước khi tuyên bố B tốt hơn.

**Bài 4. Đọc kết quả A/A**

A/A không có cảnh báo SRM ở lần đọc đã chốt. Chênh lệch một chỉ số có p bằng 0,32; khoảng tin cậy 95% từ −0,8 đến +1,1 điểm phần trăm trong khi biên sai khác quan trọng đã chốt là ±0,3 điểm phần trăm. Có nên ghi “hệ thống đã được chứng minh không có thiên lệch” không? Nộp một câu kết luận thay thế và quyết định tiếp theo; không tự nới biên.

**Bài 5. Thiết kế quyết định khi dữ liệu lỗi**

Một A/A khác gán 6.000/6.000 tài khoản; trigger trước tác động có 5.700/5.700; exposure 5.700/4.800. Đã xác nhận bộ lọc ở pipeline làm rơi log A2. Log thô đủ để khôi phục exposure, nhưng cohort cuối mới được theo dõi 12 giờ sau trigger đầu tiên trong khi chỉ số cần 24 giờ; độ trễ tiếp nhận tối đa trong kế hoạch là 2 giờ sau khi kết thúc cửa sổ. Ngưỡng SRM là 0,001 tại lần đọc đã chốt, chưa có kết quả đối soát sau sửa. Nộp bảng gồm: quyết định hiện tại, ba hành động theo thứ tự, điều kiện thời gian sớm nhất và các cổng mở lại A/B. Không yêu cầu tính p.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Tổng mẫu là 10.000; kỳ vọng được tính từ tỷ lệ 80/20:

| Nhóm | Quan sát | Kỳ vọng |
| --- | ---: | ---: |
| A1 | 8.100 | 8.000 |
| A2 | 1.900 | 2.000 |

```text
χ² = 100² / 8.000 + (−100)² / 2.000
   = 1,25 + 5
   = 6,25
```

Với một bậc tự do, p xấp xỉ 0,0124. Cần đối chiếu ngưỡng và kế hoạch theo dõi đã định, đồng thời kiểm tra giả định về đơn vị, tập mẫu và lịch sử cấu hình. Ở ngưỡng `0,001` của ví dụ trước thì chưa phát cảnh báo; nếu dùng ngưỡng khác theo kế hoạch, quyết định có thể khác. Không được đổi ngưỡng sau khi xem kết quả để có kết luận mong muốn.

**Bài 2:** Không thể dùng số phiên để kết luận hệ thống gán người dùng có SRM. Đơn vị ngẫu nhiên hóa là người dùng, số người hiện cân bằng; số phiên là kết quả lặp trong cùng người dùng chứ không phải các đơn vị phân nhóm độc lập.

- Đối chiếu nhật ký cấu hình và kiểm thử hai nhánh để xác nhận trải nghiệm thật sự giống nhau.
- Đối soát mã phiên, sự kiện thô và quy tắc khử trùng lặp để loại khả năng A2 ghi trùng phiên.
- Xem phân bố phiên theo từng người và cách ước lượng sai số ở cấp người dùng để phân biệt dao động hành vi với chênh lệch có hệ thống.

**Bài 3:** Người mua là tập được chọn theo kết quả sau phân nhóm; sản phẩm có thể tác động xác suất mua. Không kiểm tra tỷ lệ phân bổ bằng cách buộc tập này chia 50/50. Tỷ lệ mua của A là `400/10.000 = 4%`, B là `500/10.000 = 5%`, chênh `+1 điểm phần trăm`. Cần giữ tập phân tích phù hợp, kiểm tra chất lượng assignment và dữ liệu, rồi ước lượng khoảng tin cậy hoặc kiểm định hiệu quả theo kế hoạch trước khi tuyên bố B tốt hơn; chênh số đếm riêng lẻ chưa phải kết luận thống kê.

**Bài 4:** Không. Có thể ghi: “Kiểm tra phân bổ chưa có cảnh báo SRM, nhưng khoảng −0,8 đến +1,1 điểm phần trăm còn cho phép sai khác vượt biên ±0,3 nên chưa đạt cổng độ nhạy.” Giữ trạng thái chờ dữ liệu và thu thập theo kế hoạch phù hợp; nếu cần sửa kế hoạch, ghi rõ phiên bản và bảo toàn kiểm soát sai số. Chưa phát hiện khác biệt không đồng nghĩa đã loại trừ sai khác quan trọng; không đổi biên để hợp thức hóa kết quả.

**Bài 5:**

| Thành phần | Đáp án gợi ý và lý do |
| --- | --- |
| Quyết định hiện tại | Chặn mở A/B vì lỗi pipeline đã xác nhận và dữ liệu chỉ số chưa trưởng thành; chưa thể suy đã đạt chỉ từ việc có log thô |
| Hành động 1 | Kỹ sư sửa bộ lọc, kiểm thử hai nhánh và lưu phiên bản truy vấn/pipeline; tránh tiếp tục tạo dữ liệu phân tích thiếu |
| Hành động 2 | Người phân tích khôi phục exposure từ log gốc, đối soát theo tài khoản, thời điểm, nhãn, số trùng và các tầng; chứng minh khôi phục đúng thay vì gán exposure bằng trigger |
| Hành động 3 | Chờ cohort trưởng thành, tính lại SRM và chỉ số trên dữ liệu hợp lệ theo kế hoạch, ghi kết quả vào hồ sơ nghiệm thu |
| Thời gian sớm nhất | Với cohort cuối đã theo dõi 12 giờ, cần thêm ít nhất 14 giờ: 12 giờ còn lại của cửa sổ 24 giờ và đệm 2 giờ; đây chỉ là điều kiện thời gian, không bảo đảm đã đủ mẫu hay sửa xong |
| Cổng mở lại | Khôi phục và đối soát đạt; không còn lỗi chưa giải thích; kiểm tra SRM theo ngưỡng/lịch đã định; tử số, mẫu số và cửa sổ đúng; độ nhạy đạt, người phân tích xác nhận và PM ký quyết định |

Nếu đối soát cho thấy log thô không thực sự đủ, phải đổi sang sửa và chạy lại chứ không cố dùng dữ liệu không thể khôi phục; đó là thay đổi kết luận dựa trên bằng chứng mới, không phải đổi tiêu chí để đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao A/A nên đi qua đường cờ tính năng và xử lý sự kiện giống A/B thật thay vì dùng một đường log rút gọn?
2. SRM có thể phát hiện lỗi tính doanh thu nhân đôi ở cả hai nhánh không? Vì sao?
3. Giá trị p của SRM có phải xác suất hệ thống bị lỗi không? Nó đang mô tả điều gì?
4. Khi đang chạy thử nghiệm mà đổi tỷ lệ tuyển mới từ 50/50 sang 90/10, vì sao phải lưu lịch sử cấu hình và thời điểm gán?
5. Tổng thể cân bằng nhưng một nền tảng lệch có thể có những cách giải thích nào? Vì sao không nên kết luận ngay bằng một lát cắt?
6. Khác nhau giữa “ngừng kết luận trên dữ liệu nghi lỗi” và “dừng phục vụ tính năng” là gì? Khi nào cần hành động vận hành ngay?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đường rút gọn chỉ kiểm chứng chính nó, có thể bỏ qua lỗi cờ tính năng, nhãn sự kiện hoặc phép ghép sẽ xuất hiện trong A/B. Dùng đường gần thực tế giúp bằng chứng A/A phù hợp với hệ thống sắp dùng, dù vẫn cần kiểm thử riêng tính năng mới.
2. Không nhất thiết. SRM kiểm tra số đơn vị theo tỷ lệ phân bổ, còn doanh thu có thể bị nhân đôi mà số người vẫn cân bằng. Cần đối soát giá trị sự kiện và định nghĩa chỉ số riêng.
3. Không. Nó là xác suất có thống kê lệch ít nhất như quan sát nếu mô hình phân bổ và các giả định đúng; không phải xác suất có lỗi sau khi xem dữ liệu. Vì vậy p nhỏ tạo tín hiệu điều tra, chưa xác nhận một nguyên nhân cụ thể.
4. Mỗi người có kỳ vọng theo chính sách tại lần gán của họ; dùng 50/50 hoặc 90/10 cho toàn bộ mẫu có thể sai. Cần phân tích giai đoạn đồng nhất hoặc tổng hợp kỳ vọng đúng thiết kế, không đếm lặp người giữ nguyên nhóm như đơn vị mới độc lập.
5. Có thể có lỗi riêng ở nền tảng đó, hai lệch ngược chiều triệt tiêu khi gộp, hoặc dao động do kiểm tra nhiều lát cắt. Cần đối chiếu cấu hình, cỡ mẫu, log và phạm vi kiểm tra đã chốt thay vì xem p nhỏ đơn lẻ là nguyên nhân đã được chứng minh.
6. Ngừng kết luận là chặn sử dụng bằng chứng chưa đáng tin, còn dừng phục vụ thay đổi trạng thái vận hành với người dùng. Nếu có bằng chứng tính năng gây lỗi tải, gián đoạn hoặc ảnh hưởng thực, cần xử lý/dừng/hoàn nguyên theo cơ chế an toàn ngay, không chờ lịch đọc thống kê; lỗi báo cáo đơn thuần vẫn phải chặn kết luận dù chưa cần dừng trải nghiệm.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ A1/A2 cùng trải nghiệm, xác nhận bằng kiểm thử cả cấu hình nghiệp vụ lẫn đường phân phối thực tế.
- [ ] Chốt khóa ngẫu nhiên hóa, chính sách danh tính và kiểm tra mỗi đơn vị chỉ có một nhãn trong phiên bản thử nghiệm.
- [ ] Lưu tỷ lệ phân bổ và thời điểm hiệu lực; bảng kỳ vọng khớp tỷ lệ tại lúc gán, không lấy tỷ lệ quan sát thay thế.
- [ ] Định nghĩa assignment, trigger, exposure, outcome và chỉ dùng tập SRM bảo toàn tính so sánh theo thiết kế.
- [ ] Đếm đơn vị duy nhất và đối soát số lượng qua từng tầng, có kiểm tra mất log, trùng, sai nhãn và mất hàng khi ghép.
- [ ] Chốt ngưỡng SRM, lịch đọc, phân khúc giám sát và phương pháp kiểm tra phù hợp số kỳ vọng trước khi xem kết quả.
- [ ] Xác nhận dữ liệu đã đủ cửa sổ outcome và đệm tiếp nhận ở cả hai nhánh; không đọc cohort cuối quá sớm.
- [ ] Báo khoảng ước lượng và đối chiếu độ nhạy/biên quan trọng đã định; không kết luận tương đương chỉ vì p lớn.
- [ ] Với mọi bất thường, lưu giả thuyết, bằng chứng, phạm vi ảnh hưởng và chủ sở hữu; phân biệt nguyên nhân nghi ngờ với đã xác nhận.
- [ ] Dữ liệu sửa lại có dấu vết phiên bản và bằng chứng khôi phục; nếu không khôi phục được thì có kế hoạch chạy lại, không xóa người để cân bằng.
- [ ] Hồ sơ có trạng thái tiếp tục/chờ/điều tra/chạy lại, người ký và điều kiện mở A/B kiểm chứng được; quyền truy cập log chỉ cấp cho người cần xử lý.

## 9. Những điểm cần mang vào thử nghiệm tiếp theo

- A/A tạo điều kiện kiểm tra hệ thống khi không có thay đổi trải nghiệm có chủ đích; nó không đo giá trị của tính năng mới.
- SRM so số đơn vị quan sát với tỷ lệ kỳ vọng của đúng thiết kế, trên đúng tập và đúng đơn vị phân nhóm.
- Kiểm tra từ assignment đến exposure rồi đến bảng chỉ số giúp khoanh vùng tầng dữ liệu bắt đầu sai lệch.
- Không có SRM chưa bảo đảm mọi phép đo đúng; có p lớn trong A/A chưa chứng minh tương đương.
- Không sửa tỷ lệ, xóa người dùng hay chọn lại phân khúc chỉ để làm cảnh báo biến mất.
- Trước khi ưu tiên tính năng hoặc mở rộng ra mắt, PM cần biết dữ liệu đã vượt qua cổng chất lượng nào, còn giới hạn gì và ai chịu trách nhiệm giải quyết.

## Tài liệu tham khảo

1. [Microsoft Research — Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/)
   - Tra cứu vai trò của SRM với độ tin cậy thử nghiệm, các nhóm nguyên nhân và cách tổ chức chẩn đoán trước khi diễn giải tác động sản phẩm.
2. [Cambridge University Press — The A/A Test, trong Trustworthy Online Controlled Experiments](https://www.cambridge.org/core/books/abs/trustworthy-online-controlled-experiments/aa-test/D0779D2FB153D36DD4C624BA207E41C2)
   - Tra cứu mục đích và giới hạn của A/A khi kiểm chứng nền tảng phân bổ, đo lường và phân tích thử nghiệm trực tuyến.
3. [NIST/SEMATECH — e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/)
   - Tra mục Exploratory Data Analysis, “Chi-Square Goodness-of-Fit Test” để đối chiếu thống kê độ phù hợp, số kỳ vọng và điều kiện dùng xấp xỉ chi-bình phương trong kiểm tra tỷ lệ.
