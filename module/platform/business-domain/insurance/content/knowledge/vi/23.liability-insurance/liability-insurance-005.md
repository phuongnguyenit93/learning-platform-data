# Ngày hồi tố, thời hạn thông báo và giai đoạn báo cáo mở rộng

> **Trọng tâm:** Xác định đúng các mốc thời gian quyết định một yêu cầu trách nhiệm thuộc hợp đồng nào, thay vì dùng ngày tai nạn, ngày nhập hệ thống hay ngày nhận đủ chứng từ làm một ngày duy nhất. **Nguyên tắc cốt lõi:** Cửa sổ cho hành vi, cửa sổ cho yêu cầu của bên thứ ba và cửa sổ báo cho doanh nghiệp bảo hiểm có thể khác nhau; mở rộng một cửa sổ không tự động mở rộng hai cửa sổ còn lại.

Một công ty tư vấn thực hiện công việc từ năm trước, nhận yêu cầu bồi thường sau khi hợp đồng hết hạn, rồi nộp thêm hóa đơn nhiều tháng sau đó. Câu hỏi không chỉ là “hồ sơ đến muộn bao nhiêu ngày?”. Người phân tích nghiệp vụ phải chỉ ra sự kiện nào kích hoạt trách nhiệm, ai đã nhận thông tin gì, bằng chứng nào xác lập thời điểm đó, cơ chế mở rộng nào đã có hiệu lực và khoản tiền còn lại thuộc giới hạn của kỳ nào.

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm trách nhiệm. Không hướng dẫn lập trình hệ thống ngày giờ, không thay người có thẩm quyền giải thích hợp đồng và không coi ví dụ học tập là kết luận cho một tranh chấp thực tế. Các tên, ngày tháng, số tiền và điều kiện mang nhãn **HỒI-TỐ-HỌC** bên dưới đều là giả định do bài học đặt ra, không phải sản phẩm đang được bán.

Trong bài, giai đoạn báo cáo mở rộng được viết tắt là **ERP** (Extended Reporting Period); **insurer** chỉ doanh nghiệp bảo hiểm. Nhãn **claims-made** hướng việc đọc vào yêu cầu được đưa ra, còn **occurrence** hướng vào sự kiện theo định nghĩa; chúng không thay cho việc xác định đầy đủ điều kiện thời gian, chế độ pháp lý và nội dung đã giao kết.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt ngày thực hiện hành vi, ngày phát sinh thiệt hại, ngày phát hiện, ngày yêu cầu lần đầu và ngày báo cho doanh nghiệp bảo hiểm.
- Đọc ngày hồi tố theo đúng loại hành vi hoặc sự cố mà điều khoản gắn với nó, không mặc nhiên lấy ngày phát hành làm mốc hồi tố.
- Tách nghĩa vụ báo tin, hạn cuối tiếp nhận thông báo, thời hạn nộp hồ sơ và thời gian giải quyết sau khi đủ hồ sơ.
- Phân biệt cơ chế tiếp nhận thông báo muộn về yêu cầu đã có với cơ chế cho yêu cầu lần đầu xuất hiện trong giai đoạn báo cáo mở rộng.
- Xác minh điều kiện lựa chọn, phí, phụ lục, thời điểm hiệu lực và giới hạn của một quyền báo cáo mở rộng cụ thể.
- Giữ đúng phiên bản và kỳ giới hạn khi hồ sơ được bổ sung, tái tục, đổi doanh nghiệp bảo hiểm hoặc hết giai đoạn báo cáo.
- Thiết kế đầu ra có lý do cho trường hợp thiếu bằng chứng, các mốc mâu thuẫn, thông báo trùng và nhiều yêu cầu liên quan.
- Tính nghĩa vụ lũy kế, số tăng thêm và số còn phải trả mà không cấp lại hạn mức chỉ vì mở giai đoạn báo cáo mới.

## 1. Phạm vi và cách đọc nguồn

### 1.1. Ba tầng không được trộn

**Tầng pháp luật:** Điều 58 Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH, đặt điều kiện về yêu cầu của người thứ ba và hành vi gây thiệt hại trong thời hạn bảo hiểm. Điều 30 điều chỉnh thời hạn nộp hồ sơ, gồm cách tính riêng khi có yêu cầu của người thứ ba. Hai điều không phải cùng một đồng hồ. Khi áp dụng, phải đối chiếu chế độ pháp lý và điều khoản cụ thể, không dùng nhãn tiếng Anh thay việc đọc quy định. [Nguồn chính thức, Điều 30 và 58, trang PDF 19 và 28](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=28).

**Tầng bắt buộc có phạm vi riêng:** Điều 46(1)(b) bản hợp nhất 64/2026/VBHN-NĐ-BTC, trong chế độ trách nhiệm nghề nghiệp tư vấn xây dựng, xét yêu cầu lần đầu đối với người được bảo hiểm và thông báo cho doanh nghiệp bảo hiểm trong thời hạn bảo hiểm. Khoản 3(a) còn có nghĩa vụ báo ngay, sau đó báo bằng văn bản trong 14 ngày. Đây là ví dụ cần đọc nhiều điều kiện thời gian cùng lúc, không phải quy tắc cho mọi sản phẩm trách nhiệm. [Nguồn Chính phủ, Điều 46, trang PDF 36–37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/64-vbhn-btc.signed.pdf#page=37).

**Tầng tài liệu sản phẩm minh họa:** Mẫu Cyber Insurance của MSIG Việt Nam có quy định báo yêu cầu tại IV.3 và mở rộng tại V.10. V.10 gắn quyền mở rộng với lựa chọn, phí, phụ lục, phạm vi thời gian và giới hạn dùng chung; không khôi phục phần giới hạn đã sử dụng. Đây là mẫu riêng của nghiệp vụ mạng, chỉ minh họa cách đọc cấu trúc, không áp nguyên sang tư vấn xây dựng hoặc mọi hợp đồng trách nhiệm. [Mẫu chính thức, IV.3, V.10 và V.12, trang PDF 16, 19–20](https://www.msig.com.vn/sites/default/files/downloads/CYBER_INSURANCE_0.pdf#page=19).

Phần còn lại xây dựng mô hình phân tích và ca giả lập để luyện phương pháp. Các kết luận của ca dựa trên bộ điều kiện được nêu đầy đủ trong đề, không suy rằng các nguồn trên cùng tạo thành một sản phẩm chung. Khi làm thật, một điều khoản chưa rõ cần được chuyển người có thẩm quyền xác nhận; chưa được thay bằng điều kiện thuận tiện cho hệ thống.

### 1.2. Đầu ra cần bàn giao

Một đầu ra tốt không dừng ở cờ “đúng hạn”. Nó trả lời được năm nhóm câu hỏi:

1. **Căn cứ:** Chế độ pháp lý, hợp đồng, giấy chứng nhận và phụ lục nào đang được áp dụng?
2. **Sự kiện thời gian:** Những mốc nào đã xác minh; mốc nào chỉ là lời khai hoặc còn mâu thuẫn?
3. **Đường xét:** Theo cửa sổ thông thường, cơ chế thông báo hoàn tất sau hạn, thông báo hoàn cảnh hay giai đoạn mở rộng nào?
4. **Kết quả:** Qua cổng thời gian, chưa đủ căn cứ, cần xem xét pháp lý hay không đáp ứng điều kiện đã chỉ rõ?
5. **Hệ quả:** Tiếp tục xét phạm vi nào, gắn vào kỳ giới hạn nào và có thay đổi nghĩa vụ đã duyệt hay không?

“Qua cổng thời gian” chỉ là một kết quả trung gian. Nó chưa xác nhận người được bảo hiểm có trách nhiệm dân sự, chưa loại bỏ các loại trừ, chưa chấp nhận số tiền yêu cầu và chưa xác định tài khoản nhận tiền.

## 2. Bản đồ thời gian: phải biết ai làm gì vào ngày nào

### 2.1. Một hồ sơ có nhiều ngày hợp lệ

| Mốc | Ý nghĩa cần xác minh | Bằng chứng thường phải đối chiếu | Sai lầm nếu gộp vào ngày khác |
|---|---|---|---|
| Ngày hành vi hoặc thiếu sót | Công việc bị cho là gây trách nhiệm đã diễn ra khi nào | Hồ sơ giao việc, bản thiết kế, biên bản bàn giao, lịch sửa đổi | Lấy ngày phát hiện thay cho ngày hành vi |
| Ngày thiệt hại | Thiệt hại thực tế bắt đầu hoặc xảy ra vào lúc nào | Hồ sơ giám định, nhật ký vận hành, chứng cứ của bên thiệt hại | Coi mọi hành vi đều gây thiệt hại ngay lập tức |
| Ngày biết hoàn cảnh | Chủ thể có thẩm quyền trong doanh nghiệp biết thông tin nào có khả năng dẫn tới yêu cầu | Thư cảnh báo, báo cáo nội bộ, nội dung và người nhận | Coi mọi sự cố nội bộ đã là yêu cầu bồi thường |
| Ngày yêu cầu lần đầu | Bên thứ ba đã đưa ra điều gì chống lại người được bảo hiểm | Thư yêu cầu, hồ sơ giao nhận, biên bản hoặc văn bản tố tụng | Dùng ngày doanh nghiệp bảo hiểm mở mã hồ sơ |
| Ngày báo doanh nghiệp bảo hiểm | Thông báo đủ điều kiện đã đến đúng nơi nhận khi nào | Xác nhận cổng tiếp nhận, email gốc, hồ sơ chuyển phát | Đồng nhất gửi cho môi giới với insurer đã nhận |
| Ngày nhận đủ hồ sơ | Tập chứng cứ cần thiết cho việc giải quyết đã hoàn tất khi nào | Danh sách thiếu, xác nhận nhận bổ sung, quyết định chốt bộ hồ sơ | Dời ngày báo yêu cầu đầu tiên sang ngày đủ giấy tờ |
| Ngày quyết định hoặc thanh toán | Nghĩa vụ được phê duyệt và thực trả vào lúc nào | Quyết định nghiệp vụ, lệnh trả, sao kê | Gắn hồ sơ sang kỳ đang thanh toán |

Không phải hợp đồng nào cũng sử dụng tất cả các mốc trên để kích hoạt bảo hiểm. Tuy vậy, việc giữ chúng riêng giúp chứng minh mốc nào có vai trò quyết định và mốc nào chỉ phục vụ vận hành. Không nên xóa một ngày chỉ vì hiện tại chưa dùng trong công thức.

Một email có thể mang hai vai trò: chứa yêu cầu lần đầu của bên thứ ba và đồng thời được người được bảo hiểm chuyển tiếp cho insurer. Muốn kết luận hai mốc trùng nhau phải có bằng chứng cho cả hai hành động, không chỉ thấy cùng một file đính kèm.

### 2.2. “Lần đầu” là kết luận cần chứng cứ

Trước khi chọn ngày yêu cầu lần đầu, cần xác định đúng phạm vi tìm kiếm:

- Yêu cầu chống lại ai: pháp nhân được bảo hiểm, cá nhân hành nghề hay một đơn vị không thuộc phạm vi?
- Nội dung có phải yêu cầu theo định nghĩa của hợp đồng hay mới là phản ánh về chất lượng?
- Đã có thư, lời yêu cầu hoặc thủ tục trước đó mà định nghĩa nhận diện hay chưa?
- Một thông báo mới có thực sự là yêu cầu khác, hay chỉ đổi số tiền, bổ sung người đại diện hoặc gửi lại nội dung cũ?
- Ai trong tổ chức đã nhận và quyền nhận của người đó được xác định như thế nào?
- Có quy tắc về các yêu cầu liên quan, thông báo hoàn cảnh hoặc coi như đã đưa ra từ thời điểm trước không?

Không tự khẳng định “email đầu tiên trong hệ thống là lần đầu”. Hệ thống có thể được triển khai sau sự việc; hồ sơ của môi giới, chi nhánh hoặc người đại diện có thể cho thấy một chuỗi trước đó. Ngược lại, một nhật ký nội bộ không tự biến thành yêu cầu của bên thứ ba.

### 2.3. Hai trục thời gian của bằng chứng

Cần phân biệt **thời điểm nghiệp vụ được chứng minh** với **thời điểm bằng chứng được ghi nhận**. Một thư được gửi ngày 18/01 nhưng chỉ được tải lên ngày 22/02 không phải là yêu cầu mới ngày 22/02 nếu đã xác minh việc nhận ngày 18/01.

Bản ghi điều chỉnh nên giữ tối thiểu: giá trị cũ, giá trị mới, loại mốc, nguồn chứng cứ mới, lý do thay đổi, người duyệt và các kết quả bị ảnh hưởng. Không thay trực tiếp ngày cũ rồi để mất dấu vết của quyết định trước.

| Tình trạng chứng cứ | Cách ghi nhận | Hành động đúng mức |
|---|---|---|
| Chỉ có lời khai “khoảng cuối tháng” | Khoảng ngày, mức chắc chắn thấp | Yêu cầu chứng cứ tập trung vào ranh giới có ý nghĩa |
| Email gốc và biên nhận phù hợp | Mốc xác minh kèm nguồn | Chạy điều kiện có sử dụng mốc đó |
| Hai bản ghi khác nhau quanh ngày hết hạn | Hai giá trị cạnh tranh, chưa chọn im lặng | Chuyển xác minh; chưa tự cấp hoặc đóng bảo hiểm |
| Bản scan đọc sai năm | Giữ scan, kết quả đọc và bản đối chiếu | Sửa dữ liệu đã được duyệt, đánh giá lại quyết định liên quan |
| Chứng cứ mới không thay đổi mốc | Bổ sung nguồn hỗ trợ | Không tạo yêu cầu mới hoặc trừ hạn mức lại |

### 2.4. Biên thời gian phải có quy ước

“Đến ngày 31/03” chưa đủ nếu hợp đồng xác định giờ kết thúc khác nửa đêm, nhiều nơi nhận ở các múi giờ khác nhau hoặc thời hạn tính theo ngày làm việc. Đặc tả cần nêu căn cứ cho giờ, múi giờ, ngày đầu và ngày cuối, quy tắc nghỉ lễ khi có áp dụng và ý nghĩa của bằng chứng nhận thành công.

Không tự cộng một ngày để “chắc chắn có lợi”, cũng không tự trừ ngày gửi khi quy định dùng ngày nhận. Nếu điều khoản chỉ dùng ngày mà không giải quyết một tình huống giáp ranh cụ thể, đầu ra phải là vấn đề cần xác nhận, không phải một phép làm tròn do phần mềm lựa chọn.

Trong các ví dụ HỒI-TỐ-HỌC, mọi ngày dùng giờ Việt Nam. Khi đề ghi một khoảng gồm cả hai đầu, ngày cuối kết thúc lúc 23:59:59 theo quy ước của đề; quy ước này không được mang sang hợp đồng khác.

## 3. Ngày hồi tố: giới hạn nhìn về quá khứ, không phải ngày mua bảo hiểm

### 3.1. Phải xác định đối tượng được so với ngày hồi tố

Ngày hồi tố là mốc chỉ có ý nghĩa khi đặt cạnh một điều khoản cụ thể. Có tài liệu gắn mốc đó với hành vi, có tài liệu mô tả sự cố hoặc hoàn cảnh theo định nghĩa riêng. Bản đặc tả phải ghi “mốc nào so với mốc nào” thay vì chỉ thêm trường `retroactive_date` rồi để mọi nghiệp vụ tự hiểu.

Ví dụ giả lập: hợp đồng nhận yêu cầu lần đầu trong năm 2026 nhưng cho phép xem xét hành vi từ ngày 01/01/2024. Công việc tháng 09/2025 không bị loại chỉ vì diễn ra trước ngày bắt đầu kỳ 2026. Tuy nhiên, việc qua cổng hồi tố không chứng minh rằng yêu cầu đã xuất hiện đúng cửa sổ hoặc đã được báo đúng hạn.

Ngược lại, yêu cầu phát sinh năm 2026 về hành vi tháng 12/2023 vẫn cần được đối chiếu với giới hạn quá khứ đã thỏa thuận. Không sửa ngày hành vi thành ngày bên thiệt hại phát hiện để vượt qua mốc hồi tố.

### 3.2. Những điều cần xác nhận khi đọc hồi tố

1. Mốc hồi tố được ghi ở bảng kê, phụ lục hay tài liệu nào; có mâu thuẫn giữa các tài liệu không?
2. Mốc áp dụng cho mọi người được bảo hiểm hay chỉ cho một pháp nhân, hoạt động hoặc nhóm quyền lợi?
3. Điều kiện dùng “vào hoặc sau”, “sau” hay một mô tả khác; có bao gồm chính ngày hồi tố không?
4. Ngày phải so sánh là ngày hành vi, ngày bắt đầu chuỗi hành vi, ngày hoàn thành dịch vụ hay ngày sự cố theo định nghĩa?
5. Với một chuỗi kéo dài qua mốc, ai xác định phần nào thuộc phạm vi và có thể tách được hay không?
6. Có điều kiện về sự việc đã biết, yêu cầu trước đó hoặc thông báo hoàn cảnh ở hợp đồng cũ không?
7. Khi đổi phạm vi hoặc thêm đơn vị, lịch sử hồi tố có được kế thừa bằng chứng rõ ràng không?

Các câu hỏi này giúp yêu cầu đúng chứng cứ. Chúng không cho phép người phân tích tự phân định trách nhiệm chuyên môn khi chưa có kết luận cần thiết.

### 3.3. Tái tục liên tục vẫn phải kiểm tra

Hai giấy chứng nhận nối tiếp không tự tạo một dải bảo hiểm giống nhau. Có thể cùng doanh nghiệp bảo hiểm nhưng thay hoạt động, thêm điều kiện, giảm giới hạn hoặc thay ngày hồi tố. Có thể đổi doanh nghiệp bảo hiểm và được chấp thuận duy trì hồi tố; cũng có thể hợp đồng mới chỉ nhận hành vi từ ngày bắt đầu kỳ mới.

Cần lập bản đồ chuyển tiếp theo từng quyền lợi: hợp đồng cũ tiếp nhận được những yêu cầu nào, hợp đồng mới nhận những hành vi và yêu cầu nào, thông báo hoàn cảnh đã gửi đi đâu và giai đoạn mở rộng của kỳ cũ có tồn tại không. Một vùng trống không được che bằng nhãn “khách đã tái tục”.

Nếu cả hai hợp đồng có khả năng liên quan, chưa được cộng hai giới hạn hoặc chọn nơi có hạn mức cao hơn. Phải đối chiếu điều kiện về yêu cầu trước đó, bảo hiểm khác, tính liên quan và cơ chế phối hợp áp dụng. Gửi thông báo giữ quyền đúng nơi, khi được phép và đúng hạn, cũng khác với kết luận hai insurer đều phải trả.

### 3.4. Không sửa hồi tố bằng dữ liệu vận hành

Việc nhân viên nhập một ngày hồi tố cũ hơn không tạo ra bảo hiểm. Mọi thay đổi điều kiện cần căn cứ chấp thuận có hiệu lực; phải tách ngày văn bản được phát hành, ngày có hiệu lực được chấp thuận và ngày ghi nhận trong hệ thống.

Trong ca học tập, một phụ lục tăng giới hạn ở kỳ mới không được dùng lại cho yêu cầu gắn với kỳ cũ. Nếu có sửa đổi thực sự ảnh hưởng đến quá khứ, phải đọc chính nội dung sửa đổi và thẩm quyền chấp thuận, không suy từ việc sửa trường dữ liệu thành công.

## 4. Thông báo và báo cáo mở rộng: đọc đúng quyền đã được cấp

### 4.1. Bốn đồng hồ vận hành khác nhau

| Đồng hồ | Câu hỏi nghiệp vụ | Không được thay bằng |
|---|---|---|
| Nghĩa vụ báo sớm | Từ khi chủ thể theo điều khoản biết việc, phải làm gì và qua kênh nào? | Ngày có đủ hóa đơn |
| Hạn cuối thông báo có ý nghĩa với phạm vi | Thông báo phải được nhận trong cửa sổ nào, có ngoại lệ hoặc cơ chế bổ sung nào? | Thời hạn nộp hồ sơ nói chung |
| Thời hạn nộp hồ sơ | Bộ tài liệu yêu cầu giải quyết phải được nộp khi nào theo căn cứ áp dụng? | Ngày yêu cầu lần đầu hoặc ngày báo sớm |
| Thời gian giải quyết | Sau mốc đủ hồ sơ, quyết định và thanh toán phải đi theo thời hạn nào? | Ngày hết hạn bảo hiểm |

Báo tin đã được nhận không đồng nghĩa hồ sơ đã đủ để trả. Hồ sơ đầy đủ không có nghĩa mọi điều kiện thời gian trước đó đều đã thỏa. Nếu có chậm trễ, phải phân loại chậm ở đồng hồ nào và chuyển xử lý hậu quả theo căn cứ tương ứng; không dùng một trạng thái “quá hạn” cho tất cả.

Cần giữ các lý do khách quan, thời gian không thể thực hiện và chứng cứ về kênh tiếp nhận. Phần đánh giá pháp lý về hậu quả chậm báo không nên bị thay bằng quy tắc kỹ thuật “lớn hơn số ngày thì từ chối”. Trường hợp chưa đủ căn cứ phải dừng đúng bước và nêu phần có thể tiếp tục độc lập.

### 4.2. Ba cơ chế dễ cùng bị gọi là “gia hạn báo cáo”

**Cơ chế A — Báo sau kỳ về yêu cầu đã xuất hiện trong kỳ:** Điều kiện giả lập có thể cho thêm một khoảng để insurer nhận thông báo, nhưng không nhận yêu cầu lần đầu xuất hiện sau ngày hết hạn. Đây là mở cửa sổ báo, không nhất thiết mở cửa sổ phát sinh yêu cầu.

**Cơ chế B — Yêu cầu lần đầu xuất hiện trong giai đoạn mở rộng:** Một phụ lục giả lập có thể cho tiếp nhận yêu cầu lần đầu trong một khoảng sau khi hợp đồng kết thúc, nhưng chỉ liên quan các hành vi thuộc dải quá khứ được nhận. Không vì vậy mà hành vi mới sau ngày kết thúc hợp đồng được bảo hiểm.

**Cơ chế C — Thông báo hoàn cảnh có thể dẫn đến yêu cầu:** Một cơ chế riêng có thể quy định cách gắn yêu cầu tương lai với thông báo hoàn cảnh đã được chấp nhận. Cần kiểm tra nội dung thông báo, thẩm quyền nhận, phạm vi sự việc và điều kiện gắn kết. Báo một câu chung “có thể có khiếu nại” không đương nhiên thỏa cơ chế này.

Một hợp đồng có thể có một, nhiều hoặc không có các cơ chế trên. Không cấp quyền B khi tài liệu chỉ có A. Không gắn yêu cầu tương lai vào C chỉ vì đã có email nói đến một dự án.

### 4.3. Hồ sơ chứng minh quyền mở rộng

Không nên chỉ lưu “ERP: có”. Cần một gói điều kiện đủ kiểm tra:

- Sự kiện nào làm phát sinh quyền lựa chọn: hết hạn, không tái tục, chấm dứt hay trường hợp được chỉ rõ khác?
- Quyền là tự động, cần lựa chọn, cần mua thêm hay chỉ tồn tại khi có chấp thuận riêng?
- Ai được lựa chọn; thông báo lựa chọn phải đến đâu và vào hạn nào?
- Phí, phần phí còn thiếu, thời điểm nhận tiền và điều kiện có hiệu lực được xác nhận ra sao?
- Phụ lục hoặc căn cứ tự động nào định nghĩa chính xác ngày bắt đầu và kết thúc?
- Quyền nhận yêu cầu mới trong giai đoạn đó hay chỉ cho báo yêu cầu đã có trước đó?
- Hành vi, sự cố hoặc công việc phải diễn ra trong dải nào; ngày hồi tố có đổi không?
- Người được bảo hiểm và quyền lợi nào được giữ; trường hợp nào không áp dụng?
- Giới hạn là phần còn lại, có giới hạn riêng hay thay đổi khác đã được ghi rõ?
- Điều kiện về yêu cầu liên quan, hoàn cảnh đã biết và bảo hiểm thay thế được xử lý thế nào?

Thông báo lựa chọn đã gửi nhưng chưa xác minh được insurer nhận hoặc chưa đủ điều kiện phí chỉ chứng minh một bước đã xảy ra. Không đổi toàn bộ hợp đồng sang “được mở rộng” nếu quyền chưa được xác lập theo bộ điều kiện cụ thể.

### 4.4. Hết báo cáo không có nghĩa hồ sơ đang giải quyết biến mất

Phải tách **cửa vào của yêu cầu** với **vòng đời giải quyết yêu cầu đã vào hợp lệ**. Một yêu cầu đã được thông báo hợp lệ có thể tiếp tục cần giám định, thương lượng, bổ sung và thanh toán sau khi cửa báo cáo đóng. Kết luận đó vẫn phụ thuộc quy định nộp hồ sơ, hợp tác và các điều kiện liên quan, không phải miễn mọi thời hạn sau này.

Ở chiều ngược lại, có mã hồ sơ từ trước không tự bảo vệ một yêu cầu mới không liên quan. Mã được mở để lưu phản ánh chưa chắc đã là thông báo đáp ứng định nghĩa. Cần lưu kết quả chấp nhận thông báo, phạm vi đã ghi nhận và các thông tin còn chờ xác minh.

## 5. Phương pháp xác định đường xét và đầu ra

### 5.1. Ma trận quyết định thời gian

Bảng sau dùng các tên điều kiện trừu tượng để phân tích; “có” luôn có nghĩa là đã có căn cứ áp dụng và chứng cứ. Không phải bộ quy tắc mặc định của một sản phẩm thật.

| Dải hành vi phù hợp | Yêu cầu lần đầu | Thông báo insurer | Cơ chế được xác nhận | Đầu ra ở cổng thời gian |
|---|---|---|---|---|
| Có | Trong kỳ | Trong kỳ, đáp ứng điều kiện | Thông thường | Tiếp tục xét phạm vi, không tự trả tiền |
| Có | Trong kỳ | Sau kỳ | Chỉ cơ chế A đã có hiệu lực, thông báo đáp ứng | Xét theo cửa báo bổ sung của kỳ cũ |
| Có | Sau kỳ | Trong giai đoạn mở rộng | B đã có hiệu lực và nhận loại yêu cầu này | Xét theo phụ lục mở rộng, giữ kỳ gốc |
| Có | Sau kỳ | Trong giai đoạn được gọi “gia hạn” | Tài liệu chỉ cho A | Không tự chuyển A thành B; xác định đúng căn cứ |
| Sau điểm kết thúc dải hành vi | Trong giai đoạn mở rộng | Đúng cửa báo | Chỉ B cho hành vi trước hết kỳ | Không đáp ứng dải hành vi của đường B |
| Trước ngày hồi tố | Đúng cửa yêu cầu | Đúng cửa báo | Không có sửa đổi áp dụng | Không đáp ứng điều kiện hồi tố đã xác minh |
| Chưa xác minh | Chưa rõ thư nào là lần đầu | Có bằng chứng một lần gửi | Bất kỳ | Bổ sung có mục tiêu, chưa kết luận có hoặc không |
| Có | Yêu cầu liên quan đến hoàn cảnh trước đó | Có thông báo hoàn cảnh | C được chấp nhận đúng phạm vi | Xét quy tắc gắn kết và tránh mở quỹ lần hai |

Nếu một đường không đạt, vẫn cần xem có đường độc lập thực sự được cấp hay không. Không tự “thử hết các cửa cho đến khi được”, cũng không dừng ở cửa đầu tiên thất bại trong khi hồ sơ có một phụ lục liên quan chưa đọc.

### 5.2. Luồng có điểm dừng và đường đánh giá lại

```mermaid
flowchart TD
    A[Tiếp nhận thông tin và giữ bản gốc] --> B{Đúng chủ thể và quyền lợi cần xét?}
    B -->|Chưa rõ| C[Bổ sung căn cứ tư cách và phạm vi]
    C --> D[Người có thẩm quyền xác minh]
    D --> B
    B -->|Đã rõ| E[Chọn chế độ pháp lý và bộ điều khoản ứng viên]
    E --> F[Tách hành vi thiệt hại yêu cầu và thông báo]
    F --> G{Các mốc quyết định đủ chứng cứ?}
    G -->|Chưa| H[Yêu cầu chứng cứ có mục tiêu]
    H --> F
    G -->|Có| I{Dải hành vi và hồi tố đáp ứng?}
    I -->|Không| J[Ghi điều kiện không đạt và xem đường độc lập]
    I -->|Có| K{Yêu cầu và báo tin đáp ứng cửa thông thường?}
    K -->|Có| P[Ghi nhận đường xét và kỳ gốc]
    K -->|Không| L{Có cơ chế A B hoặc C được cấp?}
    L -->|Chưa rõ| H
    L -->|Không| J
    L -->|Có| M[Kiểm tra lựa chọn phí phụ lục và phạm vi cửa sổ]
    M --> N{Tất cả điều kiện của đường này đáp ứng?}
    N -->|Không| J
    N -->|Chưa đủ căn cứ| H
    N -->|Có| P
    J --> O{Có bằng chứng mới hoặc đường độc lập hợp lệ?}
    O -->|Có| E
    O -->|Không| Q[Phát hành kết luận có lý do theo thẩm quyền]
    P --> R[Kiểm tra liên quan hồ sơ trùng và giới hạn còn lại]
    R --> S{Cơ sở phân bổ đã được duyệt?}
    S -->|Chưa| T[Chờ quyết định phân bổ không tự ưu tiên]
    T --> S
    S -->|Có| U[Định lượng và phê duyệt nghĩa vụ]
    U --> V[Đối soát đã chi cam kết chưa chi và bổ sung]
```

Không có mũi tên từ “chờ” thẳng sang “duyệt” chỉ vì thời gian đã qua. Không có nút nào lấy ngày nhập liệu thay ngày nhận yêu cầu. Khi xuất hiện chứng cứ mới, luồng quay lại cổng bị tác động; không bắt mọi hồ sơ chạy lại từ đầu hoặc xóa quyết định đã có.

### 5.3. Bản ghi quyết định tối thiểu

Một quyết định về thời gian nên nêu rõ: quyền lợi, chủ thể, phiên bản hợp đồng và phụ lục, đường xét được chọn, tập mốc kèm bằng chứng, điều kiện đã qua hoặc chưa qua, người có thẩm quyền, thời điểm duyệt và ảnh hưởng đến giới hạn. Nếu có hai bộ hợp đồng ứng viên, lưu từng kết quả thay vì ghi đè một mã hợp đồng cuối cùng.

**Ví dụ đầu ra đúng mức:** “Đã xác minh yêu cầu lần đầu và thông báo theo cửa mở rộng của P0; tiếp tục đánh giá phạm vi và số tiền. Chưa duyệt trả vì còn chờ kết luận về một khoản chi phí.” Cách diễn đạt này không biến việc đúng cửa thời gian thành xác nhận thanh toán.

**Ví dụ chưa đủ:** “Khách nộp trong 90 ngày: bồi thường.” Nó không cho biết 90 ngày từ đâu, cơ chế có được cấp không, hành vi có nằm trong dải nhận không và số tiền được tính từ căn cứ nào.

## 6. Ví dụ hoàn chỉnh: yêu cầu sau hết hạn, bổ sung sau đóng cửa báo cáo

### 6.1. Đề bài và bộ điều kiện giả lập

Toàn bộ mục 6 là ca **HỒI-TỐ-HỌC**, không áp dụng nguyên vào chế độ tư vấn xây dựng bắt buộc hoặc mẫu MSIG đã dẫn. Các điều kiện học tập được xem là đã được bộ phận có thẩm quyền thẩm định cho bài tập; người học không cần tự bổ sung quyền lợi từ nguồn khác.

Công ty Tư vấn An Bình là bên mua và cũng là pháp nhân được bảo hiểm trong P0. Khách hàng Minh Hải là bên thứ ba bị cho là thiệt hại, không tự động trở thành người thụ hưởng chỉ vì gửi yêu cầu. Ông Dũng phụ trách hồ sơ được ủy quyền báo tin; quyền ký thương lượng, duyệt nghĩa vụ và xác nhận tài khoản nhận tiền được phân riêng.

| Thông số học tập | Điều kiện được cho |
|---|---|
| Kỳ hợp đồng P0 | Từ 01/01/2026 đến hết 31/12/2026 |
| Ngày hồi tố P0 | 01/01/2024; hành vi vào hoặc sau ngày này có thể được xét |
| Dải hành vi của đường mở rộng | Hành vi từ ngày hồi tố đến hết 31/12/2026; không nhận hành vi mới sau đó |
| Đường thông thường | Yêu cầu lần đầu được nhận trong kỳ P0, báo insurer theo điều kiện đã cho |
| Nghĩa vụ báo tin học tập | Báo trong 10 ngày lịch sau ngày nhận yêu cầu; cần kiểm tra riêng bên cạnh cửa sổ cuối |
| Cơ chế A học tập | Yêu cầu lần đầu trong 15 ngày cuối P0 có thể được báo chậm nhất 15/01/2027; không nhận yêu cầu lần đầu sau P0 |
| Cơ chế B học tập | Nếu được lựa chọn hợp lệ, nhận yêu cầu lần đầu từ 01/01 đến hết 31/03/2027; insurer phải nhận thông báo trong cùng khoảng và đáp ứng nghĩa vụ báo tin |
| Điều kiện lựa chọn B | Yêu cầu lựa chọn và phí đủ phải được nhận trước hết 15/01/2027; có phụ lục xác nhận thời gian, phạm vi và kỳ giới hạn |
| Quyền lợi và giới hạn | Giới hạn một yêu cầu hoặc nhóm yêu cầu liên quan: 300 triệu; tổng P0: 500 triệu, gồm khoản bồi thường và chi phí bảo vệ đã được chấp thuận |
| Khấu trừ học tập | 20 triệu một yêu cầu hoặc nhóm liên quan; trừ một lần vào tổng cơ sở được chấp nhận, trước trần một yêu cầu và trần tổng |
| Hiệu lực của B lên tiền | Dùng phần còn lại của tổng 500 triệu P0; không cấp thêm 500 triệu, không hoàn lại phần đã dùng |
| Bổ sung sau thông báo | Chứng từ hợp lệ của cùng yêu cầu được xem xét theo thời hạn thủ tục áp dụng; không trở thành yêu cầu lần đầu mới chỉ vì nộp sau 31/03 |
| Yêu cầu liên quan | Chỉ gộp khi đã có quyết định có căn cứ; khi gộp, dùng một nhóm, một khấu trừ và mốc đầu tiên theo quy tắc học tập |
| Tình trạng nghĩa vụ khác của P0 | 240 triệu đã duyệt, gồm 200 triệu đã chi và 40 triệu cam kết chưa chi; không thuộc yêu cầu Minh Hải |

P0 không được tái tục cùng phạm vi. An Bình có P1 từ 01/01/2027 với doanh nghiệp bảo hiểm khác; đề cho P1 chỉ nhận hành vi từ 01/01/2027, không kế thừa hồi tố P0. Chưa được dùng P1 để thanh toán yêu cầu về hành vi năm 2025. Đề không cho quyền cộng hai giới hạn hoặc chuyển cam kết P0 sang P1.

### 6.2. Dòng thời gian có chứng cứ

| Ngày | Diễn biến học tập | Bằng chứng và ý nghĩa |
|---|---|---|
| 12/09/2025 | An Bình bàn giao công việc bị cho là có thiếu sót | Bản bàn giao xác minh ngày hành vi ứng viên, sau hồi tố P0 |
| 20/11/2026 | Thiệt hại thực tế phát sinh tại Minh Hải | Chứng cứ về sau xác minh; không tự là ngày An Bình biết hoặc nhận yêu cầu |
| 31/12/2026 | P0 kết thúc | Chốt dải hành vi của đường B, không xóa nghĩa vụ hồ sơ đã có |
| 08/01/2027 | Insurer nhận lựa chọn B | Bằng chứng tiếp nhận, trước hạn lựa chọn |
| 10/01/2027 | Phí đủ được nhận và phụ lục B được xác nhận | Phụ lục ghi cửa 01/01–31/03 và dùng tổng P0; đây là điều kiện riêng của đề |
| 18/01/2027 | Minh Hải lần đầu gửi yêu cầu đủ nội dung tới An Bình | Email gốc và xác nhận nhận; chưa có yêu cầu hoặc hoàn cảnh đã biết trước theo dữ kiện đề |
| 24/01/2027 | Insurer nhận thông báo của An Bình | Trong 10 ngày lịch sau yêu cầu và trong B |
| 05/02/2027 | Cơ sở được chấp nhận lần đầu gồm bồi thường 180 và phí bảo vệ 20 | Các điều kiện phạm vi, trách nhiệm và chấp thuận chi phí đã được xác minh cho nhánh tính |
| 20/02/2027 | Insurer đã chi 100 cho yêu cầu này | Đã xác minh đúng người nhận theo chỉ dẫn duyệt; không bằng toàn bộ nghĩa vụ |
| 22/02/2027 | Bổ sung chứng cứ làm tổng cơ sở thành bồi thường 220 và phí 30 | Chỉ là bổ sung cùng yêu cầu, không trừ khấu trừ lần hai |
| 31/03/2027 | Cửa B kết thúc | Đóng cửa vào đã định nghĩa, không tự đóng yêu cầu Minh Hải |
| 15/04/2027 | Thêm 60 chi phí đủ điều kiện trong cùng yêu cầu | Đề xác nhận nộp bổ sung vẫn đúng thời hạn thủ tục áp dụng; không có hành vi hoặc yêu cầu mới |

Ngày 10/01 trên phụ lục không tự được thay cho ngày bắt đầu B. Phải đọc cửa đã được chấp thuận trong phụ lục; bài không cho phép nhân viên tự cấp một phụ lục có hiệu lực lùi để cứu một yêu cầu đã biết. Trong dữ kiện này, lựa chọn và xác nhận hoàn tất trước yêu cầu ngày 18/01.

### 6.3. Giải cổng thời gian trước khi tính tiền

**Hồi tố:** Hành vi 12/09/2025 nằm sau 01/01/2024 và trước hết P0. Nó qua cổng dải hành vi của B theo bộ điều kiện học tập, dù không nằm trong năm lịch 2026.

**Yêu cầu lần đầu:** 18/01/2027 nằm sau P0. Cơ chế A không giải quyết được vì A chỉ cho báo sau về yêu cầu lần đầu trong cuối P0. Cơ chế B mới là đường ứng viên; không lấy ngày thiệt hại 20/11/2026 thay cho ngày yêu cầu để ép vào đường thông thường.

**Quyền B:** Lựa chọn, phí và phụ lục đã được xác minh theo đề. Ngày 24/01 vừa nằm trong cửa B vừa cách 18/01 sáu ngày lịch, đáp ứng nghĩa vụ 10 ngày của ca. Việc qua hai điều kiện này không thay cho kiểm tra trách nhiệm, phạm vi và số tiền ở các bước sau.

**Kỳ giới hạn:** Theo phụ lục, yêu cầu được ghi vào tổng P0. P1 hiện hành không nhận hành vi này theo dữ kiện. Ngày chi tiền tháng 02/2027 cũng không chuyển yêu cầu sang P1.

**Bổ sung:** Tháng 02 và tháng 04 không tạo ngày yêu cầu lần đầu mới. Phải xác minh quan hệ với yêu cầu ngày 18/01, giữ các lần quyết định, điều chỉnh nghĩa vụ lũy kế và kiểm tra thời hạn thủ tục độc lập.

### 6.4. Lần duyệt đầu: nghĩa vụ, tiền chi và cam kết không phải một

Đơn vị toàn bộ phép tính là **triệu đồng**. Các khoản đã duyệt của yêu cầu khác luôn giữ nguyên 240 trong ba lần tính chính dưới đây.

```text
Cơ sở được chấp nhận lần đầu = 180 + 20 = 200
Sau khấu trừ một lần = 200 - 20 = 180
Sau trần một yêu cầu = min(180, 300) = 180
Khả dụng P0 trước Minh Hải = 500 - 240 = 260
Nghĩa vụ duyệt cho Minh Hải = min(180, 260) = 180
Tổng nghĩa vụ P0 = 240 + 180 = 420
Phần chưa phân bổ của P0 = 500 - 420 = 80
```

Sau khi chi 100 cho Minh Hải, cam kết chưa chi của yêu cầu này là 80. Tổng P0 vẫn đã sử dụng theo nghĩa vụ duyệt 420, không giảm xuống 340 chỉ vì một phần chưa chuyển khoản. Không giữ chỗ thêm 180 bên cạnh 100 đã chi và 80 chưa chi, vì ba con số không phải ba khoản độc lập.

Đầu ra lần đầu gồm quyết định chấp nhận cổng thời gian B, kết luận phạm vi có căn cứ, cơ sở 200, khấu trừ 20, nghĩa vụ 180, đã chi 100, chưa chi 80 và tổng P0 còn chưa phân bổ 80. Bộ phận thanh toán chỉ thực hiện đúng phần được duyệt và đúng người nhận.

### 6.5. Bổ sung tháng 02: tính lại lũy kế rồi lấy phần chênh

Ngày 22/02, tổng cơ sở được chấp nhận là 220 + 30 = 250. Đây không phải khoản mới cộng nguyên 250 vào số 200 cũ. Phí 30 là tổng phí chấp thuận mới, tức tăng 10 so với 20 ban đầu.

```text
Cơ sở lũy kế mới = 220 + 30 = 250
Sau khấu trừ một lần = 250 - 20 = 230
Sau trần một yêu cầu = min(230, 300) = 230
Trần khả dụng cho toàn yêu cầu Minh Hải = 500 - 240 = 260
Nghĩa vụ mới = min(230, 260) = 230
Nghĩa vụ tăng thêm = 230 - 180 = 50
Còn phải trả Minh Hải = 230 - 100 đã chi = 130
Tổng nghĩa vụ P0 = 240 + 230 = 470
Chưa phân bổ = 500 - 470 = 30
```

Cam kết chưa chi của Minh Hải được sửa từ 80 thành 130, tức tăng 50. Không cộng thêm 130 vào cam kết cũ 80; cũng không tạo khoản giữ chỗ 230 mới rồi vẫn giữ 100 đã trả. Người học cần phân biệt **nghĩa vụ tăng thêm 50** với **số còn phải trả 130**.

Nếu hóa đơn phí 30 được gửi lại lần nữa bằng file khác, đối sánh bản chất khoản phí và phiên bản chứng từ trước. Một thông báo nhận file mới chỉ tạo dấu vết tiếp nhận, không tự tạo nghĩa vụ 30 hay một mã yêu cầu đầu tiên mới.

### 6.6. Bổ sung tháng 04: đúng hồ sơ cũ vẫn có thể bị giới hạn số tiền

Ngày 15/04 thêm 60 chi phí được chấp nhận trong cùng yêu cầu. Đề cho việc bổ sung thủ tục còn hợp lệ và các khoản trước không bị thu hồi. Cửa B đã đóng không làm khoản bổ sung tự thất bại; ngược lại, đã báo đúng hạn cũng không cho phép vượt tổng P0.

```text
Cơ sở lũy kế = 250 + 60 = 310
Sau khấu trừ một lần = 310 - 20 = 290
Sau trần một yêu cầu = min(290, 300) = 290
Trần còn dành cho toàn yêu cầu = 500 - 240 = 260
Nghĩa vụ mới = min(290, 260) = 260
Tăng thêm so với lần tháng 02 = 260 - 230 = 30
Còn phải trả Minh Hải = 260 - 100 đã chi = 160
Tổng nghĩa vụ P0 = 240 + 260 = 500
Phần chưa phân bổ = 0
```

Khoản bổ sung đủ cơ sở 60 chỉ làm nghĩa vụ tăng 30 do trần tổng. Chênh 30 còn lại phải được giải thích ở lớp giới hạn, không ghi thành lỗi báo muộn. Nếu khoản đó bị từ chối phạm vi thì lý do và phép tính sẽ khác; không dùng một nhãn thay cho hai cơ chế.

Cam kết chưa chi sửa từ 130 lên 160, không phải cộng thêm 60. Nếu sau đó thực trả 50, đã chi của Minh Hải thành 150 và chưa chi thành 110; tổng nghĩa vụ 260 không thay đổi chỉ vì chuyển tiền.

### 6.7. Bốn quyết định thiết kế và những ngoại lệ phải giữ

**Chọn các trường thời gian riêng:** Nhờ tách ngày hành vi 2025, thiệt hại 2026, yêu cầu và thông báo 2027, hồ sơ không bị gắn nhầm vào P1. Nếu có chứng cứ về một yêu cầu trước ngày 18/01, phải đánh giá lại đường xét, không chỉ thay nhãn của dòng thời gian.

**Khóa tổng P0 theo phụ lục B:** Nhờ giữ kỳ giới hạn gốc, mở giai đoạn báo cáo không sinh thêm tổng 500. Nếu phụ lục thật cấp cấu trúc tiền khác, cấu trúc đó cần được mô hình riêng; bài không mặc định mọi ERP đều dùng cùng cơ chế tiền.

**Dùng quyết định lũy kế và chênh lệch:** Nhờ vậy khoản phí thay thế, chứng từ gửi lại và việc trả từng phần không làm tăng nghĩa vụ giả. Nếu một khoản đã duyệt bị giảm, phải điều chỉnh cam kết và xử lý phần đã chi có căn cứ, không nhập một khoản âm tùy ý để cân sổ.

**Tách qua thời gian với được trả:** Nhờ vậy hệ thống giải thích đúng lý do tăng chỉ 30 tháng 04. Nếu phần chi phí mới còn chờ chấp thuận, giữ nó ở trạng thái chờ thay vì xóa kết luận thời gian của yêu cầu gốc.

Các ngoại lệ độc lập dưới đây không cộng thêm vào ba lần tính chính:

- Hành vi mới 05/01/2027, yêu cầu 10/02/2027: không thuộc dải hành vi của B/P0; đánh giá P1 theo căn cứ riêng, không tự chuyển tiền.
- Yêu cầu lần đầu 02/04/2027 về hành vi 2025: không vào cửa B của đề; không được dùng mã hồ sơ phản ánh cũ để đổi ngày.
- Yêu cầu nhận 28/12/2026, insurer nhận 06/01/2027: xem cơ chế A và nghĩa vụ 10 ngày của đề, không bắt buộc phải mua B để thay đường đã đủ.
- Chỉ có yêu cầu mua B, chưa chứng minh phí và phụ lục: chờ xác minh quyền B; không coi một yêu cầu mua là chấp thuận.
- Văn bản mới ngày 01/03/2027 của người đại diện Minh Hải: xác minh cùng yêu cầu hay yêu cầu khác; đổi đại diện không tự tạo quyền hạn mức mới.
- Một bên thứ ba khác cùng sự việc: phải có quyết định về tính liên quan theo điều kiện đề trước khi dùng chung mốc và khấu trừ; cùng dự án chưa đủ để gộp.

## 7. Hồ sơ mâu thuẫn, đồng thời và yêu cầu liên quan

### 7.1. Mốc đúng phải được sửa có kiểm soát

Giả sử bản đọc tự động ghi ngày hành vi 28/12/2023, trong khi biên bản gốc và chữ ký đối chiếu cho thấy 12/09/2025. Trước khi xác minh, hồ sơ có xung đột quanh ngày hồi tố; không nên tự chọn ngày “có lợi” hoặc “bất lợi”.

Sau khi người có thẩm quyền xác nhận lỗi nhận dạng, lưu cả kết quả cũ và mới, căn cứ sửa và tập quyết định chịu ảnh hưởng. Không tạo một sự kiện hành vi mới. Nếu đã có kết luận không qua hồi tố, phải phát hành kết quả đánh giá lại có liên kết, không xóa kết luận cũ để tạo ấn tượng chưa từng có sai lệch.

Ngược lại, nếu chứng cứ xác thực cho thấy hành vi thực sự trước hồi tố, không dùng ngày hợp đồng dịch vụ được thanh toán để thay thế. Phần cần giải quyết là căn cứ phạm vi và các đường độc lập thực sự có, không phải chỉnh một trường cho phép công thức chạy tiếp.

### 7.2. Hai yêu cầu cạnh tranh phần còn lại của một kỳ

Đây là nhánh độc lập, dùng ảnh chụp P0 **sau lần duyệt tháng 02, trước khoản bổ sung tháng 04**. Khi đó tổng nghĩa vụ 470, phần chưa phân bổ 30. X và Y là hai yêu cầu khác đã qua các cổng; đề cho số đề xuất nghĩa vụ sau mọi khấu trừ riêng của chúng là X = 40, Y = 50.

Không được để cả X và Y đồng thời đọc “còn 30” rồi mỗi hồ sơ duyệt 30. Không lấy thứ tự đủ giấy tờ làm căn cứ ưu tiên khi điều kiện không quy định. Phải có một quyết định phân bổ được người có thẩm quyền xác lập; trong nhánh học tập này, quyết định đã chọn X = 10, Y = 20.

| Khoản | Đề xuất | Phân bổ được duyệt | Chưa được đáp ứng trong nhánh |
|---|---:|---:|---:|
| X | 40 | 10 | 30 |
| Y | 50 | 20 | 30 |
| Tổng | 90 | 30 | 60 |

Sau quyết định, tổng P0 là 500. Nếu X chỉ chi 4, phần chưa chi 6 vẫn là nghĩa vụ đã duyệt chứ không tự trở thành khả dụng cho Y. Chỉ khi quyết định nghĩa vụ X được giảm có căn cứ mới có thể giải phóng phần tương ứng, rồi phải xét lại phân bổ theo thẩm quyền.

Nhánh X/Y không được cộng vào ba lần tính Minh Hải đã trình bày. Nếu đưa X/Y vào thực tế, khoản bổ sung tháng 04 phải tính với ảnh chụp tổng mới, không được hứa cùng 30 cho cả nhánh X/Y và Minh Hải.

### 7.3. Gộp liên quan không chỉ để thuận tiện

Một nhóm liên quan có thể ảnh hưởng đến ngày yêu cầu đầu tiên, kỳ áp dụng, khấu trừ và giới hạn. Vì thế, quyết định gộp cần nêu điều kiện liên quan nào đã đáp ứng và các chứng cứ nối yêu cầu; không chỉ gắn chung `project_id`.

Khi gộp sau một lần chi, cần đối soát: nghĩa vụ của từng hồ sơ trước gộp, số đã chi không trùng, khấu trừ theo quy tắc nhóm, trần nhóm và tổng kỳ. Khi tách lại vì chứng cứ mới, giữ lịch sử và tính lại cả hai nhóm có thể bị ảnh hưởng. Đổi quan hệ không tự cho phép truy thu hoặc chuyển số tiền đã trả giữa các bên.

### 7.4. Kiểm soát trùng ở nhiều lớp

Một email chuyển tiếp, hồ sơ môi giới và yêu cầu trên cổng có thể nói cùng một việc. Một hồ sơ duy nhất cũng có thể chứa hai hóa đơn thực sự khác. Cần đối sánh chủ thể, yêu cầu gốc, người yêu cầu, dòng nghĩa vụ, chứng từ, khoảng thời gian và phiên bản thay thế trước khi kết luận.

Dấu hiệu giống nhau tạo cảnh báo, không tự kết luận gian lận. Sau xác minh, bản gửi lại được liên kết với yêu cầu gốc; thông báo nhận vẫn được giữ nhưng không làm đổi ngày đầu hoặc sử dụng giới hạn lần nữa. Nếu chưa rõ phần nào trùng, xác định phần chờ và phần có thể giải quyết tách được.

## 8. Đầu ra đặc tả và tiêu chí chấp nhận

### 8.1. Bộ dữ liệu nghiệp vụ cần có

Không cần mô hình toàn bộ hệ thống để đặc tả bài toán này. Cần đủ thông tin để tái dựng quyết định và giải thích sự thay đổi:

- Hợp đồng, phiên bản quyền lợi, tư cách chủ thể và người có quyền báo tin, ký xác nhận hoặc nhận tiền.
- Điều khoản chọn đường xét; ý nghĩa ngày hồi tố; dải hành vi; cửa yêu cầu; cửa báo tin; các hạn thủ tục riêng.
- Bằng chứng về mốc và mức chắc chắn, kèm thời điểm ghi nhận bằng chứng.
- Căn cứ lựa chọn mở rộng, phí, phụ lục, ngày hiệu lực, quyền lợi và cấu trúc giới hạn áp dụng.
- Yêu cầu đầu tiên, nhóm liên quan, thông báo hoàn cảnh được chấp nhận và lịch sử gộp hoặc tách.
- Quyết định theo lớp: thời gian, phạm vi, trách nhiệm, số tiền, phân bổ, người nhận và thực trả.
- Cơ sở lũy kế, khấu trừ đã dùng, trần, nghĩa vụ duyệt, số đã chi, cam kết chưa chi và khả dụng tổng.
- Danh sách thiếu hoặc xung đột, người xử lý, căn cứ đánh giá lại và các quyết định phải thông báo lại.

Nhãn “hết hạn” của hợp đồng không đủ để xác định hồ sơ có được bổ sung hoặc trả tiếp không. Cũng không nên tạo một hợp đồng giả kéo dài đến ngày trả tiền để tránh kiểm tra. Hợp đồng có thể kết thúc thời hạn nhưng còn yêu cầu đang được xử lý và nghĩa vụ chưa chi.

### 8.2. Mười tám tiêu chí chấp nhận cho HỒI-TỐ-HỌC

| Mã | Dữ kiện hoặc hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | Nhập riêng hành vi, thiệt hại, yêu cầu, thông báo và ngày đủ hồ sơ | Không trường nào bị âm thầm thay bởi ngày tạo mã |
| AC02 | Hành vi 2025, yêu cầu và thông báo trong B, B hợp lệ | Tiếp tục xét qua đường B/P0, không loại chỉ vì khác năm |
| AC03 | Yêu cầu lần đầu sau P0 nhưng chỉ có cơ chế A | Không áp A như quyền nhận yêu cầu mới |
| AC04 | Chưa xác minh phí hoặc phụ lục B | Trả kết quả chờ quyền B và nêu chứng cứ thiếu |
| AC05 | Hành vi mới sau 31/12/2026 nhưng báo trong B | Không qua dải hành vi B; P1 được xét riêng nếu có căn cứ |
| AC06 | Mốc hành vi có xung đột trước và sau hồi tố | Không tự chọn; giữ nguồn và yêu cầu xác minh có mục tiêu |
| AC07 | Sửa mốc bằng quyết định có chứng cứ | Giữ lịch sử, liên kết kết quả đánh giá lại và tác động |
| AC08 | Yêu cầu 18/01, báo 24/01 theo đề | Qua kiểm tra 10 ngày và cửa B, chưa tự duyệt tiền |
| AC09 | Bổ sung tháng 02 tổng cơ sở 250 | Tính nghĩa vụ 230, tăng 50, còn trả 130 khi đã chi 100 |
| AC10 | Gửi lại cùng khoản phí bằng file khác | Liên kết bản gửi, không cộng thêm và không tạo ngày đầu |
| AC11 | Bổ sung cùng yêu cầu ngày 15/04, thủ tục còn hợp lệ | Không từ chối chỉ vì B đóng; xét lũy kế và trần P0 |
| AC12 | Cơ sở tháng 04 thành 310, nghĩa vụ khác P0 là 240 | Nghĩa vụ Minh Hải 260, tăng 30, còn trả 160 |
| AC13 | Tồn tại P1 với hồi tố từ 2027 | Không dùng giới hạn P1 cho hành vi 2025 chỉ vì đang trong P1 |
| AC14 | Thanh toán một phần nghĩa vụ đã duyệt | Đã chi tăng, chưa chi giảm bằng nhau; tổng nghĩa vụ không tăng |
| AC15 | X/Y cạnh tranh 30, chưa có căn cứ phân bổ | Dừng ở chờ phân bổ, không tự duyệt 30 cho mỗi hồ sơ |
| AC16 | Quyết định phân bổ X10/Y20 được duyệt trong nhánh độc lập | Tổng cam kết tăng đúng 30; không cộng vào nhánh chính |
| AC17 | Có đề nghị gộp hai yêu cầu cùng dự án | Yêu cầu căn cứ liên quan, không gộp chỉ theo mã dự án |
| AC18 | Người yêu cầu, bên mua và tài khoản nhận khác nhau | Xác minh thẩm quyền và căn cứ người nhận trước lệnh chi |

Các tiêu chí số tiền phụ thuộc đúng bộ điều kiện của ca. Nếu người có thẩm quyền sửa một giả định, phải cập nhật tiêu chí và phép tính tương ứng, không giữ đáp án cũ rồi thêm ngoại lệ không kiểm soát.

## Lỗi thường gặp và cách sửa

1. **Dùng ngày thiệt hại cho mọi sản phẩm.** Hậu quả là sai hợp đồng ứng viên. Sửa bằng cách đọc trigger của quyền lợi và giữ riêng từng mốc.
2. **Coi hồi tố là ngày bắt đầu hợp đồng.** Hậu quả là bỏ nhầm công việc quá khứ được nhận hoặc nhận quá xa. Sửa bằng nguồn mốc và đối tượng so sánh cụ thể.
3. **Cho rằng có hồi tố là đủ.** Hậu quả là bỏ cửa yêu cầu và báo tin. Sửa bằng kết quả riêng cho từng điều kiện.
4. **Đồng nhất gửi cho môi giới với insurer nhận.** Hậu quả là sai thời điểm. Sửa bằng điều kiện kênh và chứng cứ tiếp nhận, không mặc định vai trò.
5. **Đồng nhất báo sớm với đủ hồ sơ.** Hậu quả là dời mốc hoặc làm trễ thông báo. Sửa bằng hai trạng thái và hai bộ chứng cứ.
6. **Dùng thời hạn nộp hồ sơ thay mọi hạn thông báo.** Hậu quả là bỏ điều kiện cần đọc riêng. Sửa bằng bản đồ đồng hồ và xử lý pháp lý đúng lớp.
7. **Coi yêu cầu mua ERP là ERP đã có hiệu lực.** Hậu quả là cấp quyền chưa được xác lập. Sửa bằng gói lựa chọn, phí, phụ lục và phạm vi.
8. **Cho cơ chế A nhận yêu cầu mới sau kỳ.** Hậu quả là mở rộng quyền không có trong đề. Sửa bằng ghi rõ A mở cửa báo chứ không cửa yêu cầu.
9. **ERP nhận cả hành vi mới.** Hậu quả là nối dài công việc được bảo hiểm trái giả định. Sửa bằng dải hành vi độc lập với cửa báo cáo.
10. **ERP cấp lại hạn mức.** Hậu quả là trả vượt tổng kỳ cũ trong ca. Sửa bằng quan hệ với quỹ gốc và cấu trúc tiền của phụ lục.
11. **Ngày trả tiền quyết định kỳ giới hạn.** Hậu quả là chuyển gánh nặng sang P1. Sửa bằng kỳ đã xác lập theo đường xét và điều khoản.
12. **Hết ERP thì đóng mọi hồ sơ đang xử lý.** Hậu quả là từ chối bổ sung hợp lệ. Sửa bằng tách cửa vào và vòng đời giải quyết, vẫn kiểm tra hạn thủ tục.
13. **Mỗi lần bổ sung trừ lại khấu trừ.** Hậu quả là giảm sai nghĩa vụ. Sửa bằng tính lũy kế của đúng yêu cầu hoặc nhóm.
14. **Cộng tổng hóa đơn mới vào tổng cũ.** Hậu quả là đếm hai lần bản thay thế. Sửa bằng xác định mới, bổ sung hay thay thế trước khi tính.
15. **Đã chi và cam kết chưa chi bị trừ chồng.** Hậu quả là khả dụng sai. Sửa bằng hai tập rời nhau, tổng bằng nghĩa vụ đã duyệt.
16. **Cùng dự án thì tự động liên quan.** Hậu quả là sai mốc đầu, khấu trừ và trần. Sửa bằng quyết định có căn cứ theo điều khoản.
17. **Hai hồ sơ cùng đọc phần còn lại rồi tự duyệt.** Hậu quả là vượt quỹ. Sửa bằng một quyết định phân bổ có thẩm quyền và cập nhật tổng nhất quán.
18. **Người gửi yêu cầu mặc nhiên nhận tiền.** Hậu quả là chi sai chủ thể. Sửa bằng tách bên thiệt hại, người đại diện, người thụ hưởng nếu có và người nhận được duyệt.

## Bài thực hành

Các bài dưới đây độc lập với nhau, chỉ dùng điều kiện được nêu. Không cộng số tiền giữa các bài hoặc mang kết quả phân bổ của một bài sang bài khác.

### Bài 1 — Hai cửa sau hết kỳ

Dùng A và B của HỒI-TỐ-HỌC. Hành vi của cả hai yêu cầu đều 15/08/2025 và chưa có yêu cầu trước đó. Q1 được nhận tại người được bảo hiểm ngày 28/12/2026, insurer nhận báo ngày 06/01/2027. Q2 được nhận lần đầu ngày 18/01/2027, insurer nhận ngày 24/01/2027. B chưa được chứng minh đã cấp. Hãy xác định đường ứng viên và phần cần chờ, không kết luận trả tiền.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

Q1 là ứng viên A: yêu cầu trong 15 ngày cuối P0, báo trước 15/01 và cách ngày nhận chín ngày lịch, nên qua các điều kiện thời gian được cho. Q2 không vào A; phải xác minh B. Chưa có chứng cứ B thì chờ quyền B, không dùng ngày hành vi để ép Q2 thành yêu cầu trong P0. Cả hai vẫn phải xét phạm vi, trách nhiệm và số tiền độc lập.

</details>

### Bài 2 — Báo trong ERP nhưng hành vi ở đâu?

B đã hợp lệ như đề. X có hành vi 28/12/2023, yêu cầu 01/02/2027 và báo 05/02. Y có hành vi 05/01/2027, yêu cầu 10/02 và báo 15/02. Z có hành vi 12/09/2025, yêu cầu 02/04 và báo 04/04. Chỉ xét đường B/P0, hãy nêu cổng nào không đạt và vì sao không thể “chữa” bằng ngày nhập hệ thống.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

X trước hồi tố 01/01/2024. Y sau điểm kết thúc dải hành vi 31/12/2026. Z có hành vi trong dải nhưng yêu cầu lần đầu ngoài cửa B kết thúc 31/03. Việc các mốc báo gần ngày yêu cầu không sửa được cổng khác. Ngày nhập liệu không thay bằng chứng nghiệp vụ; hợp đồng khác nếu có phải được xét theo căn cứ riêng.

</details>

### Bài 3 — Lũy kế và số còn phải trả

Dùng trần, khấu trừ và tổng P0 của ca chính, nghĩa vụ khác giữ 240. Sau lần duyệt đầu, Minh Hải đã nhận 100. Chứng từ mới làm tổng bồi thường được chấp nhận thành 220 và tổng phí bảo vệ thành 30. Một người đề nghị chi thêm 230 vì “đã mở ERP”. Hãy lập bốn con số: nghĩa vụ mới, phần tăng thêm, còn phải trả và khả dụng tổng.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

Cơ sở 250, trừ một lần 20 còn 230; dưới trần 300 và trần dành cho yêu cầu 260 nên nghĩa vụ mới 230. Tăng 50 so với 180. Đã chi 100 nên còn phải trả 130; tổng P0 dùng 470, khả dụng 30. Không có quỹ mới do mở B. Cam kết chưa chi sửa từ 80 lên 130, không cộng thêm 230.

</details>

### Bài 4 — Bổ sung tháng 04 hay yêu cầu lần đầu tháng 04?

Hai bộ tài liệu đều đến 15/04/2027. Bộ M là chứng từ bổ sung cùng yêu cầu Minh Hải đã báo 24/01, được xác minh vẫn đúng hạn thủ tục. Bộ N là yêu cầu lần đầu của một bên thứ ba về hành vi khác năm 2025; trước đó chỉ có mã tiếp nhận tư vấn chung, không có yêu cầu hoặc thông báo hoàn cảnh hợp lệ. Có được cho hai bộ cùng kết quả “ngoài ERP” hay “đã có mã nên được bảo hiểm” không?

<details>
<summary>Hướng tự đối chiếu bài 4</summary>

Không. M tiếp tục đường yêu cầu cũ, xét quan hệ chứng từ, phạm vi và lũy kế trong tổng P0. N là cửa vào mới theo dữ kiện và không vào B vì yêu cầu lần đầu sau 31/03. Mã tư vấn chung không thay thông báo hợp lệ. Hai bộ cùng ngày nhận tài liệu nhưng có bản chất nghiệp vụ khác, vì vậy không thể dùng một trạng thái duy nhất.

</details>

### Bài 5 — Phân bổ đồng thời và tiền chưa chi

Một ảnh chụp độc lập của P0 đã duyệt 470, trong đó có cả đã chi và cam kết chưa chi. Hai yêu cầu X/Y đề xuất nghĩa vụ 40/50; chưa có căn cứ ưu tiên. Sau đó người có thẩm quyền duyệt X10/Y20. X mới được trả 4. Hãy chỉ ra điểm dừng trước quyết định và tính tổng đã sử dụng, phần chưa chi của X, phần còn khả dụng ngay sau trả 4.

<details>
<summary>Hướng tự đối chiếu bài 5</summary>

Trước quyết định phải chờ phân bổ, không cho mỗi hồ sơ duyệt 30 hoặc ưu tiên hồ sơ nhập trước. Sau duyệt, tổng dùng 500, X còn chưa chi 6 và khả dụng vẫn 0. Trả 4 chỉ chuyển trạng thái từ nghĩa vụ chưa chi sang đã chi. Muốn giải phóng 6 cần quyết định giảm nghĩa vụ có căn cứ, không chỉ một lần chưa chuyển tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngày hồi tố không đủ để kết luận một yêu cầu thuộc P0?
2. Một yêu cầu trong cuối kỳ, báo sau kỳ và một yêu cầu lần đầu sau kỳ khác nhau ở điều kiện nào?
3. Khi nói “ERP 90 ngày”, còn thiếu những thông tin gì để xác định quyền thực sự?
4. Vì sao phải tách ngày người được bảo hiểm nhận yêu cầu với ngày insurer nhận thông báo?
5. Hóa đơn bổ sung sau ERP có tự trở thành yêu cầu quá hạn không?
6. Tái tục hoặc đổi insurer có tự giữ ngày hồi tố và quỹ cũ không?
7. Trong ca chính, vì sao cơ sở bổ sung 60 tháng 04 chỉ làm nghĩa vụ tăng 30?
8. Khi sửa ngày hành vi bằng chứng cứ mới, cần giữ những gì để kiểm tra được quyết định?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Hồi tố chỉ kiểm tra một chiều của dải quá khứ. Còn cửa yêu cầu, cửa thông báo, quyền mở rộng, phạm vi và các điều kiện khác.
2. Trường hợp đầu có thể chỉ cần cơ chế cho báo sau về yêu cầu đã có; trường hợp sau cần quyền nhận yêu cầu lần đầu sau kỳ hoặc đường khác được cấp rõ ràng.
3. Thiếu căn cứ được cấp, lựa chọn/phí/phụ lục nếu có, ngày bắt đầu/kết thúc, loại yêu cầu nhận, dải hành vi, quyền lợi và quan hệ với giới hạn.
4. Hai hành động có chủ thể, nơi nhận, bằng chứng và vai trò điều kiện khác nhau. Một ngày không thể đại diện cho cả hai khi chưa xác minh.
5. Không tự động. Phải phân biệt bổ sung cùng yêu cầu đã thông báo hợp lệ với yêu cầu mới, đồng thời kiểm tra thời hạn thủ tục còn áp dụng.
6. Không. Cần đối chiếu từng phiên bản, quyền lợi và chấp thuận chuyển tiếp; thanh toán ở kỳ mới cũng không tự chuyển quỹ.
7. Sau khấu trừ, nghĩa vụ trước trần tổng là 290 nhưng P0 chỉ dành được 260 cho toàn yêu cầu; so với 230 đã duyệt chỉ tăng 30.
8. Mốc cũ/mới, chứng cứ, lý do, người duyệt, thời điểm ghi nhận, quyết định cũ và kết quả đánh giá lại cùng ảnh hưởng đến kỳ và số tiền.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định đúng loại trách nhiệm và chế độ pháp lý cần đối chiếu.
- [ ] Đã chọn bộ hợp đồng, giấy chứng nhận và phụ lục có căn cứ.
- [ ] Đã phân biệt bên mua, người được bảo hiểm, bên thứ ba và người nhận tiền.
- [ ] Đã xác minh quyền báo tin, đại diện và thẩm quyền phê duyệt.
- [ ] Đã tách ngày hành vi khỏi ngày thiệt hại và ngày phát hiện.
- [ ] Đã xác minh yêu cầu lần đầu theo đúng định nghĩa, không chỉ theo mã hồ sơ.
- [ ] Đã tách ngày nhận yêu cầu khỏi ngày insurer nhận báo.
- [ ] Đã giữ bằng chứng kênh nhận, giờ và quy ước biên khi cần.
- [ ] Đã ghi đúng đối tượng được so với ngày hồi tố.
- [ ] Đã kiểm tra cả đầu dải và cuối dải hành vi.
- [ ] Đã tách nghĩa vụ báo sớm khỏi hạn cuối cửa thông báo.
- [ ] Đã tách thời hạn nộp hồ sơ khỏi thời gian giải quyết sau đủ hồ sơ.
- [ ] Đã phân biệt cơ chế A, B, C và quyền thực sự được cấp.
- [ ] Đã xác minh lựa chọn, phí, phụ lục và hiệu lực của mở rộng.
- [ ] Đã ghi rõ mở rộng có nhận yêu cầu mới hay chỉ báo yêu cầu đã có.
- [ ] Đã kiểm tra cơ chế mở rộng có đổi cấu trúc tiền hay không.
- [ ] Đã đối chiếu tái tục, đổi insurer và điều kiện chuyển tiếp.
- [ ] Đã giữ yêu cầu cũ với đúng phiên bản và kỳ giới hạn đã xác lập.
- [ ] Đã phân loại chứng từ mới là bổ sung, thay thế hay gửi trùng.
- [ ] Đã có căn cứ khi gộp hoặc tách các yêu cầu liên quan.
- [ ] Đã tính lũy kế trước khi xác định phần nghĩa vụ tăng thêm.
- [ ] Đã trừ khấu trừ đúng số lần và đúng đơn vị của điều kiện đang dùng.
- [ ] Đã đối soát đã chi và cam kết chưa chi thành các phần rời nhau.
- [ ] Đã kiểm soát tổng dùng chung và có căn cứ phân bổ đồng thời.
- [ ] Đã lưu mốc mâu thuẫn, chứng cứ sửa và quyết định đánh giá lại.
- [ ] Đã tách kết luận qua thời gian khỏi phê duyệt tiền và lệnh thanh toán.

## Tổng kết

Ngày hồi tố trả lời một câu hỏi về dải quá khứ; thời hạn thông báo trả lời một câu hỏi về hành động báo tin; giai đoạn báo cáo mở rộng trả lời một tập quyền có điều kiện sau kỳ gốc. Không có khái niệm nào thay thế toàn bộ bản đồ thời gian của một hợp đồng trách nhiệm.

Người phân tích nghiệp vụ cần giữ đúng bản chất từng mốc, đúng đường xét, đúng phiên bản và đúng kỳ giới hạn. Với hồ sơ bổ sung, hãy tính lại nghĩa vụ lũy kế rồi đối soát phần đã chi, cam kết chưa chi và phần khả dụng. Với dữ kiện thiếu hoặc mâu thuẫn, dừng ở câu hỏi cần xác minh thay vì tự biến một khoảng thời gian thành bảo hiểm hoặc từ chối.

## Tài liệu tham khảo

1. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH, nguồn Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=28). Tra Điều 30 về hồ sơ và Điều 58 về trách nhiệm; đối chiếu đúng loại thời hạn, không thay điều kiện sản phẩm bằng một con số chung.
2. [Bản hợp nhất 64/2026/VBHN-NĐ-BTC, nguồn Chính phủ, Điều 46](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/64-vbhn-btc.signed.pdf#page=37). Tra khoản 1(b) và 3(a), trang PDF 36–37; ví dụ thuộc chế độ nghề nghiệp tư vấn xây dựng, không khái quát sang mọi bảo hiểm trách nhiệm.
3. [MSIG Việt Nam — Cyber Insurance Policy, mẫu chính thức được liên kết từ trang sản phẩm](https://www.msig.com.vn/sites/default/files/downloads/CYBER_INSURANCE_0.pdf#page=19). Tra IV.3 và V.10–12 để nhận diện sự khác nhau giữa báo tin, quyền mở rộng và giới hạn; đây là mẫu minh họa của nghiệp vụ mạng, không phải điều kiện HỒI-TỐ-HỌC.

Các nguồn được đối chiếu ngày 17/12/2026. Khi áp dụng cho hồ sơ thật, cần kiểm tra văn bản có hiệu lực, bản điều khoản giao kết và mọi phụ lục liên quan; toàn bộ ca, con số và cách phân bổ trong bài chỉ phục vụ học tập.
