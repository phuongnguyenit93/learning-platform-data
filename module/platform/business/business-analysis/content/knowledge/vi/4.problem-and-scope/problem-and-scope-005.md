# Xác định kết quả mong muốn và tiêu chí thành công

“Hoàn thành chức năng định tuyến” và “giảm phiếu gửi sai cấp” là hai kết quả khác nhau. Câu đầu nói về thứ nhóm bàn giao; câu sau nói về thay đổi trong vận hành. Nếu chỉ thống nhất đầu ra, dự án có thể nghiệm thu đầy đủ chức năng nhưng chưa biết người dùng có sử dụng và công việc có được cải thiện hay không.

Trong chương **Vấn đề và phạm vi** của module **BUSINESS_ANALYSIS**, BA cần làm rõ kết quả mong muốn trước khi đi sâu vào BPMN, DMN, Fit–Gap, đặc tả và nghiệm thu. Tiêu chí thành công cũng định hướng dữ liệu cần thu, truy vấn đối soát SQL, trách nhiệm đo và cách đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt đầu ra, kết quả vận hành và giá trị.
- Viết kết quả mong muốn gắn với đối tượng, phạm vi và thời điểm đánh giá.
- Định nghĩa chỉ số, đường cơ sở, mục tiêu và điều kiện bảo vệ kết quả.
- Tách tiêu chí chấp nhận chức năng với tiêu chí đánh giá thành công khi sử dụng.
- Đọc số liệu trước–sau và nêu kết luận đúng mức bằng chứng.

## 2. Từ vấn đề đến kết quả có thể kiểm chứng

Một đường liên kết hữu ích:

```text
Vấn đề và ảnh hưởng
        ↓
Kết quả mong muốn cho người liên quan
        ↓
Thay đổi cần có trong công việc
        ↓
Yêu cầu và giải pháp
        ↓
Bằng chứng nghiệm thu
        ↓
Bằng chứng sử dụng và kết quả vận hành
        ↓
Đánh giá giá trị, chi phí và hành động tiếp theo
```

Đường liên kết cần được xem lại khi có bằng chứng mới. Nếu thời gian chờ chủ yếu do thiếu chứng từ, một chức năng chỉ chọn cấp duyệt có thể chưa đủ để đạt mục tiêu. Nếu chức năng đúng nhưng người dùng tiếp tục làm ngoài hệ thống, cần xem lại điều kiện áp dụng hoặc cách triển khai thay đổi.

### 2.1. Ba mức kết quả

| Mức | Nội dung | Bằng chứng phù hợp |
|---|---|---|
| Đầu ra | Thứ được tạo ra hoặc bàn giao. | Chức năng, mô hình, tài liệu, hướng dẫn hoặc báo cáo đã hoàn thành. |
| Kết quả vận hành | Hành vi hoặc hiệu quả thực tế thay đổi ra sao. | Phiếu được chuyển đúng cấp, ít phải chuyển lại, thời gian chờ thay đổi. |
| Giá trị | Kết quả có lợi gì trong bối cảnh, chi phí và rủi ro. | Công sức sửa sai giảm, kiểm soát tốt hơn, khả năng thực hiện công việc được cải thiện với chi phí phù hợp. |

Không thể dùng cùng một bằng chứng cho mọi mức. Bảng quyết định đúng chứng minh chất lượng mô hình; kiểm thử hệ thống cho biết một tập ca đã được đáp ứng; dữ liệu vận hành cho biết điều gì xảy ra khi sử dụng. Muốn kết luận giá trị ròng, còn cần xem chi phí triển khai, vận hành và tác động khác.

### 2.2. Viết kết quả theo đối tượng hưởng lợi

“Có màn hình mới” chưa nói ai được giúp và giúp việc gì. Có thể viết: “Người gửi nhận được hướng dẫn đủ rõ để bổ sung chứng từ mà không phải hỏi lại nhiều lần.” Cần sau đó xác định cách quan sát hành vi và dữ liệu cần thu.

Trong quy trình nội bộ, kết quả có thể hỗ trợ nhiều bên. Người duyệt cần hàng chờ có phiếu đủ điều kiện; người gửi cần biết bước tiếp theo; kiểm soát cần dấu vết; vận hành cần phát hiện ngoại lệ. BA cần nhìn tác động tổng thể thay vì tối ưu một chỉ số cho riêng một nhóm.

## 3. Một tiêu chí thành công cần những thành phần nào?

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Kết quả | Điều gì phải thay đổi trong thực tế? |
| Đối tượng và phạm vi | Đo với ai, giao dịch nào, đơn vị hoặc kênh nào? |
| Chỉ số và công thức | Đơn vị đo, tử số, mẫu số hoặc mốc thời gian là gì? |
| Đường cơ sở | Hiện trạng được đo theo cùng nghĩa ra sao? |
| Mục tiêu | Mức nào được người có quyền chấp nhận? |
| Thời gian đánh giá | Đo lúc nào, trong khoảng nào, có thời gian ổn định không? |
| Nguồn và chất lượng dữ liệu | Lấy ở đâu, liên kết bằng gì, xử lý thiếu và trùng thế nào? |
| Điều kiện bảo vệ | Không được cải thiện tốc độ bằng cách làm sai điều gì? |
| Trách nhiệm và quyết định | Ai xác nhận ý nghĩa, tính số, kiểm tra và quyết định sau đánh giá? |

Có thể viết một tiêu chí theo mẫu:

```text
Trong [phạm vi và khoảng đánh giá], [chỉ số theo định nghĩa]
phải đạt [mục tiêu so với đường cơ sở], với [điều kiện bảo vệ].
Kết quả được kiểm tra từ [nguồn] bởi [vai trò],
và được [người có thẩm quyền] xem xét cùng các giới hạn dữ liệu.
```

Một mục tiêu định lượng chưa có căn cứ phải được đánh dấu là đề xuất. BA có thể hỗ trợ xác định, nhưng không tự đặt số để làm đề xuất có vẻ hấp dẫn.

## 4. Chọn chỉ số phản ánh đúng kết quả

### 4.1. Tên chỉ số phải khớp với điều được đo

Thời gian từ lần gửi đầu đến quyết định cuối có thể gồm bổ sung hồ sơ, chờ và xử lý. Nó khác thời gian chờ duyệt. Số lần nhận thông điệp khác số giao dịch nghiệp vụ duy nhất. Số phiếu hoàn thành khác số phiếu được chọn đúng cấp.

Khi chọn chỉ số, hãy mô tả sự kiện và đối tượng thật trước khi viết công thức. Nếu không quan sát được một sự kiện, cần bổ sung cách ghi nhận hoặc chọn một chỉ số thay thế có tên và nghĩa phù hợp.

### 4.2. Số trung bình cần đi cùng bối cảnh

Trung bình có thể che các trường hợp chờ lâu, nhóm phiếu đặc biệt hoặc phiếu chưa xử lý. Có thể bổ sung phân bố, nhóm theo loại phiếu và tuổi chờ của phiếu đang mở khi dữ liệu đủ.

Không cần dùng mọi chỉ số thống kê cho mọi bài. Với mẫu nhỏ, cần công bố từng giá trị và giới hạn; không biến một tỷ lệ hoặc số trung bình thành lời bảo đảm cho toàn bộ tương lai.

### 4.3. Phân biệt giảm tương đối với điểm phần trăm

Nếu tỷ lệ sai cấp giảm từ 40% xuống 10%:

```text
Mức giảm theo điểm phần trăm = 40% − 10% = 30 điểm phần trăm
Mức giảm tương đối = (40% − 10%) / 40% × 100% = 75%
```

Cả hai đúng nhưng trả lời cách diễn đạt khác nhau. Cần ghi rõ để tránh hiểu “giảm 30%” theo hai nghĩa. Nếu đường cơ sở bằng 0, công thức giảm tương đối này không dùng được; cần xác định mục tiêu bằng cách khác.

## 5. Tình huống chính: thành công của cải tiến phiếu chi

### 5.1. Quy tắc bắt buộc

Dùng dữ liệu giả lập với thứ tự:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chọn cấp duyệt không có nghĩa người duyệt phải đồng ý chi. Các dữ kiện chưa quy định toàn bộ điều kiện kiểm soát ngân sách, ủy quyền hay thanh toán. BA cần giữ phạm vi này khi viết tiêu chí.

### 5.2. Kết quả mong muốn

Có thể đề xuất ba kết quả:

- Phiếu chưa đủ điều kiện không bị đưa vào hàng chờ duyệt.
- Phiếu hợp lệ, đủ chứng từ được chọn đúng cấp ở lần định tuyến đầu.
- Phiếu đủ điều kiện có thời gian chờ giảm mà không bỏ các bước kiểm tra bắt buộc.

Đây là các hướng kết quả. Mức cải thiện cụ thể chỉ được thống nhất khi biết đường cơ sở, nguyên nhân, điều kiện triển khai và khả năng đo.

### 5.3. Hai chỉ số chính và một điều kiện bảo vệ

**Thời gian chờ:** trong bài, đo theo lượt vào hàng chờ từ khi phiếu hợp lệ, đủ chứng từ được đưa vào hàng chờ đến khi người duyệt bắt đầu xử lý.

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ
```

Cần chốt giờ liên tục hay giờ làm việc; xử lý lượt gửi lại, chuyển cấp và phiếu còn chờ như thế nào. Nếu báo trung bình các lượt đã bắt đầu xử lý, phải kèm thông tin lượt còn chờ để không bỏ sót phần tồn lâu.

**Tỷ lệ sai cấp:** dùng đơn vị phiếu, xét lần định tuyến đầu.

```text
Tỷ lệ sai cấp lần đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

**Điều kiện bảo vệ:** số tiền không hợp lệ hoặc chứng từ thiếu thì chưa được chọn cấp duyệt. Các phiếu này không nằm trong mẫu số sai cấp trên, nhưng nếu vẫn bị định tuyến thì phải ghi nhận riêng là vi phạm điều kiện tiếp nhận. Chỉ đo sai cấp không phát hiện đầy đủ lỗi bỏ qua kiểm tra đầu vào.

Nếu mẫu số bằng 0, báo “không có phiếu thuộc phạm vi đánh giá”, không mặc định tỷ lệ là 0%.

## 6. Tiêu chí chấp nhận chức năng và tiêu chí thành công vận hành

| Loại tiêu chí | Ví dụ | Bằng chứng |
|---|---|---|
| Chấp nhận chức năng | Phiếu 20.000.000 đồng hợp lệ, đủ chứng từ chuyển giám đốc. | Ca kiểm thử và kết quả hệ thống. |
| Chấp nhận chức năng | Phiếu 25.000.000 đồng thiếu chứng từ bị trả lại, chưa chọn cấp. | Trạng thái, thông báo và không có lượt chuyển duyệt được tạo. |
| Chấp nhận dữ liệu đo | Lưu mã phiếu, lượt, cấp được chọn và mốc vào/bắt đầu xử lý với nghĩa thống nhất. | Mẫu dữ liệu, nhật ký và đối soát. |
| Thành công vận hành | Trong khoảng đánh giá đã chọn, sai cấp giảm đến mức thống nhất. | Dữ liệu giao dịch thực tế, định nghĩa và kiểm tra chất lượng. |
| Thành công vận hành | Thời gian chờ cải thiện mà không tăng vi phạm tiếp nhận. | Số liệu trước–sau cùng phạm vi và điều kiện bảo vệ. |
| Đánh giá giá trị | Lợi ích vận hành phù hợp với chi phí và tác động của thay đổi. | Phân tích công việc, chi phí, sử dụng và phản hồi liên quan. |

Đạt các ca chức năng là điều kiện quan trọng, nhưng chưa chứng minh người dùng sử dụng đúng hoặc hiệu quả toàn quy trình đã cải thiện. Ngược lại, một chỉ số chờ thấp không bù được hành vi bỏ kiểm tra chứng từ.

## 7. Thống nhất đường cơ sở, mục tiêu và trách nhiệm

### 7.1. Thiết lập đường cơ sở

Đường cơ sở cần có định nghĩa, phạm vi và dữ liệu có chất lượng phù hợp. Cần ghi:

- Khoảng thời gian, đơn vị, kênh và nhóm phiếu được lấy.
- Số phiếu tiếp nhận, số đủ điều kiện, số đã định tuyến và lượt đang mở.
- Sự kiện nào được dùng, cách xử lý dữ liệu thiếu hoặc trùng.
- Quy tắc có hiệu lực trong thời gian đó.
- Những giới hạn ảnh hưởng đến so sánh.

Không dùng kết quả của một bộ kiểm thử thuận làm đường cơ sở vận hành. Không âm thầm loại bản ghi thiếu cấp thực tế rồi báo phần còn lại như toàn bộ tình trạng.

### 7.2. Chọn mục tiêu và thời điểm

Cần xem quy mô vấn đề, phần nguyên nhân mà thay đổi có thể tác động, nguồn lực và đánh đổi. Có thể có mục tiêu theo từng giai đoạn, nhưng giai đoạn đầu vẫn phải giữ quy tắc bắt buộc.

Phải xác định khi nào bắt đầu đánh giá: ngay sau triển khai, sau một thời gian ổn định hay theo một kỳ hoạt động phù hợp. Không có một khoảng thời gian mặc định đúng cho mọi tổ chức. Cần đủ dữ liệu và tình huống liên quan để hỗ trợ kết luận mong muốn.

### 7.3. Giao trách nhiệm theo loại việc

| Việc | Trách nhiệm cần chỉ định |
|---|---|
| Xác nhận mục tiêu và ý nghĩa chỉ số | Người sở hữu kết quả nghiệp vụ hoặc chủ quy trình. |
| Làm rõ công thức, ngoại lệ và truy vết | BA phối hợp nghiệp vụ, dữ liệu và vận hành. |
| Ghi nhận sự kiện | Nhóm hệ thống được giao. |
| Tính và kiểm tra số liệu | Đầu mối dữ liệu, vận hành hoặc BA nếu được phân công. |
| Quyết định đạt tiêu chí và hành động tiếp theo | Người có thẩm quyền theo cơ chế đã thống nhất. |

Một người có thể kiêm nhiều việc. Cần vẫn phân biệt quyền xác nhận nghiệp vụ với trách nhiệm tạo báo cáo. BA không tự điều chỉnh mục tiêu sau khi thấy kết quả để đổi trạng thái từ không đạt thành đạt.

## 8. Bài thực hành: kiểm tra một bộ tiêu chí trước–sau

### 8.1. Bối cảnh và dữ liệu

Bộ dữ liệu sau độc lập, chỉ dùng cho bài này. Hai đợt giả lập TRƯỚC và SAU có cùng cấu trúc nhóm phiếu và cùng quy tắc. Mỗi đợt có bảy phiếu riêng; cùng số thứ tự chỉ để so nhóm, không phải cùng một phiếu được xử lý hai lần. Tất cả thời gian chờ đã được đối chiếu từ hai mốc theo mục 5, tính theo phút liên tục. Năm lượt đủ điều kiện ở mỗi đợt đều đã bắt đầu xử lý; không có lượt đang mở trong tập năm lượt đó.

| Nhóm | Số tiền (đồng) | Chứng từ | Cấp TRƯỚC | Chờ TRƯỚC (phút) | Cấp SAU | Chờ SAU (phút) |
|---|---:|---|---|---:|---|---:|
| 01 | 19.999.999 | Đủ | Giám đốc | 40 | Trưởng bộ phận | 25 |
| 02 | 20.000.000 | Đủ | Trưởng bộ phận | 50 | Giám đốc | 30 |
| 03 | 8.000.000 | Đủ | Trưởng bộ phận | 20 | Trưởng bộ phận | 15 |
| 04 | 30.000.000 | Đủ | Giám đốc | 30 | Giám đốc | 20 |
| 05 | 12.000.000 | Đủ | Trưởng bộ phận | 60 | Trưởng bộ phận | 35 |
| 06 | 25.000.000 | Thiếu | Giám đốc | — | Chưa chọn; trả lại bổ sung | — |
| 07 | 0 | Đủ | Chưa chọn; không hợp lệ | — | Chưa chọn; không hợp lệ | — |

Các cấp trong bảng là kết quả định tuyến lần đầu, không phải kết quả mong đợi. Dấu “—” là ngoài phạm vi đo chờ của phiếu đủ điều kiện, không phải chờ bằng 0. Bài không cung cấp chi phí hoặc dữ liệu sử dụng ngoài hai đợt giả lập.

### 8.2. Tiêu chí đã thống nhất riêng cho bài tập

Giả định người có quyền đã thống nhất các tiêu chí sau để luyện đọc kết quả; không áp dụng các con số này làm chuẩn mặc định cho tổ chức khác:

- C1: trung bình chờ của năm lượt đủ điều kiện đợt SAU giảm **ít nhất 25%** so với đợt TRƯỚC theo cùng định nghĩa.
- C2: trong đợt SAU, **không có phiếu đủ điều kiện nào sai cấp lần đầu**.
- C3: trong đợt SAU, **không có phiếu không hợp lệ hoặc thiếu chứng từ nào được chọn cấp duyệt**.
- C4: dữ liệu cần cho tính C1–C3 đầy đủ và đối chiếu được trong toàn bộ tập bài; không bỏ bản ghi để làm đẹp kết quả.

Thời điểm đánh giá của bài là khi cả hai đợt đã kết thúc. Ngoài đời cần khoảng đánh giá cụ thể, tiêu chí về phạm vi dữ liệu và cơ chế xem xét phù hợp trước khi kết luận thành công vận hành.

### 8.3. Yêu cầu thực hành

1. Xác định cấp đúng của nhóm 01–05 và kết quả đúng của 06–07.
2. Tính trung bình chờ mỗi đợt và mức giảm tương đối.
3. Tính tỷ lệ sai cấp lần đầu mỗi đợt; diễn đạt mức giảm theo điểm phần trăm.
4. Kiểm tra C1–C4 và chỉ rõ bằng chứng cho từng kết luận.
5. Viết kết luận trong tối đa bốn câu, phân biệt đạt tiêu chí trên bộ dữ liệu với thành công vận hành toàn tổ chức.
6. Nêu ba dữ liệu hoặc bằng chứng cần thêm để đánh giá giá trị sau triển khai thật.

## 9. Tự đối chiếu

### 9.1. Quy tắc và phép tính

Nhóm 01, 03, 05 phải chuyển trưởng bộ phận; nhóm 02, 04 phải chuyển giám đốc. Nhóm 06 phải trả lại bổ sung, chưa chọn cấp dù số tiền từ 20 triệu đồng. Nhóm 07 có số tiền bằng 0, không hợp lệ và chưa chọn cấp.

```text
Trung bình chờ TRƯỚC = (40 + 50 + 20 + 30 + 60) / 5 = 40 phút
Trung bình chờ SAU   = (25 + 30 + 15 + 20 + 35) / 5 = 25 phút

Giảm tuyệt đối = 40 − 25 = 15 phút
Giảm tương đối = (40 − 25) / 40 × 100% = 37,5%

Tỷ lệ sai cấp TRƯỚC = 2 / 5 × 100% = 40%
Tỷ lệ sai cấp SAU   = 0 / 5 × 100% = 0%
Mức giảm = 40 điểm phần trăm
```

Không dùng mẫu số bảy cho sai cấp vì định nghĩa chỉ xét phiếu hợp lệ, đủ chứng từ được định tuyến. Nhóm 06 ở đợt TRƯỚC là một vi phạm tiếp nhận cần báo riêng. Không cộng thời gian “—” như 0 phút vào trung bình của năm lượt đủ điều kiện.

### 9.2. Kiểm tra tiêu chí

| Tiêu chí | Kết quả trên bộ bài | Căn cứ |
|---|---|---|
| C1 | Đạt. | Giảm 37,5%, lớn hơn mức tối thiểu 25%. |
| C2 | Đạt. | 0 trong 5 phiếu đủ điều kiện SAU sai cấp lần đầu. |
| C3 | Đạt. | Hai nhóm thiếu điều kiện SAU đều chưa được chọn cấp, xử lý theo loại lỗi. |
| C4 | Đạt theo dữ kiện bài tập. | Đề cho biết các giá trị đã đối chiếu, đủ mốc cho năm lượt và đủ dữ liệu kiểm tra bảy phiếu mỗi đợt. |

Ở thực tế, C4 cần bằng chứng kiểm tra dữ liệu, không chỉ một tuyên bố trong báo cáo. Số liệu đầy đủ cũng chưa tự chứng minh phạm vi lấy mẫu đại diện cho mọi tình huống.

### 9.3. Kết luận tham khảo

> Trên bộ dữ liệu giả lập, các tiêu chí C1–C4 đều đạt: chờ trung bình giảm từ 40 xuống 25 phút, sai cấp lần đầu giảm từ 40% xuống 0%, và đợt SAU không có phiếu thiếu điều kiện được chọn cấp. Kết quả này kiểm tra được cách áp dụng bộ tiêu chí trong phạm vi hai đợt đã cho. Chưa có bằng chứng về hiệu quả trên toàn bộ vận hành, sự duy trì theo thời gian hoặc giá trị ròng sau chi phí. Cần tiếp tục đánh giá trên phạm vi thực tế đã thống nhất và xem các thay đổi bối cảnh.

Ba nhóm bằng chứng cần thêm có thể là dữ liệu nhiều kỳ và các kênh trong phạm vi thật; mức độ người dùng sử dụng quy trình; chi phí xây dựng, vận hành và công sức sửa sai. Cũng cần theo dõi phiếu còn chờ và những thay đổi nhân sự, lượng phiếu hoặc cơ cấu số tiền ảnh hưởng đến so sánh.

## 10. Những cách đạt chỉ số nhưng chưa đạt mục đích

| Tình huống | Vì sao kết luận thành công chưa phù hợp? | Cách xử lý |
|---|---|---|
| Chờ giảm vì cho thiếu chứng từ vào hàng chờ rồi bổ sung sau. | Vi phạm thứ tự bắt buộc, làm thay nghĩa quá trình. | Kiểm tra điều kiện bảo vệ và báo vi phạm tiếp nhận. |
| Tỷ lệ sai cấp thấp vì bỏ bản ghi thiếu cấp thực tế. | Chất lượng dữ liệu làm kết quả có thể thấp giả tạo. | Báo số và tỷ lệ bản ghi không đánh giá được; xử lý nguồn. |
| Chỉ tính phiếu đã xử lý, còn phiếu chờ lâu bị bỏ qua. | Trung bình chưa mô tả phần đang tồn. | Báo kèm số lượng và tuổi chờ của lượt đang mở. |
| Ca kiểm thử đúng nên kết luận vận hành 0% lỗi. | Bằng chứng kiểm thử không đại diện cho toàn bộ giao dịch thật. | Theo dõi dữ liệu trong kỳ đánh giá đã xác định. |
| Mục tiêu bị hạ sau khi xem số để báo đạt. | Thay đổi tiêu chí hồi tố làm mất ý nghĩa cam kết. | Ghi quyết định thay mục tiêu, lý do và áp dụng theo thời điểm rõ. |
| Chờ giảm nhưng công việc thủ công hoặc chi phí tăng lớn. | Chưa đánh giá các tác động và giá trị tổng thể. | Xem thêm công sức, chi phí, chất lượng và rủi ro liên quan. |

## 11. Liên hệ các bài thực hành khác trong module

### Hoàn tiền và yêu cầu gửi trùng

Với đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng, tiêu chí chức năng phải phân biệt nhận trùng thông điệp với tạo trùng giao dịch. Nếu hai lần hoàn hợp lệ đã hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Tốc độ xử lý cao không bù được một lần hoàn bị ghi nhận thêm do bản gửi lại.

Tiêu chí vận hành còn cần dữ liệu hoàn thực tế và cách phát hiện, xử lý sai lệch. Số tiền còn lại chưa phải lợi nhuận vì chưa có chi phí hoặc căn cứ ghi nhận.

### Fit–Gap và lựa chọn nhà cung cấp

Fit–Gap so sánh hai phương án CRM theo nhu cầu và phần đáp ứng/thiếu. “Chọn được CRM” là một đầu ra; người dùng làm được công việc cần thiết và dữ liệu được dùng đúng mới là kết quả phải tiếp tục đánh giá.

Lựa chọn nhà cung cấp có ba hồ sơ độc lập với bài Fit–Gap. Điều kiện bắt buộc là loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Điểm tổng cao không bù được việc chưa vượt qua cổng điều kiện. Cần phân biệt tiêu chí lựa chọn phương án với tiêu chí thành công sau triển khai.

### API giao hàng

Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. “Nhận được API” chưa chứng minh trạng thái giao đúng. Cần tiêu chí về kết quả trạng thái, xử lý bản gửi lại và khôi phục thiếu theo nguồn kỳ vọng cùng thời hạn đã thống nhất. Chỉ số nhanh hơn cần đi cùng độ đúng và trách nhiệm vận hành.

## 12. Ghi nhận tiêu chí để người khác sử dụng được

Một bộ tiêu chí hữu ích cần được lưu cùng định nghĩa, phiên bản, người xác nhận, nguồn dữ liệu và điều kiện đánh giá. Nếu chưa có đường cơ sở hoặc chưa tính được chỉ số, ghi đó là việc cần hoàn thành với đầu mối và mốc trước quyết định liên quan.

Trong hồ sơ năng lực BA, có thể lưu bảng liên kết vấn đề–kết quả–yêu cầu–bằng chứng và một ví dụ đánh giá số liệu có nêu giới hạn. Giá trị của sản phẩm này nằm ở việc giúp người đọc biết điều gì đã đạt, điều gì còn chưa được chứng minh và nên quyết định bước tiếp theo trên căn cứ nào.