# Xác nhận kết quả khảo sát và giải quyết thông tin mâu thuẫn

Sau khảo sát, BA thường có nhiều lời kể, ghi chú, ví dụ và dữ liệu. Một phần có thể chính xác nhưng chỉ áp dụng cho một vai trò; một phần bị nghe sai; một phần phản ánh cách làm trái quy định; một phần là đề nghị tương lai. Xác nhận kết quả giúp kiểm tra cách hiểu và mức căn cứ trước khi dùng thông tin cho mô hình hoặc yêu cầu. Khi các nguồn khác nhau, BA cần giải quyết nội dung khác biệt thay vì chọn ý kiến thuận tiện nhất.

Bài học thuộc chương **Kỹ thuật khảo sát** của module **BUSINESS_ANALYSIS**. Công việc này giữ đường nối từ khảo sát đến BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát SQL. Nó cũng cần thiết khi xét hồ sơ nhà cung cấp, phối hợp API và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chuẩn bị nội dung khảo sát để xác nhận theo nguồn và phạm vi.
- Phân biệt xác nhận ghi nhận đúng, xác nhận nghiệp vụ và phê duyệt yêu cầu.
- Phân loại mâu thuẫn về nghĩa, phạm vi, thời điểm, dữ liệu và quy tắc.
- Dùng ví dụ cùng bằng chứng để làm rõ điều khác nhau.
- Ghi kết quả, phần còn mở và cập nhật những sản phẩm đã sử dụng thông tin cũ.

## 2. Xác nhận điều gì, với ai và để làm gì?

Không nên gửi một bản tổng hợp dài với câu hỏi chung “đúng hết chưa?” rồi coi không có bình luận là hoàn thành. Cần chia nội dung theo đối tượng và mục đích sử dụng.

| Nội dung cần xác nhận | Vai trò phù hợp | Kết quả có ý nghĩa gì? |
|---|---|---|
| Bản ghi phỏng vấn | Người đã cung cấp thông tin. | Kiểm tra BA ghi đúng lời kể và phạm vi của họ. |
| Thao tác hoặc luồng hiện trạng | Người trực tiếp thực hiện cùng các bên bàn giao liên quan. | Kiểm tra luồng phản ánh đúng phần đã được khảo sát. |
| Quy tắc nghiệp vụ | Người sở hữu hoặc được giao quyền xác nhận quy tắc. | Xác nhận nghĩa, phạm vi và nguồn có hiệu lực. |
| Dữ liệu và sự kiện | Chủ dữ liệu, kỹ thuật và vận hành có liên quan. | Xác minh nguồn, cấu trúc, nghĩa và phần được kiểm tra. |
| Ý nghĩa chỉ số | Người sở hữu kết quả phối hợp dữ liệu và BA. | Xác nhận phép đo phục vụ đúng mục đích và có giới hạn rõ. |
| Yêu cầu đủ để chuyển bước | Người được giao quyền phê duyệt yêu cầu. | Quyết định đối với phiên bản và phạm vi xác định. |

Một người có thể kiêm nhiều vai trò. Cần ghi họ xác nhận với trách nhiệm nào, không dùng chữ “nghiệp vụ” thay cho mọi thẩm quyền.

### 2.1. Xác nhận không tự mở rộng phạm vi bằng chứng

Người lập phiếu xác nhận “tôi thường bổ sung qua email” chưa chứng minh mọi đơn vị dùng cùng kênh. Kỹ thuật xác nhận một mẫu có trường thời gian chưa chứng minh tất cả bản ghi đều đầy đủ. Chủ quy trình xác nhận cách diễn đạt quy tắc chưa chứng minh hệ thống thật đang thực hiện đúng.

Một kết quả khảo sát được xác nhận có thể vẫn còn giới hạn. Mục tiêu là biết điều gì có đủ căn cứ cho quyết định hiện tại, không phải làm mọi nội dung có vẻ chắc chắn tuyệt đối.

## 3. Chuẩn hóa kết quả trước khi gửi xác nhận

### 3.1. Tách loại thông tin

Ghi riêng:

- Dữ kiện hoặc quan sát cùng nguồn, thời điểm và phạm vi.
- Phát biểu của người tham gia, có giữ mức chắc chắn và vai trò.
- Quy tắc được cung cấp hoặc được xác nhận có hiệu lực.
- Diễn giải hoặc giả thuyết của BA.
- Đề xuất thay đổi và mục đích phía sau.
- Câu hỏi, mâu thuẫn và quyết định còn thiếu.

Không chuyển “có lẽ” thành “luôn”, “cách tôi làm” thành “quy trình toàn công ty”, hoặc “có thể xây” thành “đã chấp thuận xây”. Những chuyển nghĩa này thường xuất hiện khi biên bản được rút gọn quá mức.

### 3.2. Tạo những mục có thể phản hồi cụ thể

Có thể gắn mã cho quy tắc, bước, câu hỏi và phát hiện. Mỗi mục nên đủ nhỏ để người xem chấp nhận hoặc chỉ ra điểm cần sửa mà không phải đồng ý với cả tài liệu.

Ví dụ:

```text
R-01: Kiểm tra số tiền là số nguyên dương trước bước chứng từ.
R-02: Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại, chưa chọn cấp.
Q-01: Ai xác nhận tiêu chí chứng từ đủ cho các loại phiếu trong phạm vi?
OBS-01: Trong mẫu đã quan sát, người gửi bổ sung qua email có mã phiếu.
LIM-01: Chưa khảo sát các kênh và đơn vị ngoài mẫu đó.
```

Tách OBS-01 với LIM-01 giúp người đọc không suy quan sát một mẫu thành quy định chung. Tách Q-01 khỏi quy tắc đã biết giúp nhóm tiếp tục phần rõ mà không tự tạo tiêu chí chứng từ.

### 3.3. Gói gửi xác nhận

Nên gồm mục tiêu, phiên bản, phạm vi cần xem, các mục đã biết, câu hỏi cần trả lời và mốc phản hồi theo kế hoạch. Với mô hình, kèm ví dụ làm rõ điểm quyết định. Với dữ liệu, kèm định nghĩa trường và mẫu có thể đối chiếu.

Người nhận cần biết họ đang được hỏi xác nhận thông tin, đóng góp chuyên môn hay ra quyết định. Không để tiêu đề “xin xác nhận” che một yêu cầu phê duyệt vượt phạm vi quyền của họ.

## 4. Nhận diện mâu thuẫn thật và khác biệt bối cảnh

Hai câu khác nhau chưa chắc trái nhau. Cần kiểm tra có nói về cùng đối tượng, thời điểm, giai đoạn và nghĩa thuật ngữ hay không.

| Dạng khác biệt | Ví dụ | Việc cần làm |
|---|---|---|
| Khác nghĩa | “Đã duyệt” là đã chọn người với bên này, đã đồng ý chi với bên khác. | Định nghĩa, ví dụ và ánh xạ trạng thái. |
| Khác phạm vi | Một bên nói kênh ứng dụng, bên kia nói email. | Ghi phạm vi và khảo sát điểm chuyển tiếp. |
| Khác thời điểm | Một người mô tả quy trình trước thay đổi, người khác mô tả hiện tại. | Kiểm tra phiên bản, hiệu lực và giao dịch tương ứng. |
| Thực tế khác quy định | Nhật ký cho thấy phiếu thiếu vẫn bị định tuyến. | Giữ cả kết quả đúng và hành vi quan sát; điều tra sai lệch. |
| Dữ liệu khác lời kể | Người dùng nhớ đã chuyển giám đốc, lịch sử chỉ có trưởng bộ phận. | Kiểm tra mã, lượt, thời điểm, nghĩa trường và nguồn đầy đủ. |
| Nguồn cùng phạm vi trái nhau | Hai bản cùng hiệu lực ghi hai kết quả khác nhau. | Xác minh nguồn và trình người có quyền giải quyết. |
| Đề xuất khác quy tắc | Người dùng muốn bổ sung chứng từ sau định tuyến. | Ghi đề nghị riêng, phân tích tác động; chưa tự đổi quy tắc. |

Mâu thuẫn không được giải quyết chỉ bằng cách chọn nguồn “chính thức” mà bỏ qua bằng chứng hành vi thật. Quy tắc xác định kết quả phải đạt; dữ liệu giúp biết đang xảy ra gì. Hai nguồn có thể cùng cần thiết để phân tích khoảng cách.

## 5. Quy trình làm rõ một mâu thuẫn

### Bước 1: Giữ từng nguồn

Ghi phát biểu, người và vai trò, tài liệu/phiên bản hoặc dữ liệu, thời điểm và phạm vi. Không xóa nội dung cũ trước khi biết vì sao khác nhau. Nếu bản ghi nghe sai, có thể sửa với dấu vết và nguồn đối chiếu.

### Bước 2: Viết điểm khác nhau bằng một câu trung tính

Ví dụ: “Nguồn A cho rằng số tiền hợp lệ đủ để chọn cấp; nguồn B yêu cầu đủ chứng từ trước.” Cách viết này cụ thể hơn “hai phòng không thống nhất”.

### Bước 3: Kiểm tra bối cảnh và thuật ngữ

Xác nhận cùng mã phiếu, lượt, thời điểm, loại giao dịch và nghĩa trạng thái. Nếu khác bối cảnh, ghi hai mô tả đúng trong phạm vi tương ứng; không ép thành một câu chung làm mất khác biệt.

### Bước 4: Dùng ví dụ phân biệt

Chọn đầu vào mà hai cách hiểu cho kết quả khác. Với ngưỡng, đúng 20.000.000 đồng làm rõ “trên” và “từ”. Với chứng từ, giữ cùng số tiền nhưng thay đủ/thiếu giúp làm rõ điều kiện chọn cấp.

### Bước 5: Tìm bằng chứng và đúng quyền

Tùy nội dung, có thể kiểm tra tài liệu có hiệu lực, quan sát, nhật ký, mẫu dữ liệu, thử nghiệm hoặc làm việc với chủ quy tắc. Người có thông tin chưa chắc có quyền sửa chính sách. Nếu cần quyết định vượt phạm vi, chuyển đúng cấp cùng tác động.

### Bước 6: Ghi kết quả và cập nhật liên kết

Kết quả có thể là đã sửa ghi nhận, đã tách hai bối cảnh, đã xác nhận quy tắc, đã ghi sai lệch thực tế hoặc vẫn chờ bằng chứng. Cần cập nhật BPMN, DMN, đặc tả, ca nghiệm thu, công thức hoặc kế hoạch có liên quan. Không chỉ đóng mục trong biên bản rồi để sản phẩm khác dùng cách cũ.

## 6. Trạng thái cần nói đúng mức hoàn thiện

| Trạng thái gợi ý | Khi dùng | Điều cần có để chuyển tiếp |
|---|---|---|
| Chưa kiểm tra | Nội dung mới tổng hợp. | Nguồn và kế hoạch xác nhận. |
| Đang làm rõ | Có câu hỏi hoặc mâu thuẫn. | Người xử lý, bằng chứng và mốc cần. |
| Đã xác nhận trong phạm vi | Người phù hợp xác nhận thông tin cụ thể. | Lưu nội dung, nguồn, phiên bản và giới hạn. |
| Đã quyết định có điều kiện | Người đủ quyền chấp thuận một phần hoặc theo điều kiện. | Tách phần được dùng và phần đang chờ. |
| Chờ cập nhật liên quan | Đã có kết quả nhưng mô hình/yêu cầu chưa sửa xong. | Cập nhật và kiểm tra nhất quán. |
| Hoàn tất xử lý | Đã có căn cứ, quyết định nếu cần và cập nhật liên kết. | Giữ lịch sử và điều kiện đánh giá lại. |

Đây là quy ước thực hành, có thể dùng trạng thái khác nếu nghĩa rõ. “Đã gửi” hoặc “đã họp” chỉ là hoạt động; chưa chứng minh nội dung đã được xác nhận. Quá hạn phản hồi không tự trở thành chấp thuận.

Khi câu trả lời một phần, ghi phần đã rõ và giữ phần còn mở. Nếu công cụ chỉ có một trạng thái tài liệu chung, cần ghi điều kiện hoặc chia nội dung để người thực hiện không hiểu nhầm mọi yêu cầu đã sẵn sàng.

## 7. Tình huống chính: xác nhận phiếu chi trước mô hình hóa chi tiết

### 7.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có tiêu chí chứng từ chi tiết, cơ chế ủy quyền hoặc toàn bộ điều kiện phê duyệt chi trong dữ kiện. Cần làm rõ những mục liên quan đến phạm vi mà chưa tự thêm quy tắc.

### 7.2. Những thông tin có vẻ mâu thuẫn

| Nguồn giả lập | Nội dung | Phân tích sơ bộ |
|---|---|---|
| Người gửi | “Phiếu 25 triệu của tôi đã lên giám đốc dù còn thiếu chứng từ.” | Lời kể gợi sai lệch, cần làm rõ nghĩa “lên”, mã phiếu và lịch sử. |
| Người kiểm tra | “Thiếu chứng từ phải trả lại trước.” | Phù hợp quy tắc, vẫn cần biết đang nói quy định hay mọi ca thực tế. |
| Kỹ thuật | “Trường approver hiện tại là giám đốc.” | Chưa cho biết lần chọn đầu, thời điểm đủ hồ sơ hoặc lịch sử thay đổi. |
| Chủ quy trình | “Quy tắc vẫn là đủ điều kiện mới chọn cấp.” | Xác nhận điều phải đạt trong phạm vi quyền, chưa phủ nhận khả năng có lỗi thực tế. |

Không nên kết luận người gửi nhớ sai vì chủ quy trình nói quy tắc không cho phép. Cũng không nên sửa quy tắc vì có một lời kể trái quy định. BA cần lấy đúng lượt và dấu thời gian để phân biệt hiện trạng với điều mong đợi.

### 7.3. Bằng chứng cần kiểm tra

Có thể cần mã phiếu, lượt, tình trạng chứng từ tại từng sự kiện, thời điểm chọn cấp, cấp được chọn lần đầu và lịch sử. Cấp hiện tại sau khi bổ sung có thể đúng mà vẫn chưa trả lời lần trước có bị định tuyến sớm không.

Nếu lịch sử không đủ, kết quả là chưa đủ bằng chứng xác nhận hành vi đã kể; không được tự kết luận chắc chắn đã sai hoặc chắc chắn chưa sai. Cần ghi giới hạn và cân nhắc yêu cầu ghi nhận cho lần sau trong phạm vi được phép.

## 8. Xác nhận cách đo trước khi kết luận hiện trạng

Có thể đề xuất để các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Kỹ thuật và dữ liệu xác nhận nguồn, nghĩa sự kiện, độ đầy đủ và cách liên kết. Chủ chỉ số xác nhận phạm vi và ý nghĩa sử dụng. Cần làm rõ giờ liên tục hay giờ làm việc, gửi lại, phiếu còn chờ và bản ghi không đánh giá được.

Phiếu không hợp lệ hoặc thiếu chứng từ vẫn được chọn cấp là vi phạm tiếp nhận, theo dõi riêng. Nếu mẫu số bằng 0 thì không có tập phiếu để tính, không tự mặc định sai cấp 0%.

Một nguồn dùng gửi lần đầu–quyết định cuối, nguồn khác dùng vào hàng chờ–bắt đầu xử lý có thể đều tính đúng phép trừ nhưng đo hai khoảng khác nhau. Cần đổi tên và nghĩa phù hợp, không chọn một số chỉ vì nhỏ hơn. Thiếu sự kiện bắt đầu xử lý thì chưa tính được chờ theo định nghĩa trên.

## 9. Bài thực hành: phân loại và xử lý kết quả khảo sát

### 9.1. Dữ kiện và nguồn giả lập

Dùng quy tắc mục 7. Nhóm đã thu các mục dưới đây; đây là dữ liệu tạo riêng cho bài, chưa phải kết luận đã xác nhận trong doanh nghiệp thật.

| Mã nguồn | Nội dung |
|---|---|
| S1 | Ghi chú phỏng vấn Mai: “Tôi bổ sung P-B qua email có mã phiếu; tôi không biết các bộ phận khác làm thế nào.” |
| S2 | Bản tổng hợp của BA: “Mọi bộ phận bổ sung qua email.” |
| S3 | Người kiểm tra nhắc quy tắc: “Tiền hợp lệ nhưng thiếu hồ sơ thì trả lại, chưa chọn cấp.” |
| S4 | Một người duyệt đề nghị: “Từ 20 triệu cứ chuyển giám đốc rồi bổ sung sau.” Chưa có quyền thay chính sách được xác minh. |
| S5 | Bản chuyển lời viết: “Giám đốc duyệt trên 20 triệu.” Đối chiếu phần nguồn rõ và dữ kiện tình huống là “từ 20 triệu”. |
| S6 | Kỹ thuật: “Bảng chính có cấp hiện tại; nhật ký chi tiết cần kiểm tra mới biết cấp đầu.” |
| S7 | Người làm báo cáo: “Tôi gọi thời gian từ gửi đến quyết định là chờ duyệt.” |
| S8 | Chủ quy trình được giao quyền xác nhận yêu cầu hiện hành: “Tôi xác nhận thứ tự và ngưỡng theo dữ kiện; danh mục đủ chứng từ cần làm rõ trước chức năng tự kiểm tra.” |

Ba giao dịch có bằng chứng được cung cấp đầy đủ trong phạm vi bài:

| Phiếu | Số tiền (đồng) | Chứng từ ở lần tiếp nhận | Hành vi ghi trong nhật ký giả lập |
|---|---:|---|---|
| P-A | 0 | Đủ | Báo số tiền không hợp lệ; không chọn cấp. |
| P-B | 25.000.000 | Thiếu | Chưa chọn cấp; trả lại bổ sung. Sau đó gửi lại đủ, mới chọn giám đốc. |
| P-C | 20.000.000 | Đủ | Chọn trưởng bộ phận ở lần đầu. |

Nhật ký P-B nêu thứ tự đã đối chiếu trong bài; không có dấu thời gian đủ để tính chờ. Ba phiếu không phải mẫu đại diện vận hành. Chưa có cấp hoặc dữ liệu cho những giao dịch ngoài bảng.

### 9.2. Yêu cầu

1. Phân loại S1–S8: thông tin có giới hạn, ghi nhận sai, đề nghị, lỗi chuyển lời, giới hạn dữ liệu, khác nghĩa hoặc xác nhận có điều kiện.
2. Xác định cách xử lý từng khác biệt, người cần tham gia và bằng chứng đủ dùng.
3. Đối chiếu P-A–P-C với quy tắc; phân biệt sai cấp và vi phạm tiếp nhận.
4. Viết ba mục còn mở với đầu mối và mốc trước quyết định liên quan.
5. Viết một bản tóm tắt được phép gửi kỹ thuật, thể hiện phần đã rõ và phần chưa được tự động hóa đầy đủ.
6. Nêu những chỉ số chưa thể tính, và nếu muốn tính tỷ lệ sai cấp lần đầu thì phải làm rõ đơn vị đếm, phạm vi theo thời điểm ra sao.

## 10. Tự đối chiếu

### 10.1. Nguồn và cách xử lý

| Nguồn | Kết quả phân tích | Cách xử lý |
|---|---|---|
| S1 | Lời kể về một người và một ca, có giới hạn rõ. | Xác nhận cách ghi với Mai, đối chiếu email nếu cần; chưa suy rộng. |
| S2 | BA đã mở rộng quá phạm vi S1. | Sửa biên bản và kiểm tra mô hình/yêu cầu đã dùng kết luận này. |
| S3 | Nhắc lại quy tắc có hiệu lực trong bài. | Dùng làm căn cứ đúng; phân biệt với kết luận mọi ca thực tế đều đúng. |
| S4 | Đề nghị trái thứ tự hiện hành, quyền thay chưa xác minh. | Ghi mục đích, tác động và trình đúng quyền nếu xem xét; chưa áp dụng. |
| S5 | Lỗi chuyển lời về mốc, đã có nguồn rõ để đối chiếu. | Sửa “trên” thành “từ”, kiểm tra ca đúng 20 triệu và liên kết. |
| S6 | Thông tin giới hạn về dữ liệu. | Kiểm tra nhật ký trước khi kết luận cấp đầu; không dùng cấp hiện tại thay thế. |
| S7 | Khoảng toàn trình đang bị đặt tên như chờ duyệt. | Làm rõ sự kiện, đổi tên phù hợp và kiểm tra nguồn cho định nghĩa chờ. |
| S8 | Xác nhận có điều kiện trong phạm vi quyền hiện hành. | Ghi phần thứ tự/ngưỡng đã rõ, phần tiêu chí còn mở và điều kiện chuyển bước. |

S4 không làm mâu thuẫn quy tắc biến mất bằng cách “thống nhất trung bình”. Chưa có quyết định thay đổi nên giữ đầy đủ thứ tự số tiền – chứng từ – chọn cấp.

### 10.2. Giao dịch

| Phiếu | Kết quả đúng | Đối chiếu nhật ký trong bài |
|---|---|---|
| P-A | Không hợp lệ, chưa chọn cấp. | Phù hợp điều kiện số tiền. |
| P-B | Khi thiếu: trả lại, chưa chọn cấp; sau gửi lại đủ: giám đốc. | Phù hợp thứ tự đã được cung cấp; không có vi phạm tiếp nhận theo nhật ký bài. |
| P-C | Giám đốc vì đúng mốc 20 triệu và đủ chứng từ. | Sai cấp ở lần định tuyến đầu. |

P-B là một phiếu có lượt tiếp nhận thiếu và lượt gửi lại đủ được mô tả riêng. Không được đếm nó thành hai phiếu độc lập hoặc dùng trạng thái sau để phủ nhận cần kiểm tra trạng thái trước. Bài cung cấp đủ thứ tự để đối chiếu quy tắc, chưa đủ mốc để tính thời gian chờ.

Nếu định nghĩa tỷ lệ sai cấp theo **phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu trong phạm vi dữ liệu**, P-B sau khi bổ sung và P-C là hai phiếu thuộc tập đó; P-C sai, tỷ lệ của hai phiếu là 1/2 = 50%. Cần ghi rõ “lần định tuyến đầu” của P-B xảy ra sau bổ sung, không phải lần tiếp nhận thiếu ban đầu. Đây chỉ là tính thử trong bộ giả lập, không phải tỷ lệ của mọi phiếu tổ chức.

Nếu mục tiêu khác, như đo theo lượt tiếp nhận hoặc mọi lượt định tuyến, cần công bố định nghĩa và dữ liệu tương ứng; không đổi mẫu số sau khi đã thấy kết quả. P-A không thuộc mẫu số này, còn vi phạm tiếp nhận là loại phải đánh giá riêng.

### 10.3. Các mục còn mở

| Mục | Đầu mối và người xác nhận | Bằng chứng và mốc |
|---|---|---|
| Danh mục chứng từ đủ theo loại phiếu. | BA phối hợp kiểm soát; chủ quy tắc đủ quyền xác nhận. | Tiêu chí, ví dụ đủ/thiếu và trách nhiệm; trước xây chức năng tự kiểm tra. |
| Nguồn cấp đầu và lịch sử gửi lại trong hệ thống thật. | Kỹ thuật/dữ liệu kiểm tra, BA làm rõ nghĩa với chủ quy trình. | Mẫu liên kết phiếu–lượt–sự kiện và độ đầy đủ; trước báo cáo sai cấp. |
| Nghĩa đo chờ và nguồn bắt đầu xử lý. | BA, vận hành, dữ liệu/kỹ thuật và chủ chỉ số. | Định nghĩa, nguồn và quyết định xử lý phần thiếu; trước chốt công thức báo cáo. |

Bản tóm tắt cho kỹ thuật có thể ghi: “Áp dụng kiểm tra số tiền nguyên dương, rồi chứng từ, rồi chọn cấp dưới/từ 20 triệu. Đúng mốc 20 triệu là giám đốc. Chưa chọn cấp khi thiếu chứng từ; tiêu chí chi tiết đủ đang chờ xác nhận nên phần tự kiểm tra chưa được coi đủ đầu vào. Mô tả email chỉ được ghi trong phạm vi ca đã khảo sát; lịch sử cấp đầu và dữ liệu chờ hệ thống thật vẫn cần kiểm tra.”

Cần đính kèm nguồn, phiên bản, người xác nhận, điều kiện và câu hỏi liên quan theo cơ chế làm việc. Bản tóm tắt không tự cho phép triển khai phần chưa đủ quyết định.

## 11. Xử lý mâu thuẫn trong các tình huống khác

### Hoàn tiền

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Một bên nói “nhận ba lần”, bên khác nói “có hai lần hoàn” có thể đang đếm hai đối tượng khác nhau. Cần phân biệt lần nhận thông điệp, yêu cầu và giao dịch hoàn theo mã, trạng thái và nguồn.

Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Chưa có bằng chứng xử lý thì không kết luận nhận trùng đồng nghĩa hoàn thừa. Ngược lại, hệ thống báo tránh trùng cũng cần được đối chiếu với giao dịch thực tế.

### Fit–Gap và hồ sơ nhà cung cấp

Fit–Gap so sánh hai CRM. “Đáp ứng” có thể được một bên dùng cho tính năng có sẵn, bên khác dùng cho khả năng sau tùy biến. Cần thống nhất nghĩa, điều kiện, chi phí và bằng chứng trước kết luận.

Lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với Fit–Gap. Nếu một bên nói đủ điều kiện nhưng bằng chứng chưa có, cần xác minh đúng tiêu chí và nguồn. Bên chưa chứng minh đủ điều kiện bị loại trước chấm điểm. Điểm tổng cao hoặc ý kiến ủng hộ không bù được phần bắt buộc chưa được chứng minh.

### API giao hàng

Sự kiện có thể sai thứ tự, trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. “Đã gửi”, “đã nhận” và “đã xử lý” nói về các bước khác nhau. Thứ tự nhận cũng chưa chắc là thứ tự sự kiện xảy ra. Cần kiểm tra mã, thời điểm, trạng thái xử lý và nguồn kỳ vọng.

Chưa thấy sự kiện chưa đủ kết luận thất lạc nếu chưa có điều kiện chờ đã thống nhất. Khi nguồn đủ cho thấy thiếu hoặc xử lý sai, cần đúng đầu mối xác nhận trách nhiệm và cách khôi phục. Không để tranh luận hai hệ thống che mất đối tượng và bước cụ thể cần sửa.

## 12. Hoàn tất xác nhận bằng một kết quả truy lại được

Một bản ghi hoàn tất nên cho biết mục nào được xác nhận, bởi ai với vai trò và quyền gì, dựa trên nguồn nào, áp dụng cho phạm vi/phiên bản nào, còn điều kiện gì và các liên kết đã được cập nhật ra sao. Nếu chưa giải quyết được mâu thuẫn, ghi việc đang chờ và phần công việc bị ảnh hưởng.

Trong hồ sơ năng lực BA, có thể lưu một ví dụ từ hai nguồn trái nhau đến kết quả đã làm rõ, kèm câu hỏi phân biệt và thay đổi trong mô hình hoặc yêu cầu. Giá trị nằm ở việc giúp nhóm dùng đúng thông tin cho quyết định, không chỉ có một biên bản ghi rằng các bên đã tham gia rà soát.