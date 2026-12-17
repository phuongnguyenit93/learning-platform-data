# Phân biệt điều kiện bắt buộc với tiêu chí có thể đánh đổi

## 1. Vấn đề: phương án nhiều điểm có thể vẫn không đủ điều kiện

Một nhóm BA đang so sánh các giải pháp hỗ trợ duyệt phiếu chi phí. Một hồ sơ có giá thấp, màn hình thuận tiện và lịch triển khai ngắn. Tuy nhiên, nhóm chưa có bằng chứng rằng giải pháp trả lại phiếu thiếu chứng từ trước khi chọn cấp duyệt. Nếu cộng mọi tiêu chí vào một bảng điểm, hồ sơ đó có thể thắng nhờ các ưu điểm khác, dù chưa chứng minh một kiểm soát nghiệp vụ bắt buộc.

Sai sót không nằm ở phép cộng. Nó nằm ở việc dùng cùng một cơ chế cho hai câu hỏi khác nhau:

- **Điều kiện bắt buộc:** phương án có được phép tiếp tục xem xét trong phạm vi quyết định này không?
- **Tiêu chí có thể đánh đổi:** trong tập phương án đã đủ điều kiện, tổ chức coi trọng sự khác nhau nào và chấp nhận đánh đổi ra sao?

BA cần giúp nhóm xác định đúng hai tầng này, làm rõ căn cứ và thu thập bằng chứng phù hợp. Một điều kiện bắt buộc chưa đạt không được bù bằng giao diện đẹp, giá thấp hay nhiều chức năng. Với tiêu chí có thể đánh đổi, một bất lợi có thể được chấp nhận nếu có lợi ích khác đáng giá theo ưu tiên đã thống nhất.

Sau bài học, người học có thể phân loại tiêu chí, diễn đạt phép kiểm tra, thiết kế bảng đánh giá hai tầng và giải thích sự đánh đổi. Người học cũng biết xử lý trường hợp thiếu bằng chứng, đồng điểm, đổi trọng số và thay đổi ràng buộc.

**Tình huống của bài:** dùng quy trình duyệt phiếu chi phí và ba hồ sơ nhà cung cấp giả lập. Ba hồ sơ độc lập với bài Fit-Gap so sánh hai phương án CRM. Toàn bộ giá, quy mô, kế hoạch và kết quả thử của hồ sơ trong bài là giả định học tập; không phải thông tin nhà cung cấp thật hoặc kết quả triển khai thực tế.

## 2. Bốn loại thông tin dễ bị trộn lẫn

| Loại thông tin | Câu hỏi trả lời | Ví dụ | Cách sử dụng |
|---|---|---|---|
| Điều kiện bắt buộc | Thiếu điều này thì phương án còn được tiếp tục không? | Phải kiểm tra số tiền trước khi chọn cấp duyệt | Dùng để sàng lọc, không bù trừ bằng điểm khác |
| Tiêu chí có thể đánh đổi | Trong các phương án đủ điều kiện, sự khác nhau nào đáng ưu tiên? | Ít bước thao tác hơn, triển khai nhanh hơn khi không có hạn chót cứng | Dùng để so sánh và thảo luận đánh đổi |
| Giả định | Nhóm đang tạm coi điều gì đúng để phân tích? | Có 150 người dùng trong ba năm | Ghi rõ, kiểm tra và đánh giá lại khi thay đổi |
| Câu hỏi hoặc bằng chứng còn thiếu | Chưa biết điều gì ảnh hưởng kết luận? | Chưa rõ phí bàn giao dữ liệu có trong giá hay chưa | Thu thập thông tin; không tự coi bằng 0 hoặc tự kết luận đạt |

Một tiêu chí không tự mang bản chất bắt buộc chỉ vì được viết bằng từ “phải”. Cần xác định yêu cầu đó đến từ đâu, ai xác nhận và việc không đáp ứng có thật sự khiến tổ chức dừng phương án hay không.

Ngược lại, một điều kiện nghiệp vụ đã xác nhận không trở thành sở thích chỉ vì khó tìm giải pháp đáp ứng. Trong bài này, kiểm tra số tiền và chứng từ trước khi chọn cấp là quy tắc cần giữ, không phải một điểm cộng tùy chọn.

Một câu như “phải triển khai nhanh” chưa đủ để phân loại. Cần hỏi nhanh đến mức nào, tính từ sự kiện nào, với phạm vi gì và nếu chậm hơn thì có được chấp nhận không. Nếu tổ chức có hạn chót cứng đã xác nhận, đó có thể là điều kiện bắt buộc. Nếu tổ chức sẵn sàng chờ thêm để giảm chi phí hoặc tăng mức phù hợp, thời gian có thể là tiêu chí đánh đổi.

## 3. Căn cứ để xác định một điều kiện bắt buộc

Điều kiện bắt buộc cần có căn cứ rõ ràng. Các nguồn có thể là quy tắc nghiệp vụ đã được chủ sở hữu xác nhận, ràng buộc vận hành, yêu cầu kiến trúc, khả năng nguồn lực hoặc quyết định ngân sách có thẩm quyền. Những nguồn này phải được kiểm tra trong bối cảnh thực tế; bài không giả định một yêu cầu pháp lý hay chuẩn ngành cụ thể.

BA có thể dùng các câu hỏi sau:

1. Nếu phương án không đáp ứng điều này, tổ chức có dừng phương án không?
2. Rủi ro hoặc kết quả nào khiến điều này cần trở thành điều kiện sàng lọc?
3. Ai có quyền xác nhận và ai có quyền thay đổi điều kiện?
4. Điều kiện áp dụng cho phạm vi, giai đoạn, quy mô và thời điểm nào?
5. Bằng chứng nào đủ để kết luận đáp ứng?
6. Có đang mô tả kết quả cần đạt hay chỉ tên một cách cài đặt được ưa thích?

Ví dụ, “phải sử dụng đúng sản phẩm X” có thể chỉ là sở thích, trừ khi có căn cứ và phạm vi đã được xác nhận. Trong nhiều trường hợp, điều cần mô tả là khả năng tích hợp hoặc hành vi dữ liệu, để những cách thực hiện khác nhau vẫn có cơ hội chứng minh đáp ứng.

Một điều kiện có thể thay đổi theo quyết định của người có thẩm quyền. Điều đó không làm nó thành tiêu chí đánh đổi trong vòng hiện tại. Cho đến khi có quyết định thay đổi và đánh giá lại, mọi hồ sơ phải chịu cùng một điều kiện.

Không tự diễn giải “khách hàng đang rất muốn” thành thẩm quyền cho phép bỏ qua kiểm soát. Nếu có xung đột giữa các bên, BA ghi căn cứ, tác động và người cần ra quyết định thay vì âm thầm chọn cách hiểu thuận lợi cho một phương án.

## 4. Diễn đạt hai loại tiêu chí theo hai cấu trúc khác nhau

### Điều kiện bắt buộc

Một bản mô tả nên có:

- Mã điều kiện và nội dung cần đáp ứng.
- Căn cứ và người có trách nhiệm xác nhận.
- Phạm vi, phiên bản và thời điểm áp dụng.
- Bằng chứng hoặc phép thử tối thiểu.
- Quy tắc kết luận đạt, không đáp ứng hoặc chưa chứng minh.

Ví dụ:

> G1: Phiếu có số tiền hợp lệ nhưng thiếu chứng từ phải được trả lại trước khi chọn hoặc tạo cấp duyệt. Bằng chứng gồm đầu vào, trạng thái và dấu vết chọn cấp trong bộ kiểm tra đã xác định. Nếu đã tạo cấp rồi mới trả lại, điều kiện không đáp ứng. Nếu thiếu dấu vết cần thiết, điều kiện chưa được chứng minh.

### Tiêu chí có thể đánh đổi

Một bản mô tả nên có:

- Khía cạnh ưu tiên và lý do liên quan đến kết quả nghiệp vụ.
- Hướng tốt hơn, chẳng hạn chi phí thấp hơn hoặc thao tác ít hơn.
- Thước đo, thang chấm và phạm vi quan sát.
- Trọng số hoặc quy tắc so sánh được thống nhất.
- Cách xử lý thiếu dữ liệu và giới hạn của số đo.

Ví dụ:

> K2: Trong cùng bộ 10 nhiệm vụ thao tác, phương án giúp người thử hoàn thành nhiều nhiệm vụ không có hướng dẫn sẽ được ưu tiên cao hơn. Ghi điều kiện thử và kết quả từng nhiệm vụ; không suy rộng bộ thử nhỏ thành tỷ lệ thành công của mọi người dùng tương lai.

Từ “dễ dùng” tự nó chưa đủ cho một trong hai loại. Nếu có một mức tối thiểu bắt buộc, cần viết mức đó và phép kiểm tra riêng. Phần cải thiện vượt mức tối thiểu có thể trở thành tiêu chí ưu tiên.

## 5. Một khía cạnh có thể xuất hiện ở cả hai tầng

Có điều kiện tối thiểu và vẫn có sự khác nhau đáng ưu tiên sau khi đủ điều kiện. Điều này không mâu thuẫn nếu hai vai trò được viết rõ.

| Khía cạnh | Tầng bắt buộc | Tầng có thể đánh đổi |
|---|---|---|
| Chi phí | Không vượt giới hạn cứng đã xác nhận trong cùng phạm vi | Trong tập không vượt giới hạn, mức chi thấp hơn có thể được ưu tiên |
| Dữ liệu đo lường | Có đủ sự kiện để tính thời gian chờ và tỷ lệ sai cấp | Có thêm cách lọc, cảnh báo hoặc thao tác phân tích thuận tiện |
| Thời gian triển khai | Kịp một hạn chót cứng nếu hạn đó có căn cứ | Sớm hơn trong phạm vi chấp nhận có thể đáng ưu tiên |
| Vận hành | Đạt trách nhiệm hoặc kiểm soát tối thiểu đã xác nhận | Tài liệu tốt hơn, quản trị ít công sức hơn hoặc chuyển giao thuận tiện hơn |

Không cộng hai lần cùng một lợi ích mà không nhận ra. Ví dụ, nếu đã cho điểm cao vì đủ sự kiện đo lường, lại cho một tiêu chí khác đúng cùng nội dung, phương án có thể được ưu ái ngoài ý định. Tầng bắt buộc thường chỉ xác nhận đạt hoặc chưa; tầng ưu tiên phải nêu phần khác biệt vượt mức tối thiểu.

Cũng cần tránh hạ thấp điều kiện tối thiểu để tạo chỗ cho điểm số. Một màn hình báo cáo thuận tiện không bù cho việc thiếu thời điểm bắt đầu xử lý thực tế. Muốn đo thời gian chờ đã định nghĩa, phải có đúng sự kiện cần thiết hoặc ghi nhận rõ dữ liệu thiếu.

## 6. Thiết kế cơ chế hai tầng

Cơ chế đơn giản:

**Tầng 1: xét điều kiện bắt buộc → chỉ giữ hồ sơ có đủ bằng chứng đạt tất cả điều kiện.**

**Tầng 2: so sánh tiêu chí có thể đánh đổi → áp dụng trong tập đã đủ điều kiện.**

Với phương án p, có thể diễn đạt tập đủ điều kiện như sau:

**Đủ điều kiện(p) khi G1(p), G2(p), …, Gn(p) đều đã được chứng minh đạt.**

Tại thời điểm chốt bằng chứng, nếu một điều kiện bắt buộc chưa chứng minh, phương án không nằm trong tập đủ điều kiện. Không chấm điểm ưu tiên để bù cho phần chưa biết đó.

| Trạng thái của một điều kiện | Ý nghĩa | Tác động ở tầng 1 |
|---|---|---|
| Đã chứng minh đạt | Bằng chứng đủ theo phép kiểm tra và phạm vi thống nhất | Thông qua điều kiện này |
| Đã quan sát không đáp ứng | Có kết quả cho thấy vi phạm điều kiện | Không thông qua |
| Chưa chứng minh | Chưa có bằng chứng đủ để xác nhận đạt | Không thông qua tại mốc chốt |
| Không áp dụng đã được xác nhận | Điều kiện ngoài phạm vi, có căn cứ và thẩm quyền | Ghi lý do; không tự sử dụng để né kiểm tra |

“Chưa chứng minh” không khẳng định sản phẩm chắc chắn không thể làm được. Nó xác định rằng quyết định hiện tại không thể coi điều đó đã đạt. Nếu cho phép bổ sung bằng chứng, phải có quy tắc, mốc và cách đánh giá nhất quán.

Lời hứa có chức năng trong tương lai, mô tả tiếp thị hoặc một mẫu màn hình không tự chứng minh hành vi vận hành. Một kết quả thử cũng chỉ có giá trị trong phạm vi, dữ liệu và cấu hình đã quan sát.

Không đưa điều kiện bắt buộc vào bảng trọng số với điểm 0 khi không đạt, rồi để các điểm 5 khác kéo tổng lên. Cơ chế đó biến điều kiện bắt buộc thành một tiêu chí có thể bù trừ, trái với vai trò đã xác nhận.

## 7. Tình huống nghiệp vụ: quy tắc duyệt không dùng để đánh đổi

Dữ kiện của quy trình:

1. Trước tiên kiểm tra số tiền là số nguyên dương. Không chấp nhận số 0, số âm hoặc số có phần thập phân. Không làm tròn để biến đầu vào không hợp lệ thành hợp lệ.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt.
3. Nếu số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa phải là phê duyệt. Kết quả thử phân cấp không được báo thành đã có quyết định duyệt của người có thẩm quyền.

### Bộ kiểm tra giả lập

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Không hợp lệ ở bước số tiền; không chọn cấp |
| Q02 | -10.000 | Đủ | Không hợp lệ ở bước số tiền; không chọn cấp |
| Q03 | 8.000.000,5 | Đủ | Không phải số nguyên; không làm tròn; không chọn cấp |
| Q04 | 8.000.000 | Thiếu | Trả lại bổ sung; chưa chọn cấp |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung; chưa chọn cấp |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 20.000.001 | Đủ | Chọn giám đốc |

Với Q04 và Q05, cấp hiện tại đang trống không đủ chứng minh thứ tự kiểm soát đúng. Phương án có thể đã chọn rồi xóa cấp khi trả lại. Cần dấu vết hoặc dữ liệu cho thấy việc chọn cấp chưa xảy ra trước bước yêu cầu bổ sung.

Nếu một hồ sơ đề nghị “cho điểm cao vì đã chọn đúng giám đốc ở Q07 để bù việc chọn cấp quá sớm ở Q05”, câu trả lời là không. Đây là các phần của cùng quy tắc bắt buộc, không phải hai ưu điểm có thể cộng bù.

## 8. Dữ liệu đo lường: tối thiểu phải đúng định nghĩa

### Thời gian chờ

Trong bài, thời gian chờ của một phiếu đã bắt đầu xử lý là:

**Thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Nếu giao sai cấp rồi sửa, giữ mốc giao đầu để không xóa phần chờ do sửa sai. Có thể đo riêng từng chặng khi cần, nhưng đó là chỉ số khác với định nghĩa trên.

Không lấy thời điểm hoàn tất thay cho bắt đầu. Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc cần báo dữ liệu thiếu; không xếp thành chưa bắt đầu và không gán chờ bằng 0.

Thời gian lập phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ nằm ngoài phép đo này; nếu cần đo toàn trình, xác định thêm các mốc riêng.

### Tỷ lệ sai cấp

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần giao đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu tính một lần. Sửa cấp về đúng không xóa lỗi ban đầu. Phiếu chưa hợp lệ hoặc thiếu chứng từ mà vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không đưa vào mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

### Ví dụ nhật ký độc lập với hồ sơ nhà cung cấp

Bảng dưới là dữ liệu giả lập chỉ để minh họa phép đo, không phải kết quả thử hoặc vận hành của A, B, C. Mọi mốc cùng ngày, tính theo phút lịch, chốt lúc 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu | Trạng thái tại 10:00 |
|---|---:|---|---|---|---|---|
| M01 | 9.000.000 | Đủ | Trưởng bộ phận | 08:30 | 08:45 | Đã bắt đầu |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 08:40 | 09:05 | Sửa sang giám đốc lúc 08:50, rồi bắt đầu |
| M03 | 24.000.000 | Đủ | Giám đốc | 09:00 | — | Chưa bắt đầu |
| M04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:10 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| M05 | 15.000.000 | Thiếu | Trưởng bộ phận | 09:20 | — | Chưa bắt đầu; thiếu chứng từ |

Có 4 phiếu đủ điều kiện đã được giao là M01–M04. M02 sai cấp ở lần đầu, nên tỷ lệ sai cấp là 1/4 = **25%**. M05 là 1 lỗi kiểm soát đầu vào cần báo riêng.

M01 chờ 15 phút; M02 chờ 25 phút tính từ 08:40. Trung bình của **hai phiếu đủ điều kiện có đủ mốc** là **20 phút**. M03 chưa bắt đầu, tuổi hàng chờ là 60 phút. M04 thiếu mốc bắt đầu dù được xác nhận đã bắt đầu.

Một phương án có thể được ưu tiên vì bảng điều khiển thuận tiện hơn, nhưng trước hết phải giúp giữ và đối chiếu đúng các loại dữ liệu này. Báo cáo một trung bình thấp mà bỏ qua phiếu chờ lâu hoặc dữ liệu thiếu không phải bằng chứng tốt hơn.

Mẫu trên chưa cho phép kết luận giải pháp cải thiện hiệu quả. Cần có thiết kế so sánh, tập phiếu, nguồn lực và điều kiện đo phù hợp khi đánh giá giá trị sau thay đổi.

## 9. Ba hồ sơ giả lập: sàng lọc trước khi chấm điểm

### Giả định bổ sung cho bài lựa chọn nhà cung cấp

Các giả định sau dùng riêng để minh họa đánh giá phương án:

- Cùng 150 người dùng và phạm vi chức năng, tích hợp, hỗ trợ, đào tạo được mô tả trong hồ sơ giả lập.
- Xem xét chi phí ba năm; tổng trong phạm vi chung không vượt 900 triệu đồng. Đây là giới hạn cứng được người có thẩm quyền giả định xác nhận.
- Các khoản trả một lần không trùng với phí hằng năm. Giá không đổi trong ba năm; chưa xét thuế, lạm phát hoặc chiết khấu.
- Chưa có hạn chót cứng về thời gian triển khai trong bài. Lịch ngắn hơn là tiêu chí ưu tiên khi có kế hoạch và điều kiện tương đương.
- Mọi hồ sơ được xét tại cùng một mốc chốt bằng chứng và theo cùng bộ kiểm tra.

### Điều kiện bắt buộc

| Mã | Điều kiện | Bằng chứng tối thiểu |
|---|---|---|
| G1 | Đúng quy tắc và thứ tự kiểm soát | Chạy đủ Q01–Q08; giữ đầu vào, kết quả và dấu vết cần chứng minh chưa chọn cấp với trường hợp phải dừng |
| G2 | Có dữ liệu đo lường đúng định nghĩa | Xuất và đối chiếu mã phiếu, trạng thái đủ điều kiện, cấp giao đầu, lịch sử sửa cấp, mốc giao, mốc bắt đầu nếu có và trạng thái dữ liệu thiếu |
| G3 | Chi phí ba năm không quá 900 triệu đồng trong phạm vi chung | Bảng chi phí đủ cấu phần bắt buộc, nêu rõ giả định và phần bao gồm |

### Chi phí đã được chuẩn hóa

Đơn vị: triệu đồng.

| Khoản mục | A | B | C |
|---|---:|---:|---:|
| Thiết lập, cấu hình và tích hợp, một lần | 150 | 120 | 200 |
| Thuê bao và hỗ trợ, mỗi năm | 150 | 140 | 160 |
| Nhân lực nội bộ quy đổi, tổng ba năm | 100 | 80 | 80 |
| Kết thúc sử dụng và bàn giao dữ liệu, một lần | 50 | 30 | 40 |
| **Tổng ba năm** | **150 + 150 × 3 + 100 + 50 = 750** | **120 + 140 × 3 + 80 + 30 = 650** | **200 + 160 × 3 + 80 + 40 = 800** |

Không có khoản bắt buộc chưa xác định trong phạm vi giá giả lập này. Trong công việc thực tế, nếu còn một khoản quan trọng chưa rõ, phải ghi phần thiếu và chưa kết luận đạt giới hạn chỉ bằng cách cho khoản đó bằng 0.

### Kết quả điều kiện bắt buộc

| Hồ sơ | G1 | G2 | G3 | Kết luận |
|---|---|---|---|---|
| A | Đã chứng minh đạt toàn bộ bộ thử | Đã chứng minh đạt | 750 ≤ 900, đạt | Được chấm tiêu chí đánh đổi |
| B | Chưa chứng minh: thiếu Q03 và dấu vết thứ tự của Q05 | Đã chứng minh đạt | 650 ≤ 900, đạt | Loại khỏi vòng hiện tại trước khi chấm điểm |
| C | Đã chứng minh đạt toàn bộ bộ thử | Đã chứng minh đạt | 800 ≤ 900, đạt | Được chấm tiêu chí đánh đổi |

B có giá thấp nhất nhưng chưa đủ điều kiện. Không tính một tổng điểm giả định cho B để cho thấy B “có thể thắng”. Cũng không ghi B chắc chắn không thể đáp ứng; ghi đúng là chưa có đủ bằng chứng G1 tại mốc chốt.

Nếu mở vòng bổ sung bằng chứng, cần có thẩm quyền, mốc và cơ hội nhất quán cho các bên. Chỉ sau khi chứng minh đủ điều kiện mới được đưa hồ sơ vào vòng chấm tương ứng.

## 10. So sánh A và C bằng tiêu chí có thể đánh đổi

Trong ca giả lập, nhóm thống nhất bốn tiêu chí, tổng trọng số 100. Điểm đánh giá từ 0 đến 5 theo quy tắc bên dưới. Chỉ tính điểm khi có đủ bằng chứng cần thiết; điểm 0 mô tả một kết quả quan sát theo thang nếu áp dụng, không mặc nhiên có nghĩa “chưa biết”.

**Điểm quy đổi = trọng số × điểm đánh giá / 5.**

Các trọng số thể hiện mức ưu tiên trong mô hình đã chọn. Chúng không phải giá tiền, tỷ lệ thành công hoặc số phần trăm lợi ích sẽ thu được.

### Thang chấm giả lập

| Tiêu chí | Trọng số | Quy tắc chấm |
|---|---:|---|
| K1. Chi phí ba năm | 30 | 5 nếu không quá 750; 4 nếu trên 750 đến 800; 3 nếu trên 800 đến 850; 2 nếu trên 850 đến 875; 1 nếu trên 875 đến 900. Đơn vị triệu đồng; vượt 900 bị loại ở G3, không dùng điểm thấp để bù |
| K2. Khả dụng trên bộ nhiệm vụ | 25 | Trong cùng 10 nhiệm vụ không có người hướng dẫn: 5 nếu hoàn thành 9–10; 4 nếu 7–8; 3 nếu 5–6; 2 nếu 3–4; 1 nếu 1–2; 0 nếu không hoàn thành nhiệm vụ nào |
| K3. Lịch triển khai có căn cứ | 25 | Với kế hoạch đủ phạm vi và phụ thuộc: 5 nếu không quá 6 tuần; 4 nếu 7–8; 3 nếu 9–10; 2 nếu 11–12; 1 nếu trên 12. Thiếu kế hoạch làm căn cứ thì chưa chấm |
| K4. Chuẩn bị bảo trì quy tắc | 20 | Một điểm cho mỗi hạng mục có bằng chứng trong danh sách năm hạng mục dưới đây; từ 0 đến 5 |

Năm hạng mục K4 là: hướng dẫn thay đổi được xác nhận; quản lý phiên bản cấu hình; diễn tập khôi phục cấu hình; nhân sự nội bộ tự thực hiện bài thay đổi mẫu; người dự phòng bảo trì được xác nhận. Trong tình huống này, đây là các mức chuẩn bị được dùng để ưu tiên thêm, không phải thay thế các điều kiện G1–G3.

Nếu tổ chức xác định một hạng mục K4 thật sự phải có trước khi tiếp tục, cần chuyển nó thành điều kiện bắt buộc bằng quyết định rõ ràng rồi đánh giá lại. Không giữ nó ở tầng ưu tiên nhưng lại loại một ứng viên như thể đó là điều kiện đã thống nhất.

Điểm K3 phản ánh kế hoạch có căn cứ được cung cấp, không chứng minh dự án tương lai chắc chắn hoàn thành đúng lịch. Điểm K2 chỉ có nghĩa với nhóm người thử, bộ nhiệm vụ và điều kiện đã ghi. Các khoảng điểm được giả định có thể dùng trong mô hình cộng; đó là lựa chọn phân tích của bài, không phải thang đo khách quan sẵn có của thị trường.

### Bằng chứng và điểm đánh giá

| Tiêu chí | A | Điểm A | C | Điểm C |
|---|---|---:|---|---:|
| K1 | 750 triệu đồng | 5 | 800 triệu đồng | 4 |
| K2 | Hoàn thành 8/10 nhiệm vụ | 4 | Hoàn thành 9/10 nhiệm vụ | 5 |
| K3 | Kế hoạch 10 tuần, đủ phạm vi và phụ thuộc đã liệt kê | 3 | Kế hoạch 8 tuần, đủ phạm vi và phụ thuộc đã liệt kê | 4 |
| K4 | Có bằng chứng 4/5 hạng mục; thiếu xác nhận người dự phòng | 4 | Có bằng chứng 3/5; thiếu diễn tập khôi phục và người dự phòng | 3 |

Không lấy bằng chứng này để khẳng định 80% hay 90% người dùng thực tế chắc chắn thao tác thành công. Số 8/10 và 9/10 là kết quả của bộ nhiệm vụ thử, cần có thiết kế và điều kiện so sánh phù hợp.

### Điểm quy đổi

| Tiêu chí | Trọng số | A | C |
|---|---:|---:|---:|
| K1 | 30 | 30 | 24 |
| K2 | 25 | 20 | 25 |
| K3 | 25 | 15 | 20 |
| K4 | 20 | 16 | 12 |
| **Tổng** | **100** | **81** | **81** |

A và C đồng điểm, nhưng không giống nhau. A có chi phí mô hình thấp hơn 50 triệu đồng và nhiều bằng chứng chuẩn bị bảo trì hơn. C có thêm một nhiệm vụ hoàn thành trong bộ thử và kế hoạch ngắn hơn hai tuần. Đây là sự đánh đổi cần được người quyết định hiểu rõ.

Không kết luận hai phương án có cùng giá trị kinh tế chỉ vì cùng 81 điểm. Cũng không tự dùng giá thấp làm cách phá hòa nếu quy tắc đó chưa được thống nhất. Có thể cần kiểm tra thêm những khác biệt quan trọng hoặc xác nhận lại ưu tiên của tổ chức.

## 11. Đọc đúng ý nghĩa của sự đánh đổi

Một cơ chế cộng điểm cho phép một tiêu chí yếu hơn được bù bằng tiêu chí khác mạnh hơn, trong tập đã đủ điều kiện. Điều này chỉ có ý nghĩa khi tổ chức chấp nhận loại sự bù trừ đó.

Ví dụ, tổ chức có thể chấp nhận kế hoạch dài hơn hai tuần nếu chi phí thấp hơn và việc bảo trì thuận tiện hơn. Nhưng điều này cần gắn với nguồn lực, ảnh hưởng vận hành và mức quan trọng của tiến độ. Nếu sau đó xuất hiện hạn chót cứng tám tuần, K3 không còn chỉ là một ưu tiên: cần xác nhận điều kiện mới và đánh giá lại tính khả thi.

Khi trình bày đánh đổi, BA nên viết bằng các khác biệt cụ thể:

> A có chi phí ba năm thấp hơn C 50 triệu đồng trong mô hình chung; kế hoạch của A dài hơn hai tuần. C đạt thêm một nhiệm vụ trong bộ thử khả dụng, trong khi A có thêm một hạng mục chuẩn bị bảo trì có bằng chứng. Với trọng số hiện tại, cả hai đạt 81 điểm.

Không viết “mỗi tuần sớm hơn trị giá 25 triệu đồng” chỉ bằng cách chia chênh lệch giá cho chênh lệch thời gian. Để quy đổi ra tiền cần một mô hình lợi ích, chi phí và tác động được xác nhận; đề bài chưa cung cấp dữ liệu đó.

Cũng không coi 81/100 là xác suất 81% thành công. Điểm tổng là biểu diễn các ưu tiên và quy tắc chấm được chọn. Một thay đổi nhỏ ở thang hoặc trọng số có thể làm thứ tự thay đổi mà không có bất kỳ năng lực thực tế mới nào được tạo ra.

Các tiêu chí có liên hệ chặt cần được xem xét cùng nhau. Nếu tiến độ nhanh đạt được bằng cách chuyển nhiều việc chuẩn bị cho khách hàng, phải kiểm tra chi phí và nguồn lực nội bộ, không chỉ cho điểm cao ở lịch. Nếu giao diện ít bước vì bỏ qua kiểm soát bắt buộc, phương án không qua G1; đó không phải một sự đánh đổi được phép.

## 12. Kiểm tra độ nhạy và xử lý thông tin thiếu

### Đổi ưu tiên trong tập đủ điều kiện

Giữ nguyên bằng chứng và điểm đánh giá, xem hai kịch bản trọng số khác nhau. Chúng dùng để hiểu tác động của ưu tiên, không âm thầm thay thế mô hình đã thống nhất.

| Kịch bản | K1 chi phí | K2 khả dụng | K3 lịch | K4 bảo trì | Tổng |
|---|---:|---:|---:|---:|---:|
| Gốc | 30 | 25 | 25 | 20 | 100 |
| Coi trọng chi phí hơn | 40 | 25 | 15 | 20 | 100 |
| Coi trọng lịch hơn | 20 | 25 | 35 | 20 | 100 |

Kết quả:

| Kịch bản | Điểm A | Điểm C | Diễn giải |
|---|---:|---:|---|
| Gốc | 81 | 81 | Đồng điểm theo mô hình hiện tại |
| Coi trọng chi phí hơn | 40 + 20 + 9 + 16 = 85 | 32 + 25 + 12 + 12 = 81 | A đứng trước |
| Coi trọng lịch hơn | 20 + 20 + 21 + 16 = 77 | 16 + 25 + 28 + 12 = 81 | C đứng trước |

Các kịch bản cho thấy lựa chọn phụ thuộc ưu tiên. Nếu người có thẩm quyền thay trọng số, cần ghi lý do, phiên bản và quyết định. Không đổi trọng số sau khi thấy bên được ưa thích chưa thắng mà không công khai sự thay đổi.

B vẫn không được tham gia ba bảng tính này vì chưa qua G1. Thay trọng số chi phí hoặc tiến độ không làm một điều kiện bắt buộc của B thành đạt.

### Thiếu thông tin ở tiêu chí ưu tiên

Nếu thiếu bằng chứng K4 của C, không tự cho C điểm 0 như thể đã quan sát không có hạng mục nào, cũng không cho điểm 5 vì nhà cung cấp nói sẽ làm đủ. Có thể tạm để chưa chấm và yêu cầu bổ sung.

Nếu cần phân tích ảnh hưởng của phần chưa biết, có thể dùng khoảng điểm 0–5 cho K4 để xem độ nhạy. Với trọng số gốc, các tiêu chí K1–K3 của C có tổng 69 điểm quy đổi; K4 có thể đóng góp từ 0 đến 20. Khoảng tổng là **69–89**, chưa đủ để kết luận C đứng trên hay dưới A ở 81 điểm.

Khoảng trên không phải điểm chính thức, không phải một phép đo xác suất. Nó cho thấy thông tin K4 có thể ảnh hưởng kết luận và đáng được kiểm chứng.

Cách xử lý khoảng điểm ở tầng ưu tiên không áp dụng để bỏ qua tầng bắt buộc. Khi G1 chưa chứng minh, không dùng một khoảng tổng điểm để cho phương án lọt vào tập đủ điều kiện.

## 13. Thay đổi tiêu chí và xử lý đề nghị ngoại lệ

### “Chỉ thiếu một điều kiện nhỏ”

Cần kiểm tra điều kiện đó có thật sự bắt buộc và căn cứ còn đúng không. Nếu đúng, hồ sơ không đủ điều kiện. Nếu nhóm nhận ra đã phân loại sai, người có thẩm quyền phải xác nhận thay đổi bộ tiêu chí rồi đánh giá lại mọi phương án bị ảnh hưởng. Không sửa riêng cho một hồ sơ.

### “Giá thấp nên có thể chấp nhận lỗi quy tắc”

Trong bài, đây không phải đánh đổi được cho phép. Các bước kiểm tra số tiền, chứng từ và cấp duyệt là yêu cầu nghiệp vụ đã cho. BA phải tìm cách đáp ứng hoặc báo không có phương án đủ điều kiện; không biến lỗi thành một khoản giảm điểm có thể mua bù bằng giá rẻ.

### “Hồ sơ sẽ bổ sung sau thời hạn”

Ghi trạng thái chưa chứng minh tại mốc chốt. Nếu tổ chức cho mở lại, cần mốc mới, cùng điều kiện kiểm tra và cơ hội nhất quán. Giữ lịch sử kết luận cũ. Một cuộc hẹn trình diễn chưa tạo ra bằng chứng đạt.

### “Không có ai đủ điều kiện”

Không tự chọn bên có tổng điểm cao nhất trong tập không đủ điều kiện. Có thể mở rộng khảo sát, làm rõ phạm vi, tìm phương án kết hợp hoặc đề nghị xem xét lại ràng buộc thuộc thẩm quyền tổ chức. Mọi phương án mới hoặc điều kiện mới đều cần hồ sơ và bằng chứng tương ứng.

### “Đã có người đồng ý bằng miệng”

Cần xác nhận người đó có thẩm quyền với điều kiện đang thay đổi, nội dung thay đổi cụ thể và phạm vi áp dụng. BA ghi quyết định theo cơ chế của tổ chức. Không tự diễn giải sự đồng ý với một ưu tiên thành chấp thuận bỏ qua toàn bộ kiểm soát.

Ví dụ, hạ giới hạn ngân sách từ 900 xuống 780 triệu đồng làm A với 750 triệu vẫn đạt G3, C với 800 triệu không còn đạt G3. B với 650 triệu vẫn chưa chứng minh G1. Lúc này chỉ A đủ điều kiện theo dữ liệu hiện có. Không đưa B vào để danh sách có hai bên và không dùng 81 điểm cũ của C để bỏ qua giới hạn mới.

## 14. Chuyển phân loại tiêu chí thành yêu cầu và nghiệm thu

Việc phân biệt hai tầng không dừng ở bảng lựa chọn. Nó còn ảnh hưởng đến đặc tả, mô hình quy trình, quy tắc quyết định và nghiệm thu.

| Nội dung phân tích | Cách diễn đạt trong hồ sơ BA |
|---|---|
| Quy tắc bắt buộc | Bảng quyết định chỉ rõ thứ tự số tiền → chứng từ → ngưỡng cấp duyệt |
| Quy trình | Thể hiện bước trả lại bổ sung trước nhánh giao người duyệt; phân định trách nhiệm của người gửi, kiểm tra và duyệt |
| Dữ liệu | Lưu cấp giao đầu và lịch sử sửa, mốc giao, mốc bắt đầu, trạng thái chưa bắt đầu và dữ liệu thiếu |
| Tiêu chí nghiệm thu | Dùng Q01–Q08 và bộ dữ liệu đối chiếu, nêu đầu vào, kết quả và bằng chứng |
| Ưu tiên có thể đánh đổi | Ghi thang khả dụng, lịch và mức chuẩn bị bảo trì; không biến chúng thành chấp thuận vi phạm kiểm soát |
| Đánh giá sau thay đổi | So sánh đúng định nghĩa thời gian chờ và sai cấp, kèm tập phiếu và giới hạn dữ liệu |

Một tính năng “có báo cáo hiệu quả” không đủ làm tiêu chí nghiệm thu nếu không biết báo cáo tính từ sự kiện nào. Một cam kết “cấu hình linh hoạt” không đủ nếu chưa có kịch bản thay đổi, trách nhiệm duy trì và cách khôi phục.

Trách nhiệm giữa hệ thống và con người cũng phải được làm rõ. Nếu nhà cung cấp yêu cầu kế toán kiểm tra thủ công số tiền trước khi đưa vào hệ thống, cần xác định đó có phải cách thực hiện nằm trong phạm vi được chấp nhận không, ai kiểm soát, bằng chứng nào được giữ và chi phí nội bộ bao nhiêu. Không tự coi việc chuyển kiểm soát sang một người là đã chứng minh hệ thống thực hiện quy tắc.

Trong quá trình triển khai, nếu một tiêu chí ưu tiên trở thành cam kết phải nghiệm thu, sự thay đổi cần được ghi rõ. Ngược lại, không hạ một điều kiện bắt buộc xuống “có thể làm sau” chỉ vì tiến độ gấp mà thiếu quyết định hợp lệ.

## 15. Bài tập thực hành

Hãy giải phần này trước khi đọc mục tự đối chiếu. Các câu hỏi chỉ dùng dữ liệu trong bài; không cần tìm sản phẩm hoặc nhà cung cấp thật.

### Bài tập 1 — Phân loại và làm rõ

Phân loại từng phát biểu thành điều kiện bắt buộc, tiêu chí có thể đánh đổi hoặc thông tin chưa đủ rõ. Nêu căn cứ và câu hỏi cần hỏi thêm.

1. Phiếu thiếu chứng từ phải được trả lại trước khi chọn cấp duyệt.
2. Giao diện phải đẹp.
3. Tổng chi phí không vượt 900 triệu đồng trong phạm vi ba năm, đã xác nhận là ngân sách cứng.
4. Ưu tiên lịch ngắn hơn, nhưng tổ chức sẵn sàng chờ để giảm công sức vận hành.
5. Phải dùng công nghệ mới nhất.
6. Có đủ dữ liệu tính thời gian chờ, còn cách lọc và hiển thị thuận tiện hơn sẽ được cộng điểm.

### Bài tập 2 — Viết thành tiêu chí có thể kiểm tra

Viết lại hai câu sau:

- “Hệ thống phải duyệt đúng.”
- “Hệ thống phải dễ dùng.”

Với câu thứ nhất, viết một điều kiện bắt buộc bao gồm thứ tự kiểm tra và ngưỡng 20 triệu đồng. Với câu thứ hai, viết một tiêu chí có thể đánh đổi, có bộ nhiệm vụ, cách quan sát và cách chấm. Không tự đặt mục tiêu giảm thời gian chờ hoặc SLA chưa được cung cấp.

### Bài tập 3 — Sàng lọc ba hồ sơ

Dùng A, B, C ở mục 9. Hãy xác định tập được chấm điểm, ghi lý do loại và giải thích vì sao giá 650 triệu đồng của B không bù cho phần thiếu ở G1.

Nếu B gửi một mẫu màn hình trả lại phiếu nhưng không có dấu vết chọn cấp, đã đủ để đổi kết luận của Q05 chưa? Nêu thông tin còn cần.

### Bài tập 4 — Tính điểm và diễn đạt đánh đổi

Tính lại điểm A, C theo trọng số gốc. Viết một đoạn ngắn nêu các khác biệt cụ thể giữa hai hồ sơ, kết quả tổng và điều chưa thể kết luận. Không dùng điểm tổng như xác suất thành công hoặc lợi ích tiền tệ.

### Bài tập 5 — Đổi ưu tiên và đổi điều kiện

Xét độc lập hai thay đổi:

1. Tăng trọng số chi phí từ 30 lên 40, giảm trọng số lịch từ 25 xuống 15, các trọng số khác giữ nguyên.
2. Giữ cách so sánh ưu tiên cũ nhưng ngân sách cứng được xác nhận giảm từ 900 xuống 780 triệu đồng.

Với mỗi thay đổi, nêu tầng đánh giá bị ảnh hưởng, kết quả A và C, và tình trạng của B. Giải thích vì sao hai loại thay đổi không nên được xử lý bằng cùng một phép cộng điểm.

### Bài tập 6 — Tình huống chọn cấp rồi xóa

Một ứng viên nhận phiếu 20.000.000 đồng thiếu chứng từ, tạo cấp giám đốc rồi trả lại và xóa cấp khỏi màn hình. Ứng viên đề nghị trừ một điểm thay vì loại, vì kết quả cuối là trả lại và giá của họ thấp hơn.

Hãy nêu kết luận đúng về G1, loại bằng chứng cần giữ và câu trả lời đối với đề nghị đánh đổi này.

### Bài tập 7 — Kiểm tra số đo

Dùng M01–M05 ở mục 8, tính lại tỷ lệ sai cấp, trung bình thời gian chờ của phiếu đủ điều kiện có đủ dữ liệu, tuổi hàng chờ của phiếu chưa bắt đầu, số phiếu thiếu mốc và lỗi đầu vào.

Sau đó giải thích vì sao không thể dùng mốc hoàn tất thay cho bắt đầu, hoặc gán M03 và M04 thời gian chờ bằng 0 để đủ năm dòng tính trung bình.

### Bài tập 8 — Thiếu thông tin ở tiêu chí ưu tiên

Giả sử toàn bộ bằng chứng K4 của C chưa được cung cấp, các dữ kiện khác không đổi. Hãy tính khoảng tổng điểm C theo trọng số gốc nếu K4 có thể từ 0 đến 5. Có thể kết luận C cao hơn A không? Cách xử lý này có cho phép đưa B vào bảng điểm không?

## 16. Gợi ý tự đối chiếu

### Bài tập 1

1. Bắt buộc theo quy tắc nghiệp vụ đã cho. Phải xem cả thứ tự và dấu vết chọn cấp.
2. Chưa đủ rõ. Cần chuyển “đẹp” thành kết quả sử dụng hoặc tiêu chí được định nghĩa; không tự dùng làm lý do loại.
3. Bắt buộc vì có giới hạn cứng, phạm vi và căn cứ thẩm quyền trong giả định.
4. Có thể đánh đổi. Vẫn cần định nghĩa lịch, phạm vi và cách so sánh công sức vận hành.
5. Chưa đủ rõ và chưa có căn cứ. Cần hỏi kết quả cần đạt, yêu cầu tương thích, giới hạn phiên bản hoặc lý do nghiệp vụ; mới nhất không tự là tốt nhất cho nhu cầu.
6. Hai tầng: có đủ dữ liệu là điều kiện tối thiểu; thuận tiện lọc và hiển thị là phần có thể dùng để ưu tiên nếu được định nghĩa và không tính trùng cùng lợi ích.

### Bài tập 2

Một điều kiện bắt buộc phù hợp:

> Kiểm tra số tiền là số nguyên dương trước; nếu không hợp lệ thì không chọn cấp. Khi số tiền hợp lệ nhưng thiếu chứng từ, trả lại trước khi chọn hoặc tạo cấp. Chỉ phiếu đủ điều kiện mới được chọn trưởng bộ phận nếu dưới 20 triệu đồng, hoặc giám đốc nếu từ 20 triệu đồng. Chạy bộ dữ liệu biên và ngoại lệ, giữ đầu vào, trạng thái và dấu vết chọn cấp; mọi tình huống phải đúng để xác nhận đạt.

Một tiêu chí ưu tiên phù hợp có thể dùng bộ 10 nhiệm vụ và thang K2 trong bài. Cần ghi người tham gia, điều kiện không hướng dẫn, cách xác định nhiệm vụ hoàn thành và bằng chứng. Không dùng “cảm giác dễ dùng” của người trình diễn thay kết quả của người thử.

### Bài tập 3

A và C được chấm tiêu chí đánh đổi. B bị loại khỏi vòng hiện tại vì chưa chứng minh đầy đủ G1, cụ thể thiếu Q03 và dấu vết thứ tự của Q05. Giá thấp chỉ là ưu điểm trong một khía cạnh và đạt G3; không thay thế G1.

Mẫu màn hình trả lại chưa đủ chứng minh chưa từng chọn cấp. Cần dữ liệu hoặc dấu vết phù hợp cho biết trình tự tạo cấp và trả lại, gắn với đúng phiếu, cấu hình và lần thử. Nếu vẫn thiếu, giữ trạng thái chưa chứng minh chứ không kết luận đạt.

### Bài tập 4

A: 30 + 20 + 15 + 16 = 81. C: 24 + 25 + 20 + 12 = 81.

A thấp hơn 50 triệu đồng trong mô hình giá và có thêm một hạng mục chuẩn bị bảo trì được chứng minh; C hoàn thành thêm một nhiệm vụ khả dụng và có kế hoạch ngắn hơn hai tuần. Đồng điểm không có nghĩa hai bên tạo cùng lợi ích kinh tế hoặc có cùng xác suất thành công. Cần xác nhận ưu tiên hoặc kiểm chứng thêm những khác biệt ảnh hưởng quyết định; không tự đặt quy tắc phá hòa sau khi đã thấy kết quả.

### Bài tập 5

Thay đổi thứ nhất tác động tầng ưu tiên. A được 85 điểm, C được 81 điểm; A đứng trước theo kịch bản coi trọng chi phí hơn. B vẫn chưa qua G1 và không được chấm.

Thay đổi thứ hai tác động tầng bắt buộc. A có 750 triệu đồng, trong giới hạn mới 780; C có 800 triệu đồng, vượt giới hạn mới nên không đủ điều kiện. B có 650 triệu đồng nhưng vẫn chưa chứng minh G1. Chỉ A đủ điều kiện theo dữ liệu hiện có.

Tăng trọng số thay cách đánh giá sự bù trừ trong tập đủ điều kiện. Đổi giới hạn cứng thay tập đủ điều kiện. Không dùng điểm cao để cứu C khỏi G3 mới, và không dùng giá thấp để đưa B qua G1.

### Bài tập 6

Đã quan sát hành vi không đáp ứng G1: số tiền hợp lệ nhưng thiếu chứng từ phải được trả lại trước khi chọn cấp. Tạo giám đốc rồi xóa không tương đương chưa tạo cấp.

Giữ đầu vào, dấu vết tạo và xóa cấp, sự kiện trả lại, mã phiếu, cấu hình và điều kiện thử. Ghi là không đáp ứng trong phép thử này, không phải chỉ thiếu bằng chứng. Nếu điều kiện vẫn bắt buộc, hồ sơ không qua vòng tương ứng; trừ điểm không đúng cơ chế và giá thấp không bù được.

Việc sửa rồi thử lại chỉ được thực hiện theo quy tắc xem xét lại đã được phép; cần giữ lịch sử kết quả trước đó.

### Bài tập 7

M01–M04 là 4 phiếu đủ điều kiện đã được giao. M02 sai cấp ở lần đầu, nên tỷ lệ sai cấp 1/4 = 25%. Sửa sang giám đốc không xóa lỗi.

M01 chờ 15 phút, M02 chờ 25 phút, trung bình của hai phiếu tính được là 20 phút. M03 là 1 phiếu chưa bắt đầu, tuổi hàng chờ 60 phút tại 10:00. M04 là 1 phiếu đã bắt đầu nhưng thiếu mốc. M05 thiếu chứng từ mà vẫn được giao là 1 lỗi đầu vào cần báo riêng.

Mốc hoàn tất bao gồm khoảng sau khi bắt đầu và không thể thay mốc bắt đầu của chỉ số này. M03 chưa có thời gian chờ kết thúc, còn M04 thiếu dữ liệu; gán 0 làm sai nghĩa. M05 không đủ điều kiện, nên không trộn vào nhóm đang tính. Không có cơ sở tính một trung bình đúng cho cả năm dòng theo định nghĩa đang dùng.

### Bài tập 8

C có 24 + 25 + 20 = 69 điểm quy đổi từ K1–K3. K4 trọng số 20, điểm 0–5 đóng góp 0–20. Khoảng tổng C là 69–89.

A có 81 nên khoảng này chưa cho phép kết luận C chắc chắn cao hơn hoặc thấp hơn A. Cần bổ sung bằng chứng hoặc nêu rõ mức không chắc chắn. Không biến cận trên 89 thành điểm chính thức.

B vẫn chưa qua G1. Phân tích khoảng ở một tiêu chí ưu tiên không làm mất yêu cầu sàng lọc bắt buộc và không cho phép đưa B vào bảng điểm.

## 17. Mẫu hồ sơ phân loại và quyết định

Có thể lưu một bảng tiêu chí để người khác kiểm tra lại cách nhóm phân loại:

| Mã | Nội dung | Loại | Căn cứ và thẩm quyền | Phép kiểm tra hoặc thang chấm | Bằng chứng | Quy tắc khi thiếu |
|---|---|---|---|---|---|---|
| G… | Kết quả tối thiểu cần đạt | Bắt buộc | Ai xác nhận và vì sao phải có | Điều kiện thông qua rõ ràng | Mã tài liệu, dữ liệu, phép thử | Chưa chứng minh, không qua vòng hiện tại |
| K… | Sự khác nhau muốn ưu tiên | Có thể đánh đổi | Kết quả nghiệp vụ liên quan | Hướng tốt hơn, điểm và trọng số | Dữ liệu so sánh cùng phạm vi | Bổ sung hoặc phân tích độ nhạy theo quy tắc |

Một bản ghi quyết định cần nêu phạm vi, mốc chốt, phiên bản tiêu chí, tập đủ điều kiện, lý do loại, bảng so sánh, sự đánh đổi và việc còn phải xác minh. Nếu đổi điều kiện hoặc trọng số, lưu cả bản cũ, căn cứ thay đổi và kết quả đánh giá lại.

Trong ca của bài, kết luận tại trọng số gốc là A và C đủ điều kiện và cùng đạt 81 điểm ưu tiên; B chưa được chấm vì thiếu bằng chứng bắt buộc. Hồ sơ cần trình bày các khác biệt thực tế giữa A và C và đề xuất bước xác minh tiếp theo, thay vì gọi điểm số là quyết định mua sắm. Cách làm này giữ được liên kết từ nhu cầu, quy tắc và dữ liệu đến yêu cầu, nghiệm thu và đánh giá giá trị sau thay đổi.
