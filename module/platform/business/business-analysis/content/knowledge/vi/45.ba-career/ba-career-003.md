# Tự đánh giá năng lực qua chất lượng đầu ra và phản hồi của các bên liên quan

Tự đánh giá năng lực BA không phải là tự cho điểm mức độ chăm chỉ, số sơ đồ đã vẽ hay mức độ được yêu mến trong nhóm. Câu hỏi quan trọng hơn là: **đầu ra của mình giúp ai hiểu đúng, kiểm tra được điều gì và đưa ra quyết định nào?** Phản hồi của các bên liên quan giúp kiểm chứng câu trả lời, nhưng cần gắn với tình huống và bằng chứng cụ thể.

Trong chương Phát triển nghề BA của BUSINESS_ANALYSIS, bài này hướng dẫn một vòng tự đánh giá: chọn đầu ra, kiểm tra chất lượng, lấy phản hồi, đối chiếu khác biệt rồi chọn một năng lực cần cải thiện. Tình huống xuyên suốt là dự án giả lập rút ngắn thời gian duyệt mua hàng. Không sử dụng hồ sơ thật hoặc liên hệ người thật khi làm bài.

## 1. Sau bài này, bạn làm được gì?

- Phân biệt chất lượng tài liệu, kết quả của dự án và đóng góp cá nhân.
- Tự chấm một đầu ra bằng tiêu chí có dấu hiệu quan sát được.
- Chuyển phản hồi chung chung thành nhận xét có ví dụ, ảnh hưởng và việc cần sửa.
- Xử lý trường hợp các bên đánh giá khác nhau mà không lấy sự hài lòng của số đông thay cho kiểm chứng.
- Lập một vòng cải thiện có đầu ra và bằng chứng kiểm tra lại.

## 2. Đánh giá năng lực từ đầu ra, không từ tên chức danh

Một BA có thể tạo sơ đồ BPMN đẹp nhưng bỏ sót luồng trả hồ sơ; viết bảng quyết định đủ hàng nhưng sai điều kiện biên; hoặc có bộ UAT đạt nhưng chưa làm rõ phạm vi nghiệm thu. Vì vậy, “đã hoàn thành tài liệu” chỉ là điểm bắt đầu.

### Ba tầng bằng chứng

| Tầng | Câu hỏi tự kiểm tra | Ví dụ trong dự án duyệt mua hàng |
|---|---|---|
| Chất lượng đầu ra | Nội dung có đúng, đủ và kiểm tra được không? | Ca UAT có kiểm tra phiếu thiếu chứng từ đúng 20 triệu không? |
| Cách đầu ra được sử dụng | Người dùng đầu ra có ra quyết định đúng phạm vi không? | Kế toán biết rằng nghiệm thu luồng duyệt không đồng nghĩa dữ liệu chuyển đổi đã đạt. |
| Kết quả sau thay đổi | Mục tiêu có tiến triển, với giới hạn đo lường nào? | Thời gian chờ trung bình trong mẫu giảm, nhưng chưa đủ để suy ra tiết kiệm lương. |

Không dùng một tầng để thay thế cả ba. Việc người quản lý thích tài liệu chưa chứng minh quy tắc đúng. Việc một chỉ số tốt lên chưa chứng minh BA một mình tạo ra kết quả đó. Ngược lại, việc hoãn triển khai có thể là kết quả làm việc tốt nếu BA phát hiện rủi ro dữ liệu trước khi đưa vào sử dụng.

### Đánh giá đúng phạm vi trách nhiệm

Trong hồ sơ giả lập:

- BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT.
- Nhóm phát triển cấu hình luồng.
- Chủ quy trình duyệt chính sách.
- Hội đồng quyết định triển khai.

BA có thể phân tích ảnh hưởng và kiến nghị hoãn chuyển đổi, nhưng không tự nhận quyền ký duyệt chính sách hoặc quyết định triển khai. Khi tự đánh giá, hãy viết cả phần mình làm và phần cần người có thẩm quyền quyết định.

Ví dụ mô tả đóng góp có thể kiểm chứng:

> Tôi làm rõ thứ tự kiểm tra dữ liệu, chứng từ và cấp duyệt; truy vết quy tắc vào ca UAT; ghi nhận sai lệch C07/C09 trong bảng đối soát và đề xuất điều kiện kiểm tra lại. Nhóm phát triển cấu hình, chủ quy trình xác nhận chính sách, hội đồng quyết định triển khai.

Mô tả này tốt hơn “Tôi triển khai thành công hệ thống” vì người đọc có thể phân biệt phân tích, thực hiện và phê duyệt.

## 3. Chọn một gói bằng chứng nhỏ nhưng đủ sâu

Không cần gom tất cả tài liệu của dự án. Một lần tự đánh giá có thể dùng hai đầu ra liên quan trực tiếp, kèm dữ liệu cho biết chúng đã được sử dụng thế nào.

Với dự án này, chọn:

1. **Bảng quy tắc và ca UAT:** chứng minh bạn diễn đạt được chính sách thành điều kiện kiểm tra.
2. **Bảng đối soát nguồn–đích và ghi nhận quyết định:** chứng minh bạn phát hiện ngoại lệ, giải thích ảnh hưởng và phân biệt phạm vi nghiệm thu.

Mỗi đầu ra nên có một “thẻ bằng chứng”:

| Trường | Nội dung cần ghi |
|---|---|
| Vấn đề | Người sử dụng đang gặp khó khăn gì, mục tiêu nào cần hỗ trợ? |
| Vai trò cá nhân | Bạn trực tiếp phân tích, viết, rà soát hay điều phối phần nào? |
| Phiên bản được đánh giá | Tên hoặc mã đầu ra, phiên bản và mốc đánh giá. |
| Căn cứ | Chính sách, dữ liệu giả lập, yêu cầu hoặc quyết định nào được sử dụng? |
| Người dùng đầu ra | Ai dùng để thực hiện, kiểm thử hoặc quyết định? |
| Bằng chứng chất lượng | Ca kiểm tra, lỗi tìm được, kết quả rà soát hoặc phản hồi có vị trí cụ thể. |
| Giới hạn | Điều gì chưa đo, chưa xác nhận hoặc không thuộc đóng góp của bạn? |

Nếu dùng để xây hồ sơ năng lực, chỉ giữ dữ liệu giả lập hoặc dữ liệu đã được phép chia sẻ và xử lý phù hợp. Không đưa ảnh chụp hồ sơ thật, tên người đề nghị, giá mua hoặc dữ liệu nhà cung cấp vào bài thực hành.

## 4. Kiểm tra chất lượng nội dung trước khi xin nhận xét

Phản hồi hữu ích hơn khi người đánh giá nhìn thấy một đầu ra có thể kiểm tra. Với bảng quy tắc và UAT, cần kiểm tra cả điều kiện đầu vào, thứ tự xử lý, ranh giới và ngoại lệ.

### Quy tắc của tình huống

Thứ tự xử lý bắt buộc:

1. Kiểm tra số tiền là **số nguyên dương**. Nếu không đạt, báo dữ liệu không hợp lệ; chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung; chưa chọn cấp duyệt.
3. Chỉ khi hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Người đề nghị không được tự duyệt. Nếu người có vai trò duyệt cũng là người đề nghị, không cho tự duyệt; cần chính sách xử lý xung đột đã được người có thẩm quyền xác nhận, không tự bịa người thay thế.

Một số bằng chứng tối thiểu để tự kiểm tra đầu ra:

| Dữ liệu kiểm tra | Kết quả mong đợi | Năng lực được kiểm chứng |
|---|---|---|
| Số tiền bằng 0, dù có chứng từ | Báo dữ liệu không hợp lệ; chưa phân cấp. | Không bỏ qua kiểm tra đầu vào. |
| Số tiền có phần lẻ, dù có chứng từ | Báo dữ liệu không hợp lệ; chưa phân cấp. | Không chỉ kiểm tra số tiền lớn hơn 0. |
| 20.000.000 đồng, thiếu chứng từ | Trả bổ sung; chưa giao cấp duyệt. | Giữ đúng thứ tự điều kiện. |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận duyệt, với kiểm soát không tự duyệt. | Kiểm tra sát ngưỡng dưới. |
| 20.000.000 đồng, đủ chứng từ | Giám đốc duyệt, với kiểm soát không tự duyệt. | Kiểm tra đúng ngưỡng. |
| Người đề nghị đồng thời là người được định tuyến duyệt | Không cho tự duyệt; ghi nhận nhu cầu xử lý theo chính sách được duyệt. | Nhận diện xung đột vai trò và giới hạn thẩm quyền BA. |

Đầu ra chỉ có “dưới 20 triệu/trên 20 triệu” là chưa đạt vì bỏ rơi đúng 20 triệu. Đầu ra chỉ có hai cấp duyệt cũng chưa đủ vì bỏ mất bước xác thực và trả bổ sung.

Một dấu hiệu năng lực quan trọng là **truy vết**: từ một quy tắc có thể tìm đến ca UAT và bằng chứng kết quả; từ lỗi kiểm thử có thể quay lại quy tắc cần sửa. Tự đánh giá không chỉ hỏi “có test case không?” mà hỏi “quy tắc này đã được kiểm tra ở đâu, với kết quả nào?”.

## 5. Dùng thang điểm có dấu hiệu quan sát được

Dưới đây là thang 0–2 dùng cho bài thực hành, không phải chuẩn cấp bậc nghề nghiệp. Chỉ chấm điểm khi có bằng chứng được chỉ ra; nếu chưa có cơ hội quan sát, ghi **chưa đủ bằng chứng**, không vội kết luận người học không có năng lực.

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Xác định vai trò | Nhận kết quả chung là đóng góp của mình; không tách quyền quyết định. | Nêu việc mình làm nhưng chưa rõ ranh giới với người thực hiện hoặc ký duyệt. | Chỉ rõ đóng góp, phần phối hợp và người có thẩm quyền quyết định. |
| Truy vết bằng chứng | Khẳng định kết quả nhưng không chỉ ra căn cứ kiểm tra. | Có tài liệu hoặc số liệu, nhưng liên kết quy tắc–kiểm thử–kết quả chưa đầy đủ. | Chỉ ra được liên kết và vị trí bằng chứng cho nhận định quan trọng. |
| Phân tích đánh đổi | Chỉ nêu một hướng hoặc bỏ qua rủi ro ảnh hưởng quyết định. | Có phương án khác nhưng so sánh còn thiếu ảnh hưởng, điều kiện hoặc giới hạn. | So sánh phương án khả thi, nêu rủi ro, điều kiện xem xét lại và phương án quay về. |
| Giải thích tác động | Dùng kết quả sai hoặc suy diễn vượt dữ liệu. | Tính đúng nhưng còn thiếu giới hạn, mẫu số hoặc phân biệt loại lợi ích. | Giải thích kết quả đúng, nêu giới hạn và tránh quy kết không có căn cứ. |

Tổng tối đa là 8 điểm, nhưng không dùng tổng điểm để che một thiếu sót nghiêm trọng. Chẳng hạn, tài liệu đạt điểm tốt ở trình bày tác động vẫn cần sửa nếu bỏ qua dữ liệu chuyển đổi bị thiếu hoặc cho phép tự duyệt.

### Cách chấm để tránh “chấm theo cảm giác”

1. Chọn đúng phiên bản đầu ra và phạm vi đánh giá.
2. Đọc từng tiêu chí, ghi bằng chứng trước rồi mới cho điểm.
3. Ghi một điểm mạnh cần giữ và một thay đổi ưu tiên.
4. Nhờ người khác chấm độc lập trên cùng đầu ra và cùng thang.
5. So sánh chênh lệch bằng vị trí bằng chứng, không bằng tranh luận ai nghiêm khắc hơn.

Ví dụ: bạn tự cho 2 điểm truy vết vì có bảng UAT. Người phản biện cho 1 điểm vì không tìm thấy ca thiếu chứng từ tại đúng 20 triệu. Cách xử lý là kiểm tra lại liên kết quy tắc–ca kiểm tra, không lấy trung bình hai điểm thành 1,5 rồi bỏ qua lỗ hổng.

## 6. Lấy phản hồi theo vai trò sử dụng đầu ra

Phản hồi “tốt”, “cần chủ động hơn” hoặc “giao tiếp chưa ổn” chưa đủ để sửa việc. Hãy đưa cuộc trao đổi về **tình huống, hành vi quan sát được và ảnh hưởng**.

Trong bài thực hành, đây là các câu hỏi phỏng vấn giả lập, không phải yêu cầu gửi cho người thật:

| Vai trò phản hồi | Điều họ có thể quan sát | Câu hỏi giúp lấy phản hồi cụ thể |
|---|---|---|
| Chủ quy trình | Quy tắc có đúng chính sách và dễ xác nhận không? | Điều kiện nào trong bảng khiến anh/chị chưa thể xác nhận? |
| Nhóm phát triển | Yêu cầu có đủ rõ để cấu hình, có mâu thuẫn không? | Ở bước nào anh/chị phải tự đoán cách xử lý? |
| Người thực hiện UAT | Ca kiểm tra có tái hiện được và có kết quả mong đợi rõ không? | Ca nào hai người có thể hiểu khác nhau hoặc không biết đạt/chưa đạt? |
| Kế toán | Dữ liệu chuyển đổi có đúng đối tượng và số liệu không? | Bằng chứng nào khiến anh/chị chưa chấp nhận danh sách chuyển? |
| Người quản lý/hội đồng | Hồ sơ có giúp quyết định trong đúng phạm vi không? | Rủi ro hoặc điều kiện nào còn thiếu để cân nhắc triển khai? |

Tránh chỉ xin phản hồi từ người thường đồng ý với mình. Đồng thời, không yêu cầu mọi bên đánh giá mọi kỹ năng: người chưa đọc bảng đối soát không có căn cứ để xác nhận chất lượng đối soát.

### Biến nhận xét thành việc cải thiện

Nhận xét ban đầu:

> BA chưa thuyết phục khi bảo vệ phương án.

Nhận xét có thể hành động:

> Trong phần đề xuất triển khai, báo cáo chỉ ghi đủ 12 dòng, không chỉ ra C07 trùng và C09 thiếu. Hội đồng chưa thấy điều kiện để chấp nhận dữ liệu. Cần bổ sung đối soát theo khóa và nêu mốc kiểm tra lại trước khi trình quyết định.

Dạng thứ hai chỉ rõ vị trí thiếu, ảnh hưởng đến người sử dụng đầu ra và hành động sửa. Nó không gán nhãn tính cách cho BA.

Mẫu ghi nhận ngắn:

| Phản hồi nguyên ý | Bằng chứng/vị trí | Ảnh hưởng | Xử lý | Kiểm tra lại |
|---|---|---|---|---|
| Chưa đủ căn cứ chấp nhận danh sách chuyển | Báo cáo v1 chỉ đếm dòng | Có thể bỏ sót đối tượng và giữ bản ghi trùng | Bổ sung đối soát khóa, đúng đối tượng và số liệu | Rà lại báo cáo sau khi sửa dữ liệu |

## 7. Xử lý phản hồi trái chiều bằng cách tách phạm vi

Trong tình huống giả lập, người quản lý muốn triển khai vì UAT đạt, còn kế toán phản đối vì danh sách chuyển đổi lệch. Hai nhận xét không nhất thiết loại trừ nhau.

- UAT đạt có thể chứng minh phần luồng duyệt được kiểm tra đã đáp ứng yêu cầu.
- Danh sách đủ số dòng chưa chứng minh dữ liệu chuyển đổi đúng.
- Quyết định nghiệm thu một phần và quyết định triển khai toàn bộ có phạm vi khác nhau.

Dữ kiện chuyển đổi là: chuyển 12 phiếu, số dòng nguồn và đích khớp nhưng C07 bị trùng, C09 bị thiếu. BA cần chỉ ra rằng một bản ghi trùng có thể che một bản ghi thiếu khi chỉ đếm dòng. Không được xem “12 dòng = 12 dòng” là đủ bằng chứng.

Một phản hồi nghề nghiệp vững hơn là:

> Phần UAT luồng duyệt có thể được xem xét nghiệm thu riêng theo phạm vi đã kiểm tra. Phần chuyển dữ liệu cần hoãn tới khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu. Cần ghi người chịu trách nhiệm sửa, mốc xem xét lại, bằng chứng đối soát lại và phương án quay về theo thẩm quyền đã thống nhất.

Đây là kiến nghị phân tích, không phải BA tự quyết định triển khai hay tự phê duyệt dữ liệu.

Để tự đánh giá cách xử lý bất đồng, kiểm tra bốn điểm:

1. Bạn đã hỏi rõ ai có quyền quyết định phần nào chưa?
2. Bạn đã chứng minh ảnh hưởng bằng dữ liệu cụ thể hay mới nói “có rủi ro”?
3. Bạn đã nêu điều kiện và mốc xem xét lại hay chỉ nói “không được”?
4. Bạn đã phân biệt phương án quay về được phê duyệt với lời hứa quay về chưa được kiểm chứng chưa?

Không lấy biểu quyết hài lòng để thay cho điều kiện chấp nhận dữ liệu. Một phản hồi ít người nêu nhưng chỉ đúng lỗi trọng yếu có thể quan trọng hơn nhiều nhận xét tích cực chung chung.

## 8. Giải thích kết quả mà không phóng đại đóng góp

Mẫu trước thay đổi có bốn thời gian chờ: 8, 12, 10, 14 giờ. Mẫu sau có 5, 7, 6, 6 giờ. Mục tiêu là giảm ít nhất 30%.

```text
Trung bình trước = (8 + 12 + 10 + 14) / 4 = 11 giờ
Trung bình sau   = (5 + 7 + 6 + 6) / 4 = 6 giờ

Tỷ lệ giảm = (11 - 6) / 11 × 100% ≈ 45,45%
```

Kết luận phù hợp:

> Trong hai mẫu bốn phiếu, thời gian chờ trung bình giảm từ 11 xuống 6 giờ, tương đương khoảng 45,45%, cao hơn mục tiêu giảm 30%. Mẫu nhỏ nên chưa đủ để kết luận kết quả sẽ duy trì trên toàn bộ vận hành.

Cần kiểm tra định nghĩa thời gian chờ, điểm bắt đầu/kết thúc và cách chọn mẫu có nhất quán không. Đây là việc cần xác minh, không phải thông tin đã được hồ sơ cung cấp.

Mẫu trước ghi nhận một phiếu 20 triệu chuyển sai cấp; mẫu sau không ghi nhận sai cấp. Khi báo cáo **tỷ lệ sai cấp**, phải xác định mẫu số là các phiếu hợp lệ, đủ chứng từ và thuộc phạm vi phải phân cấp trong cùng kỳ:

```text
Tỷ lệ sai cấp =
Số phiếu được giao sai cấp / Tổng số phiếu thuộc phạm vi phải phân cấp × 100%
```

Nếu xác nhận cả bốn phiếu ở mỗi mẫu đều thuộc mẫu số này, tỷ lệ lần lượt là 25% và 0%. Nếu chưa xác nhận, chỉ báo số trường hợp quan sát được và ghi phần cần bổ sung; không lấy mọi phiếu, kể cả phiếu trả bổ sung, làm mẫu số một cách tùy tiện. Không có lỗi trong bốn phiếu cũng không có nghĩa hệ thống chắc chắn hết lỗi.

Đặc biệt, giảm 5 giờ **chờ** không đồng nghĩa giảm 5 giờ **công thao tác**. Không quy toàn bộ phần giảm này thành tiết kiệm lương. Kết quả còn phụ thuộc công việc của nhóm phát triển, chính sách và cách vận hành; cần tách bằng chứng đóng góp của BA khỏi thành quả chung.

## 9. Chuyển kết quả đánh giá thành một vòng cải thiện

Một kế hoạch tốt bắt đầu từ khoảng trống đã có bằng chứng, không phải danh sách khóa học dài.

Ví dụ khoảng trống: “Chưa truy vết đầy đủ quy tắc sang UAT, đồng thời chỉ kiểm tra số dòng khi rà chuyển đổi.”

| Giai đoạn | Việc thực hiện trong bài giả lập | Bằng chứng kiểm tra lại |
|---|---|---|
| Ngày 1–30 | Hoàn thiện bảng quy tắc, ca đầu vào không hợp lệ, thiếu chứng từ, sát ngưỡng và không tự duyệt. Bổ sung liên kết sang UAT. | Người rà tìm được ca và kết quả mong đợi cho từng quy tắc; không còn phải đoán thứ tự kiểm tra. |
| Ngày 31–60 | Nhờ một người đóng vai kế toán và một người đóng vai thực hiện UAT phản biện. Sửa đối soát theo khóa và ghi nhận ảnh hưởng C07/C09. | Lưu nhận xét, phiên bản trước/sau và lý do chấp nhận hoặc chưa chấp nhận từng ý. |
| Ngày 61–90 | Bảo vệ lại trước hai người bằng cùng thang điểm. Giải thích lựa chọn, điều kiện xem xét lại và giới hạn số liệu. | So sánh điểm theo từng tiêu chí, kèm bằng chứng thay đổi; chọn một năng lực kế tiếp. |

Điểm tăng chỉ có ý nghĩa khi đầu ra thật sự tốt hơn. Nếu người đánh giá, độ khó hoặc phạm vi đã đổi, ghi điều đó trước khi so điểm. Không dùng kết quả một lần tự chấm để suy ra chức danh hay mức lương.

Tùy tổ chức, BA mới có thể được rà kịch bản; BA làm độc lập chịu trách nhiệm truy vết và điều phối bất đồng; BA dẫn dắt còn thống nhất tiêu chuẩn giữa các nhóm và hướng dẫn người khác. Đây là ví dụ phạm vi trách nhiệm, không phải bảng quy đổi chức danh phổ quát. Khi chọn bước phát triển tiếp theo, hãy dựa vào việc bạn làm được ổn định và loại hỗ trợ còn cần.

## 10. Bài thực hành: tự đánh giá một hồ sơ bảo vệ dự án

### Đề bài

Bạn có hồ sơ giả lập sau:

- BA khảo sát quy trình, lập bảng quyết định và thiết kế UAT; nhóm phát triển cấu hình; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai.
- Số tiền phải là số nguyên dương. Dữ liệu hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước khi chọn cấp duyệt. Hợp lệ và đủ chứng từ: dưới 20 triệu do trưởng bộ phận duyệt, từ 20 triệu do giám đốc duyệt. Người đề nghị không tự duyệt.
- Thời gian chờ trước: 8, 12, 10, 14 giờ; sau: 5, 7, 6, 6 giờ. Mục tiêu giảm ít nhất 30%. Trước có một phiếu 20 triệu chuyển sai cấp; sau không ghi nhận sai cấp.
- Khi chuyển 12 phiếu, tổng số dòng khớp nhưng C07 trùng và C09 thiếu.
- Bản hồ sơ hiện tại nêu kết quả thời gian chờ đúng và giải thích giới hạn mẫu. Hồ sơ có một phần bằng chứng UAT nhưng liên kết chưa đầy đủ, không chỉ ra đóng góp cá nhân và chưa đề cập C07/C09.

Thực hiện:

1. Chấm bốn tiêu chí ở mục 5. Mỗi điểm phải đi cùng bằng chứng hoặc phần thiếu trong hồ sơ.
2. Viết lại đoạn mô tả vai trò cá nhân trong tối đa năm câu, không nhận thay thẩm quyền người khác.
3. Chọn hai đầu ra cần bổ sung; ghi một lỗi hoặc khoảng trống cụ thể và cách kiểm tra lại cho mỗi đầu ra.
4. Viết hai câu hỏi lấy phản hồi: một cho người thực hiện UAT, một cho kế toán. Không dùng câu hỏi “anh/chị có hài lòng không?”.
5. Đề xuất cách trình bày trước người quản lý muốn triển khai và kế toán đang phản đối. Nêu phạm vi có thể xem xét nghiệm thu riêng, phần cần hoãn và điều kiện xem xét lại.
6. Chọn một khoảng trống ưu tiên và lập kế hoạch 90 ngày có bằng chứng trước/sau.

**Đầu ra nộp:** một trang tự đánh giá, kèm hai đầu ra minh họa bằng dữ liệu giả lập. Phần một trang gồm vai trò, điểm theo tiêu chí, bằng chứng, phản hồi cần lấy và hành động ưu tiên.

### Tự đối chiếu

Chỉ đọc phần này sau khi đã tự làm.

- Với mô tả hồ sơ đã cho, điểm tham chiếu theo thứ tự bốn tiêu chí là **0, 1, 0, 2**, tổng **3/8**. Vai trò cá nhân chưa rõ; bằng chứng mới có một phần; chưa phân tích đánh đổi do bỏ qua C07/C09; tác động được tính đúng và có giới hạn mẫu. Điểm này áp dụng cho hồ sơ giả lập được mô tả, không kết luận toàn bộ năng lực con người.
- Đoạn vai trò cần tách việc BA làm, việc nhóm phát triển cấu hình, chủ quy trình duyệt và hội đồng quyết định. Không chỉ thay “nhóm” bằng “tôi”.
- Hai đầu ra phù hợp là bảng quy tắc–UAT và bảng đối soát nguồn–đích. Ca thiếu chứng từ đúng 20 triệu phải trả bổ sung, chưa giao giám đốc. Bảng đối soát phải phát hiện C07 trùng và C09 thiếu, không dừng ở tổng số dòng.
- Câu hỏi phản hồi tốt yêu cầu người trả lời chỉ ra vị trí chưa đủ rõ hoặc bằng chứng chưa đủ để chấp nhận.
- Có thể xem xét nghiệm thu riêng phần duyệt đã kiểm tra. Hoãn chuyển dữ liệu tới khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu; ghi người sửa, mốc xem xét lại và phương án quay về. Không tự bịa ngày triển khai, người ký hoặc khẳng định đã sửa khi chưa có dữ kiện.
- Trung bình giảm 11 xuống 6 giờ, khoảng 45,45%; không suy rộng từ bốn phiếu và không biến thời gian chờ thành công lao động. Tỷ lệ sai cấp cần mẫu số được xác nhận.
- Kế hoạch cải thiện phải cho thấy đầu ra được sửa và kiểm tra lại bằng cùng tiêu chí, không chỉ ghi “học thêm kỹ năng giao tiếp”.

## 11. Phiếu kiểm tra trước khi kết thúc một lần tự đánh giá

- [ ] Tôi đã chọn một phiên bản đầu ra và ghi rõ phạm vi đánh giá.
- [ ] Mỗi điểm có bằng chứng; chỗ chưa quan sát được được ghi riêng.
- [ ] Tôi phân biệt đóng góp cá nhân, thành quả nhóm và quyền phê duyệt.
- [ ] Phản hồi nêu được tình huống, phần cần sửa và ảnh hưởng tới người dùng đầu ra.
- [ ] Tôi đã kiểm tra ý kiến trái chiều thay vì chỉ tổng hợp mức hài lòng.
- [ ] Tôi không dùng điểm tổng để che lỗi trọng yếu.
- [ ] Chỉ số có định nghĩa, mẫu số và giới hạn kết luận.
- [ ] Tôi chọn một thay đổi ưu tiên, người/cách phản biện và bằng chứng kiểm tra lại.

**Điểm cốt lõi:** năng lực BA được thể hiện khi đầu ra giúp người khác hiểu đúng vấn đề và quyết định có căn cứ. Tự đánh giá có giá trị khi nó dẫn đến một đầu ra tốt hơn ở lần làm tiếp theo, không chỉ dẫn đến một điểm số đẹp hơn.
