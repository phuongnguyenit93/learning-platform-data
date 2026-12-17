# Xây dựng phát biểu vấn đề và mô tả cơ hội kinh doanh

“Cần thêm nút duyệt nhanh” là một đề xuất giải pháp. “Người duyệt làm chậm” là một nhận định về nguyên nhân. “Phiếu chi có thời gian chờ dài và bị chuyển sai cấp” mô tả tình trạng, nhưng vẫn cần biết phạm vi, bằng chứng và ảnh hưởng. BA giúp nhóm chuyển những phát biểu ban đầu thành một vấn đề đủ rõ để khảo sát và một cơ hội đủ cụ thể để so sánh các phương án.

Trong chương **Vấn đề và phạm vi** của module **BUSINESS_ANALYSIS**, phát biểu vấn đề là căn cứ cho các công việc tiếp theo: khảo sát, BPMN, phân tích chênh lệch, quy tắc DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị. Nếu phát biểu sai, nhóm có thể xây đúng chức năng cho một vấn đề chưa được chứng minh.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Viết phát biểu vấn đề có đối tượng, bối cảnh, khoảng cách, bằng chứng và tác động.
- Phân biệt triệu chứng, nguyên nhân giả định, nhu cầu, mục tiêu và giải pháp.
- Mô tả cơ hội kinh doanh mà chưa khóa vào một công nghệ hoặc nhà cung cấp.
- Dùng số liệu đúng phạm vi và công bố giới hạn bằng chứng.
- Kiểm tra phát biểu bằng câu hỏi phản biện và tình huống cụ thể.

## 2. Một phát biểu vấn đề cần trả lời điều gì?

Phát biểu vấn đề mô tả một tình trạng hoặc khoảng cách cần giải quyết, đối tượng chịu ảnh hưởng và vì sao nó đáng được quan tâm. Nó không cần chứa đầy đủ mọi phân tích nguyên nhân, nhưng phải tránh trình bày nguyên nhân chưa xác minh như sự thật.

Có thể dùng năm thành phần:

| Thành phần | Câu hỏi | Ví dụ loại thông tin cần có |
|---|---|---|
| Bối cảnh và phạm vi | Đang nói về quy trình, đơn vị, kênh hoặc giai đoạn nào? | Khâu tiếp nhận và chọn cấp duyệt phiếu chi. |
| Đối tượng chịu ảnh hưởng | Ai bị cản trở và cản trở công việc gì? | Người gửi, người kiểm tra và người duyệt phải xử lý chuyển lại. |
| Tình trạng hoặc khoảng cách | Hiện trạng khác với điều cần đạt ở đâu? | Phiếu đủ điều kiện được chọn sai cấp; phiếu thiếu điều kiện vẫn vào hàng chờ. |
| Bằng chứng | Nguồn nào, thời điểm nào, mẫu nào hỗ trợ nhận định? | Nhật ký hoặc mẫu phiếu đã kiểm tra, với giới hạn được nêu. |
| Tác động và ý nghĩa | Vì sao cần giải quyết? | Công việc sửa sai, chờ và khả năng kiểm soát quy trình bị ảnh hưởng. |

Không phải lúc nào cũng có đủ dữ liệu ngay. Khi bằng chứng còn thiếu, hãy ghi “có phản ánh”, “trong mẫu khảo sát” hoặc “cần xác minh” đúng với mức hiểu biết, thay vì tạo con số hoặc dùng từ “luôn luôn”.

### 2.1. Mẫu viết khởi đầu

```text
Trong [bối cảnh/phạm vi], [đối tượng] đang gặp [tình trạng hoặc khoảng cách].
Bằng chứng ban đầu từ [nguồn, thời điểm, phạm vi] cho thấy [điều quan sát được].
Điều này [tác động đã biết hoặc tác động cần kiểm chứng].
Còn cần làm rõ [nguyên nhân, phạm vi hoặc dữ liệu chưa đủ].
```

Đây là khung tư duy, không bắt buộc mỗi phát biểu có đúng bốn câu. Một đoạn ngắn vẫn đủ nếu người đọc hiểu cùng một vấn đề và biết điều gì chưa được chứng minh.

## 3. Tách vấn đề khỏi những thành phần dễ bị trộn

| Phát biểu | Bản chất | Cách BA xử lý |
|---|---|---|
| “Phiếu 20 triệu đồng bị chuyển trưởng bộ phận.” | Một quan sát cụ thể, nếu có bằng chứng. | Đối chiếu điều kiện và quy tắc; kiểm tra phạm vi lỗi. |
| “Mọi phiếu đều bị gửi sai.” | Kết luận rộng. | Yêu cầu bằng chứng và giới hạn; không suy từ một ca. |
| “Do người duyệt thiếu trách nhiệm.” | Quy kết nguyên nhân chưa đủ căn cứ. | Phân tích luồng, trách nhiệm và dữ liệu trước khi kết luận. |
| “Phải mua phần mềm mới.” | Đề xuất hoặc quyết định giải pháp cần xác minh. | Hỏi mục tiêu, quyền quyết định và các lựa chọn còn mở. |
| “Cần giảm chuyển lại giữa các cấp.” | Nhu cầu hoặc kết quả mong muốn. | Liên kết với vấn đề và cách đo. |
| “Giảm sai cấp còn dưới một mức cụ thể.” | Mục tiêu định lượng, nếu đã được thống nhất. | Kiểm tra đường cơ sở, tính khả thi, thời điểm và người sở hữu. |

### 3.1. Vấn đề có thể rõ trước khi nguyên nhân rõ

Không phải tìm được nguyên nhân gốc mới được viết vấn đề. Nếu dữ liệu xác nhận phiếu đủ điều kiện bị chọn sai cấp, đó là một khoảng cách so với quy tắc. BA có thể mô tả khoảng cách và tiếp tục khảo sát vì sao xảy ra.

Ngược lại, không nên dùng một nhãn như “lỗi hệ thống” khi chưa biết sai lệch đến từ quy tắc cấu hình, dữ liệu nhập, thao tác ngoài hệ thống hay cách đối soát.

### 3.2. Không gắn giải pháp vào cách diễn đạt khoảng cách

“Chưa có tự động hóa” chưa chắc là vấn đề. Nếu tổ chức đang xử lý thủ công nhưng đáp ứng nhu cầu với chi phí và rủi ro phù hợp, thiếu tự động hóa tự nó chưa chứng minh cần đầu tư.

Hãy mô tả hành vi hoặc kết quả đang gây khó: phải nhập lại dữ liệu, chọn sai cấp, không biết trạng thái hoặc không truy được lịch sử. Sau đó so sánh thay đổi quy trình, hướng dẫn, phân công, công cụ hoặc các phương án kết hợp.

## 4. Mô tả cơ hội kinh doanh: kết quả có thể đạt nếu thay đổi phù hợp

Cơ hội là khả năng tạo thêm giá trị hoặc đạt kết quả tốt hơn trong một bối cảnh. Nó có thể xuất phát từ vấn đề hiện tại, năng lực mới, nhu cầu chưa được phục vụ hoặc cách tổ chức công việc hiệu quả hơn.

Một mô tả cơ hội nên làm rõ:

- Ai có thể nhận giá trị và việc gì được cải thiện.
- Cơ chế tạo ra kết quả, ở mức giả thuyết có thể kiểm tra.
- Điều kiện và giới hạn phải giữ.
- Cách đánh giá kết quả và những bằng chứng còn thiếu.
- Những lựa chọn còn mở, thay vì chỉ một sản phẩm được định sẵn.

### 4.1. Mẫu mô tả cơ hội

```text
Có cơ hội giúp [đối tượng] đạt [kết quả]
bằng cách cải thiện [năng lực/quy trình hoặc điều kiện cần thay đổi].
Cần duy trì [ràng buộc] và đánh giá bằng [chỉ số/bằng chứng].
Giá trị kỳ vọng, chi phí và điều kiện thực hiện cần được xác minh trước quyết định đầu tư.
```

Ví dụ: “Có cơ hội giúp người gửi và người duyệt giảm công việc chuyển lại bằng cách thống nhất kiểm tra đầu vào, trạng thái bổ sung và chọn cấp. Thay đổi phải giữ thứ tự số tiền – chứng từ – cấp duyệt. Kết quả được đánh giá bằng sai cấp, vi phạm tiếp nhận và thời gian chờ theo định nghĩa thống nhất; mức cải thiện và chi phí cần được phân tích.”

### 4.2. Cơ hội không phải lời hứa chắc chắn

“Chắc chắn giảm 50% thời gian chờ” cần căn cứ mà một phát biểu ban đầu thường chưa có. Cách viết phù hợp hơn là nêu kết quả kỳ vọng, cơ chế tác động và cách kiểm chứng.

Không phải cơ hội nào cũng cần quy đổi ngay thành tiền. Có thể xem khả năng kiểm soát, độ tin cậy, công sức sửa sai hoặc trải nghiệm, nhưng phải chỉ ra cách đánh giá phù hợp và các chi phí liên quan. Một lợi ích dự kiến chưa được xác nhận vẫn là giả thuyết cần theo dõi.

## 5. Thu bằng chứng trước khi làm phát biểu có vẻ chắc chắn

### 5.1. Những nguồn có thể dùng

| Nguồn | Có thể giúp trả lời | Giới hạn cần kiểm tra |
|---|---|---|
| Phỏng vấn | Ai gặp khó, tình huống nào, tác động được cảm nhận. | Trí nhớ, góc nhìn riêng và khả năng đại diện. |
| Quan sát thao tác | Công việc thực tế và điểm bàn giao. | Phạm vi quan sát có thể nhỏ hoặc bị ảnh hưởng bởi bối cảnh. |
| Tài liệu/quy tắc | Kết quả nào được yêu cầu, ai có quyền. | Phiên bản, hiệu lực và cách áp dụng thực tế. |
| Nhật ký/dữ liệu | Thời điểm, trạng thái, số lượng và quan hệ giao dịch. | Thiếu trường, sai nghĩa, bản trùng, dữ liệu chưa liên kết. |
| Khiếu nại hoặc yêu cầu hỗ trợ | Tình huống gây khó và điều cần điều tra. | Không đại diện toàn bộ người dùng hoặc mọi giao dịch. |

Nên kết hợp nguồn khi cần. Số liệu cho thấy sai lệch nhưng chưa giải thích hết nguyên nhân; phỏng vấn đưa ra giả thuyết nhưng chưa lượng hóa được toàn bộ mức ảnh hưởng.

### 5.2. Kiểm tra ngôn ngữ theo bằng chứng

- “Trong sáu phiếu giả lập” khác với “trong toàn doanh nghiệp”.
- “Hai trong bốn phiếu đủ điều kiện sai cấp” khác với “một nửa mọi phiếu sai cấp”.
- “Thời gian chờ quan sát được” khác với “thời gian lãng phí có thể loại bỏ hoàn toàn”.
- “Có khả năng giảm công sức sửa” khác với “đã tiết kiệm chi phí nhân sự”.

Mỗi kết luận phải giữ đúng đối tượng, mẫu số và thời điểm của bằng chứng.

## 6. Tình huống giả lập: xây phát biểu từ dữ liệu phiếu chi

### 6.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

### 6.2. Dữ liệu thực hành

Dưới đây là bộ dữ liệu giả lập riêng của bài để luyện viết phát biểu. Tất cả thời điểm thuộc cùng ngày giả lập D0, tính theo phút liên tục. “Cấp thực tế” là cấp được chọn ở lần định tuyến đầu. Với các phiếu đủ điều kiện, các mốc là lần vào hàng chờ đầu tiên và lần bắt đầu xử lý đầu tiên tại hàng chờ đó. Không có lượt đang mở trong bốn lượt đủ điều kiện của mẫu.

| Phiếu | Số tiền (đồng) | Chứng từ | Cấp thực tế lần đầu | Vào hàng chờ | Bắt đầu xử lý |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Đủ | Giám đốc | 09:00 | 09:30 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:10 | 10:10 |
| P03 | 8.000.000 | Thiếu | Trưởng bộ phận | 09:15 | 09:25 |
| P04 | 0 | Đủ | Chưa chọn | — | — |
| P05 | 10.000.000 | Đủ | Trưởng bộ phận | 09:20 | 09:40 |
| P06 | 25.000.000 | Đủ | Giám đốc | 09:30 | 10:20 |

Bảng ghi cả hành vi sai để người học đối chiếu; “cấp thực tế” không phải kết quả đúng. Chưa có dữ liệu nguyên nhân, thời gian chuyển lại sau lần đầu, chi phí, lượng phiếu toàn tổ chức hoặc mức phục vụ đã cam kết.

### 6.3. Định nghĩa đo cho bài này

```text
Thời gian chờ lần đầu của một phiếu đủ điều kiện
= Bắt đầu xử lý lần đầu − Vào hàng chờ lần đầu

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu số tiền hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu số tiền hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

P03 thiếu chứng từ nên không nằm trong mẫu số sai cấp theo định nghĩa này. Việc P03 vẫn vào hàng chờ là vi phạm điều kiện tiếp nhận, cần ghi riêng. P04 không hợp lệ và chưa được định tuyến, cũng không nằm trong mẫu số đó.

Định nghĩa này chỉ đo lượt đầu trong mẫu. Khi triển khai thực tế còn phải thống nhất giờ làm việc, lượt gửi lại, lượt chuyển cấp, dữ liệu thiếu và cách báo cáo phiếu đang chờ.

## 7. Thực hành trước khi xem lời giải

Từ dữ liệu mục 6, hãy làm:

1. Xác định kết quả đúng của từng phiếu; tách sai cấp với vi phạm điều kiện tiếp nhận.
2. Tính tỷ lệ sai cấp theo định nghĩa đã cho và thời gian chờ trung bình của bốn phiếu đủ điều kiện.
3. Viết phát biểu vấn đề trong tối đa bốn câu. Không quy nguyên nhân cho cá nhân, không khẳng định toàn doanh nghiệp có cùng kết quả.
4. Viết mô tả cơ hội trong tối đa bốn câu, để mở ít nhất hai loại phương án.
5. Nêu ba điều chưa được phép kết luận từ bảng và ba câu hỏi khảo sát tiếp theo.
6. Giải thích vì sao chưa nên dùng thời gian chờ trung bình của mẫu để đặt cam kết giảm theo một tỷ lệ cụ thể.

## 8. Tự đối chiếu bài thực hành

### 8.1. Kết quả và chỉ số

| Phiếu | Kết quả đúng | Đánh giá hành vi thực tế |
|---|---|---|
| P01 | Trưởng bộ phận. | Sai cấp vì đã chọn giám đốc. |
| P02 | Giám đốc. | Sai cấp vì đã chọn trưởng bộ phận. |
| P03 | Trả lại bổ sung, chưa chọn cấp duyệt. | Vi phạm điều kiện tiếp nhận vì thiếu chứng từ vẫn vào hàng chờ. |
| P04 | Số tiền không hợp lệ, chưa chọn cấp duyệt. | Chưa định tuyến phù hợp điều kiện; dữ liệu không mô tả thêm thông báo. |
| P05 | Trưởng bộ phận. | Đúng cấp. |
| P06 | Giám đốc. | Đúng cấp. |

Có bốn phiếu đủ điều kiện được định tuyến: P01, P02, P05 và P06. Hai phiếu sai cấp:

```text
Tỷ lệ sai cấp lần định tuyến đầu = 2 / 4 × 100% = 50%

Thời gian chờ tương ứng: 30, 60, 20 và 50 phút
Trung bình = (30 + 60 + 20 + 50) / 4 = 40 phút
```

50% chỉ là tỷ lệ trong bốn phiếu đủ điều kiện của bộ giả lập này. P03 được ghi riêng là một phiếu thiếu chứng từ vẫn bị định tuyến; không cộng nó vào tử số sai cấp rồi giữ mẫu số là bốn.

Không có mốc phục vụ kỳ vọng nên chưa được kết luận 40 phút là vi phạm cam kết. Chưa có phân tích nguyên nhân nên chưa biết bao nhiêu thời gian có thể giảm nhờ sửa định tuyến.

### 8.2. Phát biểu vấn đề tham khảo

> Trong mẫu sáu phiếu giả lập tại khâu tiếp nhận và định tuyến, hai trong bốn phiếu hợp lệ, đủ chứng từ được chọn sai cấp ở lần đầu; một phiếu thiếu chứng từ vẫn được đưa vào hàng chờ. Bốn phiếu đủ điều kiện có thời gian chờ lần đầu trung bình 40 phút theo các mốc đã cho. Các sai lệch cho thấy cần làm rõ cách thực hiện kiểm tra điều kiện và chọn cấp; chưa có bằng chứng về nguyên nhân hoặc mức ảnh hưởng trên toàn tổ chức. Cần khảo sát thêm để xác định công việc chuyển lại, tác động và khả năng cải thiện.

Phát biểu dùng đúng số liệu, giới hạn mẫu và không gọi toàn bộ thời gian chờ là lãng phí. Có thể viết ngắn hơn nhưng cần giữ các giới hạn quan trọng đó.

### 8.3. Mô tả cơ hội tham khảo

> Có cơ hội cải thiện tính nhất quán của tiếp nhận và định tuyến phiếu chi, giúp người gửi và người duyệt giảm công việc sửa hoặc chuyển lại. Có thể xem xét làm rõ hướng dẫn và phân công, điều chỉnh quy trình hoặc hỗ trợ tự động sau khi hiểu nguyên nhân. Mọi phương án phải giữ thứ tự kiểm tra số tiền, chứng từ rồi mới chọn cấp dưới hoặc từ 20 triệu đồng. Kết quả cần được kiểm chứng bằng sai cấp, vi phạm tiếp nhận và thời gian chờ theo định nghĩa thống nhất; lợi ích, chi phí và mức cải thiện chưa được kết luận từ mẫu nhỏ.

Cơ hội nêu năng lực cần cải thiện, người hưởng lợi, điều kiện và cách đo, đồng thời chưa khóa vào một công cụ.

### 8.4. Những kết luận chưa có căn cứ

- Không thể nói phần lớn phiếu của toàn doanh nghiệp sai cấp: mẫu giả lập nhỏ và không có căn cứ đại diện.
- Không thể nói giám đốc là nguyên nhân chính: bảng không có dữ liệu nguyên nhân hoặc toàn bộ luồng xử lý.
- Không thể nói một chức năng mới sẽ giảm chờ một tỷ lệ nhất định: chưa có thử nghiệm, đường cơ sở phù hợp hoặc phân tích tác động.
- Không thể quy 40 phút thành tiền tiết kiệm: thời gian chờ khác với thời gian lao động và chưa có dữ liệu chi phí.

Câu hỏi khảo sát tiếp theo có thể là: cấp được chọn bằng quy tắc hệ thống hay thao tác; ai xác nhận đủ chứng từ; dữ liệu vào hàng chờ có cùng nghĩa trên các kênh không; khi sai cấp thì chuyển lại thế nào; mẫu vận hành thực có phản ánh các nhóm phiếu khác nhau không?

## 9. Dùng nguyên tắc tương tự cho các tình huống khác

### 9.1. Đơn hàng và hoàn tiền

Với đơn hàng 900.000 đồng có hai lần hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng, việc nhận bản trùng là một dữ kiện về trao đổi. Chưa có bằng chứng xử lý thì không được viết “khách đã bị hoàn thừa”.

Cần phân biệt nhận trùng thông điệp với tạo trùng giao dịch. Nếu hai lần hoàn hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn là 500.000 đồng, tiền còn lại 400.000 đồng. Cơ hội có thể là tăng khả năng xử lý và đối soát nhất quán bằng cách nhận diện yêu cầu, không phải mặc định phải hoàn tiền thêm để giải quyết bản gửi lại.

### 9.2. API giao hàng

Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát phải theo mã vận đơn và mã sự kiện. Một phát biểu tốt nêu sai lệch đã quan sát, nguồn kỳ vọng và giới hạn. “API hỏng” quá rộng nếu chưa rõ lỗi phát, nhận, xử lý trạng thái hay khôi phục.

Chưa nhận được sự kiện tại thời điểm xem chưa đủ để kết luận thất lạc nếu chưa có thời hạn chờ và dữ liệu kỳ vọng. Cơ hội có thể là cải thiện độ tin cậy của trạng thái và phối hợp xử lý; phương án kỹ thuật cần được phân tích riêng.

### 9.3. CRM và nhà cung cấp

Fit–Gap so sánh hai phương án CRM từ nhu cầu đã làm rõ. “Chưa có CRM mới” không tự là phát biểu vấn đề; cần nêu hoạt động hoặc kết quả đang bị cản trở.

Bài lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với Fit–Gap. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm. Nếu dữ liệu chỉ cho thấy thiếu bằng chứng, nên diễn đạt “chưa chứng minh đủ điều kiện” thay vì tự kết luận mọi năng lực của bên đó đều không đáp ứng.

## 10. Rà soát phát biểu cùng các bên liên quan

BA nên xem bản nháp với người trực tiếp làm việc, người sở hữu quy trình, dữ liệu và người có quyền quyết định trong phạm vi. Cần kiểm tra:

1. Mọi người có đang nói về cùng một quy trình, nhóm đối tượng và thời điểm không?
2. Bằng chứng có hỗ trợ đúng kết luận và mẫu số không?
3. Có nguyên nhân chưa được xác minh bị viết thành sự thật không?
4. Có giải pháp bị cài sẵn vào tên vấn đề không?
5. Tác động nào đã biết, tác động nào mới là giả thuyết?
6. Cơ hội có giữ các ràng buộc bắt buộc và cho phép so sánh phương án không?
7. Câu hỏi tiếp theo có đầu mối và kế hoạch tìm bằng chứng không?

Không cần mọi người thích cùng một phương án để xác nhận hiện trạng. Nếu còn bất đồng về vấn đề, BA ghi rõ nguồn và điểm khác nhau, dùng ví dụ phân biệt rồi đưa đến đúng người quyết định thay vì làm câu chữ chung chung đến mức mất ý nghĩa.

## 11. Đầu ra đủ để tiếp tục công việc BA

Một gói đầu ra ngắn có thể gồm phát biểu vấn đề, mô tả cơ hội, bảng bằng chứng, giả định và câu hỏi mở. Cần ghi phạm vi, thời điểm và phiên bản để biết kết luận dựa trên thông tin nào.

Từ gói này, BA có thể lập kế hoạch khảo sát nguyên nhân, mô hình hóa luồng, làm rõ quy tắc và chuẩn bị tiêu chí so sánh phương án. Trong hồ sơ năng lực, nên lưu cả phát biểu ban đầu và bản được điều chỉnh theo bằng chứng, cùng lý do thay đổi. Điều đó cho thấy bạn biết làm vấn đề rõ hơn để hỗ trợ quyết định, thay vì chỉ diễn đạt một yêu cầu có sẵn cho trôi chảy.