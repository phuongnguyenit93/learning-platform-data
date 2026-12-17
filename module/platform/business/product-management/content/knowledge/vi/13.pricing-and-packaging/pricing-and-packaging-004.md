# Lựa chọn đơn vị tính giá theo người dùng, mức sử dụng hoặc kết quả

> **Trọng tâm bài học:** Chọn đại lượng khiến hóa đơn tăng cùng giá trị khách hàng nhận được, thay vì chọn bộ đếm thuận tiện nhất. **Nguyên tắc cốt lõi:** Chỉ dùng một đơn vị để thu tiền khi khách hàng hiểu và kiểm soát được nó, hai bên đối soát được quy tắc đếm, và doanh thu còn phù hợp với chi phí phục vụ trong tình huống bất lợi.

## Mục tiêu học tập

- Phân biệt đơn vị tính giá, mức giá, đóng gói và chu kỳ thanh toán bằng các thay đổi cụ thể trên bảng giá.
- So sánh mô hình theo người dùng, mức sử dụng và kết quả theo giá trị, hành vi khách hàng và yêu cầu đo lường.
- Tính hóa đơn và doanh thu trừ chi phí trực tiếp cho ba phương án độc lập cùng một mô hình lai.
- Thiết kế quy tắc đếm có danh tính đơn vị, điều kiện loại trừ, kỳ đo và cách xử lý mở lại hoặc trùng sự kiện.
- Lập điều kiện kiểm chứng một đơn vị tính giá bằng hóa đơn mô phỏng, kiểm tra mức hiểu và giới hạn rủi ro trước ra mắt.

Một phần mềm hỗ trợ chăm sóc khách hàng có thể thu tiền theo số nhân viên dùng phần mềm, số cuộc hội thoại được xử lý, hoặc số yêu cầu được hệ thống tự động giải quyết. Ba cách này tạo ra ba hóa đơn khác nhau, nhưng khác biệt quan trọng hơn nằm ở hành vi mà chúng khuyến khích: mời thêm đồng nghiệp, sử dụng nhiều hơn, hay chỉ trả khi đạt kết quả đã thống nhất.

Đối với người quản lý sản phẩm, chọn đơn vị tính giá là một quyết định về sản phẩm và mô hình kinh doanh. Nó ảnh hưởng đến phân khúc nên phục vụ, cách kiểm chứng giá trị, hạ tầng đo lường cần xây dựng, cấu trúc gói, trải nghiệm mua và số liệu cần theo dõi sau ra mắt.

Bài học tập trung vào câu hỏi: **khách hàng nên trả tiền khi đại lượng nào tăng, và đại lượng đó có đủ rõ ràng, công bằng, bền vững để trở thành cơ sở thanh toán không?** Các sản phẩm, dữ liệu và mức giá trong bài đều là tình huống giả định để học cách phân tích, không phải báo giá thị trường.

## 1. Phân biệt đơn vị tính giá với mức giá và gói sản phẩm

**Đơn vị tính giá** là đại lượng được dùng để tính phần tiền phải trả, chẳng hạn một người dùng có quyền truy cập trong một tháng, một nghìn cuộc hội thoại hợp lệ, hoặc một yêu cầu được giải quyết thành công. Tài liệu chuyên môn có thể gọi đại lượng này là *pricing metric*. Khi nó phản ánh tốt giá trị khách hàng nhận được, nó cũng đóng vai trò một *value metric*.

Cần tách bốn quyết định:

| Quyết định | Câu hỏi cần trả lời | Ví dụ giả định |
|---|---|---|
| Đơn vị tính giá | Thu tiền theo đại lượng nào? | Người dùng có quyền xử lý yêu cầu |
| Mức giá | Mỗi đơn vị có giá bao nhiêu? | 250.000 đồng/người dùng/tháng |
| Đóng gói | Khách hàng được những khả năng và hạn mức nào? | Gói Nhóm có quy trình phân công và báo cáo cơ bản |
| Chu kỳ tính và thu tiền | Tính số lượng và thu tiền vào lúc nào? | Đo theo tháng, thanh toán theo tháng hoặc cam kết năm |

Đổi từ 250.000 đồng lên 280.000 đồng cho một người dùng là đổi mức giá. Đổi từ tính theo người dùng sang tính theo số cuộc hội thoại là đổi đơn vị tính giá. Chuyển tính năng kiểm toán từ gói Nhóm lên gói Doanh nghiệp là đổi đóng gói.

Với mô hình tuyến tính đơn giản:

```text
Tiền biến đổi = Số đơn vị đủ điều kiện tính phí × Đơn giá mỗi đơn vị
```

Công thức này chưa bao gồm phí nền tảng, hạn mức miễn phí, bậc giá, giảm giá, thuế và điều chỉnh. Khi có các thành phần đó, cần mô tả đầy đủ thứ tự tính, không chỉ công bố một con số “đồng/đơn vị”.

Cũng không nên đồng nhất đơn vị tính giá với chỉ số mục tiêu của sản phẩm. Số yêu cầu giải quyết tốt có thể là chỉ số giá trị; số người dùng trả phí có thể là đơn vị tính tiền. Hai đại lượng không bắt buộc giống nhau nếu việc thanh toán trực tiếp theo kết quả chưa đủ tin cậy.

## 2. Bắt đầu từ giá trị khách hàng, không bắt đầu từ bộ đếm sẵn có

Một hệ thống có thể dễ dàng đếm lượt gọi API, tài khoản được tạo hoặc dung lượng lưu trữ. Sự dễ đếm chưa chứng minh đó là cơ sở thu tiền phù hợp.

Hãy nối bốn mắt xích đầu tiên, rồi kiểm chứng đại lượng ứng viên trước khi dùng để thanh toán:

```mermaid
flowchart TD
    A["Vấn đề của khách hàng"] --> B["Công việc sản phẩm giúp hoàn thành"]
    B --> C["Giá trị khách hàng thực sự nhận được"]
    C --> D["Đại lượng ứng viên và quy tắc đếm"]
    D --> E{"Đo và đối soát được?"}
    E -->|Chưa| D
    E -->|Có| F["Mô phỏng hóa đơn và chi phí theo phân khúc"]
    F --> G["Kiểm tra mức hiểu và chấp nhận của người mua"]
    G --> H{"Giá trị và rủi ro đạt điều kiện thử?"}
    H -->|Chưa| D
    H -->|Đạt| I["Thử có giới hạn theo điều khoản đã chấp nhận"]
    I --> J["Theo dõi giá trị, hóa đơn và tranh chấp"]
    J --> D
```

Ví dụ với sản phẩm giả định **HỗTrợ**:

- Vấn đề: nhóm chăm sóc khách hàng không xử lý kịp các câu hỏi lặp lại.
- Công việc: tiếp nhận câu hỏi, tìm câu trả lời và giải quyết hoặc chuyển tiếp đúng người.
- Giá trị: giảm khối lượng xử lý thủ công, giữ chất lượng phục vụ và giải quyết yêu cầu nhanh hơn.
- Đại lượng ứng viên: số nhân viên xử lý yêu cầu, số cuộc hội thoại được hệ thống xử lý, số yêu cầu được tự động giải quyết hợp lệ.

Mỗi đại lượng chỉ đại diện cho một phần của chuỗi giá trị. Một cuộc hội thoại được xử lý chưa chắc đã giải quyết vấn đề. Một yêu cầu được đánh dấu hoàn tất chưa chắc khách hàng cuối đã hài lòng. Một tài khoản tồn tại chưa chắc người dùng đã được hưởng lợi.

### Bốn điều kiện cần kiểm tra

**Liên hệ với giá trị:** Khi đơn vị tăng, giá trị khách hàng có thường tăng không? Mối liên hệ này có giữ được trong từng phân khúc, hay chỉ xuất hiện khi gộp các nhóm rất khác nhau?

**Khả năng hiểu và kiểm soát:** Người mua có thể giải thích vì sao bị tính tiền, ước lượng hóa đơn trước khi sử dụng và chủ động giới hạn chi tiêu không?

**Khả năng đo và đối soát:** Hai bên có thể đi từ cùng một dữ kiện đến cùng số đơn vị tính phí không? Có xử lý được trùng lặp, lỗi, hoàn tác và chênh lệch thời gian không?

**Tính bền vững kinh tế:** Khi đơn vị tăng hoặc hiệu quả sản phẩm giảm, doanh thu có đủ bù phần chi phí phục vụ liên quan không? Có phân khúc nào sử dụng nhiều nhưng trả rất ít không?

Không dùng điểm trung bình để bỏ qua một điều kiện không thể chấp nhận. Một đơn vị rất gần giá trị nhưng không thể xác minh công bằng chưa sẵn sàng trở thành đơn vị thanh toán.

## 3. Tính giá theo người dùng

### 3.1. Khách hàng trả cho điều gì?

Tính giá theo người dùng phù hợp để xem xét khi giá trị chủ yếu đến từ việc từng người có khả năng làm việc bằng sản phẩm: lập kế hoạch, phân tích, thiết kế hoặc trực tiếp xử lý nghiệp vụ. Mô hình có thể dễ lập ngân sách nếu số người dùng tương đối ổn định.

Tuy nhiên, “người dùng” chưa phải một định nghĩa đủ dùng cho hợp đồng và hệ thống thanh toán.

| Cách xác định | Đơn vị được đếm | Câu hỏi cần làm rõ |
|---|---|---|
| Tài khoản được cấp quyền | Người có quyền truy cập thuộc loại phải trả phí | Chờ chấp nhận lời mời có bị tính không? |
| Người dùng hoạt động | Người thực hiện hành vi đủ điều kiện trong một kỳ | Đăng nhập là đủ hay phải tạo giá trị nghiệp vụ? |
| Chỗ sử dụng đồng thời | Số người được phép sử dụng cùng lúc | Đo giới hạn đồng thời và xử lý phiên treo thế nào? |
| Theo vai trò | Người dùng thuộc các nhóm quyền khác nhau | Người xem, quản trị viên và người thao tác có tính như nhau không? |

Mỗi cách giải quyết một nhu cầu khác nhau. Người dùng hoạt động có thể giảm tiền cho tài khoản bỏ không, nhưng lại khiến hóa đơn biến động. Chỗ sử dụng đồng thời có thể phù hợp với công việc theo ca, nhưng cần cơ chế xác định phiên sử dụng rõ ràng.

### 3.2. Ví dụ một định nghĩa đủ cụ thể

HỗTrợ thử phương án sau:

> Một đơn vị là một tài khoản cá nhân được cấp quyền xử lý yêu cầu. Tài khoản chỉ xem báo cáo không tính phí. Hóa đơn tháng sử dụng số tài khoản xử lý cao nhất đồng thời được cấp quyền trong tháng. Thu hồi quyền giữa tháng không làm giảm số lượng đã ghi nhận của tháng đó.

Đây là **một lựa chọn chính sách**, không phải quy tắc mặc định của mọi sản phẩm. Doanh nghiệp cũng có thể tính theo số lượng cam kết hoặc phân bổ theo ngày. Điều quan trọng là phải nêu đúng chính sách đang dùng.

Giả sử cả tháng có 12 tài khoản thuộc diện tính phí, đơn giá là 250.000 đồng/tài khoản/tháng:

```text
Tiền tháng = 12 × 250.000 = 3.000.000 đồng
```

Nếu tháng sau có thêm một tài khoản tạm thời, cách tính theo mức cao nhất có thể làm hóa đơn tăng cả tháng. Sản phẩm nên báo rõ tác động này trước khi người quản trị cấp quyền, thay vì chỉ thể hiện sau trên hóa đơn.

### 3.3. Lợi ích và rủi ro hành vi

Lợi ích thường thấy là người mua có thể lập ngân sách từ cơ cấu nhân sự, còn nhóm sản phẩm có một đại lượng tương đối dễ giải thích.

Các rủi ro cần kiểm chứng:

- Người mua không mời người chỉ thỉnh thoảng tham gia vì mỗi lời mời làm tăng chi phí.
- Những người có mức sử dụng rất khác nhau phải trả cùng một mức.
- Giá trị tăng nhờ tự động hóa trong khi số người trực tiếp thao tác giảm, khiến đơn vị tính tiền ngày càng xa giá trị tạo ra.
- Khách hàng cố dùng chung tài khoản để tránh phí, làm giảm khả năng truy vết và chất lượng trải nghiệm.

Không giải quyết rủi ro cuối bằng cách khuyến khích chia sẻ thông tin đăng nhập. Có thể thiết kế quyền chỉ xem miễn phí, vai trò trả phí khác nhau, gói nhóm hoặc một đơn vị tính khác, rồi kiểm tra lại tác động đến doanh thu và sự hợp tác.

**Câu hỏi thử nhanh:** Nếu sản phẩm giúp một nhóm giảm từ 20 người xuống còn 12 người cho cùng khối lượng công việc, doanh thu tính theo người dùng sẽ đi về đâu? Kết quả đó có phù hợp với cách doanh nghiệp muốn thu lại một phần giá trị đã tạo không?

## 4. Tính giá theo mức sử dụng

### 4.1. Chọn một hành vi tiêu thụ có ý nghĩa

Tính theo mức sử dụng gắn tiền phải trả với hoạt động hoặc tài nguyên đã tiêu thụ: cuộc hội thoại, giao dịch, bản ghi được xử lý, dung lượng lưu trữ hoặc thời gian xử lý.

Đơn vị tốt cần có ý nghĩa với người mua. Một cuộc hội thoại nghiệp vụ có thể dễ hiểu hơn số tác vụ nội bộ mà hệ thống tự chia nhỏ. Nếu cùng một việc của khách hàng nhưng một bản cập nhật kỹ thuật làm số tác vụ tăng gấp đôi, đơn vị nội bộ đó khó tạo ra cảm giác công bằng.

Với HỗTrợ, có thể định nghĩa một cuộc hội thoại đủ điều kiện tính phí là:

- Thuộc môi trường vận hành thật của tổ chức.
- Có mã cuộc hội thoại duy nhất.
- Đã hoàn tất bước xử lý và chuyển kết quả ra kênh tiếp nhận thành công.
- Không phải bản ghi thử nghiệm, bản sao hoặc lần thử lại kỹ thuật của cùng một lần xử lý.

Định nghĩa này vẫn phải bổ sung quy tắc cho hội thoại nhiều lượt, mở lại hoặc chuyển kênh. Không nên để việc đội kỹ thuật tách một hội thoại thành nhiều bản ghi tự động làm tăng hóa đơn.

### 4.2. Phân biệt các cấu trúc tính tiền

Một đơn vị sử dụng có thể đi cùng nhiều cấu trúc giá:

| Cấu trúc | Cách hoạt động | Điều phải kiểm tra |
|---|---|---|
| Tuyến tính | Mọi đơn vị có cùng giá | Chi phí và giá trị có thay đổi theo quy mô không? |
| Có hạn mức bao gồm | Trả phí nền tảng, chỉ trả thêm phần vượt hạn mức | Phần chưa dùng có chuyển kỳ không? |
| Bậc lũy tiến | Mỗi khoảng số lượng có một đơn giá riêng | Mỗi đơn vị nằm ở khoảng nào? |
| Theo bậc cho toàn bộ lượng | Đạt một khoảng thì áp một đơn giá cho toàn bộ lượng | Hóa đơn có giảm bất thường tại ranh giới không? |
| Trả trước theo khối | Mua một khối đơn vị hoặc tín dụng | Khi nào hết hạn, hoàn tiền hoặc mua thêm? |

**Ví dụ tuyến tính:** 6.000 cuộc hội thoại × 600 đồng = 3.600.000 đồng.

**Ví dụ phí nền tảng kèm hạn mức:** phí tháng 1.000.000 đồng, gồm 2.000 cuộc hội thoại, phần vượt có giá 600 đồng/cuộc. Với 6.000 cuộc hội thoại:

```text
Phần vượt = max(0, 6.000 − 2.000) = 4.000 cuộc
Tiền tháng = 1.000.000 + 4.000 × 600 = 3.400.000 đồng
```

**Ví dụ bậc lũy tiến:** 5.000 cuộc đầu giá 600 đồng/cuộc; các cuộc tiếp theo giá 500 đồng/cuộc. Với 6.000 cuộc:

```text
Tiền tháng = 5.000 × 600 + 1.000 × 500 = 3.500.000 đồng
```

Không lấy 6.000 × 500 trong ví dụ lũy tiến. Phép tính đó thuộc một cấu trúc khác, nơi đơn giá của bậc được áp cho toàn bộ lượng.

### 4.3. Sử dụng tăng không luôn có nghĩa giá trị tăng

Số cuộc hội thoại có thể tăng vì doanh nghiệp phát triển, nhưng cũng có thể tăng vì sản phẩm khách hàng đang bán gặp lỗi. Số lần thử lại có thể tăng vì hệ thống chậm. Số lượt tìm kiếm có thể tăng vì người dùng không tìm thấy thông tin.

Do đó, cần quan sát đồng thời:

- Khối lượng sử dụng đủ điều kiện thanh toán.
- Tỷ lệ hoàn thành công việc và chất lượng đầu ra.
- Chi phí cho mỗi đơn vị có ích.
- Độ chênh giữa hóa đơn thực tế và ước tính của khách hàng.

Một mô hình tăng doanh thu khi sản phẩm gây ra thao tác thừa sẽ tạo động cơ xấu. Loại lần thử lại kỹ thuật và lỗi do nhà cung cấp ra khỏi phần tính phí là một cách cụ thể để giảm xung đột này.

### 4.4. Giúp khách hàng tránh hóa đơn bất ngờ

Tối thiểu nên thiết kế bộ đếm dễ thấy, lịch sử theo kỳ, dự báo hóa đơn và cảnh báo theo ngưỡng do khách hàng chọn. Cần phân biệt:

- **Ngân sách mềm:** gửi cảnh báo nhưng vẫn cho sử dụng, vì vậy tiền có thể tiếp tục tăng.
- **Trần cứng:** dừng hoặc giảm dịch vụ trước khi vượt giới hạn theo chính sách đã thống nhất.
- **Trần tiền phải trả:** nhà cung cấp giới hạn hóa đơn nhưng có thể vẫn tiếp tục cung cấp; phần chi phí vượt trần cần được chủ động chấp nhận trong mô hình kinh tế.

Nếu bộ đếm cập nhật chậm, trần cứng có thể không được thực thi chính xác nếu chỉ kiểm tra sau xử lý. Không hứa “không thể vượt” khi cơ chế thực tế chỉ là thông báo trễ. Tác động của việc dừng dịch vụ cũng phải được người mua biết và lựa chọn trước.

## 5. Tính giá theo kết quả

### 5.1. Kết quả phải là một thay đổi có ích

Tính theo kết quả chỉ thu tiền khi đạt một đầu ra hoặc thay đổi có ích được hai bên định nghĩa và kiểm chứng. Trong HỗTrợ, ứng viên có thể là yêu cầu được tự động giải quyết hợp lệ, thay vì mọi cuộc hội thoại đã được xử lý.

Cần phân biệt ba mức:

```text
Hoạt động: hệ thống gửi một câu trả lời
Đầu ra: câu trả lời được chuyển tới người hỏi
Kết quả: yêu cầu được giải quyết theo tiêu chí đã thống nhất
```

Một đầu ra không tự động trở thành kết quả. Một lượt nhấp, tin nhắn gửi đi hoặc bản đề xuất được tạo ra có thể dễ đo, nhưng không chứng minh người dùng đã hoàn thành công việc.

### 5.2. Sáu câu hỏi để làm rõ kết quả tính phí

1. **Đối tượng nào?** Một yêu cầu, một khách hàng hay một giao dịch? Mỗi đối tượng có mã ổn định để tránh tính lặp không?
2. **Điều kiện thành công là gì?** Cần xác nhận của người dùng, đạt tiêu chí kiểm thử, hay hoàn tất một bước nghiệp vụ cụ thể?
3. **Ai xác nhận?** Hệ thống, khách hàng, bên thứ ba hay quy trình kết hợp? Bên bị tính tiền có thể kiểm tra lại bằng chứng nào?
4. **Chờ bao lâu?** Có cần đợi yêu cầu không bị mở lại hoặc giao dịch không bị hủy trong một cửa sổ thời gian không?
5. **Vai trò của sản phẩm đến đâu?** Trường hợp nào do người xử lý thủ công hoặc hệ thống khác tạo ra kết quả nên bị loại trừ?
6. **Sai thì điều chỉnh thế nào?** Tranh chấp, hoàn tiền, kết quả bị đảo ngược và lỗi đo được giải quyết trong kỳ nào?

Một định nghĩa giả định cho HỗTrợ:

> Một kết quả hợp lệ là một yêu cầu có mã duy nhất, được hệ thống tự động xử lý đến cùng, được người hỏi xác nhận đã giải quyết và không mở lại cùng vấn đề trong 7 ngày sau xác nhận. Yêu cầu có người xử lý thủ công hoặc thiếu xác nhận không được tính vào đơn vị này. Một yêu cầu chỉ được ghi nhận một lần cho cùng vấn đề.

Định nghĩa chặt có thể bỏ sót giá trị thật khi người hỏi không xác nhận. Định nghĩa lỏng có thể tính tiền cho trường hợp chưa giải quyết. Đây là trade-off cần kiểm chứng bằng dữ liệu và trao đổi với người mua, không thể giải quyết bằng cách tự gọi mọi phiên không phản hồi là “thành công”.

### 5.3. Quan hệ với kết quả không đồng nghĩa tác động nhân quả

Yêu cầu được giải quyết sau khi sản phẩm tham gia chưa chứng minh sản phẩm tạo ra toàn bộ giá trị. Có thể người dùng đã tìm được đáp án từ nguồn khác hoặc yêu cầu vốn rất đơn giản.

Trong thực tế, hợp đồng có thể dùng một **quy tắc ghi nhận kết quả** mà hai bên chấp nhận, thay vì đo được hoàn hảo phần tác động nhân quả của sản phẩm. Người quản lý sản phẩm phải nói rõ sự khác biệt này.

Nếu tuyên bố “tiết kiệm được bao nhiêu giờ” là căn cứ thu tiền, cần thống nhất đường cơ sở và cách ước lượng thời gian lẽ ra phải bỏ ra. Không lấy một giả định nội bộ về thời gian tiết kiệm rồi trình bày như giá trị đã được khách hàng xác nhận.

### 5.4. Lợi ích đi kèm một phần rủi ro chuyển sang nhà cung cấp

Khách hàng có thể thấy mô hình dễ chấp nhận hơn vì chỉ trả cho kết quả hợp lệ. Đổi lại, nhà cung cấp có thể phải chịu chi phí cho những lần xử lý chưa thành công. Doanh thu cũng có thể bị chậm trong lúc chờ xác nhận hoặc hết cửa sổ hoàn tác.

Các rủi ro khác gồm:

- Đội sản phẩm ưu tiên các trường hợp dễ tạo kết quả đo được, bỏ qua vấn đề khó nhưng quan trọng.
- Định nghĩa “thành công” bị nới lỏng để tăng số lượng tính phí.
- Khách hàng không có động lực xác nhận nếu xác nhận lập tức làm tăng hóa đơn.
- Hai bên tranh luận về phần đóng góp của sản phẩm thay vì cải thiện trải nghiệm.

Có thể giảm rủi ro bằng tiêu chí thành công có bằng chứng, mẫu kiểm tra chất lượng, quyền phản hồi rõ ràng và chỉ số bảo vệ cho các trường hợp khó. Nếu độ tin cậy đo lường chưa đủ, nên kiểm chứng kết quả ở chế độ thử, chưa vội đưa nó vào hóa đơn thật.

## 6. So sánh ba lựa chọn theo câu hỏi ra quyết định

| Tiêu chí | Theo người dùng | Theo mức sử dụng | Theo kết quả |
|---|---|---|---|
| Gần giá trị khi nào? | Giá trị tăng theo số người trực tiếp làm việc | Mỗi đơn vị sử dụng thường mang thêm giá trị | Kết quả được định nghĩa đúng công việc cần hoàn thành |
| Khả năng dự báo cho người mua | Tốt nếu nhân sự và quy tắc cấp quyền ổn định | Phụ thuộc khả năng dự báo khối lượng | Phụ thuộc khối lượng và tỷ lệ đạt kết quả |
| Dữ liệu thanh toán tối thiểu | Danh tính, vai trò, quyền và thời gian | Sự kiện đủ điều kiện, loại trùng, điều chỉnh | Toàn bộ dữ liệu sử dụng cộng bằng chứng thành công và đảo ngược |
| Rủi ro hành vi | Hạn chế mời người, dùng chung tài khoản | Hạn chế thử nghiệm hoặc dùng ít đi | Tranh luận định nghĩa, chọn việc dễ, trì hoãn xác nhận |
| Chênh lệch cần đề phòng | Ít người nhưng dùng tài nguyên rất nhiều | Dùng nhiều nhưng không nhận giá trị | Tốn nhiều chi phí nhưng ít kết quả đủ điều kiện |
| Câu hỏi quan trọng | Ai thực sự nên là người dùng trả phí? | Hành vi nào nên và không nên bị tính? | Kết quả nào cả hai bên đều kiểm tra được? |

Không có cột nào luôn tốt hơn hai cột còn lại. Mục tiêu là chọn cách phù hợp với **phân khúc, công việc và mức trưởng thành của sản phẩm tại thời điểm quyết định**.

Ví dụ, nhóm vận hành theo ca có thể không phù hợp với cách thu tiền theo tất cả nhân viên được tạo tài khoản. Một công cụ có chi phí xử lý biến động mạnh cần kiểm tra kỹ mô hình thu cố định theo người. Một sản phẩm chưa có bằng chứng kết quả đáng tin không nên dùng lời hứa kết quả để che việc chưa đo được.

## 7. Kiểm tra bằng một bộ số liệu thống nhất

Ba khách hàng giả định của HỗTrợ có dữ liệu một tháng như sau. Tất cả số người dùng trong bảng đều thuộc diện tính phí theo định nghĩa đã nêu; không có miễn phí, giảm giá, thuế hoặc điều chỉnh.

| Khách hàng | Người dùng tính phí | Cuộc hội thoại hợp lệ | Kết quả tự động hợp lệ |
|---|---:|---:|---:|
| A | 12 | 6.000 | 1.800 |
| B | 12 | 12.000 | 3.600 |
| C | 6 | 12.000 | 1.200 |

Xét ba **phương án độc lập**, không cộng chúng lại:

- Theo người dùng: 250.000 đồng/người/tháng.
- Theo sử dụng: 600 đồng/cuộc hội thoại.
- Theo kết quả: 2.000 đồng/kết quả hợp lệ.

| Khách hàng | Doanh thu theo người dùng | Doanh thu theo sử dụng | Doanh thu theo kết quả |
|---|---:|---:|---:|
| A | 3.000.000 đồng | 3.600.000 đồng | 3.600.000 đồng |
| B | 3.000.000 đồng | 7.200.000 đồng | 7.200.000 đồng |
| C | 1.500.000 đồng | 7.200.000 đồng | 2.400.000 đồng |

### 7.1. Đọc điều mà bảng cho thấy

A và B có cùng số người dùng nhưng B xử lý gấp đôi khối lượng. Phương án theo người dùng không tăng doanh thu với phần khối lượng đó.

B và C có cùng mức sử dụng nhưng số kết quả hợp lệ khác nhau. Phương án theo sử dụng thu cùng tiền, còn phương án theo kết quả phản ánh chênh lệch số kết quả theo định nghĩa đã chọn.

A và B đều có tỷ lệ kết quả hợp lệ 30%, nên hai phương án theo sử dụng và theo kết quả tình cờ tạo doanh thu bằng nhau tại các mức giá trên. Điều này không chứng minh hai đơn vị tương đương. Khách hàng C với tỷ lệ 10% làm lộ sự khác biệt.

### 7.2. Đưa chi phí phục vụ vào phân tích

Giả sử chi phí trực tiếp phục vụ mỗi khách hàng gồm:

```text
300.000 đồng/tháng + 200 đồng × Số cuộc hội thoại hợp lệ
```

Đây là giả định đơn giản hóa. Ngoài thực tế, phải tính cả các lần xử lý lỗi hoặc không thu được tiền nếu chúng vẫn phát sinh chi phí, cũng như những thành phần chi phí trực tiếp khác có liên quan.

Theo giả định này, chi phí A là 1.500.000 đồng; chi phí B và C đều là 2.700.000 đồng.

| Khách hàng | Doanh thu trừ chi phí trực tiếp: theo người | Theo sử dụng | Theo kết quả |
|---|---:|---:|---:|
| A | 1.500.000 đồng | 2.100.000 đồng | 2.100.000 đồng |
| B | 300.000 đồng | 4.500.000 đồng | 4.500.000 đồng |
| C | −1.200.000 đồng | 4.500.000 đồng | −300.000 đồng |

Các số này **không phải lợi nhuận ròng** vì chưa trừ các chi phí còn lại như phát triển, bán hàng và quản lý. Chúng chỉ giúp thấy sự lệch giữa cách thu tiền và chi phí phục vụ.

Không kết luận ngay “chọn theo sử dụng” chỉ vì cột đó cao nhất. Cần hỏi thêm người mua có chấp nhận trả cùng tiền ở B và C dù tỷ lệ kết quả rất khác nhau hay không. Một phương án tốt phải vượt qua cả kiểm tra giá trị và kiểm tra kinh tế.

## 8. Khi nào nên phối hợp nhiều thành phần giá?

Mô hình lai có thể hữu ích khi một đơn vị không phản ánh đủ cấu trúc giá trị và chi phí. Tuy nhiên, mỗi thành phần thêm vào là một yêu cầu giải thích và vận hành mới.

### Phí nền tảng cộng mức sử dụng

Phí nền tảng trả cho khả năng sẵn sàng và phần chi phí phục vụ cố định; phần sử dụng phản ánh quy mô hoạt động. Có thể bao gồm một hạn mức để người mua bắt đầu dễ hơn.

Cần nói rõ phí nền tảng đã bao gồm gì, đơn vị vượt hạn mức có giá bao nhiêu và có chuyển hạn mức chưa dùng sang kỳ sau không.

### Theo người dùng cộng một hạn mức sử dụng

Cách này có thể giữ việc lập ngân sách theo nhóm nhưng bảo vệ trước các tài khoản tiêu thụ rất lớn. Cần tránh trình bày là “không giới hạn” rồi chỉ công bố giới hạn ở điều khoản khó tìm.

### Phí nền tảng cộng kết quả

Ví dụ độc lập: 1.000.000 đồng/tháng bao gồm 1.000 kết quả hợp lệ đầu tiên, sau đó 2.000 đồng cho mỗi kết quả bổ sung:

```text
Tiền tháng = 1.000.000 + max(0, Số kết quả hợp lệ − 1.000) × 2.000
```

Với 2.500 kết quả, tiền tháng là 4.000.000 đồng. Với 800 kết quả, khách hàng vẫn trả 1.000.000 đồng. Vì vậy, không thể mô tả mô hình này là “chỉ trả khi có kết quả”.

Phí nền tảng cũng không tự động bảo đảm mô hình kinh tế tốt. Nếu sản phẩm xử lý rất nhiều nhưng tạo ít kết quả, doanh thu có thể vẫn không đủ bù chi phí. Cần mô phỏng tình huống đó trước khi ra mắt.

### Tiêu chí giữ mô hình đủ đơn giản

Một người mua nên trả lời được ba câu: “Tôi đang trả cho gì?”, “Điều gì làm hóa đơn tăng?” và “Tôi xem hoặc giới hạn nó ở đâu?”. Nếu phải đọc nhiều trang giải thích mới ước lượng được tháng tới, nên giảm số thành phần hoặc đổi cách trình bày.

## 9. Quy trình chọn đơn vị bằng bằng chứng

### Bước 1: Chọn rõ phân khúc và công việc

Ghi cụ thể người dùng, người mua, người phê duyệt ngân sách và công việc sản phẩm giải quyết. Người sử dụng thích một bộ đếm dễ hiểu chưa đủ nếu bộ phận mua hàng không thể đưa nó vào ngân sách.

### Bước 2: Lập hai hoặc ba ứng viên có định nghĩa sơ bộ

Với mỗi ứng viên, ghi đơn vị, điều kiện được tính, trường hợp loại trừ và kỳ đo. “Theo mức sử dụng” quá rộng để mang đi phỏng vấn; “theo cuộc hội thoại hoàn tất, không tính thử nghiệm và lần thử lại kỹ thuật” mới là giả thuyết cụ thể.

### Bước 3: Đối chiếu dữ liệu theo từng khách hàng

Tính hóa đơn giả lập cho cùng lịch sử sử dụng dưới mỗi phương án. Xem cả tháng ít dùng, tháng cao điểm, khách hàng nhỏ, khách hàng lớn và nhóm có tỷ lệ kết quả thấp.

Không chỉ xem tổng doanh thu. Một tổng số đẹp có thể che việc một nhóm phải tăng hóa đơn gấp nhiều lần trong khi nhóm tạo chi phí cao lại trả ít.

### Bước 4: Kiểm tra mức hiểu và khả năng dự báo

Cho người mua một bảng giá mẫu và vài tình huống. Yêu cầu họ tự tính tiền, chỉ ra điều làm hóa đơn tăng và nói xem họ sẽ quản lý ngân sách ra sao.

Câu hỏi “Anh/chị có thích mô hình này không?” yếu hơn việc quan sát họ có tính đúng và có muốn thay đổi hành vi theo hướng làm giảm giá trị sản phẩm không.

### Bước 5: Kiểm tra mức chấp nhận trả tiền riêng với mức hiểu

Một mô hình dễ hiểu không đồng nghĩa người mua đồng ý trả mức giá đó. Cần tách hai giả thuyết:

- Khách hàng thấy đơn vị này phản ánh giá trị và công bằng.
- Khách hàng chấp nhận mức tiền cụ thể tại khối lượng dự kiến.

Thử nghiệm cũng phải tách thay đổi đơn vị, mức giá và tính năng càng rõ càng tốt. Nếu cùng lúc đổi cả ba, khó biết nguyên nhân khiến khách hàng chấp nhận hoặc từ chối.

### Bước 6: Chạy hóa đơn mô phỏng trước khi thu tiền

Dùng dữ liệu thật trong phạm vi quyền sử dụng dữ liệu đã có, nhưng chỉ tạo bảng tính minh họa, chưa phát sinh khoản thu. So sánh bộ đếm với dữ liệu khách hàng có thể đối soát và ghi nhận các trường hợp không thống nhất.

Hóa đơn mô phỏng giúp kiểm tra đo lường và dự báo. Nó chưa chứng minh khách hàng sẽ thanh toán khi áp dụng thật.

### Bước 7: Chốt điều kiện ra mắt và điều kiện dừng

Trước một đợt thử có thu tiền, cần xác định ai được tham gia, điều khoản áp dụng, giới hạn rủi ro, cách xử lý sai sót và tiêu chí tiếp tục. Ngưỡng như tỷ lệ sai lệch bộ đếm hoặc số tranh chấp phải được đặt theo bối cảnh và mức rủi ro của sản phẩm, không vay một con số tùy ý làm “chuẩn”.

Không tự đổi điều khoản của khách hàng hiện hữu như thể đó chỉ là thử nghiệm giao diện. Việc áp dụng cần được thông báo, chấp nhận và triển khai theo thỏa thuận liên quan.

## 10. Từ lựa chọn thương mại đến đặc tả có thể vận hành

Một tên đơn vị tốt nhưng thiếu quy tắc đếm vẫn tạo ra hóa đơn khó tin. Người quản lý sản phẩm cần phối hợp với kỹ thuật, dữ liệu, tài chính, hỗ trợ và bộ phận phụ trách hợp đồng để mô tả ít nhất các điểm sau:

| Thành phần | Câu hỏi phải có câu trả lời |
|---|---|
| Phạm vi khách hàng | Đếm theo tổ chức, dự án hay nhóm? Có cộng gộp các tài khoản con không? |
| Kỳ tính | Bắt đầu và kết thúc khi nào, dùng múi giờ nào? |
| Sự kiện đủ điều kiện | Trạng thái nào làm phát sinh một đơn vị? |
| Danh tính đơn vị | Dùng mã nào để không tính lặp? |
| Loại trừ | Thử nghiệm, lỗi, thử lại, nội bộ và dữ liệu nhập lại được xử lý ra sao? |
| Điều chỉnh | Hủy, hoàn tác, mở lại và lỗi đo được ghi nhận thế nào? |
| Hạn mức | Đơn vị miễn phí, phần vượt, chuyển kỳ và trần được áp dụng theo thứ tự nào? |
| Minh bạch | Khách hàng xem bộ đếm, dự báo và chi tiết đối soát ở đâu? |
| Tranh chấp | Ai tiếp nhận, bằng chứng nào cần dùng và ai có quyền điều chỉnh? |

### Ví dụ sổ ghi nhận kết quả

Với định nghĩa kết quả của HỗTrợ, một sổ ghi nhận có thể thể hiện:

| Mã yêu cầu | Diễn biến | Tác động đến đơn vị tính phí |
|---|---|---|
| R-101 | Xác nhận đã giải quyết, hết 7 ngày không mở lại | +1 |
| R-102 | Xác nhận rồi mở lại cùng vấn đề trong ngày thứ 3 | 0 |
| R-103 | Chuyển cho nhân viên xử lý trước khi hoàn tất | 0 |
| R-101 | Sự kiện hoàn tất được gửi lại do thử lại kỹ thuật | 0 đơn vị bổ sung |

Trong ví dụ này, kết quả được gán về tháng có thời điểm xác nhận của người hỏi. Bản chốt hóa đơn tháng được lập sau khi mọi xác nhận trong tháng đã qua đủ cửa sổ 7 ngày. Trước đó, màn hình chỉ hiển thị số tạm tính và số đã đủ điều kiện. Nếu có điều chỉnh được chấp thuận sau khi đã chốt, cần ghi một khoản điều chỉnh có liên kết tới hóa đơn gốc theo chính sách đã công bố.

Đây là một cách xử lý thời gian, không phải cách duy nhất. Nếu chọn ghi nhận vào tháng kết quả hoàn tất cửa sổ xác minh, cần công bố cách đó và dùng nhất quán. Không để báo cáo sản phẩm dùng một mốc còn hóa đơn dùng mốc khác mà không giải thích.

Dữ liệu đối soát cần đủ để kiểm tra, nhưng không nên đưa toàn bộ nội dung hội thoại hoặc thông tin cá nhân lên hóa đơn. Dùng mã tham chiếu, quyền truy cập phù hợp và thời hạn lưu trữ tương xứng với mục đích thanh toán.

## 11. Đọc số liệu sau khi ra mắt

Theo dõi ít nhất bốn nhóm để tránh tối ưu doanh thu ngắn hạn nhưng làm hỏng giá trị:

**Giá trị và hành vi sản phẩm:** số công việc hoàn thành, chất lượng kết quả, tỷ lệ mời đồng nghiệp, mức sử dụng có ích và việc khách hàng có né hành vi tạo giá trị vì sợ tăng phí không.

**Doanh thu và chi phí:** doanh thu trên từng khách hàng, doanh thu trên đơn vị, chi phí phục vụ, phần doanh thu trừ chi phí trực tiếp và phân bố theo phân khúc. Phải dùng cùng định nghĩa chi phí và kỳ đo khi so sánh.

**Khả năng dự báo và niềm tin:** chênh lệch giữa ước tính và hóa đơn thực tế, số lần chạm ngưỡng, thời gian chờ cập nhật bộ đếm, lượng yêu cầu giải thích hoặc điều chỉnh hóa đơn.

**Khả năng mua và duy trì:** tỷ lệ chuyển đổi ở bước nhận báo giá, thời gian phê duyệt, gia hạn, giảm gói và rời bỏ. Gắn lý do định tính với từng trường hợp; một biến động sau thay đổi giá chưa tự chứng minh quan hệ nhân quả.

Ví dụ, doanh thu theo sử dụng tăng nhưng tỷ lệ hoàn thành công việc giảm và tranh chấp tăng có thể báo hiệu bộ đếm đang thưởng cho hoạt động thay vì giá trị. Doanh thu theo người dùng ổn định nhưng ít người được mời hơn có thể cho thấy phí ghế đang cản hợp tác. Doanh thu theo kết quả thấp có thể đến từ chất lượng sản phẩm, tiêu chí xác nhận chưa phù hợp hoặc đặc điểm phân khúc; cần phân biệt trước khi đổi giá.

## 12. Sản phẩm mẫu: hồ sơ lựa chọn đơn vị tính giá cho HỗTrợ

### Bối cảnh và đầu vào

HỗTrợ phục vụ nhóm chăm sóc khách hàng cần giảm thao tác lặp lại nhưng vẫn có người xử lý tình huống khó. Người sử dụng là nhân viên hỗ trợ, người mua là trưởng bộ phận vận hành. Dùng khách hàng A ở mục 7 làm đầu vào: 12 người dùng tính phí, 6.000 cuộc hội thoại hợp lệ, 1.800 kết quả hợp lệ và chi phí trực tiếp 1.500.000 đồng/tháng. Không thay đổi dữ liệu hay cộng các phương án giá với nhau.

Nhóm sản phẩm cần một **hồ sơ quyết định để chạy hóa đơn mô phỏng**, chưa phải quyết định áp dụng thu tiền. Dữ kiện hiện tại chưa có bằng chứng người mua chấp nhận đơn vị nào; không được suy ra sự đồng ý từ bảng doanh thu.

### Đầu ra hoàn chỉnh: bản quyết định và quy tắc đếm

| Trường quyết định | Nội dung dùng cho đợt kiểm chứng |
|---|---|
| Giả thuyết giá trị | Số cuộc hội thoại nghiệp vụ được xử lý là đại diện người mua có thể chấp nhận cho quy mô công việc; phải kiểm tra riêng nhóm có tỷ lệ giải quyết thấp |
| Ứng viên ưu tiên | Theo sử dụng, 600 đồng/cuộc hội thoại hợp lệ; không thu thêm phí theo người dùng hay kết quả trong phương án này |
| Đơn vị nghiệp vụ | Một yêu cầu có `request_id` ổn định trong một tổ chức; mọi lượt trao đổi, đổi kênh hoặc mở lại cùng yêu cầu giữ cùng mã. Chỉ tạo mã mới khi phát sinh vấn đề nghiệp vụ khác |
| Điều kiện tính | Môi trường vận hành thật, có mã hợp lệ, lần đầu hoàn tất xử lý và chuyển câu trả lời ra kênh tiếp nhận thành công. Không đòi xác nhận đã giải quyết, vì đây là đơn vị sử dụng chứ không phải kết quả |
| Khóa chống trùng | Cặp `organization_id` và `request_id` chỉ phát sinh tối đa một đơn vị tính phí trong toàn bộ vòng đời yêu cầu, kể cả khi gửi lại sự kiện hoặc mở lại ở tháng sau |
| Loại trừ và dữ liệu thiếu | Không tính thử nghiệm, dữ liệu sao chép, lỗi gửi trả lời và thử lại kỹ thuật. Thiếu mã tổ chức, mã yêu cầu hoặc thời điểm đủ điều kiện thì giữ chờ đối soát, không tự tạo đơn vị tính tiền |
| Kỳ và phiên bản | Kỳ tháng theo `Asia/Ho_Chi_Minh`, từ 00:00 ngày đầu tháng đến trước 00:00 tháng kế tiếp; gán vào kỳ có thời điểm lần đầu đủ điều kiện. Lưu phiên bản quy tắc và đơn giá cho từng dòng |
| Công thức mô phỏng | Hóa đơn = số cặp khóa hợp lệ duy nhất trong kỳ × 600 đồng; chưa tính thuế hoặc giảm giá. Số liệu A cho kết quả 6.000 × 600 = 3.600.000 đồng |
| Kiểm tra kinh tế | 3.600.000 − 1.500.000 = 2.100.000 đồng còn lại sau chi phí trực tiếp; không gọi đây là lợi nhuận ròng. So sánh B với C ở mục 7 để kiểm tra trường hợp cùng lượng sử dụng nhưng ít kết quả |
| Minh bạch và điều chỉnh | Người quản trị xem lượng đã ghi nhận, lượng chờ đối soát, dự báo tiền và mã tham chiếu. Sự kiện đến muộn hoặc sai sót sau chốt phải có điều chỉnh gắn kỳ gốc; không âm thầm sửa hóa đơn đã chốt |
| Điều kiện thử tiếp | Đối soát được mọi dòng mô phỏng của A, xử lý hết chênh lệch chưa giải thích; người mua tự tính đúng các tình huống mẫu và xác nhận cơ chế kiểm soát ngân sách phù hợp. Chỉ cân nhắc thử có thu tiền khi điều khoản và giới hạn rủi ro đã được chấp nhận |
| Điều kiện dừng | Dừng trước khi thu tiền nếu còn khóa bị tính lặp, không truy được bằng chứng, người mua nhầm cảnh báo thành trần cứng hoặc phản đối việc trả tiền cho hội thoại không giải quyết được |

Đặc tả trên được nghiệm thu bằng bảng **Given–When–Then**. Các mã dưới đây chỉ minh họa một phần bộ kiểm thử, không phải các dòng cộng thêm vào 6.000 cuộc hội thoại của A.

| Given: dữ kiện đã có | When: sự kiện cần xử lý | Then: kết quả phải nhận được |
|---|---|---|
| Q-01 thuộc tổ chức A, là yêu cầu thật, chưa được tính | Lần đầu chuyển câu trả lời thành công | Ghi đúng +1 đơn vị, gắn kỳ và phiên bản đơn giá |
| Q-01 đã có một đơn vị trong sổ | Cùng sự kiện được gửi lại ba lần | Ghi +0 đơn vị bổ sung; tổng của Q-01 vẫn là 1 |
| Q-01 được mở lại hoặc chuyển từ chat sang email | Tiếp tục trao đổi cùng vấn đề | Giữ mã Q-01 và +0 đơn vị, không coi việc đổi kênh là nhu cầu mới |
| Q-02 là bản thử nghiệm hoặc chưa chuyển câu trả lời thành công | Hệ thống phát sự kiện hoàn tất nội bộ | Ghi 0 đơn vị vì chưa đủ điều kiện thanh toán |
| Một sự kiện thiếu `request_id` | Bộ đếm nhận được sự kiện | Đưa vào hàng chờ đối soát; hóa đơn chưa tăng |
| Q-03 đủ điều kiện trước đầu kỳ mới, sự kiện đến sau khi kỳ cũ chốt | Đối soát xác nhận thời điểm gốc | Tạo điều chỉnh có tham chiếu kỳ cũ theo chính sách đã công bố, không tự gán sang kỳ mới |

### Vì sao chọn thiết kế này và xử lý ngoại lệ?

1. **Tách sử dụng khỏi kết quả:** không yêu cầu xác nhận thành công giúp kiểm chứng một bộ đếm ít phụ thuộc phản hồi của người hỏi. Đổi lại, phải kiểm tra sự công bằng với khách hàng C; khả năng đo tốt không đủ để chứng minh giá trị.
2. **Dùng yêu cầu nghiệp vụ thay cho lượt xử lý nội bộ:** mã ổn định tránh tăng hóa đơn chỉ vì kỹ thuật tách tác vụ, thử lại hoặc chuyển kênh. Đội vận hành phải có quy tắc phân biệt cùng vấn đề và vấn đề mới để không lạm dụng tạo mã.
3. **Đặt khả năng dự báo cạnh kinh tế:** hóa đơn A và phần còn lại sau chi phí cho phép kiểm tra doanh nghiệp có phục vụ bền vững không; giao diện bộ đếm và mô phỏng kiểm tra phía người mua. Không bỏ qua một phía chỉ vì phía kia tốt.
4. **Thử trước khi thay điều khoản:** dữ kiện A/B/C đủ để phát hiện lệch mô hình, chưa đủ để chứng minh sẵn sàng trả tiền. Đợt mô phỏng không phát sinh khoản thu và không tự đổi hợp đồng hiện hữu.

**Nhánh ngoại lệ:** Nếu yêu cầu đổi kênh nhưng mất liên kết mã, không gán ngay mã mới để thu thêm. Giữ bản ghi chờ đối soát và khôi phục liên kết với yêu cầu gốc; nếu vẫn không chứng minh được là một đơn vị mới thì không đưa vào hóa đơn. Nếu tỷ lệ giải quyết giảm như khách hàng C, nhóm phải kiểm tra chất lượng và mức chấp nhận trả tiền trước, không tự nới định nghĩa kết quả hay tăng đơn giá để che vấn đề.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn số tác vụ nội bộ vì đã có sẵn log | Nhầm khả năng đếm với giá trị; một thay đổi kỹ thuật có thể tăng tiền mà không thêm lợi ích | Sai: mỗi lần thử lại là một đơn vị. Đúng: dùng mã yêu cầu nghiệp vụ, loại thử lại và kiểm chứng đại lượng với người mua |
| Ghi “250.000 đồng/người” nhưng không định nghĩa người trả phí | Vai trò xem, lời mời chưa nhận và quyền tạm thời bị đếm khác nhau giữa báo giá và hóa đơn | Chốt vai trò, thời điểm phát sinh, cách tính giữa kỳ và ví dụ cấp/thu hồi quyền trước khi khách hàng mua |
| Áp giá bậc cuối cho toàn bộ lượng trong bảng lũy tiến | Nhầm hai cấu trúc giá, khiến 6.000 cuộc bị tính 3.000.000 thay vì 3.500.000 đồng trong ví dụ mục 4 | Công bố từng khoảng: 5.000 × 600 + 1.000 × 500; kiểm thử ngay dưới, đúng tại và ngay trên ranh giới bậc |
| Gọi mọi cuộc hội thoại không có phản hồi là kết quả thành công | Chưa thống nhất bằng chứng; im lặng có thể là bỏ cuộc, dẫn đến tranh chấp và khuyến khích đóng sớm | Dùng tiêu chí được hai bên chấp nhận; trong HỗTrợ phải có xác nhận và qua 7 ngày. Thiếu xác nhận là chưa đủ điều kiện, không tự suy diễn |
| Hứa cảnh báo ngân sách sẽ ngăn vượt tiền | Nhầm cảnh báo với cơ chế dừng, trong khi bộ đếm có độ trễ; khách hàng nhận hóa đơn ngoài dự tính | Ghi rõ cảnh báo không chặn sử dụng; nếu cần trần cứng phải có cơ chế chặn trước, xử lý tác vụ đang chạy và kiểm thử độ trễ |
| Chọn theo kết quả chỉ vì doanh thu cao ở tháng tốt | Bỏ qua chi phí những lần thất bại và phân khúc ít thành công; nhà cung cấp có thể lỗ khi chất lượng giảm | Giữ cố định khối lượng xử lý, giảm tỷ lệ kết quả rồi tính lại doanh thu trừ chi phí; dùng kết quả làm điều kiện điều chỉnh mô hình hoặc dừng thử |

## Bài thực hành

Các bài độc lập, dùng dữ kiện giả định của từng đề; không cộng doanh thu hoặc số lượng giữa các bài. Bài 1 kiểm tra nền tảng, bài 2 xử lý biên thời gian và trùng lặp, bài 3 thiết kế kiểm soát chi tiêu, bài 4 tổng hợp lựa chọn thương mại.

### Bài 1. Định nghĩa người dùng trả phí

Một tổ chức có 8 tài khoản có quyền xử lý yêu cầu suốt tháng, 3 tài khoản chỉ xem báo cáo và 2 lời mời chưa được nhận, chưa được cấp quyền xử lý. Chính sách chỉ tính người có quyền xử lý, lấy số lượng cao nhất được cấp quyền đồng thời trong tháng; không có thay đổi quyền trong kỳ. Giá 250.000 đồng/người/tháng, chưa tính thuế và giảm giá.

**Đầu ra:** xác định số đơn vị và hóa đơn; phân loại việc tăng giá lên 300.000 đồng/người là thay đổi đơn vị hay mức giá; nêu một cách tránh để chi phí cản người chỉ cần xem báo cáo tham gia.

### Bài 2. Đối soát kết quả và ranh giới kỳ

Áp dụng đúng định nghĩa kết quả ở mục 5: có xác nhận của người hỏi, tự động xử lý đến cùng, không mở lại cùng vấn đề trong 7 ngày, không có người xử lý thủ công. Kết quả gán về tháng xác nhận; chốt khi mọi cửa sổ 7 ngày trong tháng đã hết. Một yêu cầu chỉ được tính một lần; giá 2.000 đồng/kết quả, không phí nền tảng, thuế hay giảm giá. Dữ liệu sau là toàn bộ dữ liệu của bài, đều thuộc cùng tổ chức:

| Bản ghi | Diễn biến |
|---|---|
| K-01 | Xác nhận trong tháng M, đã hết 7 ngày trước cuối tháng, không mở lại, hoàn toàn tự động |
| K-01 gửi lại | Cùng sự kiện của K-01 được gửi lại hai lần |
| K-02 | Xác nhận trong M rồi mở lại cùng vấn đề ở ngày thứ 3, trước cuối M; không có kết quả mới đủ điều kiện sau đó |
| K-03 | Có nhân viên xử lý thủ công trước khi khách xác nhận trong M |
| K-04 | Đã gửi câu trả lời trong M nhưng người hỏi chưa xác nhận |
| K-05 | Hoàn toàn tự động, xác nhận lúc 23:00 ngày cuối M; 7 ngày tiếp theo không mở lại |

**Đầu ra:** lập bảng số đơn vị đã đủ điều kiện và đang chờ tại cuối M; tính tổng đơn vị cùng tiền của tháng M khi chốt sau cửa sổ xác minh; nêu thông tin có thể dùng đối soát mà không đưa toàn bộ nội dung hội thoại lên hóa đơn.

### Bài 3. Kiểm soát ngân sách của mô hình lai

Một gói có phí 1.000.000 đồng/tháng, gồm 2.000 cuộc hội thoại; phần vượt giá 600 đồng/cuộc, không chuyển hạn mức sang kỳ sau. Khách hàng chọn **cảnh báo mềm 3.000.000 đồng**, thực tế dùng 7.000 cuộc đủ điều kiện. Chưa có thuế hay giảm giá. Bộ đếm hiển thị chậm tối đa 5 phút; mọi cuộc hội thoại có cùng đơn giá phần vượt và được đếm bằng số nguyên.

**Đầu ra:** tính hóa đơn và chênh lệch so với ngân sách mềm; tính lượng tối đa không vượt 3.000.000 đồng trong mô hình đồng bộ lý tưởng; viết thông báo làm rõ cảnh báo mềm và nêu một yêu cầu thiết kế nếu khách hàng thực sự cần trần cứng.

### Bài 4. Chọn phương án và nêu điều kiện áp dụng

Một khách hàng mới của HỗTrợ có dữ liệu giả định của một tháng:

- 20 người dùng thuộc diện tính phí.
- 10.000 cuộc hội thoại hợp lệ.
- 2.500 kết quả tự động hợp lệ theo cùng định nghĩa trong bài.
- Chi phí trực tiếp: 300.000 đồng/tháng cộng 200 đồng/cuộc hội thoại.

Các phương án độc lập vẫn là 250.000 đồng/người/tháng, 600 đồng/cuộc hội thoại hoặc 2.000 đồng/kết quả. Chưa tính thuế, giảm giá hoặc điều chỉnh.

Hãy thực hiện:

1. Tính hóa đơn theo từng phương án và doanh thu trừ chi phí trực tiếp.
2. Giữ nguyên số người và số cuộc hội thoại, nhưng cho số kết quả giảm còn 1.000. Tính lại phương án theo kết quả.
3. Tính hóa đơn mô hình lai: 1.000.000 đồng/tháng bao gồm 1.000 kết quả đầu tiên, sau đó 2.000 đồng/kết quả bổ sung, ở cả hai mức 2.500 và 1.000 kết quả.
4. Chọn một ứng viên để kiểm chứng trước. Nêu một bằng chứng về giá trị cần có, một rủi ro kinh tế và một quy tắc đo còn phải làm rõ. Không chọn chỉ dựa trên cột doanh thu cao nhất.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Có **8 đơn vị**, không phải 13: ba người chỉ xem và hai lời mời chưa có quyền xử lý đều ngoài phạm vi tính phí. Hóa đơn là 8 × 250.000 = **2.000.000 đồng**. Tăng lên 300.000 đồng/người là thay đổi **mức giá**, vì đại lượng tính tiền vẫn là người có quyền xử lý; hóa đơn mới là 2.400.000 đồng nếu các điều kiện khác giữ nguyên. Giữ vai trò chỉ xem miễn phí và công bố rõ trước khi mời giúp người cần đọc báo cáo tham gia mà không phát sinh phí ghế ngoài ý muốn.

### Đáp án bài 2

| Bản ghi | Đã đủ điều kiện tại cuối M | Đang chờ tại cuối M | Kết quả khi chốt tháng M và lý do |
|---|---:|---:|---|
| K-01 | 1 | 0 | 1; đã qua đủ 7 ngày, không mở lại |
| K-01 gửi lại | 0 bổ sung | 0 | 0 bổ sung; cùng khóa nghiệp vụ nên không thu lặp |
| K-02 | 0 | 0 | 0; đã bị mở lại trong cửa sổ, không được coi là chờ để rồi tự tính |
| K-03 | 0 | 0 | 0; có xử lý thủ công nên không đạt định nghĩa hoàn toàn tự động |
| K-04 | 0 | 0 | 0; chưa có xác nhận để bắt đầu cửa sổ 7 ngày |
| K-05 | 0 | 1 | 1; chỉ đủ điều kiện sau 23:00 ngày thứ 7 của tháng kế tiếp |

Cuối M có **1 kết quả đã đủ điều kiện và 1 đang chờ xác minh**. Khi chốt, tháng M có **2 kết quả**, hóa đơn **2 × 2.000 = 4.000 đồng**, vì dùng tháng xác nhận chứ không dùng tháng kết thúc chờ. K-04 có thể được theo dõi ở trạng thái chưa đủ dữ kiện, nhưng không được gộp vào nhóm đã xác nhận đang chờ hết 7 ngày. Dữ liệu đối soát gồm mã tham chiếu yêu cầu, mốc xác nhận, mốc hết cửa sổ, cờ mở lại, bằng chứng có/không có xử lý thủ công và phiên bản quy tắc; chỉ người có quyền mới được truy cập bằng chứng chi tiết.

### Đáp án bài 3

Phần vượt là 7.000 − 2.000 = **5.000 cuộc**. Hóa đơn là 1.000.000 + 5.000 × 600 = **4.000.000 đồng**, cao hơn cảnh báo mềm **1.000.000 đồng**. Điều này không vi phạm cam kết dừng vì đề chỉ có cảnh báo.

Trong mô hình đồng bộ lý tưởng, phần ngân sách còn lại cho vượt hạn mức là 2.000.000 đồng. Số cuộc vượt tối đa là phần nguyên của 2.000.000 / 600, tức **3.333 cuộc**; tổng tối đa **5.333 cuộc**, tiền **2.999.800 đồng**. Cuộc thứ 5.334 sẽ đưa tiền lên 3.000.400 đồng, vượt giới hạn.

Thông báo mẫu: “Bạn đã chọn cảnh báo chi tiêu 3.000.000 đồng. Cảnh báo không dừng dịch vụ; hóa đơn vẫn tăng khi tiếp tục sử dụng. Bộ đếm có thể cập nhật trễ đến 5 phút.” Nếu cần trần cứng, phải kiểm tra và giữ chỗ ngân sách **trước khi** nhận xử lý, kể cả tác vụ đang chạy hoặc đồng thời; đạt giới hạn thì dừng hay chuyển chế độ theo thỏa thuận. Chỉ cảnh báo dựa trên bộ đếm trễ không bảo đảm giữ được ngưỡng 5.333 cuộc.

### Đáp án bài 4

Chi phí trực tiếp của tháng:

```text
300.000 + 10.000 × 200 = 2.300.000 đồng
```

| Phương án ở mức 2.500 kết quả | Hóa đơn | Doanh thu trừ chi phí trực tiếp |
|---|---:|---:|
| Theo người dùng | 20 × 250.000 = 5.000.000 đồng | 2.700.000 đồng |
| Theo sử dụng | 10.000 × 600 = 6.000.000 đồng | 3.700.000 đồng |
| Theo kết quả | 2.500 × 2.000 = 5.000.000 đồng | 2.700.000 đồng |

Khi số kết quả giảm còn 1.000 nhưng khối lượng xử lý không đổi, doanh thu theo kết quả còn 2.000.000 đồng. Doanh thu trừ chi phí trực tiếp là **−300.000 đồng**.

Với mô hình lai:

- 2.500 kết quả: 1.000.000 + (2.500 − 1.000) × 2.000 = **4.000.000 đồng**; phần còn lại sau chi phí trực tiếp là **1.700.000 đồng**.
- 1.000 kết quả: **1.000.000 đồng**; phần còn lại sau chi phí trực tiếp là **−1.300.000 đồng**.

Ví dụ cho thấy phí nền tảng kèm hạn mức không đương nhiên làm doanh thu cao hơn mô hình thu thuần theo kết quả. Ở cấu hình này, 1.000 kết quả đầu được bao gồm với mức phí thấp hơn tiền mua lẻ cùng số kết quả.

Một câu trả lời có cơ sở cho phần lựa chọn có thể là:

> Chọn thử nghiệm mô hình theo sử dụng với hóa đơn mô phỏng trước, vì hiện có thể định nghĩa và đối soát cuộc hội thoại rõ hơn kết quả. Cần xác nhận người mua thấy lượng hội thoại là đại diện chấp nhận được cho giá trị, đặc biệt khi tỷ lệ tự động giải quyết thấp. Rủi ro là khách hàng giảm sử dụng vì sợ hóa đơn hoặc không chấp nhận trả tiền cho cuộc hội thoại không giải quyết được. Trước khi thử, phải chốt cách gộp một yêu cầu mở lại thành cùng hay khác cuộc hội thoại và không tính lần thử lại kỹ thuật.

Đó không phải đáp án duy nhất. Chọn theo người dùng hoặc kết quả vẫn có thể hợp lý nếu nêu được phân khúc phù hợp, bằng chứng cần kiểm chứng, điều kiện đo lường và cách xử lý rủi ro kinh tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bộ đếm dễ xây dựng chưa chắc là đơn vị tính giá tốt?
2. Chỉ số giá trị của sản phẩm và đại lượng ghi trên hóa đơn có bắt buộc giống nhau không? Khi nào nên tách chúng?
3. Giá theo người dùng có thể làm suy yếu hợp tác trong nhóm như thế nào, ngay cả khi người mua dự báo hóa đơn rất dễ?
4. Một kết quả được ghi nhận sau khi sản phẩm tham gia có chứng minh toàn bộ tác động do sản phẩm tạo ra không? Vì sao?
5. Nếu khách hàng không phản hồi sau khi nhận câu trả lời, HỗTrợ trong bài có được thu phí theo kết quả không? Có được tự áp quy tắc của nhà cung cấp khác vào đây không?
6. Hóa đơn mô phỏng khớp toàn bộ dữ liệu có đủ để kết luận mô hình giá sẽ được người mua chấp nhận không? Còn phải kiểm chứng điều gì?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không chắc**, vì dễ đếm chỉ đáp ứng một phần khả năng vận hành. Đại lượng còn phải gần giá trị trong phân khúc mục tiêu, dễ hiểu và kiểm soát với người mua, có quy tắc đối soát và không làm lệch động cơ hoặc kinh tế phục vụ.
2. **Không bắt buộc giống nhau.** Có thể theo dõi yêu cầu giải quyết tốt làm chỉ số giá trị nhưng tạm tính tiền theo người dùng hoặc cuộc hội thoại nếu bằng chứng kết quả chưa đủ tin cậy. Khi tách, phải kiểm tra sự chênh lệch để đơn vị thu tiền không ngày càng xa giá trị.
3. Nếu mỗi người được mời đều khiến hóa đơn tăng, người mua có thể hạn chế đồng nghiệp tham gia hoặc tìm cách dùng chung tài khoản. Vai trò chỉ xem miễn phí hay phân loại vai trò trả phí có thể giảm cản trở mà vẫn giữ danh tính riêng và khả năng truy vết.
4. **Không.** Thứ tự thời gian chỉ cho thấy sản phẩm có tham gia; kết quả còn có thể do nhân viên, hệ thống khác hoặc đặc điểm yêu cầu. Quy tắc ghi nhận thương mại phải được thống nhất, không được diễn đạt nó như bằng chứng nhân quả hoàn hảo.
5. **Không theo định nghĩa giả định của HỗTrợ**, vì thiếu xác nhận nghĩa là chưa đủ điều kiện và chưa bắt đầu cửa sổ chờ 7 ngày. Nhà cung cấp khác có thể công bố quy tắc khác; tham khảo giúp so sánh cách thiết kế chứ không tự thay điều khoản đã thống nhất của sản phẩm này.
6. **Chưa đủ.** Hóa đơn mô phỏng khớp giúp kiểm tra bộ đếm và cách tính, chưa chứng minh công bằng hay sẵn sàng trả tiền. Phải kiểm tra người mua tự ước lượng đúng, chấp nhận mức tiền, không né hành vi tạo giá trị, và doanh nghiệp chịu được chi phí trong các trường hợp bất lợi.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ phân khúc, người sử dụng, người mua và công việc tạo giá trị cần phục vụ.
- [ ] Đã tách đơn vị tính giá, mức giá, tính năng trong gói và chu kỳ thanh toán trong hồ sơ quyết định.
- [ ] Mỗi ứng viên có định nghĩa đơn vị, điều kiện được tính, trường hợp loại trừ và danh tính chống trùng kiểm thử được.
- [ ] Đã quy định vai trò, cấp/thu hồi quyền và thay đổi giữa kỳ nếu tính theo người dùng.
- [ ] Đã thử lại cùng sự kiện, mở lại cùng vấn đề và đổi kênh để bảo đảm không phát sinh đơn vị ngoài quy tắc.
- [ ] Đã chỉ rõ bằng chứng thành công, cửa sổ xác minh và cách xử lý thiếu xác nhận nếu tính theo kết quả.
- [ ] Đã chốt múi giờ, kỳ ghi nhận, phiên bản đơn giá và cách điều chỉnh sự kiện đến muộn hoặc hóa đơn đã chốt.
- [ ] Đã tính hóa đơn cùng chi phí trực tiếp cho tháng bình thường, cao điểm và tỷ lệ kết quả thấp; không gọi phần còn lại là lợi nhuận ròng.
- [ ] Người mua có thể tự tính tình huống mẫu và phân biệt cảnh báo mềm với trần cứng; mọi giới hạn đã được kiểm tra với độ trễ và tác vụ đang chạy.
- [ ] Đã đối soát hóa đơn mô phỏng, giới hạn dữ liệu cá nhân hiển thị và chốt điều kiện tiếp tục/dừng trước khi thay điều khoản hoặc thử thu tiền.

## Kết luận

Đơn vị tính giá quyết định khách hàng phải trả thêm khi điều gì tăng lên. Theo người dùng đặt trọng tâm vào quyền tham gia làm việc; theo sử dụng đặt trọng tâm vào hoạt động hoặc tài nguyên tiêu thụ; theo kết quả đặt trọng tâm vào thành công đã được định nghĩa và xác minh.

Trước khi chốt, hãy đặt ba câu hỏi cạnh nhau: **đơn vị có gần giá trị không, người mua có hiểu và kiểm soát được không, nhà cung cấp có đo và phục vụ bền vững không?** Lựa chọn tốt là một giả thuyết có thể kiểm chứng bằng dữ liệu khách hàng, hóa đơn mô phỏng và hành vi sau ra mắt, không chỉ là một nhãn bảng giá hấp dẫn.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của nhà cung cấp, dùng đối chiếu cách định nghĩa và vận hành đơn vị tính phí; không phải chuẩn bắt buộc chung cho mọi sản phẩm. Quy tắc giả định của HỗTrợ và toàn bộ mức giá trong bài không phải điều khoản của các nhà cung cấp này.

1. [Stripe Docs — Recurring pricing models](https://docs.stripe.com/products-prices/pricing-models)
   Tra cứu cách phân biệt mô hình theo người dùng, mức sử dụng và bậc giá, làm cơ sở mô tả đúng cấu trúc hóa đơn thay vì trộn lẫn đơn vị và cách tính.
2. [Slack Help Center — Slack’s Fair Billing Policy](https://slack.com/help/articles/218915077-Slacks-Fair-Billing-Policy)
   Đối chiếu một ví dụ thực tế về người dùng hoạt động, loại thành viên và điều chỉnh theo thời gian khi định nghĩa đơn vị theo người dùng; kiểm tra phạm vi áp dụng trên trang nguồn.
3. [Intercom Help — Fin AI Agent outcomes](https://www.intercom.com/help/en/articles/8205718-fin-ai-agent-outcomes)
   Tra cứu cách nhà cung cấp định nghĩa kết quả tính phí, giới hạn tính lặp theo hội thoại và xử lý yêu cầu hỗ trợ tiếp; so sánh với chính sách xác nhận và cửa sổ 7 ngày riêng của HỗTrợ, không đồng nhất hai chính sách.
