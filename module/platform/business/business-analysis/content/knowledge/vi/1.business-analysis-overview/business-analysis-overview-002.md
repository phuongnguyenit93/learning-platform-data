# Mối liên hệ giữa nhu cầu, vấn đề, cơ hội, giải pháp và kết quả

Một yêu cầu như “hãy xây ứng dụng duyệt phiếu” chưa cho biết tổ chức đang cần điều gì. Người đề xuất có thể muốn giảm thời gian chờ, ngăn phiếu đi sai cấp hoặc biết phiếu đang nằm ở đâu. Các nhu cầu này có thể dẫn đến những giải pháp khác nhau và cũng cần những cách đánh giá khác nhau.

Trong phân tích nghiệp vụ, BA nối điều tổ chức cần đạt với thay đổi có thể thực hiện, rồi kiểm tra thay đổi đó có tạo ra kết quả mong muốn hay không. Mối nối này giúp tránh tình trạng bàn giao đúng chức năng nhưng vấn đề nghiệp vụ vẫn còn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nhu cầu, vấn đề, cơ hội, yêu cầu, giải pháp, đầu ra và kết quả.
- Chuyển một đề xuất giải pháp thành chuỗi lập luận có bằng chứng.
- So sánh các hướng thay đổi dựa trên nhu cầu và giới hạn thực tế.
- Đặt phép đo để biết giải pháp có cải thiện hoạt động hay chỉ tạo thêm chức năng.
- Áp dụng các khái niệm vào tình huống duyệt phiếu với quy tắc nghiệp vụ rõ ràng.

## 1. Mỗi khái niệm trả lời một câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong duyệt phiếu |
|---|---|---|
| Nhu cầu | Tổ chức hoặc bên liên quan cần đạt được điều gì? | Xử lý chi tiêu kịp thời và kiểm soát đúng thẩm quyền. |
| Vấn đề | Điều gì đang cản trở nhu cầu đó? | Phiếu đủ điều kiện phải chờ lâu hoặc được gửi đến sai cấp duyệt. |
| Cơ hội | Thay đổi nào có thể tạo thêm giá trị? | Dùng dữ liệu sẵn có để phân luồng rõ ràng và theo dõi hàng chờ. |
| Yêu cầu | Điều kiện hoặc khả năng nào cần có để đáp ứng nhu cầu? | Chỉ chọn cấp duyệt sau khi số tiền hợp lệ và chứng từ đầy đủ. |
| Giải pháp | Tổ hợp thay đổi nào sẽ đáp ứng các yêu cầu? | Quy trình tiếp nhận mới, biểu mẫu, quy tắc phân luồng và cách vận hành hàng chờ. |
| Đầu ra | Dự án hoặc nhóm thực hiện bàn giao thứ gì? | Biểu mẫu đã triển khai, quy tắc cấu hình, tài liệu hướng dẫn, báo cáo. |
| Kết quả | Hoạt động thực tế thay đổi như thế nào? | Thời gian chờ giảm và tỷ lệ phân sai cấp giảm. |
| Giá trị | Kết quả đó có ích gì đối với các bên liên quan, xét cả chi phí và bất lợi? | Người đề nghị nhận quyết định sớm hơn, cấp duyệt bớt xử lý nhầm, trong khi chi phí vận hành phù hợp. |

Các từ này không có quan hệ một đối một. Một nhu cầu có thể liên quan nhiều vấn đề; một giải pháp có thể giải quyết một phần vấn đề; một kết quả có thể chịu tác động của nhiều thay đổi.

### Nhu cầu không nhất thiết bắt đầu từ một sự cố

Có thể xuất phát từ vấn đề hiện hữu: “Phiếu bị chuyển qua nhiều người nên thanh toán chậm”. Cũng có thể xuất phát từ cơ hội: “Sắp mở thêm chi nhánh, cần chuẩn bị khả năng xử lý khối lượng phiếu lớn hơn”. Trong trường hợp thứ hai, hệ thống hiện tại chưa hỏng, nhưng tổ chức vẫn có lý do để thay đổi.

Nhu cầu phải gắn với người hoặc tổ chức cụ thể. “Nhanh hơn” đối với người đề nghị có thể làm tăng tải cho người duyệt. BA cần tìm điểm cân bằng và làm rõ ai có quyền quyết định các đánh đổi đó.

### Vấn đề không đồng nghĩa với nguyên nhân

“Thời gian chờ dài” là biểu hiện có thể quan sát. “Không có phần mềm” thường chỉ là một giả thuyết về nguyên nhân hoặc một cách nói gắn sẵn giải pháp. Nguyên nhân thực có thể là phân công không rõ, người duyệt quá tải, dữ liệu đầu vào kém hoặc quy tắc bị hiểu khác nhau.

BA cần tách:

- **Quan sát:** Phiếu P07 đã được chuyển đến trưởng bộ phận.
- **Đối chiếu quy tắc:** Phiếu hợp lệ, đủ chứng từ, số tiền đúng 20 triệu đồng nên phải đến giám đốc.
- **Giả thuyết nguyên nhân:** Người xử lý hiểu nhầm rằng đúng 20 triệu đồng vẫn thuộc trưởng bộ phận.
- **Bằng chứng cần bổ sung:** Phỏng vấn người xử lý, xem hướng dẫn hiện hành và kiểm tra các phiếu tại ranh giới 20 triệu đồng.

Chỉ hai dòng đầu chưa đủ để kết luận nguyên nhân ở dòng thứ ba.

### Đầu ra hoàn thành chưa chứng minh kết quả đã đạt

“Đã triển khai chức năng phân luồng” là đầu ra. “Tỷ lệ sai cấp giảm từ mức nền xuống mức mục tiêu” là kết quả cần có dữ liệu sau triển khai.

Một biểu mẫu đúng quy tắc có thể giảm sai cấp nhưng không làm giảm thời gian chờ nếu người duyệt không có thời gian xử lý. Ngược lại, thời gian chờ có thể giảm do tăng nhân sự, dù chức năng mới không đóng góp đáng kể. BA cần kiểm tra cả cơ chế tạo thay đổi lẫn dữ liệu đo được.

## 2. Dùng chuỗi lập luận để nối nhu cầu với giá trị

```mermaid
flowchart LR
    N[Nhu cầu] --> P[Vấn đề hoặc cơ hội]
    P --> O[Kết quả mong muốn]
    O --> R[Yêu cầu và tiêu chí đánh giá]
    R --> S[Phương án giải pháp]
    S --> D[Đầu ra được đưa vào sử dụng]
    D --> K[Kết quả thực tế]
    K --> V[Đánh giá giá trị]
    V --> N
```

Sơ đồ thể hiện một cách tổ chức suy nghĩ, không bắt buộc mọi dự án phải đi tuần tự một lần. Khi tìm hiểu giải pháp, BA có thể phát hiện giả định sai và quay lại sửa cách hiểu nhu cầu.

Có thể diễn đạt chuỗi bằng một đoạn ngắn:

> Bộ phận vận hành cần xử lý phiếu kịp thời và đúng thẩm quyền. Hiện có phiếu đủ điều kiện bị phân sai cấp và chờ lâu. Nhóm sẽ làm rõ quy tắc đầu vào, phân luồng theo quy tắc đã thống nhất và theo dõi hàng chờ. Sau khi áp dụng, nhóm đo thời gian chờ cùng tỷ lệ sai cấp để đánh giá mức cải thiện.

Đoạn này vẫn chưa đủ để phê duyệt một dự án. Nó giúp phát hiện những chỗ phải làm rõ: vấn đề xảy ra bao nhiêu lần, ai bị ảnh hưởng, “chờ lâu” tính từ thời điểm nào và chi phí thay đổi là bao nhiêu.

Một mẫu làm việc hữu ích là:

```text
Bên liên quan cần [khả năng hoặc trạng thái mong muốn]
để đạt [mục tiêu nghiệp vụ].
Hiện tại [quan sát có bằng chứng] gây ra [hệ quả].
Ta cân nhắc [các hướng thay đổi].
Kỳ vọng thay đổi sẽ tạo ra [kết quả đo được]
trong [khoảng thời gian, phạm vi], với [giới hạn cần giữ].
```

Các ô chưa có dữ liệu phải được đánh dấu là câu hỏi hoặc giả định. Không điền số liệu tưởng tượng rồi trình bày như kết quả khảo sát.

## 3. Tình huống xuyên suốt: duyệt phiếu chi

Các quy tắc dưới đây là dữ liệu giả lập cho bài học, không phải chính sách chung của mọi tổ chức. Số tiền dùng đơn vị đồng Việt Nam.

1. Trước tiên, kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Nếu số tiền hợp lệ và đủ chứng từ, trưởng bộ phận duyệt khi số tiền **dưới 20.000.000 đồng**.
4. Nếu số tiền hợp lệ và đủ chứng từ, giám đốc duyệt khi số tiền **từ 20.000.000 đồng trở lên**.
5. Đánh giá thay đổi bằng thời gian chờ và tỷ lệ sai cấp.

Trình tự này có ý nghĩa nghiệp vụ. Một phiếu 25 triệu đồng thiếu chứng từ chưa được chuyển đến giám đốc. Một phiếu có số tiền bằng 0 phải bị xác định không hợp lệ ngay tại bước kiểm tra số tiền; không dùng kiểm tra chứng từ để che khuất lỗi đó.

Trong bài này, “số nguyên dương” nghĩa là giá trị số không có phần lẻ và lớn hơn 0. Việc chuyển văn bản người dùng nhập thành giá trị số là một yêu cầu giao diện cần đặc tả riêng; không được tự làm tròn số tiền có phần lẻ để cho qua kiểm tra.

### 3.1. Viết nhu cầu trước khi đặt tên tính năng

Phát biểu ban đầu:

> “Cần một màn hình tự động chọn người duyệt.”

BA có thể làm rõ thành:

> “Người đề nghị cần phiếu đủ điều kiện đến đúng cấp duyệt, và bộ phận vận hành cần biết phiếu đang chờ bao lâu để xử lý chậm trễ.”

Phát biểu thứ hai mở ra nhiều hướng xử lý: sửa hướng dẫn, điều chỉnh vai trò tiếp nhận, cấu hình quy tắc hoặc thay đổi cách theo dõi hàng chờ. “Tự động chọn người duyệt” là một khả năng có thể đóng góp, nhưng chưa phải toàn bộ nhu cầu.

### 3.2. Chia vấn đề để tránh một giải pháp ôm mọi nguyên nhân

| Quan sát cần kiểm chứng | Tác động có thể có | Câu hỏi điều tra | Hướng thay đổi có thể cân nhắc |
|---|---|---|---|
| Phiếu thiếu chứng từ vẫn đến cấp duyệt. | Người duyệt mất thời gian kiểm tra và chuyển trả. | Người tiếp nhận có biết chứng từ nào bắt buộc không? | Làm rõ danh mục và chặn chuyển tiếp khi thiếu. |
| Phiếu đúng 20 triệu đồng đến trưởng bộ phận. | Chuyển lại, chậm quyết định, sai thẩm quyền. | Quy tắc đang ghi “trên 20 triệu” hay “từ 20 triệu”? | Thống nhất điều kiện biên và kiểm tra bằng ví dụ. |
| Phiếu đã đúng cấp nhưng chờ nhiều giờ. | Người đề nghị chưa nhận được quyết định kịp thời. | Chậm ở khâu phân công hay do hàng chờ của người duyệt? | Theo dõi thời điểm, cân đối năng lực hoặc quy định xử lý. |

Bảng này là khung điều tra. Nếu chưa thu thập dữ liệu, không được kết luận rằng cả ba vấn đề đều đang xảy ra trong tổ chức.

### 3.3. Chuyển quy tắc thành hành vi quan sát được

| Điều kiện theo đúng thứ tự kiểm tra | Hành vi mong đợi |
|---|---|
| Số tiền không phải số nguyên dương. | Báo số tiền không hợp lệ; chưa chọn cấp duyệt. |
| Số tiền là số nguyên dương, thiếu chứng từ. | Trả lại để bổ sung; chưa chọn cấp duyệt. |
| Số tiền là số nguyên dương, đủ chứng từ, nhỏ hơn 20.000.000. | Chuyển trưởng bộ phận. |
| Số tiền là số nguyên dương, đủ chứng từ, từ 20.000.000. | Chuyển giám đốc. |

Yêu cầu “hệ thống phải xử lý đúng” quá chung để kiểm tra. Các hành vi trong bảng cho phép người nghiệp vụ, nhóm phát triển và người nghiệm thu cùng hiểu thế nào là đúng.

Những chi tiết ngoài dữ kiện như ai thay giám đốc khi vắng mặt, thời hạn bổ sung chứng từ hoặc số tiền tối đa vẫn là câu hỏi mở. BA ghi nhận để làm rõ, không tự thêm vào chính sách đã cho.

## 4. Đặt kết quả mong muốn và phép đo trước khi chọn giải pháp

### 4.1. Thời gian chờ phải có mốc bắt đầu và kết thúc

Trong bài này, dùng phép đo **thời gian chờ ở hàng đợi duyệt**:

```text
Thời gian chờ = Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi duyệt
```

Đơn vị là phút. Hai thời điểm thuộc cùng múi giờ và phải được ghi nhận nhất quán. Thời điểm bắt đầu xem xét là lúc người duyệt thực sự bắt đầu xử lý phiếu, không chỉ mở danh sách công việc.

Phép đo này không bao gồm thời gian người đề nghị bổ sung chứng từ, thời gian trước khi vào hàng đợi hoặc thời gian người duyệt thực hiện việc xem xét. Nếu nhu cầu là giảm tổng thời gian từ gửi phiếu đến có quyết định, cần thêm một chỉ số riêng với hai mốc tương ứng.

Không lấy “thời điểm ra quyết định trừ thời điểm giao phiếu” rồi gọi đó là thời gian chờ: khoảng thời gian ấy còn chứa thời gian xử lý. Không gán thời gian chờ bằng 0 cho phiếu chưa được xem xét. Với dữ liệu thực tế, phải báo riêng số phiếu đang chờ và tuổi hàng chờ tại thời điểm chốt dữ liệu; nếu chỉ nhìn phiếu đã bắt đầu được xem xét, những phiếu bị bỏ quên có thể biến mất khỏi báo cáo.

### 4.2. Tỷ lệ sai cấp cần một mẫu số rõ ràng

Trong bài này, đối chiếu **cấp duyệt được phân lần đầu** với cấp đúng theo quy tắc:

```text
Tỷ lệ sai cấp (%) =
    Số phiếu đủ điều kiện được phân lần đầu sai cấp
    / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu trong phạm vi đo
    × 100
```

“Đủ điều kiện” nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu trong phạm vi đo được tính một lần, dựa trên lần phân cấp đầu tiên. Nếu đã chuyển sai rồi sửa lại, lỗi phân cấp ban đầu vẫn được tính.

Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ không nằm trong mẫu số này. Việc đưa các phiếu đó đến cấp duyệt là một lỗi kiểm soát đầu vào cần ghi nhận riêng. Không đưa chúng vào mẫu số chỉ để làm tỷ lệ sai cấp trông thấp hơn. Khi không có phiếu đủ điều kiện đã được phân cấp, chỉ số không xác định, không báo thành 0%.

Quy ước trên chỉ phục vụ bài học. Khi áp dụng vào hệ thống thật có gửi lại nhiều lần, cần thống nhất mã phiếu, phiên bản, cách đếm từng vòng và cách xử lý sửa số tiền để tránh đếm trùng hoặc bỏ sót.

### 4.3. Mục tiêu cần có mức nền, phạm vi và thời hạn

Ví dụ một mục tiêu đề xuất:

> “Trong đợt thử nghiệm bốn tuần ở bộ phận A, giảm thời gian chờ trung bình của phiếu đủ điều kiện từ mức nền đo cùng cách xuống không quá 60 phút; tỷ lệ sai cấp mục tiêu là 0%, đồng thời mọi phiếu thiếu chứng từ phải được trả lại trước khi phân cấp.”

Đây là mục tiêu để thảo luận, chưa phải cam kết được rút ra từ quy tắc tiền. Chủ quy trình cần xác nhận tính phù hợp, năng lực xử lý và cách so sánh trước/sau. Khi đọc kết quả, luôn công bố số lượng phiếu, kỳ đo, phạm vi và những thay đổi khác có thể tác động, chẳng hạn tăng người duyệt hoặc giảm khối lượng công việc.

Không được đạt thời gian chờ thấp bằng cách đưa phiếu chưa đủ điều kiện vào hàng duyệt hoặc bỏ qua kiểm tra thẩm quyền. Các điều kiện bảo vệ chất lượng phải đi cùng mục tiêu tốc độ.

## 5. So sánh phương án bằng khả năng tạo kết quả

Sau khi hiểu vấn đề, BA có thể cùng các bên liên quan so sánh các lựa chọn. Không cần mặc định phải thay toàn bộ hệ thống.

| Phương án minh họa | Cơ chế kỳ vọng | Điều cần xác minh | Giới hạn hoặc chi phí cần tính |
|---|---|---|---|
| Chuẩn hóa hướng dẫn và danh sách kiểm tra thủ công. | Giảm hiểu nhầm điều kiện biên và chứng từ. | Người xử lý có áp dụng nhất quán khi khối lượng tăng không? | Tốn công kiểm tra; vẫn có nguy cơ thao tác nhầm. |
| Cấu hình kiểm tra và phân luồng trên công cụ hiện có. | Ngăn đầu vào không đủ điều kiện và áp dụng cùng một quy tắc. | Công cụ có hỗ trợ đúng trình tự, nhật ký và thay đổi quy tắc không? | Cần cấu hình, kiểm tra, đào tạo và người quản lý quy tắc. |
| Phát triển thêm chức năng hàng chờ và đo lường. | Giúp nhìn thấy phiếu chậm và trách nhiệm xử lý. | Nhật ký có phản ánh đúng thời điểm bắt đầu xem xét không? | Cần tích hợp dữ liệu, duy trì chất lượng sự kiện và vận hành báo cáo. |

Ba dòng có thể kết hợp thành một giải pháp. Việc chọn phương án phụ thuộc vào nguyên nhân đã kiểm chứng, giới hạn nguồn lực và giá trị kỳ vọng. Một tính năng đo lường tốt giúp phát hiện chậm trễ nhưng tự nó chưa tăng năng lực duyệt.

BA nên làm rõ các giả định tạo thành chuỗi nhân quả:

```text
Quy tắc được diễn đạt đúng
→ được thực thi đúng
→ phiếu đủ điều kiện đến đúng cấp
→ giảm lượt chuyển lại
→ có khả năng giảm một phần thời gian chờ.
```

Mũi tên cuối còn phụ thuộc vào tải công việc và hành vi người duyệt. Vì vậy, cần đo kết quả thực tế sau khi đưa thay đổi vào sử dụng.

## 6. Giữ khả năng truy vết từ nhu cầu đến nghiệm thu

Một bảng ngắn giúp kiểm tra rằng từng yêu cầu có lý do tồn tại và từng kết quả có cách đánh giá.

| Nhu cầu hoặc vấn đề | Yêu cầu dẫn xuất | Ví dụ bằng chứng nghiệm thu đầu ra | Đánh giá kết quả sau sử dụng |
|---|---|---|---|
| Kiểm soát đầu vào trước khi duyệt. | Chỉ chấp nhận số tiền nguyên dương; thiếu chứng từ phải trả lại trước khi chọn cấp. | Phiếu số tiền 0 báo lỗi; phiếu 25 triệu thiếu chứng từ được trả lại, không được phân cấp. | Theo dõi số phiếu chưa đủ điều kiện vẫn lọt vào hàng duyệt. |
| Phiếu đủ điều kiện đến đúng thẩm quyền. | Dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc. | Hai trường hợp 19.999.999 và 20.000.000 đủ chứng từ đi đúng hai cấp khác nhau. | Tính tỷ lệ sai cấp theo lần phân đầu tiên. |
| Phát hiện phiếu chờ lâu. | Ghi nhận thời điểm giao và bắt đầu xem xét, liên kết với đúng phiếu. | Truy xuất được hai thời điểm và tính đúng chênh lệch trên dữ liệu mẫu. | Theo dõi thời gian chờ, số phiếu chưa được xem xét và tuổi hàng chờ. |

Nghiệm thu đầu ra trả lời “giải pháp đã thực hiện đúng yêu cầu chưa”. Đánh giá kết quả trả lời “sau khi sử dụng, hoạt động có cải thiện như mong muốn không”. Hai việc bổ sung cho nhau và thường diễn ra ở những thời điểm khác nhau.

Nếu một yêu cầu không nối được với nhu cầu, quy tắc bắt buộc hoặc kết quả mong muốn, BA cần hỏi lại lý do đưa nó vào phạm vi. Nếu một kết quả không có dữ liệu để đo, BA cần bổ sung cách thu thập trước khi triển khai.

## 7. Bài thực hành

### Đề bài và dữ liệu

Bạn là BA hỗ trợ cải tiến duyệt phiếu chi. Chủ quy trình mở đầu bằng câu: “Hãy xây chức năng tự động duyệt để mọi phiếu nhanh hơn”. Các quy tắc áp dụng vẫn là năm quy tắc ở mục 3. “Chuyển đến cấp duyệt” chỉ là phân công, chưa phải tự động chấp thuận nội dung chi.

Bảng sau chứa chín phiếu độc lập. Số tiền được ghi dưới dạng giá trị số; dấu chấm trong `1500000.5` là phần thập phân.

| Mã phiếu | Số tiền (đồng) | Đủ chứng từ? |
|---|---:|---|
| P01 | `0` | Có |
| P02 | `-1000000` | Có |
| P03 | `1500000.5` | Có |
| P04 | `19000000` | Không |
| P05 | `20000000` | Không |
| P06 | `19999999` | Có |
| P07 | `20000000` | Có |
| P08 | `25000000` | Có |
| P09 | `1` | Có |

Nhật ký giả lập của bốn phiếu đã được phân cấp dưới đây thuộc cùng một ngày D1 và cùng múi giờ. Tất cả đã bắt đầu được xem xét. Cột “cấp được phân lần đầu” là kết quả thực tế cần đối chiếu, không phải đáp án đúng.

| Mã phiếu | Được giao vào hàng đợi | Bắt đầu xem xét | Cấp được phân lần đầu |
|---|---|---|---|
| P06 | 08:00 | 09:00 | Trưởng bộ phận |
| P07 | 08:30 | 10:30 | Trưởng bộ phận |
| P08 | 09:00 | 12:00 | Giám đốc |
| P09 | 09:30 | 13:30 | Trưởng bộ phận |

Thực hiện các yêu cầu:

1. Viết lại phát biểu của chủ quy trình thành một nhu cầu nghiệp vụ, hai kết quả mong muốn và ít nhất hai câu hỏi cần xác minh.
2. Xác định hành vi đúng cho cả chín phiếu, tuân thủ thứ tự kiểm tra.
3. Tính thời gian chờ của từng phiếu trong nhật ký, thời gian chờ trung bình và tỷ lệ sai cấp.
4. Nêu hai đầu ra có thể hỗ trợ cải tiến, đồng thời giải thích vì sao bàn giao chúng chưa chứng minh kết quả đã đạt.
5. Đề xuất cách kiểm tra sau thay đổi và chỉ ra ít nhất một yếu tố ngoài chức năng mới có thể làm kết quả tốt lên hoặc xấu đi.

Hãy làm xong trước khi đọc phần tự đối chiếu.

### Tự đối chiếu

**1. Cách diễn đạt nhu cầu và kết quả**

Một câu trả lời phù hợp là: “Bộ phận vận hành cần phiếu đủ điều kiện đến đúng thẩm quyền và được xử lý kịp thời, đồng thời duy trì kiểm tra số tiền, chứng từ”. Hai kết quả mong muốn là giảm thời gian chờ và giảm tỷ lệ sai cấp. Cần bổ sung mức nền, mức mục tiêu và thời hạn đã được chủ quy trình thống nhất trước khi biến chúng thành cam kết đo lường.

Các câu hỏi có ích gồm: phiếu đang chờ ở khâu nào; người duyệt đang quá tải hay phải xử lý lại; “tự động duyệt” có nghĩa là phân công hay tự chấp thuận; dữ liệu hiện tại có đủ hai mốc thời gian hay không. Không tự suy diễn rằng chủ quy trình đã cho phép máy tự chấp thuận khoản chi.

**2. Hành vi đúng**

| Phiếu | Kết quả đúng | Lý do |
|---|---|---|
| P01 | Báo số tiền không hợp lệ, chưa chọn cấp. | Số tiền bằng 0. |
| P02 | Báo số tiền không hợp lệ, chưa chọn cấp. | Số tiền âm. |
| P03 | Báo số tiền không hợp lệ, chưa chọn cấp. | Số tiền có phần lẻ, không phải số nguyên. |
| P04 | Trả lại để bổ sung, chưa chọn cấp. | Số tiền hợp lệ nhưng thiếu chứng từ. |
| P05 | Trả lại để bổ sung, chưa chọn cấp. | Đúng 20 triệu vẫn phải qua điều kiện chứng từ trước. |
| P06 | Chuyển trưởng bộ phận. | Hợp lệ, đủ chứng từ và dưới 20 triệu. |
| P07 | Chuyển giám đốc. | Hợp lệ, đủ chứng từ và đúng 20 triệu. |
| P08 | Chuyển giám đốc. | Hợp lệ, đủ chứng từ và trên 20 triệu. |
| P09 | Chuyển trưởng bộ phận. | Một đồng vẫn là số nguyên dương và dưới 20 triệu. |

Không có quy tắc số tiền tối thiểu lớn hơn 1 đồng trong dữ kiện. P09 vì vậy đủ điều kiện theo phạm vi bài học, dù tổ chức thật có thể quy định khác.

**3. Các chỉ số**

Thời gian chờ của P06, P07, P08, P09 lần lượt là 60, 120, 180 và 240 phút.

```text
Thời gian chờ trung bình = (60 + 120 + 180 + 240) / 4
                         = 150 phút

Số phiếu được phân sai cấp = 1, là P07
Số phiếu đủ điều kiện đã được phân cấp lần đầu = 4
Tỷ lệ sai cấp = 1 / 4 × 100 = 25%
```

Không chia cho tổng chín phiếu: P01–P05 chưa đủ điều kiện để chọn cấp duyệt. Cũng không bỏ P07 khỏi phép đo thời gian chờ chỉ vì phiếu bị phân sai; dữ liệu bài học ghi lại thời gian chờ thực tế của phiếu đó trong hàng đợi đã được giao.

Bốn phiếu chỉ là mẫu giả lập để luyện tính. Các con số này không chứng minh mức độ phổ biến của vấn đề, nguyên nhân gây chậm hay mức cải thiện chắc chắn của một giải pháp.

**4. Đầu ra và kết quả**

Hai đầu ra có thể là biểu mẫu kiểm tra đầu vào/phân luồng và báo cáo hàng chờ. Đầu ra thứ nhất phải vượt qua các tình huống biên, nhất là thiếu chứng từ và đúng 20 triệu đồng. Đầu ra thứ hai phải dùng đúng mốc thời gian và đúng cách đếm phiếu.

Dù nghiệm thu cả hai, vẫn cần dữ liệu vận hành để xem thời gian chờ và tỷ lệ sai cấp có giảm không. Ví dụ, phân luồng đúng hơn nhưng người duyệt bị tăng gấp đôi khối lượng thì thời gian chờ vẫn có thể tăng.

**5. Cách kiểm tra sau thay đổi**

Chốt trước phạm vi, kỳ đo, định nghĩa chỉ số và người chịu trách nhiệm dữ liệu. Dùng cùng định nghĩa để đo trước/sau; công bố số phiếu và số phiếu còn đang chờ; kiểm tra nhật ký của các phiếu tại ranh giới 20 triệu đồng. Ghi nhận thay đổi về khối lượng, cơ cấu số tiền, nhân sự và cách làm việc trong cùng kỳ.

Nếu sai cấp giảm nhưng thời gian chờ chưa giảm, BA quay lại phân tích phần chậm còn lại. Nếu cả hai cải thiện nhưng công việc kiểm tra thủ công tăng mạnh, cần đưa phần công sức đó vào đánh giá giá trị. Kết quả đo được là cơ sở để điều chỉnh giải pháp và ưu tiên bước thay đổi tiếp theo.