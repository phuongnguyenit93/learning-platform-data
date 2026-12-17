# Xác định chi phí ban đầu, vận hành, chuyển đổi và cơ hội

Một phương án có giá mua thấp vẫn có thể tốn nhiều công sức tích hợp, đối soát dữ liệu và hỗ trợ. Một phương án dùng nhân sự hiện có có thể không cần chi thêm lương, nhưng vẫn chiếm năng lực vốn có thể dành cho công việc khác. Nếu chỉ nhìn báo giá hoặc cộng mọi con số vào một tổng, luận chứng kinh doanh dễ thiếu chi phí hoặc đếm cùng một nguồn lực nhiều lần.

Trong Business Analysis, BA giúp xác định phạm vi công việc, dữ liệu, con người và hệ thống bị ảnh hưởng; từ đó làm rõ chi phí phát sinh ở đâu, lúc nào, do yếu tố nào và với mức bằng chứng nào. Việc xác nhận giá, cách quy đổi công sức và cơ sở tài chính cần có trách nhiệm phù hợp trong dự án. Bài không đặt quy tắc kế toán, thuế hay thẩm quyền phê duyệt chi tiêu cho một tổ chức.

Ví dụ chính là cải tiến quy trình duyệt phiếu. Mọi số tiền, giờ công, thời gian so sánh và đơn giá bổ sung trong bài là **giả định học tập**, không phải báo giá, ngân sách hoặc chi phí đã quan sát. Những tình huống hoàn tiền và API giao hàng được dùng riêng để minh họa phần việc chuyển đổi; không cộng dữ liệu của chúng vào bài tính duyệt phiếu.

## 1. Xác định đang tính chi phí cho quyết định nào

Trước khi liệt kê khoản tiền, cần thống nhất:

| Câu hỏi | Nội dung phải làm rõ |
|---|---|
| So những phương án nào? | Giữ hiện trạng, sửa thành phần hiện có hoặc một cách triển khai khác |
| Cùng phạm vi gì? | Từ tiếp nhận, kiểm tra đến tạo công việc và ghi dữ liệu theo dõi |
| Thời gian bao lâu? | Giai đoạn chuẩn bị, các kỳ vận hành và chuyển đi nếu nằm trong phạm vi |
| Đơn vị nào? | Đồng hay triệu đồng; giờ công hay số lượt tính phí |
| Góc nhìn nào? | Tiền cần chi thêm, công sức bị chiếm dụng hay giá trị cơ hội bị bỏ qua |
| Mốc dữ liệu nào? | Báo giá, ước lượng và khối lượng thuộc phiên bản nào |
| Điều gì chưa biết? | Chưa có nguồn không được tự thay bằng số 0 |

Chi phí phải gắn với một phạm vi có thể mô tả. So một báo giá chỉ có phần mềm với một phương án đã tính đủ tích hợp, chuyển dữ liệu và vận hành sẽ làm lệch quyết định.

### Cơ sở nghiệp vụ của ví dụ

Các quy tắc đã xác nhận:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng.
4. Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng.

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mục tiêu giảm, danh sách chứng từ, ngân sách hoặc năng lực nền tảng cụ thể.

Do đó, chi phí phương án phải xem cả phần kiểm tra tiền, điều kiện chứng từ, ngưỡng cấp, tích hợp tạo công việc và dữ liệu đo. Một phương án chỉ có màn hình đẹp nhưng không đáp ứng thứ tự chưa phải phạm vi tương đương.

Giá rẻ không bù cho việc duyệt sai thẩm quyền. Trước khi đánh đổi chi phí, cần kiểm tra phương án có căn cứ đáp ứng những điều kiện bắt buộc hay không.

## 2. Phân biệt bốn nhóm chi phí mà không cộng trùng

### 2.1. Chi phí ban đầu

Là phần công việc để tạo hoặc thiết lập năng lực trước khi sử dụng theo phạm vi đã chọn. Có thể cần khảo sát:

- Phân tích, làm rõ yêu cầu và thiết kế.
- Phát triển hoặc cấu hình quy tắc.
- Quyền sử dụng hoặc thiết lập ban đầu nếu có.
- Kết nối dữ liệu, ánh xạ kết quả sang công việc.
- Kiểm thử, nghiệm thu và chuẩn bị bằng chứng.

Không mặc định mọi phương án đều có đủ các khoản này dưới dạng hóa đơn riêng. Một phần có thể đã nằm trong gói dịch vụ, một phần do nhân sự nội bộ làm.

Không gọi chi phí ban đầu là “giá mua”. Giá mua chỉ có thể là một phần của việc đưa năng lực vào sử dụng.

### 2.2. Chi phí vận hành

Là phần cần để tiếp tục cung cấp năng lực trong các kỳ sử dụng:

| Khoản cần khảo sát | Yếu tố có thể làm thay đổi |
|---|---|
| Phí quyền sử dụng hoặc dịch vụ | Người dùng, tính năng, kỳ hạn, mức dùng theo thỏa thuận |
| Hạ tầng và lưu trữ | Khối lượng, lịch sử phải giữ, cách triển khai |
| Hỗ trợ và theo dõi | Sự cố, sai lệch, đối soát và công việc chưa rõ |
| Duy trì và cập nhật | Thay đổi quy tắc, phiên bản, cấu hình và kiểm thử lại |
| Thao tác định kỳ | Kiểm tra dữ liệu, xử lý trường hợp cần người xác minh |
| Duy trì tích hợp | Thay đổi giao diện, nguồn dữ liệu và hệ thống công việc |

“Phí thuê đã có hỗ trợ” chưa chứng minh mọi công việc nội bộ đều được bao gồm. Ngược lại, không cộng thêm một khoản hỗ trợ đúng cùng phạm vi đã nằm trong phí.

Một hệ thống ít lỗi hơn vẫn cần vận hành. Không tự đặt công sức sau thay đổi bằng 0 để làm lợi ích lớn hơn.

### 2.3. Chi phí chuyển đổi

Là phần đưa cách làm và dữ liệu từ trạng thái này sang trạng thái khác. Có thể phát sinh khi bắt đầu, trong quá trình thay đổi lớn hoặc lúc chuyển đi:

- Kiểm kê, làm sạch, ánh xạ và chuyển dữ liệu.
- Đối soát dữ kiện, lịch sử, trạng thái và công việc đang mở.
- Hướng dẫn, thực hành nhiệm vụ và bố trí người hỗ trợ.
- Vận hành song song trong phạm vi cần thiết.
- Bàn giao trách nhiệm, thay đường tích hợp và xác minh tác động.
- Xuất dữ liệu, thay thế thành phần, chuyển giao và ngừng phần cũ.

Chi phí chuyển đổi và ban đầu có thể cùng phát sinh trước sử dụng. Chúng không phải hai tập luôn tách nhau theo thời gian. Nếu hóa đơn “triển khai” đã gồm chuyển dữ liệu, không cộng thêm toàn bộ chuyển dữ liệu lần nữa.

Nên gán mỗi khoản một mã duy nhất, một thời điểm và một nhóm báo cáo chính; có thể thêm nhãn “phục vụ chuyển đổi” để phân tích. Tổng tiền chỉ lấy khoản đó một lần.

### 2.4. Chi phí cơ hội

Là giá trị của lựa chọn tốt nhất có thể thực hiện nhưng phải từ bỏ vì đã dùng nguồn lực cho phương án đang xét.

Ví dụ, một nhóm dành thời gian kiểm thử duyệt phiếu nên không thể thực hiện một công việc khác cùng thời điểm. Cần biết công việc thay thế có thực sự khả thi, dùng cùng nguồn lực và mang giá trị gì. Không cộng giá trị của mọi việc bị hoãn như thể chúng đều có thể hoàn thành cùng lúc.

Chi phí cơ hội không mặc nhiên tạo hóa đơn hoặc làm ngân sách tiền tăng. Nó là góc nhìn về đánh đổi. Nếu chưa biết lựa chọn thay thế và giá trị của nó, ghi phần cơ hội chưa định lượng thay vì tự dùng một mức tiền.

Không lấy toàn bộ doanh thu của một dự án khác làm chi phí cơ hội nếu chưa xét công việc, chi phí liên quan, khả năng thực hiện và mức ảnh hưởng thật của việc hoãn.

## 3. Giữ ba góc nhìn riêng: tiền, nguồn lực và cơ hội

Một khoản chi phí có thể được nhìn theo nhiều cách, nhưng không vì thế được cộng nhiều lần.

| Góc nhìn | Câu hỏi | Cách trình bày phù hợp |
|---|---|---|
| Tiền cần chi thêm | Chọn phương án làm phát sinh khoản trả tiền nào, ở kỳ nào? | Lịch khoản chi theo đơn vị tiền và giả định thanh toán |
| Nguồn lực bị chiếm dụng | Cần bao nhiêu giờ, người, hạ tầng hoặc khả năng phục vụ? | Giờ công theo công việc; quy đổi chỉ khi có cơ sở được chấp nhận |
| Cơ hội bỏ qua | Cùng nguồn lực đó có thể tạo giá trị gì ở lựa chọn thay thế khả thi nhất? | Mô tả lựa chọn, giá trị và mức bằng chứng; không coi mặc nhiên là tiền phải trả |

### Nhân sự hiện có không miễn phí về nguồn lực

Nếu vẫn trả lương như cũ và không phát sinh thuê thêm hay làm thêm, 40 giờ của nhân viên có thể không làm tiền chi thêm tăng. Nhưng 40 giờ vẫn cần được bố trí.

Có thể dùng đơn giá nội bộ để quy đổi thành một giá trị nguồn lực. Đây là cách biểu diễn phục vụ quyết định, không tự chứng minh có khoản tiền mới hoặc tiết kiệm tiền tương ứng.

Nếu cùng 40 giờ đã được quy đổi theo một cơ sở giá trị nguồn lực, không tự cộng thêm một giá trị cơ hội khác cho chính 40 giờ mà không làm rõ cách tính. Hai con số có thể là hai cách đánh giá cùng năng lực.

### Nhà cung cấp làm một phần không xóa mọi giờ công nội bộ

Gói triển khai có thể gồm thực hiện nhập dữ liệu, nhưng tổ chức vẫn cần xác nhận quy tắc, dữ liệu và kết quả. Cần ghi phần ai thực hiện và bằng chứng khoản đó đã nằm trong giá.

Không lấy tổng giờ dự kiến của cả đội rồi quy đổi, đồng thời cộng toàn bộ hóa đơn bao gồm đúng những giờ đó, nếu thực chất là cùng một công việc của cùng bên thực hiện.

Tách phần nội bộ và bên ngoài, kiểm tra phạm vi hóa đơn, rồi mới tổng hợp.

## 4. Lập sổ khoản mục có thể truy lại

Một sổ chi phí nên đủ để trả lời “vì sao có số này?”:

```text
Mã khoản:
Phương án và phạm vi:
Công việc/kết quả cần có:
Nhóm báo cáo chính và nhãn liên quan:
Bên thực hiện:
Số lượng:
Đơn vị tính:
Đơn giá hoặc cơ sở ước lượng:
Thời điểm và tần suất:
Giá trị tính được:
Nguồn, ngày và phiên bản bằng chứng:
Đã nằm trong khoản nào khác chưa?
Tiền chi thêm hay giá trị quy đổi nguồn lực?
Giả định, phần loại trừ và điều chưa biết:
Trách nhiệm cần xác nhận:
```

Không cần mọi khoản đều là một giá cố định. Có thể là số giờ, đơn giá theo lượt, khoảng ước lượng hoặc chưa định lượng. Điều quan trọng là giữ được cơ sở.

### Các trạng thái bằng chứng

| Trạng thái | Ví dụ |
|---|---|
| Có nguồn giá cho phạm vi xác định | Có thông tin giá cùng đơn vị, mức dùng và phần bao gồm |
| Ước lượng theo công việc | Có phân rã nhiệm vụ, giờ dự kiến và cơ sở đơn giá |
| Giả định học tập hoặc lập kế hoạch | Có số dùng để thử mô hình, chưa phải báo giá |
| Chưa có căn cứ định lượng | Biết công việc cần có, chưa đủ thông tin về lượng hoặc giá |
| Có phạm vi trùng cần làm rõ | Có khả năng khoản chuyển đổi đã nằm trong phí ban đầu |

Một số chính xác đến hàng nghìn đồng vẫn có thể là giả định rất yếu. Không dùng độ chi tiết của số để thay cho độ chắc của nguồn.

### Không dùng 0 cho ô chưa biết

“Chưa biết phí xuất dữ liệu” khác với “đã xác nhận không thu phí xuất dữ liệu”. Tương tự, “chưa đo giờ hỗ trợ” không có nghĩa không cần hỗ trợ.

Có thể báo tổng của những khoản đã định lượng, kèm danh sách khoản còn chưa có giá. Gọi rõ là tổng có giới hạn, không trình bày như ngân sách hoàn chỉnh.

## 5. Đặt khoản mục lên lịch thời gian

Chi phí phải được đặt vào cùng một khoảng so sánh. Một khoản đầu tư trước vận hành và một khoản mỗi năm không thể cộng đúng nếu thiếu số kỳ.

Ví dụ công thức đơn giản cho bài học:

```text
Tổng tiền theo phạm vi
  = khoản một lần
    + tổng khoản định kỳ từng năm
    + khoản theo mức dùng từng năm
    + khoản chuyển đi nằm trong giai đoạn.
```

Bài tính minh họa dùng tổng tiền không chiết khấu để làm rõ phạm vi và lịch phát sinh. Nếu quyết định thực tế cần cách so giá trị theo thời gian, lạm phát, tỷ giá hoặc cơ sở khác, phải xác nhận phương pháp và đầu vào tương ứng; không tự thêm một tỷ lệ.

Cần ghi rõ:

- Khoản định kỳ bắt đầu từ kỳ nào.
- Khoản trong năm đầu đã nằm ở phí ban đầu chưa.
- Đơn giá có giữ nguyên theo giả định hay đã có bằng chứng cho từng kỳ.
- Khối lượng nào tạo ra phí theo mức dùng.
- Phần chuyển đi có được tính cùng cách cho các phương án không.

### Kiểm tra đúng đơn vị tính phí

Một phiếu có thể tạo nhiều lần đánh giá, gọi lại hoặc đối soát. Nếu tính phí theo lượt gọi, không tự dùng số phiếu làm số lượt.

Một đơn giá theo người dùng cũng cần biết loại tài khoản và số lượng thuộc phạm vi. Không lấy một mức dùng thấp cho phương án thuê trong khi tự xây phải tính cho khối lượng cao hơn mà không giải thích.

Khi khối lượng chưa biết, có thể dựng các kịch bản có điều kiện để xem khoản nào nhạy, rồi ưu tiên thu bằng chứng. Những kịch bản không biến khối lượng giả định thành dữ kiện.

## 6. Xem chi phí giữ hiện trạng và khoản đã phát sinh

Giữ hiện trạng vẫn có thể cần phí vận hành, thao tác, hỗ trợ và làm lại. Không đặt tất cả bằng 0 chỉ vì không làm dự án mới.

Để so phương án, cần cùng phạm vi thời gian và công việc. Có thể dùng hai góc nhìn:

1. Tổng chi phí tương lai của từng phương án trong phạm vi đã chốt.
2. Phần chênh lệch do chọn thay đổi so với tiếp tục hiện trạng.

Không lấy tổng chi phí phương án mới trừ một khoản hiện trạng chỉ được ước lượng ở phạm vi khác.

### Phân biệt tiền đã chi với tiền còn phải chi

Khoản đã phát sinh và không thay đổi dù chọn phương án nào cần được ghi nhận như bối cảnh, không tự cộng vào phần chi phí tương lai do quyết định mới.

Ngược lại, một cam kết còn phải thanh toán trong tương lai có thể vẫn ảnh hưởng lịch tiền dù không thay đổi giữa các lựa chọn. Cần chỉ rõ khoản đó chung cho các phương án hay có thể tránh được, thay vì loại bỏ chỉ vì hợp đồng đã được ký trước.

Đây là cách làm rõ cơ sở so sánh trong bài học, không phải quy tắc ghi sổ kế toán hoặc xử lý hợp đồng. Các nghĩa vụ thực tế cần được xác minh riêng.

### Phần tiết kiệm có thể thu được

Bớt thao tác chưa chắc bớt tiền trả. Giảm một phí thực sự không còn phải trả khác với giải phóng giờ của người đang hưởng lương cố định.

Nếu giờ được giải phóng được dùng làm việc khác, trình bày đó là khả năng phân bổ lại nguồn lực hoặc tạo thêm giá trị, với bằng chứng tương ứng. Không đồng thời coi toàn bộ giờ đó là giảm tiền lương và là lợi ích của công việc mới nếu chưa có cơ sở tránh tính trùng.

## 7. Ví dụ dữ liệu chi phí cho phương án duyệt phiếu

### 7.1. Phạm vi và giả định học tập

Phương án minh họa giữ hệ thống công việc hiện có, điều chỉnh phần kiểm tra/định tuyến và bổ sung bằng chứng cần thiết. Chưa khẳng định nền tảng thật có thể làm việc đó; tính khả thi phải được kiểm chứng.

Thời gian so sánh:

- **Năm 0:** chuẩn bị và đưa phương án vào sử dụng.
- **Năm 1–3:** ba năm vận hành đầy đủ.
- **Cuối năm 3:** tính thêm phần chuyển đi giả định để nhìn thấy nghĩa vụ này.

Đơn vị tiền là triệu đồng. Các giá giữ nguyên theo giả định; không chiết khấu. Bảng không phải báo giá, không tự bao gồm thuế hay khoản ngoài phạm vi chưa được cung cấp.

Mỗi dòng là một khoản tiền chi thêm riêng. Không có khoản nào trong bảng đã bao gồm một dòng khác. Đây là giả định rõ của bộ bài tính, cần xác minh lại khi dùng hóa đơn hoặc gói triển khai thực tế.

### 7.2. Các khoản tiền

| Mã | Khoản giả lập | Nhóm báo cáo | Năm 0 | Năm 1 | Năm 2 | Năm 3 |
|---|---|---|---:|---:|---:|---:|
| I01 | Thiết lập và cấu hình do bên ngoài thực hiện | Ban đầu | 30 | — | — | — |
| I02 | Phần tích hợp do bên ngoài thực hiện | Ban đầu | 40 | — | — | — |
| I03 | Công cụ và môi trường kiểm thử | Ban đầu | 15 | — | — | — |
| T01 | Chuẩn bị, chuyển và đối soát dữ liệu | Chuyển đổi đầu kỳ | 12 | — | — | — |
| T02 | Tổ chức hướng dẫn và hỗ trợ áp dụng ban đầu | Chuyển đổi đầu kỳ | 6 | — | — | — |
| T03 | Khoản chi tăng thêm để vận hành song song có kiểm soát | Chuyển đổi đầu kỳ | 8 | — | — | — |
| O01 | Phí sử dụng | Vận hành | — | 12 | 12 | 12 |
| O02 | Hạ tầng | Vận hành | — | 3 | 3 | 3 |
| O03 | Hỗ trợ dịch vụ bên ngoài | Vận hành | — | 5 | 5 | 5 |
| E01 | Xuất, đối soát và bàn giao khi chuyển đi | Chuyển đổi cuối kỳ | — | — | — | 10 |

Dấu gạch có nghĩa không phát sinh khoản đó trong kỳ theo mô hình này, không phải một khoản chưa có giá được thay bằng 0.

T03 chỉ là khoản tăng thêm của giai đoạn song song; không cộng lại toàn bộ phí vốn đã được tính ở những dòng khác. E01 chỉ tính một lần cuối kỳ, không tính một lần trong “chuyển đổi” rồi thêm một lần nữa trong “ngừng dùng”.

### 7.3. Giờ công nội bộ

Các giờ dưới đây là phần việc của tổ chức, tách với phần bên ngoài trong bảng tiền. Giả định không phát sinh thuê thêm hoặc tiền làm thêm và lương thường xuyên không đổi.

| Công việc nội bộ | Giờ công giả định | Thời điểm |
|---|---:|---|
| Làm rõ và xác nhận yêu cầu | 40 | Năm 0 |
| Phối hợp tích hợp | 20 | Năm 0 |
| Thực hiện nhiệm vụ kiểm chứng, nghiệm thu | 40 | Năm 0 |
| Kiểm tra và đối soát dữ liệu chuyển | 30 | Năm 0 |
| Người dùng tham gia hướng dẫn/thực hành | 20 | Năm 0 |
| Phối hợp bàn giao và áp dụng | 10 | Năm 0 |
| Theo dõi và đối soát nội bộ | 4 giờ/tháng | Mỗi năm vận hành có 12 tháng |
| Xác nhận dữ liệu và bàn giao khi chuyển đi | 12 | Cuối năm 3 |

Những giờ này không tự là tiền chi thêm. Nếu muốn mô tả giá trị nguồn lực, bài dùng thêm **đơn giá quy đổi giả lập 0,2 triệu đồng/giờ**. Đó là cơ sở tính học tập, không phải mức lương thực tế.

### 7.4. Một lựa chọn thay thế của cùng nguồn lực

Trong tình huống bổ sung giả lập, 40 giờ thực hiện nhiệm vụ kiểm chứng có thể được bố trí cho một việc khác nếu không dùng cho phương án. Giả định việc khác đó khả thi và tạo giá trị đóng góp ròng tăng thêm 12 triệu đồng sau các khoản chi riêng của nó; lương thường xuyên của nhóm không đổi.

Hai cách nhìn cho cùng 40 giờ:

- Theo đơn giá nội bộ giả lập, giá trị nguồn lực là `40 × 0,2 = 8 triệu đồng`.
- Theo lựa chọn thay thế đã mô tả, giá trị cơ hội là 12 triệu đồng.

Không tự cộng thành 20 triệu cho chính 40 giờ. Cần chọn cách trình bày nhất quán, chỉ rõ đang đo năng lực hay cơ hội. Bộ dữ liệu cũng chưa định lượng cơ hội của những giờ còn lại, nên không được coi một tổng cộng với 12 triệu là toàn bộ chi phí cơ hội của phương án.

## 8. Xác định công việc chuyển đổi từ nghĩa vụ nghiệp vụ

Báo giá “chuyển dữ liệu” có thể chưa nói rõ đang chuyển trạng thái hiện tại hay cả lịch sử cần thiết. Cần khảo sát công việc theo câu hỏi nghiệp vụ.

Với duyệt phiếu, cần biết:

| Nghĩa vụ | Phần việc cần xem xét khi ước lượng |
|---|---|
| Kiểm tra tiền trước | Kiểm tra kiểu, đơn vị và hành vi với số âm, 0, số có phần lẻ |
| Thiếu chứng từ trả trước chọn cấp | Kiểm tra dữ liệu chứng từ và thứ tự; đối soát chưa tạo công việc trước khi trả |
| Đúng ngưỡng 20 triệu | Ca 19.999.999 / 20.000.000 / 20.000.001, đủ chứng từ |
| Đúng công việc thực tế | Đối soát kết quả quyết định với cấp đã giao |
| Giữ chỉ số sau chuyển | Giữ cấp đầu, lịch sử sửa, mốc giao/bắt đầu và trạng thái chưa rõ |
| Công việc đang mở | Xác định nơi có quyền tiếp tục xử lý, tránh tạo lại tác động |

Không cần tự đặt một danh sách chứng từ để viết ca định tuyến trong bài; có thể dùng trạng thái đủ/thiếu đã được xác nhận. Việc xác định bộ chứng từ thật là đủ cần một đặc tả khác.

### Ví dụ độc lập: hoàn tiền

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu được thực hiện đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng.

Không cộng bản gửi lại thành lần hoàn mới để ra 700.000 đồng. Khi chuyển hệ thống, phải xem cần giữ định danh yêu cầu và lịch sử thực hiện nào để đích nhận ra bản gửi lại, đối soát với bút toán và không tạo thêm tác động.

Phần việc đó có thể tạo công sức ánh xạ, kiểm chứng và đối soát cần ước lượng. Không tự gọi giá trị một khoản hoàn là “chi phí dự án”; tiền hoàn nghiệp vụ và chi phí thực hiện chuyển đổi là hai đối tượng khác nhau.

Không dùng riêng số tiền làm khóa trùng. Cách nhận diện yêu cầu và xử lý trạng thái chưa rõ cần hợp đồng thực tế. Bài không đặt chính sách hoàn tiền hoặc quyền hủy/bù giao dịch.

### Ví dụ độc lập: API giao hàng

Sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Khi ước lượng chuyển đổi, cần xem việc giữ cặp khóa, bản nhận, dữ liệu thứ tự, đối soát thiếu và sự kiện đến muộn có nằm trong phạm vi không. Một tệp dữ liệu xuất được chưa chứng minh đã bảo toàn đủ nghĩa để xử lý tiếp.

Không mặc định bản nhận sau cùng là sự kiện nghiệp vụ mới nhất. Không có bản ghi chưa chứng minh hoạt động chưa xảy ra. Chưa có hợp đồng trạng thái hoặc thời hạn thì ghi phần cần làm rõ trước khi ước lượng đầy đủ.

Hai ví dụ này chỉ chỉ ra loại công việc thường bị bỏ sót trong phạm vi giả lập. Không thêm các khoản tiền chưa được cung cấp vào bảng duyệt phiếu và không cộng số giao dịch của chúng vào các chỉ số của quy trình duyệt.

## 9. Tự đối chiếu phép tính chi phí giả lập

### 9.1. Tổng tiền chi thêm

Từ bảng I01–E01:

```text
Ban đầu:
  I01 + I02 + I03 = 30 + 40 + 15 = 85 triệu đồng.

Chuyển đổi đầu kỳ:
  T01 + T02 + T03 = 12 + 6 + 8 = 26 triệu đồng.

Vận hành mỗi năm:
  O01 + O02 + O03 = 12 + 3 + 5 = 20 triệu đồng/năm.

Vận hành ba năm:
  3 × 20 = 60 triệu đồng.

Chuyển đổi cuối kỳ:
  E01 = 10 triệu đồng.

Tổng tiền ba năm:
  85 + 26 + 60 + 10 = 181 triệu đồng.
```

Bảng theo nhóm:

| Nhóm | Tổng triệu đồng |
|---|---:|
| Ban đầu | 85 |
| Chuyển đổi đầu kỳ | 26 |
| Vận hành ba năm | 60 |
| Chuyển đổi cuối kỳ | 10 |
| **Tổng tiền chi thêm** | **181** |

Tổng 181 triệu là tổng theo mô hình giả lập, không phải ngân sách thực tế. Nó chưa có khoản ngoài bảng như thuế, thay đổi giá, khối lượng phát sinh hoặc công việc chưa định lượng. Không trình bày là “đã bao gồm mọi chi phí” khi chưa có căn cứ.

Không cộng giờ công nội bộ vào 181 triệu nếu bảng tiền đã được định nghĩa là khoản chi tiền với bên ngoài và các dòng không bao gồm giờ nội bộ. Nếu muốn trình bày tổng nguồn lực quy đổi, đặt ở góc nhìn riêng và ghi rõ không phải tổng tiền phải trả.

### 9.2. Giờ công nội bộ

Giờ một lần trong năm 0:

```text
40 + 20 + 40 + 30 + 20 + 10 = 160 giờ.
```

Theo dõi và đối soát nội bộ:

```text
4 giờ/tháng × 12 tháng × 3 năm = 144 giờ.
```

Bàn giao cuối kỳ:

```text
12 giờ.
```

Tổng giờ nội bộ của mô hình:

```text
160 + 144 + 12 = 316 giờ.
```

Đây là tổng nguồn lực giả định trong mô hình học tập. Nếu các giờ theo dõi hoặc bàn giao đã nằm trong một khoản dịch vụ trả tiền, phải rà lại để tránh cộng trùng khi dùng bảng cho dự án thật. Trong bài, chúng được định nghĩa là phần nội bộ tách với bảng tiền.

### 9.3. Quy đổi nguồn lực, chỉ khi cần góc nhìn này

Với đơn giá giả lập 0,2 triệu đồng/giờ:

```text
316 × 0,2 = 63,2 triệu đồng quy đổi nguồn lực.
```

Tổng “tiền chi thêm + giá trị nguồn lực quy đổi” theo mô hình là:

```text
181 + 63,2 = 244,2 triệu đồng.
```

Cách tổng hợp này chỉ hợp lý nếu người đọc hiểu hai phần có bản chất khác nhau và đơn giá 0,2 là cơ sở được chấp nhận cho mục đích so sánh. Không gọi 244,2 triệu là số tiền phải thanh toán. Không cộng thêm 12 triệu cơ hội của 40 giờ kiểm chứng vào 244,2 khi 40 giờ đó đã nằm trong 316 giờ và 8 triệu quy đổi; việc đó sẽ trộn hai cách định giá cùng năng lực.

### 9.4. Chi phí cơ hội của phần công việc 40 giờ

Theo giả định độc lập, nếu không dùng 40 giờ kiểm chứng cho phương án, nhóm có thể làm một việc khác tạo giá trị đóng góp ròng 12 triệu đồng.

Trong báo cáo có thể ghi:

```text
Phần cơ hội được xác định cho 40 giờ = 12 triệu đồng.
```

Không cộng nó vào tổng tiền 181 triệu như một hóa đơn. Không cộng 12 vào 63,2 triệu quy đổi nếu mục tiêu là chỉ trình bày giá trị nguồn lực 316 giờ. Có thể báo bên cạnh để người ra quyết định thấy đánh đổi, nhưng phải nêu hai góc nhìn và tránh tính trùng.

### 9.5. Tự kiểm tra đường thời gian

Một khoản 20 triệu/năm bắt đầu từ năm 1 được tính ba kỳ trong mô hình năm 1–3. Nếu đã tính khoản khởi tạo tương ứng trong năm 0, không cộng thêm một kỳ năm 0 trừ khi hợp đồng hoặc giả định nói rõ phí phát sinh ngay lúc thiết lập.

T03 chỉ là 8 triệu tăng thêm của giai đoạn vận hành song song đầu kỳ; E01 chỉ là 10 triệu cuối năm 3. Không cộng lại một khoản chuyển đổi khi nó đã nằm trong I01 hoặc T01 theo giả định ban đầu.

Nếu phương án thực tế có kỳ hợp đồng khác, lập lịch mới và tính lại. Không dùng công thức ba năm như một quy tắc kế toán cố định.

## 10. Tự đối chiếu phương án theo góc nhìn chi phí

Dữ liệu giả lập sau để luyện so sánh hai cách, không phải báo giá:

| Khoản | Hiện trạng H | Phương án S |
|---|---:|---:|
| Tiền chi thêm ban đầu | 0 | 85 triệu |
| Tiền vận hành mỗi năm | 28 triệu | 20 triệu |
| Chi phí chuyển đổi đầu kỳ | 0 | 26 triệu |
| Chi phí chuyển đi cuối kỳ | 0 | 10 triệu |
| Giờ nội bộ năm 0 | 80 giờ | 160 giờ |
| Giờ nội bộ vận hành mỗi năm | 100 giờ | 48 giờ |
| Giờ chuyển đi cuối kỳ | 0 giờ | 12 giờ |

Giả sử so ba năm, bỏ qua chiết khấu, chưa quy đổi giờ thành tiền:

```text
Tiền H = 0 + 3 × 28 = 84 triệu đồng.

Tiền S = 85 + 26 + 3 × 20 + 10
       = 181 triệu đồng.

Giờ H = 80 + 3 × 100 = 380 giờ.

Giờ S = 160 + 3 × 48 + 12
       = 316 giờ.
```

S có thể giảm 64 giờ nội bộ trong mô hình, nhưng cần chi thêm 97 triệu đồng so với H trong phạm vi tiền được bảng định nghĩa:

```text
181 - 84 = 97 triệu đồng.
```

Không kết luận S tốt hơn chỉ vì giảm giờ, hoặc H tốt hơn chỉ vì tiền thấp. Cần kiểm tra H có đáp ứng R1–R4 hay không; nếu hiện trạng vẫn sai điều kiện bắt buộc, phần chênh tiền không đủ để coi H là phù hợp.

Nếu quy đổi toàn bộ giờ cùng đơn giá 0,2 triệu/giờ chỉ để minh họa:

```text
H: 380 × 0,2 = 76 triệu đồng.
S: 316 × 0,2 = 63,2 triệu đồng.
Chênh quy đổi nguồn lực: 12,8 triệu đồng.
```

Đây là một cách nhìn riêng. Không cộng thêm 12 triệu cơ hội của 40 giờ đã định giá ở phần trước nếu đang báo cùng giờ. Giá trị S còn phụ thuộc việc 64 giờ thật sự được giải phóng để làm công việc có ích và những điều kiện bắt buộc đã được đáp ứng.

Các con số trong phần này thuộc hai mô hình giả lập khác nhau được đánh dấu rõ; không cộng chéo chúng thành một bảng duy nhất.

## 11. Bài thực hành: lập luận chi phí không vượt dữ liệu

### Đề bài

Dùng bảng I01–E01, giờ nội bộ và lựa chọn thay thế 40 giờ của bài. Thực hiện:

1. Lập sổ khoản mục, gắn từng dòng vào nhóm ban đầu, vận hành, chuyển đổi hoặc cơ hội.
2. Tính tổng tiền ba năm, tổng giờ nội bộ và giá trị quy đổi nếu dùng đơn giá 0,2 triệu/giờ.
3. Chỉ ra ít nhất hai khoản có nguy cơ cộng trùng khi lập ngân sách thực tế.
4. Tách tiền chi thêm, công sức nội bộ và cơ hội của 40 giờ.
5. Viết ba giả định có thể làm thay đổi kết luận.
6. Mô tả khoản nào cần xác minh từ báo giá/hợp đồng trước khi dùng cho quyết định.
7. Nêu vì sao không thể chọn phương án chỉ dựa trên tổng tiền mà bỏ qua R1–R4.

### Tự đối chiếu

- Tổng tiền ba năm: **181 triệu đồng**.
- Tổng giờ nội bộ: **316 giờ**.
- Giá trị nguồn lực quy đổi: **63,2 triệu đồng**.
- Cơ hội của 40 giờ kiểm chứng: **12 triệu đồng**, báo riêng, không cộng vào 181 hoặc cộng thêm vào phần đã quy đổi cùng 40 giờ.
- Hai nhóm có nguy cơ cộng trùng: chi phí chuyển dữ liệu đã nằm trong gói ban đầu với một dòng chuyển đổi riêng; giờ nội bộ đã được bên ngoài tính trong phí dịch vụ nhưng vẫn cộng cả hóa đơn và quy đổi nguồn lực. T03 và khoản hỗ trợ vận hành cũng cần rà nếu phạm vi hóa đơn chồng nhau.
- Giả định nhạy cảm: phí vận hành giữ nguyên ba năm; 4 giờ/tháng đủ cho theo dõi; 40 giờ thực sự có lựa chọn thay thế tạo 12 triệu; không có phần việc chuyển đổi bị bỏ sót.
- Cần xác minh: phạm vi từng dòng báo giá, đơn vị tính và thời điểm thanh toán, mức phí mỗi kỳ, phần hỗ trợ/tùy chỉnh, công việc dữ liệu và tích hợp, phần chuyển đi, thuế/điều chỉnh giá nếu thuộc quyết định thực tế.
- Không chọn chỉ theo tiền vì phương án chưa đáp ứng R1–R4 có thể vẫn tạo sai cấp, công việc trái điều kiện hoặc mất dữ liệu đo; chi phí thấp không bù được điều kiện bắt buộc.

### Một cách viết kết luận

> Trong mô hình giả lập, phương án cần 181 triệu đồng tiền chi thêm trong ba năm và 316 giờ nội bộ. 63,2 triệu đồng là giá trị quy đổi nguồn lực theo đơn giá học tập, không phải khoản phải trả; cơ hội của 40 giờ kiểm chứng được báo riêng là 12 triệu đồng. Trước khi dùng số liệu cho quyết định, cần xác minh phạm vi báo giá, khoản chuyển đổi, phí vận hành và các phần việc có thể chồng nhau. Chi phí chỉ được so sau khi kiểm tra phương án có căn cứ đáp ứng R1–R4 và tạo được dữ liệu đo cần thiết.

Kết luận này giữ rõ phạm vi và giả định, không biến mô hình học tập thành ngân sách thực tế.

## 12. Kiểm tra tác nhân chi phí bằng dữ liệu chờ và sai cấp

Hai chỉ số vận hành có thể giúp xác định nơi cần khảo sát công sức, nhưng không tự là số tiền.

Ví dụ giả lập độc lập để kiểm tra cách diễn giải: tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Năm phiếu đều có tiền nguyên dương, chứng từ đủ và cấp đầu đã được xác minh.

| Phiếu | Tiền, đồng | Cấp thực tế giao lần đầu | Giao | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|
| W01 | 19.000.000 | Trưởng bộ phận | 09:00 | 09:10 |
| W02 | 20.000.000 | Trưởng bộ phận; sau đó sửa cấp | 09:05 | 09:25 |
| W03 | 25.000.000 | Giám đốc | 09:10 | 09:40 |
| W04 | 18.000.000 | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| W05 | 19.000.000 | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |

Định nghĩa đo:

- Tỷ lệ sai cấp lần đầu dùng mẫu số là phiếu hợp lệ, đủ chứng từ, đã xác minh được cấp đầu; tử số là số phiếu trong tập được giao sai R3/R4.
- Khoảng chờ hoàn tất bằng lúc người nhận lần đầu bắt đầu trừ lúc giao lần đầu.
- Phiếu đang mở được xác nhận và phiếu chưa rõ nguồn bắt đầu được báo riêng.

Kết quả:

```text
Sai cấp lần đầu: W02 sai, nên 1/5 = 20%.

Chờ hoàn tất:
  W01 = 10 phút.
  W02 = 20 phút.
  W03 = 30 phút.
  Trung bình = (10 + 20 + 30)/3 = 20 phút.

W04 đang mở 40 phút tại mốc chốt.
W05 chưa xác minh được bắt đầu; không gán 0,
không tự coi đang mở 30 phút.
```

Chưa có thời điểm bắt đầu ở cấp đúng sau khi sửa W02 hoặc mốc phê duyệt cuối. Không dùng 20 phút của W02 làm thời gian đến khi giám đốc bắt đầu. Không có SLA để kết luận tuân thủ.

Các số này gợi câu hỏi về công sức: ai đã phát hiện và sửa W02, có bao nhiêu thao tác, dùng bao nhiêu thời gian thực sự? Chúng chưa cho đáp án.

Không lấy trung bình chờ 20 phút nhân với số phiếu rồi với đơn giá giờ để tuyên bố tiết kiệm lao động. Cũng không lấy 20% nhân tổng chi phí dự án để gọi là chi phí sai cấp. Cần đo công việc và cơ sở tiền tương ứng trước khi quy đổi.

Nếu sau thay đổi sai cấp giảm, có thể giảm việc sửa cấp; nhưng chỉ số tốt hơn chưa chứng minh chi phí đã giảm một mức tiền cụ thể. Hãy giữ riêng dữ liệu chất lượng, công sức và tiền có thể tránh được.

## 13. Kiểm tra độ nhạy và giữ khoảng trống nhìn thấy được

Dùng bảng chi phí chính, có thể kiểm tra một giả định mỗi lần:

| Kịch bản giả lập | Thay đổi so với cơ sở | Ảnh hưởng theo cùng mô hình |
|---|---|---|
| Phí vận hành tăng thêm 2 triệu mỗi năm | Các khoản khác giữ nguyên | Tổng tiền tăng 3 × 2 = 6 triệu, thành 187 triệu |
| Theo dõi nội bộ cần 8 thay vì 4 giờ/tháng | Tiền bên ngoài không đổi theo giả định | Tăng 4 × 12 × 3 = 144 giờ; tổng nội bộ thành 460 giờ |
| Chuyển đi cần 18 thay vì 10 triệu | Các khoản khác giữ nguyên | Tổng tiền tăng 8 triệu, thành 189 triệu |

Ở kịch bản tăng giờ theo dõi, không tự tăng tiền chi thêm nếu giả định vẫn là nhân sự hiện có, không thuê hoặc trả làm thêm. Có thể báo giá trị nguồn lực tăng `144 × 0,2 = 28,8 triệu đồng` theo đơn giá học tập, nhưng phải giữ nhãn quy đổi.

Các kịch bản là phép tính có điều kiện, không phải xác suất hay dự báo. Nếu một biến làm thay đổi nhiều phần khác, cần cập nhật các phần liên quan; không giữ giả định “mọi thứ khác không đổi” khi đã có bằng chứng trái lại.

Một hồ sơ chi phí có ích nên cho thấy khoản nào đã có căn cứ, khoản nào còn phải khảo sát và biến nào có thể làm lựa chọn thay đổi. Khi cập nhật phạm vi, cập nhật cả số lượng, lịch và nguồn của khoản mục. Tổng số chỉ đáng dùng khi người đọc có thể truy lại những phần tạo nên nó và hiểu tiền, công sức cùng cơ hội đang được trình bày theo cách nào.
