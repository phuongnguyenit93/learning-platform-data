# Viết giả thuyết thay đổi cùng chỉ số chính và chỉ số bảo vệ

> **Trọng tâm bài học:** Viết giả thuyết thay đổi nối được vấn đề người dùng với chỉ số chính và giới hạn của chỉ số bảo vệ. **Nguyên tắc cốt lõi:** Chốt đối tượng, cách đo và luật quyết định trước khi xem kết quả; chỉ số chính tốt không bù được dữ liệu sai hoặc tác hại vượt giới hạn.

## Mục tiêu học tập

- Phân biệt quan sát vấn đề, ý tưởng giải pháp và giả thuyết có thể bác bỏ.
- Viết giả thuyết gồm đối tượng, A/B, cơ chế, kết quả, cửa sổ đo và điều kiện bảo vệ.
- Định nghĩa tử số, mẫu số, đơn vị phân bổ và quy tắc đếm nhất quán cho một chỉ số.
- Tính chênh lệch điểm phần trăm và mức tăng tương đối mà không đánh tráo đơn vị.
- Áp dụng quy tắc quyết định có xét độ bất định, dữ liệu chưa trưởng thành và sự cố an toàn.

Một ý tưởng thay đổi sản phẩm chỉ trở thành giả thuyết có thể kiểm chứng khi nhóm nói rõ: thay đổi cho ai, so với điều gì, vì sao thay đổi có thể tạo giá trị, đo kết quả nào và không được đánh đổi điều gì.

Trong quản lý sản phẩm, thử nghiệm A/B giúp kiểm chứng một quyết định trước khi dành thêm nguồn lực để mở rộng. Mục tiêu không phải làm cho một con số bất kỳ tăng lên. Mục tiêu là học xem thay đổi có giải quyết vấn đề của người dùng theo cách đáng triển khai hay không.

Bài học tập trung vào bản mô tả giả thuyết và hệ chỉ số trước khi chạy thử nghiệm. Các ví dụ và số liệu trong bài đều là tình huống học tập giả định.

## 1. Từ vấn đề người dùng đến một dự đoán có thể bác bỏ

Xét một ứng dụng ghi chú cá nhân. Nhóm sản phẩm nhận thấy nhiều tài khoản mới rời đi trước khi tự lưu ghi chú đầu tiên. Một số người dùng nói rằng màn hình thiết lập ban đầu khiến họ chưa hiểu khi nào mới được bắt đầu viết.

Ba phát biểu sau có vai trò khác nhau:

| Phát biểu | Vai trò | Điều còn thiếu |
| --- | --- | --- |
| “Nhiều người rời đi trong bước thiết lập.” | Quan sát vấn đề | Chưa xác định nguyên nhân |
| “Rút gọn phần hướng dẫn ban đầu.” | Ý tưởng giải pháp | Chưa dự đoán tác động và điều kiện chấp nhận |
| “Với tài khoản mới tự đăng ký, thay hướng dẫn năm bước bằng hướng dẫn ba bước sẽ làm tăng tỷ lệ kích hoạt bảy ngày, vì người dùng có thể lưu ghi chú của mình sớm hơn.” | Giả thuyết thay đổi | Cần định nghĩa kích hoạt, mức cải thiện và giới hạn an toàn |

Không nên biến quan sát thành kết luận nhân quả quá sớm. Người dùng rời đi ở một bước không chứng minh bước đó gây ra việc rời đi. Có thể họ chưa có nhu cầu, gặp lỗi hoặc đến từ một nguồn thu hút không phù hợp. Giả thuyết là điều nhóm muốn kiểm chứng, không phải lời khẳng định rằng giải pháp đã đúng.

Một giả thuyết tốt phải cho phép kết quả đi ngược kỳ vọng. Nếu mọi kết quả đều được giải thích là thành công, nhóm chưa có một phép thử có thể bác bỏ.

### Tách giả thuyết vấn đề và giả thuyết giải pháp

- **Giả thuyết vấn đề:** Người dùng mới chưa chạm tới giá trị của việc ghi chú vì phải hoàn thành quá nhiều bước thiết lập.
- **Giả thuyết giải pháp:** Cho phép bắt đầu viết sớm hơn bằng cách chuyển hai thiết lập tùy chọn sang sau sẽ cải thiện kích hoạt.
- **Giả thuyết cơ chế:** Việc giảm thao tác trước ghi chú đầu tiên giúp người dùng có trải nghiệm thực tế để quyết định quay lại.

Nếu thử nghiệm không cho thấy cải thiện, kết luận trực tiếp là chưa có bằng chứng đủ mạnh cho thay đổi đang thử trong phạm vi đã định. Chưa thể kết luận người dùng không có vấn đề, cũng chưa thể kết luận mọi cách rút gọn hướng dẫn đều không hiệu quả.

## 2. Cấu trúc một giả thuyết thay đổi

Có thể bắt đầu bằng mẫu sau:

> Với **[đối tượng đủ điều kiện]**, nếu thay **[trải nghiệm A]** bằng **[thay đổi B cụ thể]**, thì **[chỉ số chính]** sẽ **[hướng thay đổi và mức có ý nghĩa]** trong **[cửa sổ đo]**, vì **[cơ chế tạo giá trị dự kiến]**. Chúng ta chỉ cân nhắc triển khai khi **[các chỉ số bảo vệ đáp ứng giới hạn đã thống nhất]** và dữ liệu thử nghiệm hợp lệ.

Mỗi phần cần đủ cụ thể để người khác có thể chuẩn bị sản phẩm và phép đo mà không tự điền thêm ý nghĩa.

### 2.1. Đối tượng đủ điều kiện

Ghi rõ ai được tham gia và tiêu chí đó được xác định khi nào. Ví dụ:

- Tài khoản mới tự đăng ký trên phiên bản ứng dụng được hỗ trợ.
- Chưa từng hoàn tất luồng hướng dẫn.
- Không thuộc tài khoản nội bộ hoặc tài khoản kiểm thử được nhận diện trước khi chia nhóm.

Không viết “người dùng quan tâm” nếu không có định nghĩa quan sát được. Cũng không dùng “người đã hoàn thành hướng dẫn” làm đối tượng phân tích chính khi chính thay đổi đang thử có thể ảnh hưởng đến việc hoàn thành hướng dẫn. Làm vậy sẽ loại khỏi phép so sánh một phần tác động cần đo.

### 2.2. Trải nghiệm đối chứng và thay đổi

A phải là trải nghiệm đối chứng có thể nhận diện. B phải mô tả thay đổi thực sự:

- A: Hướng dẫn năm bước, trong đó hai thiết lập tùy chọn xuất hiện trước trình soạn thảo.
- B: Hướng dẫn ba bước, chuyển hai thiết lập tùy chọn sang thời điểm sau; các thiết lập vẫn truy cập được.
- Giữ nguyên nội dung bắt buộc về quyền riêng tư, điều khoản và các bước bảo vệ dữ liệu.

Một thay đổi có thể gồm nhiều chỉnh sửa nhỏ cùng phục vụ một cơ chế, nhưng không nên gộp những ý tưởng không liên quan. Nếu vừa rút gọn hướng dẫn, đổi giá và thay nguồn người dùng, kết quả khó giúp nhóm biết nên duy trì phần nào.

### 2.3. Cơ chế kỳ vọng

Cơ chế nối thay đổi với giá trị người dùng:

> Ít bước thiết lập trước khi viết → có ghi chú của riêng mình sớm hơn → có lý do quay lại sử dụng → tăng kích hoạt.

Đây là chuỗi giải thích để kiểm chứng, không phải kết quả được đảm bảo. Có thể số lần bắt đầu viết tăng nhưng số người quay lại không tăng. Khi đó, dữ liệu gợi ý thay đổi làm giảm trở ngại ban đầu nhưng chưa tạo thêm giá trị đủ bền.

Quy trình sau nối bản giả thuyết với quyết định, thay vì đi thẳng từ ý tưởng tới một tỷ lệ tăng:

```mermaid
flowchart TD
    A["Quan sát vấn đề người dùng"] --> B["Chốt đối tượng và thay đổi A/B"]
    B --> C["Viết cơ chế và chỉ số chính"]
    C --> D["Đặt giới hạn bảo vệ và hợp đồng đo"]
    D --> E["Chốt thiết kế rồi thu nhận dữ liệu"]
    E --> F{"Dữ liệu hợp lệ và đủ cửa sổ?"}
    F -->|Chưa| G["Điều tra hoặc chờ theo kế hoạch"]
    F -->|Có| H{"Chính đạt và bảo vệ đạt?"}
    H -->|Có| I["Cân nhắc triển khai có kiểm soát"]
    H -->|Không| J["Không mở rộng; học và sửa giả thuyết"]
```

### 2.4. Phân biệt mục tiêu sản phẩm và giả thuyết thống kê

“Muốn tăng ít nhất 3 điểm phần trăm” là mức cải thiện nhóm đánh giá đáng triển khai. Nó không tự động có nghĩa phép kiểm định đã chứng minh mức tăng ít nhất 3 điểm phần trăm.

Trong một thiết kế đơn giản, nhóm có thể kiểm tra liệu thay đổi khác 0 và có hướng tích cực, đồng thời xem ước lượng có đạt ngưỡng giá trị kinh doanh hay không. Nếu quyết định đòi hỏi bằng chứng rằng tác động thực sự vượt 3 điểm phần trăm, tiêu chí suy luận và cỡ mẫu phải được thiết kế cho yêu cầu đó từ trước.

Người quản lý sản phẩm cần diễn đạt yêu cầu quyết định; người phụ trách phân tích giúp chuyển yêu cầu thành thiết kế thống kê phù hợp. [Hướng dẫn trước thử nghiệm của Microsoft Research](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/) là nguồn đối chiếu cho việc chốt giả thuyết, hệ chỉ số và đơn vị phân bổ.

## 3. Chọn một chỉ số chính phản ánh giá trị cần kiểm chứng

**Chỉ số chính** là thước đo kết quả quyết định thắng lợi của giả thuyết. Nên chọn một chỉ số chính cho một quyết định thử nghiệm đơn giản. Nếu có nhiều kết quả chính thực sự cần thiết, phải nêu trước cách đánh giá kết hợp và xử lý việc kiểm định nhiều lần.

Một chỉ số chính tốt có các đặc điểm:

1. **Gần giá trị người dùng:** Phản ánh kết quả có ích, không chỉ thao tác dễ tạo ra.
2. **Liên quan đến cơ chế thay đổi:** Có lý do hợp lý để thay đổi ảnh hưởng đến nó.
3. **Đo được trong thời gian ra quyết định:** Dữ liệu xuất hiện đủ sớm nhưng không cắt ngắn đến mức chỉ còn đo bề mặt.
4. **Có định nghĩa ổn định:** Hai người dùng cùng dữ liệu phải tính ra cùng kết quả.
5. **Khó cải thiện bằng cách làm trải nghiệm xấu đi:** Ví dụ không ép người dùng bấm thêm để tạo lượt tương tác.

### Vì sao không mặc định chọn tỷ lệ bấm?

Với ứng dụng ghi chú, số lần bấm “Bắt đầu” là tín hiệu hữu ích để tìm hiểu hành vi. Nhưng nút lớn hơn, đặt bắt mắt hơn hoặc gây hiểu nhầm cũng có thể tạo thêm lượt bấm.

Nếu giá trị cần kiểm chứng là người dùng thực sự bắt đầu dùng sản phẩm, một kết quả gần hơn có thể là:

> Tài khoản đã tự lưu một ghi chú và mở lại ghi chú đó trong một phiên khác sau ít nhất 24 giờ, với cả hai hành động nằm trong bảy ngày đầu kể từ khi chia nhóm.

Đây vẫn là **chỉ báo thay thế** cho giá trị dài hạn, không phải bằng chứng chắc chắn về giữ chân hay doanh thu dài hạn. Nhóm phải giải thích vì sao nó phù hợp với giai đoạn hiện tại và giữ lại câu hỏi dài hạn cho theo dõi sau thử nghiệm.

### Tăng tương đối và điểm phần trăm

Nếu tỷ lệ kích hoạt của A là 20%:

- Tăng lên 23% tương ứng **tăng 3 điểm phần trăm**.
- Mức tăng tương đối là **(23% − 20%) / 20% = 15%**.

Viết “tăng 3%” là không đủ rõ. Nó có thể bị hiểu là tăng từ 20% lên 20,6%, hoặc từ 20% lên 23%. Trong bản giả thuyết, hãy viết cả đơn vị và cách hiểu.

## 4. Chỉ số bảo vệ: không thắng bằng cách tạo thiệt hại khác

**Chỉ số bảo vệ** là thước đo giới hạn những tác động không mong muốn. Chỉ số chính trả lời “có đạt kết quả cần thiết không?”, còn chỉ số bảo vệ trả lời “có phải trả một cái giá vượt mức chấp nhận không?”.

Chỉ số bảo vệ nên xuất phát từ rủi ro cụ thể của thay đổi.

| Rủi ro | Chỉ số có thể cân nhắc | Điều cần định nghĩa |
| --- | --- | --- |
| Rút gọn hướng dẫn khiến người dùng bối rối | Tỷ lệ tài khoản có yêu cầu hỗ trợ liên quan đến hướng dẫn | Cách gắn nhãn yêu cầu, khoảng thời gian, tài khoản trùng |
| Thay luồng làm tăng lỗi kỹ thuật | Tỷ lệ tài khoản gặp lỗi lưu | Những mã lỗi được tính, phạm vi phiên bản, mẫu số |
| Cải thiện chuyển đổi bằng giảm giá quá mạnh | Lợi nhuận đóng góp trên đơn vị được phân bổ | Thành phần chi phí, hoàn tiền, cửa sổ ghi nhận |
| Tăng số đơn nhưng làm hại chất lượng | Tỷ lệ đơn bị hủy hoặc trả lại | Cohort đơn, thời điểm chốt và độ trễ kết quả |

Không cần đưa tất cả chỉ số vào mọi thử nghiệm. Một danh sách dài nhưng không ai hiểu cách quyết định thường kém hữu ích hơn vài rủi ro quan trọng được đo rõ.

### 4.1. Ngưỡng suy giảm phải có đơn vị

“Yêu cầu hỗ trợ không tăng quá nhiều” không đủ để làm tiêu chí.

Một phát biểu rõ hơn:

> Mức tăng tỷ lệ tài khoản có yêu cầu hỗ trợ liên quan đến hướng dẫn trong 14 ngày không được vượt giới hạn 0,30 điểm phần trăm so với A.

Nếu tỷ lệ của A khoảng 0,40%, tăng thêm 0,30 điểm phần trăm sẽ thành khoảng 0,70%. Đây là mức tăng tương đối lớn. Nhóm phải xem cả số tài khoản bổ sung bị ảnh hưởng và khả năng xử lý hỗ trợ trước khi chấp nhận giới hạn. Không chọn ngưỡng chỉ vì ngưỡng đó dễ vượt qua về thống kê.

### 4.2. “Không có ý nghĩa thống kê” không đồng nghĩa “an toàn”

Nếu dữ liệu chưa đủ chính xác, một mức suy giảm đáng kể vẫn có thể chưa cho kết quả có ý nghĩa thống kê. Vì vậy, không dùng quy tắc:

> Chỉ số bảo vệ có p-value lớn, vậy thay đổi không gây hại.

Thay vào đó, xác định trước giới hạn tác hại và yêu cầu bằng chứng đủ chính xác để loại trừ mức tác hại vượt giới hạn ấy. Cách làm có thể dùng khoảng tin cậy hoặc một thiết kế không thua kém được thống nhất với người phụ trách thống kê.

Nếu khoảng bất định vẫn chứa mức thiệt hại không chấp nhận được, kết luận phù hợp là **chưa chứng minh được an toàn theo giới hạn đã chọn**.

### 4.3. Phân biệt giới hạn đánh đổi với sự cố phải dừng

Một mức tăng nhỏ trong yêu cầu hỗ trợ có thể là đánh đổi sản phẩm được cân nhắc. Sự cố mất dữ liệu hoặc lộ thông tin cần được xử lý theo quy trình sự cố, không được xem là chi phí có thể bỏ qua vì tỷ lệ kích hoạt tăng.

Đặt trước:

- Tín hiệu nào kích hoạt điều tra ngay.
- Ai có quyền tạm dừng hoặc khôi phục trải nghiệm A.
- Điều kiện nào cho phép tiếp tục.
- Cách bảo vệ người dùng trong khi chưa kết luận được nguyên nhân.

Việc dừng để bảo vệ người dùng khác với việc nhìn kết quả liên tục rồi dừng ngay khi chỉ số chính trông có lợi.

## 5. Tách chỉ số chính, bảo vệ, chẩn đoán và chất lượng dữ liệu

Bốn nhóm này phục vụ các câu hỏi khác nhau. Có thể đối chiếu cách phân nhóm với [hệ chỉ số của Microsoft ExP](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/):

| Nhóm | Câu hỏi | Ví dụ trong ứng dụng ghi chú |
| --- | --- | --- |
| Chính | Thay đổi có đạt kết quả sản phẩm cần kiểm chứng không? | Tỷ lệ kích hoạt bảy ngày |
| Bảo vệ | Có gây tác hại vượt giới hạn không? | Tỷ lệ yêu cầu hỗ trợ về hướng dẫn trong 14 ngày |
| Chẩn đoán | Vì sao kết quả có thể đã xảy ra? | Bỏ cuộc theo bước, thời gian đến lần lưu đầu tiên |
| Chất lượng dữ liệu | Phép so sánh có đáng tin không? | Phân bổ nhóm đúng kế hoạch, ghi nhận sự kiện đầy đủ, không đổi nhóm |

Chỉ số chẩn đoán giúp giải thích cơ chế và tìm ý tưởng tiếp theo. Nó không được âm thầm thay chỉ số chính sau khi kết quả chính không đạt.

Tỷ lệ phân bổ nhóm khác hẳn kế hoạch hoặc một nhánh bị thiếu dữ liệu không phải là “một tác dụng phụ có thể chấp nhận”. Đó là dấu hiệu tính hợp lệ của thử nghiệm có vấn đề. Nhóm cần điều tra trước khi ra quyết định từ số liệu kết quả.

Có thể phân tích thêm theo hệ điều hành hoặc nguồn đăng ký đã xác định trước. Những lát cắt tìm ra sau khi xem kết quả nên được ghi là khám phá, không trở thành bằng chứng xác nhận chỉ vì một nhóm con có con số đẹp.

## 6. Viết hợp đồng đo lường đủ để triển khai

Đặt tên chỉ số chưa đủ. Bản giả thuyết cần đi kèm định nghĩa đo lường mà sản phẩm, kỹ thuật và phân tích cùng hiểu.

### 6.1. Các trường tối thiểu

| Trường | Câu hỏi phải trả lời |
| --- | --- |
| Đơn vị phân bổ | Chia ngẫu nhiên theo tài khoản, thiết bị, phiên hay tổ chức? |
| Đơn vị phân tích | Một hàng kết quả đại diện cho ai hoặc cái gì? |
| Điều kiện tham gia | Ai đủ điều kiện, được xác định trước hay sau chia nhóm? |
| Điểm bắt đầu | Cửa sổ đo bắt đầu khi nào? |
| Tử số | Sự kiện nào làm một đơn vị được tính là đạt? |
| Mẫu số | Những đơn vị nào luôn được đưa vào phép tính? |
| Cửa sổ đo | Đo trong bao lâu, dùng múi giờ và quy ước thời gian nào? |
| Đếm trùng và định danh | Nhiều phiên, nhiều thiết bị và sự kiện gửi lại được xử lý thế nào? |
| Nguồn dữ liệu | Sự kiện hoặc bảng nào là nguồn chuẩn? |
| Hướng tốt và ngưỡng | Tăng hay giảm là tốt, đơn vị của ngưỡng là gì? |
| Dữ liệu đến trễ | Khi nào một cohort đủ trưởng thành và dữ liệu đủ để chốt? |

Nếu chia nhóm theo tài khoản nhưng tính mỗi phiên là một quan sát độc lập, những người dùng hoạt động nhiều sẽ có trọng số lớn hơn. Điều đó có thể làm sai câu hỏi ban đầu và làm sai ước lượng độ bất định.

Với sản phẩm cộng tác, thay đổi của một người còn có thể tác động đến người cùng nhóm. Khi đó cần xem xét phân bổ theo tổ chức hoặc nhóm và phân tích tương ứng. Không mặc định tài khoản là đơn vị phù hợp cho mọi sản phẩm.

### 6.2. Đừng để mẫu số che mất tác động

Giả sử B giúp nhiều người vượt qua bước hướng dẫn. Nếu chỉ tính kích hoạt trong số người hoàn thành hướng dẫn, hai nhóm được so sánh sau khi đã chịu ảnh hưởng của thay đổi.

Trong ví dụ này, phân tích chính giữ toàn bộ tài khoản đủ điều kiện đã được chia nhóm, kể cả người không quay lại hoặc không hoàn thành hướng dẫn. Cách nhìn theo nhóm được phân bổ này giúp giữ lại tác động tổng thể của chính sách đưa B cho tài khoản mới.

Tuy nhiên, thiếu sự kiện do hệ thống theo dõi hỏng không được tùy tiện xem là “người dùng không kích hoạt”. Cần phân biệt không có hành vi với không có dữ liệu đáng tin.

### 6.3. Không trộn cohort đã và chưa đủ thời gian

Nếu tài khoản A có đủ bảy ngày quan sát còn tài khoản B mới có hai ngày, tỷ lệ kích hoạt không thể so sánh công bằng.

Tại ngày chốt:

- Chỉ kết luận kết quả bảy ngày cho các tài khoản đã có đủ 168 giờ quan sát.
- Chỉ kết luận chỉ số hỗ trợ 14 ngày khi các tài khoản liên quan đã có đủ 336 giờ.
- Chờ thêm độ trễ thu thập đã thống nhất.
- Có thể xem tín hiệu sớm để vận hành, nhưng phải ghi rõ đó là số liệu chưa trưởng thành.

Thời gian thu nhận tài khoản, thời gian theo dõi kết quả và độ trễ dữ liệu là ba phần khác nhau. “Chạy thử nghiệm 14 ngày” không có nghĩa người tham gia vào ngày cuối đã có đủ 14 ngày theo dõi.

## 7. Ví dụ hoàn chỉnh: rút gọn hướng dẫn cho ứng dụng ghi chú

### 7.1. Bản giả thuyết trước khi chạy

**Vấn đề cần giải quyết:** Tài khoản mới phải đi qua các thiết lập tùy chọn trước khi có thể viết ghi chú đầu tiên. Nhóm muốn kiểm chứng liệu việc bắt đầu trải nghiệm thực tế sớm hơn có làm tăng kích hoạt hay không.

**Đối tượng:** Tài khoản cá nhân mới tự đăng ký, chưa từng đi qua hướng dẫn, dùng phiên bản hỗ trợ thử nghiệm. Loại tài khoản kiểm thử và nội bộ bằng tiêu chí có sẵn trước phân bổ.

**Đơn vị:** Chia ngẫu nhiên theo tài khoản, tỷ lệ dự kiến 50:50. Một tài khoản giữ nguyên nhánh giữa các phiên và thiết bị; phân tích chính ở cấp tài khoản.

**A:** Hướng dẫn năm bước hiện tại.

**B:** Hướng dẫn ba bước; chuyển hai thiết lập tùy chọn sang sau khi người dùng có thể bắt đầu viết. Không thay đổi giá, tính năng soạn thảo hoặc yêu cầu bảo vệ thông tin.

**Giả thuyết:**

> Với tài khoản mới đủ điều kiện, B sẽ tăng tỷ lệ kích hoạt bảy ngày so với A, do giảm thao tác trước khi người dùng lưu ghi chú của riêng mình. Nhóm coi mức tăng 3 điểm phần trăm là đủ giá trị để cân nhắc triển khai. Quyết định còn phụ thuộc độ bất định của kết quả, chỉ số hỗ trợ và các điều kiện an toàn đã chốt.

### 7.2. Định nghĩa chỉ số chính

**Tên:** Tỷ lệ kích hoạt bảy ngày.

**Tử số:** Số tài khoản thuộc mẫu số thỏa cả hai điều kiện:

1. Tự lưu thành công ít nhất một ghi chú không phải dữ liệu mẫu.
2. Mở lại chính ghi chú đó trong phiên khác, ít nhất 24 giờ sau lần lưu đầu, và trước khi hết 168 giờ kể từ lúc phân bổ.

**Mẫu số:** Toàn bộ tài khoản đủ điều kiện đã được phân bổ trong cohort phân tích và có đủ 168 giờ quan sát. Không loại tài khoản vì không hoàn thành hướng dẫn hoặc không quay lại.

**Công thức:** Tỷ lệ kích hoạt = số tài khoản kích hoạt / số tài khoản trong mẫu số.

**Nguồn đo dự kiến:** Nhật ký phân bổ tài khoản, bản ghi lưu thành công và sự kiện mở ghi chú. Dùng mã ghi chú và thời điểm để nối sự kiện, không thu thập nội dung ghi chú cho phép đo này.

**Quy tắc bổ sung:** Khử trùng sự kiện gửi lại; dùng thời gian chuẩn UTC; kiểm tra tính nhất quán của định danh phiên, ghi chú và tài khoản. Nếu dữ liệu đến trễ, chốt sau khoảng đệm được thống nhất trước.

**Mức nền giả định:** 20%. Đây là đầu vào lập kế hoạch, không thay thế số đo thực tế của nhóm đối chứng.

**Mức cải thiện mong muốn:** +3 điểm phần trăm, tương ứng khoảng 23% nếu đối chứng thực tế là 20%.

### 7.3. Định nghĩa chỉ số bảo vệ

**Tên:** Tỷ lệ tài khoản có yêu cầu hỗ trợ liên quan đến hướng dẫn trong 14 ngày.

**Tử số:** Số tài khoản thuộc mẫu số có ít nhất một yêu cầu hỗ trợ được phân loại là liên quan đến luồng hướng dẫn, phát sinh trong 336 giờ từ lúc phân bổ.

**Mẫu số:** Toàn bộ tài khoản đủ điều kiện đã được phân bổ trong cohort phân tích, có đủ 336 giờ quan sát.

**Quy tắc đếm:** Nhiều yêu cầu của cùng tài khoản chỉ tính một lần. Dùng cùng cách phân loại ở A và B. Không thay đổi cách gắn nhãn theo nhánh để làm đẹp kết quả.

**Hướng tốt:** Thấp hơn là tốt hơn.

**Giới hạn suy giảm:** Mức tăng B − A phải được loại trừ khỏi vùng từ +0,30 điểm phần trăm trở lên bằng tiêu chí độ bất định đã chọn. Giới hạn này là giả định học tập, không phải ngưỡng nên sao chép sang sản phẩm khác.

**Điều kiện an toàn riêng:** Sự cố mất dữ liệu hoặc xâm phạm thông tin phải được điều tra và có thể tạm dừng theo quy trình sự cố, bất kể chỉ số chính tốt đến đâu.

### 7.4. Các tín hiệu hỗ trợ giải thích

- Tỷ lệ đi đến trình soạn thảo.
- Tỷ lệ lưu ghi chú đầu tiên.
- Thời gian đến lần lưu đầu tiên.
- Tỷ lệ mở lại ghi chú sau lần lưu.
- Lỗi ghi nhận sự kiện và tình trạng phân bổ nhóm.

Trong đó, các thước đo hành vi là chỉ số chẩn đoán; tình trạng ghi nhận và phân bổ là kiểm tra dữ liệu. Chúng không tạo thêm các đường tắt để tuyên bố thử nghiệm thắng.

### 7.5. Quy tắc quyết định được ghi trước

Ví dụ này dùng quy tắc minh họa sau:

1. Chỉ kết luận khi thiết kế phân bổ và dữ liệu vượt kiểm tra hợp lệ.
2. Thu nhận đủ cỡ mẫu đã lập kế hoạch và theo dõi đủ cửa sổ dài nhất. Cỡ mẫu phải xét cả chỉ số chính lẫn yêu cầu kiểm chứng chỉ số bảo vệ; không chỉ chọn theo một chỉ số dễ đo.
3. Chỉ số chính có ước lượng tăng ít nhất 3 điểm phần trăm và khoảng tin cậy 95% của chênh lệch B − A nằm hoàn toàn trên 0.
4. Cận trên khoảng tin cậy 95% của chênh lệch tỷ lệ hỗ trợ B − A nhỏ hơn +0,30 điểm phần trăm.
5. Không có sự cố an toàn chưa xử lý cản trở triển khai.

Đây là quy tắc sản phẩm kết hợp mức cải thiện ước lượng và bằng chứng về hướng tác động. Nó **không chứng minh mức tăng thực sự ít nhất 3 điểm phần trăm**. Nếu cần cam kết đó, phải đổi tiêu chí và lập kế hoạch lại trước khi chạy.

Việc dùng các khoảng tin cậy trong ví dụ nhằm minh họa cách đọc quyết định. Thiết kế thực tế cần thống nhất phương pháp ước lượng, mức sai lầm chấp nhận được và cách xử lý nếu có nhiều chỉ số hoặc nhiều lần xem kết quả.

### 7.6. Phân tích thiết kế và tiêu chí nghiệm thu bản đo

Bản giả thuyết, hai định nghĩa chỉ số và năm quy tắc ở trên là **sản phẩm bàn giao mẫu** của PM cho kỹ thuật và phân tích. Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Giữ tài khoản làm đơn vị xuyên suốt:** Một người mở nhiều phiên không có thêm trọng số; nhánh giữ ổn định giữa thiết bị giúp trải nghiệm và phép đo không bị lẫn A/B.
2. **Đo lưu rồi mở lại, không chỉ bấm bắt đầu:** Kết quả gắn với việc sử dụng ghi chú của chính mình; các bước bấm chỉ giúp chẩn đoán cơ chế. Vì đây vẫn là chỉ báo ngắn hạn, không hứa hẹn doanh thu dài hạn từ phép đo này.
3. **Bảo vệ có cửa sổ dài hơn:** Yêu cầu hỗ trợ có thể xuất hiện sau ngày thứ bảy. Bản kết luận cuối dùng cùng cohort thu nhận đã đủ 336 giờ cho cả hai nhánh, không chốt thắng ở ngày thứ bảy chỉ vì kích hoạt đã trưởng thành.

Để kiểm thử cách tính trong ví dụ, quy ước thời gian hành vi là khoảng nửa kín: chính từ lúc phân bổ đến trước giờ thứ 168; bảo vệ đến trước giờ thứ 336. Mở lại phải cách lần lưu đầu ít nhất 24 giờ và thuộc phiên khác. Khoảng đệm chốt dữ liệu minh họa là 24 giờ sau khi tài khoản cuối cohort đủ 336 giờ; sự kiện đến trong đệm chỉ được tính khi **thời điểm hành vi** vẫn nằm trong cửa sổ. Không kéo dài cửa sổ hành vi thêm 24 giờ.

| Given — Điều kiện | When — Tình huống | Then — Kết quả nghiệm thu |
| --- | --- | --- |
| Tài khoản đủ điều kiện đã phân bổ, dữ liệu đầy đủ | Không hoàn tất hướng dẫn và không quay lại | Giữ trong mẫu số; không tính kích hoạt vì chưa đạt hành vi |
| Lưu ghi chú thật ở giờ 1, phiên thứ hai mở cùng ghi chú | Mở ở giờ 25, rồi sự kiện mở được gửi lại | Tính kích hoạt đúng một tài khoản: đủ 24 giờ, dưới 168 giờ và đã khử trùng |
| Lưu ở giờ 144 | Mở lần đầu ở đúng giờ 168 | Không tính kích hoạt vì mốc cuối bị loại; tránh hai hệ thống diễn giải khác nhau |
| Hệ thống thiếu sự kiện của một nhánh | Báo cáo kích hoạt nhánh đó giảm | Chưa kết luận tác động sản phẩm; điều tra phép đo, không gán dữ liệu thiếu thành hành vi không kích hoạt |
| Chỉ số chính có vẻ đạt | Có sự cố mất ghi chú chưa xử lý | Kích hoạt quy trình sự cố, tạm dừng theo người có thẩm quyền; chưa triển khai dù chỉ số đẹp |

Các nhánh biên này là kiểm thử **hợp đồng đo và luật quyết định**, không phải bằng chứng thử nghiệm đã thành công.

## 8. Đọc kết quả mà không đổi luật giữa chừng

Giả sử mỗi nhánh có 10.000 tài khoản đã đủ 14 ngày theo dõi, dữ liệu hợp lệ và đã đáp ứng kế hoạch thu nhận mẫu. Con số 10.000 ở đây chỉ phục vụ minh họa, không phải khuyến nghị cỡ mẫu.

| Chỉ số | A | B | Chênh lệch B − A |
| --- | --- | --- | --- |
| Kích hoạt bảy ngày | 2.000 / 10.000 = 20,0% | 2.350 / 10.000 = 23,5% | +3,5 điểm phần trăm |
| Yêu cầu hỗ trợ về hướng dẫn trong 14 ngày | 40 / 10.000 = 0,40% | 48 / 10.000 = 0,48% | +0,08 điểm phần trăm |

Mức tăng tương đối của kích hoạt là 3,5 / 20,0 = **17,5%**. Con số +3,5 điểm phần trăm và mức tăng tương đối 17,5% diễn tả cùng một thay đổi theo hai cách.

Để minh họa, giả sử phương pháp phân tích đã chọn cho khoảng tin cậy 95% của chênh lệch kích hoạt xấp xỉ **[+2,4; +4,6] điểm phần trăm**, và của chênh lệch hỗ trợ xấp xỉ **[−0,10; +0,26] điểm phần trăm**.

Khoảng tin cậy cho chênh lệch hai tỷ lệ phải được tính theo phương pháp đã chốt; không lấy hai khoảng của từng nhánh rồi tùy tiện trừ hai đầu mút. [Tài liệu NIST về chênh lệch tỷ lệ](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm) trình bày các phương pháp khác nhau và lưu ý hạn chế của xấp xỉ chuẩn. Bài này dùng khoảng đã cho để luyện quyết định, không yêu cầu tự chọn một công thức thống kê.

Theo quy tắc đã ghi:

- Kích hoạt có ước lượng +3,5, vượt ngưỡng +3 và khoảng tin cậy nằm trên 0.
- Cận trên của mức tăng yêu cầu hỗ trợ là +0,26, thấp hơn giới hạn +0,30.
- Nếu kiểm tra dữ liệu và điều kiện an toàn đều đạt, kết quả đủ để cân nhắc triển khai có kiểm soát theo kế hoạch.

Không được diễn đạt thành “B chắc chắn tăng tối thiểu 3 điểm phần trăm”, vì khoảng minh họa vẫn chứa các mức tăng dưới 3. Cũng không nói “không tăng hỗ trợ”, vì ước lượng hỗ trợ thực tế tăng 0,08 điểm phần trăm. Điều được đáp ứng là yêu cầu về giới hạn suy giảm đã chọn.

### Những kết quả khác cần phản ứng khác nhau

| Tình huống | Cách hiểu | Hướng xử lý |
| --- | --- | --- |
| Chỉ số chính tốt, bảo vệ vượt giới hạn rõ ràng | Lợi ích đi kèm tác hại không chấp nhận | Không mở rộng nguyên trạng; xác định và sửa nguồn tác hại |
| Chỉ số chính tốt, bảo vệ còn quá bất định | Chưa đủ bằng chứng về an toàn | Chưa coi là thắng; xử lý theo kế hoạch thu nhận hoặc thiết kế phép thử tiếp theo |
| Chỉ số chính chưa rõ, chỉ số bấm tốt | Có tín hiệu hành vi nhưng chưa đạt mục tiêu | Dùng để học cơ chế, không đổi chỉ số chính sau khi xem kết quả |
| Chỉ số chính gần 0 với ước lượng đủ chính xác | Thay đổi khó tạo lợi ích đáng kể trong phạm vi thử | Cân nhắc dừng hoặc đổi giả thuyết |
| Dữ liệu phân bổ hoặc theo dõi lỗi | Chưa có phép so sánh đáng tin | Điều tra và sửa phép đo trước khi kết luận sản phẩm |

Nếu kế hoạch ban đầu không cho phép dừng sớm theo hiệu quả, đừng liên tục nhìn kết quả rồi kết thúc đúng lúc thuận lợi. Muốn ra quyết định nhiều lần trong khi đang chạy cần thiết kế phân tích tuần tự phù hợp từ trước.

“Chưa rõ” không phải lý do tự động kéo dài mãi đến khi xuất hiện kết quả mong muốn. Kế hoạch nên nêu trước điểm kết thúc, cách xử lý thiếu dữ liệu hoặc thiếu độ chính xác, và điều kiện cần một thử nghiệm mới.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Viết “đổi giao diện để tăng tương tác” | Thiếu đối tượng, giá trị và cửa sổ đo nên mọi kết quả đều có thể được diễn giải là thắng | Ghi rõ ai được thử, thay đổi gì, vì sao có tác dụng, chỉ số nào trong bao lâu. Sai: “tăng tương tác”; đúng: “tăng tỷ lệ tài khoản mới lưu rồi mở lại ghi chú trong bảy ngày” |
| Chọn chỉ số chỉ vì dễ tăng, như lượt bấm hoặc thời gian dùng | Người dùng có thể bấm nhiều vì bị thêm bước hoặc ở lâu vì khó tìm chức năng; số đẹp không chứng minh giá trị | Hỏi “người dùng làm được việc gì tốt hơn?”. Đưa lượt bấm về chẩn đoán và chọn kết quả có ích làm chỉ số chính |
| Chọn chỉ số thắng sau khi đã thấy kết quả | Một trong nhiều chỉ số có thể tốt do ngẫu nhiên; đổi chỉ số chính làm mất tính xác nhận | Ghi trước chỉ số chính, bảo vệ và phân tích dự kiến. Đưa phát hiện sau thử nghiệm sang giả thuyết mới thay vì sửa luật cũ |
| Đặt ngưỡng “không giảm quá 10%” mà không giải thích | Không rõ phần trăm tương đối hay điểm phần trăm; có thể che giấu thiệt hại lớn | Ghi đơn vị, hướng B − A, cơ sở chấp nhận và quy đổi ra số tài khoản bị ảnh hưởng; thống nhất với người chịu trách nhiệm vận hành, kinh doanh |
| Chỉ so sánh người bấm nút mới hoặc hoàn tất hướng dẫn | Mẫu số đã chịu ảnh hưởng của B, có thể loại chính những người bị thay đổi làm bỏ cuộc và che tác động tổng thể | Dùng tập xác định theo thiết kế phân bổ cho phân tích chính. Phân tích sau hành vi chỉ là bổ sung, không thay thế mẫu số chính |
| Từ kích hoạt bảy ngày tăng suy ra giữ chân hoặc doanh thu dài hạn tăng | Nhầm chỉ báo thay thế với kết quả cuối; quyết định đầu tư dựa trên điều chưa đo | Giới hạn câu kết luận ở kích hoạt bảy ngày và lập kế hoạch theo dõi dài hạn khi quyết định tiếp theo cần điều đó |

## Bài thực hành

Các bài độc lập và dùng dữ kiện giả định riêng; không cộng dồn số liệu giữa các bài. “Điểm phần trăm” được viết đầy đủ để tránh nhầm với phần trăm tương đối.

### Bài 1 — Viết dự đoán và đổi đơn vị

**Đầu vào:** Một ứng dụng đọc tài liệu có 30% tài khoản mới lưu ít nhất một tài liệu trong 72 giờ đầu từ phân bổ. A yêu cầu chọn ba chủ đề trước khi đọc; B cho đọc ngay và chọn chủ đề sau. Nhóm kỳ vọng giảm trở ngại ban đầu, coi +1,5 điểm phần trăm là đáng ưu tiên. Rủi ro là đề xuất không phù hợp; tỷ lệ tài khoản ẩn ít nhất một đề xuất trong 72 giờ không được tăng đến mức +0,50 điểm phần trăm theo tiêu chí bất định sẽ chốt trước.

**Đầu ra:** Viết giả thuyết 2–3 câu đủ đối tượng, A/B, cơ chế, chỉ số chính, cửa sổ và bảo vệ. Tính tỷ lệ mục tiêu nếu A thực tế là 30%, và mức tăng tương đối tương ứng. Không tuyên bố B đã đạt mục tiêu.

### Bài 2 — Chốt mẫu số và xử lý mốc biên

**Đầu vào:** Phân bổ theo tài khoản ở giờ 0; mọi tài khoản dưới đây đủ điều kiện từ trước. Kích hoạt cần tự lưu ghi chú thật rồi mở cùng ghi chú trong phiên khác, cách lần lưu ít nhất 24 giờ, với cả hai hành động trong [0; 168) giờ. Dữ liệu đầy đủ; “tuổi” là số giờ từ phân bổ tại thời điểm chốt.

| Tài khoản | Tuổi | Lần lưu đầu | Mở lại trong phiên khác |
| --- | --- | --- | --- |
| U1 | 200 giờ | Giờ 1 | Giờ 25, sự kiện gửi lại hai lần |
| U2 | 200 giờ | Giờ 144 | Đúng giờ 168 |
| U3 | 200 giờ | Không có | Không có; chưa hoàn tất hướng dẫn |
| U4 | 100 giờ | Giờ 2 | Giờ 30 |
| U5 | 200 giờ | Giờ 4 | Giờ 20 |

**Đầu ra:** Chọn tài khoản trong mẫu số và tử số của cohort đã đủ 168 giờ, tính tỷ lệ kích hoạt, giải thích từng trường hợp bị loại hoặc chưa đạt. Nêu cách xử lý U4 ở lần chốt sau mà không thay điều kiện cửa sổ.

### Bài 3 — Đọc kết quả khi bảo vệ còn bất định

**Đầu vào:** Một thử nghiệm tìm kiếm đã đủ mẫu, đủ cửa sổ, dữ liệu hợp lệ, không có sự cố. Luật ghi trước: tỷ lệ tìm được tài liệu rồi lưu trong bảy ngày tăng ước lượng ít nhất +2 điểm phần trăm, khoảng tin cậy 95% của B − A nằm hoàn toàn trên 0; cận trên khoảng tin cậy 95% của chênh lệch tỷ lệ tài khoản báo kết quả không phù hợp phải dưới +0,20 điểm phần trăm. Kết quả chính là A = 25%, B = 27,2%, khoảng [+1,1; +3,3] điểm phần trăm. Bảo vệ tăng +0,05 điểm phần trăm, khoảng [−0,16; +0,26] điểm phần trăm. Kế hoạch thu nhận đã kết thúc, không cho phép kéo dài tùy kết quả.

**Đầu ra:** Đánh giá từng điều kiện; viết kết luận 2–3 câu có thể gửi nhóm; chọn bước tiếp theo mà không đổi ngưỡng bảo vệ hoặc thu nhận thêm vô hạn. Phân biệt “chưa đủ bằng chứng an toàn” với “đã chứng minh gây hại vượt giới hạn”.

### Bài 4 — Viết bản giả thuyết để giao cho nhóm

**Đầu vào:**

Một công cụ lập kế hoạch cá nhân đang yêu cầu người đăng ký mới chọn một trong nhiều mẫu kế hoạch trước khi bắt đầu. Phỏng vấn gợi ý một số người chưa biết mẫu nào phù hợp và muốn lập kế hoạch riêng trước.

Nhóm đề xuất B: cho phép bắt đầu bằng kế hoạch trống và giới thiệu mẫu sau. A giữ nguyên trải nghiệm hiện tại.

Dữ kiện giả định:

- Đơn vị dự kiến phân bổ là tài khoản mới tự đăng ký.
- Tỷ lệ tài khoản tự tạo kế hoạch và hoàn thành ít nhất một công việc trong bảy ngày hiện khoảng 25%.
- Nhóm muốn mức cải thiện ít nhất 2 điểm phần trăm để thay đổi đáng ưu tiên.
- Rủi ro chính là người dùng không biết cấu trúc kế hoạch, dẫn đến thêm yêu cầu trợ giúp.
- Nhóm hỗ trợ chấp nhận mức tăng tối đa 0,20 điểm phần trăm trong tỷ lệ tài khoản có yêu cầu trợ giúp về thiết lập trong 14 ngày.

**Đầu ra:**

1. Một giả thuyết có đối tượng, thay đổi, cơ chế, kết quả và cửa sổ đo.
2. Định nghĩa chỉ số chính gồm tử số, mẫu số, điểm bắt đầu và quy tắc đếm.
3. Một chỉ số bảo vệ có giới hạn suy giảm rõ ràng.
4. Hai chỉ số chẩn đoán, nhưng không dùng chúng thay tiêu chí thành công.
5. Các điều kiện cần chốt trước khi thu nhận mẫu.

Không cần tính cỡ mẫu vì đề chưa cung cấp đủ đầu vào về thiết kế và độ chính xác mong muốn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Với tài khoản mới đủ điều kiện, B cho đọc ngay thay vì buộc chọn ba chủ đề như A sẽ tăng tỷ lệ lưu ít nhất một tài liệu trong 72 giờ, do giảm trở ngại trước khi đọc. Nhóm coi +1,5 điểm phần trăm là đáng ưu tiên và chỉ cân nhắc triển khai nếu dữ liệu hợp lệ, kết quả chính đáp ứng luật phân tích và chỉ số ẩn đề xuất loại trừ mức tăng từ +0,50 điểm phần trăm trở lên theo tiêu chí đã chốt. Nếu A thực tế 30%, mục tiêu là 31,5%, tăng tương đối 1,5 / 30 = **5%**, không phải 1,5%. Đây là dự đoán, chưa phải kết quả.

**Bài 2.** Mẫu số gồm U1, U2, U3, U5: bốn tài khoản đã đủ 168 giờ. Tử số chỉ U1: mở sau đúng 24 giờ, trước 168 giờ; gửi lại sự kiện vẫn chỉ đếm một tài khoản. U2 mở ở mốc cuối nên không đạt; U3 không có hành vi nhưng dữ liệu đầy đủ nên vẫn trong mẫu số; U5 mới cách lần lưu 16 giờ nên không đạt. U4 chưa đủ cửa sổ dù đã có hành vi phù hợp, tạm chưa đưa vào cohort trưởng thành. Tỷ lệ là **1 / 4 = 25%**. Ở lần chốt sau khi U4 đủ 168 giờ và dữ liệu đã về đủ, đưa U4 vào theo quy tắc đã định; chỉ xét hành vi trong [0; 168), không mở thêm cửa sổ vì chốt muộn.

**Bài 3.** Chính đạt: 27,2% − 25% = +2,2 điểm phần trăm, vượt +2 và cận dưới +1,1 > 0. Bảo vệ chưa đạt: cận trên +0,26 không dưới +0,20, dù ước lượng chỉ +0,05. Kết luận gửi nhóm: “Kết quả chính đáp ứng luật ghi trước, nhưng bảo vệ chưa loại trừ mức suy giảm vượt giới hạn nên chưa đủ cơ sở triển khai. Kết quả cũng chưa chứng minh tác hại vượt giới hạn, vì khoảng còn chứa cả 0 và mức tăng nhỏ.” Giữ nguyên luật, phân tích chẩn đoán để tìm rủi ro và thiết kế phép thử mới nếu cần độ chính xác cao hơn; không đổi ngưỡng hoặc tùy tiện nối thêm mẫu cho thử nghiệm đã kết thúc.

**Bài 4 — Giả thuyết tham khảo:**

> Với tài khoản mới tự đăng ký, cho phép bắt đầu bằng kế hoạch trống thay vì buộc chọn mẫu sẽ làm tăng tỷ lệ tạo kế hoạch và hoàn thành ít nhất một công việc trong bảy ngày, do giảm khó khăn lựa chọn trước khi trải nghiệm sản phẩm. Nhóm coi mức tăng 2 điểm phần trăm là đáng ưu tiên và chỉ cân nhắc triển khai nếu tỷ lệ yêu cầu trợ giúp về thiết lập trong 14 ngày không suy giảm vượt giới hạn 0,20 điểm phần trăm theo tiêu chí phân tích đã thống nhất.

**Chỉ số chính:** Tử số là tài khoản tự tạo một kế hoạch và hoàn thành ít nhất một công việc do họ tạo trong kế hoạch đó, trong 168 giờ từ lúc phân bổ. Mẫu số là toàn bộ tài khoản đủ điều kiện đã phân bổ trong cohort có đủ 168 giờ theo dõi. Mỗi tài khoản chỉ tính một lần, dù tạo nhiều kế hoạch.

**Chỉ số bảo vệ:** Số tài khoản có ít nhất một yêu cầu trợ giúp về thiết lập trong 336 giờ chia cho toàn bộ tài khoản đủ điều kiện đã phân bổ có đủ thời gian theo dõi. Chênh lệch B − A được so với giới hạn +0,20 điểm phần trăm bằng phương pháp đã chọn.

**Chẩn đoán:** Thời gian đến khi tạo kế hoạch đầu tiên; tỷ lệ tạo công việc đầu tiên. Hai chỉ số này giúp xem trở ngại nằm ở lựa chọn ban đầu hay sử dụng kế hoạch.

**Mức cải thiện:** Nếu đối chứng thực tế là 25%, mục tiêu 27% tương ứng tăng 2 điểm phần trăm, hay tăng tương đối 8%. Chưa có kết quả thử nghiệm nên không viết rằng B đã đạt mục tiêu.

**Điều kiện còn cần chốt:** Nguồn sự kiện, quy tắc nhận diện tài khoản nội bộ, cách phân loại yêu cầu trợ giúp, định danh ổn định, phương pháp thống kê, cỡ mẫu, thời gian thu nhận, độ trễ dữ liệu và điều kiện dừng an toàn.

Cần bổ sung luật phân tích trước khi chạy: ví dụ chỉ cân nhắc triển khai nếu ước lượng chính ≥ +2 điểm phần trăm, khoảng tin cậy 95% của chênh lệch chính nằm trên 0, cận trên khoảng tin cậy 95% của chênh lệch trợ giúp dưới +0,20 điểm phần trăm và không còn sự cố cản trở triển khai. Đây là một lựa chọn minh họa, cần chốt với phân tích; nó không chứng minh tác động thật tối thiểu +2. Định nghĩa các trường này ngăn việc hai người đo cùng dữ liệu nhưng chốt hai quyết định khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Quan sát “người dùng rời đi ở bước chọn mẫu” khác gì với kết luận rằng bước đó gây ra rời đi?
2. Vì sao chỉ số chẩn đoán tốt không tự thay được chỉ số chính chưa đạt?
3. Khoảng tin cậy của chỉ số bảo vệ chứa cả 0 và mức tác hại vượt giới hạn cho phép nói điều gì, và chưa cho phép nói điều gì?
4. Vì sao một tài khoản không quay lại vẫn có thể thuộc mẫu số, còn dữ liệu theo dõi bị hỏng lại cần xử lý khác?
5. Cửa sổ bảy ngày, thời gian thu nhận và độ trễ dữ liệu khác nhau thế nào?
6. Nếu sản phẩm cộng tác khiến thay đổi của một người ảnh hưởng đồng đội, vì sao phân bổ theo từng tài khoản có thể không phù hợp?

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Quan sát chưa xác nhận nguyên nhân.** Người rời đi có thể gặp lỗi, chưa có nhu cầu hoặc đến từ nguồn khác; cần giả thuyết có thể bác bỏ và thiết kế so sánh hợp lệ để kiểm chứng tác động của thay đổi.
2. **Hai nhóm chỉ số có vai trò khác nhau.** Chẩn đoán giải thích cơ chế; chọn nó làm tiêu chí thắng sau khi xem số dễ lựa kết quả thuận lợi do ngẫu nhiên. Phát hiện mới cần trở thành giả thuyết cho phép thử tiếp theo.
3. **Chưa loại trừ được tác hại không chấp nhận**, nên chưa đạt bảo vệ. Cũng chưa chứng minh có hại vượt giới hạn, và không được suy “không khác 0 rõ ràng” thành “an toàn”, vì độ bất định vẫn quá rộng.
4. **Không có hành vi khác với không quan sát được hành vi.** Với dữ liệu đầy đủ, không quay lại là một kết quả cần giữ trong tập phân bổ. Khi ghi nhận bị hỏng, gán bằng 0 có thể tạo chênh lệch giả giữa A/B; phải điều tra theo kế hoạch chất lượng dữ liệu.
5. **Cửa sổ gắn với từng tài khoản**, chẳng hạn 168 giờ từ phân bổ. Thu nhận là khoảng thời gian có thêm tài khoản tham gia; độ trễ là thời gian chờ sự kiện đã phát sinh được ghi nhận. Kết thúc thu nhận chưa có nghĩa tài khoản cuối đã đủ cửa sổ; đệm dữ liệu không kéo dài cửa sổ hành vi.
6. **Tác động có thể lan giữa hai nhánh**, làm phép so sánh theo tài khoản không còn trả đúng câu hỏi dự kiến. Cần cân nhắc phân bổ theo nhóm hoặc tổ chức, đồng thời điều chỉnh cách phân tích và tính mẫu theo cấu trúc cụm.

</details>

## Checklist nghiệm thu

- [ ] Giả thuyết nêu đối tượng đủ điều kiện với tiêu chí xác định trước phân bổ.
- [ ] A và B mô tả thay đổi đủ cụ thể; không gộp đổi giá hay thay nguồn thu hút không liên quan.
- [ ] Cơ chế nối thay đổi với giá trị người dùng có thể được dữ liệu ủng hộ hoặc bác bỏ.
- [ ] Chỉ số chính có tử số, mẫu số, đơn vị và quy tắc khử trùng để hai người tính ra cùng kết quả.
- [ ] Cửa sổ đo có điểm bắt đầu, mốc cuối được tính hay loại, múi giờ và đệm dữ liệu rõ ràng.
- [ ] Mẫu số chính không lọc theo hành vi bị A/B tác động; tài khoản chưa trưởng thành được xử lý cùng luật ở hai nhánh.
- [ ] Chỉ số bảo vệ gắn với rủi ro cụ thể; hướng chênh lệch, đơn vị và cơ sở ngưỡng suy giảm được ghi rõ.
- [ ] Luật quyết định xét độ bất định của chính lẫn bảo vệ, phân biệt ngưỡng sản phẩm với điều đã chứng minh thống kê.
- [ ] Kiểm tra dữ liệu phân bổ và sự kiện được đặt trước kết luận; không biến thiếu dữ liệu thành không có hành vi.
- [ ] Cỡ mẫu, lịch thu nhận, điểm chốt và luật dừng được chốt trước; không dừng sớm chỉ vì kết quả đẹp.
- [ ] Tình huống trùng sự kiện, đúng mốc cuối và khác phiên/thiết bị đã có tiêu chí nghiệm thu.
- [ ] Sự cố mất hoặc lộ dữ liệu có người chịu trách nhiệm tạm dừng, điều tra và điều kiện tiếp tục; không bị chỉ số chính lấn át.

## Kết luận

Bản giả thuyết tốt giúp cả nhóm thống nhất quyết định trước khi nhìn thấy dữ liệu:

- Thay đổi phải gắn với một vấn đề người dùng và một cơ chế có thể kiểm chứng.
- Chỉ số chính phản ánh kết quả cần đạt, có định nghĩa đo lường và mức cải thiện rõ ràng.
- Chỉ số bảo vệ giới hạn những tác hại không chấp nhận, thay vì chỉ được xem khi thuận tiện.
- Kết quả chỉ có ý nghĩa khi dữ liệu hợp lệ, cửa sổ theo dõi đầy đủ và quy tắc quyết định không bị đổi sau khi xem số.

Viết rõ những điều này trước khi xây dựng và chạy thử nghiệm giúp quản lý sản phẩm ưu tiên đúng việc, trao đổi chính xác với kỹ thuật và phân tích, đồng thời dùng kết quả để điều chỉnh lộ trình thay vì chỉ tìm một lý do bảo vệ ý tưởng ban đầu.

## Tài liệu tham khảo

1. [Microsoft Research — Patterns of Trustworthy Experimentation: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/)
   - Tra cứu cách viết giả thuyết có thể kiểm chứng, chọn hệ chỉ số và đơn vị phân bổ trước thử nghiệm.
2. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)
   - Tra cứu phân biệt chỉ số kết quả, bảo vệ, chẩn đoán, chất lượng dữ liệu và lưu ý khi xem kết quả nhiều lần.
3. [NIST Dataplot — Difference of Proportions Confidence Interval](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm)
   - Tra cứu khoảng tin cậy của chênh lệch hai tỷ lệ và hạn chế của một số phương pháp xấp xỉ; không coi các phương pháp là thay thế tùy ý sau khi xem số.

Các ngưỡng, dữ kiện và bộ kết quả trong bài là ví dụ học tập riêng, không phải số liệu được trích từ các nguồn trên.
