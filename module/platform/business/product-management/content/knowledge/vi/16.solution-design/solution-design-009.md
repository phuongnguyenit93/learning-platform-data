# Phân biệt vấn đề khả dụng với vấn đề giá trị hoặc định vị

> **Trọng tâm bài học:** Phân biệt việc người dùng không làm được, làm được nhưng không đáng đổi cách làm, và hiểu sai sản phẩm trước khi dùng. **Nguyên tắc cốt lõi:** Không suy nguyên nhân từ một tỷ lệ sử dụng thấp; hãy giữ các giả thuyết cạnh tranh, kiểm tra đúng đối tượng và chọn bằng chứng có thể làm thay đổi quyết định.

## Mục tiêu học tập

- Phân biệt trở ngại khả dụng, khoảng trống giá trị và lệch định vị bằng cơ chế gây thất bại trong một tình huống cụ thể.
- Viết ba giả thuyết cạnh tranh cùng dự đoán và bằng chứng có thể làm từng giả thuyết yếu đi.
- Thiết kế phép kiểm tra phù hợp với từng lớp vấn đề, tách hoàn thành độc lập khỏi hoàn thành có hỗ trợ.
- Tính tỷ lệ theo đúng mẫu số và cơ hội sử dụng, không gộp các nhóm nghiên cứu độc lập.
- Chuyển bằng chứng thành thẻ quyết định, tiêu chí nghiệm thu và điều kiện kiểm tra lại có giới hạn rõ ràng.

Trong thiết kế giải pháp, một tính năng ít được dùng chưa nói lên nó khó dùng, không đáng dùng hay đang được giới thiệu sai cách. Ba chẩn đoán này dẫn đến ba nhóm quyết định khác nhau. Sửa nhầm nguyên nhân có thể khiến đội ngũ làm giao diện đẹp hơn cho một giải pháp không ai cần, bổ sung chức năng để bù cho thông điệp sai, hoặc bỏ một ý tưởng có giá trị chỉ vì người dùng chưa vượt qua được thao tác đầu tiên.

Bài học này giúp người làm quản lý sản phẩm phân biệt ba lớp vấn đề, thiết kế bằng chứng để kiểm tra và chuyển kết quả thành quyết định về giải pháp, ưu tiên và định vị. Mục tiêu không phải gán nhãn người dùng, mà xác định điều gì đang ngăn một nhóm người cụ thể đạt kết quả họ cần trong một hoàn cảnh cụ thể.

## 1. Ba câu hỏi khác nhau đằng sau một hành vi

### 1.1. Khả dụng: người dùng có thực hiện được việc cần làm không?

**Khả dụng** là mức độ người dùng mục tiêu có thể đạt mục tiêu trong bối cảnh sử dụng xác định, với kết quả đúng, nỗ lực phù hợp và trải nghiệm chấp nhận được.

Một vấn đề khả dụng thường xuất hiện khi người dùng có ý định làm việc gì đó nhưng bị cản trở trong quá trình thực hiện:

- Không tìm thấy nơi bắt đầu hoặc không hiểu nhãn của một hành động.
- Không biết hệ thống đang xử lý, đã lưu hay đã hoàn thành.
- Nhập đúng nhu cầu nhưng bị quy tắc biểu mẫu hoặc cách tổ chức luồng cản lại.
- Dễ mắc lỗi và không biết phục hồi.
- Phải nhớ quá nhiều thông tin, thao tác lặp lại hoặc chờ lâu đến mức bỏ cuộc.
- Không thể thao tác bằng công nghệ hỗ trợ hay trong điều kiện sử dụng thực tế.

Khả dụng không chỉ là vẻ ngoài của màn hình. Một quy trình có bước chuyển sang email, gửi tệp, chờ người duyệt rồi quay lại ứng dụng vẫn cần được xem xét như một hành trình. Lỗi kết nối, thông báo trạng thái không rõ hoặc việc bàn giao giữa người dùng cũng có thể ngăn hoàn thành công việc. Khi đó, cần ghi nhận nguyên nhân kỹ thuật hoặc vận hành cụ thể thay vì quy mọi sự cố thành lỗi bố cục.

**Câu hỏi chẩn đoán:** Với nhu cầu và ý định đã có, người dùng có tự hoàn thành công việc đúng không? Nếu không, họ bị chặn ở đâu và vì sao?

### 1.2. Giá trị: làm xong có tạo ra kết quả đủ đáng để thay đổi không?

**Giá trị** nằm ở kết quả mà giải pháp tạo ra cho một đối tượng trong một hoàn cảnh, so với cách họ đang giải quyết vấn đề và tổng chi phí phải bỏ ra.

Chi phí không chỉ là tiền. Nó còn gồm thời gian học, chuyển dữ liệu, thay đổi thói quen, xin quyền sử dụng, phối hợp với đồng nghiệp và rủi ro khi phụ thuộc vào một cách làm mới.

Một sản phẩm có thể rất dễ dùng nhưng giá trị chưa đủ vì:

- Vấn đề được giải quyết không xảy ra thường xuyên hoặc chưa đủ ưu tiên.
- Kết quả không tốt hơn đáng kể so với bảng tính, nhắn tin hay quy trình hiện tại.
- Chỉ một bước nhanh hơn nhưng nút thắt chính của toàn bộ công việc vẫn nguyên vẹn.
- Lợi ích thuộc về một người, còn phần lớn công sức hoặc chi phí do người khác chịu.
- Sản phẩm giải quyết việc phụ, trong khi kết quả người dùng thực sự cần lại chưa đạt.

Giá trị luôn có điều kiện. Một tính năng có thể đáng dùng với kế toán xử lý hàng trăm hồ sơ mỗi tháng nhưng không đáng học với nhân viên chỉ phát sinh một hồ sơ mỗi quý. Không nên lấy trung bình hai nhóm rồi kết luận chung rằng tính năng “có giá trị vừa phải”.

**Câu hỏi chẩn đoán:** Khi thực sự trải nghiệm giải pháp, đúng người có nhận được kết quả đủ quan trọng để chọn nó thay cho phương án hiện tại không?

### 1.3. Định vị: đúng người có hiểu sản phẩm dành cho mình và khác gì không?

**Định vị** xác lập sản phẩm dành cho ai, giải quyết việc gì, nằm trong khung so sánh nào, khác các lựa chọn thay thế ở điểm nào và có cơ sở gì để người dùng tin vào lời hứa đó.

Thông điệp, trang giới thiệu, bản chào hàng và cách đặt tên là biểu hiện của định vị, nhưng định vị không chỉ là viết lại câu quảng cáo.

Một vấn đề định vị có thể biểu hiện qua:

- Thu hút người tìm một kết quả mà sản phẩm không cung cấp.
- Đúng người nhìn thấy sản phẩm nhưng hiểu sai công việc nó hỗ trợ.
- Người dùng không biết nên so sánh với ứng dụng nào hoặc quy trình nào.
- Lời giới thiệu nhấn mạnh công nghệ, trong khi người mua quan tâm đến kết quả vận hành.
- Lời hứa tạo kỳ vọng rộng hơn khả năng thực tế, làm người dùng thất vọng sau đăng ký.

Định vị có thể được xem là một giả thuyết về sự phù hợp giữa **đối tượng, tình huống, lời hứa, lựa chọn thay thế và bằng chứng**. Nếu phải thay đổi bản chất giải pháp mới giữ được lời hứa, đó không còn là bài toán câu chữ đơn thuần.

**Câu hỏi chẩn đoán:** Trước khi dùng, đúng đối tượng có nhận ra sản phẩm phù hợp với mình, hiểu đúng kết quả có thể đạt và lý do nên cân nhắc nó không?

### 1.4. Bảng phân biệt nhanh

| Lớp vấn đề | Câu hỏi trung tâm | Dấu hiệu cần tìm | Hướng can thiệp thường gặp |
|---|---|---|---|
| Khả dụng | Tôi có làm được việc này không? | Muốn làm nhưng không tìm thấy, mắc lỗi, hiểu sai trạng thái, cần trợ giúp | Sửa luồng, nhãn, phản hồi, phục hồi lỗi, hỗ trợ tiếp cận |
| Giá trị | Làm việc này có đáng không? | Làm được nhưng kết quả không quan trọng, không hơn cách cũ hoặc chi phí đổi quá lớn | Xem lại vấn đề, phân khúc, kết quả, phạm vi giải pháp, chi phí chuyển đổi |
| Định vị | Đây có đúng thứ dành cho tôi không? | Hiểu sai công dụng, so sánh sai, kỳ vọng lệch hoặc thu hút sai người | Làm rõ đối tượng, tình huống, lợi ích khác biệt, lời hứa và bằng chứng |

Ba lớp không loại trừ nhau. Bảng này là điểm khởi đầu để chọn phép kiểm tra, không phải bộ quy tắc tự động suy ra nguyên nhân từ số liệu sử dụng.

## 2. Vì sao cùng một triệu chứng có thể có ba nguyên nhân?

Xét triệu chứng: **“Người dùng không sử dụng bộ lọc báo cáo.”**

- **Giả thuyết khả dụng:** Họ cần lọc theo bộ phận nhưng không nhận ra biểu tượng đang mở phần bộ lọc. Khi được chỉ đúng chỗ, họ hoàn thành và tiếp tục dùng trong công việc thật.
- **Giả thuyết giá trị:** Họ tìm thấy và dùng đúng bộ lọc, nhưng các quyết định hàng ngày không cần báo cáo theo bộ phận. Kết quả lọc không giúp công việc tốt hơn.
- **Giả thuyết định vị:** Trang giới thiệu khiến người dùng nghĩ đây là công cụ lập kế hoạch ngân sách. Họ tìm bộ lọc dự báo chi tiêu tương lai, trong khi sản phẩm chỉ tổng hợp các khoản đã phát sinh.

Có thể còn nguyên nhân khác: chưa đủ dữ liệu để lọc, người dùng không có quyền xem, hoặc bộ lọc gặp lỗi. Nếu không kiểm tra các điều kiện này, việc kết luận “giao diện khó hiểu” hay “không có nhu cầu” đều quá sớm.

Một cách ghi nhận tốt là tách ba tầng:

> **Quan sát:** 8 trong 12 người được giao một nhiệm vụ cụ thể không tìm thấy bộ lọc nếu không có gợi ý.  
> **Diễn giải tạm thời:** Có khả năng điểm truy cập bộ lọc khó nhận ra.  
> **Điều chưa biết:** Sau khi tự tìm được và dùng đúng, kết quả báo cáo có thay đổi quyết định của họ trong công việc thật không?

Số liệu trên chỉ là ví dụ minh họa cho cách ghi bằng chứng, không phải ngưỡng chuẩn để kết luận về mọi sản phẩm.

## 3. Bắt đầu từ công việc và đối tượng, không bắt đầu từ màn hình

Trước khi sửa thiết kế, hãy mô tả đơn vị phân tích:

1. **Ai đang làm?** Người trực tiếp thao tác, người hưởng lợi và người quyết định mua có thể khác nhau.
2. **Trong tình huống nào?** Khi nào vấn đề phát sinh, có giới hạn thời gian, thiết bị, quyền truy cập hay quy định nào?
3. **Họ muốn đạt kết quả gì?** Mô tả kết quả trong công việc, không chỉ hành động trên giao diện.
4. **Hiện họ làm bằng cách nào?** Kể cả bỏ qua vấn đề, nhờ người khác hoặc dùng bảng tính.
5. **Sản phẩm hứa điều gì?** Lời hứa đến từ trang giới thiệu, người bán, người quản lý hay đồng nghiệp?
6. **Thành công thực tế là gì?** Hoàn thành một biểu mẫu không nhất thiết đồng nghĩa giải quyết xong nhu cầu.

Ví dụ với sản phẩm giả định **DuyệtChi**, phục vụ quy trình hoàn chi cho doanh nghiệp nhỏ:

| Vai trò | Công việc cần hoàn thành | Dấu hiệu giá trị có thể kiểm chứng |
|---|---|---|
| Nhân viên | Gửi hồ sơ hợp lệ và biết khi nào được xử lý | Ít bị yêu cầu bổ sung, ít phải hỏi lại trạng thái |
| Kế toán | Kiểm tra và đối chiếu hồ sơ chính xác | Giảm công sức xử lý ngoại lệ, giảm hồ sơ sai |
| Người duyệt | Ra quyết định đúng trong thời gian phù hợp | Nhìn được thông tin cần thiết, không bỏ sót hồ sơ |
| Người quyết định mua | Cải thiện vận hành với chi phí chấp nhận được | Lợi ích được chứng minh trên quy trình của doanh nghiệp |

Một thay đổi giảm thời gian nhập của nhân viên nhưng tăng gấp đôi công sức đối chiếu của kế toán chưa chắc tạo giá trị tổng thể. Cần xác định rõ đang tối ưu cho ai và có đẩy chi phí sang bên khác không.

## 4. Quy trình chẩn đoán theo bằng chứng

### Bước 1: Viết triệu chứng bằng hành vi có thể quan sát

Tránh mở đầu bằng “người dùng không thấy giá trị”. Đó đã là một cách diễn giải.

Nên viết:

> Trong nhóm nhân viên đã được cấp quyền và có khoản chi cần gửi, nhiều người mở biểu mẫu nhưng không nộp được hồ sơ hợp lệ. Một số quay lại gửi qua bảng tính.

Bổ sung khoảng thời gian quan sát, số người hoặc số lượt, điều kiện lọc và cách đo. Chỉ dùng tỷ lệ khi xác định được mẫu số.

### Bước 2: Kiểm tra dữ liệu và điều kiện nền

Trước khi thiết kế nghiên cứu mới, xác minh:

- Sự kiện có được ghi khi người dùng thực sự hoàn thành hay chỉ khi nhấn nút?
- Có lỗi hệ thống, thiếu quyền, thiếu dữ liệu hoặc thay đổi quy trình không?
- Nhóm quan sát có phát sinh nhu cầu trong khoảng thời gian đó không?
- Người mới, người cũ, người mua và người thao tác có đang bị trộn chung không?
- Có kênh hoàn thành khác chưa được ghi nhận không?

Nếu một người không có khoản chi trong tháng, việc không quay lại DuyệtChi tháng đó không phải bằng chứng họ không thấy giá trị.

### Bước 3: Viết ít nhất ba giả thuyết cạnh tranh

Ví dụ cho tỷ lệ nộp hồ sơ thấp:

| Giả thuyết | Dự đoán quan sát được | Quan sát làm giả thuyết yếu đi |
|---|---|---|
| Khả dụng: không hiểu yêu cầu đính kèm | Người có hồ sơ thật bị chặn ở bước tệp, hỏi cùng một câu và mắc lỗi tương tự | Họ tự nộp đúng dễ dàng nhưng vẫn không muốn chuyển quy trình |
| Giá trị: cách mới không giảm tổng công sức | Họ nộp đúng nhưng vẫn phải nhập lại bảng tính; thời gian toàn quy trình không tốt hơn | Khi dùng trọn quy trình, họ giảm được việc lặp và chủ động chọn cách mới |
| Định vị: bị hiểu là ứng dụng quản lý chi tiêu cá nhân | Người vào từ một thông điệp cụ thể kỳ vọng phân loại chi tiêu cá nhân | Người tiếp cận đều diễn giải đúng nhóm phục vụ và công việc hỗ trợ |

“Làm giả thuyết yếu đi” không có nghĩa một lần quan sát đủ bác bỏ hoàn toàn. Mục đích là tránh thiết kế nghiên cứu chỉ để xác nhận điều đội ngũ muốn tin.

### Bước 4: Chọn phép kiểm tra có khả năng phân biệt

Không phải mọi cuộc phỏng vấn đều trả lời được mọi câu hỏi. Nếu muốn biết người dùng có tự thực hiện được không, cần quan sát họ làm. Nếu muốn biết sản phẩm có tạo thay đổi trong công việc hay không, cần theo dõi việc sử dụng thật và kết quả sau đó.

Ưu tiên kiểm tra giả thuyết đang che khuất các lớp còn lại. Khi đa số người có nhu cầu còn không nộp nổi hồ sơ, dữ liệu quay lại thấp chưa đủ để đánh giá giá trị của trải nghiệm hoàn chỉnh. Ngược lại, không cần hoàn thiện mọi chi tiết giao diện trước khi kiểm tra xem vấn đề được giải quyết có đáng theo đuổi hay không.

### Bước 5: Ra quyết định có giới hạn

Kết luận nên ghi rõ:

- Bằng chứng nào đã có và đến từ đối tượng nào.
- Kết luận mạnh đến đâu, áp dụng trong bối cảnh nào.
- Điều gì còn chưa biết hoặc có thể gây nhầm lẫn.
- Thay đổi nhỏ nhất có thể thực hiện để kiểm tra tiếp.

“Có bằng chứng về trở ngại ở bước đính kèm trong nhóm nhân viên mới” hữu ích hơn “sản phẩm gặp vấn đề UX”. Nó đủ cụ thể để giao việc và không bao trùm quá mức dữ liệu.

### Sơ đồ chọn phép kiểm tra và cập nhật quyết định

```mermaid
flowchart TD
    A["Triệu chứng ít sử dụng trong một nhóm xác định"] --> B["Xác minh sự kiện, quyền, dữ liệu và cơ hội sử dụng"]
    B --> C{"Điều kiện nền đã đủ rõ?"}
    C -->|Chưa| D["Điều tra lỗi kỹ thuật, vận hành hoặc dữ liệu thiếu"]
    D --> B
    C -->|Rồi| E["Viết các giả thuyết cạnh tranh"]
    E --> F["Định vị: diễn giải lời hứa trước khi dùng"]
    E --> G["Khả dụng: quan sát nhiệm vụ không hướng dẫn"]
    E --> H["Giá trị: so sánh kết quả thật với cách cũ"]
    F --> I["Đối chiếu quan sát và giới hạn từng mẫu"]
    G --> I
    H --> I
    I --> J["Chọn can thiệp nhỏ nhất cùng điều kiện bảo vệ"]
    J --> K["Kiểm tra lại và cập nhật quyết định"]
    K --> E
```

Ba nhánh từ giả thuyết không có nghĩa luôn phải chạy đồng thời. Nếu thao tác đang chặn trải nghiệm kết quả, có thể sửa hoặc hỗ trợ có ghi nhận để học tiếp về giá trị; kết quả có hỗ trợ không được dùng để xác nhận khả năng tự phục vụ. Nhánh điều kiện nền giữ chỗ cho nguyên nhân ngoài bộ ba, tránh sửa thông điệp để che một lỗi hệ thống.

## 5. Kiểm tra khả dụng mà không vô tình dạy người dùng

### 5.1. Dùng nhiệm vụ gắn với mục tiêu

Nhiệm vụ phù hợp:

> Bạn vừa đi gặp khách và cần gửi hồ sơ để công ty hoàn lại khoản taxi. Hãy thực hiện như cách bạn sẽ làm khi không có người hỗ trợ bên cạnh.

Nhiệm vụ dẫn dắt:

> Bấm dấu cộng, chọn Hoàn chi, tải ảnh lên rồi nhấn Gửi.

Cách thứ hai kiểm tra việc làm theo hướng dẫn, không kiểm tra khả năng tự tìm đường. Có thể chuẩn bị dữ liệu mô phỏng sát thực tế, không yêu cầu người tham gia cung cấp chứng từ cá nhân không cần thiết.

### 5.2. Phân biệt hoàn thành độc lập và hoàn thành có hỗ trợ

Với mỗi phiên, ghi:

- Có đạt đúng kết quả không, không chỉ có đi hết các màn hình không.
- Hoàn thành độc lập, có gợi ý hay cần người điều phối thao tác hộ.
- Lỗi quan trọng, đường đi sai, chỗ do dự và khả năng phục hồi.
- Thời gian và công sức, trong điều kiện được mô tả rõ.
- Lời giải thích của người dùng về trạng thái sau khi làm xong.

Một người nhấn “Lưu nháp” nhưng tin rằng hồ sơ đã được gửi là trường hợp thất bại theo mục tiêu nộp hồ sơ, dù biểu mẫu không báo lỗi.

Trong phiên thử, không vội giải thích mỗi khi người dùng ngập ngừng. Nếu cần hỗ trợ để tiếp tục khám phá các phần sau, hãy ghi lại thời điểm và nội dung hỗ trợ. Kết quả sau hỗ trợ vẫn hữu ích, nhưng không được nhập chung với hoàn thành độc lập.

### 5.3. Giới hạn kết luận

Một thử nghiệm có điều phối có thể giúp tìm nguyên nhân thao tác, nhưng người tham gia có thể kiên nhẫn hơn ngoài đời vì đã nhận một nhiệm vụ rõ ràng. Làm được trong phiên thử không chứng minh họ sẽ tự chọn làm. Cảm nhận “dễ dùng” cũng không thay thế được bằng chứng đạt kết quả đúng.

## 6. Kiểm tra giá trị mà không chỉ hỏi “bạn có thích không?”

### 6.1. Hiểu sự kiện thật trước khi hỏi dự định

Các câu hỏi hữu ích:

- Lần gần nhất việc này xảy ra là khi nào? Hãy kể các bước bạn đã làm.
- Bước nào gây tốn công hoặc làm chậm kết quả? Hậu quả cụ thể là gì?
- Bạn đã thử cách khác nào? Vì sao vẫn giữ cách hiện tại?
- Ai phải tham gia hoặc đồng ý trước khi đổi cách làm?
- Sau khi dùng thử, phần việc nào thực sự biến mất? Phần nào vẫn còn?

“Bạn có dùng một ứng dụng giúp tiết kiệm thời gian không?” thường tạo lời đồng ý chung chung. Nó không cho biết nhu cầu đủ cấp thiết, giải pháp đủ tốt hay người dùng sẵn sàng vượt chi phí chuyển đổi.

### 6.2. Tạo cơ hội trải nghiệm kết quả thật

Tùy mức độ trưởng thành của giải pháp, có thể dùng:

- Bản mẫu để kiểm tra liệu cách giải quyết có khớp công việc và kỳ vọng không.
- Thử nghiệm có hỗ trợ thủ công để tạo kết quả đầu cuối trước khi tự động hóa.
- Thử nghiệm giới hạn với một nhóm có nhu cầu đang phát sinh.
- Theo dõi lựa chọn giữa giải pháp mới và cách hiện tại sau khi người dùng đã được trải nghiệm đủ.

Phải nói rõ phần nào chưa có hoặc đang được vận hành thủ công. Không dùng trải nghiệm có người hỗ trợ sát sao để khẳng định sản phẩm tự phục vụ đã tạo ra cùng kết quả ở quy mô lớn.

Tín hiệu giá trị đáng quan tâm là hành vi có đánh đổi: chủ động dùng cho công việc tiếp theo khi nhu cầu tái diễn, đưa dữ liệu phù hợp vào quy trình, dành thời gian phối hợp triển khai, hoặc quyết định mua trong điều kiện đề nghị cụ thể. Các hành vi này vẫn cần được đọc theo bối cảnh; chẳng hạn nhân viên bị bắt buộc dùng không đồng nghĩa họ tự thấy sản phẩm tốt hơn.

### 6.3. Đo kết quả cuối, không chỉ đo kích hoạt

Với DuyệtChi, “nộp hồ sơ đầu tiên” là một mốc trải nghiệm. Nó chưa chứng minh lời hứa “giảm việc theo dõi hoàn chi”. Có thể đo thêm:

- Tỷ lệ hồ sơ hợp lệ ngay lần gửi đầu.
- Số lần nhân viên phải hỏi về trạng thái một hồ sơ.
- Công sức kiểm tra và xử lý lại của kế toán.
- Thời gian từ hồ sơ hợp lệ đến quyết định, nếu phần này nằm trong phạm vi giải pháp.
- Tỷ lệ chọn lại quy trình ở lần phát sinh nhu cầu tiếp theo.

Nếu thời gian hoàn chi phụ thuộc vào lịch thanh toán ngoài sản phẩm, phải phân biệt phần sản phẩm kiểm soát được và phần chưa kiểm soát được. Đừng dùng một mốc dễ đo để đại diện cho một lời hứa khác.

## 7. Kiểm tra định vị trước và sau khi trải nghiệm

### 7.1. Kiểm tra người dùng hiểu gì, không chỉ thích câu nào

Đưa người tham gia xem thông điệp hoặc trang giới thiệu đủ lâu để tiếp nhận trong bối cảnh phù hợp, sau đó hỏi bằng câu mở:

- Bạn nghĩ sản phẩm này dành cho ai?
- Người ta dùng nó khi cần giải quyết việc gì?
- Bạn kỳ vọng nhận được kết quả nào?
- Nếu không dùng nó, bạn sẽ dùng cách gì?
- Có điều gì khiến bạn chưa tin hoặc chưa hiểu lời hứa này?

Không cho sẵn phương án “đúng” trước khi hỏi họ diễn giải. Nếu người tham gia chỉ lặp lại khẩu hiệu nhưng không giải thích được công việc thực tế, chưa thể kết luận họ đã hiểu.

### 7.2. Đối chiếu lời hứa với trải nghiệm

Ví dụ hai cách giới thiệu DuyệtChi:

- “Nền tảng tài chính toàn diện cho mọi doanh nghiệp.”
- “Theo dõi hồ sơ hoàn chi cho đội ngũ có quy trình duyệt, để nhân viên biết hồ sơ đang ở đâu và kế toán bớt phải trả lời từng tin nhắn.”

Câu thứ hai cụ thể hơn về đối tượng và kết quả, nhưng chỉ nên dùng nếu sản phẩm thực sự hỗ trợ được điều đó. Sự cụ thể không tự làm lời hứa trở nên đúng.

Sau trải nghiệm, hỏi người dùng phần nào khớp hoặc lệch với điều họ hình dung ban đầu. Nếu họ nói “tôi tưởng công cụ này tự thanh toán”, hãy truy lại nguồn tạo kỳ vọng: tên sản phẩm, quảng cáo, lời giới thiệu của người bán hay cách đồng nghiệp mời vào hệ thống.

### 7.3. Đo chất lượng thu hút, không chỉ số lượt nhấp

Một thông điệp rộng có thể tăng lượt nhấp nhưng kéo nhiều người không phù hợp vào luồng dùng thử. Thông điệp rõ hơn đôi khi giảm tổng đăng ký nhưng tăng tỷ lệ người đúng nhu cầu đạt kết quả.

Nếu so sánh thông điệp, cần giữ rõ đối tượng, kênh, thời gian, đề nghị và trải nghiệm sau nhấp. Thay đồng thời giá, giao diện và nhóm quảng cáo khiến khó biết kết quả đến từ đâu. Với thử nghiệm định lượng, cần thiết kế số lượng quan sát và quy tắc quyết định phù hợp; chênh lệch nhỏ trong một mẫu nhỏ chưa đủ chứng minh ưu thế.

## 8. Đọc số liệu theo đúng mẫu số và cơ hội sử dụng

Giả sử một đợt thử nghiệm DuyệtChi có dữ liệu minh họa sau. Các tập người trong bảng được lồng theo thứ tự; đây không phải số chuẩn của ngành.

| Mốc trong hành trình | Số nhân viên |
|---|---:|
| Nhận lời mời trong nhóm mục tiêu | 200 |
| Mở trang giới thiệu | 120 |
| Bắt đầu tạo hồ sơ | 48 |
| Nộp hồ sơ hợp lệ đầu tiên | 24 |
| Trong 24 người trên, có khoản chi mới trong kỳ theo dõi | 10 |
| Trong 10 người có nhu cầu mới, tự chọn DuyệtChi để nộp tiếp | 6 |

Các tỷ lệ trả lời những câu hỏi khác nhau:

- Mở trang trên số nhận lời mời: `120 / 200 = 60%`.
- Bắt đầu tạo hồ sơ trên số mở trang: `48 / 120 = 40%`.
- Nộp hợp lệ trên số bắt đầu: `24 / 48 = 50%`.
- Nộp hợp lệ trên số nhận lời mời: `24 / 200 = 12%`.
- Chọn lại trong nhóm đã nộp và có nhu cầu mới: `6 / 10 = 60%`.

Không nên gọi `6 / 24 = 25%` là bằng chứng 75% người dùng không muốn quay lại, vì 14 người chưa có cơ hội sử dụng lần nữa. Cũng không nên lấy `6 / 10` để khẳng định toàn bộ thị trường đã thấy giá trị: đây là nhóm nhỏ đã vượt qua các bước trước, có thể khác đáng kể với người bỏ cuộc.

Các điểm rơi gợi ý nơi cần nghiên cứu, không tự chứng minh nguyên nhân:

- Từ 120 xuống 48 có thể liên quan đến lời hứa, nhu cầu, thời điểm hoặc độ rõ của điểm bắt đầu.
- Từ 48 xuống 24 có thể do khó thao tác, lỗi hệ thống, thiếu chứng từ hoặc nhận ra quy trình không phù hợp.
- Sáu người chọn lại có thể nhận được giá trị, nhưng cần biết họ tự chọn hay bị yêu cầu, kết quả thực tế là gì và chi phí duy trì ra sao.

Dữ liệu hành vi cho biết **điều gì và ở đâu**; quan sát, phỏng vấn và thử nghiệm giúp tìm **vì sao**. Cả hai đều có giới hạn, nên kết hợp thay vì xem một nguồn là câu trả lời đầy đủ.

## 9. Sản phẩm mẫu: từ chẩn đoán đến quyết định với DuyệtChi

### 9.1. Triệu chứng và các bằng chứng bổ sung

Tiếp tục tình huống DuyệtChi, đội sản phẩm ban đầu nhận yêu cầu: “Thêm video hướng dẫn vì ít người nộp hồ sơ.” Thay vì nhận giải pháp có sẵn, đội kiểm tra ba lớp vấn đề.

**Bằng chứng A, quan sát thao tác:** Trong một nhóm nghiên cứu riêng gồm 8 nhân viên có nhu cầu hoàn chi gần đây, 5 người nghĩ rằng lưu nháp là đã gửi cho kế toán. Sau khi được giải thích, họ gửi đúng. Đây là dấu hiệu rõ về cách thể hiện hành động và trạng thái trong nhóm này. Mẫu nhỏ chưa cho biết tần suất lỗi trong toàn bộ người dùng.

**Bằng chứng B, kỳ vọng trước sử dụng:** Một nhóm 6 người tiếp cận qua thông điệp “quản lý tài chính cá nhân” thì có 4 người kỳ vọng xem ngân sách gia đình. Những người này không thuộc tình huống mà DuyệtChi đang phục vụ. Đây là dấu hiệu lệch đối tượng và kỳ vọng, không phải lý do để bổ sung ngay tính năng ngân sách gia đình.

**Bằng chứng C, trải nghiệm trọn quy trình:** Trong một đợt thử riêng, 3 doanh nghiệp đã hoàn thành quy trình với hỗ trợ. Cả 3 vẫn yêu cầu nhân viên nhập lại một bảng tính cũ vì kế toán cần tệp đối chiếu mà hệ thống chưa cung cấp. Nhân viên không giảm được việc nhập lặp. Đây là dấu hiệu khoảng trống giá trị đầu cuối, nhưng vẫn cần xác minh cách đối chiếu cụ thể và phạm vi doanh nghiệp gặp vấn đề.

Các nhóm trên là các phép nghiên cứu độc lập. Không cộng số người tham gia của A và B để tính một tỷ lệ lỗi chung, cũng không cộng số doanh nghiệp ở C với số nhân viên ở hai nhóm còn lại.

### 9.2. Quyết định tách theo nguyên nhân

| Bằng chứng | Quyết định gần nhất | Điều chưa nên làm |
|---|---|---|
| Nhầm lưu nháp với gửi | Phân biệt rõ hành động, người nhận và trạng thái; kiểm tra lại bằng nhiệm vụ không hướng dẫn | Chỉ thêm video rồi giả định vấn đề đã được sửa |
| Hiểu là tài chính cá nhân | Điều chỉnh thông điệp và tiêu chí thu hút cho nhóm có quy trình hoàn chi doanh nghiệp | Xây thêm bộ quản lý ngân sách gia đình chỉ để giữ khách đến sai nhu cầu |
| Phải nhập bảng tính lần hai | Khám phá nhu cầu đối chiếu, thử đầu ra tối thiểu giúp bỏ bước lặp nếu khả thi | Tự động hóa toàn bộ hệ thống kế toán trước khi biết đầu ra nào thực sự cần |

Ba quyết định có thể được triển khai với nhịp độ khác nhau. Không cần chờ một dự án lớn mới sửa nhãn gây hiểu nhầm, nhưng cũng không nên báo cáo rằng sửa nhãn đã chứng minh giá trị toàn quy trình.

### 9.3. Điều kiện kiểm tra tiếp

Đội có thể ghi kế hoạch như sau:

> Với nhân viên có khoản chi thật và quyền gửi hồ sơ, kiểm tra xem phiên bản mới có giúp họ tự nộp hợp lệ, hiểu đúng người đang xử lý và không cần hướng dẫn hay không. Sau đó theo dõi một chu kỳ công việc phù hợp tại các doanh nghiệp thử nghiệm để xác minh việc nhập lặp có thực sự được loại bỏ và ai được lợi. Đối với thông điệp mới, kiểm tra khả năng diễn giải đúng trước khi dùng, rồi theo dõi chất lượng người đăng ký và kết quả sau sử dụng.

Ngưỡng đạt cần được thống nhất trước dựa trên mức rủi ro, đường cơ sở và điều kiện vận hành. Không đặt một con số tùy ý rồi biến nó thành chuẩn chung cho mọi loại sản phẩm.

### 9.4. Đầu ra hoàn chỉnh: gói quyết định cho vòng thử kế tiếp

Gói dưới đây là **mẫu thiết kế cho vòng tiếp theo**, không phải kết quả nghiên cứu đã xảy ra. Đầu vào là ba bằng chứng A, B, C ở mục 9.1; không sử dụng số liệu phễu ở mục 8 như thể cùng một mẫu. Phạm vi là doanh nghiệp có quy trình duyệt hoàn chi; sản phẩm không hứa tự chuyển tiền và không phục vụ ngân sách gia đình.

**Thẻ quyết định DC-01**

| Trường | Nội dung quyết định |
|---|---|
| Đối tượng và kết quả | Nhân viên có khoản chi hợp lệ cần gửi đúng hồ sơ; kế toán cần nhận và đối chiếu mà không bắt nhân viên nhập lại |
| Chẩn đoán tạm thời | A ủng hộ trở ngại hiểu trạng thái; B ủng hộ lệch định vị; C gợi ý thiếu đầu ra phục vụ đối chiếu. Chưa ước lượng được mức phổ biến toàn thị trường |
| Thay đổi được chọn | Tách “Lưu nháp” khỏi “Gửi cho kế toán”; hiển thị trạng thái theo xác nhận máy chủ; thử thông điệp đúng phạm vi; tạo tệp đối chiếu tối thiểu bằng dữ liệu mô phỏng trước khi dùng dữ liệu được cho phép |
| Ngoài phạm vi | Không thêm quản lý ngân sách gia đình, không tự động thanh toán, không tự động hóa toàn bộ kế toán |
| Bằng chứng cần lấy | Bản ghi nhiệm vụ không hướng dẫn; lời diễn giải thông điệp trước dùng; đối chiếu thao tác và công sức toàn quy trình ở nhóm có nhu cầu thật |
| Cách đo và bảo vệ | Tách độc lập/có hỗ trợ; chỉ đo chọn lại trong nhóm có nhu cầu tái diễn; kiểm tra công sức kế toán và việc nhập lặp; không dùng chứng từ thật khi chưa có quyền |
| Phụ trách và thời điểm xem lại | PM tổng hợp quyết định; nhà thiết kế phụ trách luồng và thông điệp; kỹ sư xác minh trạng thái gửi; đại diện kế toán xác nhận tệp thử. Xem lại sau vòng nhiệm vụ, rồi sau một chu kỳ hoàn chi của nhóm thử |
| Điều kiện đổi quyết định | Nếu gửi đúng nhưng vẫn nhập lặp, mở lại giả thuyết giá trị. Nếu hiểu đúng mà không có nhu cầu ưu tiên, xem lại phân khúc. Nếu lỗi do quyền hoặc kết nối, tách nhánh kỹ thuật trước khi kết luận |

**Bảng tiêu chí nghiệm thu Given–When–Then của gói DC-01**

| Mã | Given — điều kiện đầu vào | When — tác động | Then — đầu ra phải kiểm chứng |
|---|---|---|---|
| DC-01A | Nhân viên có quyền và biểu mẫu hợp lệ | Chọn “Lưu nháp” | Hồ sơ ở trạng thái “Bản nháp, chưa gửi cho kế toán”; chưa xuất hiện như hồ sơ chờ duyệt của kế toán |
| DC-01B | Hồ sơ hợp lệ, có quyền gửi và dịch vụ hoạt động | Chọn “Gửi cho kế toán” | Chỉ sau xác nhận máy chủ mới báo “Đã gửi”; hồ sơ có mã đối chiếu và xuất hiện trong danh sách chờ đúng người nhận |
| DC-01C | Yêu cầu gửi chưa nhận được phản hồi do mất mạng | Người dùng quay lại hoặc muốn gửi lại | Hiển thị “Chưa xác nhận gửi”, giữ bản nháp và tra cứu trạng thái bằng mã yêu cầu trước khi thử lại; không tự báo thất bại hoặc thành công, không tạo hồ sơ trùng |
| DC-01D | Người thuộc phân khúc xem thông điệp mới, chưa được hướng dẫn | Tự diễn giải công dụng trước dùng | Người nghiên cứu ghi nguyên lời về đối tượng, công việc và kết quả; đánh dấu kỳ vọng thanh toán tự động hoặc ngân sách gia đình là lệch, không sửa lời hộ người tham gia |
| DC-01E | Kế toán xác nhận cần đối chiếu mã hồ sơ, người gửi, số tiền, trạng thái | Nhận tệp thử từ các hồ sơ được phép xem | Tệp chứa đủ bốn trường đã thống nhất, khớp hồ sơ nguồn và không lộ hồ sơ ngoài quyền; kế toán thử đối chiếu mà không yêu cầu nhân viên nhập lại |
| DC-01F | Nhân viên đã trải nghiệm đủ và có khoản chi mới trong kỳ | Đến lần có thể chọn quy trình | Ghi lựa chọn cùng lý do và điều kiện bắt buộc sử dụng; không tính người chưa có khoản chi mới vào mẫu số chọn lại |

DC-01A–C là điều kiện nghiệm thu hành vi hệ thống; D–F là điều kiện thu thập và đọc bằng chứng, **không phải cam kết mọi người sẽ hiểu hoặc chọn lại**. Nếu quan sát D–F không ủng hộ giả thuyết, đội phải cập nhật quyết định thay vì loại người tham gia khỏi mẫu để làm đẹp kết quả.

**Vì sao thiết kế như vậy?**

1. **Tách hành động và trạng thái** vì A cho thấy nhầm ý nghĩa, không chỉ thiếu hướng dẫn. Bản nháp phải được phân biệt ở cả màn hình nhân viên và danh sách của kế toán để kết quả nhất quán đầu-cuối.
2. **Thu hẹp lời hứa trước khi mở rộng tính năng** vì B đến từ kỳ vọng sai. Đánh giá diễn giải bằng câu mở giúp phát hiện người dùng hiểu gì, thay vì chỉ đo họ thích khẩu hiệu nào.
3. **Thử đầu ra đối chiếu nhỏ nhất** vì C gợi ý một bước nhập lặp làm mất lợi ích. Kế toán phải xác nhận tệp thực sự bỏ được bước đó; chỉ tạo được tệp chưa chứng minh giá trị.
4. **Giữ nhóm và mẫu số riêng** vì hoàn thành thao tác, hiểu lời hứa và chọn lại trả lời các câu hỏi khác nhau. Một tỷ lệ chung sẽ che mất nguyên nhân và dễ gán thành công sai cho can thiệp.

**Nhánh ngoại lệ:** Khi kết nối ngắt sau lúc máy chủ có thể đã nhận hồ sơ, DC-01C ưu tiên trạng thái trung thực và chống trùng hơn một thông báo “thử lại” mơ hồ. Khi chưa có quyền với chứng từ, dừng việc lấy dữ liệu thật và dùng bộ mô phỏng được xác nhận; không diễn giải việc từ chối chia sẻ là thiếu nhu cầu. Nếu người dùng chưa có khoản chi mới, ghi “chưa có cơ hội quan sát” thay cho “không thấy giá trị”.

## 10. Khi ba lớp chồng lấn

### 10.1. Một từ mơ hồ có thể là hai loại vấn đề

Nhãn “Tự động” trên trang giới thiệu có thể khiến người mua kỳ vọng toàn bộ quy trình không cần con người: vấn đề kỳ vọng và định vị. Cũng nhãn đó trên một nút có thể làm người đang thao tác không biết điều gì sẽ xảy ra: vấn đề khả dụng.

Hãy xác định **ai, ở thời điểm nào, đang cố quyết định hoặc thực hiện điều gì**. Phân loại theo cơ chế gây thất bại, không chỉ theo nơi xuất hiện của câu chữ.

### 10.2. Khả dụng kém có thể làm giá trị ròng trở nên âm

Sản phẩm có thể tiết kiệm một giờ mỗi tháng nhưng cần nhiều giờ nhập liệu lặp lại. Trở ngại thao tác đang làm giảm giá trị ròng. Cần giải quyết phần ma sát cụ thể rồi kiểm tra xem kết quả còn lại có đủ đáng dùng không, thay vì tranh luận nó “thuộc UX hay sản phẩm”.

### 10.3. Định vị rõ hơn có thể làm lộ khoảng trống giá trị

Khi người dùng hiểu đúng và vẫn không thấy khác biệt với cách cũ, việc viết thêm thông điệp hấp dẫn không giải quyết được nguyên nhân. Lúc này cần xem lại đối tượng, mức quan trọng của vấn đề hoặc giải pháp thực tế.

### 10.4. Niềm tin và rào cản tổ chức cần được gọi tên

Không dám tải chứng từ lên vì chưa rõ ai được xem khác với không tìm thấy nút tải. Đó có thể là khoảng trống minh bạch, quyền truy cập, năng lực bảo vệ dữ liệu hoặc phê duyệt nội bộ. Thông điệp rõ hơn chỉ hữu ích nếu phản ánh đúng năng lực thật.

Nếu người dùng hiểu và muốn dùng nhưng doanh nghiệp chưa cho phép, không nên ép họ vượt quy trình nội bộ. Hãy kiểm tra điều kiện triển khai với đúng người có thẩm quyền. Giữ một nhánh “nguyên nhân khác hoặc chưa biết” để tránh nhét mọi quan sát vào ba nhãn một cách máy móc.

## 11. Biến chẩn đoán thành ưu tiên sản phẩm

Ưu tiên không chỉ dựa trên số người phàn nàn. Với mỗi vấn đề, xem xét:

- **Mức độ ngăn cản:** Có chặn hoàn toàn kết quả hay chỉ tăng một ít công sức?
- **Phạm vi ảnh hưởng:** Nhóm nào gặp, bao nhiêu người có cơ hội gặp và trong bối cảnh nào?
- **Liên quan chiến lược:** Nhóm đó có thuộc đối tượng sản phẩm chủ đích phục vụ không?
- **Độ chắc chắn của nguyên nhân:** Đã quan sát cơ chế hay mới suy luận từ tỷ lệ giảm?
- **Chi phí và rủi ro can thiệp:** Có thay đổi nhỏ để học nhanh trước quyết định lớn không?
- **Tác động ngoài dự kiến:** Có làm tăng việc cho vai trò khác, khiến lời hứa sai lệch hoặc làm mất khả năng tiếp cận không?

Có thể ghi một thẻ quyết định ngắn:

```text
Đối tượng và bối cảnh:
Kết quả cần đạt:
Quan sát, nguồn và khoảng thời gian:
Giả thuyết chính:
Giả thuyết cạnh tranh:
Bằng chứng ủng hộ / chưa khớp:
Can thiệp hoặc phép kiểm tra tiếp theo:
Chỉ số kết quả và điều kiện bảo vệ:
Người phụ trách, thời điểm xem lại:
Điều gì sẽ khiến đội thay đổi quyết định:
```

Một nhóm sửa khả dụng có thể theo dõi hoàn thành độc lập, lỗi nghiêm trọng và khả năng hiểu trạng thái. Một nhóm kiểm tra giá trị cần theo dõi kết quả đầu cuối và lựa chọn khi nhu cầu tái diễn. Một nhóm sửa định vị cần theo dõi hiểu đúng, mức phù hợp của người tiếp cận và kết quả sau trải nghiệm. Không lấy một chỉ số chung như thời gian ở lại ứng dụng để đánh giá cả ba nhóm.

Đặc biệt, dùng lâu hơn không nhất thiết tốt hơn. Với công việc gửi hồ sơ, giảm thời gian cần thiết mà vẫn giữ độ chính xác có thể là kết quả mong muốn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy ít dùng là yêu cầu đổi màu nút | Nhầm triệu chứng với cơ chế; có thể sửa giao diện cho nhóm vốn không cần giải pháp | Sai: “Ít dùng nên nút khó thấy”. Đúng: viết ba giả thuyết và quan sát nhiệm vụ trước khi chọn sửa nút |
| Người điều phối chỉ từng bước rồi ghi “hoàn thành 100%” | Đã đo khả năng làm theo hướng dẫn, che mất chỗ gây vấp | Dùng nhiệm vụ dựa trên kết quả; ghi riêng hoàn thành độc lập và có hỗ trợ, kèm thời điểm gợi ý |
| Hỏi “Bạn có thích ứng dụng tiết kiệm thời gian không?” rồi xác nhận giá trị | Câu dẫn dắt tạo đồng ý nhưng không cho biết chi phí chuyển đổi hay kết quả thật | Hỏi lần phát sinh gần nhất; so sánh tổng công sức trước/sau và lựa chọn khi có nhu cầu kế tiếp |
| Gọi 6/24 là tỷ lệ muốn quay lại khi chỉ 10 người có khoản chi mới | Mẫu số chứa người chưa có cơ hội dùng, khiến đội kết luận sai về nhu cầu | Ghi rõ 6/10 trong nhóm có nhu cầu tái diễn; giữ 14 người còn lại ở trạng thái chưa quan sát, không tự tính là thất bại |
| Cộng nhân viên trong nghiên cứu A với doanh nghiệp ở C | Trộn đơn vị và mẫu độc lập tạo tỷ lệ không có ý nghĩa | Lập bảng riêng theo người, hồ sơ hoặc doanh nghiệp; nêu rõ mẫu và không cộng qua nghiên cứu |
| Quảng cáo “tự động thanh toán” để tăng đăng ký dù chỉ theo dõi duyệt | Lời hứa vượt năng lực thu hút sai kỳ vọng, làm giảm niềm tin sau dùng | Chỉ hứa theo dõi hồ sơ và trạng thái đúng khả năng; kiểm tra diễn giải trước dùng và đối chiếu sau dùng |
| Quy mất mạng hoặc thiếu quyền thành “không thấy giá trị” | Người dùng chưa trải nghiệm đủ kết quả để đánh giá; có thể bị thúc ép vượt quy trình nội bộ | Xác minh quyền, lỗi và trạng thái trước; dùng dữ liệu mô phỏng khi cần, giữ nhánh kỹ thuật hoặc chưa biết trong kết luận |

## Bài thực hành

### Bài 1. Phân loại giả thuyết từ hành vi

Một sản phẩm đặt lịch cho các cơ sở dịch vụ nhỏ có bốn quan sát độc lập:

1. Những chủ cơ sở được tiếp cận qua quảng cáo nghĩ sản phẩm tự mang khách hàng mới đến, nhưng sản phẩm chỉ giúp nhận lịch từ khách sẵn có.
2. Nhân viên lễ tân cần đổi lịch cho khách, mở được hồ sơ nhưng không biết phải chọn thời gian mới trước hay hủy lịch cũ trước. Một số tạo hai lịch trùng nhau.
3. Một chủ cơ sở thao tác đặt và đổi lịch dễ dàng, nhưng chỉ có vài khách mỗi tuần, không thường xuyên trùng lịch và vẫn thích dùng sổ giấy.
4. Một cơ sở có nhiều khách muốn dùng sản phẩm nhưng chưa thể triển khai vì máy ở quầy thường mất mạng. Chưa có quan sát đủ để biết hệ thống xử lý gián đoạn như thế nào.

Với mỗi quan sát:

- Nêu giả thuyết chính, không biến nó thành kết luận chắc chắn.
- Đề xuất một phép kiểm tra có thể phân biệt với nguyên nhân khác.
- Nêu một quyết định chưa nên đưa ra.

### Bài 2. Tính mẫu số và giới hạn diễn giải

Trong một đợt thử **độc lập** của công cụ giao việc, có 150 người nhận lời mời thuộc nhóm mục tiêu; 90 người mở trang, 36 người bắt đầu tạo việc, 18 người tự giao việc hợp lệ. Trong 18 người này, 12 người phát sinh nhiệm vụ mới trong kỳ; 9 người tự chọn dùng tiếp. Các tập lồng theo thứ tự; chưa có dữ liệu về kết quả tiết kiệm công sức.

Đầu ra: tính tỷ lệ mở trang, hoàn thành trên số bắt đầu và chọn lại theo cơ hội; nêu vì sao không dùng 9/18 để kết luận về mong muốn quay lại. Viết một kết luận được phép và hai kết luận chưa được phép từ dữ liệu này.

### Bài 3. Tách lỗi thao tác, trạng thái và điều kiện nền

Một người có nhu cầu và quyền gửi yêu cầu mua hàng nhấn “Gửi”, gặp vòng xoay rồi mất mạng. Khi quay lại, màn hình hiện “Bản nháp”; nhật ký máy chủ chưa được kiểm tra. Người đó nhấn gửi lần hai và thấy hai yêu cầu giống nhau trong danh sách.

Đầu ra: viết một câu quan sát trung tính; nêu hai giả thuyết cần xác minh về trạng thái hoặc cơ chế gửi. Đề xuất ba tiêu chí Given–When–Then cho luồng phục hồi, trong đó có chống gửi trùng. Nêu một suy luận về giá trị không được đưa ra từ tình huống này.

### Bài 4. Thiết kế gói quyết định nhiều lớp

Sản phẩm giả định XếpCa giúp cơ sở dịch vụ phân công nhân viên, **không** tuyển người. Ba nghiên cứu độc lập cho biết: (A) 4/6 chủ cơ sở xem trang giới thiệu “luôn đủ người cho mọi ca” kỳ vọng công cụ tuyển dụng; (B) 3/5 điều phối viên có nhu cầu đã chỉnh ca nhưng nhầm “Lưu riêng” với “Thông báo cho đội”; (C) hai cơ sở đã dùng trọn quy trình vẫn chép ca sang bảng tính vì thiếu bản tổng hợp giờ theo người. Chưa có dữ liệu chọn lại; không có phép nghiên cứu nào dùng chung người tham gia.

Đầu ra: lập gói quyết định có ba dòng tương ứng A/B/C; mỗi dòng gồm giả thuyết, can thiệp nhỏ, phép kiểm tra, chỉ số kết quả và điều kiện khiến đội đổi quyết định. Thêm một điều kiện bảo vệ tránh đẩy công sức sang người khác và một điều kiện ngoại lệ. Không gộp ba mẫu thành một tỷ lệ chung hoặc hứa năng lực tuyển dụng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1. Phân loại giả thuyết từ hành vi**

| Quan sát | Giả thuyết chính | Kiểm tra tiếp | Quyết định chưa nên đưa ra |
|---|---|---|---|
| 1 | Định vị tạo kỳ vọng sai về nguồn khách | Cho đúng đối tượng diễn giải thông điệp trước dùng; truy nguồn lời hứa; đối chiếu khả năng thật | Xây ngay sàn tìm khách chỉ để khớp quảng cáo |
| 2 | Luồng đổi lịch thiếu rõ ràng, có nguy cơ gây lỗi | Quan sát nhiệm vụ đổi lịch với dữ liệu sát thực; kiểm tra kết quả và khả năng phục hồi | Kết luận lễ tân không cần chức năng đổi lịch |
| 3 | Giá trị chưa đủ với phân khúc hoặc tần suất này | Kiểm tra sự kiện gần nhất, hậu quả của cách cũ và so sánh với cơ sở có tần suất cao hơn | Dùng một người để kết luận toàn bộ thị trường không có nhu cầu |
| 4 | Có rào cản kỹ thuật hoặc điều kiện vận hành chưa được đáp ứng | Xác minh bối cảnh mất mạng, cách làm hiện tại và hành vi của hệ thống khi gián đoạn | Chỉ thay câu quảng cáo hoặc hứa hỗ trợ ngoại tuyến khi chưa có |

Quan sát 4 nhắc rằng bộ ba khả dụng, giá trị và định vị là công cụ đặt câu hỏi, không phải danh mục nguyên nhân khép kín. Chẩn đoán đúng đôi khi bắt đầu bằng việc thừa nhận chưa đủ thông tin.

**Bài 2. Tính mẫu số và giới hạn diễn giải**

- Mở trang: `90/150 = 60%`; hoàn thành độc lập trên số bắt đầu: `18/36 = 50%`; chọn lại trong nhóm có nhu cầu mới: `9/12 = 75%`.
- `9/18 = 50%` mô tả số chọn lại trên toàn bộ nhóm đã hoàn thành, nhưng không phải tỷ lệ muốn quay lại khi có nhu cầu: 6 người chưa phát sinh nhiệm vụ mới. Không có bằng chứng họ từ chối giải pháp.
- Được phép kết luận: trong 12 người đã hoàn thành và có nhiệm vụ mới, 9 người tự chọn dùng tiếp trong kỳ được theo dõi. Chưa được kết luận sản phẩm tiết kiệm công sức, vì chưa đo kết quả đó; cũng chưa được khẳng định 75% thị trường thấy giá trị, vì nhóm nhỏ đã vượt qua các bước trước không đại diện toàn thị trường.

**Bài 3. Tách lỗi thao tác, trạng thái và điều kiện nền**

- Quan sát: “Sau một lần gửi chưa có phản hồi rõ và một lần gửi lại, người có quyền thấy hai yêu cầu giống nhau”. Đây là sự kiện, chưa gán lỗi cho người dùng hay nhu cầu.
- Giả thuyết 1: lần đầu đã được máy chủ nhận nhưng màn hình chưa đồng bộ. Giả thuyết 2: gửi lại tạo yêu cầu mới mà thiếu cơ chế nhận diện cùng một yêu cầu. Đối chiếu mã yêu cầu, phản hồi và trạng thái nguồn trước khi chọn cách sửa.
- Given đã nhấn gửi nhưng chưa xác nhận, When kết nối mất, Then giữ dữ liệu và hiển thị “Chưa xác nhận gửi”, không báo chắc chắn chưa gửi.
- Given kết nối được khôi phục, When người dùng mở lại, Then tra trạng thái theo cùng mã yêu cầu và hiển thị kết quả máy chủ trước khi đề nghị gửi lại.
- Given yêu cầu đã được nhận, When cùng yêu cầu được gửi lại, Then chỉ có một yêu cầu nghiệp vụ và trả về mã đã tồn tại. Cần kiểm tra cả danh sách lẫn dữ liệu nguồn, không chỉ ẩn một dòng trùng trên màn hình.
- Không suy ra “người dùng không thấy giá trị”: lỗi đang chặn kết quả và chưa đo lựa chọn hoặc lợi ích sau khi hoàn thành.

**Bài 4. Thiết kế gói quyết định nhiều lớp**

| Mẫu | Giả thuyết và can thiệp nhỏ | Phép kiểm tra và chỉ số | Điều kiện đổi quyết định |
|---|---|---|---|
| A | Định vị tạo kỳ vọng tuyển dụng; đổi lời hứa thành phân công và thông báo ca cho đội hiện có | Cho đúng đối tượng diễn giải trước dùng; ghi số hiểu đúng và nội dung kỳ vọng sai trên mẫu đã mô tả | Nếu hiểu đúng nhưng vẫn không coi việc xếp ca là ưu tiên, chuyển sang kiểm tra giá trị/phân khúc thay vì tiếp tục sửa khẩu hiệu |
| B | Khả dụng: nhầm lưu với thông báo; phân biệt nút, người nhận và trạng thái | Quan sát nhiệm vụ điều chỉnh rồi báo ca không gợi ý; đo hoàn thành độc lập và số trường hợp tưởng đã thông báo nhưng chưa gửi | Nếu giao diện rõ mà thông báo không đến, điều tra vận hành hoặc kỹ thuật, không kết luận người dùng cần học lại |
| C | Giá trị đầu-cuối bị giảm vì nhập lại; thử bản tổng hợp giờ theo người với cơ sở tham gia | Đối chiếu nguồn, số lần chép lại và tổng công sức điều phối viên cùng nhân viên; theo dõi lựa chọn khi tới kỳ xếp ca mới | Nếu vẫn phải chép vì một nhu cầu khác, mở lại yêu cầu tổng hợp; nếu không có lợi ích ròng, chưa mở rộng tự động hóa |

Điều kiện bảo vệ: không coi việc giảm công sức điều phối viên là đạt nếu nhân viên phải tự nhập lại cùng dữ liệu hoặc không xem được ca. Ngoại lệ: khi chưa có kỳ xếp ca mới, ghi chưa đủ cơ hội đo chọn lại; khi chưa có quyền xem dữ liệu giờ làm, dùng dữ liệu mô phỏng được phê duyệt. Các quyết định này gắn với cơ chế của từng mẫu, không biến các số 4/6, 3/5 và hai cơ sở thành một tỷ lệ chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “ít dùng bộ lọc báo cáo” là triệu chứng chứ chưa phải một chẩn đoán khả dụng?
2. Một người tự hoàn thành nhiệm vụ nhanh và đúng có đủ chứng minh sản phẩm có giá trị không? Vì sao?
3. Thay một từ trên trang giới thiệu và trên nút thao tác có nhất thiết thuộc cùng một loại vấn đề không?
4. Khi nào kết quả hoàn thành có hỗ trợ vẫn hữu ích, và không được dùng nó để khẳng định điều gì?
5. Vì sao thông điệp làm giảm tổng đăng ký đôi khi vẫn là cải thiện định vị? Cần kiểm tra thêm gì?
6. Nếu người dùng hiểu đúng, muốn dùng nhưng chưa được doanh nghiệp cấp quyền, đội nên chẩn đoán và hành động thế nào?

<details>
<summary>Mở đáp án tự kiểm tra 1–6</summary>

1. Cùng triệu chứng có thể do không tìm thấy bộ lọc, kết quả lọc không phục vụ quyết định, hoặc kỳ vọng một loại báo cáo khác; còn có thể thiếu dữ liệu/quyền. Cần quan sát cơ chế và kiểm tra điều kiện nền để phân biệt.
2. Chưa đủ. Hoàn thành độc lập chứng minh một phần khả dụng trong điều kiện thử; giá trị đòi hỏi kết quả đủ quan trọng so với cách cũ và tổng chi phí chuyển đổi. Một việc phụ rất dễ làm vẫn có thể không đáng dùng.
3. Không. Ở trang giới thiệu, từ đó có thể tạo kỳ vọng về đối tượng và kết quả; trên nút, nó có thể che ý nghĩa của hành động và trạng thái. Phân loại theo cơ chế, người và thời điểm thất bại, không chỉ theo câu chữ.
4. Hữu ích để khám phá các bước sau hoặc kiểm tra giá trị khi đã vượt một điểm mắc; phải ghi rõ loại trợ giúp. Không được nhập chung thành tỷ lệ tự hoàn thành hoặc khẳng định giải pháp tự phục vụ đạt cùng kết quả.
5. Thông điệp cụ thể có thể lọc bớt người sai nhu cầu, giảm kỳ vọng lệch. Cần kiểm tra hiểu đúng, số người phù hợp thực sự đạt kết quả và chất lượng trải nghiệm sau nhấp, không chỉ nhìn tỷ lệ chuyển đổi trên một mẫu đã nhỏ đi.
6. Ghi rào cản triển khai/quyền truy cập thay vì gán thiếu giá trị hay khó tìm nút. Xác minh yêu cầu với đúng người có thẩm quyền trong phạm vi được phép, không thúc ép vượt quy trình; chưa có quyền thì không lấy dữ liệu thật hoặc kết luận về trải nghiệm đầy đủ.

</details>

## Checklist nghiệm thu

- [ ] Triệu chứng mô tả hành vi, đối tượng, bối cảnh và kỳ quan sát; không viết sẵn nguyên nhân trong câu quan sát.
- [ ] Quyền truy cập, dữ liệu cần thiết, lỗi kỹ thuật và cơ hội sử dụng đã được kiểm tra hoặc ghi rõ là chưa biết.
- [ ] Có giả thuyết khả dụng, giá trị, định vị cùng dự đoán khác nhau; mỗi giả thuyết có bằng chứng có thể làm nó yếu đi.
- [ ] Nhiệm vụ thử khả dụng nêu kết quả cần đạt, không tiết lộ đường đi; hoàn thành độc lập được tách khỏi có hỗ trợ.
- [ ] Kiểm tra định vị ghi lời diễn giải trước dùng và đối chiếu lời hứa với năng lực thật, không chỉ hỏi thích thông điệp nào.
- [ ] Kiểm tra giá trị đo kết quả công việc và tổng công sức các vai trò, không chỉ nhấn nút hoặc đi hết màn hình.
- [ ] Mọi tỷ lệ có tử số, mẫu số và đơn vị rõ; không gộp các nghiên cứu độc lập hoặc tính người chưa có nhu cầu mới là từ chối dùng lại.
- [ ] Thẻ quyết định nêu can thiệp, điều ngoài phạm vi, người phụ trách, thời điểm xem lại và điều kiện đổi quyết định.
- [ ] Tiêu chí nghiệm thu bao phủ lưu nháp/gửi, xác nhận trạng thái, mất mạng và chống tạo trùng nếu có hành động gửi.
- [ ] Chứng từ và dữ liệu nghiên cứu chỉ lấy trong quyền được phép; điều kiện thiếu quyền dẫn tới dừng hoặc dùng dữ liệu mô phỏng phù hợp.
- [ ] Báo cáo nêu giới hạn mẫu, phần chưa biết và tác động sang vai trò khác; không biến bằng chứng nhỏ thành kết luận toàn thị trường.

## Kết luận

Khi một giải pháp ít được dùng, hãy tách ba câu hỏi: **đúng người có hiểu nó dành cho mình không, có thực hiện được công việc không, và kết quả có đủ đáng để đổi cách làm không**. Bổ sung kiểm tra dữ liệu, kỹ thuật và điều kiện triển khai để không bỏ sót các rào cản khác.

Giá trị của việc phân biệt nằm ở quyết định tiếp theo: sửa chỗ gây vấp khi có bằng chứng về khả dụng; thay đổi giả thuyết giải pháp hoặc phân khúc khi giá trị chưa đủ; điều chỉnh đối tượng và lời hứa khi định vị lệch. Mỗi quyết định cần gắn với bằng chứng, phạm vi áp dụng và điều kiện kiểm tra lại, thay vì được hợp thức hóa bằng một nhãn chung như “người dùng chưa thích sản phẩm”.

## Tài liệu tham khảo

- [ISO — ISO 9241-11:2018, Usability: Definitions and concepts](https://www.iso.org/): Tra cứu tiêu chuẩn về khả dụng trong bối cảnh sử dụng xác định, gồm hiệu quả, hiệu suất và sự hài lòng; tìm theo mã tiêu chuẩn trên trang chính thức.
- [GOV.UK Service Manual — User research](https://www.gov.uk/service-manual): Tra cứu các hướng dẫn “Using moderated usability testing” và nghiên cứu nhu cầu người dùng để thiết kế nhiệm vụ, quan sát và ghi kết quả không dẫn dắt.
- [Strategyzer — The Value Proposition Canvas](https://www.strategyzer.com/): Tra cứu khung công việc, nỗi đau và lợi ích của khách hàng để kiểm tra giá trị so với cách giải quyết hiện tại, không chỉ mức thích tính năng.
- [April Dunford — Obviously Awesome và phương pháp định vị sản phẩm](https://www.aprildunford.com/): Tra cứu tài liệu của tác giả về lựa chọn thay thế, khác biệt, giá trị và nhóm khách hàng phù hợp; dùng để phân biệt định vị với sửa câu quảng cáo.
