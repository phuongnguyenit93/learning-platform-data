# Thiên kiến xác nhận, thiên kiến người sống sót và hiệu ứng chi phí chìm

> **Trọng tâm bài học:** Nhận diện cách niềm tin sẵn có, mẫu bị chọn lọc và đầu tư quá khứ làm lệch quyết định sản phẩm. **Nguyên tắc cốt lõi:** Kiểm tra cả bằng chứng trái chiều, giới hạn kết luận theo đúng đối tượng được quan sát và so sánh các lựa chọn bằng hệ quả còn ở phía trước.

## Mục tiêu học tập

- Phân biệt ba thiên kiến bằng điểm sai lệch trong quy trình, không chỉ bằng tên gọi.
- Chuyển câu hỏi dẫn dắt thành câu hỏi trung tính về hành vi và bằng chứng có thể bác bỏ giả thuyết.
- Tính tỷ lệ với đúng mẫu số và chỉ ra nhóm bị thiếu trong một tập dữ liệu sản phẩm.
- So sánh giá trị ròng tương lai của các lựa chọn, tách khoản không thể thu hồi khỏi chi phí còn liên quan.
- Soạn bản ghi quyết định có giả thuyết cạnh tranh, điều kiện tiếp tục hoặc dừng và cách xử lý dữ liệu thiếu.

## Bối cảnh và phạm vi bài học

Một quyết định sản phẩm có thể được hỗ trợ bởi nhiều biểu đồ, phỏng vấn và cuộc họp nhưng vẫn sai lệch nếu nhóm chỉ nhìn thấy những bằng chứng thuận lợi. Vấn đề không nhất thiết là thiếu dữ liệu; đôi khi là cách chọn dữ liệu, diễn giải dữ liệu hoặc quyết định sau khi đã đầu tư quá nhiều vào một hướng.

Trong quản lý sản phẩm, ba thiên kiến đặc biệt dễ làm sai việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và điều chỉnh lộ trình là:

- **Thiên kiến xác nhận:** tìm, hiểu hoặc ghi nhớ thông tin theo cách củng cố điều mình đã tin.
- **Thiên kiến người sống sót:** suy luận từ những đối tượng còn hiện diện trong mẫu quan sát, trong khi bỏ qua những đối tượng đã biến mất hoặc không vượt qua một quá trình chọn lọc.
- **Hiệu ứng chi phí chìm:** để phần đầu tư không thể thu hồi trong quá khứ chi phối lựa chọn cho tương lai.

Sau bài này, bạn cần có khả năng nhận diện cả ba trong một quyết định sản phẩm, chỉ ra bằng chứng đang thiếu và thiết kế một bước kiểm chứng có thể làm nhóm thay đổi quyết định. Mục tiêu không phải loại bỏ mọi trực giác, mà là không để trực giác được miễn kiểm chứng.

Các sản phẩm và số liệu trong bài đều là tình huống giả định phục vụ học tập, không phải số liệu thị trường hoặc kết quả nghiên cứu thực tế.

## 1. Vì sao người làm sản phẩm dễ mắc các thiên kiến này?

Người quản lý sản phẩm thường phải quyết định trong điều kiện thiếu thông tin, hạn chế thời gian và chịu áp lực chứng minh tiến độ. Một ý tưởng đã được trình bày trước lãnh đạo có thể trở thành cam kết cá nhân. Một tính năng đã làm ba tháng có thể trở thành biểu tượng cho công sức của cả nhóm. Một vài khách hàng trung thành có thể được nhìn như đại diện cho toàn bộ thị trường.

Ba tình huống này khiến việc học hỏi dễ bị thay bằng việc bảo vệ một câu chuyện có sẵn:

| Điểm lệch trong quyết định | Câu hỏi bị bỏ quên | Hậu quả với sản phẩm |
|---|---|---|
| Chỉ tìm bằng chứng ủng hộ ý tưởng | Điều gì sẽ khiến chúng ta kết luận giả thuyết sai? | Kiểm chứng hình thức, xây giải pháp trước khi hiểu vấn đề |
| Chỉ nghiên cứu khách hàng đang thành công | Những ai không xuất hiện trong mẫu này, và vì sao? | Định vị cho nhóm rất hẹp nhưng tưởng là nhu cầu phổ biến |
| Tiếp tục vì đã bỏ nhiều công sức | Nếu bắt đầu quyết định hôm nay, ta có chọn hướng này không? | Lộ trình bị khóa, nguồn lực không đến được cơ hội tốt hơn |

Một quyết định không thuận với ý mình chưa chắc đã đúng. Một dữ kiện ủng hộ ý mình cũng chưa chắc là thiên kiến. Sai lệch nằm ở **quy trình đánh giá không cân xứng**, không phải ở việc kết luận cuối cùng là đồng ý hay phản đối.

## 2. Thiên kiến xác nhận: biến kiểm chứng thành tìm lời đồng tình

### 2.1. Cơ chế hoạt động

Giả sử nhóm phát triển **Lịch Gọn**, sản phẩm quản lý lịch hẹn cho các tiệm làm tóc. Nhóm tin rằng khách bỏ hẹn chủ yếu vì quên lịch, nên muốn xây tính năng nhắc hẹn tự động.

Giả thuyết ban đầu có thể hợp lý. Thiên kiến xuất hiện khi nhóm:

1. Chỉ mời những chủ tiệm từng đề nghị tính năng nhắc hẹn.
2. Hỏi: “Nếu hệ thống tự nhắc khách thì anh/chị sẽ đỡ mất doanh thu hơn, đúng không?”
3. Ghi lại mọi câu “có ích đấy” như bằng chứng về nhu cầu mua.
4. Xem các câu chuyện khách đổi kế hoạch, tiệm đặt lịch sai hoặc dịch vụ quá đắt là ngoại lệ không đáng kể.
5. Kết luận rằng nguyên nhân chính đã được xác nhận.

Ở đây, nhóm đã đánh đồng nhiều mệnh đề khác nhau:

```text
Có người nói tính năng nghe hữu ích
        ≠ Khách quên lịch là nguyên nhân chủ yếu
        ≠ Nhắc hẹn sẽ thay đổi hành vi
        ≠ Chủ tiệm sẽ trả tiền để sử dụng
        ≠ Giá trị thu được lớn hơn chi phí triển khai và vận hành
```

Mỗi mệnh đề cần bằng chứng riêng. Sự đồng tình với một mô tả giải pháp không tự động chứng minh vấn đề, tác động hoặc khả năng kinh doanh.

### 2.2. Những dạng thường gặp trong công việc

**Khi phỏng vấn:** hỏi dẫn dắt, trình bày giải pháp quá sớm, tiếp tục đào sâu những câu trả lời thuận lợi nhưng nhanh chóng chuyển chủ đề khi người tham gia phản đối.

**Khi phân tích dữ liệu:** chỉ xem phân khúc tăng trưởng, chỉ báo cáo chỉ số cải thiện hoặc đổi khoảng thời gian phân tích cho đến khi xuất hiện kết quả đẹp. Việc khám phá nhiều góc nhìn không tự nó sai; vấn đề là trình bày kết quả đã được chọn sau khi xem dữ liệu như thể đó là phép kiểm chứng đã định trước.

**Khi ưu tiên:** chấm điểm giá trị rất cao cho ý tưởng của mình nhưng yêu cầu bằng chứng chặt hơn với ý tưởng của nhóm khác. Cùng một mức độ bất định được xử lý khác nhau tùy người đề xuất.

**Khi tổ chức ra mắt:** coi số lượt đăng ký là thành công nhưng bỏ qua việc phần lớn người đăng ký không hoàn thành tác vụ chính hoặc không quay lại.

### 2.3. Đổi câu hỏi để tìm hiểu hành vi

| Câu hỏi dễ dẫn đến lời đồng tình | Cách hỏi có ích hơn | Điều cần ghi nhận |
|---|---|---|
| “Anh/chị có cần tính năng nhắc lịch không?” | “Lần gần nhất khách không đến, chuyện gì đã xảy ra từ lúc đặt đến lúc bỏ hẹn?” | Diễn biến cụ thể, không chỉ nhận xét chung |
| “Nếu có tính năng này thì anh/chị sẽ dùng chứ?” | “Trong tuần vừa rồi, anh/chị đã nhắc khách bằng cách nào? Mất bao lâu?” | Cách xử lý hiện tại, tần suất, chi phí thực tế |
| “Nhắc lịch sẽ giúp giảm bỏ hẹn, đúng không?” | “Có lần nào đã nhắc nhưng khách vẫn không đến không? Khi đó vì sao?” | Trường hợp phản chứng, điều kiện giới hạn |
| “Mức giá này có hợp lý không?” | “Anh/chị đang chi tiền hoặc công sức cho việc này như thế nào?” | Mức đầu tư hiện tại và người có quyền quyết định |

Không cần biến cuộc phỏng vấn thành cuộc tranh luận chống lại ý tưởng. Hãy hỏi trung tính, cho phép người tham gia kể cả chuyện thuận lợi và bất lợi, rồi tách điều họ thực sự trải qua khỏi điều họ dự đoán sẽ làm.

### 2.4. Viết trước bằng chứng có thể thay đổi quyết định

Một giả thuyết có thể kiểm chứng cần chỉ rõ nhóm nào, hoàn cảnh nào, hành vi hoặc kết quả nào được kỳ vọng. Ví dụ:

> Với các tiệm thường xuyên có khách bỏ hẹn vì quên lịch, một quy trình nhắc trước buổi hẹn sẽ làm giảm tỷ lệ bỏ hẹn mà không gây quá nhiều phản hồi khó chịu hoặc tăng công việc xử lý cho nhân viên.

Trước khi thu thập thêm bằng chứng, nhóm nên ghi:

- Những quan sát nào sẽ làm giảm niềm tin vào nguyên nhân “quên lịch”?
- Thử nghiệm nào phân biệt được tác động của lời nhắc với thay đổi lịch làm việc, khuyến mại hoặc nhóm khách khác nhau?
- Chỉ số kết quả chính là gì? Mẫu số của tỷ lệ bỏ hẹn gồm những lịch nào?
- Chỉ số bảo vệ nào cần theo dõi, chẳng hạn phản hồi không muốn nhận tin, lỗi gửi nhắc hoặc thời gian nhân viên phải xử lý?
- Kết quả nào đủ để mở rộng, kết quả nào cần nghiên cứu thêm và kết quả nào khiến nhóm dừng?

Đặt tiêu chí trước không có nghĩa là cấm sửa tiêu chí. Nếu cách đo có lỗi, có thể sửa nhưng phải ghi rõ lý do và không che việc đó trong báo cáo. Thay tiêu chí chỉ vì không thích kết quả là dấu hiệu cần xem xét lại quy trình.

## 3. Thiên kiến người sống sót: nhầm người còn ở lại với toàn bộ đối tượng cần hiểu

### 3.1. Ai đã biến mất khỏi tầm nhìn?

Một nhóm sản phẩm có thể rất gần gũi với người dùng đang hoạt động nhưng gần như không biết gì về người đã bỏ cuộc ở bước đăng ký. Các cuộc gọi chăm sóc khách hàng, nhóm cộng đồng và bảng điều khiển sử dụng thường ưu tiên những người đã vượt qua nhiều rào cản.

Những người không vượt qua rào cản đó có thể gồm:

- Người thuộc phân khúc mục tiêu nhưng không hiểu thông điệp định vị nên không đăng ký.
- Người đăng ký nhưng không nhập được lịch hẹn đầu tiên.
- Người bắt đầu dùng nhưng không đủ thời gian chuyển dữ liệu từ sổ giấy.
- Người đã thử rồi dừng vì sản phẩm không phù hợp với quy trình của tiệm.
- Người không đủ điều kiện tham gia khảo sát vì khảo sát chỉ hiển thị sau một số lần sử dụng.

“Người sống sót” ở đây không nhất thiết là người còn sống theo nghĩa đen. Đó là người hoặc đơn vị còn được quan sát sau quá trình chọn lọc. Trong phân tích sản phẩm, họ có thể là khách còn trả tiền, người hoàn tất một luồng hoặc tính năng còn tồn tại sau nhiều vòng loại bỏ.

### 3.2. Ví dụ về mẫu số bị che khuất

Giả sử Lịch Gọn có một nhóm 200 tiệm mới đăng ký trong cùng khoảng thời gian. Nhóm ghi nhận việc dùng tính năng mẫu nhắc hẹn trong tuần đầu và quan sát hoạt động ở tuần thứ tư:

| Tình trạng ở tuần thứ tư | Đã dùng mẫu nhắc hẹn trong tuần đầu | Chưa dùng mẫu nhắc hẹn trong tuần đầu | Tổng |
|---|---:|---:|---:|
| Còn hoạt động | 30 | 10 | 40 |
| Không còn hoạt động | 40 | 120 | 160 |
| Tổng | 70 | 130 | 200 |

Trong ví dụ này, “còn hoạt động” được định nghĩa là có tạo ít nhất một lịch hẹn trong tuần thứ tư. “Không còn hoạt động” chỉ là không đạt định nghĩa đó, không tự động đồng nghĩa với đã hủy tài khoản hoặc không bao giờ quay lại.

Nếu chỉ xem 40 tiệm còn hoạt động, nhóm thấy:

```text
Tỷ lệ từng dùng mẫu nhắc hẹn trong nhóm còn hoạt động
= 30 / 40 = 75%
```

Từ đó nói “75% khách hàng mới dùng tính năng này” là sai, vì tỷ lệ trong toàn bộ nhóm mới đăng ký là:

```text
Tỷ lệ dùng mẫu nhắc hẹn trong toàn bộ nhóm mới đăng ký
= (30 + 40) / 200 = 35%
```

Hai con số trả lời hai câu hỏi khác nhau. Con số 75% không sai nếu được gắn đúng phạm vi; việc khái quát nó cho tất cả khách hàng mới mới là sai lệch.

Bảng cũng cho thấy tỷ lệ còn hoạt động của nhóm dùng mẫu là 30/70, khoảng 42,9%; của nhóm không dùng là 10/130, khoảng 7,7%. Đây là **mối liên hệ trong dữ liệu quan sát**, chưa chứng minh việc dùng mẫu làm tăng khả năng duy trì. Những tiệm có nhân viên chuyên trách, lượng lịch lớn hoặc động lực chuyển đổi cao hơn có thể vừa dễ dùng mẫu vừa dễ tiếp tục sử dụng.

Đo việc dùng mẫu trong cùng tuần đầu giúp tránh một phần bất cân xứng do người ở lại có nhiều thời gian tiếp xúc tính năng hơn. Tuy vậy, cách làm này không loại hết khác biệt giữa các nhóm, cũng không thay thế một thiết kế kiểm chứng quan hệ nhân quả.

### 3.3. Đừng sửa thiên kiến bằng cách tạo thiên kiến ngược

Chỉ nói chuyện với khách đã rời đi cũng không tạo ra bức tranh đầy đủ. Có những người rời đi vì nhu cầu không còn, vì đổi mô hình kinh doanh hoặc vì không thuộc phân khúc sản phẩm muốn phục vụ.

Một cách lấy mẫu hữu ích là chủ động phủ các trạng thái liên quan đến câu hỏi:

| Nhóm cần quan sát | Câu hỏi có thể làm rõ |
|---|---|
| Có nhu cầu phù hợp nhưng chưa đăng ký | Thông điệp hoặc cách tiếp cận có làm họ hiểu đúng giá trị không? |
| Đăng ký nhưng chưa đạt giá trị đầu tiên | Bước nào gây khó khăn, và họ đã cố làm gì? |
| Đạt giá trị đầu tiên rồi ngừng hoạt động | Giá trị có lặp lại không, hoặc chi phí sử dụng có quá cao không? |
| Duy trì sử dụng | Điều kiện nào giúp họ thành công, họ dùng sản phẩm cho việc gì? |

Không nhất thiết phải lấy số lượng bằng nhau ở từng nhóm. Nghiên cứu định tính có thể chủ động chọn các trường hợp khác nhau để hiểu cơ chế. Nhưng không được lấy tỷ lệ xuất hiện trong mẫu phỏng vấn có chủ đích rồi coi là tỷ lệ phổ biến của cả thị trường.

### 3.4. Kiểm tra đường đi của dữ liệu

Trước khi tin vào một kết luận, hãy đi ngược từ bảng điều khiển về tập đối tượng ban đầu:

1. **Xác định quần thể cần kết luận:** tất cả người truy cập, khách mới đăng ký hay khách đang trả tiền?
2. **Tìm bộ lọc trước khi quan sát:** có yêu cầu đăng nhập, hoàn tất thiết lập hoặc sử dụng đủ số ngày không?
3. **Kiểm tra người thiếu dữ liệu:** lỗi đo lường, từ chối khảo sát và rời bỏ có phân bố ngẫu nhiên không?
4. **So sánh thời gian quan sát:** các nhóm đã có cùng cơ hội trải nghiệm và cùng thời gian đạt kết quả chưa?
5. **Giới hạn kết luận đúng phạm vi:** nếu chỉ có dữ liệu khách đang trả tiền, nói rõ kết luận dành cho nhóm đó.

Nếu chưa tiếp cận được người đã rời đi, có thể dùng dấu vết hành vi, lỗi hỗ trợ hoặc các bước bị bỏ dở để hình thành giả thuyết. Những nguồn này không thay thế hoàn toàn lời giải thích của người dùng. Hãy ghi phần chưa biết thay vì tự gán lý do cho họ.

## 4. Hiệu ứng chi phí chìm: lấy quá khứ làm lý do cho chi tiêu tương lai

### 4.1. Phân biệt chi phí đã mất với chi phí còn có thể thay đổi

Chi phí chìm là phần nguồn lực đã bỏ ra và không thể thu hồi dù quyết định tiếp theo là gì. Đó có thể là tiền phát triển đã chi, thời gian nghiên cứu đã dùng hoặc công sức xây dựng một hướng đi đã thất bại.

Một câu như “đã làm ba tháng rồi, không thể bỏ được” chưa trả lời câu hỏi liệu tháng tiếp theo có đáng đầu tư hay không. Quyết định hôm nay phải so sánh **giá trị, chi phí và rủi ro còn ở phía trước** của các lựa chọn.

Không phải mọi điều liên quan đến quá khứ đều phải bỏ qua:

- Kiến thức đã học có thể làm giảm bất định của bước tiếp theo.
- Thành phần kỹ thuật đã xây có thể tái sử dụng, giúp giảm chi phí tương lai.
- Dữ liệu đã nhập có thể tạo ra chi phí chuyển đổi thực sự.
- Cam kết với khách hàng có thể dẫn đến chi phí thực hiện, bồi hoàn hoặc mất niềm tin trong tương lai.
- Phần thanh toán có thể hoàn lại không phải là khoản không thể thu hồi.

Điểm cần loại khỏi lập luận là **mong muốn tiếp tục chỉ để biện minh cho phần đã mất**, không phải toàn bộ tài sản hay trách nhiệm được tạo ra từ trước.

### 4.2. Ví dụ quyết định tiếp tục hay dừng

Giả sử nhóm đã chi 300 triệu đồng để xây một mô-đun nâng cao. Toàn bộ 300 triệu này không thể thu hồi và không có giá trị bán lại trong tình huống giả định. Đánh giá mới cho thấy nhu cầu yếu hơn dự kiến.

Nhóm đang so sánh ba lựa chọn trong cùng sáu tháng tiếp theo. Tất cả giá trị trong bảng là ước tính giả định, cùng tính theo triệu đồng và cùng phạm vi thời gian:

| Lựa chọn từ hôm nay | Giá trị đóng góp kỳ vọng trước chi phí tăng thêm | Chi phí tăng thêm của lựa chọn | Giá trị ròng kỳ vọng từ hôm nay |
|---|---:|---:|---:|
| Hoàn thiện và vận hành mô-đun | 180 | 120 | 60 |
| Dừng mô-đun, chuyển sang cải thiện thiết lập ban đầu | 140 | 50 | 90 |
| Dừng, chưa triển khai sáng kiến mới | 0 | 10 | -10 |

Giá trị đóng góp đã trừ các chi phí trực tiếp gắn với việc tạo ra giá trị, nhưng chưa trừ chi phí tăng thêm ở cột kế bên; vì vậy chỉ trừ cột chi phí một lần. Chi phí tăng thêm bao gồm toàn bộ chi phí tương lai liên quan đến lựa chọn trong phạm vi ví dụ, kể cả đóng mô-đun hoặc chuyển hướng nếu có. Các lựa chọn loại trừ nhau do cùng cần một nhóm triển khai.

Theo các ước tính này, chuyển sang cải thiện thiết lập ban đầu có giá trị ròng kỳ vọng cao hơn hoàn thiện mô-đun: 90 so với 60 triệu đồng. Khoản 300 triệu đã mất không làm cho mô-đun trở thành lựa chọn tốt hơn.

Không nên gọi việc tiếp tục là “thu hồi 300 triệu” rồi bỏ qua các phương án khác. Bất kỳ giá trị tương lai nào thực sự có thể tạo ra đã phải được phản ánh trong bảng. Cộng lại khoản đã chi sẽ dẫn đến tính trùng hoặc so sánh sai.

Đây chỉ là một mô hình ra quyết định, không phải lời khuyên tự động chọn số lớn nhất. Trước khi chốt, nhóm còn phải kiểm tra độ tin cậy của ước tính, thời điểm nhận giá trị, rủi ro, ảnh hưởng khách hàng và các nghĩa vụ không thể bỏ qua. Khi độ chênh nhỏ hơn mức bất định, một thử nghiệm ngắn có thể hữu ích hơn việc giả vờ các con số là chắc chắn.

### 4.3. Dấu hiệu trong cuộc họp lộ trình

Những câu sau cần được chuyển thành câu hỏi hướng về tương lai:

| Câu dễ bị chi phí chìm chi phối | Câu hỏi thay thế |
|---|---|
| “Đã làm gần xong rồi.” | “Còn bao nhiêu chi phí để đưa đến giá trị sử dụng thực tế, kể cả vận hành và hỗ trợ?” |
| “Dừng thì phí công cả nhóm.” | “Từ hôm nay, dùng cùng nguồn lực vào đâu có lợi hơn cho mục tiêu?” |
| “Đã công bố rồi nên phải làm đủ.” | “Ta đã cam kết cụ thể gì, tác động nếu đổi hướng là gì và cách xử lý có trách nhiệm là gì?” |
| “Phải ra mắt để chứng minh quyết định ban đầu đúng.” | “Bằng chứng hiện tại ủng hộ ra mắt, thu hẹp, thử thêm hay dừng?” |

Một tính năng gần hoàn thành vẫn có thể đáng ra mắt nếu chi phí còn lại thấp và giá trị tương lai đủ cao. Khi đó lý do đúng là lợi ích từ hôm nay, không phải công sức đã bỏ ra.

## 5. Ba thiên kiến có thể tạo thành một vòng tự củng cố

Trong một dự án, chúng thường không xuất hiện riêng lẻ:

```mermaid
flowchart TD
    A["Nhóm yêu thích một ý tưởng"] --> B["Chỉ hỏi người có vẻ đồng tình"]
    B --> C["Dữ liệu thuận lợi làm tăng niềm tin"]
    C --> D["Đầu tư nhiều vào giải pháp"]
    D --> E["Chỉ nhìn khách đã thiết lập và còn dùng"]
    E --> F["Bỏ qua người thất bại hoặc rời đi"]
    F --> G["Tiếc công nên tiếp tục đầu tư"]
    G --> H["Tìm thêm bằng chứng bảo vệ quyết định cũ"]
    H --> B
    C -.-> I["Kiểm tra giả thuyết cạnh tranh"]
    E -.-> J["Rà mẫu gốc và nhóm bị thiếu"]
    G -.-> K["So sánh giá trị và chi phí từ hôm nay"]
```

Để phân biệt, hãy tìm **điểm sai lệch chính**:

- Nếu vấn đề là cách chọn và giải thích bằng chứng theo niềm tin sẵn có, xem xét thiên kiến xác nhận.
- Nếu vấn đề là tập quan sát bị lọc và thiếu nhóm đã bị loại, xem xét thiên kiến người sống sót.
- Nếu vấn đề là lấy đầu tư không thể thu hồi làm lý do tiếp tục, xem xét chi phí chìm.

Một phát biểu có thể chứa nhiều thiên kiến. Việc gắn đúng nhãn chỉ hữu ích khi dẫn đến sửa quy trình. Nói “anh đang thiên kiến” không thay thế được việc chỉ ra mẫu bị thiếu, phép so sánh sai hoặc tiêu chí quyết định chưa rõ.

## 6. Quy trình ra quyết định để hạn chế sai lệch

### Bước 1: Tách vấn đề khỏi giải pháp yêu thích

Viết vấn đề bằng đối tượng, hoàn cảnh, trở ngại và hậu quả. Ví dụ: “Các tiệm có lịch hẹn dày mất doanh thu khi khách không đến và không báo đủ sớm để lấp chỗ trống.” Chưa khẳng định nguyên nhân là quên lịch và chưa coi nhắc hẹn là đáp án duy nhất.

### Bước 2: Liệt kê các cách giải thích cạnh tranh

Với khách bỏ hẹn, có thể có các nguyên nhân: quên, đổi kế hoạch, chưa thật sự cam kết, nhận nhầm giờ hoặc khó liên hệ để hủy. Việc liệt kê không chứng minh nguyên nhân nào đúng; nó giúp nhóm biết cần hỏi và đo gì để phân biệt chúng.

### Bước 3: Chỉ rõ ai đang được quan sát và ai bị thiếu

Lập bản đồ từ người có nhu cầu đến đăng ký, thiết lập, sử dụng và duy trì. Với mỗi kết luận, ghi nhóm thực sự có dữ liệu. Không dùng “người dùng” như một nhãn chung khi dữ liệu chỉ có từ khách trung thành.

### Bước 4: Chốt tiêu chí học và tiêu chí quyết định trước thử nghiệm

Tùy mức rủi ro, chọn phỏng vấn, quan sát thao tác, thử quy trình thủ công hoặc thử nghiệm sản phẩm. Ghi trước thước đo, thời gian, đối tượng và điều kiện tiếp tục, điều chỉnh hoặc dừng. Với thử nghiệm so sánh, giữ các điều kiện đo nhất quán và xem xét khác biệt sẵn có giữa các nhóm; không gọi mọi thay đổi trước–sau là tác động của tính năng.

### Bước 5: So sánh các lựa chọn theo chi phí và giá trị còn lại

Luôn có phương án thu hẹp, dừng hoặc chưa làm. Kiểm tra chi phí vận hành, hỗ trợ, chuyển đổi và cơ hội bị bỏ lỡ, không chỉ thời gian lập trình. Khi so sánh trực tiếp các phương án loại trừ nhau, đừng vừa trừ giá trị phương án tốt nhất như một khoản chi phí cơ hội vừa so sánh với chính phương án đó lần nữa.

### Bước 6: Ghi quyết định và hẹn thời điểm xem lại

Một bản ghi ngắn nên có đủ:

```text
Quyết định cần đưa ra:
Mục tiêu sản phẩm và nhóm người dùng:
Các lựa chọn đang so sánh:
Giả thuyết và cách giải thích cạnh tranh:
Bằng chứng hiện có, phạm vi mẫu và bằng chứng trái chiều:
Điều chưa biết quan trọng nhất:
Chi phí, giá trị và rủi ro từ hôm nay:
Điều kiện tiếp tục / điều chỉnh / dừng:
Người chịu trách nhiệm và thời điểm xem lại:
```

Đây không phải hồ sơ để truy lỗi cá nhân. Nó giúp nhóm phân biệt “quyết định hợp lý với thông tin lúc đó” với “kết quả may mắn”, và nhận ra khi thông tin mới đã làm lý do cũ không còn đúng.

## 7. Xây môi trường để bằng chứng bất lợi được nói ra

Biết tên thiên kiến chưa đủ nếu mọi người bị phạt khi báo tin xấu. Một nhóm có thể duy trì vài thói quen nhỏ:

- Người dẫn dắt nêu điều chưa chắc và mời nhóm chỉ ra chỗ có thể sai trước khi tuyên bố lựa chọn mình thích.
- Yêu cầu cả đề xuất được ưa thích lẫn đề xuất thay thế dùng cùng mức bằng chứng và cùng khung chi phí.
- Nhờ một người không sở hữu ý tưởng xem xét giả định, nhưng không giao họ vai trò phản đối bằng mọi giá.
- Trình bày bằng chứng trái chiều cùng báo cáo chính thay vì giấu trong phụ lục.
- Coi việc dừng một hướng kém triển vọng là giải phóng nguồn lực, không tự động coi là thất bại của người đề xuất.
- Ghi nhận kiến thức và thành phần có thể tái sử dụng khi dừng, nhưng không gọi mọi công sức đã mất là tài sản còn giá trị.

Quy trình phải tương xứng với quyết định. Một thay đổi dễ đảo ngược có thể kiểm chứng nhanh. Một lựa chọn tốn nhiều nguồn lực, ảnh hưởng dữ liệu khách hàng hoặc tạo nghĩa vụ dài hạn cần bằng chứng và kiểm tra kỹ hơn.

## Sản phẩm mẫu: Bản ghi quyết định chống thiên kiến

### Bối cảnh và dữ kiện đầu vào

Đây là tình huống giả định độc lập, không cộng dồn người tham gia hay tiền đầu tư với các ví dụ khác. Sản phẩm **Tiệm Rõ** đang cân nhắc ra mắt mô-đun nâng cao cho các tiệm có quy trình nhập hàng hằng tuần. Nhóm đã chi 300 triệu đồng không thể thu hồi. Sáu khách trả tiền đang hoạt động nói mô-đun nghe hữu ích khi được hỏi dẫn dắt; chưa ai được quan sát sử dụng mô-đun trong quyết định nhập hàng. Nhóm chưa có dữ liệu từ người bỏ thiết lập và người ngừng dùng.

Trong sáu tháng tiếp theo, các phương án loại trừ nhau vì dùng cùng một nhóm triển khai:

| Phương án | Giá trị đóng góp kỳ vọng trước chi phí tăng thêm | Toàn bộ chi phí tăng thêm | Giá trị ròng kỳ vọng |
|---|---:|---:|---:|
| A. Hoàn thiện và vận hành mô-đun | 180 triệu đồng | 120 triệu đồng | 60 triệu đồng |
| B. Dừng mô-đun, cải thiện thiết lập ban đầu | 140 triệu đồng | 50 triệu đồng | 90 triệu đồng |
| C. Dừng và chưa làm sáng kiến mới | 0 | 10 triệu đồng | -10 triệu đồng |

Đây là ước tính nội bộ để ra quyết định trong bài học, không phải lợi ích đã đo được. Phương án B được chia thành bước kiểm chứng tối đa hai tuần, tốn không quá 8 triệu đồng, rồi mới quyết định phần việc còn lại. Khoản 8 triệu đã nằm trong tổng chi phí 50 triệu của B, không cộng thêm lần nữa. Không có nghĩa vụ hợp đồng buộc phải phát hành mô-đun trong tình huống này.

### Sản phẩm đầu ra hoàn chỉnh: Quyết định và điều kiện nghiệm thu

| Trường bản ghi | Nội dung chốt tại cuộc họp |
|---|---|
| Quyết định cần đưa ra | Có cấp nguồn lực tiếp cho A hay chuyển hướng? |
| Mục tiêu và phạm vi | Giúp các tiệm mục tiêu tự hoàn tất thiết lập dữ liệu để bắt đầu quyết định nhập hàng; chưa kết luận cho mọi loại tiệm. |
| Giả thuyết chính | Bước thiết lập dữ liệu đang cản người phù hợp đạt giá trị ban đầu. |
| Giả thuyết cạnh tranh | Người bỏ thiết lập thiếu nhu cầu nhập hàng hằng tuần, hoặc không tin dữ liệu đầu vào; rút ngắn thao tác có thể không giải quyết được. |
| Bằng chứng hiện có | Sáu lời đồng tình trong mẫu khách đang trả tiền, thu từ câu hỏi dẫn dắt. Chưa phải bằng chứng sử dụng hay tác động; thiếu quan sát ở các nhóm rời bỏ. |
| Lựa chọn tạm thời | Không cấp 120 triệu cho A. Ưu tiên B về giá trị ròng ước tính, nhưng chỉ cấp tối đa 8 triệu cho bước kiểm chứng đầu tiên; chưa cam kết toàn bộ 50 triệu. |
| Cách kiểm chứng | Tuyển có chủ đích 12 tiệm phù hợp: 4 chưa hoàn tất thiết lập, 4 đã ngừng dùng, 4 đang hoạt động. Quan sát lại lần thiết lập gần nhất rồi cho từng tiệm thử quy trình sửa đổi bằng dữ liệu thử, không dùng câu hỏi mời khen giải pháp. |
| Điều kiện thực hiện | PM ghi trước đề cương và tiêu chí; người hướng dẫn dùng cùng kịch bản, không làm hộ tác vụ. Ghi nguyên nhân bỏ dở và ý kiến trái chiều cùng các trường hợp thành công. |
| Thước đo | Số tiệm tự tạo được bộ dữ liệu đầu tiên và thực hiện một quyết định nhập hàng mẫu trong 20 phút, trên số phiên hợp lệ theo đề cương; ghi cả kết quả của từng nhóm. |
| Ngưỡng tiếp tục | Chỉ xem xét cấp phần còn lại của B nếu có đủ 12 phiên hợp lệ, ít nhất 9/12 hoàn tất, trong đó ít nhất 3/4 ở mỗi nhóm chưa thiết lập và đã ngừng dùng; không có lỗi làm sai dữ liệu đầu vào. |
| Điều chỉnh hoặc dừng | Dưới ngưỡng thì không cấp phần còn lại; phân tích trở ngại trước khi đề xuất thử khác. Nếu có lỗi sai dữ liệu thì dừng phiên bị ảnh hưởng ngay. Không tự kéo dài hoặc tăng tiền để đạt ngưỡng. |
| Trách nhiệm và xem lại | PM sở hữu bản ghi; nhà nghiên cứu tổng hợp cả trường hợp thất bại; người phụ trách nguồn lực rà soát cuối tuần thứ hai. |

Các ngưỡng 12 phiên, 20 phút và 9/12 là **tiêu chí quản trị giả định được đặt trước** trong ca này. Chúng cho phép sàng lọc mức dùng được của quy trình, không phải cỡ mẫu để khẳng định hiệu quả nhân quả hoặc tỷ lệ thành công của toàn thị trường. Bước tiếp theo nếu đạt là cập nhật ước tính và xem xét cấp nguồn lực, không tự động gọi thử nghiệm là thành công thương mại.

**Bảng nghiệm thu Given–When–Then cho bản ghi:**

| Given: Điều kiện đầu vào | When: Tình huống | Then: Hành động bắt buộc |
|---|---|---|
| Chỉ có sáu lời đồng tình từ khách đang hoạt động | Trình bày kết luận về nhu cầu | Gắn đúng phạm vi mẫu; không đổi “nghe hữu ích” thành “sẽ dùng hoặc trả thêm tiền”. |
| Các ước tính cùng phạm vi sáu tháng | So sánh A, B, C | Tính lần lượt 60, 90 và -10 triệu; không cộng 300 triệu vào lợi ích của A. |
| Đề cương đã chốt trước phiên đầu | Kết thúc đủ 12 phiên hợp lệ | Đối chiếu ngưỡng chung, hai ngưỡng theo nhóm và lỗi dữ liệu trước khi đề xuất cấp tiền. |
| Chỉ tuyển được 2/4 tiệm đã ngừng dùng | Đến hạn hai tuần | Ghi chưa đủ dữ liệu, không thay bằng hai khách trung thành rồi báo đạt; xin quyết định riêng nếu cần thử bổ sung. |
| Phát hiện lỗi nhập làm đổi số lượng hàng | Đang quan sát tác vụ | Dừng thao tác bị ảnh hưởng, cô lập dữ liệu thử và rà lỗi; không tính phiên đó là người dùng tự thất bại. |
| Bằng chứng mới cho thấy nghĩa vụ khách hàng chưa được tính | Rà phương án dừng | Cập nhật chi phí và ràng buộc tương lai rồi quyết định lại; không coi nghĩa vụ thực là chi phí chìm. |

### Vì sao thiết kế như vậy?

1. **Tách tín hiệu khỏi kết luận:** lưu cả cách hỏi lẫn giới hạn mẫu giúp người đọc không biến lời khen thành bằng chứng nhu cầu. Giả thuyết cạnh tranh giữ khả năng quy trình thiết lập không phải nguyên nhân chính.
2. **Đưa người vắng mặt trở lại nghiên cứu:** ba nhóm có trải nghiệm khác nhau giúp tìm cơ chế thất bại. Lấy mỗi nhóm bốn tiệm là chọn mẫu có chủ đích để học, không tạo tính đại diện thống kê.
3. **Giới hạn cam kết tương lai:** cấp nguồn lực theo chặng giúp mua thêm thông tin trước khi tiêu hết 50 triệu. Khoản đã chi 300 triệu không được dùng làm lý do chọn A.
4. **Tách lỗi sản phẩm khỏi lỗi đo:** nhánh thiếu người tham gia và lỗi dữ liệu ngăn nhóm hợp thức hóa kết quả đẹp. Nếu phải sửa đề cương, lập phiên bản mới và ghi rõ thay đổi thay vì âm thầm dời ngưỡng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hỏi “Tính năng này chắc giúp anh/chị tiết kiệm thời gian?” rồi đếm câu đồng ý. | Câu dẫn dắt khuyến khích lịch sự và củng cố niềm tin sẵn có; lời khen bị nhầm thành nhu cầu. | Sai: hỏi muốn có tính năng không. Đúng: hỏi lần gần nhất họ làm tác vụ, thời gian đã mất, cách xử lý và quan sát bằng chứng. |
| Gạt phản hồi về dữ liệu đầu vào sai vì “không thuộc giải pháp đang làm”. | Chỉ đào sâu bằng chứng thuận lợi, bỏ mất một nguyên nhân có thể làm giải pháp vô dụng. | Ghi phản hồi trái chiều trong báo cáo chính, tạo giả thuyết cạnh tranh và quan sát tác vụ có đầu vào sai trước khi quyết định. |
| Lấy 30/40 khách còn hoạt động từng dùng tính năng để báo “75% khách mới dùng”. | Mẫu bị lọc theo duy trì; kết luận đổi đối tượng nhưng giữ tỷ lệ của nhóm được chọn. | Ghi cả tử số, mẫu số và thời điểm: toàn bộ 200 khách mới có 70 người dùng, tức 35%; 75% chỉ thuộc 40 khách còn hoạt động. |
| Khắc phục mẫu thiếu bằng cách chỉ phỏng vấn người rời đi. | Đổi sang một bộ lọc khác; lý do rời đi có thể không liên quan vấn đề cần giải quyết. | Tuyển các trạng thái phù hợp câu hỏi, kiểm tra nhu cầu và giới hạn suy luận; không lấy tỷ lệ trong mẫu chủ đích làm tỷ lệ thị trường. |
| Khẳng định tính năng gây duy trì vì nhóm dùng có tỷ lệ ở lại cao hơn. | Khác biệt về nhân sự hoặc động lực có thể ảnh hưởng cả việc dùng lẫn duy trì; ưu tiên sai can thiệp. | Báo đây là liên hệ quan sát, tìm yếu tố gây nhiễu và thiết kế kiểm chứng so sánh phù hợp trước khi kết luận tác động. |
| Nói “đã chi 300 triệu nên phải ra mắt”, hoặc ngược lại loại cả chi phí bồi hoàn khi dừng. | Nhầm khoản mất trong quá khứ với hệ quả tương lai; dễ chọn phương án kém giá trị hoặc bỏ sót nghĩa vụ. | Loại phần 300 triệu không thể thu hồi khỏi so sánh hôm nay, nhưng tính chi phí hoàn thiện, dừng, chuyển đổi và cam kết còn phải thực hiện. |
| Đổi ngưỡng sau thử nghiệm để kết quả trở thành đạt. | Nhóm dùng dữ liệu để bảo vệ quyết định thay vì kiểm chứng; báo cáo che giấu bất định. | Chốt tiêu chí trước; nếu cách đo hỏng, ghi phiên bản và lý do sửa, báo kết quả theo cả tiêu chí cũ lẫn giới hạn của tiêu chí mới. |

## Bài thực hành

### Bài 1. Phân biệt thiên kiến và sửa câu hỏi

Một nhóm ứng dụng đặt dịch vụ có ba phát biểu độc lập: (a) “Chỉ tổng hợp ý kiến từ người đã yêu cầu tính năng, các ý kiến phản đối không cần đưa vào báo cáo”; (b) “12 khách gia hạn đều thấy thiết lập dễ, nên mọi khách mới đều thấy dễ”; (c) “Đã bỏ tám tuần làm tính năng nên phải dành thêm bốn tuần”. Ở (c), tám tuần không thể thu hồi; chưa có dữ kiện về lợi ích của bốn tuần tới.

**Đầu ra:** Gắn thiên kiến chính với từng phát biểu, chỉ rõ dữ kiện gây sai lệch; viết một câu hỏi hoặc thao tác sửa cho mỗi phát biểu. Không suy đoán động cơ cá nhân.

### Bài 2. Khôi phục mẫu số và giới hạn kết luận

Một nhóm 120 tài khoản mới được theo dõi cùng bốn tuần. Trong 30 tài khoản còn hoạt động ở tuần thứ tư, 24 đã dùng tính năng X ở tuần đầu. Trong 90 tài khoản không còn hoạt động, 36 đã dùng X ở tuần đầu. Không có dữ liệu thiếu; “hoạt động” là thực hiện ít nhất một tác vụ chính trong tuần thứ tư.

**Đầu ra:** Tính tỷ lệ dùng X trong nhóm còn hoạt động và trong toàn bộ tài khoản mới; tính tỷ lệ còn hoạt động của nhóm dùng và không dùng X. Viết một kết luận được phép và một kết luận chưa được phép, kèm lý do.

### Bài 3. Chi phí chìm và ngoại lệ có thể thu hồi

Nhóm đã chi 200 triệu đồng không thể thu hồi. Ngoài ra có khoản đặt cọc 20 triệu: được trừ vào phí triển khai nếu tiếp tục A, hoặc được hoàn toàn bộ nếu dừng A. Từ hôm nay, A tạo giá trị đóng góp 100 triệu và cần trả thêm 70 triệu **sau khi đã trừ cọc**. Chuyển sang B tạo giá trị đóng góp 80 triệu, cần 45 triệu, đồng thời trả 5 triệu chi phí đóng A. Chưa làm gì mới thì chỉ cần 5 triệu đóng A và nhận lại cọc. Mọi giá trị cùng phạm vi ba tháng, cùng đơn vị triệu đồng; A, B và chưa làm gì mới loại trừ nhau. Các ước tính được coi là chắc chắn trong phạm vi phép tính này.

**Đầu ra:** Tính giá trị ròng từ hôm nay của ba phương án, xếp hạng và giải thích cách xử lý 200 triệu cùng khoản cọc. Nêu một yếu tố thực tế còn cần rà nếu ước tính không chắc chắn.

### Bài 4. Thiết kế bước kiểm chứng trước cam kết lộ trình

**Đầu vào:**

Bạn tham dự cuộc họp của một sản phẩm hỗ trợ chủ tiệm bán hàng. Đây là tình huống độc lập với các ví dụ phía trên. Nhóm đang quyết định có nên dành thêm sáu tuần cho bảng điều khiển dự báo tồn kho hay không.

Biên bản có các thông tin:

1. Nhóm đã dành hai tháng xây bảng điều khiển. Phần công sức này không thể thu hồi.
2. Có 15 chủ tiệm trả lời phỏng vấn. Cả 15 đều đang trả tiền và sử dụng sản phẩm hằng tuần; không có người ngừng dùng hoặc chưa hoàn tất thiết lập.
3. Người phỏng vấn mở đầu: “Bảng dự báo này sẽ giúp anh/chị tránh thiếu hàng, phải không?” Có 11 người nói ý tưởng nghe hữu ích.
4. Có bốn người nêu rằng số lượng tồn kho hiện tại đã không chính xác. Nhóm xếp ý kiến này vào mục “ngoài phạm vi”, không tìm hiểu tiếp.
5. Nhóm chưa quan sát được ai dùng bảng điều khiển để thay đổi quyết định nhập hàng. Chưa có tiêu chí tiếp tục hoặc dừng được ghi trước.
6. Trưởng dự án nói: “Đã đầu tư hai tháng, bây giờ dừng thì coi như mất trắng. Phải làm tiếp để ra mắt.”

**Đầu ra:**

- Ba thiên kiến có thể xuất hiện ở đâu? Trích dữ kiện cụ thể, không chỉ nêu tên.
- Kết luận nào nhóm có thể đưa ra từ 11 câu trả lời “hữu ích”? Kết luận nào chưa được phép đưa ra?
- Nêu một giả thuyết cạnh tranh với giả thuyết “thiếu dự báo là vấn đề chính”.
- Đề xuất ba hành động trước khi cam kết thêm sáu tuần.
- Nếu quyết định tiếp tục, nhóm phải dùng loại lý do nào thay cho “đã làm hai tháng”?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

- **(a) Thiên kiến xác nhận:** tuyển người ủng hộ rồi loại ý kiến phản đối làm bằng chứng bị đánh giá không cân xứng. Sửa bằng cách ghi cả trường hợp thuận và nghịch, hỏi “Lần gần nhất tác vụ này thất bại diễn ra thế nào?” và tìm nguyên nhân cạnh tranh.
- **(b) Thiên kiến người sống sót:** 12 người gia hạn đã vượt qua bước thiết lập, không đại diện mọi người mới. Rà luồng đăng ký và tuyển thêm người bỏ thiết lập hoặc không gia hạn để tìm trở ngại; chưa được kết luận mọi khách đều gặp cùng trải nghiệm.
- **(c) Chi phí chìm:** tám tuần không thể thu hồi không chứng minh bốn tuần tới đáng đầu tư. Hỏi “Giá trị, chi phí và rủi ro còn lại là gì so với thu hẹp, chuyển hướng hoặc dừng?”; chỉ ra thiên kiến không đồng nghĩa tự động chọn dừng.

### Đáp án Bài 2

- Trong nhóm còn hoạt động, tỷ lệ đã dùng X là 24/30 = **80%**. Toàn bộ nhóm mới có 24 + 36 = 60 người dùng X, tức 60/120 = **50%**. Hai tỷ lệ khác nhau vì khác mẫu số.
- Nhóm dùng X có 24/60 = **40%** còn hoạt động. Nhóm không dùng X có 6/60 = **10%** còn hoạt động, vì 30 - 24 = 6 người còn hoạt động chưa dùng X và 120 - 60 = 60 người chưa dùng X.
- Được nói: “Trong nhóm được theo dõi, việc dùng X ở tuần đầu có liên hệ với hoạt động ở tuần thứ tư.” Chưa được nói: “X làm tỷ lệ duy trì tăng 30 điểm phần trăm”, vì chưa loại trừ khác biệt nhu cầu, năng lực hoặc động lực giữa hai nhóm. Cũng không được gọi 80% là tỷ lệ dùng của mọi tài khoản mới.

### Đáp án Bài 3

| Phương án | Giá trị ròng từ hôm nay, triệu đồng |
|---|---:|
| Tiếp tục A | 100 - 70 = **30** |
| Chuyển sang B | 80 - 45 - 5 + 20 = **50** |
| Chưa làm gì mới | 0 - 5 + 20 = **15** |

B > A > chưa làm gì mới theo dữ kiện đã cho. Khoản 200 triệu là chi phí chìm nên không đưa lại vào phép so sánh. Cọc 20 triệu có thể thu hồi nên **không** là chi phí chìm: khoản hoàn được tính ở B và phương án chưa làm gì mới. Ở A, phí trả thêm 70 triệu đã trừ cọc nên không trừ cọc hoặc cộng khoản hoàn lần nữa. Một cách kiểm tra tương đương là trừ cùng 20 triệu khỏi cả ba kết quả: A = 10, B = 30, chưa làm gì mới = -5; thứ hạng không đổi. Trong thực tế cần kiểm tra độ tin cậy của giá trị kỳ vọng hoặc nghĩa vụ với khách hàng trước khi chốt.

### Đáp án Bài 4

**Thiên kiến xác nhận:** câu mở đầu dẫn dắt và việc gạt bỏ bốn ý kiến bất lợi cho thấy cách tìm hiểu có thể đang bảo vệ giải pháp dự báo. Tuy vậy, cần kiểm tra bối cảnh trước khi kết luận về động cơ của người phỏng vấn.

**Thiên kiến người sống sót:** mẫu chỉ gồm người trả tiền đang dùng hằng tuần. Mẫu này có thể giúp hiểu nhóm hiện tại, nhưng không đủ để khái quát nhu cầu hoặc rào cản cho người chưa thiết lập xong và người đã ngừng sử dụng.

**Chi phí chìm:** lời khẳng định phải ra mắt vì đã đầu tư hai tháng lấy phần không thể thu hồi làm cơ sở cho chi tiêu tiếp. Chưa có so sánh với thu hẹp, cải thiện dữ liệu đầu vào hoặc dừng.

**Điều có thể kết luận:** 11 người trong mẫu đã phản hồi tích cực với một cách trình bày cụ thể. Không thể suy ra rằng họ chắc chắn sẽ dùng, trả thêm tiền, nhập hàng tốt hơn hoặc đại diện cho toàn bộ thị trường.

**Giả thuyết cạnh tranh:** số liệu tồn kho đầu vào không đáng tin mới là trở ngại lớn; ngay cả dự báo tốt về mặt mô hình cũng không giúp chủ tiệm quyết định nếu dữ liệu hiện tại sai.

**Ba hành động phù hợp:**

1. Quan sát một số quyết định nhập hàng gần đây và hỏi trung tính về dữ liệu, cách xử lý và hậu quả; tìm hiểu cả bốn ý kiến về tồn kho sai.
2. Bổ sung người chưa đạt giá trị ban đầu hoặc đã ngừng dùng nếu mục tiêu quyết định bao gồm các nhóm này; ghi rõ giới hạn và cách tuyển mẫu.
3. So sánh các phương án từ hôm nay, rồi thiết kế một thử nghiệm nhỏ với tiêu chí định trước, chẳng hạn kiểm tra liệu đầu ra dự báo có giúp thực hiện một quyết định nhập hàng phù hợp hơn mà không tăng quá nhiều công sức sửa dữ liệu.

Không có đủ dữ kiện để tính lợi ích hoặc đặt một ngưỡng thành công bằng số trong đề này. Muốn đặt ngưỡng, cần biết mục tiêu kinh doanh, tần suất nhập hàng, độ tin cậy dữ liệu, chi phí còn lại và mức cải thiện có ý nghĩa. Không nên tự bịa số rồi xem đó là kết quả kiểm chứng.

Nếu tiếp tục, lý do phải là giá trị kỳ vọng còn có thể tạo ra lớn hơn chi phí, rủi ro và giá trị của các phương án thay thế trong cùng phạm vi so sánh. Việc đã đầu tư hai tháng chỉ cung cấp bối cảnh, không phải bằng chứng đủ để tiếp tục.

</details>

## Câu hỏi tự kiểm tra

1. Một bằng chứng ủng hộ giả thuyết có tự động là dấu hiệu thiên kiến xác nhận không? Vì sao?
2. Khác biệt giữa hỏi người dùng về lần làm tác vụ gần nhất và hỏi họ có thích một ý tưởng là gì?
3. Nếu không liên hệ được người đã ngừng dùng, kết luận nên thay đổi thế nào?
4. Vì sao tỷ lệ trong mẫu phỏng vấn tuyển có chủ đích không phải tỷ lệ phổ biến toàn thị trường?
5. Một tính năng gần hoàn thành có thể đáng ra mắt mà không mắc hiệu ứng chi phí chìm không?
6. Có nghĩa vụ bồi hoàn cho khách khi dừng thì có được loại khoản đó vì nó bắt nguồn từ quyết định quá khứ không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Không.** Thiên kiến nằm ở cách tìm hoặc diễn giải bằng chứng thiên lệch. Nếu nhóm áp cùng tiêu chuẩn với bằng chứng thuận và nghịch, kết quả ủng hộ vẫn có thể hợp lệ.
2. Câu hỏi về lần làm gần nhất giúp kiểm tra hành vi, hoàn cảnh và cách xử lý đã xảy ra. Hỏi thích ý tưởng thường đo phản ứng với mô tả hoặc dự đoán, chưa chứng minh sử dụng hay chi trả.
3. Nêu rõ thiếu nhóm này và giới hạn kết luận ở nhóm có dữ liệu. Có thể dùng dấu vết bỏ dở để tạo giả thuyết nhưng không gán lý do rời đi như thể đã xác nhận qua người dùng.
4. Vì xác suất được chọn của các nhóm không phản ánh cơ cấu thị trường. Mẫu chủ đích giúp hiểu các cơ chế hoặc hoàn cảnh, không tự cung cấp ước lượng tỷ lệ đại diện.
5. **Có.** Nếu giá trị tương lai đủ cao so với chi phí còn lại, rủi ro và phương án thay thế thì ra mắt có thể hợp lý. “Gần xong” chỉ hữu ích khi được chuyển thành ước tính phần việc còn lại, không phải lý do bảo vệ công sức đã mất.
6. **Không.** Bồi hoàn là dòng chi phí tương lai thay đổi theo lựa chọn dừng, nên phải tính. Chỉ phần đã chi không thể thu hồi và không thay đổi giữa các lựa chọn mới được bỏ khỏi so sánh từ hôm nay.

</details>

## Checklist nghiệm thu

- [ ] Bản ghi nêu rõ quyết định, nhóm người dùng và phạm vi thời gian cần kết luận.
- [ ] Mỗi kết luận tách dữ kiện quan sát khỏi lời diễn giải, ý định và dự đoán.
- [ ] Giả thuyết chính có ít nhất một giải thích cạnh tranh cùng cách tìm bằng chứng phân biệt.
- [ ] Câu hỏi phỏng vấn không mời đồng tình và có hỏi về một trường hợp thực tế gần đây.
- [ ] Báo cáo giữ bằng chứng trái chiều cùng tiêu chuẩn đánh giá như bằng chứng thuận lợi.
- [ ] Tử số, mẫu số, bộ lọc chọn mẫu và cửa sổ quan sát được ghi đủ cho từng tỷ lệ.
- [ ] Người bỏ thiết lập, ngừng dùng hoặc thiếu dữ liệu được xét trong phạm vi quyết định; nếu không tiếp cận được thì ghi giới hạn.
- [ ] Tương quan quan sát không được trình bày như tác động nhân quả đã kiểm chứng.
- [ ] So sánh có lựa chọn dừng hoặc thu hẹp, dùng cùng phạm vi giá trị và chi phí tương lai, không đếm trùng chi phí cơ hội.
- [ ] Khoản không thể thu hồi được tách khỏi tiền có thể hoàn lại, tài sản tái sử dụng và nghĩa vụ tương lai.
- [ ] Ngưỡng tiếp tục, điều chỉnh, dừng và xử lý lỗi đo hoặc thiếu mẫu được chốt trước, có ghi lại mọi thay đổi.
- [ ] Có người chịu trách nhiệm, giới hạn cam kết nguồn lực và thời điểm xem lại quyết định.

## 8. Những điểm cần nhớ

- **Chống thiên kiến xác nhận:** tìm điều có thể bác bỏ giả thuyết, hỏi về hành vi cụ thể và đánh giá bằng chứng thuận, nghịch theo cùng tiêu chuẩn.
- **Chống thiên kiến người sống sót:** tìm người không xuất hiện trong mẫu, kiểm tra bộ lọc và mẫu số, giới hạn kết luận đúng nhóm đã quan sát.
- **Chống hiệu ứng chi phí chìm:** quyết định theo các lựa chọn và hệ quả từ hôm nay, không chi thêm chỉ để hợp thức hóa khoản đã mất.
- Một tương quan không tự chứng minh tác động; một lời khen không tự chứng minh nhu cầu; một khoản đầu tư lớn không tự chứng minh nên tiếp tục.
- Sản phẩm tốt không được tạo ra bằng cách bảo vệ mọi ý tưởng ban đầu, mà bằng cách giữ mục tiêu rõ ràng và sẵn sàng đổi hướng khi bằng chứng thay đổi.

## Tài liệu tham khảo

- [Raymond S. Nickerson (1998), Confirmation Bias: A Ubiquitous Phenomenon in Many Guises, Review of General Psychology](https://journals.sagepub.com/doi/10.1037/1089-2680.2.2.175). Tra cứu tổng quan học thuật về cách tìm và diễn giải bằng chứng theo niềm tin sẵn có; hỗ trợ phân biệt dữ kiện thuận lợi với quy trình đánh giá lệch.
- [Stephen J. Brown, William Goetzmann, Roger G. Ibbotson và Stephen A. Ross (1992), Survivorship Bias in Performance Studies, The Review of Financial Studies](https://academic.oup.com/rfs/article-abstract/5/4/553/1590264). Tra cứu nghiên cứu về sai lệch khi mẫu bị lọc theo sự tồn tại; bối cảnh gốc là quỹ đầu tư, không phải bằng chứng trực tiếp cho các số liệu sản phẩm giả định trong bài.
- [Hal R. Arkes và Catherine Blumer (1985), The Psychology of Sunk Cost, Organizational Behavior and Human Decision Processes](https://www.sciencedirect.com/science/article/abs/pii/0749597885900494). Tra cứu nghiên cứu thực nghiệm về xu hướng tiếp tục sau khi đã đầu tư tiền, thời gian hoặc công sức; đối chiếu với cách tách khoản đã mất khỏi lựa chọn tương lai.
