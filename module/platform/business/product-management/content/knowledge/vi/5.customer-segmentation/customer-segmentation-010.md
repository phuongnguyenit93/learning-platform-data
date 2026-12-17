# Cập nhật phân khúc khi dữ liệu sử dụng và thị trường thay đổi

> **Trọng tâm bài học:** Dùng dữ liệu sử dụng và tín hiệu thị trường để quyết định khi nào nên giữ, điều chỉnh hoặc thay mô hình phân khúc khách hàng. **Nguyên tắc cốt lõi:** Chỉ cập nhật sau khi kiểm tra chất lượng đo lường và chứng minh khác biệt nhu cầu có thể dẫn đến hành động; mọi thay đổi phải có phiên bản, phạm vi sử dụng và đường quay lui.

## Mục tiêu học tập

- Phân biệt khách hàng chuyển nhóm theo quy tắc cũ với việc phải thay định nghĩa phân khúc.
- Tính tỷ trọng, tỷ lệ kết quả trong từng nhóm và tỷ lệ chuẩn hóa để tách tác động cơ cấu khỏi thay đổi kết quả.
- Kiểm tra các giải thích cạnh tranh từ dữ liệu thiếu, tuổi cohort, chiến dịch và cách ghi nhận sự kiện.
- Thiết kế bản quyết định cập nhật phân khúc có quy tắc gán nhãn, nhánh ngoại lệ và kế hoạch kiểm chứng.
- Lập điều kiện nghiệm thu, lưu phiên bản và theo dõi sau triển khai mà không làm mất khả năng diễn giải lịch sử.

Phân khúc khách hàng là một mô hình giúp đội sản phẩm ra quyết định, không phải một tập nhãn bất biến. Khi cách sử dụng, công việc cần hoàn thành hoặc điều kiện mua hàng thay đổi, mô hình cũ có thể không còn giải thích được vì sao khách hàng nhận giá trị khác nhau. Ngược lại, một vài biến động trên bảng số liệu chưa đủ để kết luận rằng phải chia lại thị trường.

Trong quản lý sản phẩm, cập nhật phân khúc có ý nghĩa khi giúp xác định vấn đề người dùng chính xác hơn, kiểm chứng giả thuyết tốt hơn và thay đổi được quyết định về định vị, ưu tiên tính năng, lộ trình hoặc ra mắt. Bài học này hướng dẫn cách đi từ tín hiệu thay đổi đến một phiên bản phân khúc có bằng chứng, có quy tắc sử dụng và có cách theo dõi sau khi áp dụng.

## 1. Phân khúc là giả thuyết cần được duy trì

Một phân khúc hữu ích thường gắn kết ba yếu tố:

- **Bối cảnh và nhu cầu:** Khách hàng đang cố hoàn thành công việc gì, trong điều kiện nào, với trở ngại nào?
- **Khác biệt có thể quan sát:** Có thể nhận biết nhóm bằng thuộc tính hoặc hành vi đủ tin cậy hay không?
- **Khác biệt trong quyết định:** Nhóm này có cần giá trị, trải nghiệm, thông điệp hoặc cách phục vụ khác không?

Ví dụ, với một sản phẩm quản lý lịch làm việc, nhãn “khách hàng doanh nghiệp” thường quá rộng. Hai nhóm “chủ cơ sở tự xếp lịch cho một địa điểm” và “người điều phối nhiều địa điểm cần phân quyền” có thể gặp vấn đề khác nhau dù đều trả tiền bằng tài khoản doanh nghiệp.

Mỗi lần cập nhật, hãy quay lại giả thuyết ban đầu:

> Chúng tôi cho rằng nhóm này có chung một vấn đề đủ quan trọng, có thể nhận diện được và sẽ hưởng lợi từ một cách phục vụ khác biệt.

Nếu chỉ thay tên nhóm mà không thay đổi được một quyết định, lợi ích của việc cập nhật có thể không bù nổi chi phí vận hành.

### Phân biệt thay đổi khách hàng với thay đổi mô hình

| Hiện tượng | Ý nghĩa | Xử lý ban đầu |
|---|---|---|
| Một tài khoản từ một địa điểm mở thêm chi nhánh | Đặc điểm của khách hàng đã thay đổi | Kiểm tra quy tắc chuyển nhóm của mô hình hiện tại |
| Tỷ trọng khách hàng nhiều địa điểm tăng | Cơ cấu khách hàng thay đổi | Đọc lại chỉ số theo nhóm trước khi sửa định nghĩa |
| Khách hàng nhiều địa điểm có một nhu cầu mới, bền vững | Giả thuyết nhu cầu có thể đã thay đổi | Nghiên cứu bổ sung và xem xét tách nhóm |
| Một sự kiện sử dụng bị ghi nhận thiếu | Dữ liệu quan sát sai | Sửa đo lường, chưa cập nhật phân khúc |
| Một nhóm được đổi nhãn do thay ngưỡng phân loại | Mô hình thay đổi, chưa chắc khách hàng thay đổi | Giữ phiên bản để giải thích số liệu trước và sau |

Khách hàng chuyển nhóm theo quy tắc đã có không nhất thiết đòi hỏi thiết kế lại hệ thống phân khúc. Đây là hai việc khác nhau: **cập nhật trạng thái của khách hàng** và **cập nhật định nghĩa phân khúc**.

## 2. Nhận diện tín hiệu đáng điều tra

Không có một ngưỡng chung phù hợp cho mọi sản phẩm. Tín hiệu phải được đặt trong chu kỳ sử dụng, quy mô mẫu, mùa vụ và chi phí ra quyết định của sản phẩm đó.

### 2.1. Tín hiệu từ dữ liệu sử dụng

Những thay đổi sau có thể cho thấy mô hình cũ đang mất khả năng giải thích:

- Tỷ trọng một nhóm tăng hoặc giảm qua nhiều kỳ quan sát.
- Tỷ lệ kích hoạt, giữ chân hoặc hoàn thành công việc chính khác nhau rõ hơn trước giữa các nhóm.
- Trong cùng một phân khúc, hành trình sử dụng tách thành những kiểu rất khác nhau.
- Một luồng công việc mới xuất hiện đều đặn, không chỉ trong một chiến dịch ngắn hạn.
- Nhiều khách hàng rơi vào nhóm “khác” hoặc “chưa phân loại”.
- Khách hàng chuyển nhóm liên tục, dù hoàn cảnh của họ không đổi.
- Nhóm có mức sử dụng cao nhưng vẫn phát sinh nhiều yêu cầu hỗ trợ, cho thấy dùng nhiều không đồng nghĩa với nhận nhiều giá trị.

Phải đọc cả **quy mô** và **kết quả**. Một nhóm lớn chưa chắc là cơ hội tốt nếu nhu cầu không phù hợp với năng lực sản phẩm. Một nhóm nhỏ vẫn có thể quan trọng nếu đang chịu một vấn đề lớn và phù hợp với chiến lược dài hạn.

### 2.2. Tín hiệu từ thị trường

Các thay đổi bên ngoài có thể làm chuyển động nhu cầu trước khi biểu hiện rõ trong hành vi hiện tại:

- Một giải pháp thay thế làm thay đổi kỳ vọng về tốc độ, giá trị hoặc cách mua.
- Quy trình làm việc của khách hàng chuyển từ cá nhân sang phối hợp nhóm, hoặc từ trực tiếp sang từ xa.
- Ngân sách, người phê duyệt hoặc tiêu chí đánh giá thay đổi.
- Khách hàng chuyển ngành, mở rộng quy mô, thu hẹp hoạt động hoặc phục vụ nhóm người dùng mới.
- Một thay đổi về quy định hoặc điều kiện phân phối làm một nhu cầu trở nên quan trọng hơn.

Một tin tức thị trường chỉ là đầu vào cho giả thuyết. Nó chưa chứng minh rằng khách hàng mục tiêu đã thay đổi. Cần xác minh bằng dữ liệu gần nguồn: quan sát công việc, phỏng vấn người liên quan, lý do thắng/thua giao dịch và thử nghiệm phù hợp. Nếu quyết định phụ thuộc vào một quy định cụ thể, phải kiểm tra nguồn chính thức và phạm vi áp dụng thay vì suy từ một bản tin.

### 2.3. Lập nhật ký tín hiệu thay vì sửa nhãn ngay

Một bản ghi ngắn giúp đội phân biệt bằng chứng với suy đoán:

| Trường | Nội dung cần ghi |
|---|---|
| Tín hiệu | Chỉ số hoặc quan sát nào thay đổi? |
| Phạm vi | Tài khoản, người dùng, khu vực, kênh hoặc nhóm nào? |
| Thời gian | Cửa sổ quan sát, độ trưởng thành của cohort, yếu tố mùa vụ |
| Nguồn | Sự kiện sản phẩm, phỏng vấn, hỗ trợ, bán hàng hoặc nghiên cứu thị trường |
| Giả thuyết | Nhu cầu nào có thể đã đổi? |
| Giải thích cạnh tranh | Đo lường, chiến dịch, thay đổi sản phẩm hoặc cơ cấu khách hàng có giải thích được không? |
| Quyết định liên quan | Nếu tín hiệu là thật, đội sẽ làm gì khác? |

Nếu không xác định được quyết định liên quan, chưa nên mở một dự án chia lại phân khúc lớn.

## 3. Chuẩn bị dữ liệu để không nhầm tín hiệu với nhiễu

### 3.1. Chốt đơn vị phân tích

Trong sản phẩm cho tổ chức, người mua, người quản trị và người dùng cuối có thể là ba người khác nhau. Một tài khoản có 100 thành viên không nên vô tình được tính như 100 khách hàng khi mục tiêu là phân tích nhu cầu mua ở cấp tổ chức.

Trước khi so sánh, ghi rõ:

1. Đơn vị phân khúc là cá nhân, tài khoản, tổ chức hay một tình huống sử dụng.
2. Đơn vị đo kết quả là đơn vị nào.
3. Một đơn vị được phép thuộc một hay nhiều phân khúc.
4. Thời điểm gán nhãn và nguồn dữ liệu dùng để gán nhãn.

Nếu các nhóm loại trừ lẫn nhau, tổng số đơn vị của các nhóm phải bằng tổng số đơn vị đủ điều kiện. Nếu một khách hàng có thể thuộc nhiều nhóm nhu cầu, không cộng các nhóm đó như một phép chia thị trường không chồng lấn.

### 3.2. Giữ định nghĩa đo lường nhất quán

“Hoạt động”, “kích hoạt” và “giữ chân” đều cần định nghĩa vận hành. Ví dụ:

> Tỷ lệ kích hoạt 14 ngày = số tài khoản mới hoàn thành công việc cốt lõi trong 14 ngày đầu / số tài khoản mới đủ điều kiện đã có trọn 14 ngày để quan sát.

Không đưa tài khoản mới tạo hôm qua vào mẫu số rồi kết luận rằng nhóm đó kích hoạt kém. Khi so sánh các cohort, hãy giữ cùng độ tuổi quan sát, cùng tiêu chuẩn đủ điều kiện và cùng định nghĩa sự kiện.

Các câu hỏi kiểm tra dữ liệu tối thiểu:

- Có thay đổi tên, nội dung hoặc cách gửi sự kiện không?
- Có người dùng thử nội bộ, bot, tài khoản trùng hoặc tài khoản được tạo hàng loạt không?
- Có thay đổi kênh thu hút, thị trường mở bán, giá, ưu đãi hoặc luồng bắt đầu sử dụng không?
- Tỷ lệ thiếu thuộc tính phân loại có tăng không?
- Dữ liệu chỉ bao phủ người còn ở lại hay có cả người đã rời đi?
- Cửa sổ quan sát có tương đương về ngày trong tuần, mùa vụ và mức độ trưởng thành không?

Đừng tự động gán trường bị thiếu thành “không có nhu cầu”. Một khách hàng chưa khai báo số địa điểm khác với một khách hàng xác nhận chỉ có một địa điểm.

### 3.3. Tránh nhãn được hình thành từ chính kết quả cần dự đoán

Nếu mục tiêu là nhận diện khách hàng có nguy cơ không kích hoạt, không được dùng hành vi xảy ra sau ngày thứ 14 để gán phân khúc tại ngày đăng ký rồi tuyên bố mô hình dự báo tốt.

Tương tự, định nghĩa nhóm “khách hàng trung thành” bằng việc họ đã giữ chân 90 ngày rồi dùng tỷ lệ giữ chân 90 ngày để chứng minh nhóm này có giá trị sẽ tạo lập luận vòng tròn. Hãy phân biệt:

- **Phân khúc mô tả sau sự kiện:** Hữu ích để hiểu hành vi đã xảy ra.
- **Phân khúc có thể hành động trước sự kiện:** Phải dùng những thuộc tính hoặc tín hiệu thực sự có sẵn tại thời điểm ra quyết định.

### 3.4. Dùng dữ liệu tối thiểu cần thiết

Không thu thêm dữ liệu nhạy cảm chỉ vì có thể làm phân khúc chi tiết hơn. Ưu tiên bối cảnh công việc và nhu cầu có liên hệ trực tiếp đến quyết định sản phẩm. Giới hạn quyền truy cập, thời gian lưu và cách xuất dữ liệu theo chính sách đang áp dụng. Trong báo cáo, nhóm quá nhỏ cần được gộp hoặc ẩn phù hợp để giảm nguy cơ nhận diện cá nhân.

## 4. Đo thay đổi bằng nhiều góc nhìn

### 4.1. Thay đổi cơ cấu

Với các nhóm loại trừ lẫn nhau:

```text
Tỷ trọng phân khúc S ở kỳ t
  = Số đơn vị đủ điều kiện thuộc S ở kỳ t
    / Tổng số đơn vị đủ điều kiện ở kỳ t

Chênh lệch tỷ trọng
  = Tỷ trọng kỳ mới - Tỷ trọng kỳ gốc
```

Nếu một nhóm tăng từ 30% lên 45%, đó là tăng **15 điểm phần trăm**, không phải tăng 15%. Mức tăng tương đối của tỷ trọng là 50%. Luôn nêu rõ đang dùng cách diễn đạt nào.

Tỷ trọng tăng có thể vì nhóm đó tăng, nhóm khác giảm hoặc tiêu chuẩn đủ điều kiện thay đổi. Vì vậy, hãy trình bày cả số lượng tuyệt đối và mẫu số.

### 4.2. Thay đổi kết quả trong từng nhóm

So sánh ít nhất một kết quả gắn với giá trị người dùng, chẳng hạn hoàn thành công việc chính, thời gian đến giá trị đầu tiên hoặc giữ chân theo chu kỳ sử dụng. Kết hợp chỉ số kinh doanh liên quan nếu cần, nhưng không dùng doanh thu như bằng chứng duy nhất rằng nhu cầu của nhóm đã được đáp ứng.

Một ma trận đơn giản thường đủ để bắt đầu:

| Cơ cấu nhóm | Kết quả trong nhóm | Câu hỏi nên điều tra |
|---|---|---|
| Ổn định | Ổn định | Mô hình còn đủ hữu ích không? |
| Thay đổi | Ổn định | Kênh, thị trường hoặc chiến lược thu hút có đổi không? |
| Ổn định | Thay đổi | Sản phẩm, đối thủ, kỳ vọng hoặc nhu cầu có đổi không? |
| Thay đổi | Thay đổi | Có cần điều chỉnh cả lựa chọn khách hàng và cách phục vụ không? |

Đây là hướng điều tra, không phải một bảng kết luận nguyên nhân.

### 4.3. Mức phân tán bên trong nhóm

Một phân khúc có kết quả trung bình tốt vẫn có thể chứa hai nhóm nhu cầu đối lập. Hãy xem thêm phân phối, các bước trong hành trình và khác biệt giữa các kiểu bối cảnh. Ví dụ, thời gian đến giá trị trung bình của nhóm là ba ngày nhưng phần lớn tài khoản hoặc hoàn thành trong ngày đầu, hoặc không hoàn thành suốt hai tuần.

Khi phát hiện một cách tách có vẻ hợp lý, đừng chỉ chọn biến tạo chênh lệch chỉ số lớn nhất. Cần hỏi biến đó có giải thích một khác biệt nhu cầu bền vững và dẫn đến hành động khác nhau hay không. Khám phá nhiều cách chia cùng lúc cũng có thể tạo chênh lệch ngẫu nhiên; nên xác nhận trên cohort hoặc thời kỳ khác trước khi coi đó là quy tắc chính thức.

### 4.4. Độ chắc chắn của bằng chứng

Không có quy tắc “đủ 30 người là xong” áp dụng cho mọi quyết định. Mức dữ liệu cần có phụ thuộc vào độ biến động, mức chênh lệch cần phát hiện và hậu quả nếu quyết định sai.

Khi mẫu nhỏ, hãy công bố số đếm, khoảng quan sát và mức bất định. Một nhóm có 3/5 tài khoản kích hoạt chưa đủ cơ sở để xếp cao hơn nhóm có 55/100 chỉ vì 60% lớn hơn 55%. Có thể dùng khoảng tin cậy hoặc hỗ trợ thống kê phù hợp khi ra quyết định lớn, nhưng vẫn phải kiểm tra định nghĩa và tính đại diện của mẫu.

## 5. Quy trình cập nhật có kiểm soát

Sơ đồ dưới đây đặt kiểm tra dữ liệu trước thay đổi định nghĩa. Nhánh không đủ bằng chứng giữ mô hình đang vận hành, nhưng vẫn lưu giả thuyết để điều tra tiếp.

```mermaid
flowchart TD
    A["Ghi nhận tín hiệu và quyết định liên quan"] --> B["Chốt phiên bản gốc, đơn vị và tuổi cohort"]
    B --> C{"Dữ liệu đủ và đo lường nhất quán?"}
    C -->|Không| D["Sửa đo lường hoặc đợi đủ cửa sổ quan sát"]
    D --> B
    C -->|Có| E["Tách thay đổi cơ cấu khỏi kết quả trong nhóm"]
    E --> F["Nghiên cứu nhu cầu và giả thuyết cạnh tranh"]
    F --> G{"Khác biệt có thể nhận diện và hành động?"}
    G -->|Chưa| H["Giữ mô hình và ghi kế hoạch nghiên cứu tiếp"]
    G -->|Có| I["Chọn thay đổi nhỏ nhất và thử can thiệp"]
    I --> J{"Đạt tiêu chí định trước và chỉ số bảo vệ?"}
    J -->|Chưa| H
    J -->|Có| K["Ban hành phiên bản, theo dõi và giữ đường lui"]
    K --> A
```

### Bước 1: Gắn việc rà soát với một quyết định cụ thể

Ví dụ: “Có nên dành năng lực của quý tới cho luồng phân quyền nhiều địa điểm thay vì tiếp tục tối ưu luồng thiết lập cá nhân?” Câu hỏi này rõ hơn “Hãy làm phân khúc mới”.

Nêu trước điều gì sẽ thay đổi nếu giả thuyết được xác nhận, và điều gì sẽ không thay đổi. Đừng để mỗi tín hiệu nhỏ trở thành lý do mở rộng phạm vi sản phẩm.

### Bước 2: Chốt phiên bản gốc và đường cơ sở

Lưu định nghĩa nhóm, quy tắc gán, đơn vị phân tích, kỳ dữ liệu và các chỉ số gốc. Đây là mốc để hiểu thay đổi về sau. Nếu không có mốc, đội khó biết sự cải thiện đến từ sản phẩm hay từ việc đổi nhãn.

### Bước 3: Kiểm tra các giải thích cạnh tranh

Trước khi quy cho nhu cầu thay đổi, xem liệu chênh lệch có được giải thích bởi:

- Lỗi đo lường hoặc thiếu dữ liệu.
- Một chiến dịch làm tăng một loại khách hàng nhất định.
- Chênh lệch tuổi tài khoản hoặc cơ hội tiếp xúc tính năng.
- Mùa vụ, thay đổi giá hoặc một lần ra mắt.
- Nhóm đã rời bỏ không còn xuất hiện trong dữ liệu sử dụng.

Nếu đã có thay đổi lớn trong sản phẩm cùng kỳ, việc so sánh trước và sau không tự chứng minh quan hệ nhân quả.

### Bước 4: Nghiên cứu nguyên nhân với mẫu có chủ đích

Chọn khách hàng đại diện cho các tình huống đối lập: thành công và thất bại, mới và lâu năm, còn dùng và đã rời đi. Trong sản phẩm cho tổ chức, cần phân biệt góc nhìn của người mua với người thực hiện công việc.

Một số câu hỏi hữu ích:

- “Lần gần nhất anh/chị thực hiện công việc này là khi nào? Hãy kể lại các bước.”
- “Điều gì thay đổi khiến cách cũ không còn đủ dùng?”
- “Ai khác tham gia hoặc cần phê duyệt?”
- “Nếu không dùng sản phẩm này, anh/chị xử lý bằng cách nào?”
- “Kết quả nào khiến anh/chị coi công việc đã hoàn tất?”

Không mở đầu bằng “Anh/chị có muốn tính năng X không?” rồi coi câu trả lời đồng ý là bằng chứng về một phân khúc mới. Phỏng vấn giúp giải thích cơ chế và phát hiện giả thuyết, không tự ước lượng chính xác tỷ lệ nhu cầu trong toàn thị trường.

### Bước 5: Chọn mức thay đổi nhỏ nhất đủ giải quyết vấn đề

| Lựa chọn | Khi nào phù hợp | Điều cần chứng minh |
|---|---|---|
| Giữ nguyên | Mô hình vẫn giải thích và hỗ trợ quyết định tốt | Tín hiệu không bền vững hoặc không làm đổi hành động |
| Điều chỉnh quy tắc | Ranh giới cũ gây phân loại sai nhưng bản chất nhu cầu vẫn còn | Quy tắc mới nhận diện nhóm tốt hơn tại thời điểm sử dụng |
| Tách nhóm | Một nhóm đang chứa nhiều nhu cầu cần cách phục vụ khác nhau | Khác biệt có ý nghĩa, đủ ổn định và có thể hành động |
| Gộp nhóm | Hai nhóm thực chất được phục vụ giống nhau | Gộp không che mất khác biệt quan trọng |
| Thêm nhóm khám phá | Có nhu cầu mới đáng nghiên cứu nhưng bằng chứng còn mỏng | Nêu rõ giả thuyết, giới hạn sử dụng và kế hoạch xác nhận |
| Ngừng dùng một nhóm | Nhóm không còn hữu ích cho quyết định hiện tại | Giữ được diễn giải lịch sử và xác định nơi chuyển tiếp |

Không cần tạo nhãn chính thức cho mọi khác biệt. Một thuộc tính phụ, bộ lọc phân tích hoặc tình huống sử dụng có thể đủ. Tăng số nhóm làm tăng chi phí đo lường, nghiên cứu, cá nhân hóa và phối hợp giữa các đội.

### Bước 6: Kiểm chứng giá trị hành động

Một phân khúc đề xuất chỉ thực sự hữu ích nếu giúp chọn can thiệp tốt hơn. Tùy rủi ro, có thể thử bằng nguyên mẫu, khảo sát được thiết kế phù hợp, thử nghiệm dịch vụ thủ công hoặc thử nghiệm sản phẩm có kiểm soát.

Viết giả thuyết theo cấu trúc:

> Với nhóm [định nghĩa], trở ngại [vấn đề] làm giảm [kết quả]. Can thiệp [thay đổi] sẽ cải thiện [chỉ số chính] mà không làm xấu đi [chỉ số bảo vệ].

Nếu có thể ngẫu nhiên hóa, nên đánh giá can thiệp trong từng nhóm, thay vì so khách hàng tự chọn nhận can thiệp với khách hàng không nhận. Với sản phẩm cộng tác, cân nhắc phân bổ theo tài khoản để hạn chế việc thành viên trong cùng một tổ chức chịu hai trải nghiệm ảnh hưởng lẫn nhau.

Một can thiệp thất bại không tự bác bỏ phân khúc: nguyên nhân có thể là giải pháp sai hoặc triển khai kém. Ngược lại, một can thiệp thành công cho tất cả các nhóm không chứng minh rằng cần giữ cách chia mới.

### Bước 7: Ban hành, theo dõi và có đường lui

Ghi rõ người sở hữu, thời điểm hiệu lực, phạm vi áp dụng và quyết định được phép dựa trên mô hình mới. Theo dõi dữ liệu thiếu, độ ổn định nhãn và kết quả người dùng sau khi triển khai. Nếu quy tắc mới phân loại sai hoặc tạo quyết định có hại, phải có thể quay lại cách phục vụ trước trong khi điều tra.

## 6. Sản phẩm mẫu: Khi nhóm “doanh nghiệp” không còn đủ cụ thể

Tất cả tên nhóm và số liệu dưới đây là **tình huống giả định để học**, không phải dữ liệu thị trường. Sản phẩm giúp các cơ sở dịch vụ quản lý lịch làm việc. Phân khúc hiện tại có hai nhóm loại trừ lẫn nhau ở cấp tài khoản: “cá nhân” và “nhóm làm việc”.

Đội sản phẩm so sánh hai cohort đăng ký ở hai kỳ liên tiếp. Mỗi cohort có 500 tài khoản đủ điều kiện và đã được quan sát trọn 14 ngày. Kích hoạt là hoàn thành lần xếp lịch đầu tiên có người được phân công trong 14 ngày đầu.

### 6.1. Đọc đúng biến động tổng thể

| Phân khúc cũ | Cohort gốc: tài khoản | Kích hoạt | Tỷ lệ | Cohort mới: tài khoản | Kích hoạt | Tỷ lệ |
|---|---:|---:|---:|---:|---:|---:|
| Cá nhân | 350 | 245 | 70% | 200 | 150 | 75% |
| Nhóm làm việc | 150 | 60 | 40% | 300 | 150 | 50% |
| Tổng | 500 | 305 | 61% | 500 | 300 | 60% |

Tỷ lệ kích hoạt tổng giảm từ 61% xuống 60%, nhưng cả hai nhóm đều có tỷ lệ kích hoạt cao hơn. Không nên kết luận ngay rằng trải nghiệm đầu vào của sản phẩm đang xấu đi.

Cơ cấu đã đổi: nhóm làm việc tăng từ 150/500 = 30% lên 300/500 = 60%, tức tăng 30 điểm phần trăm. Nhóm này vẫn kích hoạt thấp hơn nhóm cá nhân, nên việc tỷ trọng của nó tăng có thể kéo tỷ lệ tổng xuống.

Để minh họa ảnh hưởng cơ cấu, áp tỷ lệ mới vào trọng số của cohort gốc:

```text
Tỷ lệ mới nếu giữ cơ cấu gốc
  = 70% × 75% + 30% × 50%
  = 67,5%

Chênh lệch với tỷ lệ gốc
  = 67,5% - 61%
  = 6,5 điểm phần trăm
```

Phép chuẩn hóa này giúp đọc dữ liệu, không chứng minh rằng một thay đổi sản phẩm đã tạo ra mức tăng 6,5 điểm phần trăm. Hai cohort vẫn có thể khác về kênh, nhu cầu hoặc các đặc điểm chưa được kiểm soát.

### 6.2. Tìm khác biệt bên trong phân khúc đang tăng

Phân tích 300 tài khoản nhóm làm việc trong cohort mới theo bối cảnh vận hành tại thời điểm đăng ký:

| Bối cảnh | Tài khoản | Kích hoạt | Tỷ lệ kích hoạt |
|---|---:|---:|---:|
| Một địa điểm | 180 | 117 | 65% |
| Nhiều địa điểm | 120 | 33 | 27,5% |
| Tổng | 300 | 150 | 50% |

Các số liệu khớp: 117 + 33 = 150 tài khoản kích hoạt; 180 + 120 = 300 tài khoản. Nhóm nhiều địa điểm chiếm 40% nhóm làm việc và 24% toàn cohort mới. Tuy nhiên, chỉ có một cohort nên chưa đủ để coi khác biệt là ổn định.

Đội phỏng vấn có chủ đích tám tài khoản ở mỗi bối cảnh, gồm cả trường hợp kích hoạt và không kích hoạt. Sáu trong tám tài khoản nhiều địa điểm kể lại việc phải chờ phân quyền hoặc đồng bộ danh sách nhân sự giữa các cơ sở. Đây là tín hiệu để tìm hiểu trở ngại phối hợp, **không phải** bằng chứng rằng 75% toàn bộ khách hàng nhiều địa điểm có cùng vấn đề.

Các giả thuyết cạnh tranh vẫn cần kiểm tra:

- Nhóm nhiều địa điểm có đến từ một chiến dịch khác, mang kỳ vọng khác không?
- Người đăng ký có đủ quyền mời nhân sự và xác nhận lịch không?
- Sản phẩm có ghi nhận đầy đủ sự kiện khi một thành viên khác hoàn thành lịch không?
- Nhiều địa điểm có thực sự là đặc điểm cần dùng, hay yếu tố quan trọng hơn là số người cùng phê duyệt?

### 6.3. Đề xuất có điều kiện

Đội chưa lập tức thay toàn bộ mô hình. Đề xuất ban đầu là giữ “cá nhân”, đồng thời thử phân biệt hai bối cảnh trong nhóm làm việc:

1. **Điều phối tập trung tại một địa điểm:** Người thiết lập thường tự quyết và hoàn thành lịch.
2. **Điều phối cần phối hợp nhiều địa điểm:** Người thiết lập cần phân quyền, dữ liệu hoặc xác nhận từ nhiều bên.

Số địa điểm là tín hiệu nhận diện ban đầu, không phải định nghĩa đầy đủ của nhu cầu. Nếu nhiều cơ sở vẫn do một người tự quyết, hoặc một cơ sở có nhiều người phê duyệt, đội cần kiểm tra lại quy tắc thay vì ép mọi khách hàng vào giả định.

Giả thuyết can thiệp:

> Với tài khoản cần phối hợp nhiều địa điểm, hướng dẫn phân quyền và mời đúng người trước bước xếp lịch sẽ giảm việc bị chặn, từ đó tăng tỷ lệ kích hoạt 14 ngày. Can thiệp không được làm giảm tỷ lệ hoàn thành luồng hiện tại của khách hàng một địa điểm hoặc tăng sự cố quyền truy cập.

Đội xác định trước mức cải thiện tối thiểu đáng đầu tư theo chi phí xây dựng và khả năng đo lường; không chọn mục tiêu sau khi đã nhìn kết quả. Đồng thời, họ kiểm tra lại dấu hiệu nhu cầu trên một cohort khác. Nếu bằng chứng tiếp tục ủng hộ và can thiệp hữu ích, cách chia mới mới có cơ sở trở thành phân khúc vận hành.

### 6.4. Kết nối với lộ trình và ra mắt

Nếu đề xuất được xác nhận, thay đổi không chỉ nằm ở biểu đồ:

- **Định vị:** Nhấn mạnh khả năng phối hợp và kiểm soát thay vì chỉ “xếp lịch nhanh”.
- **Ưu tiên:** Đánh giá phân quyền, nhập danh sách nhân sự và trạng thái chờ xác nhận theo mức độ giải quyết trở ngại đã được chứng minh.
- **Lộ trình:** Thử luồng phối hợp nhỏ trước khi đầu tư một bộ quản trị nhiều địa điểm đầy đủ.
- **Ra mắt:** Chọn tài khoản phù hợp cho thử nghiệm giới hạn, đo theo nhóm và thu phản hồi từ cả người thiết lập lẫn người được mời.
- **Đánh giá:** Theo dõi hoàn thành công việc và sự cố quyền truy cập, không chỉ số lần bấm nút mời người.

Nếu bằng chứng bác bỏ giả thuyết, đội có thể giữ phân khúc cũ và sửa vấn đề đo lường hoặc thiết kế luồng hiện tại. Phát hiện “không cần tách nhóm” vẫn là một kết quả hữu ích.

### 6.5. Đầu ra hoàn chỉnh: Bản quyết định thử nghiệm phân khúc

Đây là bản có thể đưa vào buổi duyệt sản phẩm của tình huống giả định, không phải thông báo đã xác nhận phân khúc mới. Các điều kiện dưới đây được chốt **trước thử nghiệm**; chưa có kết quả thử nghiệm trong dữ kiện.

| Thành phần | Nội dung quyết định |
|---|---|
| Mã, chủ sở hữu và trạng thái | `segmentation-v2`; nhóm sản phẩm phụ trách bắt đầu sử dụng; **khám phá có kiểm soát**, chưa thay báo cáo chính thức |
| Quyết định cần hỗ trợ | Có đầu tư luồng mời người và phân quyền trước xếp lịch cho tài khoản phải phối hợp hay không? Chưa dùng để đổi giá hoặc quyền truy cập |
| Bằng chứng hiện có | Hai cohort đủ 14 ngày; tỷ lệ chung 61% → 60% trong khi từng nhóm tăng; trong cohort mới, nhiều địa điểm kích hoạt 33/120 so với 117/180 ở một địa điểm. Phỏng vấn có chủ đích gợi ý trở ngại phối hợp, chưa đại diện thị trường |
| Khoảng trống cần đóng | Kiểm tra sự kiện do thành viên được mời thực hiện, khác biệt kênh và vai trò người thiết lập; xác nhận nhu cầu trên cohort khác đủ tuổi |
| Đơn vị và thời điểm gán | Tài khoản; dùng dữ liệu bối cảnh được xác nhận trước khi chọn luồng thiết lập. Lưu phiên bản, thời điểm gán và nguồn; không dùng kết quả kích hoạt để gán ngược |
| Phương án thử | Giữ mô hình v1 để báo cáo; thêm nhãn v2 thử nghiệm trong nhóm làm việc theo bảng quy tắc bên dưới. Mời người đúng vai trò, giải thích quyền được cấp rồi mới xếp lịch; không tự cấp thêm quyền |
| Giả thuyết và phép thử | Tài khoản cần phối hợp sẽ hoàn thành xếp lịch đầu tiên nhiều hơn khi được hướng dẫn mời và phân quyền. Nếu có thể, phân bổ ngẫu nhiên theo tài khoản trong nhóm đủ điều kiện để giảm ảnh hưởng chéo giữa thành viên |
| Đo lường và cửa ra quyết định | Chỉ số chính là kích hoạt 14 ngày; chỉ số bảo vệ là hoàn thành luồng hiện tại và sự cố quyền truy cập. Trước chạy, nhóm sản phẩm cùng phân tích dữ liệu phải chốt mức cải thiện đáng đầu tư, biên chấp nhận của chỉ số bảo vệ, quy mô mẫu và quy tắc dừng; thiếu một mục thì chưa mở thử nghiệm |
| Rà soát và giới hạn kết luận | Rà soát khi các tài khoản được phân bổ đã đủ 14 ngày và đạt kế hoạch mẫu. Báo số đếm, tỷ lệ, mức bất định và chênh lệch kênh. Thành công trong nhóm này chưa đủ chứng minh lợi ích khác biệt so với nhóm không cần phối hợp |
| Phát hành hoặc quay lui | Chỉ đề nghị ban hành khi dữ liệu hợp lệ, nhu cầu được xác nhận lại và can thiệp đạt tiêu chí định trước. Nếu sai nhãn gây cản trở hoặc có sự cố quyền, dừng luồng thử, trả về luồng thiết lập cũ, giữ v1 và nhật ký để điều tra |

**Bảng quy tắc gán thử nghiệm, áp dụng theo thứ tự:**

| Ưu tiên | Dữ kiện tại thời điểm chọn luồng | Nhãn và cách phục vụ |
|---|---|---|
| 1 | Chưa xác định được cá nhân hay nhóm làm việc; hoặc trả lời mâu thuẫn chưa được làm rõ | `unclassified`; giữ luồng chung, cho phép xác nhận lại, không suy diễn từ dữ liệu trống |
| 2 | Đã xác nhận là cá nhân làm việc độc lập | `individual`; giữ luồng cá nhân của v1 |
| 3 | Là nhóm làm việc; người thiết lập xác nhận cần người khác cung cấp dữ liệu, cấp quyền hoặc phê duyệt trước khi hoàn tất lịch | `team-coordination`; đủ điều kiện xem xét luồng phối hợp thử nghiệm, bất kể có một hay nhiều địa điểm |
| 4 | Là nhóm làm việc; đã xác nhận không có phụ thuộc trên và người thiết lập đủ quyền hoàn tất | `team-direct`; giữ luồng thiết lập trực tiếp, kể cả tài khoản nhiều địa điểm |
| 5 | Là nhóm làm việc nhưng chưa xác định được phụ thuộc hoặc quyền của người thiết lập | `unclassified`; chưa đưa vào can thiệp theo nhãn, không mặc định thành `team-direct` |

Số địa điểm vẫn được lưu như thuộc tính kiểm tra giả thuyết ban đầu, không thay thế câu hỏi về phụ thuộc phối hợp. Các hàng ưu tiên tạo đúng một nhãn cho mỗi tài khoản; nhãn chưa phân loại vẫn nằm trong báo cáo độ bao phủ.

**Tiêu chí chấp nhận của bản thử nghiệm:**

- **Given** tài khoản có ba địa điểm nhưng người thiết lập tự hoàn tất và không phụ thuộc người khác, **When** gán v2, **Then** nhãn là `team-direct`; không ép vào luồng phối hợp chỉ vì số địa điểm.
- **Given** tài khoản một địa điểm cần quản trị viên cấp quyền trước khi xếp lịch, **When** bối cảnh đã được xác nhận, **Then** nhãn là `team-coordination`; mọi bước mời vẫn tuân thủ quyền hiện có.
- **Given** câu trả lời về phụ thuộc mâu thuẫn, **When** chưa xác minh được, **Then** nhãn là `unclassified`, luồng chung vẫn dùng được và tài khoản không bị đổi giá hoặc giảm quyền.
- **Given** tài khoản chuyển bối cảnh sau lần gán đầu, **When** xác nhận dữ kiện mới, **Then** lưu nhãn mới với thời điểm hiệu lực; báo cáo cohort gốc vẫn truy được nhãn dùng tại thời điểm ban đầu.

### 6.6. Vì sao thiết kế như vậy?

1. **Tách cơ cấu khỏi nhu cầu:** Chuẩn hóa cho thấy không nên chuyển lộ trình chỉ vì tỷ lệ tổng giảm. Nó định hướng điều tra, chưa thay thế kiểm chứng nguyên nhân.
2. **Gán theo trở ngại thay vì dấu hiệu đại diện:** Một hay nhiều địa điểm là chỉ dấu dễ đo nhưng có ngoại lệ. Hỏi về người và quyền cần phối hợp giúp can thiệp trúng công việc hơn.
3. **Phân biệt khám phá với vận hành:** Chạy v1/v2 song song giữ khả năng so sánh và tránh dùng một cohort để thay giá hoặc dự báo thị trường quá sớm.
4. **Cho phép chưa phân loại và quay lui:** Dữ kiện thiếu không trở thành kết luận nhu cầu. Luồng chung, lịch sử nhãn và điều kiện dừng hạn chế thiệt hại nếu quy tắc mới sai.

## 7. Quản lý phiên bản để không làm mất ý nghĩa lịch sử

Một mô hình phân khúc cần có hợp đồng sử dụng ngắn gọn. Ví dụ sau chỉ mô tả cấu trúc quản trị, không phải một hệ thống kỹ thuật bắt buộc:

```text
Phiên bản: segmentation-v2
Trạng thái: thử nghiệm
Đơn vị: tài khoản
Mục đích: chọn luồng bắt đầu sử dụng phù hợp
Thuộc tính tại thời điểm gán: bối cảnh điều phối, số địa điểm,
                          vai trò người thiết lập
Trường hợp thiếu dữ liệu: chưa phân loại; không mặc định là cá nhân
Thời điểm gán: khi có đủ dữ liệu; lưu thời điểm hiệu lực
Chủ sở hữu: nhóm sản phẩm phụ trách bắt đầu sử dụng
Phạm vi chưa được dùng: dự báo quy mô thị trường, thay đổi giá
Rà soát lại: sau cohort thử nghiệm đã đủ tuổi quan sát
```

Nên giữ được các thông tin cốt lõi: `segment_id`, phiên bản quy tắc, thời điểm gán và thời gian hiệu lực. Với thuộc tính thay đổi theo thời gian, không ghi đè toàn bộ lịch sử bằng nhãn hiện tại.

### Hai cách nhìn lịch sử phục vụ hai câu hỏi khác nhau

- **Theo nhãn tại thời điểm xảy ra:** Khi ấy đội đã ra quyết định dựa trên hiểu biết nào?
- **Phân loại lại lịch sử theo quy tắc mới:** Nếu dùng cùng một định nghĩa, các kỳ khác nhau trông như thế nào?

Có thể cần cả hai, nhưng phải ghi nhãn rõ. Chỉ phân loại lại khi còn dữ liệu thích hợp tại thời điểm đó. Không dùng thuộc tính mới được biết hôm nay để giả vờ rằng đội đã biết điều đó tại ngày đăng ký.

### Chạy song song trong giai đoạn chuyển tiếp

Trước khi thay thế báo cáo chính thức, so sánh mô hình cũ và mới trên cùng một tập đơn vị:

| Kiểm tra | Câu hỏi |
|---|---|
| Bảng chuyển nhóm | Bao nhiêu khách hàng từ mỗi nhóm cũ chuyển sang từng nhóm mới? |
| Độ bao phủ | Có bao nhiêu khách hàng chưa thể gán nhãn? |
| Chồng lấn | Nếu nhóm cần loại trừ, có khách hàng nào bị đếm hai lần không? |
| Độ ổn định | Nhãn đổi vì bối cảnh thực sự đổi hay vì tín hiệu quá nhiễu? |
| Tác động vận hành | Ai sẽ nhận luồng, thông điệp hoặc ưu tiên phục vụ khác? |
| Khả năng so sánh | Báo cáo nào bị đổi mẫu số hoặc không còn nối tiếp trực tiếp được? |

Đối với phân khúc dựa trên tần suất sử dụng, có thể dùng cửa sổ quan sát dài hơn hoặc yêu cầu tín hiệu lặp lại trước khi chuyển nhóm để giảm đổi nhãn liên tục. Đây là lựa chọn cần thử theo nhịp sử dụng thực tế, không phải công thức áp dụng cho mọi sản phẩm.

## 8. Biến kết quả rà soát thành một quyết định rõ ràng

Một buổi rà soát không nên kết thúc ở câu “phân khúc đã thay đổi”. Kết quả nên nêu đủ:

1. **Bằng chứng:** Điều gì thay đổi, trong tập nào, với độ chắc chắn ra sao?
2. **Diễn giải:** Cơ cấu, hành vi, nhu cầu hay đo lường đã thay đổi?
3. **Lựa chọn:** Giữ, điều chỉnh, tách, gộp, khám phá hay ngừng dùng?
4. **Tác động:** Quyết định sản phẩm nào sẽ khác và quyết định nào chưa được phép suy ra?
5. **Kiểm chứng tiếp:** Quan sát hoặc thử nghiệm nào có thể bác bỏ giả thuyết?
6. **Triển khai:** Ai chịu trách nhiệm, áp dụng từ khi nào, theo dõi gì và quay lui thế nào?

Không nhất thiết rà soát mọi phân khúc với cùng nhịp. Nhóm đang được dùng để thay đổi trải nghiệm có thể cần kiểm tra thường xuyên hơn nhóm chỉ phục vụ phân tích chiến lược. Chọn lịch phù hợp với chu kỳ sử dụng và tốc độ thị trường; bổ sung rà soát khi có tín hiệu đáng kể. Đừng đổi quy tắc trước khi một cohort kịp tạo đủ dữ liệu để đánh giá.

## Lỗi thường gặp và cách sửa

### Chạy theo biến động ngắn hạn

- **Biểu hiện sai:** Thấy tỷ trọng nhóm tăng trong tuần ưu đãi và lập tức coi đó là nhu cầu mới bền vững.
- **Nguyên nhân và hệ quả:** Ưu đãi có thể chỉ kéo vào khách hàng nhạy giá; đội đầu tư lộ trình theo cơ cấu tạm thời, không theo vấn đề dài hạn.
- **Cách sửa:** So sánh sau khi ưu đãi kết thúc, ở cùng tuổi cohort và kiểm tra động cơ sử dụng. Sai: “Tăng một tuần nên tách ngay” → Đúng: “Ghi tín hiệu, kiểm tra lại ngoài chiến dịch rồi mới đề xuất”.

### Chia nhóm chỉ để giải thích một chỉ số đẹp

- **Biểu hiện sai:** Thử nhiều cách chia rồi chỉ công bố cách tạo chênh lệch lớn nhất.
- **Nguyên nhân và hệ quả:** Mô hình có thể khớp với nhiễu trong dữ liệu hiện tại, làm đội kỳ vọng lợi ích không lặp lại khi triển khai.
- **Cách sửa:** Ghi rõ phần khám phá và xác nhận trên cohort hoặc thời kỳ khác. Sai: “Chênh lệch lớn nhất nên chắc chắn đúng” → Đúng: “Đây là giả thuyết cần được kiểm tra ngoài mẫu khám phá”.

### Gắn hành vi với bản chất con người

- **Biểu hiện sai:** Gắn nhãn “không quan tâm” cho mọi khách hàng ít sử dụng.
- **Nguyên nhân và hệ quả:** Khách hàng có thể chỉ cần dùng mỗi tháng, bị hạn chế quyền hoặc hoàn thành công việc ở kênh khác; nhãn sai khiến đội gửi thông điệp hoặc chọn ưu tiên không phù hợp.
- **Cách sửa:** Kiểm tra nhịp công việc, quyền và kênh thay thế trước khi suy động cơ. Sai: “Không mở ứng dụng bảy ngày là bỏ cuộc” → Đúng: “Đánh giá hoàn thành công việc theo chu kỳ phù hợp rồi phỏng vấn bối cảnh”.

### Dùng khách hàng hiện tại để đại diện toàn thị trường

- **Biểu hiện sai:** Dùng tỷ trọng trong người đang dùng để khẳng định tỷ trọng nhu cầu của toàn thị trường.
- **Nguyên nhân và hệ quả:** Dữ liệu sản phẩm chỉ bao phủ phần thị trường đã tiếp cận và dùng; nhóm đang chọn giải pháp khác hoặc chưa vượt rào cản tiếp cận bị bỏ qua, làm lệch định vị.
- **Cách sửa:** Nêu phạm vi mẫu và nghiên cứu thêm người không dùng, người đã rời bỏ. Sai: “40% tài khoản hiện tại tức 40% thị trường” → Đúng: “40% trong tập được đo; quy mô thị trường chưa được suy ra”.

### Đổi ngưỡng để đạt mục tiêu

- **Biểu hiện sai:** Hạ tiêu chuẩn “khách hàng phù hợp” hoặc đổi định nghĩa kích hoạt rồi nối vào chuỗi số liệu cũ.
- **Nguyên nhân và hệ quả:** Báo cáo đẹp hơn do quy tắc đổi, không phải giá trị tăng; đội quy nhầm cải thiện cho sản phẩm.
- **Cách sửa:** Ghi lý do, phiên bản và mốc hiệu lực, trình bày riêng chuỗi phân loại lại nếu có. Sai: “Đổi từ mười xuống năm tác vụ nhưng giữ tên báo cáo” → Đúng: “Tách v1/v2 và công bố ảnh hưởng đổi định nghĩa”.

### Đưa phân khúc khám phá vào vận hành quá sớm

- **Biểu hiện sai:** Dùng ngay một nhóm mới có câu chuyện thuyết phục để tự động đổi giá, quyền truy cập hoặc chất lượng phục vụ.
- **Nguyên nhân và hệ quả:** Nhóm có thể khó nhận diện hoặc chưa ổn định; gán sai làm khách hàng chịu quyết định không phù hợp.
- **Cách sửa:** Giới hạn nhãn khám phá cho nghiên cứu, kiểm tra khả năng nhận diện và lợi ích hành động trước khi vận hành. Sai: “Phỏng vấn vài tài khoản rồi áp dụng toàn bộ” → Đúng: “Thử giới hạn, giữ luồng chung cho dữ kiện thiếu và đặt điều kiện quay lui”.

## Bài thực hành

Các bài dưới đây là tình huống giả định độc lập, không cộng dữ liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Tách cơ cấu khỏi kết quả

Cả hai cohort đã đủ 14 ngày, sự kiện và tiêu chuẩn đủ điều kiện không đổi. Cohort gốc có 160 tài khoản cá nhân, 112 kích hoạt và 40 tài khoản nhóm, 16 kích hoạt. Cohort mới có 80 tài khoản cá nhân, 60 kích hoạt và 120 tài khoản nhóm, 60 kích hoạt. Các nhóm loại trừ lẫn nhau.

**Đầu ra:** Lập bảng tỷ lệ từng nhóm và tổng; tính thay đổi tỷ trọng nhóm làm việc bằng điểm phần trăm; chuẩn hóa tỷ lệ mới theo cơ cấu gốc. Viết hai câu kết luận: điều gì quan sát được và điều gì chưa thể suy ra về nguyên nhân.

### Bài 2. Thiết kế quy tắc với dữ kiện thiếu hoặc mâu thuẫn

Tất cả tài khoản sau đã được xác nhận là nhóm làm việc. Nhóm “cần phối hợp” được dùng để chọn hướng dẫn mời người trước xếp lịch nếu người thiết lập phải chờ người khác cấp quyền, cung cấp dữ liệu hoặc phê duyệt. Số địa điểm chỉ là thuộc tính phụ.

| Tài khoản | Số địa điểm | Dữ kiện về phụ thuộc trước khi hoàn tất lịch |
|---|---:|---|
| A | 1 | Xác nhận không phụ thuộc, đủ quyền hoàn tất |
| B | 4 | Xác nhận không phụ thuộc, đủ quyền hoàn tất |
| C | 1 | Phải chờ quản trị viên cấp quyền |
| D | 3 | Phải chờ trưởng cơ sở gửi danh sách nhân sự |
| E | Chưa khai báo | Chưa trả lời câu hỏi phụ thuộc |
| F | 2 | Biểu mẫu ghi có phụ thuộc nhưng người thiết lập xác nhận không; chưa làm rõ |

**Đầu ra:** Viết bảng quy tắc ưu tiên cho ba nhãn `direct`, `coordination`, `unclassified`; gán nhãn cho A–F. Nêu luồng dự phòng cho dữ kiện thiếu/mâu thuẫn và dữ liệu lịch sử cần lưu khi sửa nhãn.

### Bài 3. Chặn kết luận từ phép so sánh sai

Cohort gốc gồm 120 tài khoản đủ 14 ngày, có 72 tài khoản kích hoạt. Cohort mới gồm 120 tài khoản mới quan sát được ba ngày, có 30 tài khoản kích hoạt. Đồng thời, sự kiện gốc ghi khi bất kỳ thành viên nào hoàn tất lịch, còn sự kiện mới chỉ ghi khi người tạo tài khoản hoàn tất. Kênh thu hút chưa được đối chiếu. Đội muốn kết luận phân khúc mới “không phù hợp” và ngừng nghiên cứu.

**Đầu ra:** Nêu ít nhất ba lý do chưa chấp nhận kết luận; lập thứ tự khắc phục gồm người phụ trách theo vai trò, dữ liệu cần có và điều kiện cho phép so sánh lại. Chốt có đổi định nghĩa phân khúc ngay hay không.

### Bài 4. Tổng hợp bản quyết định khi tín hiệu hành vi tăng

Một sản phẩm có phân khúc “người dùng chuyên sâu”, được định nghĩa là hoàn thành ít nhất mười tác vụ trong 30 ngày gần nhất. Sau một lần ra mắt, tỷ trọng nhóm này tăng từ 20% lên 35%. Đội đề nghị chuyển ngay phần lớn lộ trình sang phục vụ nhóm chuyên sâu.

**Đầu ra:** Viết bản quyết định ngắn gồm bằng chứng, giới hạn suy luận, lựa chọn tạm thời, cách kiểm chứng tiếp và cách lưu phiên bản. Bản quyết định phải trả lời:

1. Cần kiểm tra điều gì trước khi kết luận nhu cầu của thị trường đã thay đổi?
2. Nhãn này có đủ để giải thích nhu cầu hoặc nhận diện khách hàng ngay lúc đăng ký không?
3. Cần xem thêm chỉ số nào để biết tăng số tác vụ có đi cùng tăng giá trị không?
4. Khi nào nên giữ nhóm như một bộ lọc hành vi, khi nào nên đề xuất phân khúc nhu cầu mới?
5. Cần lưu gì để so sánh trước và sau nếu thay quy tắc?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Nhóm | Tỷ lệ gốc | Tỷ lệ mới |
|---|---:|---:|
| Cá nhân | 112/160 = 70% | 60/80 = 75% |
| Nhóm làm việc | 16/40 = 40% | 60/120 = 50% |
| Tổng | 128/200 = 64% | 120/200 = 60% |

Tỷ trọng nhóm làm việc tăng từ 20% lên 60%, tức **40 điểm phần trăm**. Dùng cơ cấu gốc: `80% × 75% + 20% × 50% = 70%`, cao hơn 64% gốc **6 điểm phần trăm**. Quan sát được kết quả từng nhóm tăng nhưng tổng giảm 4 điểm phần trăm do cơ cấu chuyển về nhóm có tỷ lệ thấp hơn. Chưa thể nói một thay đổi sản phẩm gây tăng 6 điểm phần trăm, vì kênh và các khác biệt cohort khác chưa được kiểm soát.

### Bài 2

| Ưu tiên | Điều kiện | Nhãn |
|---|---|---|
| 1 | Thiếu dữ kiện hoặc mâu thuẫn chưa giải quyết | `unclassified` |
| 2 | Đã xác nhận có phụ thuộc trước khi hoàn tất lịch | `coordination` |
| 3 | Đã xác nhận không phụ thuộc và đủ quyền hoàn tất | `direct` |

Ưu tiên kiểm tra tính đầy đủ trước giúp không biến câu trả lời trống thành “không”. Nếu chưa biết quyền, vẫn dùng hàng 1 thay vì ép vào hàng 3.

| Tài khoản | Nhãn | Lý do |
|---|---|---|
| A | `direct` | Không phụ thuộc và đủ quyền |
| B | `direct` | Bốn địa điểm không tự tạo nhu cầu phối hợp |
| C | `coordination` | Một địa điểm nhưng phải chờ cấp quyền |
| D | `coordination` | Phải chờ người khác cung cấp dữ liệu |
| E | `unclassified` | Chưa biết phụ thuộc, không suy ra từ trường trống |
| F | `unclassified` | Hai nguồn mâu thuẫn, chưa có dữ kiện đáng tin để gán |

E/F dùng luồng chung và được hỏi xác nhận lại, không tự cấp quyền hay hạ chất lượng phục vụ. Khi sửa nhãn, lưu nhãn cũ/mới, phiên bản quy tắc, nguồn xác nhận, thời điểm gán và hiệu lực; không ghi đè lịch sử vì cần biết quyết định trước đây dựa trên dữ liệu nào.

### Bài 3

`72/120 = 60%` trong 14 ngày không so trực tiếp với `30/120 = 25%` trong ba ngày. Thứ nhất, cohort mới chưa đủ thời gian; thứ hai, sự kiện mới bỏ sót việc do thành viên khác hoàn tất; thứ ba, kênh thu hút chưa đối chiếu nên cơ cấu có thể khác. Cả ba đều là giải thích cạnh tranh trước khi quy cho nhu cầu.

1. Người phụ trách phân tích cùng kỹ thuật đo lường đối chiếu đặc tả sự kiện và dữ liệu hoàn tất lịch ở cấp tài khoản; khôi phục định nghĩa nhất quán. Nếu không tái dựng đáng tin được thì công bố đứt chuỗi, không bịa dữ liệu bù.
2. Người phụ trách phân tích đợi cohort mới đủ 14 ngày, áp cùng tiêu chuẩn đủ điều kiện và loại trùng; báo số đếm cùng tỷ lệ thiếu.
3. Người phụ trách nghiên cứu và thu hút đối chiếu kênh, bối cảnh, vai trò; so trong các tập tương đương và bổ sung nghiên cứu nhu cầu.

Chỉ so sánh lại khi cùng cửa sổ, sự kiện và mẫu số có thể đối chiếu, đồng thời nêu phần khác biệt chưa kiểm soát. **Chưa đổi định nghĩa phân khúc**, vì vấn đề quan sát có thể nằm ở đo lường chứ không phải nhu cầu.

### Bài 4

**Quyết định tạm thời:** Giữ “chuyên sâu” làm bộ lọc hành vi, chưa chuyển phần lớn lộ trình. Tỷ trọng tăng **15 điểm phần trăm**, nhưng chưa có số lượng tuyệt đối, mẫu số và tuổi tài khoản nên không chứng minh nhóm tăng về quy mô hay nhu cầu thị trường đã đổi.

- Trước hết, xác minh định nghĩa tác vụ và sự kiện không đổi, mẫu số không thay bất ngờ, và tăng trưởng không chỉ đến từ ưu đãi, tự động hóa hoặc thay đổi cơ hội dùng tính năng. Xem cả số lượng tuyệt đối, kênh, tuổi tài khoản và mùa vụ.
- Đây là một nhóm hành vi trong cửa sổ trượt. Nó không tự cho biết công việc cần hoàn thành, lý do dùng nhiều hoặc nhãn của khách hàng mới chưa có 30 ngày quan sát.
- Xem tỷ lệ hoàn thành công việc có giá trị, lỗi, thời gian xử lý, giữ chân theo chu kỳ phù hợp và phản hồi về kết quả. Mười tác vụ được hệ thống tính là hoàn thành vẫn có thể là thao tác lặp để khắc phục vấn đề, chưa bảo đảm người dùng đạt kết quả mong muốn.
- Giữ làm bộ lọc nếu nó hỗ trợ phân tích nhưng chưa làm đổi cách phục vụ. Chỉ đề xuất nhóm nhu cầu khi nghiên cứu và dữ liệu khác tiếp tục chỉ ra khác biệt bền vững, nhận diện được và dẫn tới hành động riêng.
- Lưu quy tắc, thời điểm gán, phiên bản sự kiện, phạm vi mẫu số và lý do thay đổi. Nếu phân loại lại lịch sử, trình bày riêng và không dùng thông tin tương lai để gán nhãn quá khứ.

Người phụ trách sản phẩm cùng phân tích dữ liệu kiểm tra các điều kiện trên; người phụ trách nghiên cứu đối chiếu động cơ của nhóm dùng nhiều, dùng ít và đã rời đi. Chỉ đề nghị thay mô hình khi có bằng chứng nhu cầu được xác nhận ở tập khác, nhận diện được đúng thời điểm và có can thiệp riêng đáng kiểm chứng. Như vậy bản quyết định trả lời đủ năm yêu cầu mà không đánh đồng mức dùng với giá trị.

</details>

## Câu hỏi tự kiểm tra

1. Một tài khoản mở thêm cơ sở rồi chuyển nhóm theo quy tắc đã có có bắt buộc phải tạo phiên bản mô hình mới không? Vì sao?
2. Vì sao tỷ lệ kết quả chung có thể giảm dù tỷ lệ của mọi phân khúc đều tăng?
3. Phân khúc mô tả sau sự kiện khác phân khúc để hành động trước sự kiện ở điều kiện dữ liệu nào?
4. Nếu sáu trong tám cuộc phỏng vấn có chủ đích cùng nêu một trở ngại, đội được và không được kết luận điều gì?
5. Vì sao thử can thiệp trong sản phẩm cộng tác có thể cần phân bổ theo tài khoản thay vì theo từng thành viên?
6. Hai báo cáo dùng nhãn lịch sử và phân loại lại lịch sử có thể cùng đúng không? Cần ghi rõ gì để tránh hiểu sai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không bắt buộc.** Đó có thể chỉ là trạng thái khách hàng thay đổi trong mô hình hiện hành. Lưu thời điểm chuyển nhóm; chỉ tạo phiên bản quy tắc mới nếu đổi định nghĩa hoặc logic phân loại, vì đây là hai loại thay đổi khác nhau.
2. **Trọng số các nhóm thay đổi.** Nếu nhóm có tỷ lệ thấp hơn chiếm tỷ trọng lớn hơn, trung bình có trọng số có thể giảm dù từng tỷ lệ tăng. Cần đọc số lượng, tỷ trọng và tỷ lệ trong nhóm trước khi quy cho sản phẩm.
3. **Dữ liệu phải có sẵn tại thời điểm quyết định.** Mô tả sau sự kiện có thể dùng hành vi đã hoàn tất; hành động trước sự kiện không được dùng thông tin tương lai. Nếu dùng kết quả để gán rồi dự báo chính kết quả, đánh giá bị rò rỉ thông tin.
4. **Được hình thành giả thuyết cơ chế, không suy ra 75% toàn thị trường.** Mẫu có chủ đích giúp tìm hiểu bối cảnh nhưng không có thiết kế lấy mẫu để ước lượng tỷ lệ đại diện; cần kiểm tra lại trên nguồn và tập phù hợp.
5. **Thành viên có thể ảnh hưởng lẫn nhau.** Một người được hướng dẫn mời hoặc phân quyền có thể đổi trải nghiệm của người khác cùng tổ chức. Phân bổ theo tài khoản giảm nhiễm chéo, nhưng vẫn phải phân tích theo thiết kế thử nghiệm đã chốt.
6. **Có, vì trả lời hai câu hỏi khác nhau.** Báo cáo đầu cho biết đội đã biết và dùng nhãn gì lúc ấy; báo cáo sau so các kỳ theo một định nghĩa chung. Ghi rõ phiên bản, thời điểm gán, mẫu số và điều kiện dữ liệu; không tái dựng bằng thuộc tính tương lai vốn chưa tồn tại ở thời điểm cần so.

</details>

## Checklist nghiệm thu

- [ ] Nêu một quyết định sản phẩm cụ thể sẽ khác nếu cập nhật phân khúc, cùng phạm vi chưa được sử dụng.
- [ ] Chốt đơn vị phân tích, tiêu chuẩn đủ điều kiện, định nghĩa sự kiện và cửa sổ quan sát cho các cohort so sánh.
- [ ] Trình bày số đếm, mẫu số, tỷ trọng và tỷ lệ kết quả trong nhóm; không chỉ báo một tỷ lệ chung.
- [ ] Kiểm tra cơ cấu, kênh, mùa vụ, ưu đãi và thay đổi cách đo trước khi quy cho nhu cầu thay đổi.
- [ ] Tách bằng chứng khám phá khỏi phần đã xác nhận; ghi rõ dữ liệu tiếp theo có thể bác bỏ giả thuyết.
- [ ] Mỗi nhãn vận hành có quy tắc nhận diện bằng dữ kiện có sẵn tại thời điểm cần hành động, không dùng thông tin tương lai.
- [ ] Quy tắc có nhánh thiếu/mâu thuẫn, độ bao phủ được báo cáo và không tự gán trống thành “không có nhu cầu”.
- [ ] Với nhóm loại trừ, kiểm tra tổng số tài khoản khớp mẫu số và không tài khoản nào có hai nhãn cùng thời điểm.
- [ ] Kế hoạch kiểm chứng đã chốt chỉ số chính, chỉ số bảo vệ, mức cải thiện đáng đầu tư, quy mô mẫu và quy tắc dừng trước khi chạy.
- [ ] Lưu phiên bản, nguồn, thời điểm gán và hiệu lực; báo cáo phân loại lại lịch sử tách khỏi nhãn dùng tại thời điểm xảy ra.
- [ ] Chỉ thu dữ liệu cần cho quyết định; kiểm tra quyền truy cập, dữ liệu nhóm nhỏ và không mở rộng việc dùng nhãn sang đổi giá/quyền khi chưa được duyệt.
- [ ] Có chủ sở hữu, mốc rà soát theo cohort đủ tuổi, điều kiện phát hành và cách quay về luồng trước nếu gán sai hoặc vi phạm chỉ số bảo vệ.

## Kết luận

Cập nhật phân khúc không phải chia khách hàng ngày càng nhỏ. Mục tiêu là giữ cho mô hình khách hàng phản ánh đúng những khác biệt quan trọng đối với quyết định sản phẩm. Hãy bắt đầu từ tín hiệu, loại trừ sai lệch đo lường, phân biệt thay đổi cơ cấu với thay đổi trong từng nhóm, tìm hiểu nhu cầu và kiểm chứng cách phục vụ khác biệt. Một phiên bản phân khúc tốt phải giúp đội hành động rõ hơn mà vẫn giữ được ý nghĩa của dữ liệu lịch sử.

## Tài liệu tham khảo

- [OpenStax — Principles of Marketing, chương Market Segmentation, Targeting, and Positioning](https://openstax.org/): Tra cứu cơ sở và tiêu chí của phân khúc hữu ích để đánh giá một thay đổi có phục vụ lựa chọn thị trường và hành động khác biệt hay không.
- [Amplitude — Tài liệu Product Analytics về Segmentation và Behavioral Cohorts](https://amplitude.com/): Tra cứu cách đọc hành vi theo nhóm, điều kiện cohort và khoảng thời gian; hữu ích khi kiểm tra tín hiệu từ dữ liệu sử dụng trước khi sửa mô hình phân khúc.
- [ICC/ESOMAR — International Code on Market, Opinion and Social Research and Data Analytics](https://esomar.org/): Tra cứu trách nhiệm khi dùng dữ liệu và nghiên cứu khách hàng, bảo vệ người tham gia và trình bày kết quả minh bạch; hỗ trợ phân biệt bằng chứng nhu cầu với suy rộng quá phạm vi mẫu.
