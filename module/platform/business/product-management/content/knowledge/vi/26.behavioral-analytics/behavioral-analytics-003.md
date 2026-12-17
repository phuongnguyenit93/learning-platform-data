# Đo retention theo tần suất sử dụng phù hợp với giá trị sản phẩm

> **Trọng tâm bài học:** Đo sự lặp lại của hành vi tạo giá trị theo nhịp công việc tự nhiên, thay vì mặc định lượt mở ứng dụng hằng ngày là retention. **Nguyên tắc cốt lõi:** Chốt đơn vị, sự kiện, cửa sổ và thời gian quan sát trước khi tính; chỉ so sánh các cohort đủ tuổi theo cùng định nghĩa.

## Mục tiêu học tập

- Phân biệt retention hành vi với activation, engagement và retention trả phí bằng một ví dụ sản phẩm.
- Lựa chọn nhịp đo dựa trên công việc người dùng và kiểm tra bằng phân bố khoảng cách giữa các lần nhận giá trị.
- Thiết kế hợp đồng đo lường có đơn vị phân tích, sự kiện hợp lệ, ranh giới cửa sổ và chính sách cohort chưa đủ tuổi.
- Tính retention đúng kỳ, quay lại ít nhất một lần và tỷ lệ gộp với mẫu số đủ điều kiện.
- Kiểm chứng kết quả bằng hành trình sát ranh giới, bản ghi trùng và dữ liệu đến muộn; chuyển phát hiện thành giả thuyết sản phẩm có thể kiểm tra.

Retention cho biết người dùng có tiếp tục nhận được giá trị từ sản phẩm sau lần đầu hay không. Nhưng “tiếp tục” không đồng nghĩa với “ngày mai lại mở ứng dụng”. Một công cụ làm việc hằng ngày, một dịch vụ đặt thực phẩm hằng tuần và một sản phẩm quyết toán thuế hằng năm có nhịp tạo giá trị rất khác nhau.

Trong quản lý sản phẩm, chọn sai nhịp đo có thể dẫn tới chọn sai vấn đề: đội ngũ đầu tư thông báo để tăng lượt mở mỗi ngày, trong khi người dùng chỉ cần hoàn thành một công việc mỗi tháng. Bài học này hướng dẫn xác định nhịp sử dụng có ý nghĩa, viết định nghĩa retention có thể kiểm tra, đọc cohort đúng cách và chuyển kết quả thành quyết định về sản phẩm.

## 1. Bắt đầu từ giá trị lặp lại, không bắt đầu từ dashboard

Một định nghĩa retention hữu ích phải trả lời được bốn câu hỏi:

1. **Ai được theo dõi?** Người dùng mới đăng ký, người đã nhận giá trị đầu tiên hay tài khoản doanh nghiệp đã triển khai?
2. **Mốc bắt đầu là gì?** Đăng ký, hoàn thành đơn đầu tiên, xuất báo cáo đầu tiên hay bắt đầu một chu kỳ cần sử dụng?
3. **Quay lại làm gì mới có ý nghĩa?** Mở ứng dụng, hoàn thành công việc cốt lõi hay đạt kết quả thực tế?
4. **Khi nào họ hợp lý để quay lại?** Ngày, tuần, tháng, mùa vụ hay lần phát sinh nhu cầu tiếp theo?

Ví dụ, sản phẩm lập thực đơn có thể tạo giá trị khi một hộ gia đình chốt được kế hoạch ăn cho tuần tới. “Mở màn hình thực đơn” là tín hiệu chú ý; “xác nhận một kế hoạch có thể sử dụng” gần với giá trị hơn. Nếu sản phẩm đặt mục tiêu hỗ trợ lập kế hoạch hằng tuần, việc đo người dùng có chốt kế hoạch ở các tuần sau sẽ có ý nghĩa hơn việc đo họ có mở ứng dụng đúng ngày kế tiếp hay không.

Không có một sự kiện đúng cho mọi sản phẩm. Đội ngũ cần kiểm tra sự kiện đại diện có thực sự gắn với công việc và kết quả mà người dùng quan tâm, thay vì chỉ chọn vì nó sẵn trong hệ thống phân tích.

### Phân biệt các khái niệm dễ bị nhập làm một

| Khái niệm | Câu hỏi được trả lời | Điều chưa thể kết luận |
|---|---|---|
| Activation | Người mới đã chạm tới giá trị ban đầu chưa? | Họ có tiếp tục nhận giá trị hay không |
| Retention hành vi | Sau mốc bắt đầu, họ có lặp lại hành vi giá trị trong khoảng đo không? | Họ có trả tiền hoặc hài lòng không |
| Engagement | Người đang dùng sử dụng sâu hoặc thường xuyên đến mức nào? | Người dùng mới có được giữ lại không |
| Retention trả phí | Quan hệ thuê bao hoặc thanh toán có được duy trì không? | Sản phẩm đang được sử dụng hữu ích đến đâu |
| Sự hài lòng | Người dùng đánh giá trải nghiệm ra sao? | Hành vi sử dụng có lặp lại không |

Một tài khoản vẫn trả phí nhưng không còn dùng là một tín hiệu khác với một người sử dụng tích cực bản miễn phí. Không thay thế các thước đo này cho nhau.

## 2. Xác định nhịp sử dụng tự nhiên

### 2.1. Xem xét công việc người dùng cần hoàn thành

Nhịp đo nên xuất phát từ nhu cầu, sau đó được kiểm tra bằng hành vi thực tế.

| Loại công việc giả định | Cơ hội nhận giá trị | Nhịp đo ban đầu có thể thử | Rủi ro khi đo quá ngắn |
|---|---|---|---|
| Xử lý công việc của nhóm vận hành | Nhiều lần trong ngày làm việc | Ngày hoặc tuần làm việc | Coi cuối tuần là mất người dùng |
| Lập kế hoạch ăn uống cho gia đình | Theo lịch mua sắm và sinh hoạt | Tuần | Xem người dùng thành công là không quay lại hằng ngày |
| Tổng hợp chi phí định kỳ | Cuối chu kỳ báo cáo | Tháng hoặc chu kỳ báo cáo | Kết luận rời bỏ trước khi công việc tiếp theo xuất hiện |
| Đặt dịch vụ cho chuyến đi | Khi có chuyến đi mới | Cửa sổ dài hơn, hoặc lần có nhu cầu tiếp theo nếu quan sát được | Ép một giao dịch không thường xuyên thành thói quen hằng tuần |
| Theo dõi tình trạng để nhận cảnh báo | Khi có bất thường | Chu kỳ được bảo vệ và phản ứng khi cần | Coi không mở ứng dụng là không có giá trị |

Các nhịp trên là giả thuyết đo lường, không phải chuẩn ngành. Trong cùng một sản phẩm, người dùng cá nhân và nhóm chuyên nghiệp có thể có tần suất hợp lý khác nhau.

### 2.2. Dùng khoảng cách giữa các lần nhận giá trị để kiểm tra

Với mỗi người dùng, sắp xếp các sự kiện giá trị hợp lệ theo thời gian rồi tính khoảng cách giữa hai lần liên tiếp. Đọc phân bố của các khoảng cách đó thay vì chỉ nhìn một số trung bình.

Cần chú ý:

- Một nhóm quay lại mỗi ngày và một nhóm quay lại mỗi tháng có thể tạo ra trung bình không đại diện cho nhóm nào.
- Người dùng có nhiều sự kiện đóng góp nhiều khoảng cách hơn. Đọc thêm phân bố theo từng người dùng hoặc từng phân khúc để tránh để nhóm dùng rất nhiều chi phối toàn bộ kết luận.
- Dữ liệu khoảng cách chỉ xuất hiện ở người đã quay lại. Người không bao giờ quay lại bị bỏ khỏi phép tính này, nên nó không tự chứng minh nhịp sử dụng của toàn bộ tập người dùng.
- Khoảng cách cuối cùng còn đang chờ không phải một khoảng cách đã hoàn tất. Đừng tự điền thời điểm kết thúc bằng ngày chốt báo cáo rồi coi đó là lần quay lại.
- Cuối tuần, kỳ nghỉ, lịch trả lương, mùa vụ hoặc thời hạn công việc có thể giải thích sự tập trung của các lần sử dụng.

Kết hợp dữ liệu này với phỏng vấn: “Lần gần nhất bạn cần làm việc này là khi nào?”, “Điều gì khiến bạn bắt đầu?” và “Khi nào bạn dự kiến cần lại?”. Hỏi về công việc thực tế giúp phân biệt không còn nhu cầu với có nhu cầu nhưng sản phẩm không đáp ứng được.

### 2.3. Chọn độ rộng cửa sổ đo

Cửa sổ quá hẹp làm bỏ sót hành vi sử dụng hợp lý. Cửa sổ quá rộng che mất sự suy giảm tốc độ quay lại.

Ví dụ, người dùng lập kế hoạch sau 6 ngày hoặc 8 ngày đều có thể đang duy trì nhịp gần hằng tuần. Một chỉ số “quay lại đúng ngày thứ 7” sẽ bỏ sót cả hai. Cửa sổ theo tuần hoặc một cửa sổ quanh thời điểm dự kiến có thể phản ánh tốt hơn, nhưng phải công bố chính xác ranh giới.

Chọn một chỉ số chính phù hợp với lời hứa giá trị; giữ thêm một hoặc hai nhịp phụ để quan sát độ nhạy. Không đổi qua lại giữa ngày, tuần và tháng chỉ để chọn biểu đồ có hình đẹp nhất.

## 3. Viết hợp đồng đo lường retention

Trước khi dựng biểu đồ, nhóm sản phẩm, phân tích và kỹ thuật nên thống nhất một định nghĩa bằng văn bản. Ví dụ dưới đây là tình huống học tập giả định, không phải số liệu của một doanh nghiệp.

| Thành phần | Định nghĩa cho sản phẩm lập thực đơn |
|---|---|
| Đơn vị phân tích | Một hộ gia đình có mã định danh ổn định |
| Tập người dùng | Hộ gia đình lần đầu xác nhận một kế hoạch thực đơn hợp lệ |
| Mốc `t0` | Thời điểm xác nhận hợp lệ đầu tiên |
| Cohort | Các hộ có `t0` trong cùng tuần lịch theo múi giờ đã thống nhất |
| Sự kiện quay lại | Xác nhận kế hoạch cho một chu kỳ thực đơn mới |
| Điều kiện hợp lệ | Kế hoạch đã xác nhận, không phải bản nháp, tài khoản thử nội bộ hoặc bản ghi trùng |
| Cửa sổ chính | Tuần tương đối kể từ `t0`, mỗi tuần đủ 7 ngày |
| Cửa sổ W0 | `[t0, t0 + 7 ngày)`; dùng để mô tả giai đoạn khởi đầu |
| Cửa sổ W1 | `[t0 + 7 ngày, t0 + 14 ngày)` |
| Cửa sổ W4 | `[t0 + 28 ngày, t0 + 35 ngày)` |
| Tử số W4 | Số hộ trong cohort có ít nhất một sự kiện quay lại hợp lệ trong W4 |
| Mẫu số W4 | Số hộ trong cohort đủ thời gian quan sát trọn W4 |
| Quy tắc công bố | Chỉ công bố ô cohort khi cả cohort đã có cửa sổ hoàn chỉnh; ghi rõ thời điểm chốt dữ liệu |

Ký hiệu `[a, b)` nghĩa là tính thời điểm bắt đầu `a` nhưng không tính thời điểm kết thúc `b`. Một sự kiện xảy ra đúng `t0 + 14 ngày` thuộc W2, không đồng thời thuộc W1.

Việc cohort được nhóm theo tuần lịch không có nghĩa cửa sổ quay lại cũng bắt buộc là tuần lịch. Trong định nghĩa này, từng hộ có cửa sổ tính tương đối từ `t0`. Nếu chuyển sang tuần lịch, người bắt đầu Chủ nhật có thời gian tiếp xúc trong tuần đầu rất khác người bắt đầu thứ Hai. Hai cách đều dùng được khi phù hợp, nhưng không so sánh các kết quả như thể chúng cùng một định nghĩa.

Một lần chỉnh sửa kế hoạch cũ không được tính thành nhận giá trị cho chu kỳ mới. Ngược lại, không nên vô tình loại bỏ mọi lần xác nhận sau lần đầu vì cùng một hộ gia đình tạo sự kiện.

### Chọn mốc bắt đầu theo câu hỏi quản lý sản phẩm

- **Từ đăng ký đến quay lại:** Đánh giá tổng thể khả năng đưa người mới vào vòng lặp giá trị, bao gồm cả bước tiếp cận giá trị đầu tiên.
- **Từ activation đến quay lại:** Đánh giá khả năng duy trì giá trị sau khi người dùng đã trải nghiệm được nó.
- **Từ bắt đầu trả phí đến tiếp tục sử dụng:** Đánh giá trải nghiệm của nhóm khách hàng trả phí, không đại diện cho toàn bộ người đăng ký.

Không chỉ báo cáo retention sau activation khi một phần lớn người đăng ký chưa activation. Một trải nghiệm đầu vào kém có thể biến mất khỏi biểu đồ nếu chỉ giữ lại nhóm đã thành công.

## 4. Công thức và ba cách hiểu “quay lại”

Gọi `C` là tập đơn vị trong cohort, `Eₖ` là tập đã có đủ thời gian quan sát cửa sổ `k`, và `Aₖ` là tập có ít nhất một hành vi giá trị hợp lệ trong cửa sổ đó.

```text
Retention theo cửa sổ k = |C ∩ Eₖ ∩ Aₖ| / |C ∩ Eₖ|
```

Với cohort hoàn chỉnh, `Eₖ` bao gồm toàn bộ `C`, nên mẫu số chính là quy mô cohort ban đầu. Một đơn vị thực hiện hành vi mười lần trong cửa sổ vẫn chỉ đóng góp một vào tử số retention.

Nếu mẫu số bằng không, kết quả là “chưa có dữ liệu đủ điều kiện”, không phải 0%.

### 4.1. Retention đúng ngày hoặc đúng kỳ

- D7 đúng ngày: Có hành vi trong khoảng ngày thứ 7, theo ranh giới ngày đã chọn.
- W4 theo định nghĩa ở trên: Có hành vi trong khoảng `[28, 35)` ngày kể từ `t0`.

W4 không yêu cầu đã quay lại ở W1, W2 và W3. Vì vậy, đường retention theo từng cửa sổ không bắt buộc giảm đều: người dùng có thể bỏ một kỳ rồi quay lại.

### 4.2. Retention tích lũy trong một khoảng

Ví dụ: “Có ít nhất một lần quay lại trong W1 đến W4”. Đây là hợp của các tập người quay lại trong các cửa sổ đó.

```text
Quay lại ít nhất một lần trong W1–W4
= số đơn vị duy nhất có sự kiện ở W1 hoặc W2 hoặc W3 hoặc W4
  / số đơn vị đủ thời gian quan sát hết W4
```

Chỉ số này trả lời có quay lại lần nào trong khoảng, không trả lời có duy trì đều tới tuần thứ tư hay không. Không cộng các tử số theo tuần, vì một người có thể xuất hiện ở nhiều tuần.

### 4.3. Retention từ mốc trở đi

Một số công cụ gọi đây là rolling hoặc unbounded retention: có hành vi tại hoặc sau một mốc tuổi cohort. Nhãn và cách triển khai giữa các công cụ có thể khác nhau; phải đọc định nghĩa thực tế thay vì suy từ tên.

Trong báo cáo hữu hạn, cần ghi cả đầu và cuối khoảng quan sát. Ví dụ “có quay lại từ đầu W4 tới hết W8” cần tất cả đơn vị trong phép so sánh có đủ thời gian tới hết W8. Nếu cohort cũ được quan sát thêm nhiều tháng còn cohort mới chỉ vừa qua W4, cohort cũ có nhiều cơ hội quay lại hơn.

Loại chỉ số này cho thấy khả năng trở lại sau một mốc nhưng không chứng minh thói quen lặp lại thường xuyên. Một người quay lại duy nhất ở tháng thứ sáu vẫn có thể được tính, tùy cửa sổ đã công bố.

## 5. Đọc bảng cohort bằng số liệu cụ thể

Giả sử hai cohort của sản phẩm lập thực đơn có dữ liệu sau. Mỗi cohort gồm 100 hộ đã activation. Tại ngày chốt báo cáo, cohort A đã quan sát trọn W4; cohort B mới quan sát trọn W2.

| Cohort | Quy mô | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|---:|
| A | 100 | 60/100 = 60% | 52/100 = 52% | 48/100 = 48% | 45/100 = 45% |
| B | 100 | 66/100 = 66% | 57/100 = 57% | Chưa đủ thời gian | Chưa đủ thời gian |

### Những kết luận được phép rút ra

- Retention W4 của cohort A là 45%: 45 trong 100 hộ có hành vi giá trị ở cửa sổ W4.
- B cao hơn A ở W1 là 6 điểm phần trăm và ở W2 là 5 điểm phần trăm, theo số liệu quan sát hiện có.
- Nếu cần gộp W2 của hai cohort này, kết quả là `(52 + 57) / (100 + 100) = 54,5%`.
- Ở W4, chỉ A đủ điều kiện. Không lấy `45/200 = 22,5%`, vì như vậy đang coi toàn bộ B là không quay lại trước khi họ có cơ hội.

### Những kết luận chưa được phép rút ra

- “B tốt hơn A ở dài hạn”: chưa có W4 của B.
- “Bản thiết kế mới gây ra mức tăng 5 điểm phần trăm”: còn có thể khác nguồn thu hút, mùa vụ hoặc đặc điểm người dùng.
- “Có 60 + 52 + 48 + 45 = 205 hộ quay lại”: đó là tổng lượt xuất hiện theo cửa sổ, không phải số hộ duy nhất.
- “45/48 hộ từ W3 được giữ tới W4”: chưa biết bao nhiêu hộ W4 cũng nằm trong W3. Muốn tính xác suất chuyển tiếp cần lấy giao hai tập hộ.
- “55% của A đã rời bỏ vĩnh viễn”: không có hành vi trong W4 không đồng nghĩa sẽ không bao giờ trở lại.

Khi gộp cohort có kích thước khác nhau, dùng tổng tử số chia tổng mẫu số đủ điều kiện. Trung bình đơn giản các tỷ lệ cho mỗi cohort trọng số như nhau, không phải cho mỗi người dùng trọng số như nhau.

### Không bỏ qua độ bất định

Một tỷ lệ luôn cần đi kèm tử số và mẫu số. Mức 50% từ 2 hộ không có sức nặng như 50% từ 2.000 hộ. Khi quyết định quan trọng phụ thuộc vào chênh lệch nhỏ, cần ước lượng khoảng bất định và thiết kế so sánh phù hợp; không xem mọi khác biệt của hai ô màu là thay đổi thật.

## 6. Thời gian quan sát và chất lượng dữ liệu

### 6.1. Cohort chưa trưởng thành không phải cohort thất bại

Một hộ bắt đầu cách đây 20 ngày chưa có cơ hội hoàn tất W4. Đây là quan sát còn bị giới hạn bởi thời gian, không phải bằng chứng không quay lại.

Có hai chính sách thường dùng:

1. **Chờ cả cohort đủ thời gian:** Để trống ô tương lai cho đến khi thành viên bắt đầu muộn nhất cũng hoàn tất cửa sổ. Dễ đọc và giữ mẫu số nhất quán trong từng cohort.
2. **Dùng tập đủ điều kiện ở từng cửa sổ:** Có thể công bố sớm hơn nhưng phải hiển thị mẫu số từng ô và cảnh báo tập người dùng thay đổi. Kết quả tạm thời có thể thiên về người vào sớm.

Chọn chính sách trước, dùng nhất quán và không trộn hai cách trong cùng một đường biểu diễn mà không giải thích.

### 6.2. Các kiểm tra dữ liệu cần có

- **Định danh:** Một người đổi thiết bị hoặc đăng nhập sau khi dùng ẩn danh có bị tính thành người mới không? Một hộ có nhiều thành viên có bị tách sai không?
- **Sự kiện trùng:** Gửi lại do mạng yếu có làm nhân đôi sự kiện không? Đếm đơn vị duy nhất chưa đủ nếu bản ghi trùng làm sai mốc activation hoặc sai điều kiện kế hoạch mới.
- **Thời gian sự kiện:** Phân biệt thời điểm hành vi thực sự xảy ra và thời điểm máy chủ nhận được. Sự kiện đến muộn có thể làm thay đổi ô đã công bố.
- **Múi giờ và ranh giới:** Xác định ngày theo múi giờ nào. Nếu dùng khoảng thời gian đủ 7 × 24 giờ thì nói rõ; nếu dùng tuần lịch địa phương thì xử lý theo lịch đó.
- **Độ phủ:** Phiên bản cũ, nền tảng khác hoặc người chặn thu thập có thể khiến một nhóm thiếu sự kiện. Không mặc định thiếu bản ghi nghĩa là không sử dụng.
- **Lịch sử:** Nếu dữ liệu chỉ bắt đầu từ tháng này, sự kiện đầu tiên được nhìn thấy có thể không phải lần sử dụng đầu đời.
- **Tập bị loại:** Loại tài khoản nội bộ, thử nghiệm và hành vi tự động theo quy tắc công bố trước. Không loại người đã rời bỏ chỉ để cải thiện tỷ lệ.
- **Thay đổi công cụ:** Ghi lại khi đổi tên sự kiện, điều kiện hợp lệ hoặc cách ghép định danh; một bước nhảy số liệu có thể do đo lường.

Chỉ thu thập dữ liệu cần thiết để trả lời câu hỏi sản phẩm. Sự kiện có thể mang mã giả danh và thuộc tính tối thiểu; không cần đưa nội dung riêng tư của kế hoạch hoặc dữ liệu nhạy cảm vào dashboard retention.

### Luồng tính toán có thể kiểm tra độc lập

```text
1. Lấy các sự kiện hợp lệ theo phiên bản định nghĩa đã chốt.
2. Khử bản ghi trùng và ghép đúng đơn vị phân tích.
3. Tìm mốc bắt đầu đúng của từng đơn vị từ lịch sử đủ tin cậy.
4. Gán cohort theo quy tắc đã thống nhất.
5. Với mỗi đơn vị và mỗi cửa sổ k:
   - xác định thời điểm mở và đóng cửa sổ;
   - kiểm tra đã quan sát trọn cửa sổ chưa;
   - nếu đã đủ, ghi nhận có/không có ít nhất một sự kiện quay lại hợp lệ.
6. Tổng hợp tử số, mẫu số, tỷ lệ và thời điểm chốt dữ liệu.
7. Kiểm tra thủ công vài hành trình mẫu, nhất là sự kiện nằm sát ranh giới.
```

Đây là mô tả xử lý, không phụ thuộc một nền tảng phân tích cụ thể. Nó giúp người quản lý sản phẩm trao đổi với người phân tích về ý nghĩa của phép đo thay vì chỉ về một tên biểu đồ.

## 7. Những trường hợp không nên ép vào nhịp ngày hoặc tuần

### 7.1. Sản phẩm có nhu cầu không thường xuyên

Với sản phẩm dùng khi đổi nhà hoặc đi du lịch, không quay lại sớm có thể vì chưa phát sinh nhu cầu. Cần kết hợp:

- Thành công của lần sử dụng hiện tại.
- Tỷ lệ quay lại trong một cửa sổ dài phù hợp, có đủ thời gian quan sát.
- Tỷ lệ chọn lại sản phẩm khi có cơ hội sử dụng mới, nếu cơ hội đó được quan sát độc lập.
- Lý do không dùng lại: không có nhu cầu, quên sản phẩm, chuyển sang lựa chọn khác hay lần trước không thành công.

“Tỷ lệ chọn lại khi có nhu cầu” là chỉ số có điều kiện, không phải retention của toàn bộ cohort. Mẫu số phải là các cơ hội đủ điều kiện đã biết, không phải chỉ những người quay lại mở ứng dụng. Nếu không nhìn thấy nhu cầu bên ngoài sản phẩm, nói rõ giới hạn đó; không tự khẳng định mọi người im lặng đều chưa có nhu cầu.

### 7.2. Giá trị tồn tại khi người dùng không mở ứng dụng

Sao lưu tự động, giám sát hoặc cảnh báo có thể tiếp tục mang lại giá trị ở nền. Với loại sản phẩm này, cần theo dõi trạng thái được phục vụ thành công, tính tin cậy và phản ứng khi có tình huống cần xử lý, bên cạnh hành vi chủ động.

Không gọi tác vụ nền do hệ thống tự chạy là “người dùng quay lại”. Có thể dùng chỉ số duy trì bảo vệ hoặc duy trì trạng thái dịch vụ, nhưng phải đặt tên đúng để tránh đánh đồng với retention hành vi.

### 7.3. Sản phẩm doanh nghiệp có nhiều người dùng trong một tài khoản

Retention cấp người dùng trả lời ai còn làm việc với sản phẩm. Retention cấp tài khoản trả lời tổ chức nào còn nhận giá trị. Hai chỉ số có thể đi ngược nhau khi nhân sự thay đổi nhưng quy trình vẫn được sử dụng.

Một tài khoản có 1 trong 100 thành viên mở ứng dụng chưa chắc là một tài khoản khỏe mạnh. Định nghĩa hành vi giá trị ở cấp tổ chức có thể yêu cầu hoàn thành một quy trình, có độ phủ vai trò cần thiết hoặc xử lý được khối lượng công việc phù hợp. Không áp một ngưỡng tùy ý cho mọi loại khách hàng.

## 8. Phân tích phân khúc mà không tự tạo kết luận sai

Một đường retention trung bình có thể che nhiều vấn đề khác nhau. Các cách tách hữu ích gồm:

- Nhu cầu và vai trò: người lập kế hoạch chính so với thành viên chỉ xem.
- Tần suất nhu cầu: hằng tuần so với không đều.
- Nguồn thu hút và lời hứa ban đầu: người đến vì đúng công việc cốt lõi so với vì một ưu đãi.
- Nền tảng, phiên bản và chất lượng trải nghiệm đầu vào.
- Loại khách hàng hoặc quy mô tổ chức tại thời điểm bắt đầu.

Ưu tiên thuộc tính biết được tại mốc bắt đầu khi so sánh khả năng giữ người. Ví dụ, chia nhóm theo “sau này đã hoàn thành 10 kế hoạch” rồi kết luận nhóm đó có retention tốt hơn không giúp chứng minh 10 kế hoạch là nguyên nhân; chính điều kiện chọn nhóm đã ưu tiên người sống sót và sử dụng lâu.

Phân khúc phát sinh sau mốc bắt đầu vẫn có thể dùng để mô tả hành trình hoặc tìm giả thuyết, nhưng không diễn giải như một so sánh nhân quả công bằng.

Khi cơ cấu khách hàng thay đổi, chỉ số tổng có thể giảm dù từng nhóm không xấu đi. Luôn kiểm tra cơ cấu cohort trước khi đưa một tính năng vào lộ trình chỉ vì biểu đồ tổng đi xuống.

## 9. Từ phát hiện đến giả thuyết và ưu tiên sản phẩm

Retention là tín hiệu điều tra, không tự nói phải xây gì. Một chuỗi làm việc hợp lý là:

```mermaid
flowchart TD
    A["Nhìn thấy retention thay đổi"] --> B["Kiểm tra định nghĩa và dữ liệu"]
    B --> C{"Dữ liệu đáng tin và cohort đủ tuổi?"}
    C -->|Chưa| D["Sửa đo lường hoặc chờ đủ cửa sổ"]
    D --> B
    C -->|Có| E["So sánh cohort cùng tuổi và điều kiện"]
    E --> F["Tìm phân khúc và thời điểm bị ảnh hưởng"]
    F --> G["Đối chiếu hành trình và nghiên cứu người dùng"]
    G --> H["Đề xuất thay đổi nhắm đúng trở ngại"]
    H --> I["Kiểm chứng và quan sát đủ chu kỳ"]
    I --> J["Quyết định ưu tiên hoặc điều chỉnh giả thuyết"]
```

### Ví dụ diễn giải hành động

| Quan sát | Giả thuyết cần kiểm tra | Hướng thử nghiệm có thể cân nhắc |
|---|---|---|
| Nhiều người đăng ký nhưng ít activation | Chưa hiểu lợi ích hoặc công sức ban đầu quá cao | Rút ngắn bước đầu, giúp tạo kết quả đầu tiên |
| Activation tốt nhưng W1 thấp | Giá trị lần đầu chưa đủ, hoặc chưa có tác nhân quay lại | Phỏng vấn người bỏ kỳ đầu; kiểm tra chất lượng kết quả và lịch công việc |
| W1 tốt, W4 giảm rõ | Giá trị khó duy trì, dữ liệu không được cập nhật hoặc công việc quá tốn công | Hỗ trợ tái sử dụng kế hoạch, giảm thao tác lặp lại nếu đúng nguyên nhân |
| Lượt mở tăng nhưng hành vi giá trị không tăng | Tác động chủ yếu là kéo chú ý | Đánh giá lại thông báo và điểm đến sau khi mở |
| Cohort mới giảm ở mọi phân khúc sau một bản phát hành | Có thể có lỗi trải nghiệm hoặc lỗi ghi nhận | Kiểm tra kỹ thuật và chất lượng dữ liệu trước khi thay chiến lược |

Không ưu tiên chỉ theo độ lớn của một tỷ lệ. Cân nhắc số người bị ảnh hưởng, giá trị công việc, mức độ chắc chắn về nguyên nhân và công sức giải quyết. Một thay đổi giúp người dùng hoàn thành công việc mỗi tháng có thể đáng làm hơn một thay đổi tăng lượt mở mỗi ngày nhưng không tạo thêm kết quả.

### Thiết kế kiểm chứng gắn với nhịp đo

Với sản phẩm hằng tuần, giả thuyết có thể là: “Cho phép tái sử dụng thực đơn đã xác nhận sẽ giảm công sức lập kế hoạch và tăng tỷ lệ xác nhận chu kỳ mới ở W4”.

Trước khi triển khai, xác định:

- Đối tượng đủ điều kiện, đơn vị phân nhóm và cách hạn chế ảnh hưởng chéo giữa các thành viên cùng hộ.
- Mốc bắt đầu quan sát thống nhất. Nếu thay đổi có thể ảnh hưởng activation, không chỉ so sánh nhóm đã activation sau khi tiếp xúc thay đổi; cần giữ một chỉ số trên tập phân nhóm ban đầu để tránh chọn lọc sau can thiệp.
- Chỉ số chính là retention hành vi giá trị ở cửa sổ đã chọn, không phải lượt bấm nút tái sử dụng.
- Chỉ số chẩn đoán như thời gian hoàn thành và tỷ lệ lỗi.
- Chỉ số bảo vệ như chất lượng kế hoạch, mức độ phù hợp và tỷ lệ người tắt nhắc nhở nếu có dùng nhắc nhở.
- Thời gian chờ đủ cho cửa sổ chính cộng độ trễ dữ liệu; cần đủ mẫu để đánh giá tác động có ý nghĩa.

Một chỉ số sớm có thể giúp phát hiện lỗi, nhưng không thay thế được kết quả W4 trước khi W4 xảy ra. Cũng không dùng cohort từ hai thời kỳ khác nhau làm bằng chứng nhân quả mà bỏ qua mùa vụ và khác biệt nguồn người dùng.

## 10. Bản ghi quyết định nên đi cùng biểu đồ

Một báo cáo retention có thể dùng để ra quyết định cần ghi ngắn gọn:

- Công việc và giá trị nào đang được đo.
- Đơn vị phân tích, mốc bắt đầu và sự kiện quay lại hợp lệ.
- Nhịp sử dụng được giả định và bằng chứng chọn nhịp đó.
- Loại retention, ranh giới cửa sổ, mẫu số và chính sách cohort chưa đủ tuổi.
- Thời điểm chốt dữ liệu, độ trễ và thay đổi định nghĩa nếu có.
- Phát hiện đã biết, phần chưa chắc và giả thuyết cần kiểm tra tiếp.
- Quyết định sẽ thay đổi điều gì trong ưu tiên, lộ trình hoặc kế hoạch kiểm chứng.

Điểm cốt lõi không phải làm đường retention cao nhất. Đó là biết người dùng có tiếp tục nhận được giá trị ở đúng nhịp công việc của họ hay không, rồi dùng bằng chứng đó để cải thiện sản phẩm thay vì chỉ tăng số lần xuất hiện trên màn hình.

## Sản phẩm mẫu: biên bản đo retention cho ứng dụng lập thực đơn

### Bối cảnh và đầu vào

Đây là bộ dữ liệu giả định độc lập với bảng 100 hộ ở mục 5. Nhóm sản phẩm muốn biết các hộ còn xác nhận thực đơn ở W4 không, trước khi quyết định có ưu tiên chức năng tái sử dụng thực đơn hay không. Lịch mua sắm hằng tuần và nghiên cứu công việc là căn cứ chọn nhịp tuần, không phải vì dashboard mặc định có sẵn W4.

Để dễ kiểm tra bằng tay, bốn hộ H01–H04 đều có lần xác nhận hợp lệ đầu tiên cho chu kỳ C0 tại `2026-01-01 00:00 UTC`. Lịch sử trước đó đã được kiểm tra; đây không chỉ là lần đầu hệ thống mới nhìn thấy sự kiện. Không có hộ nội bộ. Mỗi hộ chỉ có các sự kiện liên quan dưới đây ngoài lần activation; các chu kỳ C1 của từng hộ đều là chu kỳ mới, khác C0.

| Hộ | Mã sự kiện | Thời điểm hành vi theo UTC | Nội dung | Số lần máy chủ nhận bản ghi |
|---|---|---|---|---:|
| H01 | E101 | 2026-01-29 00:00 | Xác nhận C1 hợp lệ | 2, cùng mã sự kiện |
| H02 | E201 | 2026-01-31 10:00 | Chỉnh sửa thực đơn C0 | 1 |
| H03 | E301 | 2026-02-05 00:00 | Xác nhận C1 hợp lệ | 1 |
| H04 | E401 | 2026-02-04 23:59 | Xác nhận C1 hợp lệ | 1 |

Chốt dữ liệu lúc `2026-02-07 00:00 UTC`. Quy trình dữ liệu của tình huống này đã đối soát đầy đủ sự kiện trước `2026-02-05 00:00 UTC`; hai ngày là độ trễ đã chọn cho ca học tập, không phải tiêu chuẩn chung. Không tự suy rằng mọi pipeline đều đầy đủ sau 48 giờ.

### Đầu ra hoàn chỉnh: biên bản RET-WEEK-01

**Hợp đồng tính:** phiên bản 1; đơn vị là `household_id`; mốc bắt đầu là lần xác nhận hợp lệ đầu tiên; cohort nhóm theo tuần lịch UTC bắt đầu thứ Hai. Cửa sổ hành vi dùng thời gian trôi qua, mỗi ngày đủ 24 giờ, không dùng tuần lịch. Sự kiện quay lại phải là xác nhận một chu kỳ mới, không phải chỉnh sửa, bản nháp hoặc gửi lại. Khử trùng theo mã sự kiện trước khi xác định mốc và chu kỳ; tử số cuối cùng đếm hộ duy nhất. Chỉ xuất bản ô khi toàn bộ cohort đã hoàn tất cửa sổ và dữ liệu cho cửa sổ đã đối soát.

| Quy tắc nghiệm thu | Given – When – Then |
|---|---|
| Đầu cửa sổ được tính | **Given** W4 là `[t0 + 28 ngày, t0 + 35 ngày)`; **When** E101 xảy ra đúng đầu W4; **Then** tính H01 một lần dù máy chủ nhận lại E101 |
| Sửa chu kỳ cũ không phải quay lại | **Given** H02 đã xác nhận C0 ở `t0`; **When** H02 chỉ chỉnh sửa C0 trong W4; **Then** H02 không vào tử số |
| Cuối cửa sổ thuộc kỳ sau | **Given** W4 đóng lúc 2026-02-05 00:00 UTC; **When** E301 xảy ra đúng thời điểm đó; **Then** không tính H03 ở W4, có thể xét ở W5 khi W5 đủ tuổi |
| Điều kiện công bố | **Given** toàn bộ bốn hộ đã qua cuối W4 và dữ liệu W4 đầy đủ; **When** chốt báo cáo ngày 07/02; **Then** công bố tử số, mẫu số, tỷ lệ và thời điểm chốt |
| Mẫu số rỗng hoặc chưa trưởng thành | **Given** không có hộ đủ điều kiện hoặc cohort chưa hoàn tất cửa sổ; **When** yêu cầu tỷ lệ; **Then** ghi “chưa đủ dữ liệu”, không ghi 0% |
| Sự kiện đến sau bản chốt | **Given** một sự kiện được đối soát bổ sung có thời điểm hành vi nằm trong W4; **When** xác minh sự kiện hợp lệ; **Then** tính vào W4 ở bản sửa đổi, lưu lý do và thời điểm sửa, không đẩy sang kỳ nhận bản ghi |

**Bảng kết quả xuất bản:**

| Cohort theo `t0` | Cửa sổ W4 theo UTC | Hộ đạt | Tử số / mẫu số | Retention W4 | Trạng thái |
|---|---|---|---|---:|---|
| Tuần bắt đầu 2025-12-29 | 2026-01-29 00:00 đến trước 2026-02-05 00:00 | H01, H04 | 2 / 4 | 50% | Đủ tuổi, dữ liệu đã đối soát; chốt 2026-02-07 00:00 UTC |

**Diễn giải và quyết định:** 2 trong 4 hộ có xác nhận chu kỳ mới ở W4. H02 không có hành vi giá trị mới trong W4; H03 quay lại ở W5, nên không thể gọi hai hộ này là rời bỏ vĩnh viễn. Mẫu bốn hộ chỉ đủ minh họa phép tính, không đủ làm căn cứ triển khai rộng chức năng mới. Bước tiếp theo là kiểm tra trên cohort đủ lớn và nghiên cứu trở ngại lập kế hoạch; nếu dữ liệu ủng hộ giả thuyết công sức lặp lại cao, thiết kế thử nghiệm tái sử dụng thực đơn với chỉ số chính W4 và chỉ số bảo vệ chất lượng kế hoạch.

### Vì sao chọn thiết kế này?

1. **Đo ở cấp hộ:** nhiều thành viên cùng hoàn thành một kế hoạch không được biến thành nhiều người dùng được giữ lại. Mã hộ ổn định phù hợp đơn vị nhận giá trị.
2. **Dùng tuần tương đối:** mọi hộ có cùng độ dài cơ hội quay lại kể từ activation; tuần lịch chỉ phục vụ nhóm cohort. Ví dụ cố ý cho cùng `t0` để kiểm tay, không phải yêu cầu với dữ liệu thật.
3. **Tách chu kỳ mới khỏi sửa bản cũ:** tránh làm đẹp retention bằng thao tác chưa tạo thêm kết quả. Mã sự kiện chống gửi trùng; mã chu kỳ giúp nhận diện công việc mới, hai mã không thay thế nhau.
4. **Tách thời gian hành vi khỏi thời gian nhận dữ liệu:** E101 được đếm theo lúc xảy ra; độ trễ và điều kiện đủ tuổi quyết định khi nào được công bố. Nhánh E301 chứng minh vì sao phải ghi ranh giới nửa mở thay vì viết mơ hồ “trong tuần thứ tư”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng D1 mở ứng dụng làm chỉ số chính cho công việc quyết toán tháng | Nhầm sự chú ý với giá trị lặp lại; dễ ưu tiên nhắc mở ứng dụng thay vì giảm công sức làm báo cáo | Sai: “không mở ngày mai là mất người dùng” → Đúng: đo báo cáo tháng mới hoàn tất đúng cửa sổ công việc; giữ lượt mở làm chỉ số phụ |
| Điền 0% vào W4 của cohort mới chỉ hết W2 | Chưa phân biệt không quay lại với chưa có cơ hội quay lại; cohort mới bị hạ thấp giả tạo | Kiểm tra thời điểm đóng W4; để “chưa đủ thời gian”, không đưa cohort này vào mẫu số W4 gộp |
| Cộng số người W1, W2, W3 thành số người từng quay lại | Một người có thể xuất hiện nhiều kỳ; tổng có thể vượt quy mô cohort | Lấy hợp tập mã đơn vị duy nhất trong toàn khoảng rồi chia mẫu số đủ thời gian quan sát hết khoảng |
| Tính lại sự kiện gửi trùng hoặc sửa báo cáo cũ thành một lần nhận giá trị mới | Chỉ đếm bản ghi mà chưa kiểm tra định danh, mã chu kỳ và trạng thái; sai cả mốc activation lẫn tử số | Khử trùng theo mã sự kiện, xác minh chu kỳ mới và trạng thái hoàn tất, sau đó đếm đơn vị duy nhất |
| Trung bình 70% và 65% thành 67,5% cho hai cohort 80 và 120 đơn vị | Cho cohort trọng số như nhau dù số người khác nhau; không còn là tỷ lệ của toàn bộ người đủ điều kiện | Gộp tử số và mẫu số: `(56 + 78)/(80 + 120) = 67%`; chỉ gộp ô cùng định nghĩa và cùng tuổi |
| Chia nhóm theo “sau này làm được 10 kế hoạch” rồi kết luận làm 10 kế hoạch gây retention cao | Chọn trước nhóm sống sót, đảo lẫn tương quan và nguyên nhân; dễ xây sai tính năng | Dùng thuộc tính trước can thiệp khi so sánh; coi phân khúc sau sử dụng là mô tả, kiểm chứng giả thuyết bằng thiết kế so sánh phù hợp |
| Công bố cohort cũ có “quay lại từ W4 trở đi” tốt hơn cohort mới mà không giới hạn điểm cuối | Cohort cũ có thêm thời gian để quay lại; khác biệt có thể chỉ do thời gian quan sát | Định nghĩa cùng khoảng W4–W8, chờ cả hai đủ thời gian, ghi rõ không đồng nghĩa quay lại đều từng tuần |

## Bài thực hành

Các bài dưới đây độc lập; toàn bộ số liệu đều giả định. Giải từng bài trước khi mở đáp án.

### Bài 1. Chọn phép đo và đọc kết quả theo tháng

Một sản phẩm giúp chủ cửa hàng tổng hợp doanh thu cuối tháng. Giá trị cốt lõi là tạo báo cáo tháng đã kiểm tra xong, không phải mở dashboard mỗi ngày. Dữ liệu giả định:

- Cohort A có 80 cửa hàng hoàn tất báo cáo đầu tiên. Tất cả đã đủ thời gian tới hết kỳ thứ ba sau kỳ đầu.
- Trong ba kỳ tiếp theo, lần lượt có 56, 48 và 44 cửa hàng tạo báo cáo tháng mới hợp lệ.
- Có 62 cửa hàng duy nhất tạo ít nhất một báo cáo trong ba kỳ đó.
- Cohort B có 120 cửa hàng, đã đủ thời gian hết kỳ thứ nhất, có 78 cửa hàng tạo báo cáo kỳ tiếp theo. Chưa cửa hàng nào trong B đủ thời gian hoàn tất kỳ thứ ba.
- Kỳ được xác định theo tháng báo cáo kinh doanh. Một cửa hàng sửa hoặc xuất lại báo cáo của cùng tháng vẫn chỉ được tính một lần; không coi đó là báo cáo tháng mới.

Hãy trả lời:

1. Vì sao retention ngày kế tiếp không nên là chỉ số chính?
2. Cần xác định thêm ranh giới thời gian nào để phép đo theo kỳ không mơ hồ?
3. Tính retention kỳ thứ nhất và kỳ thứ ba của A.
4. Tính tỷ lệ đã quay lại ít nhất một lần trong ba kỳ của A. Chỉ số đó khác retention kỳ thứ ba thế nào?
5. Tính retention kỳ thứ nhất khi gộp A và B. Có được công bố retention kỳ thứ ba là `44/200` không?
6. Có đủ cơ sở kết luận B kém A do trải nghiệm mới hay không?

### Bài 2. Kiểm thử ranh giới và chống đếm trùng

Một công cụ lập lịch có cohort gồm ba tài khoản T1–T3, đều activation lúc `2026-06-01 08:00 UTC`. Sự kiện giá trị là xác nhận lịch cho chu kỳ mới; sửa lịch cũ không hợp lệ. Dùng W1 là `[t0 + 7 ngày, t0 + 14 ngày)`, mỗi ngày đủ 24 giờ. Không có tài khoản nội bộ và không có sự kiện nào khác ngoài các dòng sau:

| Tài khoản | Sự kiện | Thời điểm hành vi theo UTC | Nội dung |
|---|---|---|---|
| T1 | R1 | 2026-06-08 08:00 | Xác nhận lịch chu kỳ mới |
| T2 | R2 | 2026-06-15 08:00 | Xác nhận lịch chu kỳ mới |
| T3 | R3 | 2026-06-09 12:00 | Xác nhận lịch chu kỳ mới; gửi lại cùng mã R3 một lần |
| T3 | R4 | 2026-06-10 09:00 | Chỉnh sửa lịch của chu kỳ activation |

Chốt ngày `2026-06-17 08:00 UTC`, đã đối soát đủ dữ liệu W1. Một cohort khác chỉ có tài khoản T4 activation lúc `2026-06-10 08:00 UTC`, nên W1 của T4 kết thúc ngày 24/06 lúc 08:00 UTC.

**Đầu ra:** ghi đầu/cuối W1 của T1–T3, đánh dấu từng dòng được tính hay loại cùng lý do, tính tỷ lệ W1 của cohort ba tài khoản và nêu cách hiển thị W1 của cohort T4. Không gộp hai cohort khi một cohort chưa hoàn tất cửa sổ.

### Bài 3. Nhu cầu không thường xuyên và mẫu số có điều kiện

Một sản phẩm đặt chuyến đi có 200 khách đã đặt chuyến đầu tiên thành công, tất cả được quan sát đủ sáu tháng tiếp theo. Trong khoảng đó có 50 khách đặt thành công ít nhất một chuyến mới. Khảo sát độc lập với việc mở ứng dụng được gửi tới toàn bộ 200 khách; 120 người trả lời, trong đó 40 người xác nhận có một cơ hội đi mới đủ điều kiện và 30 trong 40 người đó đã chọn sản phẩm. Mỗi người trong nhóm 40 chỉ có một cơ hội. Chưa biết nhu cầu của 80 người không trả lời.

**Đầu ra:** tính tỷ lệ từng quay lại trong sáu tháng trên toàn cohort và tỷ lệ chọn lại trong các cơ hội đã biết; đặt tên và mẫu số cho cả hai. Viết một kết luận được phép và hai kết luận không được phép, trong đó có giới hạn của nhóm không trả lời. Đề xuất một phép đo bổ sung để không nhầm hoàn thành chuyến đi tốt với phải mở ứng dụng mỗi tuần.

### Bài 4. Tổng hợp hợp đồng đo và quyết định thử nghiệm

Sản phẩm lập hóa đơn phục vụ doanh nghiệp theo tháng. Có 100 tài khoản đã gửi lô hóa đơn hợp lệ đầu tiên cho tháng 04/2026 trước ngày 06/05/2026. Ngày 06/05, nhóm phân ngẫu nhiên theo tài khoản, 50 đối chứng và 50 thử mẫu nhập liệu tái sử dụng. Mọi thành viên trong cùng tài khoản nhận cùng trải nghiệm. Đây là thử nghiệm giữ lại **tài khoản đã activation**, không đo tác động lên activation của khách hàng mới.

- Kỳ đầu là tháng kinh doanh 04/2026; M1 là tháng 05 và M2 là tháng 06, không phải các khoảng 30 ngày từ lúc phân nhóm.
- Lô của tháng 06 được tính cho M2 nếu gửi hợp lệ trong `[2026-06-01 00:00, 2026-07-06 00:00)` theo múi giờ Asia/Ho_Chi_Minh. Sửa hoặc gửi lại lô tháng 04, tháng 05 không phải sự kiện M2.
- Chốt báo cáo lúc 00:00 ngày 08/07 theo cùng múi giờ, đã đối soát đủ dữ liệu cửa sổ M2 của tất cả 100 tài khoản.
- Đối chứng có 28/50 tài khoản gửi lô hợp lệ cho tháng 06, nhóm thử có 31/50. Một tài khoản có thể có lô bị từ chối rồi sửa thành công, nên vẫn có thể xuất hiện trong cả chỉ số chính và chỉ số lỗi.
- Tài khoản có ít nhất một lô tháng 06 bị từ chối trong cửa sổ: đối chứng 2/50, nhóm thử 6/50. Chỉ số bảo vệ đã chốt trước: tỷ lệ này của nhóm thử không được cao hơn đối chứng quá 2 điểm phần trăm.

**Đầu ra:** viết hợp đồng tối thiểu chín trường: đơn vị, tập đủ điều kiện, mốc/kỳ gốc, sự kiện, điều kiện loại, cửa sổ và múi giờ, tử số/mẫu số, chính sách đủ tuổi và thời điểm chốt. Thêm hai tiêu chí Given–When–Then cho gửi lại kỳ cũ và cohort chưa đủ tuổi. Tính hai tỷ lệ M2, chênh lệch điểm phần trăm, kiểm tra chỉ số bảo vệ và viết quyết định triển khai kèm giới hạn bằng chứng.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

1. Công việc chính phát sinh theo tháng; người dùng hoàn thành tốt không nhất thiết cần quay lại ngày mai. Đo hằng ngày có thể hữu ích để chẩn đoán nhưng không đại diện cho vòng lặp giá trị chính.
2. Cần chốt tháng báo cáo theo múi giờ nào, báo cáo kỳ nào phải được hoàn tất trong khoảng nào, thời gian gia hạn nếu có và thời điểm khóa số liệu. Không trộn tháng kinh doanh với các khoảng 30 ngày kể từ đăng ký. Đề bài cho sẵn kết quả đủ điều kiện để tính, nhưng triển khai thực tế vẫn cần hợp đồng này.
3. A kỳ thứ nhất: `56/80 = 70%`. A kỳ thứ ba: `44/80 = 55%`. Cả hai dùng mẫu số 80 vì toàn bộ cohort A đã quan sát đủ hai cửa sổ; tử số là số cửa hàng duy nhất có báo cáo tháng mới ở từng kỳ.
4. Quay lại ít nhất một lần: `62/80 = 77,5%`. Chỉ số này rộng hơn; có thể tính cả cửa hàng quay lại ở kỳ một rồi không xuất hiện ở kỳ ba. Không lấy `(56 + 48 + 44)/80`, vì một cửa hàng có thể xuất hiện ở nhiều kỳ.
5. Gộp kỳ thứ nhất: `(56 + 78)/(80 + 120) = 134/200 = 67%`. Không được tính kỳ thứ ba là `44/200 = 22%`. B chưa đủ thời gian; kỳ thứ ba chỉ có A đủ điều kiện, tương ứng `44/80 = 55%`.
6. B kỳ thứ nhất là `78/120 = 65%`, thấp hơn A 5 điểm phần trăm trong dữ liệu hiện tại. Chưa đủ cơ sở quy nguyên nhân cho trải nghiệm mới; cần xem cách phân nhóm, cơ cấu khách hàng, mùa vụ, chất lượng dữ liệu và độ bất định. Chưa có dữ liệu kỳ thứ ba của B để kết luận dài hạn.

**Bài 2.** W1 của T1–T3 mở ngày 08/06 lúc 08:00 và đóng ngày 15/06 lúc 08:00 UTC.

| Dòng | Xử lý | Lý do |
|---|---|---|
| R1 | Tính T1 | Đúng đầu cửa sổ, đầu được bao gồm |
| R2 | Không tính T2 ở W1 | Đúng cuối cửa sổ nên thuộc W2 |
| R3 cùng bản gửi lại | Tính T3 một lần | Một hành vi mới hợp lệ, không phải hai người hoặc hai chu kỳ |
| R4 | Loại | Chỉ chỉnh sửa chu kỳ cũ, không tạo giá trị cho chu kỳ mới |

Tỷ lệ W1 là `2/3 ≈ 66,7%`. Cohort T4 hiển thị “chưa đủ thời gian quan sát”, không phải 0%; tại thời điểm chốt, cửa sổ của T4 mới bắt đầu và chưa hoàn tất. Giữ riêng cohort này theo chính sách công bố đã chọn.

**Bài 3.** Tỷ lệ từng quay lại trong sáu tháng là `50/200 = 25%`; mẫu số là toàn bộ cohort đã đủ thời gian, không phải chỉ người trả lời khảo sát. Tỷ lệ chọn lại khi có cơ hội đã biết trong nhóm phản hồi là `30/40 = 75%`; mẫu số là 40 cơ hội đủ điều kiện đã xác nhận, không phải 120 người trả lời hay 200 người ban đầu.

- Được phép: “Trong các cơ hội đã xác nhận từ người trả lời, 75% chọn lại sản phẩm; trên toàn cohort, 25% từng đặt chuyến mới trong sáu tháng”. Hai chỉ số trả lời hai câu hỏi khác nhau.
- Không được phép: “75% mọi khách hàng sẽ chọn lại khi có nhu cầu”. Chưa biết nhu cầu và lựa chọn của nhóm không trả lời; khảo sát có thể lệch về người hài lòng hoặc đang còn dùng.
- Không được phép: “150 khách còn lại đều rời bỏ vì không hài lòng”. Họ có thể chưa phát sinh chuyến đi mới; dữ liệu chưa phân biệt các lý do đó.
- Phép đo bổ sung: tỷ lệ chuyến đầu hoàn thành thành công không gặp sự cố, với mẫu số là các chuyến đầu đã đủ thời gian kết thúc và có dữ liệu kết quả. Nó đánh giá giá trị của lần sử dụng hiện tại, không ép nhu cầu đi du lịch thành thói quen hằng tuần.

**Bài 4.** Một hợp đồng đáp ứng yêu cầu:

| Trường | Định nghĩa đề xuất |
|---|---|
| Đơn vị | `account_id`; ghép tất cả thành viên về cùng tài khoản, cũng là đơn vị phân ngẫu nhiên |
| Tập đủ điều kiện | 100 tài khoản có lô tháng 04 hợp lệ trước 06/05; giữ toàn bộ 50 tài khoản mỗi nhánh trong phân tích |
| Mốc/kỳ gốc | Kỳ tháng 04 là kỳ activation; phân nhóm 06/05; M1 là tháng 05, M2 là tháng 06 |
| Sự kiện | Tài khoản gửi được ít nhất một lô hóa đơn hợp lệ thuộc kỳ tháng 06 trong cửa sổ M2 |
| Điều kiện loại | Không dùng sửa/gửi lại lô tháng 04, 05 làm sự kiện M2; khử bản ghi trùng; không loại tài khoản ngừng dùng khỏi mẫu số |
| Cửa sổ và múi giờ | Từ 01/06 00:00 đến trước 06/07 00:00, Asia/Ho_Chi_Minh; xác định kỳ theo tháng kinh doanh, không theo 30 ngày trôi qua |
| Tử số/mẫu số | Tài khoản duy nhất có sự kiện M2 hợp lệ / 50 tài khoản được phân vào từng nhánh; nhiều lô hợp lệ vẫn tính một tài khoản |
| Chính sách đủ tuổi | Chỉ công bố M2 khi toàn bộ tập đã qua cuối cửa sổ và dữ liệu được đối soát; chưa đủ thì để trống có nhãn, không điền 0% |
| Thời điểm chốt | 08/07/2026 00:00 Asia/Ho_Chi_Minh; ghi phiên bản định nghĩa và thời điểm dữ liệu được xác nhận đầy đủ |

Tiêu chí nghiệm thu: **Given** tài khoản chỉ gửi lại lô tháng 04 trong tháng 06; **When** tính M2; **Then** không đưa vào tử số vì kỳ của lô không phải tháng 06. **Given** thời điểm báo cáo chưa đến cuối cửa sổ M2 hoặc dữ liệu chưa đầy đủ; **When** mở dashboard; **Then** ghi “chưa đủ dữ liệu”, không đánh giá thử nghiệm bằng ô tạm như kết quả cuối.

Đối chứng M2 `28/50 = 56%`, nhóm thử `31/50 = 62%`, chênh lệch quan sát **+6 điểm phần trăm**. Chỉ số lỗi lần lượt `2/50 = 4%` và `6/50 = 12%`, chênh **+8 điểm phần trăm**, vượt ngưỡng bảo vệ +2. Vì vậy chưa triển khai rộng: điều tra nguyên nhân lỗi tăng ở nhóm thử, khắc phục rồi kiểm chứng lại theo kế hoạch. Không bỏ những tài khoản lỗi khỏi mẫu số để làm đẹp retention. Phân ngẫu nhiên hỗ trợ suy luận tác động nhưng mẫu nhỏ vẫn có độ bất định; chưa có phân tích bất định nên không kết luận mức tăng retention đã được xác nhận. Kết quả này cũng không chứng minh mẫu mới cải thiện activation của khách mới vì thử nghiệm chỉ gồm tài khoản đã activation.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao retention sau activation có thể tăng trong khi trải nghiệm tổng thể từ đăng ký trở nên tệ hơn?
2. Một cohort có W4 cao hơn W3 có nhất thiết là lỗi tính toán không? Vì sao?
3. Trung vị khoảng cách bảy ngày giữa các lần dùng của nhóm đã quay lại có chứng minh toàn bộ người mới có nhu cầu hằng tuần không?
4. Điều gì xảy ra nếu tính cửa sổ bằng thời điểm máy chủ nhận sự kiện thay vì thời điểm hành vi?
5. Cohort được nhóm theo tuần lịch có bắt buộc phải đo quay lại bằng tuần lịch không? Cần công bố điều gì khi dùng tuần tương đối?
6. Vì sao một tài khoản doanh nghiệp còn trả phí hoặc một tác vụ nền vẫn chạy chưa đủ chứng minh retention hành vi của người dùng?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Biểu đồ sau activation chỉ gồm người đã nhận giá trị đầu tiên. Nếu trải nghiệm mới làm nhiều người không activation, nhóm nhỏ còn lại có thể giữ chân tốt hơn trong khi hiệu quả trên toàn bộ người đăng ký giảm; cần báo cáo thêm tỷ lệ activation và chỉ số trên tập đầu vào phù hợp.
2. Không nhất thiết. Retention đúng kỳ xét từng tập người có hành vi trong cửa sổ đó; một số người vắng ở W3 rồi trở lại W4. Chỉ số này không bắt buộc người được tính ở W4 phải có mặt ở mọi kỳ trước.
3. Không. Người chưa từng quay lại không tạo khoảng cách hoàn chỉnh; người dùng nhiều còn đóng góp nhiều khoảng cách. Cần xem cả nhóm im lặng, phân bố theo người/phân khúc và nghiên cứu công việc để kiểm tra giả thuyết nhịp tuần.
4. Một sự kiện đến muộn có thể bị đẩy sang sai kỳ, làm giảm giả W4 và tăng giả kỳ sau. Dùng thời điểm hành vi đã chuẩn hóa cho cửa sổ; dùng thời điểm nhận và đối soát để quản lý độ đầy đủ, công bố và sửa đổi số liệu.
5. Không. Cohort xác định nhóm có mốc bắt đầu trong cùng tuần, còn cửa sổ có thể tính riêng từ `t0` mỗi người. Cần ghi mốc `t0`, độ dài ngày/tuần, múi giờ, ranh giới đầu tính/cuối không tính và chính sách đủ tuổi; không gọi hai cách là cùng phép đo.
6. Trả phí đo quan hệ thương mại, còn tác vụ nền đo trạng thái dịch vụ; cả hai có thể tiếp diễn khi người dùng không thao tác. Cần chỉ số hành vi đúng cấp người dùng/tài khoản và chỉ số giá trị nền có tên riêng, không gán tác vụ tự động thành một lần người dùng quay lại.

</details>

## Checklist nghiệm thu

- [ ] Nêu công việc tạo giá trị và bằng chứng chọn nhịp đo; phân biệt nhịp giả định với nhịp đã kiểm chứng.
- [ ] Chốt đơn vị người dùng/hộ/tài khoản, quy tắc ghép định danh và tập bị loại trước khi xem kết quả.
- [ ] Ghi mốc bắt đầu và kiểm tra lịch sử đủ để không nhầm lần đầu được nhìn thấy với lần đầu thực sự.
- [ ] Định nghĩa sự kiện hợp lệ, trạng thái hoàn tất và chu kỳ mới; sửa kết quả cũ không được tính nhầm.
- [ ] Khử sự kiện gửi lại, rồi kiểm tra mỗi đơn vị chỉ đóng góp một vào tử số mỗi cửa sổ.
- [ ] Ghi loại retention, múi giờ, đầu/cuối cửa sổ; kiểm thử cả sự kiện đúng đầu và đúng cuối.
- [ ] Áp dụng nhất quán chính sách cohort đủ tuổi; mẫu số rỗng hoặc chưa đủ thời gian không hiển thị 0%.
- [ ] Hiển thị tử số/mẫu số mỗi ô; gộp bằng tổng số đếm đủ điều kiện, không trung bình tỷ lệ tùy tiện.
- [ ] Ghi thời điểm chốt, mức độ đầy đủ, chính sách sự kiện đến muộn và lịch sử sửa định nghĩa.
- [ ] So sánh cùng tuổi và điều kiện; ghi giới hạn mẫu, phân khúc và độ bất định trước khi quy nguyên nhân.
- [ ] Chỉ giữ thuộc tính phân tích cần thiết; không đưa nội dung riêng tư của thực đơn hoặc hóa đơn vào dashboard.
- [ ] Gắn phát hiện với giả thuyết, chỉ số chính và chỉ số bảo vệ; không triển khai rộng chỉ từ mức tăng lượt mở.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới cổng tài liệu chính thức; tìm theo tên chủ đề đi kèm để đối chiếu định nghĩa trong công cụ đang dùng, không mặc định các công cụ triển khai giống nhau.

1. [Amplitude Documentation](https://amplitude.com/docs) — Tra nhóm tài liệu **Retention Analysis** để đối chiếu sự kiện bắt đầu/quay lại, khoảng đo và cách diễn giải retention.
2. [Mixpanel Documentation](https://docs.mixpanel.com/) — Tra **Retention** để kiểm tra cách công cụ định nghĩa kiểu quay lại, khoảng thời gian và tập người được đưa vào phép tính.
3. [PostHog Documentation](https://posthog.com/docs) — Tra **Retention** trong Product analytics để đối chiếu cấu hình sự kiện mục tiêu và kỳ quan sát trước khi dùng biểu đồ cho quyết định sản phẩm.
