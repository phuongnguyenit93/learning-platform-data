# Tạo nhiều phương án giải quyết cùng một vấn đề trước khi lựa chọn

> **Trọng tâm bài học:** Tạo các phương án khác nhau về cơ chế giải quyết cùng một vấn đề, thay vì chỉ đổi giao diện của ý tưởng đầu tiên. **Nguyên tắc cốt lõi:** Giữ chung kết quả và ràng buộc, mở rộng lựa chọn trước khi đánh giá, rồi chọn giả định cần kiểm chứng chứ chưa cam kết xây giải pháp thắng cuộc.

## Mục tiêu học tập

- Phát biểu lại một yêu cầu tính năng thành vấn đề trung lập, tách quan sát khỏi suy đoán nguyên nhân.
- Phân loại một tập ý tưởng theo cơ chế can thiệp và nhận diện các biến thể của cùng một hướng.
- Tạo ít nhất bốn phương án có ba cơ chế khác nhau, bao gồm một lựa chọn chưa cần xây tính năng mới.
- Viết thẻ phương án nêu giả định có thể bị bác bỏ, cách kiểm chứng, rủi ro và phạm vi chưa làm.
- Lập bản ghi thu hẹp phương án có điều kiện xem xét lại, chỉ số kết quả và chỉ số bảo vệ.

Một đội sản phẩm thường có thể nghĩ ra một tính năng ngay sau khi nghe một lời phàn nàn. Điều khó hơn là tạo được vài cách giải quyết thật sự khác nhau, hiểu chúng tác động đến vấn đề bằng cơ chế nào, rồi mới quyết định đáng kiểm chứng cách nào trước.

Trong quản lý sản phẩm, mục tiêu không phải là có thật nhiều ý tưởng để lấp đầy lộ trình. Mục tiêu là tránh biến ý tưởng đầu tiên thành một cam kết tốn kém khi chưa biết còn cách nào đơn giản hơn, phù hợp hơn hoặc tạo nhiều giá trị hơn. Bài học này trình bày cách mở rộng không gian giải pháp, tạo các phương án có thể so sánh và thu hẹp chúng thành một tập nhỏ để học tiếp.

Sau bài học, bạn có thể chuyển một vấn đề đã được xác định thành nhiều hướng can thiệp, phân biệt một phương án thực sự khác với biến thể giao diện, mô tả giả thuyết đằng sau từng hướng và tổ chức một buổi tạo phương án mà chưa vội chọn người thắng.

## 1. Tách vấn đề cần giải quyết khỏi cách giải đang được đề nghị

### Một yêu cầu tính năng chưa phải là một vấn đề

Các câu như “cần thêm thông báo”, “phải có trợ lý AI” hoặc “làm lại màn hình tổng quan” đều mô tả phương tiện. Chúng chưa nói rõ người nào đang gặp trở ngại gì, trong hoàn cảnh nào và hậu quả ra sao.

Nếu bắt đầu bằng “chúng ta cần loại thông báo nào?”, đội đã ngầm chọn thông báo làm họ giải pháp. Những cách khác như loại bỏ một bước, tự động hóa công việc hay thay đổi trách nhiệm phối hợp gần như biến mất khỏi cuộc thảo luận.

Một cách phát biểu trung lập hơn là:

> Khi [nhóm người dùng] thực hiện [công việc] trong [bối cảnh], họ gặp [trở ngại quan sát được], dẫn đến [hậu quả]. Chúng ta muốn cải thiện [kết quả], trong giới hạn [ràng buộc].

Phát biểu này không bắt buộc đội phải chờ đến khi biết mọi nguyên nhân. Nó buộc đội phân biệt điều đã quan sát với điều còn đang suy đoán. Nếu bằng chứng chưa đủ để xác nhận vấn đề, các phương án tạo ra chỉ là hướng khám phá, không phải căn cứ để đưa ngay vào phát triển.

### Giữ cố định kết quả, mở cách đạt kết quả

Trong một vòng tạo phương án, cần giữ tương đối ổn định:

- Nhóm người dùng và tình huống chính đang phục vụ.
- Kết quả mong muốn, chẳng hạn hoàn thành công việc đúng hạn, giảm lỗi hoặc tự xử lý được một việc.
- Những điều không được đánh đổi, như bảo vệ dữ liệu, tính chính xác hoặc khả năng tiếp cận.
- Những giới hạn thật của vòng hiện tại, chẳng hạn thời gian thử nghiệm hoặc hệ thống bên ngoài không thể thay đổi.

Ngược lại, hãy cho phép thay đổi:

- Người hoặc hệ thống thực hiện một bước.
- Thời điểm can thiệp: trước, trong hay sau khi vấn đề xuất hiện.
- Kênh tiếp cận: trong sản phẩm, qua con người hay qua quy trình phối hợp.
- Số bước, lượng thông tin phải nhập và cách bàn giao công việc.
- Cơ chế tạo giá trị: giúp nhận biết, ngăn lỗi, loại bỏ việc, tự động hóa hoặc hỗ trợ xử lý.

Một ràng buộc phải có nguồn gốc rõ ràng. “Ban lãnh đạo đã yêu cầu nút màu xanh” không tự động chứng minh rằng mọi phương án đều phải là một nút. Đội cần làm rõ phần nào là mục tiêu bắt buộc, phần nào chỉ là cách làm từng được đề xuất.

## 2. Hiểu thế nào là các phương án thật sự khác nhau

### Khác cơ chế quan trọng hơn khác hình thức

Ba bản thiết kế cùng nhắc người dùng bổ sung hồ sơ bằng ba vị trí nút khác nhau có thể hữu ích khi tối ưu giao diện. Nhưng chúng không đại diện cho ba hướng giải quyết độc lập ở cấp thiết kế giải pháp.

Ngược lại, ba cách dưới đây tác động theo ba cơ chế khác nhau:

1. Giúp người dùng nhận biết sớm hồ sơ còn thiếu.
2. Lấy dữ liệu từ một nguồn đã có để người dùng không cần nhập lại.
3. Thay đổi quy trình để chỉ yêu cầu thông tin thật sự cần thiết ở thời điểm đó.

Cả ba có thể dẫn tới ít hồ sơ chậm hơn, nhưng phụ thuộc vào các giả định khác nhau và mang theo rủi ro khác nhau. Đó mới là sự đa dạng có ích cho quyết định sản phẩm.

| Dấu hiệu | Biến thể trong một hướng | Phương án khác hướng |
|---|---|---|
| Cách tạo thay đổi | Giữ nguyên, chỉ đổi cách trình bày | Thay đổi cơ chế hoặc phân bổ công việc |
| Giả định quyết định | Thường giống nhau | Có thể đúng, sai độc lập với hướng khác |
| Ví dụ | Email có tiêu đề A hay B | Nhắc việc so với tự động thu thập dữ liệu |
| Giá trị ở giai đoạn này | Làm rõ một hướng đã có | Mở rộng lựa chọn trước khi cam kết |

Một câu hỏi kiểm tra nhanh là: **Nếu giả định cốt lõi của hướng A sai, hướng B có còn khả năng giải quyết vấn đề không?** Nếu cả hai cùng thất bại vì một lý do giống nhau, đội có thể mới tạo các biến thể của cùng một hướng. Đây là dấu hiệu để xem xét, không phải quy tắc tuyệt đối: những hướng khác nhau vẫn có thể cùng phụ thuộc vào một điều kiện nền tảng.

### Đừng ép các phương án phải loại trừ nhau ngay từ đầu

Nhiều hướng có thể kết hợp về sau. Chẳng hạn, hệ thống tự điền phần thông tin đã biết và chỉ nhắc bổ sung phần còn thiếu. Tuy vậy, ghép mọi thứ thành một gói ngay khi nghĩ ý tưởng làm mất khả năng biết thành phần nào tạo ra giá trị.

Ở vòng đầu, hãy mô tả từng cơ chế riêng. Nếu có phương án kết hợp, ghi rõ:

- Nó kết hợp những phần nào.
- Vì sao sự kết hợp là cần thiết.
- Phần nào có thể kiểm chứng độc lập.
- Nó thêm loại phụ thuộc hoặc chi phí vận hành nào.

“Tích hợp tất cả” không phải là cách tránh quyết định. Nó thường chỉ chuyển quyết định sang một thời điểm muộn và đắt hơn.

## 3. Chuẩn bị một khung chung trước khi tạo ý tưởng

Trước buổi làm việc, người quản lý sản phẩm nên chuẩn bị một bản tóm tắt ngắn. Không cần một bộ tài liệu lớn; cần đủ thông tin để mọi người đang giải cùng một vấn đề.

### Nội dung cần có

**Vấn đề và bằng chứng.** Đưa vào hành vi quan sát được, dữ liệu liên quan và giới hạn của dữ liệu. Tách “người dùng bỏ dở ở bước tải tệp” khỏi “họ bỏ dở vì bước đó quá khó”. Câu đầu có thể là quan sát; câu sau cần thêm bằng chứng.

**Kết quả mong muốn.** Nêu thay đổi có giá trị đối với người dùng và sản phẩm. Không dùng số lượt bấm một tính năng chưa tồn tại làm mục tiêu chính của vòng khám phá giải pháp.

**Phạm vi.** Nêu rõ nhóm nào và tình huống nào đang được ưu tiên. Nếu mỗi người nghĩ về một phân khúc khác nhau, các ý tưởng có vẻ mâu thuẫn dù thực ra đang giải những bài toán khác nhau.

**Ràng buộc và khoảng tự do.** Chỉ rõ điều kiện không thể vi phạm; đồng thời ghi những giả định được phép thách thức. Ví dụ: chưa thể thay đổi hệ thống đối tác, nhưng được phép thử một quy trình hỗ trợ thủ công có kiểm soát.

**Câu hỏi còn mở.** Chẳng hạn, vấn đề chủ yếu do không biết việc cần làm, không có dữ liệu để làm hay không có quyền yêu cầu người khác cung cấp?

### Không dùng bản tóm tắt để cài sẵn đáp án

Một bản mô tả có tên “Thiết kế trợ lý nhắc hồ sơ” sẽ kéo đội vào một cách giải cụ thể. Tên phù hợp hơn là “Giảm chậm hoàn tất hồ sơ vì thiếu dữ liệu đầu vào”. Nếu một giải pháp đã được bên liên quan đề nghị, hãy ghi nó như một ứng viên, không như kết luận.

Có thể mời người từ thiết kế, kỹ thuật, nghiên cứu, hỗ trợ khách hàng và vận hành cùng tham gia. Mỗi vai trò nhìn thấy một loại rào cản khác nhau. Không nhất thiết mọi người đều phải dự toàn bộ buổi; cần bảo đảm các hiểu biết quan trọng được đưa vào trước khi chốt tập phương án.

## 4. Tạo phương án bằng nhiều góc nhìn có chủ đích

Nghĩ tự do là một điểm khởi đầu, nhưng dễ quay về các giải pháp quen thuộc. Có thể dùng một số góc nhìn dưới đây để mở rộng cách nghĩ. Không cần áp dụng tất cả trong mọi bài toán.

### 4.1. Đi dọc công việc người dùng

Chia công việc thành các bước chính, rồi hỏi tại mỗi bước:

- Điều gì cần xảy ra trước để bước này không trở thành điểm nghẽn?
- Có thể bỏ bước này mà vẫn đạt yêu cầu thực chất không?
- Ai đang có sẵn dữ liệu, quyền hạn hoặc khả năng hoàn thành bước này?
- Có thể phát hiện lỗi ngay khi nó xuất hiện thay vì ở cuối quy trình không?
- Nếu bước này không thể hoàn thành, người dùng cần đường thay thế nào?

Cách này tránh việc đội chỉ thêm tính năng vào màn hình nơi hậu quả được nhìn thấy. Một lỗi ở cuối hành trình có thể bắt nguồn từ một quyết định hoặc lần bàn giao rất sớm.

### 4.2. Đổi cơ chế can thiệp

Dùng các động từ để tạo các hướng khác nhau:

| Góc nhìn | Câu hỏi gợi mở | Ví dụ cơ chế |
|---|---|---|
| Làm rõ | Điều người dùng chưa biết là gì? | Hiển thị yêu cầu và trạng thái sớm |
| Ngăn ngừa | Có thể chặn lỗi trước khi phát sinh không? | Kiểm tra điều kiện tại lúc tạo hồ sơ |
| Loại bỏ | Có việc nào không còn cần làm không? | Bỏ yêu cầu trùng lặp đã được xác nhận là không cần |
| Tự động hóa | Hệ thống có thể làm thay phần nào? | Lấy dữ liệu từ nguồn được phép truy cập |
| Phân phối lại | Ai phù hợp nhất để xử lý phần việc này? | Giao rõ yêu cầu cho người sở hữu dữ liệu |
| Hỗ trợ | Nếu chưa tự xử lý được thì có đường nào? | Một ca hỗ trợ có phạm vi rõ ràng |

Các động từ là công cụ đặt câu hỏi, không phải danh sách tính năng bắt buộc. “Tự động hóa” chỉ có giá trị khi dữ liệu, quyền truy cập và mức độ tin cậy đủ đáp ứng công việc.

### 4.3. Thay đổi thời điểm và chủ thể

Lập một ma trận nhỏ để tạo các tổ hợp đáng xem xét:

| Chủ thể chính | Trước khi bắt đầu | Trong khi thực hiện | Khi có nguy cơ trễ |
|---|---|---|---|
| Người dùng chính | Chuẩn bị điều kiện đầu vào | Hướng dẫn tại chỗ | Cho biết việc ưu tiên tiếp theo |
| Người cộng tác | Nhận yêu cầu trước hạn | Bàn giao đúng người | Xử lý điểm nghẽn được chỉ rõ |
| Hệ thống | Thu thập phần dữ liệu đã có | Phát hiện thiếu hoặc sai | Đề xuất đường xử lý thay thế |
| Nhân sự hỗ trợ | Kiểm tra một nhóm trường hợp | Hỗ trợ tác vụ khó | Tiếp nhận ca ngoại lệ |

Không cần biến mọi ô thành một phương án. Mục đích là phát hiện những vùng đội chưa nghĩ tới. Mỗi tổ hợp vẫn phải vượt qua kiểm tra về sự liên quan, quyền riêng tư, khả năng vận hành và tác động ngoài ý muốn.

### 4.4. Đặt câu hỏi ngược và vay mượn nguyên lý

Câu hỏi ngược như “nếu không được gửi thêm thông báo thì sao?” có thể buộc đội bỏ một lối mòn. “Nếu không được yêu cầu nhập lại dữ liệu thì sao?” có thể dẫn đến phương án tái sử dụng dữ liệu hoặc rút gọn yêu cầu.

Cũng có thể nhìn sang một quy trình khác có trở ngại tương tự, chẳng hạn cách giao nhận hàng làm rõ bên đang giữ trách nhiệm. Chỉ mượn nguyên lý phù hợp như “hiển thị rõ người đang giữ bước tiếp theo”, không sao chép nguyên một sản phẩm có đối tượng, động cơ và rủi ro khác.

### 4.5. Giữ một phương án không xây mới

Đừng mặc định mọi vấn đề đều cần thêm phần mềm. Một thay đổi trong tài liệu, cách hỗ trợ, chính sách hoặc việc giữ nguyên hiện trạng để đo thêm có thể là lựa chọn hợp lý.

Phương án giữ nguyên là đường cơ sở để hỏi: lợi ích tăng thêm có đáng với chi phí và rủi ro can thiệp không? Nó không đồng nghĩa với bỏ mặc vấn đề. Nếu chỉ quan sát thêm, cần ghi rõ sẽ đo điều gì, trong bao lâu và điều kiện nào khiến đội phải hành động.

## 5. Tổ chức quá trình: mở rộng trước, đánh giá sau

### Tách thời điểm phát sinh ý tưởng khỏi thời điểm phản biện

Khi ý tưởng vừa xuất hiện đã bị chấm điểm hoặc phản bác, người tham gia dễ chỉ nói điều an toàn. Ngược lại, cấm mọi câu hỏi về tính thực tế cũng có thể tạo một tập ý tưởng không dùng được. Cách cân bằng là tách thành các nhịp có mục đích rõ:

1. **Đọc chung khung vấn đề.** Chỉ làm rõ dữ kiện, mục tiêu và ràng buộc; không tranh luận ai có giải pháp tốt nhất.
2. **Tạo ý tưởng độc lập.** Mỗi người viết các hướng ngắn trước khi nghe người có ảnh hưởng lớn nhất. Cách này giúp giảm việc cả nhóm chỉ phát triển ý đầu tiên được nói ra.
3. **Chia sẻ và mở rộng.** Người khác có thể bổ sung một cơ chế mới hoặc đặt câu hỏi để hiểu, chưa bỏ phiếu chọn.
4. **Nhóm theo cơ chế.** Gộp ý trùng lặp nhưng giữ lại khác biệt quan trọng. Không gộp “giúp biết việc” với “làm thay việc” chỉ vì cả hai nằm trên cùng một màn hình.
5. **Lấp khoảng trống.** Dùng một hoặc hai góc nhìn ở phần trước để tìm hướng chưa xuất hiện.
6. **Mô tả các ứng viên.** Dùng cùng một mẫu ngắn để tránh so sánh một bản vẽ trau chuốt với một câu ý tưởng sơ sài.
7. **Thu hẹp có lý do.** Chỉ sau khi đã có các hướng khác biệt mới bàn hướng nào nên kiểm chứng tiếp.

Một buổi khoảng một giờ có thể dành phần lớn nửa đầu cho tạo hướng và nửa sau cho mô tả, so sánh sơ bộ. Đây là ví dụ tổ chức, không phải chuẩn thời lượng. Bài toán phức tạp hoặc có nhiều bên chịu ảnh hưởng có thể cần nhiều phiên và thêm dữ liệu ở giữa.

### Vai trò của người điều phối

Người điều phối không phải người quyết định mọi ý tưởng đúng sai. Họ giữ cuộc trao đổi bám vào vấn đề, bảo đảm mọi người có cơ hội đóng góp và nhắc nhóm phân biệt ràng buộc thật với thói quen.

Nếu có người nói “hệ thống hiện tại không làm được”, cần hỏi rõ: không làm được vì giới hạn bắt buộc, vì chưa có năng lực hay vì chưa từng thử? Một giới hạn pháp lý không được đối xử giống một ước lượng công sức sơ bộ. Tuy nhiên, những phương án vi phạm điều kiện an toàn hoặc quyền dữ liệu đã biết phải được loại khỏi phạm vi, không dùng khẩu hiệu sáng tạo để bỏ qua.

Không đặt chỉ tiêu số lượng như bằng chứng chất lượng. Năm ý tưởng có cùng một cơ chế vẫn là một không gian hẹp. Ngược lại, ba hướng độc lập, được mô tả đủ rõ và có căn cứ, có thể hữu ích hơn một danh sách dài.

## 6. Viết mỗi phương án thành một giả thuyết có thể kiểm chứng

Tên ý tưởng thường khiến người nghe tự điền những chi tiết khác nhau. “Thông minh hóa quy trình” không đủ rõ để so sánh. Hãy mô tả mỗi ứng viên bằng một thẻ phương án ngắn.

```text
Tên phương án:
Người dùng và tình huống:
Trở ngại mà phương án tác động trực tiếp:
Thay đổi được đề xuất:
Cơ chế kỳ vọng: thay đổi này giúp kết quả tốt hơn bằng cách nào?
Giả định quan trọng nhất chưa được xác nhận:
Dấu hiệu cho thấy giả định có thể sai:
Cách kiểm chứng nhỏ nhất phù hợp:
Chi phí, phụ thuộc và rủi ro chính:
Phạm vi chưa làm:
```

Không cần đặc tả đầy đủ trước khi biết hướng có đáng đi tiếp không. Nhưng “cách kiểm chứng” cũng không được mơ hồ đến mức mọi kết quả đều được giải thích là thành công.

Ví dụ:

> Nếu người phụ trách biết chính xác dữ liệu nào còn thiếu và ai cần cung cấp trước hạn xử lý, họ sẽ yêu cầu đúng người sớm hơn, nhờ đó giảm số hồ sơ quá hạn vì thiếu dữ liệu. Giả định cần kiểm chứng là nguyên nhân chính nằm ở khả năng nhận biết và phối hợp, không phải ở việc dữ liệu chưa tồn tại.

Chuỗi lập luận ở đây là:

```mermaid
flowchart TD
    A["Vấn đề và kết quả chung"] --> B["Tạo các hướng khác cơ chế"]
    B --> C["Thay đổi sản phẩm hoặc quy trình"]
    C --> D["Người dùng nhận biết hoặc làm khác đi"]
    D --> E["Điểm nghẽn cụ thể giảm bớt"]
    E --> F["Kết quả công việc được cải thiện"]
    C --> G["Kiểm chứng giả định và chỉ số bảo vệ"]
    G --> H{"Có bằng chứng phù hợp?"}
    H -->|"Có"| I["Thu hẹp và chọn bước học tiếp"]
    H -->|"Không"| A
```

Các mũi tên từ thay đổi đến kết quả là chuỗi giả thuyết, không phải quan hệ nhân quả đã được xác nhận. Nhánh kiểm chứng buộc đội quay lại khung vấn đề nếu bằng chứng không ủng hộ cơ chế; không được chỉ nhìn vào số người đã dùng tính năng.

Nếu không giải thích được một mắt xích, phương án chưa đủ rõ. Có thể cần mô tả lại hoặc nghiên cứu thêm, thay vì trang trí ý tưởng bằng một con số tác động tự ước đoán.

Cách kiểm chứng nên phù hợp với giả định. Phỏng vấn có thể làm rõ hoàn cảnh và động cơ nhưng không tự chứng minh tỷ lệ hoàn thành sẽ tăng. Một bản mẫu có thể cho thấy người dùng hiểu trạng thái mới hay không, nhưng không chứng minh hệ thống tích hợp sẽ có dữ liệu đầy đủ. Thử hỗ trợ thủ công có thể kiểm tra giá trị của một kết quả trước khi tự động hóa, song vẫn cần đánh giá riêng chi phí và độ tin cậy khi mở rộng.

## 7. Sản phẩm mẫu: giảm hóa đơn chậm vì thiếu chứng từ

### 7.1. Bối cảnh học tập và khung vấn đề

Toàn bộ dữ kiện sau đây là tình huống giả định để thực hành tư duy sản phẩm, không phải số liệu chuẩn ngành.

Một sản phẩm giúp đội kế toán của doanh nghiệp nhỏ chuẩn bị hồ sơ thanh toán. Trong 200 hồ sơ đến hạn ở kỳ vừa qua:

- 148 hồ sơ hoàn tất đúng hạn.
- 52 hồ sơ hoàn tất trễ hoặc còn chưa hoàn tất tại thời điểm tổng kết.
- Trong 52 hồ sơ này, 31 hồ sơ được ghi nhận lý do chính là thiếu chứng từ đầu vào; 21 hồ sơ có lý do chính khác. Mỗi hồ sơ chỉ được gán một lý do chính trong báo cáo này.

Tỷ lệ hồ sơ chậm là 52/200 = 26%. Tỷ lệ hồ sơ chậm được gắn lý do thiếu chứng từ trên toàn bộ hồ sơ là 31/200 = 15,5%. Hai chỉ số có mẫu số và ý nghĩa khác nhau; không được gọi 31/200 là tỷ lệ chậm chung.

Dữ liệu giúp xác định một nhóm cần khám phá, nhưng chưa chứng minh vì sao chứng từ thiếu. Nhóm có thể chưa biết cần tài liệu nào, đã biết nhưng chưa tìm được, đang chờ người khác hoặc đang bị yêu cầu tài liệu không cần thiết.

Đội chọn tập trung trước vào người phụ trách hồ sơ khi chuẩn bị thanh toán. Kết quả mong muốn là giảm hồ sơ chậm do thiếu chứng từ. Chưa đặt một mức giảm kỳ vọng cụ thể khi chưa hiểu cơ chế. Những điều kiện bắt buộc gồm không làm giảm tính đúng đắn của hồ sơ, không chia sẻ chứng từ cho người không có quyền và không chuyển toàn bộ công sức sang đội hỗ trợ mà không nhìn thấy chi phí.

Vòng khám phá có hai tuần; nếu có hướng triển khai, đội dành tối đa sáu tuần cho lần thay đổi đầu tiên. Đây là ràng buộc của ví dụ, không phải cam kết rằng mọi phương án đều xây xong trong thời gian đó.

### 7.2. Mở rộng trước khi chọn

Nếu đề bài ban đầu là “gửi thêm email nhắc chứng từ”, đội có thể tạo ba mẫu email. Đổi lại thành vấn đề trung lập cho phép xuất hiện các hướng sau:

| Mã | Hướng giải quyết | Cơ chế tạo giá trị | Giả định cần chú ý |
|---|---|---|---|
| A | Hiển thị danh sách chứng từ còn thiếu ngay khi tạo hồ sơ | Giúp nhận biết sớm và chuẩn bị trước | Có thể xác định đúng yêu cầu theo từng loại hồ sơ |
| B | Tái sử dụng chứng từ hợp lệ từ nơi lưu đã được cấp quyền | Loại bỏ việc tìm và tải lại tài liệu đã có | Nguồn dữ liệu có tài liệu phù hợp, được phép dùng và còn hiệu lực |
| C | Giao yêu cầu chứng từ cho đúng người sở hữu, có trạng thái bàn giao | Giảm chờ đợi do không rõ trách nhiệm | Điểm nghẽn chủ yếu nằm ở phối hợp giữa người phụ trách và người giữ tài liệu |
| D | Rà lại quy định và bỏ yêu cầu trùng lặp không cần thiết | Giảm lượng công việc phải hoàn thành | Có yêu cầu thực sự dư thừa và người có thẩm quyền cho phép thay đổi |
| E | Dịch vụ hỗ trợ kiểm tra trước hạn cho một nhóm hồ sơ | Dùng hỗ trợ có mục tiêu để phát hiện và xử lý thiếu sót | Hỗ trợ sớm tạo khác biệt, với chi phí chấp nhận được |
| F | Giữ quy trình hiện tại, bổ sung quan sát điểm phát sinh thiếu chứng từ | Tránh xây sai khi nguyên nhân còn chưa rõ | Chi phí chờ thêm thấp hơn rủi ro hành động thiếu căn cứ trong vòng ngắn này |

Các phương án không chỉ khác chỗ hiển thị. A tác động đến nhận biết, B giảm thao tác bằng dữ liệu sẵn có, C thay đổi phối hợp, D loại bỏ yêu cầu, E bổ sung hỗ trợ còn F tạo thêm hiểu biết trước can thiệp. F không trực tiếp cải thiện kết quả cho người dùng trong thời gian quan sát; cần ghi nhận rõ sự đánh đổi đó.

### 7.3. Làm rõ một ứng viên mà chưa xây toàn bộ

**Phương án C: yêu cầu đúng người và làm rõ bàn giao.**

- **Tình huống:** người phụ trách biết tài liệu cần có nhưng đang chờ một đồng nghiệp cung cấp.
- **Thay đổi:** gắn từng yêu cầu còn thiếu với một người nhận hợp lệ; người phụ trách nhìn thấy yêu cầu đã gửi, đã phản hồi hay còn bị chặn.
- **Cơ chế:** làm rõ người giữ bước tiếp theo để giảm thời gian chờ do yêu cầu gửi nhầm hoặc trách nhiệm không rõ.
- **Giả định quan trọng:** trong nhóm hồ sơ bị thiếu chứng từ, sự mơ hồ về người chịu trách nhiệm là một nguồn chậm đáng kể.
- **Dấu hiệu bất lợi:** quan sát cho thấy người chịu trách nhiệm luôn rõ, nhưng tài liệu chỉ có thể phát hành sau hạn hiện tại. Khi ấy cải thiện bàn giao không xử lý đúng điểm nghẽn chính.
- **Kiểm chứng ban đầu:** xem lại một nhóm trường hợp phù hợp và theo dõi một quy trình bàn giao có hỗ trợ, chỉ với người được phép tham gia; ghi nhận thời điểm yêu cầu, người nhận, phản hồi và lý do bị chặn.
- **Rủi ro:** gửi nhầm người làm lộ thông tin; tạo thêm việc theo dõi; mọi người bỏ qua yêu cầu nếu có quá nhiều thông báo.
- **Chưa làm:** tích hợp tự động mọi kênh liên lạc hoặc xây hệ thống quản lý công việc tổng quát.

Đây là một mô tả đủ cụ thể để bàn cách học tiếp, chưa phải bằng chứng phương án C tốt hơn A hoặc B.

### 7.4. Thu hẹp để kiểm chứng, không tuyên bố người thắng sớm

Đội có thể chọn A và C để kiểm chứng trước nếu chúng tác động tới hai giả thuyết nguyên nhân còn mở và có thể học được trong vòng hai tuần. Đồng thời, đội cần khảo sát tính sẵn có và quyền sử dụng dữ liệu của B. Với D, cần làm rõ thẩm quyền thay đổi yêu cầu trước khi thử. E có thể là một hình thức thử nghiệm có kiểm soát cho một số trường hợp, không mặc nhiên là dịch vụ lâu dài.

Đây là một quyết định giả định có điều kiện, không phải thứ tự ưu tiên suy ra từ bảng số liệu. Dữ liệu 200 hồ sơ không đủ để kết luận hướng nào hiệu quả nhất. Nếu quan sát mới cho thấy nguyên nhân chủ yếu là tài liệu không thể có kịp hạn, đội phải mở lại khung vấn đề thay vì tiếp tục tối ưu nhắc nhở.

Đo lường sau này cần kết hợp:

- **Kết quả chính:** tỷ lệ hồ sơ chậm do thiếu chứng từ trên tổng hồ sơ đến hạn trong nhóm được xét.
- **Tín hiệu cơ chế:** thời gian từ phát hiện thiếu đến gửi đúng yêu cầu; thời gian chờ ở từng bước; tỷ lệ yêu cầu bị gửi sai.
- **Chỉ số bảo vệ:** lỗi hồ sơ, sự cố quyền truy cập, số lần nhắc không cần thiết và công sức hỗ trợ trên mỗi hồ sơ.

Phải giữ quy tắc phân loại lý do nhất quán và xem cả tỷ lệ chậm chung. Nếu một hồ sơ chỉ được đổi nhãn từ “thiếu chứng từ” sang lý do khác, sản phẩm chưa chắc đã tốt hơn. Muốn quy kết cải thiện cho giải pháp, thiết kế đánh giá còn phải xử lý những khác biệt về loại hồ sơ, tải công việc và các thay đổi diễn ra cùng lúc.

### 7.5. Đầu ra hoàn chỉnh: bản ghi quyết định cho vòng khám phá

Bản ghi dưới đây là **phương án thực hành đề xuất**, chưa phải kết quả thử nghiệm. Mục tiêu của đầu ra là chốt bước học tiếp trong hai tuần, không phải phê duyệt phát triển sáu tuần.

**Khung chung:** người phụ trách hồ sơ thanh toán; trở ngại là thiếu chứng từ đầu vào; kết quả theo dõi là hồ sơ chậm gắn lý do thiếu chứng từ trên tổng hồ sơ đến hạn. Đường cơ sở của kỳ đã cho là 31/200 = 15,5%; theo dõi thêm tỷ lệ chậm chung 52/200 = 26%. Không dùng các tỷ lệ này để dự đoán mức cải thiện của A hoặc C.

| Mã | Quyết định hiện tại | Bước học cụ thể và người phụ trách đề xuất | Điều kiện xem xét lại |
|---|---|---|---|
| A | Đưa vào vòng kiểm chứng | Thiết kế cùng kế toán rà các loại hồ sơ, dùng bản mẫu danh sách yêu cầu để quan sát người phụ trách nhận diện phần thiếu | Nếu yêu cầu không xác định được chính xác theo loại hồ sơ, dừng mở rộng danh sách và làm rõ quy tắc trước |
| B | Giữ lại, kiểm tra tiền đề | Kỹ thuật cùng người quản lý dữ liệu lập danh sách nguồn, hiệu lực tài liệu và quyền sử dụng; chưa tự động nhập dữ liệu | Chỉ đưa vào thử khi có nguồn phù hợp và quyền sử dụng đã được xác nhận |
| C | Đưa vào vòng kiểm chứng | PM cùng vận hành theo dõi bàn giao có hỗ trợ cho các ca đủ điều kiện; ghi người nhận, thời điểm, phản hồi và lý do chặn | Nếu người nhận đã rõ nhưng tài liệu chưa thể phát hành, quay lại vấn đề thời điểm thay vì thêm thông báo |
| D | Chờ xác nhận thẩm quyền | Chủ quy trình phân biệt yêu cầu bắt buộc với yêu cầu nội bộ trùng lặp | Không bỏ yêu cầu trước khi người có thẩm quyền xác nhận được phép |
| E | Giữ làm phương tiện học có giới hạn | Vận hành ghi riêng phút hỗ trợ trên từng hồ sơ trong các ca hỗ trợ được phép | Nếu hỗ trợ trở thành làm thay thường xuyên, đánh giá lại chi phí trước khi coi là giải pháp mở rộng |
| F | Giữ làm đường cơ sở quan sát | PM tiếp tục ghi lý do chậm nhất quán trong vòng hai tuần; so sánh loại hồ sơ và tải công việc | Kết thúc vòng hai tuần phải quyết định học tiếp, điều chỉnh hay dừng; không kéo dài quan sát vô hạn |

**Quy tắc vận hành thử C:** chỉ nhận ca mà người phụ trách biết tài liệu cần có và có thể xác minh người nhận hợp lệ. Yêu cầu bàn giao ghi mã hồ sơ, loại chứng từ còn thiếu, người chịu trách nhiệm, trạng thái và mốc cần phản hồi đã thống nhất. Không đưa nội dung chứng từ nhạy cảm vào một thông báo chung.

| Trường hợp | Tiêu chí chấp nhận Given–When–Then |
|---|---|
| Bàn giao hợp lệ | **Given** người phụ trách và người nhận đều có quyền phù hợp, **When** tạo yêu cầu cho chứng từ còn thiếu, **Then** yêu cầu có đúng người nhận, trạng thái ban đầu và thời điểm gửi để theo dõi thời gian chờ |
| Chứng từ được cung cấp | **Given** người nhận đã cung cấp tài liệu, **When** người phụ trách kiểm tra hiệu lực và tính phù hợp, **Then** chỉ chuyển sang hoàn tất khi kiểm tra đạt; ghi thời điểm hoàn tất và dừng nhắc yêu cầu đó |
| Không rõ hoặc không đủ quyền | **Given** chưa xác minh được người nhận hoặc quyền truy cập, **When** chuẩn bị gửi, **Then** giữ yêu cầu ở trạng thái bị chặn, không gửi chứng từ và chuyển việc xác minh cho người phụ trách |
| Tài liệu chưa thể phát hành | **Given** người giữ tài liệu đã rõ nhưng tài liệu chỉ có sau hạn, **When** ghi nhận phản hồi, **Then** lưu lý do bị chặn và chuyển chủ quy trình xem xét mốc công việc; không coi gửi thêm nhắc nhở là cách giải quyết |

**Nhật ký cần thu:** mã ca không chứa nội dung chứng từ, loại hồ sơ, thời điểm phát hiện thiếu, thời điểm gửi đúng yêu cầu, thời điểm phản hồi, kết quả kiểm tra, lý do chặn và phút hỗ trợ. Giới hạn người xem và thời gian lưu theo chính sách hiện có của tổ chức; không thu thêm dữ liệu chỉ để làm báo cáo đẹp.

**Cổng quyết định cuối vòng:** PM tổng hợp bằng chứng về nhận biết ở A và phối hợp ở C, cùng lỗi hồ sơ, sự cố quyền và công sức hỗ trợ. Nếu cơ chế chưa được quan sát hoặc có sự cố quyền truy cập, không đề nghị mở rộng; dừng phần có rủi ro và sửa thiết kế. Nếu cơ chế có tín hiệu tốt, đề nghị một thử nghiệm tiếp theo đủ sức đánh giá kết quả, không tuyên bố đã chứng minh tác động chỉ từ bản mẫu hay một nhóm nhỏ. Việc quan sát một sự cố quyền là điều kiện dừng thử, không phải ngưỡng rủi ro được phép tiêu hết.

### 7.6. Ba lựa chọn thiết kế và lý do

1. **Tách A khỏi C:** A kiểm tra nhận biết, C kiểm tra phối hợp. Giữ riêng giúp biết mắt xích nào có vấn đề; gộp ngay sẽ khó phân biệt người dùng làm tốt hơn vì biết cần gì hay vì đã gửi đúng người.
2. **Giữ B, D sau cổng điều kiện bắt buộc:** quyền dùng dữ liệu và thẩm quyền bỏ yêu cầu không phải điểm số có thể bù bằng lợi ích dự đoán. Điều này bảo toàn chất lượng hồ sơ và tránh làm lộ chứng từ khi đang khám phá.
3. **Giữ F và đo chi phí E:** đường cơ sở giúp tránh mặc định rằng cứ xây mới là tốt hơn; thời gian hỗ trợ giúp nhìn thấy công sức bị chuyển sang vận hành. Cả hai ngăn đội nhầm việc tạo thêm hoạt động với tạo thêm giá trị.

Hai nhánh ngoại lệ trong tiêu chí chấp nhận cho thấy giới hạn của cơ chế C: không đủ quyền thì không gửi; tài liệu chưa tồn tại thì phải xem lại mốc công việc. Quy trình bàn giao rõ hơn không thể tự sửa cả hai vấn đề đó.

## 8. Thu hẹp tập phương án mà không đánh mất khả năng học

Tạo nhiều hướng không có nghĩa là đội phải xây thử tất cả. Sau vòng mở rộng, hãy thu hẹp theo một trình tự rõ ràng.

### Lọc điều kiện bắt buộc trước

Loại hoặc thiết kế lại các hướng không đáp ứng quyền dữ liệu, tính an toàn hay điều kiện bắt buộc của bài toán. Tách rõ “không được phép làm” với “có thể làm nhưng chưa phù hợp lúc này”. Không nên làm một phương án vi phạm trở nên hấp dẫn bằng cách cộng điểm lợi ích vào bảng điểm.

### So sánh trên cùng một mặt bằng

Dùng cùng các câu hỏi cho mỗi ứng viên:

- Nó tác động trực tiếp tới trở ngại nào của nhóm người dùng ưu tiên?
- Cơ chế tạo giá trị có hợp lý không và hiện có bằng chứng gì?
- Điều gì phải đúng để nó hiệu quả? Điều nào chưa biết là nguy hiểm nhất?
- Chi phí phát triển, vận hành và thay đổi hành vi nằm ở đâu?
- Có phụ thuộc bên ngoài hoặc hệ quả với nhóm người dùng khác không?
- Có cách kiểm chứng nhỏ, có thể đảo ngược và cho kết quả hữu ích không?

Không lấy số lượt thích trong buổi họp làm bằng chứng về giá trị người dùng. Bình chọn có thể giúp nhìn thấy sự quan tâm hoặc bất đồng, nhưng quyết định vẫn cần lý do và người chịu trách nhiệm rõ ràng.

Khi dùng ước lượng, hãy ghi mức độ chắc chắn. Một ý tưởng đã có bản mẫu không tự nhiên ít rủi ro hơn một hướng chưa có hình vẽ. Ngược lại, một hướng mới lạ không tự nhiên tạo ra tác động lớn. Tránh tạo cảm giác chính xác giả bằng các điểm số chi tiết khi phần lớn đầu vào chỉ là phỏng đoán.

### Chọn bước học tiếp, ghi lại điều kiện xem xét lại

Đầu ra hữu ích có thể là:

- Một hoặc hai hướng cần kiểm chứng trước và lý do.
- Hướng tạm giữ lại, kèm điều kiện khiến nó đáng xem xét.
- Hướng bị loại cùng ràng buộc hoặc bằng chứng dẫn đến quyết định.
- Giả định chưa biết quan trọng nhất của từng hướng đi tiếp.
- Người phụ trách bước học tiếp, thời hạn và dấu hiệu để tiếp tục, điều chỉnh hoặc dừng.

Không cần một danh sách dự phòng quá dài. Chỉ cần đủ thông tin để đội không phải lặp lại cuộc tranh luận từ đầu khi học được điều mới. Lộ trình sản phẩm nên phản ánh quyết định đã có căn cứ, không đưa toàn bộ ý tưởng vừa phát sinh thành lời hứa với bên liên quan.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Mở đầu bằng giải pháp của người có quyền quyết định | Đội chỉ tối ưu một ý tưởng đã được mặc định | Bắt đầu bằng khung vấn đề; viết độc lập trước khi chia sẻ |
| Đổi màu, kênh hoặc vị trí rồi tính là hướng mới | Tập phương án trông rộng nhưng cùng phụ thuộc một giả định | Nhóm theo cơ chế; chủ động tìm cách loại bỏ hoặc phân phối lại công việc |
| Chọn ý tưởng có bản vẽ đẹp nhất | So sánh độ hoàn thiện trình bày thay vì chất lượng hướng đi | Chuẩn hóa thẻ phương án trước khi đánh giá |
| Chỉ xét công sức lập trình | Bỏ sót gánh nặng hỗ trợ, vận hành và hành vi | Ghi tổng công việc phát sinh, kể cả phần chuyển sang người khác |
| Gộp mọi hướng thành một “giải pháp toàn diện” | Phạm vi lớn và không biết thành phần nào có tác dụng | Kiểm chứng từng cơ chế hoặc từng phần kết hợp có lý do |
| Coi thiếu bằng chứng là bằng chứng không có giá trị | Loại bỏ hướng mới trước khi tìm cách học | Tách mức hấp dẫn của giả thuyết khỏi độ chắc chắn hiện tại |
| Cứ tạo thêm ý tưởng để tránh quyết định | Khám phá kéo dài mà không học thêm | Chốt câu hỏi cần giải đáp và thời điểm thu hẹp |
| Tìm nhiều hướng nhưng mọi hướng đều sai nhóm nguyên nhân | Đa dạng hình thức, không cải thiện vấn đề thật | Quay lại quan sát công việc và điều chỉnh khung vấn đề |

## Bài thực hành

Các bài độc lập dưới đây tăng dần từ nhận diện cơ chế đến thiết kế bộ phương án. Dữ kiện ở từng bài là giả định để học, không phải kết quả nghiên cứu thật.

### Bài 1. Phân loại ý tưởng theo cơ chế

**Đầu vào:** một ứng dụng hẹn lịch có 60 lượt đăng ký bỏ dở trong kỳ, nhưng chưa biết nguyên nhân. Đội đề xuất năm ý: (a) email nhắc quay lại, (b) thông báo đẩy nhắc quay lại, (c) biểu ngữ nhắc khi mở ứng dụng, (d) chỉ hỏi thông tin bắt buộc để giữ lịch, bổ sung thông tin khác sau, (e) tự điền thông tin từ hồ sơ người dùng đã cho phép sử dụng. Chưa có bằng chứng về tác dụng của ý nào.

**Đầu ra:** nhóm năm ý theo cơ chế, nêu số hướng khác nhau ở cấp cơ chế và viết một câu về điều chưa thể kết luận từ số 60. Không chấm điểm giao diện hoặc tự suy ra nguyên nhân bỏ dở.

### Bài 2. Xử lý ràng buộc và trường hợp biên

**Đầu vào:** cổng đăng ký đào tạo yêu cầu chứng nhận còn hiệu lực. Ba hướng đang xem xét là P: nhắc tải chứng nhận sớm; Q: lấy lại chứng nhận từ kho đối tác; R: cho nhân viên hỗ trợ kiểm tra theo yêu cầu. Kho đối tác chưa xác nhận quyền tái sử dụng, hỗ trợ có tối đa hai giờ mỗi tuần. Có học viên chỉ được đơn vị phát hành cấp chứng nhận sau hạn đăng ký.

**Đầu ra:** lập ba dòng P/Q/R gồm cơ chế, điều kiện được thử và rủi ro; thêm một cách xử lý cho ca chứng nhận có sau hạn mà không bỏ yêu cầu hợp lệ. Ghi rõ điều nào phải chờ người có thẩm quyền, không tự coi có quyền truy cập là được tái sử dụng.

### Bài 3. Viết thẻ phương án và phép kiểm chứng

**Đầu vào:** sản phẩm quản lý yêu cầu bảo trì quan sát được 18 trong 90 yêu cầu đang chờ bàn giao ở cuối tuần. Chưa biết do người nhận không rõ hay do thiếu linh kiện. Trong một tuần khám phá, đội được phép quan sát các ca đã đồng ý tham gia và thử bàn giao có hỗ trợ, chưa được thay đổi hệ thống kho hoặc hứa ngày hoàn tất mới.

**Đầu ra:** viết một thẻ theo mẫu phần 6 cho hướng làm rõ người nhận; thêm một hướng khác cơ chế, một tín hiệu có thể bác bỏ hướng đầu, cùng một chỉ số bảo vệ. Nêu cách học trong một tuần mà không tuyên bố đã chứng minh giảm thời gian hoàn tất toàn bộ yêu cầu.

### Bài 4. Tổng hợp tập phương án và quyết định học tiếp

Dùng tình huống 200 hồ sơ ở phần 7. Bạn có hai tuần khám phá trước khi đề nghị một thay đổi sản phẩm. Bạn không được giảm tính đúng đắn của hồ sơ hoặc chia sẻ chứng từ cho người không có quyền.

a. Viết lại vấn đề bằng một đoạn không chứa tên tính năng hay công nghệ.

b. Tạo ít nhất bốn phương án. Trong đó phải có ba cơ chế can thiệp khác nhau và một phương án không đòi hỏi xây tính năng mới ngay.

c. Với mỗi phương án, nêu một giả định có thể sai. Đánh dấu điều nào dựa vào dữ kiện đã cho và điều nào do bạn giả định thêm.

d. Chọn hai hướng để học tiếp. Giải thích tại sao việc học về hai hướng đó hữu ích hơn việc ngay lập tức xây tất cả.

e. Mô tả một thông tin mới có thể khiến bạn đổi quyết định.

Trước khi xem phần đối chiếu, tự hỏi: nếu xóa tên tính năng khỏi bài làm, bạn có còn giải thích được mỗi phương án thay đổi công việc của người dùng bằng cách nào không?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** (a), (b), (c) cùng hướng nhắc người dùng; (d) giảm lượng công việc ban đầu; (e) tự động hóa nhập liệu từ nguồn được phép. Có ba hướng ở cấp cơ chế trong tập này, không phải năm. Số 60 chỉ mô tả lượng bỏ dở, chưa cho biết tỷ lệ nếu thiếu tổng lượt đăng ký và chưa chứng minh quên là nguyên nhân. Vì vậy không chọn thông báo chỉ vì có ba biến thể của nó.

**Bài 2.**

| Hướng | Cơ chế | Điều kiện được thử | Rủi ro cần chặn |
|---|---|---|---|
| P | Giúp biết và chuẩn bị sớm | Xác định đúng loại chứng nhận, hạn và người nhận | Nhắc sai hoặc nhắc một việc người học chưa thể làm |
| Q | Loại bỏ tải lại tài liệu sẵn có | Xác nhận quyền tái sử dụng, đúng người và còn hiệu lực | Dùng sai dữ liệu hoặc dùng chứng nhận hết hạn; chưa đủ điều kiện thì chỉ khảo sát tiền đề |
| R | Hỗ trợ kiểm tra có mục tiêu | Người xem có quyền; chọn phạm vi phù hợp hai giờ mỗi tuần | Tạo hàng chờ vượt năng lực hoặc chuyển gánh nặng sang hỗ trợ |

Với chứng nhận chỉ có sau hạn, ghi trạng thái bị chặn và đề nghị chủ quy trình xem xét mốc đăng ký hoặc một cơ chế chờ xác minh được phê duyệt. Không tự cho qua điều kiện hợp lệ. Nhắc sớm không tạo ra tài liệu chưa được phát hành nên cần xử lý nguyên nhân về thời điểm.

**Bài 3.** Thẻ mẫu: *Tên* là “Bàn giao rõ người nhận”; *người dùng* là người điều phối yêu cầu bảo trì đang chờ; *trở ngại* là chưa rõ ai giữ bước tiếp theo, đây vẫn là giả thuyết; *thay đổi* là chỉ định người nhận đã xác nhận và ghi trạng thái; *cơ chế* là giảm chờ vì gửi nhầm hoặc không ai nhận; *giả định quan trọng* là sự mơ hồ bàn giao có vai trò đáng kể trong các ca chờ. *Dấu hiệu bác bỏ* là các ca quan sát đều có người nhận rõ nhưng chưa có linh kiện. *Cách kiểm chứng* là xem lại ca đồng ý tham gia và theo dõi bàn giao có hỗ trợ trong một tuần, ghi lúc chỉ định, xác nhận và lý do bị chặn. *Chi phí, phụ thuộc, rủi ro* gồm thời gian điều phối, người nhận có quyền và nguy cơ giao sai; *chưa làm* là thay kho hoặc cam kết ngày mới. Hướng khác cơ chế là giúp phát hiện thiếu linh kiện sớm bằng danh sách kiểm tra thủ công đã được phép, thay vì chỉ rõ người nhận. Chỉ số bảo vệ là số ca giao nhầm hoặc phút hỗ trợ mỗi ca. Thời gian xác nhận người nhận có thể phản ánh cơ chế, nhưng không chứng minh thời gian hoàn tất giảm nếu nút thắt vẫn là linh kiện.

**Bài 4.** Một đáp án tham khảo:

- **Vấn đề:** trong kỳ có 31 trên 200 hồ sơ đến hạn được gắn lý do chậm chính là thiếu chứng từ. Người phụ trách cần hoàn tất hồ sơ đúng hạn mà không giảm tính đúng đắn hoặc chia sẻ sai quyền; nguyên nhân thiếu vẫn cần làm rõ.
- **Bốn hướng và giả định:** A làm rõ danh sách thiếu, giả định người phụ trách chưa biết yêu cầu; B tái sử dụng chứng từ, giả định có dữ liệu phù hợp và quyền dùng; C làm rõ bàn giao, giả định người giữ bước tiếp theo chưa rõ; F quan sát thêm không xây mới, giả định có thể học đủ điều hữu ích trong hai tuần với chi phí chờ chấp nhận được. Các giả định này không suy ra trực tiếp từ báo cáo 200 hồ sơ. Dữ kiện đã cho chỉ gồm quy mô, số hoàn tất, số chậm và lý do chính được ghi nhận.
- **Chọn A và C để học tiếp:** thử bản mẫu nhận diện yêu cầu và bàn giao có hỗ trợ riêng rẽ, vì chúng kiểm tra hai cơ chế khác nhau trong phạm vi ngắn; B chờ xác minh quyền và nguồn. Chưa xây tất cả vì như vậy vừa tăng chi phí vừa che khuất cơ chế tạo kết quả. Lưu lại vai trò phụ trách và cổng quyết định như bản ghi phần 7.5.
- **Thông tin làm đổi quyết định:** nếu tài liệu thường chỉ có sau hạn thì giảm nhắc và xem lại mốc công việc với chủ quy trình; điều này bác bỏ giả định rằng biết hoặc giao sớm tự nó đủ giải quyết phần chậm chính.

Các tiêu chí tự đối chiếu cho bài tổng hợp:

Không có một tập phương án duy nhất đúng. Một bài làm tốt phải giữ được các điểm sau:

- **Phát biểu vấn đề không nhảy cóc sang nguyên nhân.** Bạn có thể nói có 31 hồ sơ bị gắn lý do chính là thiếu chứng từ; chưa được khẳng định cả 31 hồ sơ đều chậm do không nhận được thông báo.
- **Các phương án khác cơ chế.** Nhắc qua email, thông báo đẩy và biểu ngữ chưa đủ làm thành ba hướng ở cấp này nếu đều chỉ nhằm nhắc cùng một việc.
- **Có lựa chọn ngoài xây tính năng.** Rà soát quy trình có thẩm quyền, hỗ trợ có kiểm soát hoặc quan sát bổ sung đều có thể là ứng viên nếu phạm vi và chi phí được nêu rõ.
- **Giả định có thể bị bác bỏ.** “Người dùng sẽ thích” quá chung. “Người phụ trách biết tài liệu thiếu nhưng thường không xác định được người cung cấp” cụ thể hơn và có thể đối chiếu với trường hợp thực tế.
- **Quyết định đi tiếp có điều kiện.** Bạn được chọn các hướng khác A và C nếu lý giải hợp lý, không bịa thêm bằng chứng và có cách học phù hợp với hai tuần.
- **Chỉ số đúng mục đích.** Tỷ lệ chậm chung là 26%; tỷ lệ chậm gắn thiếu chứng từ trên toàn bộ hồ sơ là 15,5%. Không dùng số lượt mở thông báo làm bằng chứng duy nhất rằng vấn đề đã được giải quyết.

Một thông tin có thể làm đổi quyết định là: phần lớn chứng từ thiếu chỉ được đối tác phát hành sau ngày hạn hiện tại. Khi đó, các hướng làm rõ hoặc nhắc sớm có thể vẫn hỗ trợ phối hợp, nhưng khó tự loại bỏ nguyên nhân chính. Đội cần xem lại cách thiết kế mốc công việc, điều kiện xử lý hoặc phạm vi vấn đề cùng người có thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhiều biến thể giao diện chưa chắc mở rộng không gian giải pháp?
2. Sự khác nhau giữa ràng buộc bắt buộc và một cách làm quen thuộc là gì?
3. Vì sao nên viết ý tưởng độc lập trước khi chia sẻ trong nhóm có người ảnh hưởng lớn?
4. Một bản mẫu được người dùng thao tác thành công chứng minh được gì và chưa chứng minh được gì?
5. Vì sao phải mô tả riêng các cơ chế trước khi kết hợp chúng thành một giải pháp?
6. Khi nào lựa chọn không xây mới vẫn là một quyết định chủ động, thay vì trì hoãn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giao diện khác nhưng cùng yêu cầu người dùng nhớ và làm một việc có thể cùng phụ thuộc vào một giả định. Cần thay đổi cơ chế hoặc phân bổ công việc để mở thêm hướng có khả năng hữu ích khi giả định đó sai.
2. Ràng buộc bắt buộc có căn cứ như quyền dữ liệu, độ chính xác hay giới hạn thật của vòng thử; cách làm quen thuộc chỉ là một ứng viên có thể thay đổi. Nhầm hai loại sẽ loại bỏ phương án tốt hoặc vi phạm điều kiện không được đánh đổi.
3. Viết độc lập giảm việc cả nhóm bị neo vào ý nói đầu tiên hoặc ý của người có quyền. Nó tạo cơ hội ghi nhận nhiều góc nhìn trước khi tranh luận, nhưng không tự bảo đảm các ý đã khác cơ chế.
4. Nó có thể cho thấy người dùng hiểu và thực hiện được tác vụ trong điều kiện thử. Nó chưa chứng minh dữ liệu tích hợp đủ tin cậy, người dùng sẽ dùng lâu dài hay tỷ lệ hoàn tất ngoài thực tế sẽ tăng; các giả định đó cần cách kiểm chứng riêng.
5. Tách riêng giúp thấy giả định, chi phí và tín hiệu của từng thành phần. Nếu kết hợp ngay, kết quả tốt hoặc xấu khó giải thích và phạm vi thường phình lên; chỉ kết hợp khi chỉ rõ lợi ích và phụ thuộc của sự kết hợp.
6. Khi có câu hỏi cần học, thời hạn, cách thu bằng chứng và điều kiện quyết định sau đó. Nếu chỉ nói “đợi thêm dữ liệu” mà không có điểm dừng hay chi phí chờ thì chưa phải một phương án quan sát có kỷ luật.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu vấn đề nêu người dùng, bối cảnh, trở ngại và kết quả mà không cài sẵn tên tính năng.
- [ ] Tách dữ kiện quan sát khỏi suy đoán nguyên nhân trong bản tóm tắt và từng thẻ phương án.
- [ ] Mọi phương án được so sánh cho cùng một nhóm người dùng và kết quả ưu tiên, hoặc ghi rõ khi phạm vi khác nhau.
- [ ] Nhóm ý theo cơ chế và chỉ rõ những ý chỉ là biến thể, không dùng số ý tưởng làm bằng chứng đa dạng.
- [ ] Có ít nhất một lựa chọn chưa xây mới với chi phí, câu hỏi cần học và mốc xem xét lại.
- [ ] Mỗi hướng đi tiếp có giả định có thể sai, dấu hiệu bác bỏ và cách kiểm chứng phù hợp với giả định.
- [ ] Kiểm tra quyền dữ liệu, tính đúng đắn và thẩm quyền trước khi thử, không bù vi phạm bằng điểm lợi ích.
- [ ] Ghi đường xử lý khi không đủ quyền, thiếu dữ liệu hoặc điều kiện cần chưa thể có đúng hạn.
- [ ] Tách chỉ số kết quả, tín hiệu cơ chế và chỉ số bảo vệ; nêu mẫu số, kỳ và phạm vi khi dùng tỷ lệ.
- [ ] Bản ghi quyết định nêu hướng đi tiếp, hướng giữ lại hoặc loại, lý do, người phụ trách và điều kiện dừng hoặc xem xét lại.

## Tổng kết

Hãy giữ một câu hỏi ở đầu mỗi cuộc thảo luận thiết kế giải pháp: **Chúng ta đã có những cách thực sự khác nhau để đạt kết quả này chưa, hay mới có nhiều phiên bản của ý tưởng đầu tiên?**

Tạo phương án là một bước mở rộng lựa chọn có kỷ luật. Làm tốt bước này giúp kiểm chứng giả thuyết đúng chỗ, ưu tiên dựa trên giá trị và bằng chứng, giữ lộ trình khỏi bị khóa sớm vào một tính năng, đồng thời tạo cơ sở rõ ràng để dùng số liệu điều chỉnh hướng phát triển sau khi triển khai.

## Tài liệu tham khảo

- [Design Council — Framework for Innovation](https://www.designcouncil.org.uk/): tra cứu mô hình Double Diamond và sự tách biệt giữa mở rộng, thu hẹp trong khám phá và phát triển giải pháp; bắt đầu từ trang chính thức để tìm mục Framework for Innovation.
- [IDEO.org — Design Kit](https://www.designkit.org/): tra cứu các phương pháp Brainstorm và How Might We để biến khung vấn đề thành nhiều hướng ý tưởng trước khi tinh lọc.
- [Google — Design Sprint Kit](https://designsprintkit.withgoogle.com/): tra cứu các giai đoạn Sketch, Decide, Prototype và Validate để phân biệt tạo phương án, chọn hướng và kiểm chứng bằng bản mẫu.
