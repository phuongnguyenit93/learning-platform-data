# Xác định chu kỳ giá trị tự nhiên và định nghĩa giữ chân phù hợp

> **Trọng tâm bài học:** Xác định khi nào người dùng có lý do nhận lại giá trị, rồi chuyển nhịp đó thành một định nghĩa giữ chân có thể tính và kiểm tra. **Nguyên tắc cốt lõi:** Chỉ so sánh các cohort có cùng đơn vị, hành vi giá trị, cửa sổ và độ chín dữ liệu; không lấy tần suất mở ứng dụng thay cho sự lặp lại của kết quả có ích.

## Mục tiêu học tập

- Phân biệt chu kỳ nhu cầu, tương tác, nhận giá trị và thanh toán trong một sản phẩm.
- Đề xuất chu kỳ giá trị dựa trên lần làm việc thực tế và phân phối khoảng cách giữa các sự kiện.
- Viết thẻ định nghĩa giữ chân có đơn vị, mốc bắt đầu, hành vi hợp lệ, cửa sổ và mẫu số rõ ràng.
- Tính và diễn giải riêng giữ chân từng cửa sổ, giữ chân liên tiếp và có quay lại trong phạm vi quan sát.
- Xử lý cửa sổ chưa chín, sự kiện trùng, nhu cầu không đều và thay đổi định nghĩa trước khi dùng số liệu để ưu tiên.

Một ứng dụng được mở mỗi ngày chưa chắc tạo ra giá trị mỗi ngày. Người dùng có thể mở để kiểm tra một giao dịch chưa hoàn tất, tìm một nút khó thấy hoặc xử lý lỗi. Ngược lại, một công cụ được dùng mỗi tháng vẫn có thể được giữ lại rất tốt nếu công việc của khách hàng chỉ phát sinh vào cuối tháng.

Trong quản lý sản phẩm, giữ chân cần trả lời câu hỏi: **khi nhu cầu phù hợp xuất hiện trở lại, người dùng có tiếp tục nhận được giá trị từ sản phẩm không?** Muốn trả lời bằng dữ liệu, nhóm phải chuyển câu hỏi đó thành một định nghĩa có thể đo: ai được theo dõi, hành vi nào biểu thị giá trị, bắt đầu tính từ đâu và quay lại trong khoảng thời gian nào.

Bài học này hướng dẫn cách xác định nhịp sử dụng hợp lý, viết định nghĩa giữ chân và đọc kết quả mà không nhầm tần suất truy cập với sự phù hợp của sản phẩm. Các tên sản phẩm và số liệu trong bài đều là tình huống giả định để học tập.

## 1. Bắt đầu từ công việc lặp lại của người dùng

### Giá trị nào khiến họ có lý do quay lại?

Chu kỳ giá trị tự nhiên là khoảng thời gian hoặc nhịp bối cảnh mà một nhóm người dùng thường có cơ hội nhận lại giá trị cốt lõi từ sản phẩm. Nhịp này bắt nguồn từ công việc, tình huống và ràng buộc của họ, không phải từ lịch gửi thông báo của nhóm tăng trưởng.

Để xác định chu kỳ, viết một câu theo cấu trúc:

> Khi **[tình huống hoặc nhu cầu]** xuất hiện, **[nhóm người dùng]** dùng sản phẩm để **[hoàn thành công việc]**, qua đó nhận **[kết quả có ý nghĩa]**.

Ví dụ với sản phẩm quản lý chi phí cho hộ kinh doanh:

> Khi chuẩn bị tổng kết chi phí cuối tháng, chủ hộ dùng sản phẩm để đối chiếu chứng từ và hoàn tất báo cáo, qua đó có số liệu nhất quán để theo dõi hoạt động kinh doanh.

Người dùng có thể chụp hóa đơn hằng ngày, nhưng công việc chính của nhóm khách hàng này được kiểm chứng ở lần tổng kết cuối tháng. Đếm số ngày mở ứng dụng sẽ trả lời một câu hỏi khác với việc họ có tiếp tục hoàn tất báo cáo tháng sau hay không.

### Phân biệt bốn nhịp dễ bị trộn lẫn

| Nhịp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Nhu cầu | Công việc cần giải quyết xuất hiện khi nào? | Cuối mỗi tháng cần tổng kết chi phí |
| Tương tác | Người dùng chạm vào sản phẩm khi nào? | Chụp hóa đơn vài lần một tuần |
| Nhận giá trị | Khi nào kết quả có ý nghĩa được tạo ra? | Đối chiếu xong và nhận báo cáo dùng được |
| Thanh toán | Khi nào khách hàng trả tiền? | Gia hạn gói mỗi năm |

Bốn nhịp có thể khác nhau. Gia hạn năm không chứng minh rằng sản phẩm được dùng tốt trong từng tháng. Tương tự, không đăng nhập trong hai tuần chưa đủ để kết luận một khách hàng có nhịp công việc hằng tháng đã rời bỏ.

Hãy xác định rõ đang đo **giữ chân theo hành vi**, **giữ chân khách hàng trả tiền** hay **giữ chân doanh thu**. Chúng bổ sung cho nhau nhưng không thay thế nhau. Một khách hàng có thể còn hợp đồng mà đã ngừng nhận giá trị; một người dùng miễn phí có thể liên tục hoàn thành công việc mà chưa phát sinh doanh thu.

### Không ép mọi sản phẩm vào nhịp hằng ngày

| Loại công việc | Nhịp có thể phù hợp | Cách đặt câu hỏi giữ chân |
|---|---|---|
| Theo dõi và xử lý công việc cá nhân | Hằng ngày hoặc vài lần mỗi tuần | Tuần sau người dùng còn hoàn thành công việc quan trọng không? |
| Lập kế hoạch cho nhóm làm việc | Theo tuần hoặc theo chu kỳ dự án | Nhóm còn dùng sản phẩm trong vòng lập kế hoạch tiếp theo không? |
| Tổng kết chi phí | Theo tháng | Khách hàng còn hoàn tất báo cáo ở tháng kế tiếp không? |
| Đặt dịch vụ cho một chuyến đi | Theo lần phát sinh chuyến đi | Khi có chuyến đi tiếp theo, khách hàng có chọn lại sản phẩm không? |
| Thực hiện một công việc theo mùa | Theo mùa hoặc theo năm | Đến mùa có nhu cầu tiếp theo, khách hàng có quay lại không? |

Đây là các giả thuyết ban đầu, không phải chuẩn áp dụng sẵn cho mọi thị trường. Một người đi công tác thường xuyên và một người du lịch một lần mỗi năm có thể cần hai định nghĩa giữ chân khác nhau dù dùng cùng một sản phẩm.

## 2. Tìm chu kỳ bằng bằng chứng định tính và định lượng

### Phỏng vấn về lần làm việc thật

Đừng chỉ hỏi “Anh/chị có dùng mỗi tuần không?”. Câu trả lời dễ phản ánh mong muốn hơn là hành vi. Hãy dựng lại những lần công việc thực sự xuất hiện:

- Lần gần nhất anh/chị cần làm việc này là khi nào? Điều gì khởi phát nhu cầu?
- Lần trước đó cách bao lâu? Có lý do gì khiến hai lần cách xa hoặc gần nhau hơn?
- Trong khoảng giữa hai lần, công việc không phát sinh hay anh/chị làm bằng cách khác?
- Đến thời điểm nào thì anh/chị xem công việc là hoàn tất? Kết quả được dùng ở đâu?
- Khi không quay lại sản phẩm, anh/chị đã hết nhu cầu, đổi cách làm hay gặp trở ngại?

Nếu nhóm chỉ phỏng vấn những người đang dùng thường xuyên, chu kỳ tìm được có thể thiên về nhóm thành công nhất. Nên tìm cả người quay lại đều, quay lại ngắt quãng và đã ngừng dùng. Với sản phẩm dành cho tổ chức, hỏi thêm ai thực hiện công việc và ai sử dụng kết quả, vì hai vai trò có thể khác nhau.

### Quan sát khoảng cách giữa các lần nhận giá trị

Sau khi có sự kiện đại diện cho giá trị, đo khoảng cách giữa các lần sự kiện đó xảy ra trên cùng một đơn vị người dùng. Ví dụ:

```text
Khoảng cách lần 1 → lần 2 = thời điểm nhận giá trị lần 2 − thời điểm lần 1
Khoảng cách lần 2 → lần 3 = thời điểm nhận giá trị lần 3 − thời điểm lần 2
```

Đừng dùng khoảng cách giữa hai lần mở màn hình để suy ra chu kỳ hoàn thành công việc nếu hai sự kiện phục vụ hai mục tiêu khác nhau.

Khi xem phân phối khoảng cách, cần lưu ý:

1. **Tách giai đoạn làm quen khỏi sử dụng ổn định.** Sau lần đầu, người dùng có thể thử liên tiếp nhiều tính năng. Nhịp thử nghiệm ban đầu chưa chắc là nhịp sử dụng lâu dài.
2. **Xem phân phối thay vì chỉ lấy trung bình.** Một nhóm quay lại hằng tuần và một nhóm quay lại hằng tháng không nhất thiết tạo thành một nhóm “hai tuần một lần”.
3. **Ghi rõ đơn vị tính.** Nếu gom mọi khoảng cách thành một tập, người dùng hoạt động nhiều sẽ đóng góp nhiều quan sát hơn. Có thể xem thêm nhịp điển hình của từng người hoặc từng tài khoản để nhận ra sự khác biệt.
4. **Không bỏ quên người chưa quay lại.** Họ chưa có khoảng cách hoàn chỉnh, nên không xuất hiện trong thống kê “thời gian giữa hai lần”. Phải đọc thống kê đó cùng tỷ lệ chưa có lần thứ hai và độ dài thời gian theo dõi.
5. **Kiểm tra các mốc lịch và mùa vụ.** Công việc “ngày cuối tháng” không giống chu kỳ cố định 30 ngày. Các tháng có độ dài khác nhau, và người dùng có thể hoàn tất sớm hoặc muộn quanh một mốc lịch.

Ví dụ, trong một nhóm có 100 tài khoản, chỉ 20 tài khoản quay lại và đa số quay lại sau khoảng bảy ngày. Kết luận hợp lý là “trong 20 tài khoản đã quay lại, nhịp quan sát thường gần một tuần”. Không được suy ra toàn bộ 100 tài khoản có chu kỳ hằng tuần hoặc đã giữ chân tốt.

### Kết hợp các dấu hiệu thành giả thuyết có thể kiểm chứng

Một giả thuyết chu kỳ tốt có cả lời giải thích và bằng chứng:

> Với chủ hộ kinh doanh hoạt động quanh năm, nhu cầu tổng kết chi phí thường theo tháng lịch. Phỏng vấn cho thấy họ dùng báo cáo cho kỳ tổng kết; dữ liệu các lần hoàn tất báo cáo cũng tập trung quanh thời điểm kết thúc tháng. Vì vậy, nhóm thử định nghĩa giữ chân theo tháng và theo dõi thêm độ trễ hoàn tất báo cáo.

Nếu lời kể và dữ liệu không khớp, đừng chọn ngay dấu hiệu thuận tiện hơn. Kiểm tra xem sự kiện đã đúng chưa, có nhiều phân khúc bị gộp không, dữ liệu theo dõi có đủ dài không và một người có đang dùng nhiều tài khoản không. Khi bằng chứng chưa đủ, ghi rõ định nghĩa đang là giả thuyết tạm thời cùng điều kiện xem xét lại.

### Sơ đồ từ công việc đến quyết định đo lường

```mermaid
flowchart TD
    A["Chọn phân khúc và công việc lặp lại"] --> B["Dựng lại các lần nhu cầu xuất hiện"]
    B --> C["Chọn đơn vị và sự kiện nhận giá trị"]
    C --> D["Xem phân phối khoảng cách và người chưa quay lại"]
    D --> E{"Bằng chứng cùng chỉ một nhịp?"}
    E -->|Chưa| F["Tách phân khúc hoặc sửa sự kiện"]
    F --> B
    E -->|Có| G["Chốt cohort, cửa sổ và dạng giữ chân"]
    G --> H{"Cửa sổ đã hết và dữ liệu đã đủ?"}
    H -->|Chưa| I["Gắn nhãn chưa chốt và chờ kiểm tra"]
    I --> H
    H -->|Đã đủ| J["Tính tỷ lệ và chọn giả thuyết cần kiểm chứng"]
```

Nhánh quay lại ở sơ đồ là công việc nghiên cứu hoặc kiểm tra dữ liệu, không phải thao tác tùy chỉnh định nghĩa cho đến khi có một tỷ lệ đẹp. Cần chốt và ghi phiên bản định nghĩa trước khi đánh giá thay đổi sản phẩm.

## 3. Chọn hành vi giá trị và đơn vị được giữ chân

### Hành vi phải gần với kết quả mà sản phẩm hứa hẹn

Một sự kiện giữ chân nên có quan hệ rõ với giá trị cốt lõi và có thể ghi nhận nhất quán. Có thể đặt các sự kiện trên một thang từ yếu đến gần kết quả hơn:

```text
Mở ứng dụng
    → bắt đầu nhập chứng từ
    → lưu chứng từ hợp lệ
    → đối chiếu và hoàn tất báo cáo dùng được
```

Sự kiện cuối gần giá trị chính trong ví dụ quản lý chi phí hơn. Tuy vậy, nó vẫn là một tín hiệu đại diện, không tự chứng minh người dùng hài lòng hay đã ra quyết định kinh doanh tốt. Nhóm cần kết hợp phản hồi, lỗi tác vụ và chất lượng đầu ra để hiểu giá trị thực.

Đặt quá sớm trong hành trình dễ đếm cả người chưa thành công. Đặt quá muộn hoặc quá hiếm có thể làm tín hiệu thay đổi rất chậm. Khi đó, chọn một chỉ số giữ chân chính sát với kết quả, đồng thời dùng chỉ số trung gian để chẩn đoán. Không đổi tên mọi lần tương tác thành “nhận giá trị” chỉ để có đủ dữ liệu.

Một hợp đồng sự kiện có thể quy định:

| Thành phần | Quy định trong ví dụ |
|---|---|
| Tên sự kiện | `monthly_report_completed` |
| Khi ghi nhận | Báo cáo đã qua bước đối chiếu bắt buộc và hệ thống tạo đầu ra thành công |
| Đơn vị | Một tài khoản hộ kinh doanh |
| Điều kiện hợp lệ | Có dữ liệu nghiệp vụ thật; không phải tài khoản nội bộ, bản demo hoặc báo cáo thử |
| Chống đếm trùng | Một báo cáo có mã định danh; lần gửi lại do lỗi mạng không tạo thêm lượt hoàn tất |
| Thuộc tính cần thiết | Mã tài khoản, mã báo cáo, kỳ dữ liệu của báo cáo, thời điểm hoàn tất, phiên bản định nghĩa sự kiện |

Kỳ dữ liệu và thời điểm thao tác là hai thuộc tính khác nhau. Một báo cáo cho tháng Sáu được hoàn tất vào đầu tháng Bảy có thể được xếp theo kỳ báo cáo hoặc theo thời điểm hoàn tất, tùy câu hỏi đo lường. Phải chọn trước một quy tắc, không trộn hai cách xếp trong cùng bảng giữ chân.

### Chọn người dùng, tài khoản hay tổ chức

Đơn vị theo dõi phải phù hợp với đơn vị nhận giá trị:

- Sản phẩm cá nhân thường cần theo dõi một người dùng đã được nhận diện nhất quán qua thiết bị.
- Sản phẩm cộng tác có thể cần theo dõi không gian làm việc hoặc tổ chức. Một thành viên nghỉ việc và được thay bằng người khác không nhất thiết nghĩa là khách hàng đã rời bỏ.
- Sản phẩm có nhiều vai trò nên tách giữ chân theo vai trò nếu hành vi giá trị khác nhau. Người nhập dữ liệu không có cùng nhịp sử dụng với người chỉ duyệt báo cáo.

Giữ chân cấp tài khoản cũng có thể che khuất vấn đề: cả tổ chức được tính là còn dùng chỉ nhờ một thành viên. Vì thế, có thể bổ sung mức độ phủ trong tổ chức, như số vai trò còn hoạt động hoặc tỷ lệ thành viên mục tiêu hoàn thành công việc. Đừng trộn số người ở tử số với số tổ chức ở mẫu số.

### Phân biệt bắt đầu dùng với đã nhận giá trị lần đầu

Hai nhóm theo dõi sau trả lời hai câu hỏi khác nhau:

- **Nhóm bắt đầu từ đăng ký:** trong những người mới đăng ký, bao nhiêu người đạt giá trị ở các kỳ sau? Kết quả phản ánh cả việc đưa người mới đến giá trị lần đầu và việc duy trì giá trị.
- **Nhóm bắt đầu từ lần nhận giá trị đầu tiên:** trong những người đã đạt giá trị một lần, bao nhiêu người lặp lại? Kết quả tập trung vào khả năng tiếp tục dùng sau lần thành công đầu tiên.

Nếu chỉ công bố nhóm thứ hai, nhóm sản phẩm có thể bỏ sót nhiều người đăng ký nhưng không bao giờ hoàn tất tác vụ đầu tiên. Nên đặt giữ chân sau kích hoạt cạnh tỷ lệ đạt giá trị lần đầu. Khi thay đổi mốc bắt đầu, cần ghi rõ để tránh so sánh hai số không cùng ý nghĩa.

## 4. Biến chu kỳ thành một định nghĩa đo lường cụ thể

### Xác định nhóm theo dõi và cửa sổ quay lại

Một cohort là một nhóm đơn vị có chung một mốc bắt đầu trong cùng khoảng thời gian, chẳng hạn các tài khoản lần đầu hoàn tất báo cáo trong tháng Năm. Với một cohort cố định:

```text
N = số đơn vị hợp lệ trong cohort tại mốc bắt đầu
R(k) = số đơn vị thuộc cohort có hành vi giá trị trong cửa sổ k

Giữ chân ở cửa sổ k = R(k) / N
```

Mẫu số này giữ cố định theo quy tắc lập cohort. Người không quay lại không bị xóa khỏi mẫu số. Nếu mỗi kỳ chỉ chia cho những người còn đang hoạt động, phép tính đã chuyển thành một câu hỏi khác và có thể che mất sự suy giảm.

Cần chỉ rõ “cửa sổ k” được tính thế nào:

| Cách chia thời gian | Hữu ích khi | Điều phải làm rõ |
|---|---|---|
| Theo khoảng thời gian kể từ mốc bắt đầu | Muốn so sánh tuổi sử dụng, không phụ thuộc ngày trong tuần | Biên cửa sổ và thời điểm gốc của từng đơn vị |
| Theo lịch | Công việc gắn với tuần, tháng hoặc kỳ kinh doanh | Múi giờ, ngày bắt đầu tuần và cách xử lý kỳ đầu chưa trọn vẹn |
| Theo cơ hội phát sinh nhu cầu | Công việc không đều và có tín hiệu nhu cầu đáng tin cậy | Cách nhận biết cơ hội, thời hạn hoàn tất và trường hợp không quan sát được nhu cầu |

Nếu chọn cửa sổ bảy ngày kể từ sự kiện đầu, có thể định nghĩa cửa sổ tiếp theo là từ thời điểm đủ bảy ngày đến trước thời điểm đủ mười bốn ngày. Ký hiệu `[7 ngày, 14 ngày)` cho biết có tính biên đầu, không tính biên cuối; một sự kiện ở đúng biên không bị đếm hai lần. Nếu dùng tuần lịch, phải ghi rõ bắt đầu vào ngày nào. Hai cách chia này không được mặc định là tương đương.

### Chọn dạng giữ chân đúng câu hỏi

**Giữ chân trong từng cửa sổ:** tính những người có hành vi trong cửa sổ đang xét, không yêu cầu đã hoạt động ở cửa sổ trước. Hữu ích để nhìn nhịp quay lại ở từng tuổi sử dụng. Một người bỏ lỡ tháng thứ nhất nhưng quay lại tháng thứ hai vẫn được tính ở tháng thứ hai.

**Giữ chân liên tiếp:** yêu cầu có hành vi ở mọi cửa sổ đã quy định từ sau mốc bắt đầu đến kỳ đang xét. Dạng này trả lời câu hỏi về tính liên tục, nhưng sẽ rất khắt khe với công việc phát sinh không đều. Khi một người bỏ lỡ một cửa sổ, họ không thể quay lại chuỗi liên tiếp tính từ mốc cũ, dù vẫn có thể quay lại sử dụng sản phẩm.

**Có quay lại từ một mốc trở đi:** đếm người có ít nhất một lần quay lại từ mốc đó đến hết phạm vi quan sát đã công bố. Dạng này cho biết người dùng còn có lần quay lại về sau, không chứng minh họ quay lại đúng nhịp. Kết quả phụ thuộc vào thời gian được quan sát, nên phải ghi cả mốc bắt đầu lẫn mốc kết thúc.

Không đặt ba số này cạnh nhau với cùng nhãn “retention” rồi kết luận đội nào tốt hơn. Chúng là ba phép đo khác nhau. Ngay cả các công cụ phân tích cũng có thể dùng tên gọi khác nhau, nên bản mô tả nghiệp vụ phải nói rõ phép tính thay vì chỉ ghi tên một tùy chọn trong công cụ.

### Chỉ dùng các cohort đã đủ thời gian quan sát

Nếu cửa sổ tháng thứ hai của một cohort chưa kết thúc, dữ liệu tháng thứ hai còn thiếu. Không ghi số chưa đầy đủ là kết quả cuối cùng và không coi ô chưa đến kỳ là 0%.

Nguyên tắc báo cáo:

- So sánh các cohort ở cùng độ tuổi sử dụng và theo cùng định nghĩa.
- Chỉ chốt cửa sổ khi đã hết thời gian đó và qua độ trễ dữ liệu đã quy định.
- Ghi “chưa đủ thời gian quan sát” cho ô chưa chín; nếu hiển thị số tạm tính, phải gắn nhãn rõ và không so trực tiếp với số đã chốt.
- Khi gộp các cohort, chỉ đưa vào phép tính ở kỳ k những cohort đã đủ thời gian cho kỳ k. Cộng số quay lại rồi chia cho tổng số đơn vị đủ điều kiện, thay vì lấy trung bình các phần trăm có quy mô rất khác nhau.

Việc hủy tài khoản hoặc ngừng trả phí sau khi vào cohort không phải lý do tự động xóa họ khỏi mẫu số lịch sử. Nếu có trường hợp mất khả năng quan sát, thay đổi danh tính hoặc không còn thuộc phạm vi phục vụ, cần có quy tắc riêng và công khai ảnh hưởng. Không lặng lẽ biến dữ liệu thiếu thành “không quay lại” hay loại người rời đi để làm đẹp tỷ lệ.

## 5. Ví dụ hoàn chỉnh: giữ chân theo nhịp tổng kết chi phí

### Bối cảnh và định nghĩa đã chọn

Sản phẩm Sổ Chi giúp hộ kinh doanh đối chiếu chứng từ và hoàn tất báo cáo chi phí. Nhóm tập trung vào chủ hộ hoạt động quanh năm, có công việc tổng kết hằng tháng. Dữ liệu được giả định đã đủ đến hết tháng Bảy, qua thời gian chờ sự kiện đến muộn.

Định nghĩa dùng trong ví dụ:

```text
Câu hỏi:
  Sau lần đầu hoàn tất báo cáo, tài khoản có tiếp tục nhận giá trị ở tháng sau không?

Đơn vị:
  Tài khoản hộ kinh doanh thuộc phân khúc hoạt động quanh năm.

Mốc bắt đầu:
  Lần đầu phát sinh monthly_report_completed hợp lệ.

Cohort:
  Các tài khoản có mốc bắt đầu trong tháng Năm theo múi giờ đã thống nhất.

Sự kiện quay lại:
  Có ít nhất một monthly_report_completed hợp lệ trong tháng được xét.

Cửa sổ:
  M1 = tháng Sáu; M2 = tháng Bảy.
  Xếp theo thời điểm hoàn tất, không xếp theo kỳ dữ liệu của báo cáo.

Dạng đo chính:
  Giữ chân trong từng tháng, không bắt buộc hoạt động liên tiếp.

Loại trừ tại đầu vào:
  Tài khoản nội bộ, demo, dữ liệu thử và tài khoản không thuộc phân khúc mục tiêu.
```

Theo định nghĩa này, một tài khoản hoàn tất hai báo cáo trong tháng Sáu vẫn chỉ đóng góp một đơn vị vào tử số M1. Nếu báo cáo tháng Sáu được hoàn tất vào tháng Bảy, nó được ghi nhận là hành vi tháng Bảy. Quy tắc đó đo nhịp thao tác nhận giá trị; muốn đo việc khách hàng hoàn tất đủ các kỳ báo cáo thì cần một chỉ số riêng dựa trên thuộc tính kỳ dữ liệu.

### Dữ liệu và phép tính

Cohort tháng Năm có 120 tài khoản:

| Hành vi sau mốc bắt đầu | Số tài khoản |
|---|---:|
| Có hoàn tất báo cáo trong tháng Sáu | 72 |
| Có hoàn tất báo cáo trong tháng Bảy | 66 |
| Có hoàn tất ở cả tháng Sáu và tháng Bảy | 54 |

Từ đó:

```text
Giữ chân M1 = 72 / 120 = 60%
Giữ chân M2 = 66 / 120 = 55%

Hoạt động liên tiếp ở cả M1 và M2 = 54 / 120 = 45%

Có quay lại trong M1 hoặc M2:
  (72 + 66 − 54) / 120 = 84 / 120 = 70%
```

Phép cộng trừ ở dòng cuối tránh đếm hai lần 54 tài khoản có mặt ở cả hai tháng. Số 70% chỉ có nghĩa là “có ít nhất một lần quay lại trong tháng Sáu hoặc tháng Bảy”. Nó không có nghĩa là 70% được giữ chân đều đặn hằng tháng và không dự báo chắc chắn các tháng sau.

Có 12 tài khoản xuất hiện ở M2 mà không xuất hiện ở M1, vì `66 − 54 = 12`. Chúng được tính trong giữ chân M2, nhưng không trong giữ chân liên tiếp. Đây là nhóm quay lại sau một kỳ vắng mặt theo định nghĩa của ví dụ, không nhất thiết là khách hàng đã hủy rồi mua lại.

M0 của cohort này bằng 100% do mọi tài khoản đều được đưa vào cohort khi có sự kiện giá trị đầu tiên. Con số đó là hệ quả của cách chọn nhóm, không phải bằng chứng rằng toàn bộ người đăng ký đã được kích hoạt thành công.

### Số liệu cho phép và chưa cho phép kết luận điều gì?

Có thể nói: “Trong 120 tài khoản đã hoàn tất báo cáo lần đầu vào tháng Năm, 55% tiếp tục có ít nhất một lần hoàn tất trong tháng Bảy.”

Chưa thể nói:

- “45% còn lại đã bỏ sản phẩm vĩnh viễn.” Một phần có thể quay lại sau đó hoặc không có nhu cầu trong kỳ.
- “Tính năng nhắc việc làm tăng giữ chân.” Chưa có bằng chứng tách ảnh hưởng của tính năng khỏi mùa vụ, chất lượng người dùng mới hoặc thay đổi dữ liệu.
- “Mọi khách hàng đều có nhịp hằng tháng.” Phân khúc theo mùa và người dùng có công việc khác chưa nằm trong ví dụ.
- “55% là tốt so với thị trường.” Chưa có cơ sở so sánh cùng phân khúc, mốc bắt đầu, sự kiện và cửa sổ.

Hành động tiếp theo là tìm hiểu vì sao nhóm chỉ hoạt động ở một trong hai tháng không quay lại đúng nhịp. Có thể kiểm tra lỗi hoàn tất báo cáo, phỏng vấn về nhu cầu trong kỳ và tách nhóm theo mức độ hoàn thành lần đầu. Mỗi hướng dẫn đến một giả thuyết khác nhau, không phải tất cả đều cần thêm thông báo nhắc mở ứng dụng.

### Bản bàn giao đo lường và các lựa chọn thiết kế

Để thẻ định nghĩa phía trên trở thành đầu ra có thể triển khai, nhóm chốt thêm các quy tắc giả định cho Sổ Chi: dùng múi giờ `Asia/Ho_Chi_Minh`, mỗi tháng tính từ 00:00 ngày đầu đến trước 00:00 ngày đầu tháng sau; chờ thêm 48 giờ sau biên cuối để nhận dữ liệu đến muộn. Trường `completed_at` đã kiểm tra quyết định tháng hoạt động, không phải thời điểm hệ thống phân tích nhận sự kiện. Bản định nghĩa mang mã `SC-retention-v1`; người phụ trách phân tích xác nhận độ đầy đủ dữ liệu trước khi công bố.

| Đầu vào hoặc tình huống | Quy tắc xử lý trong bản v1 | Đầu ra mong đợi |
|---|---|---|
| Tài khoản mục tiêu hoàn tất lần đầu trong tháng Năm | Đưa vào cohort tháng Năm đúng một lần | Mẫu số lịch sử là 120 tài khoản đã nêu |
| Một tài khoản hoàn tất nhiều báo cáo hoặc cùng sự kiện được gửi lại | Loại bản gửi trùng bằng mã báo cáo; đếm tài khoản duy nhất trong mỗi tháng | Tài khoản đóng góp tối đa 1 vào tử số mỗi cửa sổ |
| Báo cáo tháng Sáu hoàn tất lúc 00:00 ngày 1 tháng Bảy | Xếp vào tháng Bảy theo `completed_at` | Đóng góp cho M2, không phải M1 |
| Sự kiện xảy ra cuối tháng Sáu, đến hệ thống trong 48 giờ chờ | Xếp lại theo thời điểm hoàn tất đã xác thực | Có thể bổ sung M1 trước khi chốt, không chuyển sang M2 chỉ vì đến muộn |
| Cửa sổ chưa hết hoặc pipeline thiếu dữ liệu | Không công bố như kết quả đã chốt; báo trạng thái và phạm vi thiếu | Không biến dữ liệu thiếu thành 0% |
| Sự kiện đến sau khi đã chốt và làm thay đổi tỷ lệ | Kiểm tra, tính lại kỳ bị ảnh hưởng và ghi lịch sử hiệu chỉnh | Không sửa âm thầm báo cáo cũ hoặc đổi định nghĩa để khớp số |

Ba lựa chọn thiết kế quan trọng:

1. **Dùng tài khoản hộ kinh doanh thay cho người thao tác:** báo cáo là giá trị chung của hộ; thay người phụ trách không tự tạo ra một khách hàng mới hay một lượt rời bỏ.
2. **Dùng tháng lịch và thời điểm hoàn tất:** câu hỏi chính là nhịp thực sự nhận được đầu ra, phù hợp công việc tổng kết tháng. Chỉ số hoàn tất đúng kỳ dữ liệu vẫn cần theo dõi riêng để không che khuất việc báo cáo bị trễ.
3. **Dùng giữ chân độc lập làm chỉ số chính:** một lần vắng mặt không xóa lần nhận giá trị ở tháng sau. Chỉ số liên tiếp được giữ ở vai trò chẩn đoán, không thay thế bằng tỷ lệ 70% có quay lại ít nhất một lần.

Nhánh ngoại lệ về sự kiện đến muộn ở bảng tách lỗi quan sát khỏi hành vi người dùng. Nếu hệ thống mất dữ liệu cả một ngày và chưa phục hồi, hết 48 giờ vẫn chưa đủ điều kiện chốt; cần kiểm tra độ đầy đủ, không chỉ kiểm tra đồng hồ.

## 6. Xử lý sản phẩm có nhu cầu không đều và nhiều chu kỳ

### Theo dõi cơ hội khi có tín hiệu đáng tin cậy

Với một công cụ đặt dịch vụ cho chuyến đi, không có giao dịch trong một tháng có thể chỉ vì khách hàng không đi đâu. Nếu nhóm có tín hiệu xác định cơ hội phát sinh độc lập và đủ tin cậy, có thể bổ sung phép đo:

```text
Tỷ lệ chọn lại khi có cơ hội =
  Số khách hàng cũ chọn lại sản phẩm cho cơ hội hợp lệ
  / Số khách hàng cũ có cơ hội hợp lệ được quan sát
```

Phải định nghĩa cả “cơ hội hợp lệ” lẫn “chọn lại”, thời hạn xử lý và cách xử lý nhiều cơ hội của cùng một người. Nếu muốn tính theo từng chuyến đi, tử số và mẫu số đều phải là số cơ hội, không phải số người.

Không được lấy “đã mở ứng dụng” làm bằng chứng duy nhất rằng nhu cầu xuất hiện rồi chỉ tính giữ chân trong nhóm đó. Cách chọn mẫu này có thể bỏ mất những người có nhu cầu nhưng đã dùng đối thủ và không mở sản phẩm nữa. Tín hiệu từ khảo sát hoặc dữ liệu khác cũng có giới hạn; cần nêu rõ phạm vi bao phủ và khả năng sai lệch.

Nếu không quan sát được nhu cầu tiếp theo, hãy giữ phép đo theo thời gian với cách diễn giải thận trọng, đồng thời nghiên cứu bổ sung. “Chưa xác định được người này còn nhu cầu hay không” chính xác hơn việc khẳng định họ đã rời bỏ.

### Một sản phẩm có thể cần nhiều lớp giữ chân

Trong Sổ Chi, người nhập chứng từ có thể dùng hằng tuần, còn chủ hộ chỉ xem báo cáo hằng tháng. Có thể duy trì:

- Chỉ số chính ở cấp tài khoản: tiếp tục hoàn tất báo cáo hằng tháng.
- Chỉ số chẩn đoán ở cấp vai trò: người phụ trách còn bổ sung chứng từ trong các tuần có nghiệp vụ.
- Chỉ số thương mại: khách hàng còn duy trì gói trả phí tại kỳ gia hạn.

Mỗi lớp phục vụ một quyết định. Nếu nhập chứng từ đều nhưng không hoàn tất báo cáo, cần xem đoạn cuối của quy trình. Nếu hoàn tất báo cáo tốt nhưng gia hạn thấp, cần tìm hiểu thêm giá, giá trị cảm nhận và quy trình mua. Không nên thay tất cả bằng một con số truy cập tổng hợp.

### Định nghĩa rời bỏ phải gắn với chu kỳ

Nếu người dùng thường nhận giá trị theo tháng, vắng mặt một ngày không có ý nghĩa như vắng mặt nhiều kỳ dự kiến. Ngưỡng “không hoạt động” cần được xem như một quy tắc vận hành, có lý do dựa trên dữ liệu về nhịp quay lại và chi phí can thiệp.

Phân biệt ba trạng thái để hành động phù hợp:

| Trạng thái | Cách hiểu | Hướng tìm hiểu |
|---|---|---|
| Chưa đến cơ hội tiếp theo | Chưa có lý do hợp lý để kỳ vọng quay lại | Chờ đúng nhịp, không thúc tương tác vô ích |
| Quá nhịp dự kiến nhưng chưa rõ nguyên nhân | Có dấu hiệu ngắt quãng | Kiểm tra nhu cầu, lỗi và lựa chọn thay thế |
| Có bằng chứng chấm dứt quan hệ hoặc đổi sản phẩm | Có tín hiệu rời bỏ rõ hơn | Tìm nguyên nhân và cân nhắc phục hồi nếu phù hợp |

Một tài khoản có thể chuyển từ ngắt quãng sang quay lại. Trạng thái rời bỏ suy ra từ hành vi không luôn có tính vĩnh viễn. Với sản phẩm giải quyết một công việc có điểm kết thúc, hoàn thành công việc và không quay lại cũng có thể là kết quả đúng. Khi đó, đừng thiết kế thêm ma sát để giữ họ ở lại; hãy đo hoàn thành công việc và khả năng được chọn lại khi có nhu cầu mới.

## 7. Dùng định nghĩa giữ chân để ưu tiên và kiểm chứng giả thuyết

### Viết thẻ định nghĩa trước khi xây bảng theo dõi

Một thẻ ngắn giúp sản phẩm, phân tích dữ liệu, thiết kế và kinh doanh thống nhất:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Quyết định cần hỗ trợ | Kết quả này sẽ làm thay đổi lựa chọn nào? |
| Phân khúc và công việc | Ai cần quay lại để làm gì? |
| Chu kỳ và bằng chứng | Vì sao kỳ vọng nhịp này thay vì nhịp khác? |
| Đơn vị và danh tính | Theo người, tài khoản hay tổ chức; nhận diện qua thiết bị thế nào? |
| Mốc bắt đầu và cohort | Đăng ký hay lần nhận giá trị đầu; gom theo khoảng nào? |
| Hành vi giá trị | Sự kiện nào được tính và điều kiện hợp lệ là gì? |
| Cửa sổ và dạng đo | Theo lịch hay theo tuổi sử dụng; độc lập hay liên tiếp? |
| Mẫu số và loại trừ | Ai được đưa vào từ đầu; xử lý dữ liệu thử, thiếu và trùng ra sao? |
| Độ chín dữ liệu | Chờ đến khi nào mới chốt và so sánh? |
| Giới hạn và phiên bản | Điều gì chưa quan sát được; từ ngày nào áp dụng định nghĩa này? |

Nếu thay sự kiện từ “mở báo cáo” sang “hoàn tất báo cáo”, cần ghi phiên bản và thời điểm chuyển đổi. Nếu dữ liệu cũ cho phép tính lại, có thể dựng chuỗi lịch sử theo định nghĩa mới và ghi rõ việc tính lại. Nếu không, phải đánh dấu chỗ đứt chuỗi. Đừng trình bày thay đổi định nghĩa như một cải thiện hành vi của khách hàng.

### Chuyển từ tỷ lệ sang giả thuyết sản phẩm

Giả sử phỏng vấn và quan sát cho thấy nhiều tài khoản không quay lại vì phải đối chiếu thủ công quá lâu. Một giả thuyết có thể là:

> Với chủ hộ đã hoàn tất báo cáo lần đầu, giảm thời gian đối chiếu chứng từ sẽ giúp nhiều tài khoản tiếp tục hoàn tất báo cáo trong kỳ tiếp theo, vì họ dễ đạt lại kết quả mong muốn hơn.

Chỉ số kết quả nên là giữ chân theo chu kỳ đã chọn. Chỉ số trung gian có thể là thời gian hoàn tất hoặc tỷ lệ đi qua bước đối chiếu. Chỉ số bảo vệ có thể là tỷ lệ báo cáo sai, số lần sửa lại và khiếu nại. Tăng số báo cáo hoàn tất bằng cách bỏ qua kiểm tra chất lượng không phải là cải thiện có ý nghĩa.

Khi đánh giá một thay đổi, hãy giữ định nghĩa nhất quán, chờ đủ cửa sổ theo chu kỳ và xem cả quy mô mẫu. Thay đổi nhỏ trên một cohort ít tài khoản có thể chưa đủ để ưu tiên toàn bộ lộ trình. Nếu muốn kết luận tác động nhân quả, cần một thiết kế so sánh phù hợp, chẳng hạn thử nghiệm có nhóm đối chứng; việc hai cohort liên tiếp có tỷ lệ khác nhau chưa đủ chứng minh nguyên nhân.

Không có một mức giữ chân “chuẩn” áp dụng cho mọi sản phẩm. Điểm đối chiếu hữu ích là xu hướng các cohort tương đồng theo cùng định nghĩa, mục tiêu kinh doanh và bằng chứng người dùng tiếp tục giải quyết được công việc. Dùng tỷ lệ để chọn vấn đề đáng kiểm chứng, không dùng nó thay thế việc hiểu vấn đề.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy mở ứng dụng mỗi ngày làm giữ chân cho công việc tổng kết tháng | Nhầm nhịp tương tác với nhịp nhận giá trị; nhắc mở ứng dụng có thể làm số đẹp hơn dù không thêm báo cáo hoàn tất | Sai: có mở màn hình là được giữ chân. Đúng: chọn hoàn tất báo cáo hợp lệ theo tháng, dùng mở màn hình để chẩn đoán hành trình |
| Kết luận chu kỳ bảy ngày từ các khoảng cách của người đã quay lại | Người chưa có lần thứ hai bị vắng khỏi tập dữ liệu; nhóm thành công đại diện sai cho toàn bộ khách hàng | Báo cả số đã quay lại, số chưa quay lại và độ dài theo dõi; tách phân khúc, xem phân phối thay vì chỉ trung bình |
| Xóa người không còn hoạt động khỏi mẫu số mỗi tháng | Đổi câu hỏi sau khi lập cohort, che mất khách hàng không quay lại | Sai: 40 người quay lại chia 50 người đang hoạt động. Đúng: nếu cohort ban đầu có 100 người hợp lệ thì giữ chân là 40/100, đồng thời báo riêng thay đổi khả năng quan sát |
| Gọi tuần lịch và khoảng bảy ngày từ lần đầu là cùng một cửa sổ | Người vào cuối tuần có thời gian khác người vào đầu tuần; một sự kiện ở biên có thể bị đếm hai lần | Ghi mốc gốc, múi giờ và biên dạng `[bắt đầu, kết thúc)`; kiểm thử sự kiện đúng biên trước khi so sánh cohort |
| Điền 0% hoặc chốt sớm ô chưa hết kỳ | Nhầm chưa quan sát đủ với không có hành vi, làm cohort mới có vẻ kém hơn | Hiển thị “chưa chốt”, đợi hết cửa sổ và độ trễ dữ liệu; khi gộp chỉ dùng cohort đã đủ điều kiện ở đúng kỳ |
| Dùng tỷ lệ có quay lại ít nhất một lần để nói khách hàng quay lại đều | Phép hợp các cửa sổ lớn hơn hoặc bằng từng cửa sổ và không đòi hỏi liên tục | Ghi rõ dạng đo và phạm vi: 70% có quay lại trong M1 hoặc M2 khác 45% có ở cả hai; công bố hai nhãn khác nhau |
| Đổi sự kiện từ xem báo cáo sang hoàn tất báo cáo nhưng nối nguyên chuỗi cũ | Khác định nghĩa tạo thay đổi giả, dễ ưu tiên sai một tính năng | Gắn phiên bản, tính lại lịch sử nếu đủ dữ liệu; nếu không tính lại được thì đánh dấu đứt chuỗi và không quy thay đổi đó cho sản phẩm |

## Bài thực hành

Các bài độc lập dưới đây đi từ chọn chu kỳ đến tính toán, xử lý dữ liệu biên và thiết kế phép đo cho nhu cầu không đều. Toàn bộ dữ kiện là giả định học tập; không cần sử dụng dữ liệu cá nhân thật.

### Bài 1. Chọn nhịp cho sản phẩm lập thực đơn

**Đầu vào:** Phỏng vấn 12 hộ đã dùng sản phẩm ít nhất ba tháng cho thấy 8 hộ lên thực đơn trước lần mua sắm hằng tuần, 4 hộ mua sắm hai tuần một lần. Mọi hộ đều có thể xem công thức hằng ngày. Hai sự kiện hiện có là `recipe_viewed` và `meal_plan_confirmed`; sự kiện thứ hai chỉ ghi khi hộ xác nhận thực đơn đủ các bữa dự kiến cho kỳ mua sắm. Lần thử đầu có thể là một bản thực đơn mẫu.

**Đầu ra cần nộp:** Viết đơn vị và sự kiện chính; đề xuất một cửa sổ quay lại theo tuổi sử dụng cho mỗi nhóm sau lần xác nhận thực đơn thật đầu tiên; nêu hai kiểm tra cần làm trước khi áp dụng cho toàn bộ khách hàng. Không dùng kết quả phỏng vấn để khẳng định sẵn tỷ lệ giữ chân.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

- Chọn **hộ gia đình** làm đơn vị và `meal_plan_confirmed` hợp lệ cho kỳ thật làm hành vi giá trị, vì quyết định bữa ăn là kết quả chung; xem công thức chỉ là một bước có thể xảy ra nhiều lần.
- Với nhóm hằng tuần, có thể thử cửa sổ `[7 ngày, 14 ngày)` sau mốc đầu; với nhóm hai tuần, thử `[14 ngày, 28 ngày)`. Đây là hai giả thuyết theo tuổi sử dụng, không phải kết luận mọi hộ sẽ làm đúng ngày thứ 7 hoặc 14. Một lần gửi lại cùng kế hoạch không phải một lần nhận giá trị mới.
- Kiểm tra phân phối khoảng cách của các lần xác nhận thật, tách bản mẫu và giai đoạn thử; kiểm tra thêm nhóm chưa có lần xác nhận thứ hai và mức độ đại diện của 12 hộ. Hai bước này tránh suy nhịp của khách hàng thành công cho cả thị trường. Nếu lịch mua sắm bám ngày cố định và cửa sổ tuổi sử dụng chia sai nhịp, phải đánh giá phương án theo lịch và công bố lại định nghĩa trước khi so sánh.

</details>

### Bài 2. Chọn định nghĩa trước khi tính số

#### Dữ kiện

Một công cụ lập kế hoạch dành cho nhóm dự án có dữ kiện giả định sau:

- Người điều phối thường tổ chức một vòng lập kế hoạch hai tuần một lần. Các nhóm có lịch bắt đầu khác nhau.
- Giá trị mục tiêu là có kế hoạch đã được xác nhận và phân công rõ người phụ trách.
- Việc xem bảng diễn ra gần như hằng ngày, kể cả khi nhóm chưa xác nhận kế hoạch nào.
- Cohort gồm 80 không gian làm việc lần đầu xác nhận một kế hoạch hợp lệ trong tuần được chọn.
- Theo cửa sổ tuổi sử dụng kể từ lần xác nhận đầu, có 44 không gian xác nhận kế hoạch trong khoảng `[14 ngày, 28 ngày)` và 36 không gian trong khoảng `[28 ngày, 42 ngày)`.
- Có 28 không gian xuất hiện ở cả hai cửa sổ. Tất cả 80 không gian đã được theo dõi đủ 42 ngày và dữ liệu đã chốt.

Hãy trả lời trước khi xem phần tự đối chiếu:

1. Nên chọn đơn vị và hành vi nào cho chỉ số giữ chân chính? Vì sao không dùng lượt xem bảng?
2. Hai cửa sổ có phù hợp làm giả thuyết ban đầu không? Cần kiểm tra thêm điều gì về lịch làm việc?
3. Tính giữ chân độc lập ở từng cửa sổ, giữ chân liên tiếp và tỷ lệ có quay lại ở ít nhất một trong hai cửa sổ.
4. Có bao nhiêu không gian quay lại ở cửa sổ sau nhưng không có mặt ở cửa sổ trước?
5. Nếu muốn biết toàn bộ người đăng ký có nhận được giá trị hay không, cohort hiện tại còn thiếu thông tin gì?

<details>
<summary>Đáp án gợi ý Bài 2, câu 1–5</summary>

1. Chọn **không gian làm việc** vì kế hoạch là kết quả chung của nhóm. Hành vi là **xác nhận kế hoạch hợp lệ có phân công**, với điều kiện chất lượng được thống nhất trước. Lượt xem bảng chỉ thể hiện tương tác, chưa chứng minh vòng lập kế hoạch đã hoàn tất.
2. Nhịp hai tuần là giả thuyết ban đầu có cơ sở từ công việc. Cần kiểm tra chênh lệch giữa các nhóm, những vòng bị hoãn, nghỉ theo lịch và việc lần xác nhận đầu có nằm ở nhịp bình thường hay chỉ là thử sản phẩm. Chọn cửa sổ theo tuổi sử dụng giúp tránh gộp sai các lịch bắt đầu khác nhau, nhưng vẫn phải kiểm chứng xem biên cửa sổ có phù hợp hành vi thật không.
3. Cửa sổ thứ nhất: `44 / 80 = 55%`. Cửa sổ thứ hai: `36 / 80 = 45%`. Liên tiếp cả hai: `28 / 80 = 35%`. Ít nhất một cửa sổ: `(44 + 36 − 28) / 80 = 52 / 80 = 65%`.
4. Có `36 − 28 = 8` không gian xuất hiện ở cửa sổ sau nhưng không ở cửa sổ trước. Chưa đủ dữ liệu để biết họ vắng mặt vì hết nhu cầu, đổi lịch hay gặp trở ngại.
5. Cần biết số không gian bắt đầu đăng ký và tỷ lệ đạt lần xác nhận kế hoạch đầu tiên. Cohort hiện tại chỉ gồm những nhóm đã đạt mốc đó, nên không phản ánh những nhóm chưa bao giờ nhận giá trị lần đầu.

</details>

### Bài 3. Chốt số khi một cohort chưa đủ thời gian

**Đầu vào:** Một chỉ số cấp tài khoản bắt đầu từ lần nhận giá trị đầu tiên, dùng cửa sổ K1 là `[30 ngày, 60 ngày)` và K2 là `[60 ngày, 90 ngày)`, cùng một dạng giữ chân độc lập. Mọi sự kiện và danh tính đã được kiểm tra; chỉ chốt sau biên cuối thêm 48 giờ và xác nhận dữ liệu đầy đủ. Các cohort được tách theo thời điểm đạt giá trị lần đầu, không có tài khoản trùng giữa các nhóm.

| Cohort | Mẫu số ban đầu | Tài khoản quay lại K1 | Tài khoản quay lại K2 đang thấy | Độ chín tại thời điểm kiểm tra |
|---|---:|---:|---:|---|
| A | 100 | 50 | 40 | Tất cả đã qua 90 ngày thêm 48 giờ, dữ liệu đủ |
| B | 20 | 8 | 6 | Tất cả đã qua 90 ngày thêm 48 giờ, dữ liệu đủ |
| C | 80 | 48 | 10 | Mỗi tài khoản mới được theo dõi 75 ngày, K2 còn mở |

Một tài khoản của C có sự kiện hợp lệ tại đúng mốc 60 ngày, đến hệ thống ở ngày 61; cùng mã báo cáo được gửi lại một lần.

**Đầu ra cần nộp:** Tính K2 đã chốt cho A, B và số gộp đủ điều kiện; ghi cách hiển thị K2 của C; xếp sự kiện đúng biên và bản gửi lại; giải thích vì sao không lấy trung bình giản đơn hai tỷ lệ A, B.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

- A có K2 bằng `40/100 = 40%`; B bằng `6/20 = 30%`. Số gộp đã chốt là `(40 + 6)/(100 + 20) = 46/120 ≈ 38,33%`. C chưa đủ điều kiện cho K2 nên không đưa cả tử lẫn mẫu của C vào số gộp này.
- K2 của C hiển thị “chưa chốt, cửa sổ còn mở”; nếu cần có thể kèm `10/80 = 12,5% tạm tính tại tuổi 75 ngày`, nhưng không so như số cuối cùng. K1 của C đã hết hơn 48 giờ; vẫn phải xác nhận độ đầy đủ dữ liệu trước khi chốt K1.
- Sự kiện tại đúng 60 ngày thuộc K2, không thuộc K1 do biên phải mở. Dùng thời điểm phát sinh đã xác thực thay vì ngày nhận; bản gửi lại cùng mã không tạo thêm hành vi. Tài khoản chỉ được tính một lần trong tử số K2 dù có nhiều sự kiện hợp lệ.
- Trung bình `(40% + 30%)/2 = 35%` cho cohort 20 tài khoản trọng số ngang cohort 100 tài khoản. Cộng số tài khoản quay lại và mẫu số tương ứng trả lời đúng tỷ lệ ở toàn bộ tập đủ điều kiện.

</details>

### Bài 4. Thiết kế giữ chân cho nhu cầu đi công tác không đều

**Đầu vào:** Sản phẩm đặt dịch vụ đi công tác có nhóm theo dõi 150 khách hàng cũ đã hoàn tất ít nhất một chuyến. Trong 90 ngày kế tiếp, lịch công tác từ nguồn độc lập được phép sử dụng xác nhận 60 người có đúng một chuyến đủ điều kiện. Trong 60 người đó, 24 người hoàn tất đặt dịch vụ cho chuyến qua sản phẩm, 20 người chọn đối thủ, 16 người tự thu xếp. Với 90 người còn lại, chưa có tín hiệu nhu cầu đủ tin cậy, không được suy ra rằng họ không đi đâu. Các chuyến đã kết thúc và dữ liệu đã đủ sau 48 giờ; chuyến thử và chuyến bị hủy trước lúc phát sinh nhu cầu đặt dịch vụ không thuộc phạm vi.

**Đầu ra cần nộp:** Viết thẻ đo lường tối thiểu tám trường, tính tỷ lệ chọn lại trong nhóm có cơ hội quan sát được và nêu giới hạn; viết ba tiêu chí nghiệm thu dạng Given–When–Then; đề xuất một bước tìm hiểu tiếp theo cùng một chỉ số bảo vệ. Không tuyên bố tác động nhân quả hoặc lấy 150 làm mẫu số của tỷ lệ theo cơ hội.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Một thẻ đủ để bàn giao trong phạm vi dữ kiện:

| Trường | Nội dung đã chốt |
|---|---|
| Quyết định | Có nên ưu tiên tìm nguyên nhân khách hàng cũ chọn cách đặt khác khi có chuyến đi mới? |
| Phân khúc | Khách hàng cũ đã hoàn tất chuyến đầu trước thời điểm bắt đầu theo dõi |
| Cơ sở chu kỳ | Nhu cầu theo chuyến công tác, không giả định nhịp hằng tuần hoặc hằng tháng |
| Đơn vị | Người có đúng một chuyến đủ điều kiện được xác nhận trong kỳ; mỗi người tối đa một đóng góp |
| Mốc bắt đầu | Ngày xác lập nhóm 150 người đã có chuyến đầu là t0; theo dõi trong khoảng `[t0, t0 + 90 ngày)` |
| Cơ hội hợp lệ | Chuyến mới trong lịch độc lập đã được phép sử dụng; loại chuyến thử và chuyến hủy trước nhu cầu đặt |
| Hành vi chọn lại | Hoàn tất đặt dịch vụ hợp lệ qua sản phẩm cho đúng chuyến đó trước khi chuyến kết thúc |
| Mẫu số và tử số | Mẫu 60 người có cơ hội đã xác nhận; tử 24 người hoàn tất đặt qua sản phẩm |
| Chốt và giới hạn | Chốt sau khi chuyến kết thúc thêm 48 giờ và dữ liệu đầy đủ; ghi riêng 90 người chưa xác định nhu cầu |
| Phiên bản | Gắn `trip-repeat-v1`; nếu sau này đếm nhiều chuyến trên một người thì tách phép đo theo cơ hội và tính lại cả tử, mẫu |

Tỷ lệ là `24/60 = 40%` **trong nhóm có cơ hội quan sát được**, không phải tỷ lệ quay lại theo thời gian của toàn bộ 150 người. Khả năng quan sát lịch có thể khác giữa nhóm thành công và nhóm rời đi, vì vậy chưa thể khái quát 40% cho toàn bộ khách hàng cũ. Cũng không cộng 90 trường hợp chưa rõ vào nhóm “không có nhu cầu”.

Ba tiêu chí nghiệm thu:

1. **Given** khách hàng cũ có chuyến hợp lệ được xác nhận, **When** hoàn tất đặt qua sản phẩm cho chuyến đó trước khi chuyến kết thúc, **Then** người đó xuất hiện đúng một lần ở cả mẫu số và tử số; bản gửi lặp không tăng lần hai.
2. **Given** khách hàng có chuyến hợp lệ nhưng dùng đối thủ hoặc tự thu xếp, **When** dữ liệu cho chuyến đã chốt, **Then** người đó chỉ xuất hiện ở mẫu số, không bị xóa vì không mở ứng dụng.
3. **Given** khách hàng chưa có tín hiệu nhu cầu đáng tin cậy, **When** hết 90 ngày theo dõi, **Then** ghi “chưa xác định cơ hội” và không đưa vào tỷ lệ theo cơ hội; chuyến thử hoặc hủy trước nhu cầu cũng không tạo cơ hội hợp lệ.

Bước tiếp theo là nghiên cứu lý do lựa chọn của nhóm 36 người không đặt qua sản phẩm, so với nhóm 24 người chọn lại; chưa kết luận vấn đề nằm ở giá hay giao diện. Một chỉ số bảo vệ cho thử nghiệm cải tiến sau đó là tỷ lệ đặt sai hoặc phải hủy do lỗi trên các lượt đặt đã hoàn tất, vì tăng số lần đặt nhưng tăng sai sót chưa phải tăng giá trị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chu kỳ thanh toán một năm không đủ để chọn cửa sổ giữ chân theo hành vi là một năm?
2. Một người vắng ở kỳ đầu nhưng xuất hiện ở kỳ sau có thể được tính trong những dạng giữ chân nào? Dạng nào không tính họ ở kỳ sau?
3. Cohort bắt đầu từ lần nhận giá trị đầu tiên có M0 bằng 100% nói lên điều gì và không nói lên điều gì?
4. Khác biệt giữa “không có hành vi trong cửa sổ đã quan sát đủ” và “không quan sát được hành vi” quan trọng thế nào khi đọc tỷ lệ?
5. Trong sản phẩm cộng tác, thay đổi người phụ trách có nhất thiết là mất một khách hàng được giữ chân không? Cần chốt điều gì về danh tính?
6. Hai cohort liền nhau có giữ chân khác nhau sau khi ra mắt tính năng mới. Vì sao chưa đủ kết luận tính năng gây ra thay đổi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Thanh toán là nhịp thương mại, có thể dài hơn nhiều nhịp nhận giá trị. Khách hàng còn hợp đồng nhưng đã không hoàn thành công việc trong nhiều tháng vẫn có thể được tính là còn trả tiền; cần xác định riêng hành vi và chu kỳ công việc.
2. Người đó được tính ở kỳ sau trong giữ chân độc lập của kỳ đó và trong phép đo có ít nhất một lần quay lại nếu kỳ sau thuộc phạm vi đã công bố. Họ không đạt giữ chân liên tiếp từ mốc ban đầu qua cả hai kỳ, vì đã bỏ lỡ một cửa sổ bắt buộc.
3. M0 bằng 100% là hệ quả mọi đơn vị đã có sự kiện đầu để được vào cohort. Nó không chứng minh toàn bộ người đăng ký đạt giá trị và không dự báo lần quay lại tiếp theo; phải xem thêm tỷ lệ kích hoạt từ tập đăng ký.
4. Trường hợp đầu có thể ghi nhận là không quay lại theo định nghĩa trong cửa sổ đó, nhưng không chứng minh bỏ vĩnh viễn. Trường hợp sau có thể do lỗi thu thập, danh tính hay phạm vi quan sát; cần báo thiếu dữ liệu thay vì tự động ghi 0 và quy lỗi cho sản phẩm.
5. Không nhất thiết, vì tổ chức có thể vẫn nhận giá trị khi đổi người thao tác. Cần chốt đơn vị là người hay tổ chức, quy tắc ánh xạ thành viên–tài khoản và xử lý đổi thiết bị hoặc hợp nhất danh tính để tránh tạo lượt mới hoặc mất lượt giả.
6. Chất lượng đầu vào, mùa vụ, tuổi cohort hoặc định nghĩa dữ liệu có thể thay đổi cùng lúc. Cần giữ định nghĩa và thời gian quan sát tương đương, kiểm tra chất lượng dữ liệu, quy mô và độ bất định; dùng thiết kế có đối chứng phù hợp nếu muốn khẳng định tác động nhân quả.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ phân khúc, công việc lặp lại và bằng chứng cho chu kỳ; tách nhịp khác biệt thay vì lấy trung bình chung.
- [ ] Chọn sự kiện sát giá trị, ghi điều kiện hợp lệ và kiểm thử loại tài khoản thử hoặc sự kiện chưa hoàn tất.
- [ ] Chốt đơn vị người, tài khoản hay tổ chức; dùng cùng đơn vị ở tử và mẫu, kiểm tra danh tính qua thiết bị hoặc người thay thế.
- [ ] Ghi mốc bắt đầu, khoảng lập cohort và quy tắc loại trừ đầu vào; giữ mẫu số lịch sử theo định nghĩa đã công bố.
- [ ] Công bố múi giờ, cửa sổ theo lịch hay tuổi sử dụng và biên đầu đóng, biên cuối mở; kiểm thử sự kiện ở đúng biên.
- [ ] Gắn nhãn riêng cho từng cửa sổ, liên tiếp và có quay lại trong một phạm vi; không so số khác định nghĩa như cùng một chỉ số.
- [ ] Chỉ chốt khi hết cửa sổ, qua thời gian chờ và xác nhận dữ liệu đầy đủ; hiển thị rõ ô chưa đến kỳ hoặc đang thiếu dữ liệu.
- [ ] Kiểm tra gửi trùng, sự kiện đến muộn và tái tính sau chốt; ghi lịch sử hiệu chỉnh thay vì sửa âm thầm.
- [ ] Khi gộp, chỉ cộng tử và mẫu của cohort đủ điều kiện ở kỳ đang xét; kiểm tra lại bằng số đếm, không trung bình giản đơn tỷ lệ.
- [ ] Với nhu cầu không đều, xác định nguồn quan sát cơ hội độc lập, quy tắc nhiều cơ hội và nhóm chưa rõ nhu cầu; nêu giới hạn bao phủ.
- [ ] Ghi phiên bản định nghĩa, điểm đứt chuỗi và chỉ số chất lượng bảo vệ; không tuyên bố nguyên nhân từ riêng một thay đổi tỷ lệ.

## Kết luận

Một định nghĩa giữ chân hữu ích đi từ công việc của người dùng đến chu kỳ nhận giá trị, rồi mới đến phép đếm. Trước khi đặt mục tiêu tăng tỷ lệ, hãy có câu trả lời rõ cho bốn điều: **ai được theo dõi, giá trị nào phải lặp lại, khi nào hợp lý để kỳ vọng quay lại và đã quan sát đủ lâu chưa**.

Định nghĩa đúng giúp nhóm phân biệt ba vấn đề rất khác nhau: người dùng chưa đến lúc cần quay lại, họ có nhu cầu nhưng không nhận được giá trị, hoặc họ đã chọn cách giải quyết khác. Phân biệt được ba trường hợp đó mới tạo cơ sở tốt để ưu tiên tính năng, kiểm chứng giả thuyết và điều chỉnh hướng phát triển sản phẩm.

## Tài liệu tham khảo

- [Amplitude Docs – Build a usage interval analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-usage-interval): Tra cứu cách thiết lập phân tích khoảng cách giữa những lần thực hiện sự kiện để kiểm tra giả thuyết nhịp nhận giá trị.
- [Amplitude Docs – How time works in a retention analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-time): Đối chiếu cửa sổ theo lịch và theo khoảng thời gian, cùng ảnh hưởng của cách tính thời gian đến kết quả giữ chân.
- [Amplitude Docs – How the Retention Analysis chart calculates retention](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation): Tra cứu các phép tính giữ chân, ô chưa đủ dữ liệu và cách tổng hợp; đối chiếu công thức thay vì chỉ dựa vào tên tùy chọn.
- [Google Analytics Help – Cohort exploration](https://support.google.com/analytics/answer/9670133?hl=en): Tra cứu tiêu chí vào cohort, điều kiện quay lại và các dạng tính tiêu chuẩn, liên tiếp, tích lũy khi chuyển thẻ định nghĩa sang công cụ. Các mặc định về danh tính và cohort của công cụ phải được kiểm tra riêng, không mặc định tương đương bài học.
