# Đề xuất tiêu chí thành công trước khi lựa chọn giải pháp

> **Trọng tâm bài học:** Chuyển vấn đề của người dùng thành tiêu chí thành công có kết quả, cách đo và quy tắc quyết định trước khi chọn phương án. **Nguyên tắc cốt lõi:** Đo sự cải thiện công việc của người dùng, không lấy việc phát hành hoặc sử dụng một tính năng làm bằng chứng thay thế, và không đánh đổi các điều kiện bảo vệ đã thống nhất để làm đẹp kết quả.

## Mục tiêu học tập

- Phân biệt kết quả cho người dùng, đầu ra, chỉ số sử dụng và điều kiện nghiệm thu tính năng.
- Soạn tiêu chí trung lập với giải pháp, có đối tượng, mốc ban đầu, mức đích đề xuất và thời gian đánh giá.
- Định nghĩa tử số, mẫu số, ngoại lệ, dữ liệu thiếu và cách đối chiếu để hai người đo có thể tính nhất quán.
- Tính tỷ lệ, điểm phần trăm và mức tăng tương đối; phát hiện khi số gộp che giấu nhóm bị ảnh hưởng bất lợi.
- Áp dụng điều kiện bảo vệ và chất lượng bằng chứng để đề xuất tiếp tục, điều chỉnh hoặc chưa kết luận.

## 1. Chốt điều gì cần thay đổi trước khi bàn làm gì

Trong quản lý sản phẩm, một vấn đề có thể dẫn đến nhiều giải pháp: sửa quy trình, cung cấp hướng dẫn, thay đổi cách trình bày thông tin, tự động hóa một bước hoặc xây dựng tính năng mới. Nếu nhóm chọn giải pháp trước rồi mới tìm số liệu chứng minh, tiêu chí thành công rất dễ trở thành “đã phát hành”, “có người bấm” hoặc “được phản hồi tích cực”. Những dấu hiệu đó chưa trả lời được câu hỏi quan trọng: **vấn đề của người dùng đã được cải thiện đến mức đáng để đầu tư hay chưa?**

Đề xuất tiêu chí thành công là diễn đạt trước sự thay đổi mong muốn, cách nhận biết thay đổi đó, mức cải thiện đủ có ý nghĩa và những đánh đổi không được phép xảy ra. Công việc này nối việc xác định vấn đề với kiểm chứng giả thuyết, ưu tiên, lập lộ trình và đánh giá sau ra mắt.

Ví dụ, với vấn đề “người nhận ca không biết việc nào còn dang dở”, các câu sau có ý nghĩa khác nhau:

| Phát biểu | Thực chất | Hạn chế |
|---|---|---|
| Phát hành bảng bàn giao ca trong tháng này | Đầu ra và mốc giao hàng | Có thể phát hành đúng hạn nhưng việc vẫn bị bỏ sót |
| Có 1.000 lượt mở bảng bàn giao | Hoạt động sử dụng | Chưa biết người mở có hiểu hoặc làm đúng việc không |
| Người nhận ca xác định được việc ưu tiên cần xử lý, người phụ trách và thời hạn | Kết quả cho người dùng | Đúng hướng nhưng còn thiếu cách đo và ngưỡng |
| Trong phạm vi thử nghiệm đã thống nhất, ít nhất 90% lượt bàn giao đáp ứng kết quả trên trong 10 phút, không làm thời gian bàn giao tăng quá giới hạn | Tiêu chí thành công có thể kiểm tra | Cần bổ sung mẫu đo, quy tắc dữ liệu và độ chắc chắn trước khi quyết định mở rộng |

Tiêu chí tốt không bảo đảm giải pháp sẽ thành công. Nó làm cho nhóm có thể nhận ra thành công, thất bại hoặc bằng chứng chưa đủ, thay vì giải thích kết quả theo cảm tính sau khi đã bỏ công xây dựng.

### Phân biệt các khái niệm gần nhau

- **Mục tiêu:** hướng thay đổi cần đạt, chẳng hạn giảm bỏ sót việc khi đổi ca.
- **Chỉ số:** đại lượng theo dõi, chẳng hạn tỷ lệ lượt bàn giao đạt yêu cầu.
- **Mốc ban đầu:** giá trị trước can thiệp, đo với định nghĩa và phạm vi xác định.
- **Mức đích:** giá trị mong muốn ở thời điểm đánh giá, chẳng hạn ít nhất 90%.
- **Tiêu chí thành công:** kết hợp kết quả, đối tượng, chỉ số, mức đích, thời gian và điều kiện bảo vệ để phục vụ một quyết định.
- **Điều kiện nghiệm thu tính năng:** yêu cầu tính năng hoạt động đúng, chẳng hạn dữ liệu đã lưu phải còn sau khi mở lại. Đây là điều kiện cần về chất lượng, không thay thế kết quả sản phẩm.

“Người dùng gửi được biểu mẫu” có thể là điều kiện nghiệm thu. “Người dùng hoàn tất công việc chính xác hơn và không tốn thêm thời gian” mới là hướng đánh giá giá trị của giải pháp.

## 2. Cấu tạo của một đề xuất có thể dùng để ra quyết định

Một đề xuất ngắn vẫn cần trả lời đủ những câu hỏi dưới đây. Không nhất thiết biến mỗi câu thành một chỉ số riêng.

| Thành phần | Câu hỏi phải trả lời | Ví dụ cách diễn đạt |
|---|---|---|
| Người dùng và bối cảnh | Ai gặp vấn đề, lúc nào, ở đâu? | Người nhận ca tại cửa hàng nhỏ khi có việc ưu tiên chưa hoàn tất |
| Kết quả mong muốn | Điều gì trong công việc của họ phải tốt hơn? | Biết chính xác việc cần làm tiếp, người phụ trách và thời hạn |
| Tín hiệu quan sát | Dựa vào đâu để biết kết quả đã xảy ra? | Đối chiếu câu trả lời của người nhận với danh sách việc thực tế |
| Chỉ số chính | Đại lượng nào đại diện gần nhất cho vấn đề? | Tỷ lệ lượt bàn giao đạt yêu cầu trong thời hạn |
| Mốc ban đầu và mức đích | Hiện tại ra sao, bao nhiêu là đủ? | Từ 75% lên ít nhất 90% trong phạm vi đã định |
| Thời gian đánh giá | Đo khi nào, trong bao lâu? | Tổng hợp sau bốn tuần quan sát, có đọc kết quả từng tuần |
| Chỉ số bảo vệ | Điều gì không được xấu đi quá mức? | Không kéo dài đáng kể việc bàn giao; không tăng bỏ sót nghiêm trọng |
| Quy tắc quyết định | Đạt, không đạt hoặc thiếu dữ liệu thì làm gì? | Mở rộng có kiểm soát, điều chỉnh hoặc tiếp tục kiểm chứng |
| Chủ sở hữu | Ai chịu trách nhiệm định nghĩa, đo và quyết định? | Quản lý sản phẩm phối hợp vận hành và phân tích dữ liệu |

Có thể dùng mẫu câu:

> Đối với **[nhóm người dùng]** trong **[bối cảnh]**, chúng ta muốn **[kết quả]**. Sẽ xem xét tiếp tục đầu tư nếu **[chỉ số]** thay đổi từ **[mốc ban đầu]** đến **[mức đích]** trong **[khoảng đánh giá]**, đồng thời **[điều kiện bảo vệ]** được đáp ứng và chất lượng bằng chứng đủ cho **[quyết định]**.

Nếu chưa có mốc ban đầu, không nên điền một con số cho đủ mẫu. Hãy ghi rõ “chưa có dữ liệu”, đặt việc đo hiện trạng thành bước cần làm và chỉ dùng mức đích tạm thời có giải thích. Một con số rõ ràng nhưng không có căn cứ vẫn là giả định, không phải sự thật.

### Giữ tiêu chí trung lập với giải pháp

Thử thay giải pháp dự định bằng một cách làm thủ công. Nếu tiêu chí vẫn có ý nghĩa, nó thường đang đo vấn đề ở mức phù hợp.

- “80% người dùng bật thông báo đẩy” phụ thuộc vào một giải pháp.
- “Người phụ trách nhận biết yêu cầu khẩn trước thời hạn xử lý” không bắt buộc phải dùng thông báo đẩy.
- “70% cửa hàng dùng mẫu bàn giao mới” đo tiếp nhận một phương án.
- “Người nhận ca hiểu đúng các việc ưu tiên còn lại” cho phép so sánh nhiều phương án.

Chỉ số tiếp nhận giải pháp vẫn hữu ích sau khi chọn phương án để biết cơ chế có được sử dụng hay không. Tuy nhiên, không nên lấy nó làm bằng chứng duy nhất rằng vấn đề đã được giải quyết.

## 3. Đi từ mô tả vấn đề đến tiêu chí thành công

### Bước 1: Khoanh phạm vi vấn đề đủ hẹp

Một mô tả như “nâng cao trải nghiệm vận hành” quá rộng để đặt tiêu chí có ích. Cần làm rõ người gặp khó khăn, công việc muốn hoàn tất, hoàn cảnh phát sinh và hậu quả.

Ví dụ:

> Khi đổi ca tại cửa hàng nhỏ, người nhận ca không xác định được đầy đủ các việc ưu tiên còn dang dở. Họ phải hỏi lại hoặc phát hiện muộn, làm chậm việc xử lý và có nguy cơ bỏ sót việc quan trọng.

Mô tả này chưa kết luận nguyên nhân là “thiếu ứng dụng”. Thiếu hướng dẫn, thông tin phân tán, cách phân loại ưu tiên không thống nhất hoặc không có thời gian bàn giao đều có thể góp phần gây ra vấn đề.

### Bước 2: Viết kết quả theo công việc của người dùng

Hỏi: nếu vấn đề nhẹ đi rõ rệt, người dùng làm được điều gì mà trước đây khó làm?

Với ví dụ trên, kết quả gần là người nhận ca biết đúng việc cần tiếp tục, ai chịu trách nhiệm và hạn xử lý. Kết quả xa hơn là ít việc bị bỏ sót, ít thời gian hỏi lại và vận hành ổn định hơn.

Không nên nhảy thẳng đến doanh thu nếu chưa chỉ ra được mối liên hệ. Doanh thu có thể chịu ảnh hưởng của mùa vụ, giá bán hoặc chương trình khuyến mại, trong khi nhóm chỉ can thiệp vào bàn giao ca.

### Bước 3: Nêu chuỗi giả thuyết thay vì mặc định quan hệ nhân quả

```mermaid
flowchart TD
    A["Thông tin bàn giao rõ và đầy đủ hơn"] -->|Giả thuyết| B["Người nhận hiểu đúng việc ưu tiên cần xử lý"]
    B --> C{"Có đủ thời gian, quyền hạn và công cụ?"}
    C -->|Có, cần kiểm chứng| D["Ít việc quan trọng bị bỏ sót"]
    D -->|Giả thuyết| E["Giảm chi phí xử lý lại và gián đoạn vận hành"]
    E --> F["Kiểm tra bằng chứng và điều kiện bảo vệ"]
    C -->|Không| G["Điều tra trở ngại; chưa kết luận thành công"]
    F -->|Chưa đủ hoặc vi phạm| G
```

Các mũi tên là điều cần kiểm chứng. Việc người nhận hiểu đúng chưa bảo đảm họ có thời gian, quyền hạn hoặc công cụ để xử lý. Vì vậy cần đo kết quả gần để học nhanh, đồng thời quan sát kết quả xa để tránh tối ưu một bước không tạo giá trị cuối cùng.

### Bước 4: Chọn ít chỉ số nhưng bao phủ được rủi ro

Một cấu trúc gọn thường gồm:

1. **Một chỉ số kết quả chính** gắn trực tiếp với vấn đề.
2. **Một vài chỉ số chẩn đoán** giúp giải thích vì sao kết quả đổi hoặc không đổi.
3. **Các điều kiện bảo vệ thiết yếu** về thời gian, chất lượng, chi phí, an toàn hoặc quyền riêng tư tùy trường hợp.

Không cần mọi chỉ số đều tăng. Số lượt hỏi lại có thể giảm vì thông tin rõ hơn, nhưng cũng có thể giảm vì nhân viên ngại hỏi. Chỉ số này nên hỗ trợ chẩn đoán, không tự đứng một mình làm tiêu chí thắng.

Phân biệt thêm:

- **Chỉ số dẫn dắt:** phản ánh một bước có thể đi trước kết quả, chẳng hạn thông tin thiết yếu có đầy đủ trước lúc đổi ca không. Nó hữu ích khi đã có giả thuyết liên hệ với kết quả.
- **Chỉ số kết quả trễ:** cho biết hậu quả cuối cùng, chẳng hạn tỷ lệ việc quan trọng bị bỏ sót sau ca. Nó thường cần thêm thời gian để xuất hiện.
- **Đầu ra:** số biểu mẫu đã xây, số màn hình đã phát hành, số buổi đào tạo đã tổ chức. Những số này giúp quản lý thực thi, không chứng minh hiệu quả.

### Bước 5: Đề xuất mức đích có căn cứ

Mức đích nên dựa trên hiện trạng, thiệt hại của vấn đề, mức cải thiện người dùng nhận ra, chi phí can thiệp và khả năng kiểm chứng. Không chọn một con số chỉ vì trông tham vọng hoặc dễ nhớ.

Ví dụ, từ 75% lên 90% là tăng **15 điểm phần trăm**. Nếu diễn đạt theo tỷ lệ tăng tương đối thì là `(90 - 75) / 75 = 20%`. Hai cách diễn đạt không giống nhau. Hồ sơ tiêu chí nên dùng một cách nhất quán để tránh thổi phồng mức cải thiện.

Cũng cần phân biệt mức cải thiện có ý nghĩa thực tế với độ chắc chắn của bằng chứng. Một khác biệt nhỏ có thể đo được rất chắc nhưng không đáng chi phí triển khai. Một cải thiện lớn trong mẫu quá nhỏ có thể đáng tìm hiểu thêm nhưng chưa đủ để mở rộng.

### Bước 6: Thống nhất trước với người có trách nhiệm

Quản lý sản phẩm không nên tự chốt mọi đánh đổi. Người vận hành xác nhận kết quả có ích, nhóm dữ liệu xác nhận đo được, kỹ thuật xác nhận khả năng ghi nhận, người chịu trách nhiệm kinh doanh xác nhận giới hạn chi phí. Khi có rủi ro chuyên biệt, cần người phụ trách rủi ro đó cùng xác nhận.

Điều phải thống nhất là: kết quả cần đạt, cách đo, mức đích đề xuất, điều kiện không thể đánh đổi và bằng chứng cần cho quyết định. Chưa cần thống nhất một tính năng cụ thể ở bước này.

## 4. Viết định nghĩa đo lường để các bên tính ra cùng một kết quả

Một tên chỉ số không đủ làm hợp đồng đo lường. “Tỷ lệ bàn giao thành công” có thể bị hiểu là đã bấm hoàn tất, đã có người nhận hoặc đã hiểu đúng. Cần mô tả rõ đơn vị đo, tử số, mẫu số và ngoại lệ.

### Ví dụ định nghĩa chỉ số chính

**Tên:** tỷ lệ lượt bàn giao mà người nhận hiểu đúng việc ưu tiên trong 10 phút.

**Đơn vị:** một lượt bàn giao của một cửa hàng, từ một ca sang ca kế tiếp. Một người có thể tham gia nhiều lượt; không tính họ thành nhiều người dùng duy nhất.

**Lượt đủ điều kiện:** có ít nhất một việc ưu tiên chưa hoàn tất phải chuyển cho ca sau, theo quy tắc phân loại đã thống nhất trước khi đo.

**Lượt đạt:** trong 10 phút tính từ lúc bắt đầu bàn giao, người nhận xác định đúng toàn bộ việc ưu tiên cần chuyển, người phụ trách và hạn xử lý, đối chiếu với hồ sơ công việc thực tế đã được kiểm tra.

```text
Tỷ lệ đạt = Số lượt đủ điều kiện đáp ứng đầy đủ tiêu chí
            / Tổng số lượt đủ điều kiện trong phạm vi đo × 100%
```

Một lượt thiếu bất kỳ thành phần bắt buộc nào không được tính đạt. Mốc 10 phút là giới hạn để xác nhận kết quả, không có nghĩa người dùng phải dành đủ 10 phút để bàn giao.

### Những quy tắc cần ghi kèm

- **Nguồn đối chiếu:** không chỉ dựa vào việc người gửi đã đánh dấu “xong”. Người kiểm tra dùng danh sách việc thực tế và xác nhận của người nhận để phát hiện cả việc bị bỏ khỏi nội dung bàn giao.
- **Thời gian:** dùng cùng quy tắc xác định lúc bắt đầu và cùng múi giờ. Thời gian nhập bù sau đó không được coi là thời gian đã hiểu việc.
- **Trùng lặp:** một lượt sửa nội dung nhiều lần vẫn là một lượt bàn giao. Cần mã lượt hoặc quy tắc ghép bản ghi để không đếm tăng.
- **Dữ liệu thiếu:** không âm thầm bỏ các lượt thiếu kết quả ra khỏi mẫu số. Báo riêng độ đầy đủ dữ liệu; chỉ cho phép loại theo quy tắc đã định trước.
- **Không đủ điều kiện:** lượt không có việc ưu tiên cần chuyển không thuộc mẫu số của chỉ số chính. Vẫn có thể báo số lượng để thấy phạm vi áp dụng.
- **Phân đoạn:** đọc kết quả theo cửa hàng, ca ngày/đêm và mức phức tạp của lượt bàn giao, nếu các nhóm này có ý nghĩa với vấn đề.
- **Tính nhất quán:** cách xác định “việc ưu tiên” và “hiểu đúng” phải được giữ giống nhau giữa mốc ban đầu và lần đo sau.

Nếu có dữ liệu thiếu, có thể báo thêm một cách tính bảo thủ là chỉ tính những lượt đã xác nhận đạt trên toàn bộ lượt đủ điều kiện đã ghi nhận. Tuy vậy, cách tính này không khắc phục được việc bỏ sót cả lượt bàn giao khỏi hệ thống. Cần kiểm tra độ bao phủ bằng nguồn độc lập như lịch đổi ca.

### Định nghĩa “không gây hại” cũng phải cụ thể

“Không ảnh hưởng trải nghiệm” không đo được. “Không làm thời gian bàn giao xấu đi” cũng chưa đủ nếu chỉ nhìn trung bình.

Ví dụ:

- Trung vị thời gian bàn giao không vượt 6 phút và phân vị 90 không vượt 12 phút, khi đo theo cùng quy tắc.
- Không ghi nhận sự cố nghiêm trọng thuộc loại phải dừng theo quy trình đã thống nhất.
- Không đưa dữ liệu cá nhân không cần thiết vào nội dung hoặc bộ dữ liệu đánh giá.

Trung vị mô tả lượt ở giữa phân bố; phân vị 90 giúp nhìn các lượt chậm hơn phần lớn lượt khác. Cả hai đều là giá trị tổng hợp, không bảo đảm mọi lượt đều nằm trong giới hạn. Cần xem thêm từng trường hợp gây hậu quả lớn.

## 5. Sản phẩm mẫu: bản đề xuất trước khi chọn phương án bàn giao ca

Toàn bộ số liệu trong phần này là **giả định phục vụ học tập**, không phải chuẩn ngành hoặc cam kết của một sản phẩm thực tế. Nhóm chưa chọn giữa đào tạo, mẫu giấy, thay đổi quy trình hay công cụ số.

### Dữ kiện hiện trạng

Nhóm nghiên cứu một phạm vi gồm 24 cửa hàng nhỏ. Trong bốn tuần quan sát, mỗi cửa hàng có 20 lượt bàn giao đủ điều kiện được ghi nhận đầy đủ, tổng cộng 480 lượt. Người quan sát sử dụng cùng hướng dẫn để kiểm tra kết quả với người nhận ca và hồ sơ công việc.

| Dữ kiện | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Lượt đủ điều kiện | 480 | Không gồm lượt không có việc ưu tiên cần chuyển |
| Lượt người nhận hiểu đúng trong 10 phút | 360 | Mốc ban đầu của chỉ số chính là `360 / 480 = 75%` |
| Lượt có ít nhất một việc quan trọng bị bỏ sót đến cuối ca nhận | 36 | Tỷ lệ hậu quả bất lợi là `36 / 480 = 7,5%` |
| Trung vị thời gian bàn giao | 6 phút | Mô tả thời gian điển hình trong phạm vi này |
| Phân vị 90 thời gian bàn giao | 12 phút | Mốc theo dõi nhóm lượt tốn thời gian hơn |

“Việc quan trọng bị bỏ sót” được phân loại theo mức ảnh hưởng đã thống nhất trước khi thu thập. Không được đổi định nghĩa thành “việc có ghi trong mẫu” vì làm như vậy sẽ che mất những việc bị quên ngay từ đầu.

480 lượt ở 24 cửa hàng không có nghĩa là 480 quan sát độc lập hoàn toàn. Những lượt trong cùng cửa hàng có thể giống nhau vì cùng người quản lý và quy trình. Đây là điểm cần tính đến khi thiết kế thử nghiệm và đánh giá độ chắc chắn.

### Đề xuất tiêu chí để các bên xem xét

| Vai trò | Tiêu chí đề xuất | Lý do và lưu ý |
|---|---|---|
| Kết quả chính | Ít nhất 90% lượt đủ điều kiện có người nhận hiểu đúng trong 10 phút, trong bốn tuần đánh giá | Tăng 15 điểm phần trăm so với hiện trạng; đây là mức đích đề xuất, cần xác nhận giá trị thực tế với vận hành |
| Hậu quả bất lợi | Tỷ lệ lượt có việc quan trọng bị bỏ sót đến cuối ca không quá 3% | Kiểm tra xem hiểu việc có đi cùng cải thiện thực tế; không để chỉ số chính che giấu bỏ sót |
| Thời gian | Trung vị không quá 6 phút, phân vị 90 không quá 12 phút | Không mua chất lượng bằng việc kéo dài bàn giao quá giới hạn hiện trạng |
| Chất lượng bằng chứng | Có kết quả kiểm tra cho ít nhất 95% lượt đủ điều kiện đã ghi nhận; kiểm tra riêng độ bao phủ so với lịch ca | Dữ liệu thiếu nhiều thì chưa kết luận đạt hoặc không đạt |
| Phạm vi và công bằng | Báo riêng ca ngày/đêm và từng cửa hàng; không mở rộng cho nhóm mà dữ liệu cho thấy kết quả xấu đi đáng kể | Kết quả gộp có thể che mất một nhóm gặp khó khăn |
| Quyền riêng tư | Không thu thập dữ liệu cá nhân ngoài những gì cần cho việc đối chiếu; chỉ người được phân công mới truy cập dữ liệu đánh giá | Đây là ràng buộc thiết kế và vận hành, không phải điểm cộng để bù trừ |

Các mức 90%, 3% và 95% không tự nhiên trở thành đúng vì đã xuất hiện trong bảng. Người đề xuất phải giải thích chúng phản ánh lợi ích, rủi ro và khả năng đo nào. Nếu vận hành chưa xác nhận được, bảng vẫn mang nhãn **đề xuất**, chưa phải cam kết đã phê duyệt.

Không nên chia riêng một nhóm chỉ có vài lượt rồi kết luận chắc rằng nhóm đó đạt hoặc không đạt. Báo cả số lượt, tỷ lệ và mức bất định; điều tra dấu hiệu bất lợi, nhưng phân biệt dấu hiệu với kết luận.

### Thiết kế cách học trước khi đầu tư lớn

Để kiểm tra cách đo, nhóm có thể quan sát thêm một số lượt và thử cho hai người đánh giá độc lập cùng một trường hợp. Nếu họ không thống nhất “hiểu đúng” hoặc “việc quan trọng”, cần sửa hướng dẫn đo trước khi so sánh phương án. Đây là kiểm tra chất lượng phép đo, chưa phải chọn giải pháp.

Sau khi có phương án, nếu điều kiện cho phép, nhóm có thể thiết kế so sánh giữa các cửa hàng hoặc các thời kỳ phù hợp. Cần xem xét việc phân nhóm ở cấp cửa hàng vì người trong cùng cửa hàng có thể ảnh hưởng nhau. Quy mô và thời gian thử cần dựa vào mức thay đổi muốn phát hiện, biến động hiện trạng, sự phụ thuộc giữa các lượt và rủi ro của quyết định; không mặc định bốn tuần hay 480 lượt là đủ.

Nếu chỉ so sánh trước và sau, phải ghi nhận các thay đổi đồng thời như đào tạo nhân viên, thay người quản lý hoặc thay loại công việc. Kết quả tốt hơn có thể phù hợp với giả thuyết, nhưng chưa đủ để khẳng định riêng giải pháp đã gây ra toàn bộ cải thiện.

### Đầu ra bàn giao: phiếu tiêu chí và quy tắc quyết định

Phiếu sau kết hợp bảng tiêu chí ở trên thành một đề xuất có thể đem ra rà soát. Vai trò được phân công dưới đây là **đề xuất trong tình huống học tập**, chưa phải xác nhận của bên nào.

| Trường | Nội dung của phiếu đề xuất |
|---|---|
| Trạng thái và phạm vi | Bản đề xuất v1, chưa chọn giải pháp; người nhận ca ở 24 cửa hàng, chỉ các lượt có việc ưu tiên cần chuyển |
| Kết quả và cách đo | Người nhận xác định đúng toàn bộ việc ưu tiên, người phụ trách và hạn trong 10 phút; đối chiếu hồ sơ công việc thực tế, đếm một lần cho mỗi mã lượt |
| Mốc và mức đích | Hiện trạng 360/480 = 75%; đề xuất ít nhất 90% sau bốn tuần đánh giá, cần vận hành xác nhận giá trị của mức tăng 15 điểm phần trăm |
| Điều kiện bảo vệ | Bỏ sót việc quan trọng đến cuối ca không quá 3%; trung vị không quá 6 phút, phân vị 90 không quá 12 phút; không vi phạm quy tắc dừng hoặc thu thập dữ liệu cá nhân không cần thiết |
| Chất lượng dữ liệu | Kết quả được kiểm tra cho ít nhất 95% lượt đủ điều kiện đã ghi nhận; đối chiếu độ bao phủ với lịch ca, báo riêng ca ngày/đêm và cửa hàng |
| Phân công đề xuất | Vận hành xác nhận phân loại việc và giới hạn thời gian; người phân tích kiểm tra mẫu số, phân đoạn và độ chắc chắn; quản lý sản phẩm tổng hợp, người phụ trách vận hành quyết định mở rộng |
| Mốc đọc và giới hạn kết luận | Rà dữ liệu mỗi tuần, tổng hợp cuối bốn tuần; nếu chưa đủ bằng chứng cho phạm vi định mở rộng thì tiếp tục kiểm chứng, không tự coi thời gian đã hết là đủ mẫu |

**Quy tắc áp dụng phiếu, viết theo dạng Cho trước–Khi–Thì:**

1. **Cho trước** các mức đích đã được các vai trò liên quan chấp thuận trước khi xem kết quả; **khi** chỉ số chính và mọi điều kiện bảo vệ đạt, dữ liệu đủ đáng tin cho phạm vi dự định; **thì** trình phương án mở rộng từng bước cho người có trách nhiệm, kèm kế hoạch theo dõi. Việc đạt ngưỡng không tự động phê duyệt triển khai.
2. **Cho trước** chỉ số chính đạt 90% trở lên; **khi** thời gian hoặc điều kiện bảo vệ khác không đạt; **thì** chưa mở rộng, xác định nguyên nhân và đánh giá lại sau điều chỉnh. Không dùng mức tăng chất lượng để bù vi phạm điều kiện bắt buộc.
3. **Cho trước** dữ liệu kiểm tra thiếu hoặc lịch ca cho thấy bỏ sót lượt; **khi** chưa thể xác nhận chất lượng bằng chứng; **thì** ghi “chưa đủ bằng chứng”, sửa cách ghi nhận trước khi kết luận. Lượt thiếu kết quả không tự biến thành không đủ điều kiện.
4. **Cho trước** một tuần không có lượt đủ điều kiện ở một cửa hàng; **khi** tổng hợp phân đoạn; **thì** ghi `không áp dụng, mẫu số = 0`, không ghi 0% hay 100% và không chia cho 0. Nhóm xem lại độ dài quan sát hoặc phạm vi; không tự gán kết quả cho nhóm chưa được quan sát.

**Ba lựa chọn thiết kế đáng giữ:** (1) Đơn vị đo là lượt bàn giao, không phải người đăng nhập, nên so sánh được cả giải pháp thủ công lẫn số. (2) Kiểm tra cả hồ sơ thực tế và lời xác nhận của người nhận để phát hiện việc bị quên ngay từ đầu, thay vì chỉ đo nội dung đã được nhập. (3) Tách ngưỡng giá trị, điều kiện bảo vệ và độ tin cậy thành các cửa kiểm tra riêng để một tỷ lệ đẹp không lấn át rủi ro hay dữ liệu thiếu.

### Minh họa cách đọc một kết quả giả định

Giả sử một đợt đánh giá sau này có 500 lượt đủ điều kiện, kết quả được kiểm tra đầy đủ:

- 455 lượt đạt chỉ số chính: `455 / 500 = 91%`.
- 12 lượt có việc quan trọng bị bỏ sót: `12 / 500 = 2,4%`.
- Trung vị bàn giao là 7 phút, phân vị 90 là 15 phút.

Hai tỷ lệ đầu vượt mức đích đề xuất, nhưng thời gian vi phạm điều kiện bảo vệ. Không thể kết luận “thành công vì đạt 91%”. Kết luận phù hợp là phương án có tín hiệu cải thiện chất lượng bàn giao nhưng chưa đạt toàn bộ tiêu chí; cần tìm nguyên nhân làm tăng thời gian trước khi quyết định mở rộng.

Ngay cả khi mọi con số đều đạt, nhóm vẫn phải kiểm tra phạm vi người dùng, độ đầy đủ dữ liệu, tính ổn định qua thời gian và độ chắc chắn phù hợp với quyết định. Vượt ngưỡng mô tả là điều kiện xem xét, không tự động là bằng chứng nhân quả hoặc lệnh triển khai toàn bộ.

## 6. Dùng tiêu chí để so sánh giải pháp và xử lý đánh đổi

Khi tiêu chí đã rõ, nhóm có thể so sánh các phương án theo cùng một câu hỏi: phương án nào có cơ sở tốt hơn để tạo ra kết quả mong muốn trong các giới hạn đã thống nhất?

| Phương án chưa được lựa chọn | Giả thuyết đóng góp | Điều cần kiểm chứng |
|---|---|---|
| Thống nhất cách gọi và phân loại việc ưu tiên | Giảm hiểu sai giữa hai ca | Nhân viên có phân loại nhất quán trong ca thực tế không? |
| Mẫu bàn giao ngắn dùng thủ công | Giảm thiếu thông tin thiết yếu | Có bỏ sót việc ngoài mẫu hoặc tốn thời gian nhập không? |
| Điều chỉnh thời điểm và người chịu trách nhiệm bàn giao | Tăng khả năng trao đổi trực tiếp | Ca bận có thực hiện được mà không gây gián đoạn khác không? |
| Công cụ số liên kết danh sách việc | Giảm phân tán và nhập lại | Thông tin có đủ chính xác, dễ tìm và không tăng gánh nặng thao tác không? |

Không điền điểm hiệu quả như thể đã biết nếu chưa có bằng chứng. Có thể ghi mức tin cậy và nguồn căn cứ cho từng giả thuyết. Một phương án ít tốn kém có thể đáng thử trước nếu giúp học được điều quan trọng, nhưng chi phí thấp không bù được vi phạm ràng buộc an toàn hoặc quyền riêng tư.

### Không gộp mọi thứ thành một điểm duy nhất

Nếu tăng chất lượng đồng thời tăng thời gian, người quản lý sản phẩm cần trình bày rõ đánh đổi. Không nên dùng điểm tổng hợp để che việc vi phạm điều kiện bắt buộc.

Nên tách:

- **Điều kiện bắt buộc:** vi phạm thì dừng, sửa hoặc giới hạn phạm vi theo quy tắc đã thống nhất.
- **Mức đích mong muốn:** dùng để cân nhắc giá trị và ưu tiên khi điều kiện bắt buộc đã đáp ứng.
- **Tín hiệu để học:** giúp điều tra cơ chế, không tự quyết định thắng thua.

Nếu thực tế cho thấy giới hạn ban đầu không phù hợp, nhóm được quyền đề xuất đổi. Tuy nhiên phải ghi nguyên nhân, người đồng ý, ngày hiệu lực và ảnh hưởng đến cách đọc kết quả. Không thay ngưỡng sau khi thấy số liệu chỉ để biến một phương án không đạt thành đạt.

### Quy tắc ra quyết định nên được viết trước

| Tình huống | Hướng xử lý |
|---|---|
| Đạt chỉ số chính, điều kiện bảo vệ đạt, bằng chứng đủ cho phạm vi dự định | Cân nhắc tiếp tục đầu tư hoặc mở rộng từng bước, kèm theo dõi |
| Chỉ số chính tốt hơn nhưng một điều kiện bảo vệ bị vi phạm | Chưa mở rộng theo mặc định; điều tra, điều chỉnh hoặc giới hạn phương án |
| Không cải thiện chỉ số chính dù người dùng có sử dụng phương án | Xem lại giả thuyết về nguyên nhân và cơ chế tạo giá trị, không chỉ tối ưu tỷ lệ sử dụng |
| Chưa có đủ dữ liệu hoặc cách đo không đáng tin | Sửa phép đo hoặc tiếp tục kiểm chứng; không gọi là thành công hay thất bại chắc chắn |
| Có sự cố thuộc loại phải dừng | Áp dụng quy tắc dừng và xử lý rủi ro đã thống nhất, không chờ kỳ tổng kết |

Khi đưa vào lộ trình, hãy gắn hạng mục với kết quả cần đạt và điểm kiểm tra tiếp theo. Khi ra mắt, giữ cùng định nghĩa chỉ số để biết tác động có duy trì trong môi trường sử dụng rộng hơn không.

## Lỗi thường gặp và cách sửa

### Chọn chỉ số dễ đo thay vì đúng vấn đề

Lượt mở màn hình dễ ghi nhận hơn việc người dùng hiểu đúng. Có thể dùng lượt mở để biết họ đã tiếp cận thông tin chưa, nhưng phải bổ sung cách quan sát kết quả công việc. Nếu chưa đo trực tiếp được, ghi rõ chỉ số thay thế và giả thuyết nối nó với giá trị cần tạo ra.

**Sai → Đúng:** “Đạt 1.000 lượt mở là thành công” → “Dùng lượt mở để chẩn đoán mức tiếp cận; quyết định dựa vào người nhận hiểu đúng và các điều kiện bảo vệ”. Chọn chỉ số vì dễ thu thập sẽ dẫn đến đầu tư vào hoạt động sử dụng mà chưa chứng minh giảm vấn đề.

### Dùng số tuyệt đối khi quy mô thay đổi

Số lượt bàn giao đạt tăng từ 360 lên 400 chưa chắc là cải thiện nếu tổng số lượt tăng từ 480 lên 600. Tỷ lệ sau là `400 / 600 ≈ 66,7%`, thấp hơn mốc 75%. Luôn đọc tử số, mẫu số và phạm vi cùng nhau.

**Sai → Đúng:** “Tăng 40 lượt nên tốt hơn” → “Tăng số đạt nhưng tỷ lệ giảm khoảng 8,3 điểm phần trăm; kiểm tra thay đổi quy mô và cơ cấu ca trước khi kết luận”.

### Làm mẫu số đẹp hơn bằng cách loại trường hợp khó

Nếu loại ca đêm, nhân viên mới hoặc lượt có nhiều việc vì “khác thường”, chỉ số có thể tăng mà vấn đề thực tế không giảm. Ngoại lệ hợp lệ phải được định nghĩa trước và có lý do gắn với phạm vi sản phẩm, không phải để tránh kết quả xấu.

**Sai → Đúng:** “Loại ca khó sau khi xem kết quả” → “Giữ các ca thuộc phạm vi, báo riêng phân đoạn khó và ghi trước mọi quy tắc loại”.

### Tối ưu trung bình, bỏ quên người dùng chịu thiệt

Một số cửa hàng làm rất tốt có thể kéo tỷ lệ chung lên trong khi cửa hàng có ca đông người vẫn gặp khó khăn. Phân đoạn có mục đích giúp phát hiện giới hạn của giải pháp. Không tạo hàng chục lát cắt rồi chỉ chọn lát cắt đẹp nhất để công bố.

**Sai → Đúng:** “Bình quân đạt nên mở rộng mọi nơi” → “Báo tỷ lệ cùng số lượt từng nhóm đã chọn trước, điều tra nhóm xấu đi và giới hạn phạm vi mở rộng khi cần”.

### Đặt mục tiêu khiến người dùng hoặc nhân viên chạy theo số

Nếu chỉ thưởng cho bàn giao nhanh, người gửi có thể bỏ thông tin. Nếu chỉ thưởng cho tỷ lệ đạt, người kiểm tra có thể nới định nghĩa. Cần điều kiện bảo vệ và kiểm tra độc lập phù hợp. Tiêu chí phục vụ học và ra quyết định không nên vô tình trở thành cơ chế khuyến khích che giấu vấn đề.

**Sai → Đúng:** “Chỉ thưởng theo số phút giảm” → “Giữ định nghĩa hiểu đúng, kiểm tra bỏ sót đến cuối ca và lấy mẫu đối chiếu độc lập để phát hiện đánh đổi”.

### Viết “càng nhiều càng tốt” hoặc “100%” mà không xét chi phí

Không phải mọi kết quả đều cần tối đa hóa. Mức cải thiện thêm có thể tốn chi phí lớn hoặc làm công việc chậm hơn. Với hậu quả nghiêm trọng, tỷ lệ tổng thể cao cũng không miễn trừ việc xử lý sự cố. Hãy tách mức đích kinh doanh khỏi ràng buộc không được đánh đổi.

**Sai → Đúng:** “Tối đa hóa tỷ lệ bất chấp thời gian” → “Đề xuất mức cải thiện có giá trị, đồng thời giữ trần thời gian và quy tắc dừng cho rủi ro nghiêm trọng”.

### Xem mức đích như lời hứa khi chưa kiểm tra tính khả thi

Một mức đích ban đầu là đề xuất để thảo luận. Nếu khả năng đo, hiện trạng hoặc giá trị thực tế chưa được xác nhận, ghi phần nào còn là giả định và ai sẽ làm rõ. Sự minh bạch này tốt hơn việc cam kết một con số rồi âm thầm hạ xuống sau đó.

**Sai → Đúng:** “Cam kết 90% khi chưa có mốc đo” → “Ghi 90% là mức đích đề xuất, giao người xác minh hiện trạng và thống nhất mức đích trước đánh giá”. Nếu không tách đề xuất khỏi cam kết, nhóm dễ chọn cách đo thiên lệch hoặc đổi ngưỡng sau khi thấy kết quả để tránh bị coi là thất hứa.

## Bài thực hành

Các dữ kiện trong bốn bài dưới đây đều là giả định học tập. Mỗi bài giải độc lập; không cộng số liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Chuyển hoạt động sang kết quả có thể kiểm tra

Một trung tâm hỗ trợ ghi nhận 200 yêu cầu đủ điều kiện trong bốn tuần; 160 yêu cầu được chuyển đúng người chịu trách nhiệm trong 15 phút. Trung vị thời gian nhân viên xử lý khâu chuyển là 5 phút, phân vị 90 là 10 phút. Nhóm đề xuất đích 90% trong bốn tuần đánh giá tiếp theo và không tăng hai mốc thời gian trên, nhưng chưa xác nhận tính khả thi. Hai ý kiến là “phát hành bot chuyển yêu cầu” và “80% nhân viên đăng nhập hằng tuần”.

**Đầu ra:** Phân loại hai ý kiến thành đầu ra/chỉ số sử dụng/kết quả; tính mốc ban đầu và chênh lệch theo điểm phần trăm; viết một tiêu chí thành công trung lập với giải pháp, ghi rõ phần nào còn là đề xuất.

### Bài 2. Xử lý dữ liệu thiếu và bản ghi trùng

Một kho có 120 lượt đổi ca theo lịch, được đối chiếu đầy đủ. Có 10 lượt không có việc ưu tiên cần chuyển; 110 lượt còn lại đều đủ điều kiện. Trong đó 100 lượt đã được kiểm tra kết quả, 90 lượt xác nhận hiểu đúng trong 10 phút; 10 lượt chưa có kết quả. Nhật ký còn chứa 20 bản ghi sửa nội dung, đều thuộc những mã lượt đã có, không phải lượt mới. Quy tắc đã thống nhất: mức đích chính 85%, độ đầy đủ kết quả ít nhất 95%; dùng tỷ lệ xác nhận đạt trên toàn bộ lượt đủ điều kiện để báo bảo thủ.

**Đầu ra:** Nêu tử số và mẫu số sau xử lý trùng; tính tỷ lệ bảo thủ và độ đầy đủ kết quả; đối chiếu hai ngưỡng và viết kết luận phù hợp, không biến “chưa có kết quả” thành “đã xác nhận thất bại”.

### Bài 3. Quyết định khi các chỉ số không cùng chiều

Hai phương án A và B được đánh giá độc lập trên mỗi nhóm 300 lượt bàn giao đủ điều kiện; mỗi lượt có kết quả đã kiểm tra, không có bản ghi trùng. Quy tắc trước đánh giá: hiểu đúng ít nhất 90%, bỏ sót đến cuối ca không quá 3%, trung vị bàn giao không quá 6 phút, phân vị 90 không quá 12 phút. Không ghi nhận sự cố phải dừng hoặc vi phạm quyền riêng tư. Chưa có phân tích theo cửa hàng, ca hoặc độ chắc chắn của khác biệt.

| Dữ kiện | A | B |
|---|---|---|
| Hiểu đúng trong 10 phút | 282 lượt | 273 lượt |
| Lượt có việc quan trọng bị bỏ sót | 6 lượt | 9 lượt |
| Trung vị thời gian | 7 phút | 6 phút |
| Phân vị 90 thời gian | 13 phút | 12 phút |

**Đầu ra:** Lập bảng đạt/không đạt cho từng ngưỡng của mỗi phương án; đề xuất bước tiếp theo cho A và B; nêu hai kiểm tra bằng chứng còn thiếu trước khi cân nhắc mở rộng. Không suy ra A/B có tác động nhân quả chỉ từ bảng mô tả này.

### Bài 4. Soạn một bản đề xuất một trang

Dùng dữ kiện giả định về bàn giao ca ở phần 5. Bạn đang chuẩn bị thảo luận với nhóm vận hành nhưng **chưa được chọn giải pháp**. Một đồng nghiệp đề nghị: “Hãy làm ứng dụng và coi 80% nhân viên đăng nhập hằng tuần là thành công”.

Hãy viết bản đề xuất gồm:

1. Một câu mô tả người dùng, bối cảnh và kết quả cần cải thiện.
2. Một chỉ số chính có tử số, mẫu số và cách xác nhận kết quả.
3. Mốc ban đầu, mức đích đề xuất và lý do phải xác nhận mức đích đó.
4. Hai điều kiện bảo vệ, trong đó có một điều kiện về thời gian.
5. Quy tắc cho ba trường hợp: đạt; không đạt điều kiện bảo vệ; dữ liệu chưa đủ.
6. Hai điều cần làm rõ với các bên trước khi chốt kế hoạch đánh giá.

Không thêm giả định rằng nhân viên đều có điện thoại, cửa hàng đều có mạng hoặc một công cụ số chắc chắn tốt hơn mẫu giấy. Nếu cần dữ kiện đó cho phương án sau này, ghi thành câu hỏi nghiên cứu, không điền như sự thật.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

“Phát hành bot” là đầu ra; “80% đăng nhập” là chỉ số sử dụng. Cả hai chưa chứng minh yêu cầu được chuyển đúng. Mốc ban đầu là `160/200 = 80%`; lên 90% là tăng 10 điểm phần trăm.

Một đề xuất: “Với các yêu cầu cần chuyển người chịu trách nhiệm ở trung tâm hỗ trợ, đề xuất tăng tỷ lệ chuyển đúng trong 15 phút từ 80% lên ít nhất 90% trong bốn tuần đánh giá, giữ trung vị thời gian xử lý khâu chuyển không quá 5 phút và phân vị 90 không quá 10 phút. Đối chiếu người nhận thực tế với quy tắc phân công; ghi nhận toàn bộ lượt đủ điều kiện, kiểm tra dữ liệu thiếu trước khi cân nhắc tiếp tục đầu tư.” Ngưỡng và kế hoạch đánh giá còn cần xác nhận vì dữ kiện hiện trạng không tự chứng minh tính khả thi. Bot không xuất hiện trong tiêu chí nên nhóm còn so sánh được các cách làm khác.

### Đáp án bài 2

- Mẫu số là `120 - 10 = 110` lượt đủ điều kiện. Tử số xác nhận đạt là 90; 20 bản ghi sửa không làm tăng hai số này vì cùng mã lượt.
- Tỷ lệ bảo thủ là `90/110 ≈ 81,8%`, chưa vượt 85%; độ đầy đủ kết quả là `100/110 ≈ 90,9%`, thấp hơn 95%.
- Không kết luận hiệu quả đã đạt hay thất bại chắc chắn. Trong 10 lượt chưa có kết quả, số đạt thật sự có thể từ 0 đến 10; tỷ lệ thực tế vì vậy có thể từ khoảng 81,8% đến 90,9%, nằm hai phía mức đích. Cần bổ sung kiểm tra, tìm nguyên nhân thiếu và báo mức bảo thủ kèm độ đầy đủ. `90/100 = 90%` chỉ mô tả phần đã quan sát, không được thay mẫu số đã chốt để tuyên bố đạt.

### Đáp án bài 3

| Ngưỡng | A | B |
|---|---|---|
| Hiểu đúng ít nhất 90% | `282/300 = 94%`: đạt | `273/300 = 91%`: đạt |
| Bỏ sót không quá 3% | `6/300 = 2%`: đạt | `9/300 = 3%`: đạt đúng biên |
| Trung vị không quá 6 phút | 7 phút: không đạt | 6 phút: đạt đúng biên |
| Phân vị 90 không quá 12 phút | 13 phút: không đạt | 12 phút: đạt đúng biên |

A chưa được mở rộng vì vi phạm thời gian; cần điều tra bước nào kéo dài và đánh giá lại sau điều chỉnh. B đạt các ngưỡng mô tả và có thể đi tiếp bước thẩm định bằng chứng, không tự động triển khai toàn bộ hoặc tuyên bố tốt hơn A. Hai kiểm tra còn thiếu: (1) phân đoạn theo cửa hàng/ca với số lượt mỗi nhóm để phát hiện nhóm chịu thiệt; (2) xem thiết kế so sánh, sự phụ thuộc trong cửa hàng và độ bất định để đánh giá mức tin cậy phù hợp phạm vi mở rộng. Kết quả đúng biên vẫn đạt theo dấu “không quá”, nhưng cần theo dõi biến động thay vì làm tròn có lợi.

### Đáp án bài 4

Một câu vấn đề phù hợp: “Người nhận ca ở cửa hàng nhỏ cần xác định đúng toàn bộ việc ưu tiên còn dang dở, người phụ trách và hạn xử lý khi đổi ca, để giảm bỏ sót việc quan trọng.” Tử số là số lượt đủ điều kiện được kiểm tra đáp ứng đủ ba thành phần trong 10 phút; mẫu số là toàn bộ lượt đủ điều kiện đã ghi nhận, không đếm lặp các bản sửa.

Một bản trả lời hợp lý sẽ đổi trọng tâm từ “đăng nhập” sang việc người nhận ca hiểu đúng công việc. Chỉ số chính có thể dùng định nghĩa ở phần 4, với mốc ban đầu 75% và mức đích đề xuất 90%. Cần nêu rõ mức tăng là 15 điểm phần trăm, không phải 15% tương đối.

Điều kiện thời gian có thể giữ trung vị không quá 6 phút và phân vị 90 không quá 12 phút. Điều kiện còn lại có thể liên quan đến bỏ sót việc quan trọng hoặc quyền riêng tư, nhưng phải mô tả đủ để kiểm tra. Nếu dùng mức không quá 3% lượt có bỏ sót, cần giữ nguyên định nghĩa và cửa sổ quan sát đến cuối ca nhận.

Nếu đạt chỉ số chính nhưng thời gian vượt giới hạn, câu trả lời không nên đề xuất mở rộng ngay. Nếu dữ liệu chưa đủ, phải phân biệt “chưa biết” với “không hiệu quả”. Hai câu hỏi làm rõ có giá trị là: mức giảm bỏ sót nào đủ đáng đầu tư với vận hành; và thiết kế đánh giá nào tạo đủ bằng chứng cho quyết định dự định mà không gây gánh nặng đo lường quá lớn.

Nếu các điều kiện đều đạt và bằng chứng đủ cho phạm vi dự định, đề xuất người có trách nhiệm xem xét mở rộng từng bước, không coi đó là lệnh triển khai. Nếu chỉ số chính không đạt dù dữ liệu đủ, quay lại giả thuyết và cơ chế tạo giá trị. Trong mọi trường hợp, không suy diễn có điện thoại hoặc mạng từ dữ kiện về tỷ lệ bàn giao.

Một phép thử cuối cho bản đề xuất: **nếu không xây ứng dụng mà vẫn cải thiện được những kết quả này, bạn có coi đó là thành công không?** Nếu câu trả lời là có, tiêu chí đang giữ đúng vai trò của nó: giúp lựa chọn cách giải quyết vấn đề, thay vì hợp thức hóa một tính năng đã được quyết định trước.

</details>

## Câu hỏi tự kiểm tra

1. Mốc ban đầu khác mức đích như thế nào, và vì sao chưa có mốc đo thì không nên điền số cho đủ mẫu?
2. “Biểu mẫu lưu dữ liệu đúng” khác “người nhận hiểu đúng công việc” ở vai trò đánh giá nào?
3. Vì sao không được loại ca khó khỏi mẫu số sau khi nhìn thấy tỷ lệ thấp?
4. Từ 75% lên 90% là tăng bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối?
5. Nếu mọi ngưỡng mô tả đều đạt, có thể khẳng định giải pháp gây ra cải thiện và triển khai toàn bộ ngay không? Vì sao?
6. Một cửa hàng không có lượt đủ điều kiện trong kỳ nên báo tỷ lệ 0%, 100% hay cách khác?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Mốc ban đầu** là kết quả đo hiện trạng với định nghĩa và phạm vi cụ thể; **mức đích** là mức mong muốn để xem xét quyết định. Điền số chưa đo khiến thay đổi sau này không có điểm so sánh đáng tin; phải ghi “chưa có dữ liệu” và lên kế hoạch đo.
2. Lưu đúng là **nghiệm thu chức năng**; hiểu đúng là **kết quả cho người dùng**. Chức năng có thể hoạt động đúng nhưng người nhận vẫn bỏ sót việc vì thông tin thiếu hoặc khó hiểu, nên hai loại kiểm tra không thay thế nhau.
3. Loại hậu kiểm làm thay đổi đối tượng được đo để ưu ái kết quả, khiến tỷ lệ không còn đại diện phạm vi ban đầu. Cần định nghĩa ngoại lệ trước và phân tích nhóm khó riêng thay vì xóa họ khỏi vấn đề.
4. Tăng `90 - 75 = 15` điểm phần trăm; tăng tương đối `(90 - 75)/75 × 100% = 20%`. Hai đơn vị trả lời hai câu hỏi khác nhau, không được gọi mức tăng này là 15% tương đối.
5. **Không.** Ngưỡng mô tả không loại trừ mùa vụ, đào tạo đồng thời, biến động mẫu hoặc ảnh hưởng trong cùng cửa hàng. Cần kiểm tra thiết kế đánh giá, độ chắc chắn và nhóm người dùng; chỉ cân nhắc mở rộng ở phạm vi mà bằng chứng hỗ trợ.
6. Báo **không áp dụng, mẫu số = 0**, kèm số lượt; không chia cho 0. Ghi 0% sẽ giả như mọi lượt đều thất bại, còn 100% sẽ giả như đã có bằng chứng đạt dù chưa quan sát lượt nào.

</details>

## Checklist nghiệm thu

- [ ] Mô tả nêu rõ người dùng, bối cảnh và kết quả công việc, không ngầm chốt một tính năng.
- [ ] Chỉ số chính đo kết quả; mọi chỉ số sử dụng hoặc chỉ số thay thế được ghi đúng vai trò và giả thuyết liên hệ.
- [ ] Đơn vị đo, tử số, mẫu số, thời điểm bắt đầu và cách xác nhận đạt đủ rõ để hai người tính giống nhau.
- [ ] Mốc ban đầu có nguồn, phạm vi, kỳ đo; mức đích còn chưa xác nhận được ghi là đề xuất và có người làm rõ.
- [ ] Mức thay đổi ghi đúng điểm phần trăm hoặc phần trăm tương đối, kèm cả số đạt và tổng số lượt.
- [ ] Điều kiện bảo vệ có ngưỡng kiểm tra cụ thể, có người phụ trách và quy tắc dừng cho sự cố nghiêm trọng.
- [ ] Quy tắc loại, ghép bản ghi trùng, dữ liệu thiếu và mẫu số bằng 0 được viết trước; có kiểm tra bao phủ bằng nguồn độc lập.
- [ ] Kế hoạch đọc số liệu nêu kỳ đánh giá, phân đoạn cần xem và cách xét độ bất định; không mặc định hết kỳ là đủ bằng chứng.
- [ ] Quy tắc phân biệt đạt, vi phạm điều kiện bảo vệ và chưa đủ dữ liệu; xác định người ra quyết định và phạm vi được xem xét mở rộng.
- [ ] Chỉ thu thập dữ liệu đối chiếu cần thiết, giới hạn người truy cập; mọi thay đổi tiêu chí có lý do, người đồng ý và ngày hiệu lực.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới cổng chính thức; dùng tên tài liệu hoặc chuyên mục kèm theo để tra cứu.

1. [GOV.UK Service Manual](https://www.gov.uk/service-manual) — Tra chuyên mục **Measuring success** và tiêu chuẩn **Define what success looks like and publish performance data** để xác định kết quả, chỉ số và cách dùng dữ liệu cải thiện dịch vụ.
2. [Google Research](https://research.google/) — Tra nghiên cứu **Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications** về khung HEART và ánh xạ mục tiêu–tín hiệu–chỉ số; dùng để tránh nhảy từ ý tưởng tính năng sang chỉ số hoạt động.
3. [NIST/SEMATECH e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/) — Tra các phần **Comparisons** và **Process or Product Monitoring and Control** để xem xét phép so sánh, biến động và bằng chứng thống kê trước khi suy ra thành công từ việc vượt một ngưỡng mô tả.
