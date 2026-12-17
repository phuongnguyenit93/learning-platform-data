# Viết kịch bản chất lượng với điều kiện đo và ngưỡng chấp nhận

“Phản hồi nhanh”, “dễ dùng” và “có thể kiểm toán” là những định hướng cần thiết nhưng chưa đủ để nghiệm thu. Người thực hiện cần biết tình huống nào được xét, giải pháp phải phản ứng ra sao và phép đo nào phân biệt đạt với chưa đạt. Nếu các điều kiện này không được thống nhất trước, cùng một kết quả có thể được báo đạt theo cách đếm này và không đạt theo cách đếm khác.

Kịch bản chất lượng biến một thuộc tính chung thành một tình huống kiểm chứng cụ thể. Nó nối nguồn tác động, sự kiện, đối tượng, môi trường, phản ứng mong muốn và mức đo chấp nhận. Cách viết này giúp BA cùng nghiệp vụ, người dùng và nhóm thực hiện tìm đúng đánh đổi mà không tự đặt mọi ngưỡng theo một mẫu chung.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết kịch bản chất lượng có đủ bối cảnh để kiểm chứng.
- Chọn đơn vị, mốc, mẫu số, cách lấy nhóm và điều kiện đo rõ ràng.
- Phân biệt ngưỡng đề xuất với điều kiện bắt buộc không được bù bằng chỉ số khác.
- Chọn bằng chứng phù hợp cho hiệu năng, khả năng sử dụng, kiểm toán và tính đúng dưới tải.
- Đọc kết quả trong phạm vi đã thử, giữ phần chưa hoàn tất hoặc thiếu dữ liệu và quyết định bước tiếp.

## 1. Một kịch bản chất lượng cần trả lời sáu câu hỏi

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Nguồn tác động | Ai hoặc cái gì tạo ra tình huống? | Người đề nghị, dịch vụ đối tác, người vận hành hoặc một sự cố được mô phỏng. |
| Tác động/sự kiện | Điều gì xảy ra? | Gửi yêu cầu phân cấp, xem thông báo, gửi lại cùng yêu cầu hoàn. |
| Đối tượng | Phần giải pháp hoặc thông tin nào được xét? | Chức năng phân cấp, thông báo trả bổ sung, dữ liệu kiểm toán. |
| Môi trường/điều kiện | Tình huống diễn ra trong trạng thái, tải, dữ liệu và phạm vi nào? | Bản B07, môi trường thử T1, dữ liệu đã chốt, nhóm 20 yêu cầu. |
| Phản ứng mong muốn | Giải pháp/người dùng cần làm được gì? | Trả kết quả đúng, hiểu bước tiếp theo, giữ một khoản tiền ra. |
| Phép đo phản ứng | Làm sao biết đạt và mức nào chấp nhận? | Tỷ lệ đúng/thành công trong giới hạn, số sự kiện đủ trường/đúng mã, tiêu chí hoàn thành nhiệm vụ. |

Không nhất thiết một câu phải chứa cả sáu phần. Có thể dùng bảng cùng kế hoạch thử được liên kết. Điều kiện dùng chung cần tìm được ở nguồn cụ thể, không chỉ ghi “môi trường phù hợp”.

Một khung:

```text
Khi [nguồn] tạo [sự kiện],
trên [đối tượng] trong [điều kiện/môi trường],
giải pháp phải [phản ứng],
được đánh giá bằng [phép đo, nhóm và mốc],
với [ngưỡng cùng các điều kiện phải giữ].
Bằng chứng: [nguồn và cách đối chiếu].
```

Kịch bản chất lượng không tự là chương trình kiểm tra chạy được. Vẫn cần dữ liệu, công cụ, người thực hiện và cách thu kết quả phù hợp.

## 2. Phân biệt tình huống chức năng và chất lượng

| Câu hỏi | Tình huống chức năng | Kịch bản chất lượng |
|---|---|---|
| Trọng tâm | Hành vi nào xảy ra với điều kiện này? | Hành vi phải có chất lượng gì trong điều kiện sử dụng hoặc tác động xác định? |
| Ví dụ phân cấp | Đúng 20 triệu, đủ chứng từ đến giám đốc. | Với tải và môi trường đã chốt, kết quả đúng phải đến trong mức thời gian quy định. |
| Ví dụ kiểm toán | Ghi sự kiện phân công với mã phiếu và kết quả. | Các sự kiện bắt buộc phải đủ nghĩa, đúng liên kết, truy xuất được trong điều kiện đã chốt. |
| Ví dụ khả năng dùng | Có thông báo yêu cầu bổ sung. | Người thuộc nhóm mục tiêu xác định được việc cần làm từ thông báo trong nhiệm vụ xác định. |

Hai loại thường liên kết hoặc nằm trong cùng tiêu chí. Không thể đánh giá chất lượng của một kết quả sai rồi coi toàn bộ yêu cầu đạt. Phản hồi sai cấp trong một giây không đạt phản hồi **đúng** trong hai giây; người hoàn thành nhanh bằng cách bỏ kiểm tra không chứng minh cách dùng phù hợp.

Một số tổ chức phân loại ranh giới chức năng/chất lượng khác nhau. Cần giữ nội dung, nguồn và cách kiểm chứng thay vì tranh luận nhãn. Một kịch bản có thể hỗ trợ nhiều yêu cầu, nhưng không vì vậy mà đếm cùng bằng chứng nhiều lần như các giao dịch độc lập.

## 3. Chốt điều kiện đo trước khi chọn ngưỡng

### 3.1. Xác định đối tượng và đơn vị

Yêu cầu, người, phiên làm việc, sự kiện và giao dịch tiền không thay thế nhau. Nếu đo tỷ lệ người hoàn thành nhiệm vụ, mẫu số là người theo quy ước. Nếu đo sự kiện có bản ghi đúng, mẫu số là các sự kiện bắt buộc thuộc phạm vi, không chỉ những dòng log đã xuất hiện.

Với gửi lại, cần phân biệt lần truyền với yêu cầu nghiệp vụ. Đếm 100 phản hồi không chứng minh có 100 giao dịch độc lập; ngược lại, cùng một yêu cầu được ghi tiền hai lần là sai lệch dù mọi phản hồi đều nhanh.

### 3.2. Xác định mốc và nhóm

| Loại phép đo | Nội dung cần chốt |
|---|---|
| Thời gian phản hồi | Bắt đầu ở bên gọi hay máy chủ, kết thúc khi nhận đủ phản hồi nào, có tính mạng/chờ không? |
| Tỷ lệ đúng hạn | Nhóm yêu cầu được gửi, được nhận hay hoàn tất; đúng/thành công nghĩa gì; xử lý lỗi/chưa xong ra sao? |
| Khả năng dùng | Nhóm người, nhiệm vụ, điều kiện hỗ trợ, cách tính đạt và phạm vi suy rộng. |
| Kiểm toán | Sự kiện bắt buộc, trường đúng nghĩa, liên kết, độ trễ, nguồn thời gian cùng người được truy xuất. |
| Khôi phục/vận hành | Điều kiện gián đoạn, trạng thái cần trở lại, dữ liệu nào phải đối chiếu và lúc nào xem là xong. |

Nếu dùng nhiều đồng hồ, phải có cách làm cho mốc so sánh có nghĩa. Nếu chỉ có các khoảng thời gian, chưa chắc tính được chính xác trung bình hoặc phân vị. Nếu còn yêu cầu chưa xong, không gán 0 để làm trung bình thấp hơn.

### 3.3. Xác định môi trường và dữ liệu

Cần bản giải pháp, cấu hình, tải, kích thước/cơ cấu dữ liệu, quyền, nguồn ngoài và giai đoạn đo theo mức liên quan. “Cùng một chức năng” trên môi trường khác có thể cho hành vi hoặc thời gian khác.

Môi trường và dữ liệu dùng phải phù hợp phạm vi được phép. Với tình huống có tiền hoặc hồ sơ nhạy cảm, dữ liệu giả lập thường đủ cho việc kiểm tra ví dụ; không tự tạo giao dịch thật chỉ để thử giới hạn. Chạy trên mô phỏng nguồn ngoài có thể hữu ích, nhưng phải nói điều gì đã mô phỏng và chưa kiểm chứng với đối tác thật.

## 4. Ngưỡng phải có căn cứ và quyền xác nhận

Một ngưỡng có thể xuất phát từ nhu cầu người dùng, mục tiêu vận hành, ràng buộc đã xác nhận hoặc giới hạn thực tế. BA đề xuất, phân tích tác động và cùng vai trò có quyền chốt theo cách tổ chức. Không tự dùng hai giây, 99,9% hoặc một số người cố định như mức chuẩn cho mọi tình huống.

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Quy tắc bắt buộc đã có | Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. | Giữ đúng, không cho chỉ tiêu tốc độ bù sai quyền. |
| Mức chất lượng đề xuất | Ít nhất 95% kết quả đúng/thành công không quá hai giây trong bài thử cụ thể. | Ghi đề xuất, điều kiện, căn cứ và người xác nhận trước dùng nghiệm thu. |
| Tiêu chí buổi thử khả năng dùng | Ít nhất 8/10 người trong nhóm thử hoàn thành không cần giải thích. | Chốt trước, nêu nhóm và giới hạn, không tự suy tỷ lệ toàn tổ chức. |
| Khoảng trống cần làm rõ | Độ trễ ghi kiểm toán chưa có mức. | Ghi câu hỏi, tác động, nguồn và thời điểm cần quyết định. |

### Không bù trừ điều kiện độc lập

Một bộ yêu cầu có thể cần đồng thời đúng nghiệp vụ, thời gian, lỗi, quyền và dấu vết. Đạt ba trong bốn không tự thành đạt nếu điều kiện thứ tư bắt buộc. Không lấy điểm trung bình để hợp thức hóa hoàn tiền trùng hoặc duyệt sai thẩm quyền.

Cần phân biệt ngưỡng trên một mẫu với tuyên bố toàn hệ thống. Không có lỗi trong 20 ca hỗ trợ chính 20 ca; chưa bảo đảm không lỗi mọi tải, kênh, thời gian. Nếu quyết định cần độ chắc chắn cao hơn, phải thiết kế phạm vi cùng phương pháp phù hợp.

### Tránh thay cách tính sau kết quả

Nếu 95% là tỷ lệ kết quả đúng/thành công trong hai giây, không được đưa phản hồi lỗi nhanh vào tử số để báo đạt. Nếu đổi định nghĩa vì lý do tốt, ghi phiên bản, lý do và khả năng so sánh; không sửa lịch sử như thể tiêu chí cũ chưa tồn tại.

## 5. Các kịch bản chất lượng minh họa

Toàn bộ ngưỡng số phần này là **giả lập để luyện cách viết**, chưa phải mặc định cho sản phẩm thật. Điều kiện tải, môi trường hoặc nhóm phải được chốt trong kế hoạch trước khi kiểm tra.

### QS-01 — Phản hồi phân cấp đúng trong tải xác định

| Thành phần | Nội dung minh họa |
|---|---|
| Nguồn/sự kiện | Bên gọi gửi một lô 20 yêu cầu phân cấp độc lập, đủ điều kiện. |
| Đối tượng | Chức năng kiểm tra và phân cấp trên bản/môi trường được nhận diện. |
| Điều kiện | Dữ liệu tiền/chứng từ, kênh, cách phát lô, tải nền và nguồn ngoài đã ghi trong kế hoạch. Theo dõi đến kết quả hoặc quá hạn đã định nghĩa. |
| Phản ứng | Kết quả phân cấp đúng, thành công; không bỏ điều kiện nghiệp vụ dưới tải. |
| Phép đo/ngưỡng | Ít nhất 95% tổng 20 yêu cầu có kết quả đúng/thành công trong không quá hai giây, theo mốc bên gọi gửi đến nhận đủ kết quả. |
| Bằng chứng | Mã yêu cầu, đầu vào, mốc, kết quả nghiệp vụ và nguồn đối chiếu; báo lỗi, chậm và chưa xong. |

Một phản hồi sai cấp hoặc lỗi không đạt tử số dù nhanh. 95% của 20 nghĩa cần ít nhất 19 yêu cầu đạt trong chính lô này. Cách tạo tải, hạn chờ và xử lý chưa hoàn tất cần được xác định trước chạy; không dùng lô hoàn tất nhanh rồi bỏ các yêu cầu bị kẹt.

### QS-02 — Bằng chứng kiểm toán đủ, đúng và kịp thời

Nguồn tác động là 12 sự kiện nghiệp vụ đã được xác định phải ghi. Đối tượng là nguồn kiểm toán của bản/môi trường thử, với quyền tra cứu theo phân công. Phản ứng mong muốn là mỗi sự kiện có bản ghi đủ trường bắt buộc, đúng mã phiếu/yêu cầu, đúng kết quả và truy xuất được.

Một tiêu chí giả lập: **12/12 sự kiện** có bản ghi đúng, đủ và truy xuất được trong **không quá năm giây** từ mốc sự kiện đã được định nghĩa. Nguồn thời gian và cách đối chiếu phải đủ phù hợp để tính khoảng này.

Mẫu số là 12 sự kiện phải có, không phải số dòng log tìm thấy. Một bản ghi nhanh nhưng liên kết nhầm phiếu không đạt. Hai dòng trùng không bù cho một sự kiện thiếu. Dấu vết chứa dữ liệu bí mật không cần thiết vẫn là vấn đề dù tỷ lệ ghi đủ tốt; quyền truy cập, bảo vệ và lưu giữ cần yêu cầu riêng.

### QS-03 — Hiểu thông báo trả bổ sung

Nguồn là người thuộc nhóm mục tiêu thử nhiệm vụ chuẩn bị/bổ sung theo dữ liệu giả lập. Đối tượng là thông báo sau khi tiền hợp lệ nhưng chứng từ thiếu. Điều kiện gồm đúng loại nhiệm vụ, bản thông báo, thiết bị, ngôn ngữ và mức hỗ trợ được nêu.

Tiêu chí giả lập: ít nhất **8/10 người** xác định đúng phần cần bổ sung và bước tiếp theo mà không được người điều phối giải thích nội dung. Ghi người cần giúp, không hoàn thành, hiểu khác và công sức khi mục đích cần. Nếu có giới hạn thời gian, cần chốt trước; bài không tự thêm một mốc phút.

Đạt 8/10 chỉ đạt tiêu chí buổi thử, chưa chứng minh 80% toàn tổ chức sẽ hiểu hoặc không cần hỗ trợ. Hai người còn lại vẫn cho dữ kiện cần phân tích, nhất là khi có nhu cầu tiếp cận hoặc tình huống khác.

### QS-04 — Gửi lại hoàn tiền trong tải thử mà không nhân đôi tiền

Bối cảnh độc lập: đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Hai yêu cầu độc lập đã thành công một lần; tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Trong một bài thử giả lập có nhiều bản gửi lại cùng mã/nội dung của yêu cầu 200.000 đồng, phản ứng cần giữ là trả kết quả cũ, cùng mã giao dịch và **không tạo thêm khoản tiền ra**. Nếu đo phản hồi hai giây, phải ghi cách phát tải/mốc/đếm, nhưng tốc độ không làm điều kiện không ghi trùng trở thành tùy chọn.

Không khử trùng theo số tiền vì hai yêu cầu độc lập có thể cùng giá trị. Cùng mã khác nội dung, gửi đồng thời và kết quả chưa rõ cần ca riêng theo căn cứ; không mặc định mọi trường hợp đều là bản gửi lại an toàn.

## 6. Giữ quy tắc cùng ý nghĩa đo nghiệp vụ

### Duyệt phiếu

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ hoặc đổi 0 thành số dương. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công không tự chấp thuận khoản chi.

Kịch bản QS-01 chỉ xét lô đủ điều kiện, nên cần các ca chức năng riêng cho đầu vào sai và chứng từ thiếu. Một kịch bản chất lượng hẹp không làm các điều kiện ngoài lô biến mất khỏi phạm vi giải pháp.

Đo chờ nghiệp vụ riêng:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình. Đạt phản hồi phần mềm hai giây không tự chứng minh chờ người duyệt giảm; cần tải, năng lực cùng dữ liệu vận hành.

### Tích hợp giao hàng

Bối cảnh độc lập: đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Có thể xây kịch bản dưới tải, nhưng phản ứng đúng vẫn cần phân biệt thời điểm xảy ra/nhận, bản gửi lại và nguồn tham chiếu cho sự kiện thiếu.

Không đếm trùng thành sự kiện mới, không lùi trạng thái chỉ theo bản đến sau, không tự bịa sự kiện để đạt tỷ lệ đầy đủ. Tốc độ tiếp nhận và số thông điệp khác với số sự kiện nghiệp vụ đúng; chọn mẫu số theo khẳng định.

Các bối cảnh dùng chung cách viết kịch bản, không cộng số liệu hoặc áp ngưỡng duyệt phiếu sang giao hàng/hoàn tiền.

## 7. Từ kịch bản đến kế hoạch kiểm chứng

Một hồ sơ ngắn cần nối:

```text
Mã yêu cầu chất lượng → mã kịch bản → kế hoạch/điều kiện thử
→ dữ liệu và bản giải pháp → kết quả thực tế → sai lệch/quyết định
```

Chuẩn bị:

- Nguồn yêu cầu, người xác nhận mức và phạm vi được kiểm tra.
- Dữ liệu, trạng thái đầu, cách tạo sự kiện/tải cùng môi trường phù hợp.
- Phép đo, công cụ, nguồn thời gian, tiêu chí đúng nghiệp vụ và dữ liệu đối chiếu.
- Cách nhận diện lỗi, quá hạn, chưa xong, thiếu/mất hoặc liên kết sai.
- Người thực hiện, người rà bằng chứng cùng cách lưu trong quyền phù hợp.

Không cần mọi bài thử có một bộ hồ sơ dài, nhưng phải đủ để người khác hiểu điều gì đã được kiểm tra. Ảnh kết quả không ghi bản/môi trường hoặc biểu đồ không nêu mẫu số có thể chưa đủ cho quyết định.

Khi có sai lệch, kiểm tra dữ liệu và điều kiện trước khi kết luận. Nếu cần sửa tiêu chí vì phát hiện nó không phản ánh nhu cầu, ghi quyết định cùng phiên bản và xem tác động. Không đổi mức chỉ để bài thử đạt, không xóa bằng chứng lỗi sau kiểm tra lại.

Kịch bản mới có thể cần phối hợp cùng kịch bản cũ: tăng tải có ảnh hưởng kiểm toán, kiểm soát quyền có ảnh hưởng thời gian và thông báo có làm thay đổi khả năng dùng. Chọn phần liên quan theo tác động, không mở rộng thử vô hạn khi chưa có lý do.

## 8. Đọc kết quả và ra quyết định

Một bản kết quả nên tách:

| Nội dung | Cách diễn đạt |
|---|---|
| Đã kiểm chứng | Điều kiện, số liệu và khẳng định đạt/chưa đạt cụ thể. |
| Chưa được kiểm chứng | Kênh, tải, nhóm, phiên bản hoặc ngoại lệ ngoài phạm vi. |
| Dữ liệu thiếu | Phần chưa hoàn tất, không có mốc, bản ghi sai liên kết hoặc nguồn chưa rõ. |
| Tác động | Hành vi, quyền, tiền, khả năng dùng hoặc quyết định bị ảnh hưởng. |
| Bước tiếp | Điều tra, sửa, kiểm tra lại hoặc quyết định phạm vi/mốc đúng thẩm quyền. |

Có thể một tiêu chí đạt và tiêu chí khác chưa đạt. Một ngưỡng thử đề xuất cần được xem theo cơ chế quyết định; quy tắc bắt buộc về tiền hoặc thẩm quyền không bị bỏ vì điểm tổng cao.

Nếu muốn tuyên bố phát hành, còn cần điều kiện sẵn sàng cùng quyết định triển khai theo tổ chức. Nếu muốn tuyên bố giá trị đạt, cần dữ liệu sau sử dụng. Không dùng bảng thử chất lượng để thay tất cả những bằng chứng đó.

## 9. Bài thực hành: bốn kịch bản độc lập

### Đề bài và dữ liệu giả lập

Dùng QS-01–04 ở mục 5 với các điều kiện chi tiết đã được kế hoạch thử xác nhận cho bài tập. Mọi con số vẫn là giả lập. Không cộng mẫu số của bốn bài thành một tỷ lệ chung; chúng có đơn vị và mục đích khác nhau.

**K1 — Phản hồi phân cấp.** Lô 20 yêu cầu đủ điều kiện, độc lập, tất cả có kết quả và đủ mốc. Có 18 kết quả đúng/thành công trong không quá hai giây, một đúng/thành công mất ba giây và một trả trong một giây nhưng phân sai cấp. Trường hợp sai là phiếu đúng 20 triệu, đủ chứng từ bị phân trưởng bộ phận. Ngưỡng là ít nhất 95% tổng 20 đúng/thành công không quá hai giây.

**K2 — Kiểm toán.** Có 12 sự kiện bắt buộc thuộc phạm vi. Mười sự kiện có bản ghi đúng, đủ trường, truy xuất được trong năm giây. Một sự kiện có bản ghi trong một giây nhưng gắn nhầm mã phiếu; một sự kiện chưa có bản ghi tại mốc đã qua năm giây. Tiêu chí là 12/12 đúng, đủ và kịp mức đã nêu. Không có bản trùng hoặc dữ liệu bổ sung khác.

**K3 — Khả năng hiểu thông báo.** Mười người thuộc nhóm thử, mỗi người một nhiệm vụ theo cùng tiêu chí. Tám người xác định đúng việc cần bổ sung và bước tiếp mà không được giải thích; một người làm được sau khi được giải thích; một người chưa hoàn thành. Tiêu chí buổi thử là ít nhất 8/10 không cần giải thích. Không có số liệu đại diện toàn bộ người dùng hoặc thời gian riêng của mỗi người.

**K4 — Gửi lại hoàn tiền.** Đơn 900.000 đồng đã có hai khoản thành công độc lập 300.000 và 200.000 đồng; sau đó gửi 100 bản lại cùng mã/nội dung của yêu cầu 200.000 đồng. Cả 100 phản hồi không quá hai giây. Nguồn tiền được xác nhận cho thấy hệ thống ghi thêm một khoản 200.000 đồng do bản gửi lại. Một tiêu chí phản hồi của bài thử là mọi bản lại phản hồi trong hai giây; điều kiện bắt buộc là không ghi thêm tiền cho cùng yêu cầu, trả kết quả cũ và giữ tổng 500.000 đồng.

Một thành viên đề nghị: “K1 có 19 phản hồi nhanh nên đạt; K2 ghi được 11 dòng là gần đủ; K3 chứng minh 80% toàn tổ chức hiểu; K4 nhanh cả 100 nên bỏ qua một khoản trùng. Lấy điểm trung bình thì phát hành được”.

Thực hiện:

1. Tóm tắt sáu thành phần của một kịch bản bất kỳ, chỉ rõ nhóm, đơn vị, mốc, điều kiện và bằng chứng.
2. Tính/đánh giá từng kịch bản theo chính tiêu chí, giữ kết quả đúng/thành công và liên kết dữ liệu.
3. Chỉ ra những điều chưa kết luận được, kể cả mức phổ biến, thời gian trung bình, nguyên nhân và trạng thái phát hành.
4. Giải thích vì sao không được bù lỗi tiền hoặc thẩm quyền bằng tốc độ và điểm tổng.
5. Viết lại nhận xét của thành viên thành bản kết quả có phạm vi và bước tiếp.
6. Nêu các ca cần chạy lại sau sửa, giữ đúng ca đã để lọt cùng phần liên quan; không chỉ thay ngưỡng để báo đạt.

Hãy tự đối chiếu trước khi đọc phần giải.

### Tự đối chiếu

**1. Phép tính và kết luận theo từng kịch bản**

| Kịch bản | Kết quả đúng | Đối chiếu |
|---|---|---|
| K1 | 18/20 = 90% đúng/thành công trong hai giây. | Không đạt 95%; cần ít nhất 19/20. Phiếu sai cấp nhanh không được tính đạt. |
| K2 | 10/12 ≈ 83,33% sự kiện có bản ghi đúng, đủ và đúng hạn. | Không đạt 12/12. Có 11 dòng không nghĩa 11 sự kiện đạt; bản sai mã không đủ căn cứ. |
| K3 | 8/10 = 80% không cần giải thích trong buổi thử. | Đạt ngưỡng 8/10 của buổi; vẫn cần tìm chỗ vướng ở hai người còn lại và giữ giới hạn mẫu. |
| K4 | 100/100 phản hồi trong mức thời gian; có thêm khoản hoàn trùng. | Đạt chỉ tiêu thời gian riêng, không đạt điều kiện tiền/cùng kết quả bắt buộc. Không được mở luồng dựa trên tốc độ. |

K4 thực tế sẽ có tổng 700.000 đồng và phần giá trị chưa hoàn 200.000 đồng nếu chỉ cộng các khoản được nguồn xác nhận, nhưng đây là **kết quả sai cần xử lý**, không phải đáp án được chấp nhận của tình huống. Kết quả đúng phải giữ 500.000 đồng, còn 400.000 đồng; việc sửa giao dịch tiền đã phát sinh cần đúng thẩm quyền, không tự xóa lịch sử hoặc bịa một khoản đảo.

**2. Sáu thành phần minh họa cho K1**

Nguồn là bên gọi tạo lô; sự kiện là gửi 20 yêu cầu phân cấp; đối tượng là chức năng trên bản/môi trường đã được nhận diện; điều kiện gồm dữ liệu đủ điều kiện, cách phát tải, kênh và mốc bên gọi theo kế hoạch; phản ứng là phân cấp đúng và có kết quả thành công; phép đo là số vừa đúng/thành công vừa không quá hai giây chia tổng 20, ngưỡng 95%.

Bằng chứng gồm từng mã yêu cầu, tiền/chứng từ, cấp mong đợi/thực tế, hai mốc và bản giải pháp. Một biểu đồ thời gian không chứa ý nghĩa cấp duyệt chưa đủ kiểm chứng tử số này.

**3. Giới hạn cần giữ**

K1 chưa có từng giá trị thời gian của 18 phản hồi để tính chính xác trung bình; chưa đại diện mọi tải. K2 cho thiếu/sai liên kết trong mẫu, chưa giải thích cơ chế nguồn. K3 không ước lượng 80% toàn tổ chức, chưa có thời gian để tính trung bình hay bằng chứng mọi nhóm đều dễ dùng. K4 cho một lỗi ghi tiền trong điều kiện thử, chưa cho biết mọi cơ chế lỗi hoặc tần suất vận hành.

Chưa có bằng chứng phát hành, sẵn sàng hoặc mục tiêu giá trị sau sử dụng cho bất kỳ kịch bản nào. Không tự kết luận thời gian chờ người duyệt giảm từ tốc độ phản hồi phần mềm.

**4. Không bù trừ quy tắc bắt buộc**

Đúng 20 triệu đủ chứng từ phải thuộc giám đốc; phản hồi nhanh không biến trưởng bộ phận thành đúng cấp. Cùng yêu cầu hoàn không được ghi tiền thêm; tổng điểm cao không thay tính duy nhất của giao dịch. Ghi sai mã phiếu cũng không được coi đủ kiểm toán vì có nhiều dòng khác.

Mỗi tiêu chí hỗ trợ một khẳng định. Một điều kiện chưa đạt phải được xử lý hoặc đưa đến đúng quyết định trong giới hạn được phép; không lấy số lượng chỉ tiêu đạt làm quyền bỏ quy tắc bắt buộc.

**5. Bản kết quả minh họa**

> Trong các bài thử giả lập, K1 đạt 90% kết quả đúng/thành công trong hai giây, dưới mức 95%, đồng thời phát hiện sai cấp tại đúng 20 triệu. K2 có 10/12 sự kiện đáp ứng đủ điều kiện kiểm toán, còn một sai mã và một thiếu. K3 đạt 8/10 người tự xác định bước bổ sung theo tiêu chí buổi thử, chưa suy rộng toàn bộ người dùng. K4 đạt thời gian phản hồi nhưng phát sinh khoản hoàn trùng nên chưa đáp ứng điều kiện mở luồng. Cần xử lý các sai lệch, kiểm tra lại và cung cấp bằng chứng sẵn sàng theo phạm vi trước quyết định triển khai.

**6. Kiểm tra lại sau sửa**

K1 cần đúng ca 20 triệu cùng các ca sát ngưỡng, điều kiện đầu vào và phần tải liên quan. K2 cần xác minh nguồn 12 sự kiện, sửa liên kết, ghi/truy xuất đúng, kiểm tra không tạo bản trùng để bù thiếu. K3 có thể quan sát chỗ cần giải thích/chưa hoàn thành, điều chỉnh thông báo có căn cứ và thử lại theo nhóm/tiêu chí phù hợp; không xóa hai người khỏi mẫu để báo 100%.

K4 phải chạy lại cùng yêu cầu gửi nhiều lần và các ca đồng thời/xung đột liên quan theo nguồn, đối chiếu tiền cùng mã giao dịch và kết quả cũ. Giữ bằng chứng trước/sau cùng bản đã sửa; không chỉ đo 100 phản hồi nhanh. Nếu một thay đổi tác động nhiều kịch bản, kiểm tra phần liên quan theo phân tích tác động.

Kịch bản chất lượng đạt mục đích khi điều kiện, phép đo và ngưỡng giúp người đọc đưa ra cùng một kết luận có căn cứ. Chất lượng của đặc tả thể hiện ở việc giữ kết quả đúng, phần chưa biết và quyết định tiếp theo rõ ràng, thay vì chỉ thêm nhiều số vào một câu “hệ thống phải tốt”.