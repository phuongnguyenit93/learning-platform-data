# Chuẩn bị tài liệu nền, quy trình, dữ liệu và ví dụ giao dịch

Một buổi khảo sát khó đi sâu nếu mọi người dành phần lớn thời gian tìm lại tài liệu, tranh luận về phiên bản hoặc mô tả những giao dịch khác nhau mà không nhận ra. BA cần chuẩn bị một gói đầu vào đủ rõ để người tham gia cùng xem xét một bối cảnh, đồng thời giữ hiển thị nguồn, phạm vi và giới hạn của từng bằng chứng.

Bài học thuộc chương **Chuẩn bị khảo sát** của module **BUSINESS_ANALYSIS**. Gói chuẩn bị này hỗ trợ khảo sát nhu cầu, mô hình hóa BPMN, quy tắc DMN, phân tích Fit–Gap, đặc tả, nghiệm thu và đối soát SQL. Khi có nhà cung cấp hoặc trao đổi API, cách chuẩn bị nguồn và giao dịch mẫu cũng giúp xác định trách nhiệm và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chọn tài liệu nền theo mục tiêu khảo sát, thay vì thu thập càng nhiều càng tốt.
- Kiểm tra nguồn, phiên bản, hiệu lực, phạm vi và tình trạng xác nhận.
- Chuẩn bị bản mô tả quy trình có phân biệt điều đã biết và câu hỏi mở.
- Tạo bộ dữ liệu cùng ví dụ giao dịch có định danh, ngữ cảnh và giới hạn rõ.
- Tổ chức gói khảo sát để các bên có thể tìm, đối chiếu và phản hồi đúng nội dung.

## 2. Chuẩn bị từ câu hỏi khảo sát

Bắt đầu bằng câu hỏi: “Nhóm cần dùng những đầu vào này để làm rõ điều gì?” Ví dụ, muốn hiểu vì sao phiếu thiếu chứng từ vẫn đi vào hàng chờ thì cần quy tắc tiếp nhận, một luồng thực tế, ví dụ hồ sơ thiếu và dấu vết xử lý. Chỉ có sơ đồ hệ thống hoặc tài liệu giới thiệu sản phẩm sẽ chưa đủ.

| Cần làm rõ | Đầu vào nên chuẩn bị | Kết quả mong muốn từ khảo sát |
|---|---|---|
| Quy tắc và thẩm quyền | Nguồn quy tắc, phân công, ví dụ ranh giới. | Biết điều kiện và ai được xác nhận. |
| Công việc thực tế | Luồng hiện có, hướng dẫn, giao dịch đã đi qua các bước. | Thấy người thực hiện, bàn giao và ngoại lệ. |
| Dữ liệu và chỉ số | Từ điển, mẫu dữ liệu, nguồn sự kiện, công thức dự kiến. | Biết nghĩa, độ đầy đủ và khả năng tính. |
| Khả năng đáp ứng | Nhu cầu, tiêu chí, tình huống trình diễn và bằng chứng của phương án. | Đánh giá phần đáp ứng/thiếu theo cùng căn cứ. |
| Xử lý trao đổi hệ thống | Hợp đồng thông tin, trạng thái, mã định danh và chuỗi sự kiện. | Làm rõ bản gửi lại, sai thứ tự, thiếu và trách nhiệm khôi phục. |

Một tài liệu chỉ nên được đưa vào gói chính khi nó giúp trả lời câu hỏi cụ thể. Tài liệu bổ trợ có thể để ở phần tham chiếu, với chỉ dẫn khi nào cần xem.

## 3. Chuẩn bị tài liệu nền có nguồn và phiên bản

Tài liệu nền có thể gồm mô tả sản phẩm, chính sách, phân công, hướng dẫn thao tác, mẫu biểu, đặc tả hiện có, biên bản quyết định hoặc hợp đồng thông tin. Tùy quyền được giao, BA dùng những nguồn được phép tiếp cận và chỉ đưa phần cần thiết vào hoạt động khảo sát.

### 3.1. Lập danh mục tài liệu

| Trường | Điều cần ghi |
|---|---|
| Mã hoặc tên | Cách tham chiếu ổn định trong câu hỏi và ghi nhận. |
| Chủ sở hữu và nguồn | Ai cung cấp, ai chịu trách nhiệm xác nhận nội dung? |
| Phiên bản và thời điểm | Bản nào đang được dùng; ngày ban hành, cập nhật hoặc nhận. |
| Hiệu lực và phạm vi | Áp dụng cho nhóm giao dịch, đơn vị hoặc thời gian nào? |
| Mục đích sử dụng | Giúp trả lời câu hỏi nào trong đợt khảo sát? |
| Tình trạng | Đã xác nhận, bản nháp, chưa rõ hiệu lực hoặc có mâu thuẫn. |
| Điểm cần xem | Điều khoản, mục hoặc ví dụ người tham gia cần chú ý. |
| Câu hỏi liên quan | Nội dung còn thiếu hoặc cần đối chiếu với thực tế. |

Có thể gắn tên thật vào danh mục khi có nguồn. Nếu chưa biết chủ sở hữu hoặc hiệu lực, ghi rõ là câu hỏi cần xác minh. “Bản mới nhất được gửi cho BA” chưa chắc là bản đang có hiệu lực cho giao dịch lịch sử.

### 3.2. Phân biệt quy định, mô tả thực tế và đề xuất

Một hướng dẫn mô tả điều tổ chức yêu cầu; nhật ký cho thấy sự kiện được ghi nhận; người dùng mô tả cách họ làm; bản thiết kế tương lai nêu cách muốn thay đổi. Những nguồn này có quan hệ nhưng không thể thay thế nhau.

Nếu hướng dẫn yêu cầu trả lại hồ sơ thiếu nhưng người dùng thường gửi thẳng cho người duyệt, đó là khác biệt cần điều tra. BA không sửa bản hiện trạng để giống hướng dẫn, cũng không tự coi thao tác đang diễn ra là quy tắc mới đã được chấp thuận.

### 3.3. Khi có hai bản mâu thuẫn

Giữ dấu vết cả hai nguồn và nêu điểm khác biệt bằng ví dụ. Kiểm tra phạm vi, phiên bản, thời điểm hiệu lực và người có quyền xác nhận. Không chọn bản dễ triển khai hơn làm căn cứ chỉ vì chưa tìm được người quyết định.

Trong gói khảo sát, có thể đưa một bảng so sánh ngắn vào phần cần quyết định. Không cần gửi hai tài liệu dài rồi để người tham gia tự tìm chỗ khác nhau.

## 4. Chuẩn bị quy trình để cùng lần theo giao dịch

Bản quy trình trước khảo sát có thể là mô tả chữ, bảng bước hoặc sơ đồ sơ bộ. Chưa cần vẽ BPMN chi tiết nếu thông tin chưa đủ. Mục đích là giúp mọi người kiểm tra luồng và phát hiện chỗ cần hỏi.

### 4.1. Mô tả tối thiểu cho một bước

| Nội dung | Câu hỏi |
|---|---|
| Điểm kích hoạt | Khi nào công việc bắt đầu? |
| Đầu vào | Có dữ liệu hoặc hồ sơ nào? |
| Người thực hiện | Ai làm và có quyền gì? |
| Điều kiện | Quy tắc nào quyết định kết quả hoặc bước tiếp theo? |
| Công cụ/kênh | Thực hiện trên hệ thống, email, biểu mẫu hay cách khác? |
| Đầu ra và bàn giao | Tạo gì, chuyển cho ai và giữ mã tham chiếu ra sao? |
| Ngoại lệ | Nếu thiếu, sai, gửi lại hoặc gián đoạn thì làm gì? |
| Bằng chứng | Trạng thái, lịch sử hoặc dấu thời gian nào được lưu? |

Đánh dấu những điểm mới là suy đoán, chẳng hạn dùng chú thích “chưa xác minh người kiểm tra”. Một sơ đồ đẹp nhưng giấu khoảng trống làm người đọc dễ tin rằng mọi bước đã được thống nhất.

### 4.2. Chuẩn bị tình huống đi qua từng nhánh

Không chỉ chuẩn bị một giao dịch thành công. Cần chọn tình huống liên quan đến mục tiêu khảo sát:

- Luồng thuận để hiểu đường đi cơ bản.
- Đầu vào sai để hiểu phản hồi và quyền sửa.
- Thiếu hồ sơ để hiểu trả lại, bổ sung và kiểm tra lại.
- Ranh giới quy tắc để phát hiện khác cách hiểu.
- Gửi lại hoặc xử lý lại để hiểu định danh và lịch sử.
- Sự cố trao đổi để hiểu phát hiện, khôi phục và xác nhận sau sửa.

Chọn mẫu có lý do không đồng nghĩa mẫu đại diện cho toàn bộ tần suất vận hành. BA phải phân biệt bộ mẫu để khám phá ngoại lệ với mẫu dùng ước lượng một chỉ số thực tế.

## 5. Chuẩn bị dữ liệu đủ để giải thích, không chỉ đủ để mở file

Một bảng dữ liệu cần ngữ cảnh. Người xem phải biết mỗi dòng đại diện cho phiếu, lượt xử lý, sự kiện hay giao dịch; dữ liệu lấy ở đâu, thời điểm nào và đã biến đổi thế nào.

### 5.1. Thẻ mô tả bộ dữ liệu

```text
Mục tiêu sử dụng:
Nguồn và người cung cấp:
Thời điểm trích xuất hoặc ngày tạo giả lập:
Đơn vị của mỗi dòng:
Khóa định danh và quan hệ với bảng khác:
Phạm vi, điều kiện chọn/lọc:
Đơn vị tiền, định dạng số, múi giờ và nghĩa dấu thời gian:
Các bước làm sạch hoặc biến đổi:
Dữ liệu thiếu, trùng và giới hạn đã biết:
Những kết luận chưa được phép suy ra:
```

Dữ liệu giả lập phải được ghi rõ. Không trình bày một bảng do nhóm tạo để thử quy tắc như bằng chứng lỗi hoặc tần suất trong doanh nghiệp thật.

### 5.2. Chuẩn bị từ điển các trường quan trọng

| Trường ví dụ | Nghĩa cần làm rõ |
|---|---|
| Mã phiếu | Nhận diện phiếu; có giữ khi sửa hoặc gửi lại không? |
| Mã lượt | Nhận diện một lượt xử lý; quan hệ với phiếu ra sao? |
| Số tiền | Đơn vị đồng, giá trị số và cách biểu diễn đầu vào. |
| Tình trạng chứng từ | Ai xác nhận, ở thời điểm nào, theo tiêu chí nào? |
| Cấp được chọn | Cấp tại lần đầu, cấp hiện tại hay cấp cuối? |
| Vào hàng chờ | Sự kiện nào tạo mốc này, gắn với lượt nào? |
| Bắt đầu xử lý | Thao tác hoặc sự kiện nào biểu thị; có khác mở màn hình không? |

Một cột tên “ngày xử lý” chưa đủ để dùng tính chờ. Cần nghĩa sự kiện và mức chính xác thực tế. Tương tự, một trường cấp hiện tại chưa đủ để kết luận cấp được chọn lần đầu.

### 5.3. Giữ nguyên dấu hiệu lỗi cần phân tích

Không tự xóa bản trùng, điền thiếu bằng 0 hoặc làm tròn số tiền có phần lẻ trước khi khảo sát. Những biến đổi đó có thể che hành vi nghiệp vụ cần phát hiện. Nếu cần tạo bản chuẩn hóa để phân tích, giữ bản nguồn và mô tả phép biến đổi, đối chiếu được về dòng gốc.

Khi kiểm tra dữ liệu số tiền, việc đọc định dạng phải rõ: dấu chấm là hàng nghìn hay thập phân, ô rỗng khác 0 thế nào, đơn vị có thống nhất không? Không được làm một số tiền không nguyên trở thành hợp lệ bằng cách tự làm tròn.

## 6. Chuẩn bị một giao dịch mẫu thành hồ sơ có thể lần theo

Một dòng tổng hợp thường chưa đủ cho buổi khảo sát ngoại lệ. Có thể chuẩn bị một hồ sơ giao dịch gồm:

1. Mã tham chiếu và lý do chọn mẫu.
2. Đầu vào ở thời điểm tiếp nhận, không chỉ trạng thái hiện tại.
3. Những bước hoặc sự kiện được ghi nhận theo dòng thời gian.
4. Người hoặc hệ thống thực hiện, cùng dấu thời gian nếu có.
5. Kết quả thực tế và kết quả mong đợi được đặt ở hai phần riêng.
6. Câu hỏi cần người tham gia làm rõ.
7. Nguồn, phần thiếu và giới hạn bằng chứng.

Không điền trước kết quả chưa có căn cứ vào dòng thời gian. Nếu nhật ký chỉ cho thấy “nhận thông điệp”, chưa được tự thêm “đã cập nhật giao dịch”. Có thể đánh dấu bước chưa quan sát được và hỏi nguồn nào sẽ chứng minh nó.

Khi gửi tài liệu trước buổi khảo sát, nên để người tham gia xem dữ kiện trước phần tự đối chiếu. Đáp án quy tắc dùng để kiểm tra cách hiểu, không nên thay cho việc tìm hiểu cách thực tế đang vận hành.

## 7. Tình huống chính: gói chuẩn bị cho khảo sát phiếu chi

### 7.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Dữ kiện chưa cung cấp danh mục chứng từ chi tiết, quyền xác nhận đầy đủ, cơ chế ủy quyền hoặc toàn bộ điều kiện chi. Các mục đó trở thành câu hỏi nếu ảnh hưởng phạm vi; không tự tạo chính sách để hoàn thiện sơ đồ.

### 7.2. Gói khảo sát đề xuất

| Thành phần | Nội dung chuẩn bị | Câu hỏi chính |
|---|---|---|
| Trang bối cảnh | Phạm vi tiếp nhận–chọn cấp và hai kết quả cần đo. | Những ai cần tham gia và đoạn nào đang được phân tích? |
| Bảng quy tắc | Thứ tự số tiền, chứng từ, ngưỡng. | Các bên có hiểu đúng từng điều kiện và ranh giới không? |
| Luồng sơ bộ | Nhận phiếu, kiểm tra, trả lại hoặc định tuyến. | Ai thực hiện, dùng kênh nào, lưu dấu vết gì? |
| Hồ sơ mẫu | Mẫu hợp lệ, sai tiền, thiếu chứng từ, đúng ngưỡng. | Cách thực tế xử lý có khớp quy tắc không? |
| Từ điển và dữ liệu mẫu | Mã phiếu/lượt, số tiền, chứng từ, cấp thực tế, thời gian. | Có đủ nghĩa và dữ liệu để đối soát không? |
| Danh sách câu hỏi | Tiêu chí chứng từ, quyền, gửi lại, nguồn thời gian. | Ai trả lời, ai xác nhận và mốc cần kết quả? |

Đây là danh sách thứ cần chuẩn bị hoặc tìm nguồn, không phải khẳng định mọi tài liệu đã tồn tại trong doanh nghiệp.

### 7.3. Chuẩn bị cách đo

Đề xuất để người sở hữu chỉ số và các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ liên tục hay giờ làm việc, lượt gửi lại, dữ liệu thiếu và cách báo cáo lượt còn chờ. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận và phải theo dõi riêng. Mẫu số bằng 0 thì báo không có tập phiếu để tính, không tự coi là 0%.

Thiếu thời điểm bắt đầu xử lý thì chưa đo được chờ theo công thức này. Không thay bằng thời điểm quyết định cuối mà giữ cùng tên chỉ số; khoảng đó có thể gồm cả xử lý.

## 8. Bài thực hành: chuẩn bị bộ ví dụ để khảo sát

### 8.1. Đề và dữ liệu giả lập

Dùng quy tắc mục 7. Bộ sau được tạo riêng cho bài, không phải trích xuất vận hành. Mỗi dòng là một phiếu và lần định tuyến đầu, nếu có. Bốn phiếu đủ điều kiện đều có đúng một lượt vào hàng chờ đã bắt đầu xử lý; thời điểm cùng ngày giả lập D0, tính theo phút liên tục. Không có lượt đang mở trong tập bốn lượt này.

| Phiếu | Số tiền (đồng) | Chứng từ | Cấp thực tế lần đầu | Vào hàng chờ | Bắt đầu xử lý |
|---|---:|---|---|---|---|
| T01 | 0 | Đủ | Chưa chọn | — | — |
| T02 | -100.000 | Đủ | Chưa chọn | — | — |
| T03 | 1.000.000,5 | Đủ | Chưa chọn | — | — |
| T04 | 25.000.000 | Thiếu | Giám đốc | 09:00 | 09:10 |
| T05 | 8.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| T06 | 20.000.000 | Đủ | Giám đốc | 09:10 | 09:30 |
| T07 | 19.999.999 | Đủ | Giám đốc | 09:20 | 09:50 |
| T08 | 30.000.000 | Đủ | Giám đốc | 09:30 | 09:50 |

Trong bảng, dấu chấm phân tách hàng nghìn; dấu phẩy biểu thị phần thập phân. T03 không phải số tiền nguyên. “Cấp thực tế” có thể sai, không phải đáp án. Dấu “—” nghĩa không có lượt định tuyến trong mẫu, không phải thời gian chờ bằng 0. Với T04, nhật ký giả lập cố ý ghi hành vi trái điều kiện để người học phát hiện.

Yêu cầu:

1. Viết thẻ mô tả dữ liệu, bao gồm đơn vị dòng, phạm vi, nghĩa thời gian và giới hạn kết luận.
2. Xác định kết quả đúng của từng phiếu, tách sai cấp với vi phạm tiếp nhận.
3. Chọn bốn phiếu cho gói khảo sát chính, giải thích nhánh hoặc ranh giới mỗi phiếu giúp làm rõ. Những ca còn lại có thể giữ ở phần bổ trợ.
4. Viết năm câu hỏi dành cho nghiệp vụ và kỹ thuật/dữ liệu, phân biệt nguồn trả lời và người có quyền xác nhận.
5. Tính sai cấp lần đầu và chờ trung bình trong tập phiếu đủ điều kiện theo định nghĩa đã cho.
6. Nêu ba điều chưa thể kết luận từ bộ giả lập.

### 8.2. Tự đối chiếu

Thẻ dữ liệu cần nói đây là bộ giả lập phục vụ khảo sát cách hiểu và tính thử; một dòng là phiếu và lần định tuyến đầu; bốn lượt đủ điều kiện đã bắt đầu xử lý, không có lượt mở; mốc cùng D0 theo phút liên tục. Không được gọi tỷ lệ của bộ này là hiện trạng toàn tổ chức. Cũng chưa có hồ sơ chứng từ thật, nguồn quy tắc chi tiết hoặc nguyên nhân hành vi thực tế.

| Phiếu | Kết quả đúng | Đối chiếu với dữ liệu giả lập |
|---|---|---|
| T01 | Không hợp lệ, chưa chọn cấp. | Số tiền bằng 0; việc chưa chọn cấp phù hợp điều kiện. |
| T02 | Không hợp lệ, chưa chọn cấp. | Số âm; việc chưa chọn cấp phù hợp điều kiện. |
| T03 | Không hợp lệ, chưa chọn cấp. | Có phần lẻ; không tự làm tròn. |
| T04 | Trả lại bổ sung, chưa chọn cấp. | Vi phạm tiếp nhận vì đã chuyển giám đốc khi thiếu chứng từ. |
| T05 | Trưởng bộ phận. | Đúng cấp. |
| T06 | Giám đốc. | Đúng tại mốc từ 20 triệu đồng. |
| T07 | Trưởng bộ phận. | Sai cấp vì thực tế chọn giám đốc. |
| T08 | Giám đốc. | Đúng cấp. |

Một cách chọn bốn mẫu chính là T03, T04, T06 và T07. Chúng làm rõ tiền không nguyên, thiếu chứng từ trước định tuyến, đúng ngưỡng và sát dưới ngưỡng. T01–T02 bổ sung ca không dương; T05 và T08 bổ sung luồng thuận. Không có một bộ bốn duy nhất đúng; lựa chọn phải bao phủ câu hỏi của phiên và nói rõ phần chưa bao phủ.

Năm câu hỏi có thể là:

1. Tiêu chí nào cho phép đánh dấu chứng từ đủ, ai xác nhận và căn cứ nào? Hỏi người kiểm tra để hiểu thực tế, rồi xác nhận với chủ quy tắc đủ quyền.
2. T04 đi qua bước nào để bị chọn cấp trước khi đủ? Dùng người thực hiện, kỹ thuật và nhật ký để tìm hiểu, không tự quy nguyên nhân.
3. Khi tiền không hợp lệ, người gửi nhận phản hồi gì và sửa ở đâu? Hỏi người gửi và chủ hệ thống.
4. Cấp lần đầu và cấp hiện tại có lưu tách biệt không, quan hệ phiếu–lượt ra sao? Kiểm tra với kỹ thuật/dữ liệu bằng mẫu.
5. Mốc bắt đầu xử lý được tạo bởi sự kiện nào, có khác mở màn hình không? Kỹ thuật xác nhận nguồn, chủ chỉ số xác nhận nghĩa đo.

Bốn phiếu đủ điều kiện là T05–T08. Một phiếu sai cấp:

```text
Tỷ lệ sai cấp lần đầu = 1 / 4 × 100% = 25%
Thời gian chờ T05–T08 = 10, 20, 30, 20 phút
Chờ trung bình = (10 + 20 + 30 + 20) / 4 = 20 phút
```

T04 không được cộng vào tử số sai cấp rồi giữ mẫu số bốn; đó là một vi phạm điều kiện tiếp nhận ghi riêng. Thời gian T04 cũng không thuộc trung bình đã định nghĩa cho các phiếu đủ điều kiện.

Chưa thể kết luận tỷ lệ sai cấp thật của doanh nghiệp, nguyên nhân chính hoặc mức giảm có thể đạt sau thay đổi. Chưa có dữ liệu chi phí để quy đổi thành lợi ích tài chính. Bộ giả lập giúp kiểm tra cách hiểu và cách tính; khảo sát vận hành cần nguồn và mẫu phù hợp khác.

## 9. Chuẩn bị dữ liệu theo đặc điểm của tình huống khác

### 9.1. Hoàn tiền có bản gửi lại

Tình huống độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Gói mẫu cần phân biệt đơn hàng, yêu cầu nghiệp vụ, lần nhận thông điệp và giao dịch hoàn đã ghi nhận.

Có thể gán mã giả lập riêng trong bộ chuẩn bị, chẳng hạn yêu cầu R-A cho 300.000 đồng, R-B cho 200.000 đồng; hai lần nhận R-B vẫn tham chiếu cùng một yêu cầu. Các mã này chỉ là nhãn học tập, không phải dữ kiện từ hệ thống thực. Cần giữ bản gửi lại trong dữ liệu để xem cách nhận diện và tác động.

Đặt dữ kiện đầu vào trước phần tự đối chiếu. Nếu hai lần hoàn hợp lệ hoàn tất và bản gửi lại không tạo giao dịch mới, tổng hoàn là 500.000 đồng, số tiền còn lại 400.000 đồng. Không đếm ba lần nhận như ba lần hoàn; cũng không tự gọi số tiền còn lại là lợi nhuận khi chưa có chi phí hoặc căn cứ ghi nhận.

### 9.2. Fit–Gap hai phương án CRM

Chuẩn bị nhu cầu đã xác định, tiêu chí, cùng bộ tình huống và bằng chứng cho hai phương án. Ghi rõ phần nào có sẵn, cần cấu hình, tích hợp, tùy biến hoặc chưa được kiểm chứng theo quy ước của bài.

Một tài liệu quảng bá chưa chứng minh khả năng xử lý một ngoại lệ. Nếu thiếu bằng chứng, ghi điều cần kiểm tra; không tự đổi thành kết luận chắc chắn đáp ứng hoặc không đáp ứng.

### 9.3. Ba hồ sơ nhà cung cấp

Đây là bộ dữ liệu độc lập với Fit–Gap. Chuẩn bị hồ sơ theo từng nhà cung cấp, danh sách điều kiện bắt buộc và nguồn bằng chứng. Bên chưa chứng minh đủ điều kiện phải bị loại trước khi chấm điểm.

Gói chuẩn bị cần tách bằng chứng xét điều kiện với bảng chấm nhóm đã đủ điều kiện. Không lấy hai CRM làm hai trong ba nhà cung cấp, không dùng điểm cao để che điều kiện bắt buộc còn thiếu. Nếu có quy trình bổ sung bằng chứng, phải nêu đúng cơ chế và quyền đã được thống nhất.

### 9.4. API giao hàng

Chuẩn bị chuỗi sự kiện theo mã vận đơn và mã sự kiện, gồm dữ liệu nhận và nguồn kỳ vọng. Tách thời điểm sự kiện xảy ra, gửi, nhận và xử lý nếu nguồn có; chưa có thì ghi là thiếu, không tự điền từ thứ tự dòng.

Giữ thứ tự nhận ban đầu để khảo sát sự kiện sai thứ tự; giữ bản gửi lại để kiểm tra trùng; dùng nguồn kỳ vọng cùng điều kiện chờ để đánh giá thất lạc. Chỉ sắp xếp lại rồi xóa trùng có thể làm mất bằng chứng về cách hệ thống phải ứng xử. Cần đầu mối hai phía, chủ quy tắc trạng thái và vận hành khôi phục tham gia phần liên quan.

## 10. Đóng gói và kiểm tra trước phiên

Một gói gọn có thể được tổ chức theo thứ tự: trang mục tiêu/phạm vi, danh mục nguồn, luồng sơ bộ, quy tắc, ví dụ, thẻ dữ liệu, câu hỏi và phần tham chiếu. Nêu rõ người tham gia cần đọc phần nào trước, cần mang nguồn gì và cần xác nhận nội dung nào.

Trước phiên, BA kiểm tra các điểm thực dụng:

- Liên kết và file mở được, người tham gia có quyền xem đúng nội dung cần thiết.
- Phiên bản, đơn vị số tiền và nghĩa thời gian được ghi rõ.
- Mã giao dịch, phiếu, lượt và sự kiện dùng nhất quán.
- Dữ kiện giả lập được phân biệt với trích xuất thực tế.
- Kết quả thực tế, kết quả mong đợi và câu hỏi không bị trộn.
- Có tình huống ranh giới và ngoại lệ liên quan đến mục tiêu.
- Những phần chưa có bằng chứng được ghi rõ cùng đầu mối cần hỏi.

Gói chuẩn bị không cần chứng minh mọi câu trả lời đã có trước khảo sát. Nó cần giúp người tham gia đi vào đúng vấn đề và tạo được kết quả dùng cho bước tiếp theo. Trong hồ sơ năng lực BA, có thể lưu một bộ nguồn đã ghi xuất xứ, hồ sơ giao dịch mẫu và ví dụ khoảng trống được phát hiện nhờ chuẩn bị. Giá trị nằm ở khả năng làm cuộc trao đổi có căn cứ và truy lại được, không chỉ ở số lượng tài liệu thu thập.