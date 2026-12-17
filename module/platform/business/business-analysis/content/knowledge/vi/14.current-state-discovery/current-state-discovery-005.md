# Ghi nhận bước xử lý, bàn giao, chờ đợi và điểm kiểm soát

Một quy trình có thể chỉ có ba bước trên sơ đồ nhưng giao dịch vẫn mất cả buổi. Công việc thực sự được xử lý vài phút, phần còn lại nằm ở bàn giao chưa được nhận hoặc hàng chờ của người có thẩm quyền. Nếu BA ghi mọi khoảng là “xử lý”, nhóm dễ sửa giao diện trong khi chậm trễ chủ yếu nằm ở phối hợp.

Ghi nhận hiện trạng cần mô tả từng bước, đầu vào/đầu ra, bên gửi/bên nhận, các mốc thời gian và điểm kiểm soát. Mục đích là thấy công việc đi qua đâu, lúc nào chưa có người thực sự xử lý và điều kiện nào ngăn sai lệch. Một mũi tên trên sơ đồ không tự chứng minh bên nhận đã nhận việc; một dấu kiểm không tự chứng minh quy tắc được thực thi đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Ghi bước xử lý theo mục đích, vai trò, dữ liệu, kết quả và bằng chứng.
- Mô tả bàn giao có nội dung, bên nhận, điều kiện tiếp nhận và cách xử lý khi chưa nhận.
- Tách công sức xử lý, chờ bàn giao, chờ hàng đợi và tổng thời gian trong phạm vi đo.
- Xác định điểm kiểm soát phòng ngừa, phát hiện và trách nhiệm xử lý sai lệch.
- Tính chỉ số từ mốc đúng nghĩa, giữ lỗi đầu vào và giới hạn dữ liệu rõ ràng.

## 1. Bốn loại thông tin cần theo cùng một giao dịch

| Nội dung | Câu hỏi chính | Ví dụ |
|---|---|---|
| Bước xử lý | Ai thực hiện việc gì, dựa vào dữ liệu nào và tạo kết quả nào? | Người tiếp nhận kiểm tra tiền/chứng từ. |
| Bàn giao | Công việc/thông tin nào được chuyển từ ai đến ai, làm sao biết đã được nhận? | Gửi yêu cầu phân công rồi cấp duyệt nhận việc vào hàng đợi. |
| Chờ | Công việc đang đợi điều gì, trong khoảng nào và ai có thể giải quyết? | Chờ bên nhận tiếp nhận hoặc chờ người duyệt bắt đầu xem xét. |
| Điểm kiểm soát | Điều kiện nào phải được giữ, kiểm tra khi nào và không đạt thì sao? | Thiếu chứng từ phải trả bổ sung trước chọn cấp. |

Các nội dung liên quan nhưng không đồng nghĩa. Một bước tạo thông báo có thể diễn ra nhanh, sau đó công việc chờ lâu. Một bàn giao thành công về truyền nhận chưa chứng minh người có trách nhiệm đã bắt đầu xử lý. Một nguồn nhật ký có thể ghi đã gửi nhưng không ghi đã nhận hoặc đã xem xét.

Cần theo cùng mã giao dịch và cùng phạm vi thời gian. Không ghép mốc gửi của phiếu này với mốc xem xét phiếu khác hoặc dùng cấp hiện tại để suy lần nhận đầu.

## 2. Ghi bước xử lý ở mức có thể giải thích

Một mẫu bước có thể gồm:

```text
Mã bước, tên và mục đích:
Vai trò/người hoặc hệ thống thực hiện:
Sự kiện/điều kiện bắt đầu:
Đầu vào và nguồn/căn cứ:
Hành động thực tế, công cụ/kênh:
Đầu ra, trạng thái và điều kiện kết thúc:
Thời điểm bắt đầu/kết thúc, khoảng dừng nếu có:
Bước/bên nhận tiếp theo:
Điểm kiểm soát, ngoại lệ và bằng chứng:
Nguồn quan sát, kỳ/phiên bản và giới hạn:
```

Tên bước nên diễn đạt việc có ý nghĩa: “kiểm tra đầu vào”, “xác định cấp”, “xem xét nội dung”. Tên “xử lý phiếu” có thể che nhiều hành vi và thời gian chờ bên trong; cần tách nếu chúng có người, điều kiện hoặc quyết định khác nhau quan trọng cho phân tích.

Không cần một hộp cho mỗi lần nhấp nếu mục tiêu không cần đến mức đó. Cũng không gộp quá nhiều việc khi nó làm mất điểm chuyển trách nhiệm, quy tắc hoặc nơi đang chậm.

### Tách hành động, lời kể và đánh giá

“08:20, công việc xuất hiện trong hàng đợi của cấp được phân” là quan sát cần nguồn. “Người tiếp nhận nói hệ thống thường chuyển ngay” là lời kể. “Có thể khâu tiếp nhận bàn giao bị chậm” là giả thuyết cần mốc và đối chiếu.

“Bộ phận kia không hợp tác” là nhận định về người, chưa mô tả cơ chế. BA cần ghi điều gì đã gửi, khi nào, bên nhận có đủ đầu vào/khả năng nhận không và việc gì đang đợi. Ngôn ngữ cụ thể giúp đưa vấn đề đến đúng trách nhiệm.

## 3. Bàn giao phải có cả bên gửi và bên nhận

Một mũi tên không chỉ là chuyển dữ liệu. Nó có thể chuyển trách nhiệm thực hiện và một kỳ vọng về bước tiếp theo.

| Thành phần bàn giao | Câu hỏi cần làm rõ |
|---|---|
| Đối tượng/nội dung | Phiếu, chứng từ, kết quả kiểm tra hay chỉ thông báo có việc mới? |
| Bên gửi/bên nhận | Vai trò nào, đúng người/phạm vi nào, nguồn phân công là gì? |
| Điều kiện gửi | Đầu vào nào phải đạt trước, dữ liệu nào cần có? |
| Mốc gửi | Khi nào bên gửi phát yêu cầu, nguồn nào ghi? |
| Điều kiện tiếp nhận | Khi nào công việc được xem là vào trách nhiệm/hàng đợi bên nhận? |
| Xác nhận | Có sự kiện nhận, trạng thái hoặc nguồn đối chiếu nào? |
| Chưa nhận/không nhận | Ai theo dõi, tra cứu, gửi lại hoặc xử lý sai lệch theo quyền? |
| Dấu vết | Mã giao dịch, lần gửi, lần nhận và kết quả có nối được không? |

Không mặc định đã gửi thư là người nhận đã đọc hoặc đã nhận trách nhiệm. Không mặc định API phản hồi đã tiếp nhận là quyết định nghiệp vụ hoàn tất. Ý nghĩa xác nhận phải được kiểm tra theo giao tiếp và cách làm thật.

### Khoảng trống trách nhiệm

Cần chú ý các tình huống: bên gửi đánh dấu hoàn thành nhưng bên nhận chưa có việc; hai bên cùng nghĩ bên kia bổ sung chứng từ; một nhóm giữ danh sách riêng không liên kết mã; hoặc gửi lại khi kết quả chưa rõ có thể tạo trùng.

Không tự giải quyết bằng một câu “BA theo dõi mãi”. Cần người vận hành/đầu mối đúng quyền, cách phát hiện và bước xử lý được thống nhất. BA giúp làm rõ cùng ghi nhận phụ thuộc, chưa tự ban hành cơ chế mới.

## 4. Tách xử lý và chờ bằng mốc có nghĩa

| Khoảng thời gian | Mốc điển hình trong phạm vi đã định nghĩa | Giới hạn cần nhớ |
|---|---|---|
| Xử lý tích cực | Bắt đầu đến kết thúc một hoạt động, loại trừ khoảng dừng có bằng chứng. | Mở màn hình không chứng minh đang làm liên tục. |
| Chờ bàn giao | Đã gửi nhưng chưa được bên nhận tiếp nhận theo định nghĩa. | Có thể chứa truyền/xử lý nền nếu chưa tách; không mặc định toàn bộ là chờ thụ động. |
| Chờ hàng đợi | Được giao vào hàng đợi đến lúc bắt đầu xem xét/xử lý. | Không tính cả thời gian người duyệt đã làm việc vào chờ. |
| Tổng thời gian trong phạm vi | Mốc đầu đến mốc cuối đã chọn. | Không gọi là toàn hành trình nếu chưa tính chuẩn bị hoặc công đoạn sau. |

Các mốc cần cùng ý nghĩa, mã, múi giờ và nguồn đủ tin cậy. Nếu đồng hồ khác nhau, cần xác minh cách so sánh; thời gian âm có thể là vấn đề dữ liệu chứ chưa phải một quy trình lạ.

### Không cộng các khoảng bị chồng lấn

Hai người xử lý song song 10 phút có thể tạo 20 phút-người công sức nhưng chỉ 10 phút lịch. Một khoảng từ gửi đến kết quả đã chứa chờ cùng xử lý; không cộng thêm các phần đó vào tổng một lần nữa.

Với một giao dịch tuần tự không chồng lấn và đủ mốc, có thể phân rã:

```text
Tổng thời gian = tổng các khoảng xử lý + tổng các khoảng chờ + khoảng khác đã xác định
```

Chỉ áp khi các đoạn cùng phạm vi và không bỏ/trùng thời gian. Chưa có dữ liệu để phân tách thì báo khoảng tổng cùng câu hỏi; không tự gán mọi phần chưa quan sát là chờ hoặc xử lý.

### Chờ hợp lý khác lãng phí có thể loại bỏ

Chờ có thể do lịch, điều kiện cần, năng lực hoặc công việc chưa sẵn sàng. Có thể có cơ hội cải tiến, nhưng không phải cứ thấy chờ là bỏ kiểm soát hoặc đẩy việc sang nhóm khác. Cần mục tiêu, dữ liệu và khả năng thực hiện để quyết định.

Một khoảng chờ dài nhất trong mẫu nhỏ chưa chứng minh là nút thắt toàn hệ thống. Xem tải, tồn, tần suất, công suất và các loại việc trong kỳ phù hợp trước kết luận rộng.

## 5. Ghi điểm kiểm soát theo mục đích và phản ứng

Một điểm kiểm soát phải cho biết điều kiện cần bảo vệ, lúc kiểm tra, chủ thể, dữ liệu/căn cứ và hành vi khi không đạt.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Phòng ngừa | Ngăn hành vi sai trước khi phát sinh. | Chặn phân công khi tiền không hợp lệ hoặc thiếu chứng từ. |
| Phát hiện | Nhận diện sai lệch đã/có thể xảy ra. | Đối chiếu lần phân đầu với ngưỡng trong báo cáo. |
| Xử lý/khắc phục | Giải quyết sai lệch theo quyền và giữ dấu vết. | Chuyển phiếu đã phân sai theo cơ chế được xác nhận. |

Một báo cáo phát hiện không thay kiểm soát phòng ngừa. Ghi log “thiếu chứng từ” sau khi đã chuyển giám đốc không làm luồng đáp ứng yêu cầu trả trước chọn cấp. Sửa cấp sau không xóa lỗi phân đầu.

### Thẻ kiểm soát

```text
Mã kiểm soát, quy tắc và nguồn/phiên bản:
Mục đích, rủi ro hoặc sai lệch cần ngăn/phát hiện:
Bước/thời điểm áp dụng, chủ thể chịu trách nhiệm:
Dữ liệu và điều kiện kiểm tra:
Kết quả đạt và không đạt, việc bị ngăn:
Ngoại lệ có căn cứ, người có quyền xử lý:
Bằng chứng, nguồn theo dõi và giới hạn:
Người tiếp nhận sai lệch, bước kiểm chứng sau sửa:
```

Không gọi một dấu kiểm tay là hiệu quả chỉ vì nó có trên biểu mẫu. Cần đối chiếu một số ca có điều kiện không đạt để biết công việc có thực sự bị ngăn/chuyển đúng không. Không dùng thử nghiệm gây thay đổi giao dịch thật ngoài phạm vi được phép.

Cũng không mặc định thao tác thủ công luôn sai. Một người có thể cần đánh giá chứng từ trong quyền; điều phải rõ là căn cứ, trách nhiệm, kết quả và nguồn để đối chiếu.

## 6. Áp dụng vào luồng duyệt phiếu

Dữ kiện giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công không tự chấp thuận khoản chi.

| Điểm | Kiểm soát cần có | Bằng chứng có ý nghĩa |
|---|---|---|
| Trước bước chứng từ/phân cấp. | Tiền nguyên dương; không đạt chưa đi tiếp. | Giá trị gốc, kết quả kiểm tra, chưa có phân công, đúng thứ tự. |
| Sau tiền hợp lệ, trước chọn cấp. | Chứng từ đủ theo căn cứ; thiếu trả bổ sung. | Trạng thái tại thời điểm xét, kết quả trả, chưa tạo phân công. |
| Khi chọn cấp. | Dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc. | Tiền/chứng từ tại phân đầu, cấp đầu và quy tắc có hiệu lực. |
| Khi bàn giao việc. | Đúng mã phiếu/cấp trong phạm vi, biết mốc đã nhận vào hàng đợi. | Sự kiện gửi và sự kiện giao/tiếp nhận có định nghĩa riêng nếu khác nhau. |
| Khi bắt đầu xem xét. | Ghi hành động thực sự, đúng phiếu/phân công. | Mốc theo nguồn được xác nhận, khác mở danh sách hoặc có quyết định. |
| Khi theo dõi. | Không che lỗi ban đầu, dữ liệu thiếu hoặc phiếu đang chờ. | Lịch sử, công thức, phạm vi/kỳ, lỗi đầu vào và danh sách chưa xong. |

Quyền theo đơn vị, người thay thế, sửa tiền sau gửi và quy tắc nhiều vòng chưa được dữ kiện quy định đầy đủ. Không tự thêm trong bảng; cần nguồn xác nhận cùng câu hỏi ảnh hưởng phạm vi.

### Phép đo chờ chính và phần chờ khác

Trong bài:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi; sửa lại không xóa sai. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Nếu gửi yêu cầu phân công 08:05 nhưng bên nhận tiếp nhận vào hàng đợi 08:20, mốc bắt đầu của chỉ số hàng đợi là 08:20 theo định nghĩa đã chọn, không phải tự đổi thành 08:05. Khoảng bàn giao trước đó cần được báo riêng nếu có dữ liệu/câu hỏi tương ứng; không được giấu khỏi tổng thời gian chỉ vì nó ngoài chỉ số chính.

Phiếu chưa bắt đầu xem xét cần số lượng/tuổi hàng chờ ở mốc chốt, không gán 0. Phiếu đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác. Mốc quyết định gồm xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình.

## 7. Thu thập đủ nguồn cho bàn giao và kiểm soát

Kết hợp quan sát, lời kể, dữ liệu và tài liệu theo từng câu hỏi:

- Tài liệu/quyết định xác nhận điều kiện cùng quyền trong phạm vi.
- Người gửi mô tả lúc công việc rời tay, dữ liệu và kênh được dùng.
- Bên nhận giải thích lúc nào họ biết có việc và khi nào nhận trách nhiệm.
- Nhật ký giữ mốc, mã, kết quả và phần dữ liệu thiếu.
- Quan sát cho thấy thao tác, công cụ ngoài luồng và khoảng bị gián đoạn.

Đừng dùng riêng lời bên gửi để kết luận bên nhận đã bắt đầu. Đừng dùng riêng log gửi làm bằng chứng mọi nội dung được hiểu đúng. Nếu thiếu nguồn tiếp nhận, ghi rõ khoảng chưa xác nhận, người cần hỏi và ảnh hưởng đến phép đo.

Lưu thông tin vừa đủ trong quyền cho phép, không chép hồ sơ/trao đổi cá nhân ngoài mục đích. Nếu cần ghi âm/ảnh, đáp ứng điều kiện sử dụng thực có. Một ca giả lập có thể giúp thống nhất khái niệm, chưa thay mức nền vận hành.

### Những dấu hiệu cần điều tra thêm

Công việc bị gửi nhiều lần vì không có xác nhận; cùng phiếu xuất hiện trong hai hàng chờ; bảng theo dõi riêng không nối mã; việc đã chuyển nhưng chưa ai nhận; kiểm soát diễn ra sau hành vi cần ngăn; mốc có trong dữ liệu nhưng sai nghĩa. Mỗi dấu hiệu cần bằng chứng cùng phạm vi, không tự kết luận nguyên nhân hoặc động cơ.

## 8. Liên hệ với gửi lại và đối soát ở luồng khác

Bối cảnh độc lập: đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Bàn giao yêu cầu và xác nhận kết quả phải giữ mã, ý nghĩa tiếp nhận/thành công, nguồn tiền cùng các lần gửi. Không thấy phản hồi không tự chứng minh chưa thực hiện; gửi lại không tạo khoản tiền mới. Không khử trùng theo tiền hoặc gọi ba lần gửi là ba giao dịch độc lập. Cùng mã khác nội dung/gửi đồng thời cần ca riêng theo căn cứ.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Ghi thời điểm xảy ra/nhận, nguồn tham chiếu và người xử lý thiếu/xung đột. Không đếm bản gửi lại thành sự kiện mới, không lùi trạng thái chỉ theo thứ tự nhận và không tạo sự kiện giả để lấp chuỗi.

Hai ví dụ cho thấy điểm bàn giao và kiểm soát phải bảo vệ ý nghĩa nghiệp vụ, không chỉ việc thông điệp đã đi qua. Dữ liệu của chúng độc lập với duyệt phiếu, không cộng số liệu hoặc dùng ngưỡng của một luồng làm chính sách luồng khác.

## 9. Bài thực hành: mười lăm phút đã gửi nhưng chưa vào hàng đợi

### Đề bài và dữ liệu giả lập

Dùng nguyên quy tắc mục 6. Mọi mốc cùng ngày D1, cùng múi giờ. Câu “đã gửi yêu cầu phân công” được phân biệt với “đã giao vào hàng đợi cấp duyệt” theo nguồn đã xác nhận; bảng dưới ghi rõ cả hai khi có.

Dòng thời gian T01, phiếu **19.999.999 đồng, đủ chứng từ**:

| Mốc/khoảng | Hành động hoặc tình trạng đã được đối chiếu |
|---|---|
| 08:00 | Tiếp nhận phiếu trong phạm vi theo dõi. |
| 08:00–08:05 | Kiểm tra tiền trước rồi chứng từ; xử lý tích cực liên tục năm phút, điều kiện đạt. |
| 08:05 | Chọn trưởng bộ phận và gửi yêu cầu phân công. |
| 08:05–08:20 | Chờ bên nhận tiếp nhận; dữ liệu bài xác nhận không có xử lý tích cực khác của T01 trong khoảng này. |
| 08:20 | Công việc được giao/tiếp nhận vào hàng đợi trưởng bộ phận, là lần phân cấp đầu. |
| 08:20–09:00 | Chờ người duyệt bắt đầu xem xét, chưa có xử lý tích cực trong khoảng này. |
| 09:00–09:10 | Người duyệt thực sự xem xét liên tục mười phút. |
| 09:10 | Kết thúc phần xem xét thuộc phạm vi theo dõi; bài không cho thêm công đoạn thanh toán. |

Các khoảng T01 tuần tự, không chồng lấn, không có đoạn thời gian khác trong phạm vi **tiếp nhận 08:00 đến kết thúc xem xét 09:10**. Đây là giả định dữ liệu để luyện phân rã; không mặc định mọi quy trình thật đều được ghi đầy đủ như vậy.

Bộ đo có bốn phiếu độc lập, tất cả số tiền nguyên dương/đủ chứng từ tại phân đầu, đã phân lần đầu và đã bắt đầu xem xét. T01 cũng chính là phiếu trong dòng thời gian trên, không phải phiếu thứ năm:

| Phiếu | Tiền (đồng) | Cấp phân đầu thực tế | Giao vào hàng đợi | Bắt đầu xem xét |
|---|---:|---|---|---|
| T01 | 19.999.999 | Trưởng bộ phận | 08:20 | 09:00 |
| T02 | 20.000.000 | Giám đốc | 08:30 | 09:30 |
| T03 | 25.000.000 | Giám đốc | 09:00 | 10:20 |
| T04 | 20.000.000 | Trưởng bộ phận | 09:15 | 10:55 |

Ngoài nhóm đo có T05, 25 triệu thiếu chứng từ vẫn được phân giám đốc, và T06, số tiền 0 đủ chứng từ vẫn được phân trưởng bộ phận. Tình trạng và giá trị là tại phân đầu; chưa có các mốc chờ đủ nghĩa của hai phiếu này. Không có dữ liệu tải, nguyên nhân chờ, toàn bộ hoạt động hoặc các công đoạn sau xem xét.

Thực hiện:

1. Ghi các bước, bàn giao và chờ T01, nêu đầu vào/đầu ra, vai trò cùng mốc kết thúc mỗi phần.
2. Tính xử lý tích cực, chờ bàn giao, chờ hàng đợi và tổng thời gian phạm vi T01; kiểm tra không cộng trùng.
3. Tính chờ của từng phiếu trong nhóm đo, chờ trung bình và sai cấp; báo riêng T05/T06.
4. Viết thẻ cho ba kiểm soát tiền, chứng từ và ngưỡng; chỉ ra kiểm soát phòng ngừa khác báo cáo phát hiện thế nào.
5. Giải thích vì sao T01 không có chờ hàng đợi 55 phút và vì sao không được làm 15 phút bàn giao biến mất khỏi phân tích tổng thể.
6. Nêu điều chưa thể kết luận về nút thắt, nguyên nhân hoặc mức đạt mục tiêu; đề xuất nguồn cần bổ sung.
7. Viết đoạn hiện trạng ngắn có bằng chứng, giới hạn và trách nhiệm cần làm rõ.

Hãy tự phân rã trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phân rã T01 đúng phạm vi**

```text
Xử lý tích cực = kiểm tra 5 phút + xem xét 10 phút = 15 phút
Chờ bàn giao = 08:20 − 08:05 = 15 phút
Chờ tại hàng đợi duyệt = 09:00 − 08:20 = 40 phút
Tổng chờ đã phân loại = 15 + 40 = 55 phút
Tổng thời gian = 09:10 − 08:00 = 70 phút
Kiểm tra: 15 xử lý + 15 chờ bàn giao + 40 chờ hàng đợi = 70 phút
```

Không cộng 55 phút chờ một lần nữa vào 70 phút tổng. Mốc gửi 08:05 khác mốc vào hàng đợi 08:20; 09:00 − 08:05 = 55 phút là khoảng gồm hai loại chờ, không phải riêng chỉ số hàng đợi đã định nghĩa.

Tổng 70 phút chỉ từ tiếp nhận đến hết xem xét trong dữ liệu, chưa phải mọi thời gian từ chuẩn bị, chấp thuận đến thanh toán. Công sức 15 phút xử lý ở đây có hai vai trò thực hiện tuần tự; không suy mọi phiếu của bộ đo đều cần 15 phút công sức.

**2. Nhóm chờ và sai cấp**

```text
T01 = 40 phút
T02 = 60 phút
T03 = 80 phút
T04 = 100 phút
Trung bình = (40 + 60 + 80 + 100) / 4 = 70 phút

Sai cấp: T04 đúng 20 triệu đủ chứng từ phải giám đốc
Tỷ lệ sai cấp = 1 / 4 × 100 = 25%
```

T01 trong hai bảng là cùng phiếu, không đếm hai lần. T04 vẫn thuộc nhóm chờ thực tế tại cấp phân đầu dù bị phân sai; bài không cho vòng sau để cộng thêm hoặc đổi mốc.

T05 thiếu chứng từ đáng lẽ trả bổ sung trước chọn cấp, là lỗi đầu vào/thứ tự. T06 số tiền 0 không hợp lệ, phải kiểm tra tiền trước và chưa phân cấp, là lỗi tiền lọt vào hàng duyệt. Không gọi chúng đúng cấp dựa theo khoảng tiền, không chia một cho sáu hoặc gán chờ 0 để hạ trung bình.

**3. Kiểm soát phải tác động trước hành vi bị ngăn**

Thẻ tiền nêu nguyên dương, kiểm tra trước, không tự đổi/làm tròn, không phân công khi không đạt; bằng chứng gồm đầu vào và kết quả/nguồn xác minh chưa tạo phân công. Thẻ chứng từ nêu tiền đã hợp lệ, thiếu thì trả bổ sung trước chọn cấp; ca 25 triệu thiếu chứng từ không được đến giám đốc. Thẻ ngưỡng chỉ áp dụng sau đủ điều kiện; dùng 19.999.999 và đúng 20.000.000 để kiểm tra dấu so sánh.

Báo cáo phát hiện T04/T05/T06 giúp nhận diện sai lệch và giao xử lý, chưa thay kiểm soát phòng ngừa. Sửa T04 hoặc bổ sung T05 sau đó không xóa lỗi lúc phân đầu. Cơ chế sửa cùng quyền cụ thể cần được xác nhận theo tổ chức, không tự chấp thuận hoặc xóa lịch sử.

**4. Khoảng bàn giao cần được giữ rõ**

Mười lăm phút có thể là cơ hội khảo sát nhưng không tự là lỗi nếu chưa có cam kết hoặc nguyên nhân. Cần tìm bên chịu trách nhiệm giữa gửi và nhận, nguồn xác nhận, tải/cơ chế tiếp nhận và cách xử lý khi chưa nhận. Không được bỏ khỏi tổng vì nằm ngoài chỉ số hàng đợi.

Nếu dùng chỉ số rộng hơn từ gửi yêu cầu phân công đến bắt đầu xem xét, phải đặt tên/định nghĩa riêng và giữ phiên bản, không âm thầm đổi chỉ số cũ. Cả hai có thể hữu ích cho câu hỏi khác nhau.

**5. Giới hạn kết luận và bước tiếp**

Chỉ có một phiếu được phân rã đủ bước, chưa biết phân bố công sức/bàn giao của mọi phiếu. Bốn phiếu đủ điều kiện không đại diện toàn tổ chức. Không có mức mục tiêu đã xác nhận để tự gọi 70 phút vi phạm một cam kết; cũng chưa có dữ liệu chứng minh T04 chờ 100 phút chỉ vì phân sai.

Cần lịch sử chuyển, tải/tuổi hàng chờ, khả năng và lịch người duyệt, dữ liệu bàn giao ở kỳ phù hợp; đối chiếu bên gửi/bên nhận cùng chủ nguồn mốc. Nếu các nguồn không đủ hoặc ý nghĩa mốc khác, ghi giới hạn và yêu cầu bổ sung có trách nhiệm.

**6. Tổng hợp minh họa**

> T01 có 70 phút từ tiếp nhận đến hết xem xét, gồm 15 phút xử lý tích cực, 15 phút chờ bàn giao và 40 phút chờ hàng đợi. Trong bốn phiếu đủ điều kiện đã phân đầu của mẫu, chờ trung bình là 70 phút và một phiếu sai cấp, tương ứng 25%; ngoài ra có một phiếu thiếu chứng từ và một phiếu tiền 0 lọt vào hàng duyệt. Cần làm rõ trách nhiệm tiếp nhận bàn giao, cơ chế kiểm soát đầu vào/ngưỡng và nguyên nhân các khoảng chờ trước khi chọn thay đổi. Dữ liệu chưa đại diện toàn bộ hoạt động hoặc bao gồm chuẩn bị/thanh toán.

Ghi nhận hiện trạng có ích khi nhóm phân biệt được làm việc, chuyển việc và chờ việc, đồng thời biết kiểm soát nào phải diễn ra trước hành vi nào. Bằng chứng cùng định nghĩa rõ giúp chọn đúng nơi cần khảo sát sâu, tránh sửa nhanh một bước trong khi bỏ mất trách nhiệm hoặc sai lệch ở điểm bàn giao.