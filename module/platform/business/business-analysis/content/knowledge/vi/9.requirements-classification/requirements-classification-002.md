# Phân biệt yêu cầu chức năng và phi chức năng của giải pháp

Một giải pháp có thể phân cấp đúng nhưng phản hồi quá chậm để dùng trong công việc. Nó cũng có thể phản hồi rất nhanh nhưng chuyển phiếu sai thẩm quyền. BA cần mô tả cả hành vi giải pháp phải thực hiện và chất lượng cùng giới hạn mà hành vi đó phải đáp ứng.

Yêu cầu chức năng thường tập trung vào **giải pháp làm gì, với đầu vào và điều kiện nào**. Yêu cầu phi chức năng thường tập trung vào **thuộc tính chất lượng hoặc ràng buộc áp dụng cho việc thực hiện và sử dụng giải pháp**. Hai nhóm bổ sung cho nhau và cần được liên kết để kiểm tra đúng kết quả trong đúng điều kiện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt yêu cầu chức năng, yêu cầu phi chức năng, quy tắc nghiệp vụ và mục tiêu kết quả.
- Nhận diện yêu cầu gộp nhiều ý và tách thành phần có thể kiểm tra.
- Viết hành vi cùng điều kiện, đầu vào, kết quả và ngoại lệ rõ ràng.
- Viết thuộc tính chất lượng có phạm vi, điều kiện, mức đo và phương pháp xác minh.
- Tránh các cách phân loại theo từ khóa như coi mọi API, bảo mật hoặc chống trùng đều là phi chức năng.

## 1. Hai loại yêu cầu giải pháp

| Loại | Câu hỏi chính | Ví dụ |
|---|---|---|
| Chức năng | Giải pháp phải thực hiện hành vi hoặc xử lý thông tin nào? | Chỉ phân cấp sau khi số tiền hợp lệ và đủ chứng từ. |
| Phi chức năng | Giải pháp phải có chất lượng, giới hạn hoặc điều kiện sử dụng nào? | Thời gian phản hồi của thao tác phân cấp phải đáp ứng mức đã chốt dưới tải xác định. |

Một yêu cầu chức năng có thể bao gồm đầu vào, kiểm tra, xử lý, trạng thái, đầu ra, giao tiếp và phản ứng khi có lỗi. Nó không chỉ là màn hình hoặc nút bấm.

Một yêu cầu phi chức năng có thể liên quan đến hiệu năng, khả năng sẵn sàng, bảo vệ thông tin, khả năng sử dụng, khả năng tiếp cận, tính tương thích, khả năng vận hành hoặc ràng buộc triển khai. Nó không chỉ là câu “hệ thống phải nhanh, an toàn và dễ dùng”.

Ranh giới cách đặt tên có thể khác giữa tổ chức. Nếu nhóm chưa thống nhất, cần làm rõ mục đích, nội dung và cách kiểm tra hơn là tranh luận nhãn. Việc phân loại chỉ có ích khi giúp phân tích đầy đủ, giao trách nhiệm và chọn bằng chứng phù hợp.

## 2. Phân biệt với quy tắc và mục tiêu nghiệp vụ

| Nội dung | Cấp câu hỏi | Ví dụ |
|---|---|---|
| Mục tiêu nghiệp vụ | Vì sao thay đổi, kết quả hoạt động cần đạt là gì? | Giảm thời gian chờ duyệt trong phạm vi và kỳ đã thống nhất. |
| Quy tắc nghiệp vụ | Điều kiện, chính sách hoặc giới hạn nào phải giữ? | Từ 20 triệu đồng do giám đốc duyệt khi phiếu đủ điều kiện. |
| Yêu cầu chức năng | Giải pháp thực thi điều kiện đó thế nào ở mức hành vi? | Với phiếu hợp lệ đủ chứng từ từ 20 triệu đồng, phân công đến giám đốc. |
| Yêu cầu phi chức năng | Hành vi giải pháp phải có chất lượng hoặc ràng buộc nào? | Việc phân cấp đáp ứng chỉ tiêu phản hồi trong điều kiện tải được xác định. |
| Lựa chọn thiết kế | Dùng cách hiện thực hóa nào? | Cấu trúc cơ sở dữ liệu hoặc thành phần kỹ thuật được lựa chọn. |

Quy tắc không chỉ tồn tại khi có phần mềm. Tổ chức có thể áp dụng bằng người và biểu mẫu. Yêu cầu chức năng diễn đạt phần trách nhiệm giao cho giải pháp để hỗ trợ hoặc thực thi quy tắc.

Một lựa chọn công nghệ có thể trở thành ràng buộc giải pháp khi có căn cứ được xác nhận, nhưng không nên viết mọi sở thích thiết kế thành yêu cầu bắt buộc. Cần biết nguồn, lý do và thẩm quyền, nhất là khi nó giới hạn phương án.

### Tốc độ nghiệp vụ khác tốc độ phản hồi phần mềm

“Người duyệt bắt đầu xem xét trong một giờ” liên quan hành vi vận hành, tải và phân công. “Phần mềm trả kết quả phân cấp trong hai giây” liên quan phản hồi của một chức năng dưới điều kiện nhất định. Phần mềm nhanh hơn không tự làm người duyệt có thời gian xử lý sớm hơn.

BA cần liên kết nhưng không đánh đồng hai loại. Nếu nhu cầu là giảm chờ hàng đợi, chỉ nghiệm thu tốc độ màn hình chưa đủ chứng minh kết quả đã đạt.

## 3. Viết yêu cầu chức năng có thể quan sát và kiểm tra

Một khung thường dùng:

```text
Mã và mục đích:
Vai trò hoặc nguồn khởi tạo:
Điều kiện trước, trạng thái và dữ liệu đầu vào:
Khi/sự kiện kích hoạt:
Hành vi phải thực hiện:
Kết quả đầu ra, trạng thái hoặc dữ liệu thay đổi:
Hành vi khi dữ liệu không hợp lệ/thiếu hoặc có ngoại lệ:
Quy tắc liên quan:
Ví dụ và tiêu chí chấp nhận:
```

Không phải yêu cầu nào cũng cần tất cả trường, nhưng phải đủ để tránh những cách thực hiện sai có thể dự đoán được.

| Yêu cầu mơ hồ | Cách làm rõ |
|---|---|
| Hệ thống xử lý phiếu. | Nêu bước kiểm tra, điều kiện đi tiếp, trả lại và phân cấp. |
| Hệ thống có API. | Nêu bên gửi/nhận, dữ liệu, điều kiện gọi, kết quả và ngoại lệ cần bảo vệ. |
| Hệ thống không hoàn trùng. | Nêu định danh yêu cầu nghiệp vụ, bản gửi lại và kết quả tiền phải giữ; phân tích thêm xử lý đồng thời. |
| Hệ thống ghi log. | Nêu sự kiện nào, dữ liệu liên kết, mục đích đối chiếu và quyền xem phù hợp. |

Đầu ra không chỉ là thông báo. Có thể là không tạo phân công, không tạo thêm khoản hoàn, giữ lịch sử hoặc phát một sự kiện cần thiết. Những hành vi “không được xảy ra” cũng phải có cách kiểm chứng trong tình huống cụ thể.

## 4. Viết yêu cầu phi chức năng có điều kiện đo

Một khung hữu ích:

```text
Thuộc tính và mục đích:
Chức năng/đối tượng áp dụng:
Điều kiện: tải, dữ liệu, môi trường, vai trò, thời gian hoặc phạm vi:
Dấu hiệu và đơn vị đo:
Mức mục tiêu hoặc giới hạn:
Điểm bắt đầu/kết thúc, cách chọn mẫu và ngoại lệ:
Cách xác minh, nguồn bằng chứng:
Người xác nhận mức và người chịu trách nhiệm kiểm tra:
```

| Câu chung | Điều cần bổ sung |
|---|---|
| Phản hồi nhanh. | Thao tác nào, từ mốc nào đến mốc nào, tải bao nhiêu, dữ liệu nào, mức đạt và cách tính? |
| Luôn sẵn sàng. | Phạm vi dịch vụ, kỳ đo, định nghĩa sẵn sàng, gián đoạn nào được tính và mức mục tiêu? |
| Dễ dùng. | Nhóm nào, nhiệm vụ nào, mức hỗ trợ, dấu hiệu hoàn thành, lỗi và công sức? |
| An toàn. | Tài sản và rủi ro nào, ai được làm gì, dữ liệu nào được bảo vệ, bằng chứng kiểm tra? |
| Dễ bảo trì. | Loại thay đổi nào, bối cảnh nào, trách nhiệm, giới hạn và cách đánh giá? |

Không phải mọi chất lượng đều được mô tả tốt bằng một con số duy nhất. Quan sát nhiệm vụ có cấu trúc, rà soát phân quyền hoặc kiểm tra cấu hình có thể là bằng chứng phù hợp. Tuy nhiên, cần tiêu chí rõ hơn cảm nhận “có vẻ tốt”.

### Ví dụ hiệu năng hoàn toàn giả lập

> Trong lô kiểm tra 20 yêu cầu phân cấp hợp lệ, đủ chứng từ, gửi theo cấu hình tải và môi trường đã ghi trong kế hoạch, ít nhất 95% yêu cầu phải nhận kết quả phân cấp đúng và thành công trong không quá hai giây, tính từ khi bên gọi gửi đến khi nhận đủ phản hồi.

Đây là mức đề xuất để luyện cách viết, không phải yêu cầu mặc định của mô-đun hoặc mức nên áp dụng cho mọi hệ thống. Khi làm thật, cần chốt tải, kích thước dữ liệu, điều kiện mạng, cách chạy và tính phù hợp của mức mục tiêu.

Trong định nghĩa này, phản hồi lỗi nhanh không được tính đạt. Kết quả sai cấp trả trong một giây cũng không đạt tiêu chí “đúng và thành công”. Nếu đo thời gian của phản hồi thành công riêng, phải báo tỷ lệ lỗi riêng để không che thất bại bằng tốc độ.

Lô 20 chỉ kiểm tra theo kế hoạch giả lập, không tự chứng minh khả năng ở mọi tải hoặc thời gian vận hành dài. Bằng chứng phải giữ phạm vi.

## 5. Tránh phân loại theo từ khóa

### Bảo mật có cả hành vi và thuộc tính

“Người không có quyền không được xem chi tiết phiếu” cần hành vi kiểm tra quyền, phản hồi và giới hạn dữ liệu. Nó có thể được nhóm vào yêu cầu bảo mật, đồng thời có các yêu cầu chức năng thực thi cụ thể.

“Thông tin nhạy cảm được bảo vệ theo ràng buộc đã xác nhận” cần làm rõ loại thông tin, nơi lưu/truyền, quyền, công cụ và cách kiểm tra. Chỉ ghi “bảo mật cao” không đủ để thiết kế hoặc nghiệm thu.

Không cần buộc mọi câu bảo mật vào một cột duy nhất. Có thể có một yêu cầu chất lượng/ràng buộc tổng quát và các yêu cầu chức năng dẫn xuất liên kết.

### Tích hợp không tự là phi chức năng

Nhận thông báo giao hàng, phản hồi trạng thái hoặc tra cứu kết quả là các hành vi. Thời gian phản hồi, khả năng sẵn sàng hoặc giới hạn tương thích là các thuộc tính/ràng buộc liên quan.

### Chống thực hiện trùng có nội dung chức năng

Với đơn hàng **900.000 đồng**, có hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Nếu cả hai yêu cầu độc lập đã thành công và bản gửi lại không tạo khoản hoàn mới, tổng hoàn phải là **500.000 đồng**, phần giá trị chưa hoàn **400.000 đồng**.

Hành vi “gửi lại cùng yêu cầu không tạo thêm khoản hoàn” là yêu cầu xử lý có kết quả nghiệp vụ rõ. Không chỉ gắn nhãn “độ tin cậy” rồi bỏ định danh, kết quả tiền và ngoại lệ. Thiết kế kỹ thuật bảo vệ hành vi, kể cả gửi đồng thời, cần được phân tích tiếp.

### Nhật ký và khả năng vận hành cũng cần tách

“Ghi mã phiếu, cấp phân đầu và thời điểm giao” là hành vi thu thập thông tin. Thời hạn lưu, mức truy cập, khả năng truy xuất hoặc giới hạn sử dụng là những ràng buộc cần xác nhận riêng. Không tự đặt thời hạn hoặc quyền cho mọi tổ chức.

## 6. Tình huống: hai lớp yêu cầu của luồng duyệt phiếu

### 6.1. Quy tắc bắt buộc

Dữ liệu giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Số tiền 0, âm hoặc có phần lẻ không hợp lệ; không tự làm tròn để tiếp tục. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân cấp không tự chấp thuận khoản chi.

### 6.2. Các yêu cầu chức năng dẫn xuất

| Mã minh họa | Hành vi |
|---|---|
| FR-01 | Khi tiếp nhận phiếu, kiểm tra trước tiên số tiền là số nguyên dương; nếu không đạt, báo không hợp lệ và chưa tạo phân công. |
| FR-02 | Khi tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung và chưa chọn cấp duyệt. |
| FR-03 | Chỉ với phiếu vượt qua hai bước trên, dưới 20 triệu phân trưởng bộ phận, từ 20 triệu phân giám đốc. |
| FR-04 | Ghi dữ liệu cần thiết để đối chiếu lần phân đầu cùng thời điểm giao; ghi nhận mốc bắt đầu xem xét đúng ý nghĩa từ nguồn được xác nhận. |
| FR-05 | Cung cấp dữ liệu/phép tính chờ và sai cấp theo định nghĩa, phạm vi cùng quyền xem đã chốt. |

FR-04, FR-05 cần chi tiết dữ liệu, nguồn, quyền và cách xử lý thiếu. Bảng không tự quyết kiến trúc hoặc tên trường, nhưng làm rõ trách nhiệm của giải pháp cần được phân tích.

### 6.3. Thuộc tính chất lượng/ràng buộc cần khảo sát

- Khả năng phản hồi của tiếp nhận và phân cấp trong tải dự kiến.
- Khả năng người ít dùng hiểu thông báo và biết việc cần làm tiếp.
- Quyền xem dữ liệu, giới hạn chia sẻ và bảo vệ thông tin theo phạm vi áp dụng.
- Khả năng tra cứu dấu vết và vận hành khi có sự cố.
- Điều kiện sẵn sàng, khôi phục hoặc tương thích nếu chúng liên quan nhu cầu.

Các mục là câu hỏi để làm rõ, chưa có mức bắt buộc ngoài dữ kiện đã nêu. BA không tự thêm con số hiệu năng, thời hạn giữ hoặc cơ chế khôi phục vào chính sách của bài.

### 6.4. Liên kết tiêu chí với bằng chứng

| Hành vi/thuộc tính | Bằng chứng phù hợp trong phạm vi |
|---|---|
| Chặn tiền không hợp lệ. | Ca 0, âm, phần lẻ; kiểm tra các kênh liên quan, không chỉ hình thức nhập trên giao diện. |
| Chặn thiếu chứng từ trước phân cấp. | Ca 25 triệu thiếu chứng từ, xác nhận không phát sinh phân công. |
| Đúng ngưỡng. | Ca 19.999.999 và 20.000.000 đủ chứng từ, kết quả khác cấp đúng. |
| Phản hồi theo mức đã chốt. | Kết quả đo đúng môi trường, tải, dữ liệu, mốc, tỷ lệ thành công cùng lỗi. |
| Hiểu được thông báo. | Quan sát người thuộc nhóm phù hợp xác định đúng việc cần làm, theo tiêu chí trước thử. |
| Quyền truy cập đúng. | Kiểm tra vai trò, trạng thái và dữ liệu được xem/thao tác theo ma trận được xác nhận. |

Một ca đúng chức năng không chứng minh hiệu năng; một lần đo nhanh không chứng minh phân quyền đúng. Cần chọn bằng chứng theo khẳng định đang kiểm tra.

## 7. Nối yêu cầu giải pháp với kết quả sau sử dụng

Trong tình huống, có thể định nghĩa:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc có quyết định gồm cả xử lý, không thay cho bắt đầu xem xét.

Yêu cầu ghi mốc và tính chỉ số là yêu cầu chức năng. Mong muốn thời gian chờ vận hành giảm là kết quả nghiệp vụ; nó còn chịu tải, năng lực và cách làm của người duyệt. Chỉ tiêu phản hồi phần mềm là thuộc tính chất lượng liên quan nhưng không thay hai loại trên.

Việc phân loại giúp giữ đủ ba cấp: giải pháp hành động đúng, chất lượng sử dụng phù hợp và kết quả thực tế có ích. Không cấp nào tự chứng minh các cấp còn lại.

## 8. Bài thực hành: phân loại và tách yêu cầu gộp

### Đề bài

Dùng quy tắc tại mục 6. Các phát biểu sau là dữ liệu giả lập; mức chất lượng chưa được xác nhận thì vẫn là đề xuất cần làm rõ.

| Mã | Phát biểu |
|---|---|
| R1 | Giảm thời gian chờ của phiếu đủ điều kiện từ mức nền 150 xuống không quá 60 phút trong đợt thử đã xác định. |
| R2 | Giải pháp kiểm tra số tiền nguyên dương trước các bước tiếp; không hợp lệ thì báo lỗi và chưa phân cấp. |
| R3 | Số tiền hợp lệ nhưng thiếu chứng từ phải được trả bổ sung trước khi chọn cấp. |
| R4 | Với phiếu hợp lệ đủ chứng từ, dưới 20 triệu đến trưởng bộ phận, từ 20 triệu đến giám đốc. |
| R5 | Ghi lần phân đầu, thời điểm giao và mốc bắt đầu xem xét đúng ý nghĩa. |
| R6 | Phần mềm phải nhanh, an toàn, dễ dùng và luôn sẵn sàng. |
| R7 | Người không có quyền theo ma trận được xác nhận không được nhận dữ liệu chi tiết phiếu khi yêu cầu xem. |
| R8 | Nhận sự kiện giao hàng, đối soát theo mã vận đơn và mã sự kiện; xử lý trùng, sai thứ tự hoặc thiếu theo quy tắc được xác nhận. |
| R9 | Lưu trữ mọi thông tin mãi mãi trong cơ sở dữ liệu do một thành viên thích dùng. Chưa có căn cứ nghiệp vụ hoặc quyết định ràng buộc. |
| R10 | Khi gửi lại cùng yêu cầu hoàn 200.000 đồng của đơn 900.000 đồng đã có lần hoàn độc lập 300.000 đồng, không tạo khoản hoàn mới. Hai yêu cầu đều đã thành công. |
| R11 | Trong lô 20 yêu cầu đủ điều kiện của kế hoạch kiểm tra giả lập, ít nhất 95% nhận kết quả đúng, thành công trong không quá hai giây. Môi trường, tải và cách đo cần được chốt trước chạy. |
| R12 | Chức năng phân cấp phải đúng, trả trong hai giây và giảm một nửa mọi thời gian chờ của người dùng. |

Kết quả minh họa riêng cho R11, sau khi điều kiện đo của lô được xác nhận: **18 yêu cầu đúng, thành công trong không quá hai giây; một yêu cầu đúng, thành công nhưng mất ba giây; một yêu cầu lỗi sau 0,1 giây**. Các nhóm không trùng nhau, tổng 20. Không có dữ liệu cho tải khác hoặc vận hành dài hạn.

Thực hiện:

1. Phân loại R1–R12 theo nội dung; chỉ ra phần cần tách, chưa đủ rõ hoặc chưa có căn cứ làm ràng buộc.
2. Viết lại R6 thành các câu hỏi làm rõ thay vì tự đặt mọi mức chất lượng.
3. Tách R12 thành hành vi chức năng, thuộc tính chất lượng và mục tiêu nghiệp vụ; nêu dữ kiện còn thiếu.
4. Tính kết quả R11; giải thích vì sao lỗi nhanh không được tính đạt và lô này chứng minh đến đâu.
5. Nêu kết quả tiền đúng của R10 và điểm cần đặc tả thêm để bảo vệ khi gửi lại.
6. Viết bộ kiểm tra ngắn cho R2–R4, gồm thứ tự, chứng từ và ngưỡng; không chỉ thử một ca thành công.

Hãy tự làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phân loại theo nội dung**

R1 là mục tiêu kết quả nghiệp vụ, chưa phải tốc độ phản hồi phần mềm. R2–R5 là hành vi chức năng dẫn xuất từ quy tắc và nhu cầu đo. R3, R4 đồng thời mang nội dung quy tắc; nếu viết ở bộ yêu cầu giải pháp, cần rõ phần hệ thống thực thi.

R6 là tập mong muốn chất lượng quá chung, phải tách và làm rõ. R7 là hành vi kiểm soát quyền, liên kết nhóm yêu cầu bảo mật; không chỉ ghi “phi chức năng” rồi bỏ hành vi cụ thể. R8 có các chức năng tích hợp, cần đặc tả xử lý cùng dữ liệu; không tự thành phi chức năng vì có API/sự kiện.

R9 là đề xuất thiết kế và ràng buộc lưu giữ chưa có căn cứ; không được tự chấp thuận giữ mọi thông tin mãi mãi hoặc buộc công nghệ theo sở thích. Cần hỏi mục đích, loại dữ liệu, quyền, thời hạn và thẩm quyền phù hợp.

R10 có hành vi chống thực hiện hoàn trùng, cần định danh cùng trạng thái; nó liên quan chất lượng độ tin cậy nhưng không thể bỏ yêu cầu chức năng. R11 là tiêu chí chất lượng phản hồi gắn đúng/thành công, cần điều kiện đo đã chốt và giữ phạm vi. R12 trộn ba cấp, nhiều thuật ngữ thiếu phạm vi.

**2. Làm rõ R6**

Hỏi thao tác nào cần nhanh, tải/môi trường/dữ liệu ra sao, mốc và mức nào phù hợp; dữ liệu/tài sản nào cần bảo vệ, vai trò được làm gì; nhóm nào cần hoàn thành nhiệm vụ nào với mức hỗ trợ nào; dịch vụ cần sẵn sàng trong khoảng nào, cách tính gián đoạn và nguồn đo là gì. Người có thẩm quyền cần xác nhận mức cùng đánh đổi.

Chưa có căn cứ đặt tất cả thao tác hai giây, mọi nhiệm vụ không hỗ trợ hoặc dịch vụ tuyệt đối không bao giờ gián đoạn. Có thể đề xuất để thảo luận, nhưng phải giữ nhãn đề xuất cùng điều kiện.

**3. Tách R12**

Hành vi chức năng là phân cấp đúng sau kiểm tra tiền/chứng từ và theo ngưỡng. Thuộc tính chất lượng là phản hồi trong mức thời gian với tải, dữ liệu, môi trường và cách đếm rõ. Mục tiêu nghiệp vụ là giảm một phần thời gian của người dùng; cần xác định đoạn thời gian, mức nền, phạm vi, thời hạn và trách nhiệm.

“Một nửa mọi thời gian chờ” chưa đủ rõ và chưa có căn cứ nhân quả. Không lấy việc phản hồi dưới hai giây để nghiệm thu rằng hàng đợi người duyệt chắc chắn giảm một nửa.

**4. Kết quả R11**

```text
Yêu cầu vừa đúng, thành công, vừa không quá hai giây = 18
Tổng yêu cầu trong lô = 20
Tỷ lệ đạt = 18 / 20 × 100 = 90%
Mức yêu cầu = ít nhất 95%, tương đương ít nhất 19/20 trong lô này
Kết luận: không đạt tiêu chí của lô.
```

Yêu cầu ba giây không đạt thời gian; yêu cầu lỗi 0,1 giây không đạt đúng/thành công. Nếu đếm mọi phản hồi nhanh sẽ thành 19/20 và báo đạt sai với định nghĩa đã cho.

Lô này cho kết luận theo điều kiện đã xác nhận và dữ liệu mẫu, không chứng minh mọi tải đều thất bại hoặc thành công. Cần xem nguyên nhân, sửa phù hợp và kiểm tra lại theo kế hoạch; không đổi mẫu số sau khi biết kết quả.

**5. Hoàn tiền và gửi lại**

Hai yêu cầu độc lập thành công là 300.000 và 200.000 đồng, tổng hoàn 500.000 đồng; phần giá trị đơn hàng chưa hoàn 400.000 đồng. Bản gửi lại không cộng thêm 200.000 đồng.

Cần làm rõ mã yêu cầu và phạm vi duy nhất, cách nhận diện gửi lại, xử lý khi kết quả chưa rõ, dữ liệu cùng mã xung đột hoặc gửi đồng thời, nguồn xác nhận thành công và đối soát. Không khử trùng chỉ bằng số tiền; không mặc định mỗi thông điệp là một yêu cầu mới.

**6. Bộ kiểm tra ngắn**

Số tiền 0, âm, phần lẻ đều không hợp lệ và chưa phân cấp; không làm tròn. Ca số tiền 0 đồng thời thiếu chứng từ giúp kiểm tra tiền được xét trước. Ca 25 triệu thiếu chứng từ phải trả bổ sung, chưa chọn giám đốc. Ca 19.999.999 đủ chứng từ đến trưởng bộ phận; đúng 20.000.000 đủ chứng từ đến giám đốc.

Kiểm tra trên đúng bản, môi trường và các kênh liên quan, giữ dữ liệu cùng kết quả thực tế. Bổ sung tiêu chí chất lượng đã được xác nhận bằng cách kiểm tra phù hợp. Phân loại yêu cầu đạt mục đích khi nhóm biết cần xây hành vi gì, cần đáp ứng chất lượng nào và cần dữ liệu nào để chứng minh từng điều đó.