# Quyền lợi miễn đóng phí khi xảy ra sự kiện được bảo hiểm

> **Trọng tâm:** Miễn đóng phí là một quyền lợi bảo hiểm có điều kiện, phải được chuyển thành kết quả xử lý cho đúng người, đúng cấu phần phí và đúng kỳ đến hạn. Chấp thuận một hồ sơ miễn đóng phí không đồng nghĩa mọi khoản thu đều bằng không, khách hàng đã được hoàn tiền, tài khoản ngừng khấu trừ hoặc các hạn mức bảo vệ được khởi tạo lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt người được bảo hiểm của quyền lợi miễn đóng phí với bên mua, người được bảo hiểm chính và người thụ hưởng của quyền lợi khác.
2. Chuyển điều khoản thành ma trận xác định sự kiện kích hoạt, điều kiện, cấu phần được miễn và thời hạn áp dụng.
3. Tách ngày xảy ra sự kiện, ngày đáp ứng điều kiện, ngày chấp thuận và kỳ phí bắt đầu được miễn.
4. Lập bảng nghĩa vụ phí trước và sau miễn, xử lý tiền đã thu mà không ghi nhận trùng hoặc tự tạo khoản hoàn đã thanh toán.
5. Đặc tả hồ sơ bổ sung, yêu cầu trùng, thay đổi phí và nhiều quyền lợi cùng đề nghị miễn một kỳ phí.
6. Phối hợp miễn đóng phí với quản lý hiệu lực, khấu trừ tài khoản và giải quyết quyền lợi theo phiên bản hợp đồng tại ngày sự kiện.
7. Thiết kế tiêu chí nghiệm thu, đối soát và bàn giao để từng kỳ phí được xử lý có căn cứ và có thể truy vết.

## 1. Phạm vi: không bắt đầu bằng việc tắt thông báo thu phí

Một khách hàng gửi thông báo: “Tôi đã mắc bệnh thuộc bảo hiểm, từ giờ không cần đóng phí nữa đúng không?”. Nếu BA chỉ bổ sung trạng thái `miễn phí = có` rồi chặn mọi thông báo thu, hệ thống có thể bỏ sót phí không thuộc quyền lợi, miễn cả phần tăng sau sự kiện hoặc vẫn trừ giá trị tài khoản trong khi màn hình nói không còn nghĩa vụ.

Bài học tập trung vào vòng đời thực hiện quyền lợi: từ bằng chứng sự kiện và điều khoản áp dụng đến quyết định, lịch kỳ phí, tiền đã nhận và kết quả đối soát. Không hướng dẫn chẩn đoán bệnh, không thay kết luận giám định y khoa và không thiết kế biểu phí. Các phép tính, ngày tháng và quy tắc vận hành trong ca học tập đều được ghi rõ là **giả lập**, không phải quyền lợi của sản phẩm đang bán.

### 1.1. Căn cứ và giới hạn của việc khái quát

Điều 17–19 Luật Kinh doanh bảo hiểm yêu cầu hợp đồng thể hiện các chủ thể, phạm vi, điều khoản, phí, thời điểm hiệu lực và bằng chứng hợp đồng; loại trừ phải được quy định và giải thích. Điều 37 điều chỉnh việc đóng phí nhân thọ, không tự tạo một quyền miễn phí cho mọi trường hợp ốm đau. Với điều kiện tại khoản 2, gia hạn áp dụng cho kỳ tiếp theo của hợp đồng đã đóng một hoặc một số kỳ; không biến thành quyền miễn phí hoặc tạm dừng vô hạn. Xem [bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 17–19 và 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

Hai ví dụ chính thức cho thấy vì sao không nên xây một quy tắc chung từ tên gọi:

- **Sun Life Sống Chắc 2025:** Điều 1–2 gắn quyền lợi với chẩn đoán/phẫu thuật thuộc danh sách khi sản phẩm còn hiệu lực và điều kiện sống ít nhất 14 ngày sau chẩn đoán/phẫu thuật. Điều 2 loại trừ sự kiện trong 90 ngày từ mốc bắt đầu hoặc khôi phục gần nhất, lấy mốc muộn hơn, cùng các loại trừ khác. Công ty đóng thay từ kỳ đến hạn sau chẩn đoán, không gồm phí đóng thêm; cơ chế này khác miễn nghĩa vụ thuần túy trong ca HD-808. Khi được chấp thuận, sản phẩm này và các quyền lợi hỗ trợ/miễn phí khác được nêu trong cùng hợp đồng chấm dứt theo điều khoản. Xem [quy tắc Sống Chắc 2025, Điều 1–2](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-ciw25-song-chac.pdf#page=3).
- **Prudential Bảo hiểm Miễn đóng phí:** trang chính thức mô tả tử vong hoặc thương tật toàn bộ vĩnh viễn của người được bảo hiểm của sản phẩm này; không gồm phí tích lũy thêm. FAQ giới hạn bổ trợ được miễn vào loại có thời hạn nộp phí ít nhất 5 năm khi tham gia quyền miễn và có người được bảo hiểm khác người của quyền miễn; áp dụng từ kỳ phí kế sau sự kiện đủ điều kiện. Không suy ra mọi bổ trợ cùng hợp đồng đều được miễn. Trang cũng chỉ rõ cần đối chiếu quy tắc chi tiết. Xem [quyền lợi và câu hỏi thường gặp của Prudential](https://www.prudential.com.vn/vi/san-pham-bao-hiem/san-pham-ban-cung/san-pham-bao-hiem-mien-dong-phi/).

Đây là ví dụ để nhận diện biến nghiệp vụ cần quản lý, không phải hai lựa chọn có thể lắp ghép. Bảng dữ liệu phải ghi đúng mã sản phẩm, thế hệ điều khoản và thỏa thuận riêng của hợp đồng thực tế. Không lấy điều kiện bệnh hiểm nghèo của ví dụ thứ nhất để xét sự kiện tử vong của ví dụ thứ hai.

### 1.2. Bốn cơ chế có tên gần nhau nhưng khác bản chất

| Cơ chế | Bản chất cần xác minh | Sai lệch nếu đánh đồng |
|---|---|---|
| Miễn nghĩa vụ đóng một số phí | Một phần nghĩa vụ của bên mua được xử lý bằng quyền lợi theo thỏa thuận | Vẫn nhắc nợ phần đã được miễn hoặc miễn cả phần ngoài phạm vi |
| Doanh nghiệp đóng thay/ghi nhận khoản hỗ trợ định kỳ | Quyền lợi tạo khoản đóng hoặc ghi có theo cơ chế sản phẩm | Cho rằng tài khoản tự tăng bằng toàn bộ phí đã từng đóng |
| Tạm hoãn hoặc linh hoạt đóng phí | Khách có thể chưa nộp trong một điều kiện, nhưng chi phí/quyền lợi vẫn theo hợp đồng | Đặt nhầm kỳ không nộp thành quyền lợi bảo hiểm đã duyệt |
| Dùng giá trị hợp đồng hoặc tạm ứng để thanh toán | Có sử dụng tài sản hợp đồng hoặc phát sinh nghĩa vụ khác | Ghi thành doanh nghiệp miễn phí, che giảm số dư hoặc tăng nợ |

Trong bài này, mô hình chính là miễn nghĩa vụ theo từng cấu phần và kỳ phí, không tự tạo tiền nộp thêm vào tài khoản. Nếu sản phẩm thực tế thực hiện bằng đóng thay hoặc ghi có, BA phải mô tả thêm dòng quyền lợi đó, cách phân bổ và cách đối soát; không thay nhãn của một bút toán rồi coi là cùng cơ chế.

## 2. Xác định đúng người làm phát sinh quyền miễn

Một hợp đồng có thể liên quan nhiều người. “Bố bị bệnh” chỉ là thông tin đầu vào, chưa xác định được quyền lợi nào được kích hoạt. Bố có thể là bên mua, người nộp tiền thay, người được bảo hiểm của bổ trợ miễn đóng phí hoặc chỉ là người liên hệ. Chỉ trường hợp khớp đối tượng được bảo hiểm của quyền lợi đang xét mới đi tiếp vào cổng điều kiện của quyền lợi đó.

| Vai trò | Câu hỏi phải trả lời | Đầu ra cần lưu |
|---|---|---|
| Bên mua bảo hiểm | Ai có quyền và nghĩa vụ theo hợp đồng, ai được đề nghị xử lý phí? | Mã chủ thể và giai đoạn giữ vai trò |
| Người được bảo hiểm chính | Quyền lợi chính bảo vệ ai? Có trùng người của bổ trợ miễn phí không? | Mã người, quan hệ với từng quyền lợi |
| Người được bảo hiểm của quyền lợi miễn phí | Sự kiện trên người nào làm phát sinh yêu cầu miễn? | Mã người gắn đúng quan hệ bổ trợ và điều khoản |
| Người nộp tiền | Ai chuyển khoản? Người đó có quyền nhận hoàn hoặc đổi chỉ dẫn không? | Nguồn tiền và căn cứ thẩm quyền riêng |
| Người thụ hưởng | Được nhận quyền lợi nào, trong hoàn cảnh nào? | Chỉ định theo phạm vi và phiên bản |
| Đại diện hoặc người yêu cầu | Có quyền nộp hồ sơ, nhận thông tin y tế hay nhận tiền thay không? | Loại thẩm quyền, bằng chứng và giới hạn |

**Không sao chép người thụ hưởng tử vong thành người nhận hoàn phí.** Quyền nhận tiền thu dư có thể theo bên mua, người nộp hoặc ủy quyền hợp lệ tùy căn cứ; phải xác minh riêng. Cũng không mặc định người nộp hồ sơ y tế được xem toàn bộ số dư hợp đồng của các thành viên khác.

Trong ca chính bên dưới, ông Nam là bên mua và người được bảo hiểm của bổ trợ miễn phí; con gái An là người được bảo hiểm chính và người được bảo hiểm sức khỏe. Bà Thảo được chỉ định nhận quyền lợi tử vong của An nhưng không vì vậy có quyền tự thay phương thức nhận tiền hoàn của ông Nam. Việc ông Nam mắc bệnh không đồng nghĩa hợp đồng của An phát sinh quyền lợi tử vong, cũng không làm thay người được bảo hiểm sức khỏe.

Nếu sau sự kiện có chuyển giao bên mua, không nối quyền miễn sang người mới chỉ bằng một lệnh đổi tên. Cần đọc quyền lợi gắn với ai, sự kiện và phạm vi đã được chấp thuận có còn được thực hiện không, có điều kiện chấm dứt nào không. Giữ cả lịch sử trước chuyển giao và kết luận sau chuyển giao thay vì sửa người gây sự kiện trong hồ sơ cũ.

## 3. Ma trận điều kiện: từ sự kiện tới phạm vi được miễn

Quyền lợi chỉ được cụ thể hóa khi BA trả lời được cả hai câu: **sự kiện có đủ điều kiện không** và **nếu đủ thì miễn những khoản nào, trong bao lâu**. Một kết luận y khoa phù hợp không tự giải quyết câu thứ hai.

### 3.1. Bộ cổng đánh giá

| Cổng | Nội dung kiểm tra | Nếu chưa có bằng chứng |
|---|---|---|
| Quan hệ bảo hiểm | Đúng hợp đồng, quyền lợi, người được bảo hiểm và phạm vi được cấp | Xác minh quan hệ, không ghép bằng tên gần giống |
| Phiên bản tại sự kiện | Điều khoản và sửa đổi có hiệu lực tại mốc sự kiện được định nghĩa | Tái dựng lịch sử, không dùng tệp mới nhất |
| Hiệu lực quyền lợi | Đã bắt đầu chưa; có mất hiệu lực, khôi phục hoặc chấm dứt liên quan không? | Chuyển kiểm tra hiệu lực có căn cứ |
| Sự kiện kích hoạt | Đúng loại sự kiện, định nghĩa và tiêu chí hợp đồng | Bổ sung chứng từ đúng câu hỏi; không để nhân viên thu phí tự kết luận |
| Điều kiện thời gian | Thời gian chờ, điều kiện sống, duy trì tình trạng hoặc mốc tuổi nếu có | Lưu mốc chờ đánh giá, chưa ghi thành quyền đã được miễn |
| Loại trừ và thỏa thuận riêng | Có loại trừ cụ thể, tăng phí hoặc hạn chế đã giao kết không? | Đọc đúng phụ lục, lưu căn cứ áp dụng |
| Phạm vi phí | Hợp đồng/quyền lợi nào, cấu phần nào, mức cơ sở nào được bảo vệ | Lập danh sách dòng phí đủ/không đủ điều kiện |
| Thời hạn thực hiện | Kỳ đầu, kỳ cuối, sự kiện dừng, giới hạn và quy tắc phối hợp | Không tạo lịch miễn vô hạn |

Thứ tự trên giúp tổ chức phân tích, không thay trình tự chuyên môn bắt buộc của doanh nghiệp. Quyết định phải có người có thẩm quyền, lý do và chứng từ hỗ trợ. “Có giấy nhập viện” không phải bằng chứng tự động đáp ứng một định nghĩa bệnh hiểm nghèo; “không còn đi làm” cũng không tự chứng minh thương tật toàn bộ vĩnh viễn theo hợp đồng.

### 3.2. Phân biệt thiếu hồ sơ với không thuộc phạm vi

Thiếu bằng chứng để xác định ngày chẩn đoán là một vấn đề khác với ngày đã xác định nhưng nằm ngoài thời hạn bảo hiểm. Trường hợp thứ nhất cần bổ sung có mục tiêu. Trường hợp thứ hai cần quyết định và giải thích căn cứ; không luân chuyển vô hạn dưới nhãn “thiếu hồ sơ” để tránh kết luận.

Mỗi yêu cầu bổ sung nên nêu: tài liệu cần có, câu hỏi nghiệp vụ được làm rõ, chủ thể cung cấp, phạm vi cần thiết, người tiếp nhận và ngày xem lại. Giữ mã hồ sơ gốc. Bản bổ sung không tạo một sự kiện bảo hiểm mới, không làm lại thời gian chờ theo ngày tải tệp và không tự mở thêm một quyền miễn cho cùng kỳ.

### 3.3. Những giới hạn phải được ghi bằng dữ liệu

Một mô tả “miễn toàn bộ phí” vẫn thiếu nếu không biết “toàn bộ” nằm trong tập nào. Cần chỉ rõ ít nhất:

- Phí định kỳ hay cả phí đóng thêm; phí của sản phẩm chính hay một nhóm bổ trợ đủ điều kiện.
- Mức phí theo lịch tại thời điểm nào; phần tăng quyền lợi hoặc thêm người sau sự kiện có được bao gồm không.
- Phí tăng do tuổi, đổi định kỳ hoặc thay biểu phí hợp lệ được xử lý ra sao.
- Giới hạn tiền theo kỳ hoặc năm nếu có; quy tắc chuyển đổi khi đổi tần suất đóng.
- Kỳ đã trả trước, kỳ còn nợ trước sự kiện và phí đến hạn đúng ngày sự kiện được xử lý thế nào.
- Quyền lợi miễn phí khác đang tồn tại có tiếp tục, phối hợp hay chấm dứt theo điều khoản.

Không điền một giá trị mặc định khi điều khoản chưa rõ. Đánh dấu câu hỏi cần chốt và người chịu trách nhiệm, đồng thời tiếp tục các phần độc lập không bị ảnh hưởng. Một mức miễn “tối đa” chỉ là trần; không mặc nhiên trở thành số tiền doanh nghiệp phải ghi nhận cho mọi kỳ.

## 4. Thời gian: ngày duyệt không thay thế ngày bắt đầu được miễn

| Mốc | Ý nghĩa | Không được dùng thay cho |
|---|---|---|
| Ngày bắt đầu/khôi phục quyền lợi | Xác định quan hệ bảo hiểm và các điều kiện thời gian | Ngày nộp yêu cầu miễn |
| Ngày sự kiện theo định nghĩa | Chẩn đoán, xác lập tình trạng, tử vong hoặc mốc khác theo hợp đồng | Ngày nhân viên nhận bản scan |
| Ngày đáp ứng điều kiện bổ sung | Ví dụ hoàn tất thời gian điều kiện hoặc có đủ căn cứ đánh giá | Một ngày được suy đoán từ ngày duyệt |
| Ngày nhận thông báo/hồ sơ | Theo dõi tiếp nhận, nghĩa vụ cung cấp chứng từ | Ngày sự kiện bảo hiểm |
| Ngày nhận đủ hồ sơ hợp lệ | Theo dõi xử lý và bàn giao | Kỳ phí đầu tiên được miễn |
| Ngày chấp thuận | Thời điểm quyết định được ban hành có thẩm quyền | Mốc áp dụng mà điều khoản đã xác định khác |
| Kỳ phí bắt đầu/kết thúc miễn | Xác định các nghĩa vụ cụ thể được tác động | Toàn bộ thời hạn bảo vệ của hợp đồng chính |
| Ngày thực hiện và đối soát | Bằng chứng lịch miễn, điều chỉnh và tiền đã được xử lý | Ngày phát sinh quyền lợi |

BA nên diễn đạt quy tắc bằng một phép thử biên: “Nếu sự kiện xảy ra ngay trước, đúng hoặc ngay sau ngày đến hạn thì kỳ nào thuộc phạm vi?”. Nếu câu chữ hợp đồng nói kỳ sau sự kiện, không tự đổi thành kỳ chứa sự kiện hoặc phân bổ theo số ngày còn lại. Nếu quyền lợi áp dụng hồi về một mốc theo thỏa thuận, phải lưu được việc doanh nghiệp chỉ biết và phê duyệt ở ngày muộn hơn.

Trục **áp dụng nghiệp vụ** và trục **biết thông tin** cần giữ riêng. Quyết định nhận ngày 20/10 có thể xác nhận miễn kỳ 01/10 theo điều khoản, nhưng báo cáo ngày 05/10 trước khi có kết luận không được sửa thành đã biết miễn từ trước. Một lượt tính lại phải cho thấy căn cứ mới và chênh lệch so với kết quả đã thông báo.

Thời hạn quyền miễn cũng không nhất thiết trùng thời hạn đóng phí chính. Hợp đồng chính có thể tiếp tục sau khi quyền miễn kết thúc. Khi đó cần thông báo trước về phần nghĩa vụ sẽ trở lại, không để một kỳ tự phát sinh nợ do hệ thống ngầm hết lịch. Trái lại, nếu hợp đồng hoặc cấu phần đã chấm dứt hợp lệ, không tạo khoản miễn cho một nghĩa vụ không còn tồn tại.

## 5. Mô hình thông tin: quyền miễn, nghĩa vụ, tiền và bằng chứng

Một hồ sơ đủ điều kiện chưa phải một lịch miễn hoàn chỉnh; một lịch miễn hoàn chỉnh cũng chưa phải tiền thu dư đã hoàn. Tối thiểu nên giữ năm nhóm bản ghi có quan hệ truy vết.

| Nhóm | Trường hoặc quan hệ nghiệp vụ quan trọng | Bất biến cần bảo vệ |
|---|---|---|
| Hồ sơ sự kiện | Người được bảo hiểm, loại/mốc sự kiện, hợp đồng, chứng từ, hồ sơ bổ sung | Một sự kiện được nhận diện không tạo nhiều quyền miễn độc lập vì gửi qua nhiều kênh |
| Quyết định miễn | Phiên bản điều khoản, phạm vi, mức cơ sở, kỳ đầu/cuối, điều kiện dừng, người duyệt | Quyết định thay thế phải nối quyết định trước, không xóa dấu vết |
| Nghĩa vụ theo kỳ | Mã kỳ, cấu phần, phiên bản phí, số trước/sau điều chỉnh, phần được miễn | Miễn không vượt phần nghĩa vụ thuộc phạm vi và còn được phép xử lý |
| Thực hiện quyền lợi | Mã quyết định, dòng nghĩa vụ, số đã thực hiện, thời điểm, bút toán điều chỉnh | Cùng quyền miễn không được ghi hai lần vào cùng dòng phí |
| Tiền đã nhận/hoàn | Giao dịch gốc, phân bổ, giải phóng, giữ chỗ, lệnh hoàn, kết quả đối soát | Hoàn chỉ từ nguồn tiền có thật và không dùng cho mục đích khác |

Ví dụ một dòng quyết định trong ca giả lập:

```text
Quyết định: MD-808/01
Hồ sơ gốc: YC-808
Hợp đồng: HD-808
Người được bảo hiểm của quyền miễn: P-NAM
Điều khoản quyền miễn tại sự kiện: WP-R3
Sự kiện theo hồ sơ được duyệt: 18/08/2026
Kỳ đầu được miễn: 01/10/2026
Kỳ cuối theo lịch hiện có: 01/07/2029
Phạm vi cơ sở: MAIN-AN tối đa 4.000.000/kỳ quý;
                ACC-AN tối đa 300.000/kỳ quý
Không thuộc phạm vi: HEALTH-AN, phí đóng thêm, phần tăng sau sự kiện
Quy tắc dừng/phối hợp: theo WP-R3 và quyết định MD-808/01
Ngày chấp thuận: 20/10/2026
Ngày ghi nhận thực hiện kỳ đầu: lưu theo kết quả xử lý thực tế
```

Không nên chỉ lưu “mức miễn một năm” mà mất cấu phần. Nếu bổ trợ tai nạn chấm dứt hợp lệ, hệ thống phải ngừng thực hiện trên dòng tai nạn đó mà không tự chuyển 300.000 sang phí sức khỏe. Nếu sản phẩm cho phép chuyển trong giới hạn, cần có quy tắc rõ và căn cứ phê duyệt riêng.

Một khóa nghiệp vụ thực hiện có thể kết hợp mã quyết định, mã nghĩa vụ và loại hành động; khi quyết định thay đổi, dùng liên kết điều chỉnh để nhận diện phần chênh lệch. Đây là yêu cầu chống trùng về nghiệp vụ, không bắt buộc một thiết kế cơ sở dữ liệu cụ thể. Cần kiểm tra cả mã thao tác lặp và hai hồ sơ khác mã nhưng thực chất cùng sự kiện/quyền lợi.

## 6. Tính quyền miễn và nghĩa vụ còn lại theo từng kỳ

Trong mô hình miễn nghĩa vụ của bài, với một kỳ `k`, trước hết xác định:

- `Gk`: tổng nghĩa vụ sau các điều chỉnh phí hợp lệ, chưa trừ quyền miễn.
- `Wk`: phần nghĩa vụ của kỳ đủ điều kiện được xử lý bằng quyền miễn, không vượt phạm vi và trần được duyệt.
- `Nk`: phần nghĩa vụ bên mua còn phải thanh toán sau miễn, trước khi xét tiền đã nộp.
- `Ck`: tiền khách đã nộp và còn được phân bổ hợp lệ cho kỳ sau các điều chỉnh.

```text
Nk = Gk - Wk
Phần còn thiếu để hoàn tất nghĩa vụ của khách = max(0, Nk - Ck)
```

Các đại lượng đều không âm và phải cùng kỳ, cùng phạm vi. Không lấy quyền miễn dự kiến cho nhiều năm trừ vào tiền phải đóng của một kỳ; không đưa tiền đóng thêm tự nguyện vào `Gk` như công nợ bắt buộc. Nếu có giảm phí do chấm dứt một bổ trợ, xử lý vào `Gk` trước; phần giảm đó không phải `Wk`.

Khi tiền đã thu vượt phần cần phân bổ, phải xác định tiền được giải phóng theo từng nguồn. Quyền miễn không tự tạo thêm tiền mặt. Nguồn thu đã hoàn hoặc đã dùng hợp lệ cho nghĩa vụ khác không thể tiếp tục dùng để hoàn lần nữa.

### 6.1. Hai cách hiển thị đều phải giải thích được

Một hệ thống có thể giữ nghĩa vụ gốc và ghi nhận quyền miễn như nguồn hoàn tất; hệ thống khác trình bày nghĩa vụ khách được giảm tương ứng nhưng vẫn lưu dòng quyền lợi. Không chọn cách nào chỉ vì màn hình có sẵn một cột. Điều cần nghiệm thu là giải thích được số trước miễn, số quyền lợi thực hiện, số khách còn phải nộp và tiền đã xử lý.

Nếu chọn cách thứ nhất, **không đồng thời giảm công nợ bằng quyền miễn và ghi quyền miễn thêm một lần như tiền khách nộp**. Nếu chọn cách thứ hai, không xóa số nghĩa vụ và phí làm cơ sở đánh giá; báo cáo quyền lợi vẫn cần thấy doanh nghiệp đã thực hiện gì.

### 6.2. Phí thay đổi sau sự kiện

Phí định kỳ có thể tăng theo tuổi, quyền lợi tăng thêm, đổi tần suất hoặc sửa đổi khác được chấp thuận. Phải xác định từng nguyên nhân và quy tắc quyền miễn tương ứng. “Giữ mức cơ sở tại sự kiện” là một khả năng của sản phẩm, không phải mặc định pháp lý áp cho tất cả.

Nếu quyết định chỉ bảo vệ phí chính cơ sở 4 triệu mỗi quý, tăng quyền lợi sau sự kiện làm phí chính thành 5 triệu không tự làm mức miễn thành 5 triệu. Nếu điều khoản bảo vệ cả biến động phí hợp lệ theo tuổi thì phải mô hình hóa phần đó. Với đổi tần suất, cần phép chuyển đổi theo biểu phí và kỳ áp dụng; không mặc định bốn kỳ quý bằng chính xác một mức phí năm.

## 7. Đang chờ xét miễn: quản lý nghĩa vụ mà không hứa trước kết quả

Nhận yêu cầu miễn không tự tạm dừng nghĩa vụ. Nhân viên cần cung cấp thông tin đúng trạng thái: hồ sơ đang ở đâu, kỳ nào sắp đến hạn, quy tắc áp dụng hiện tại và cách xử lý phần đã nộp nếu sau đó được xác định thuộc phạm vi miễn. Không hướng dẫn khách ngừng nộp toàn bộ chỉ vì có mã tiếp nhận.

| Tình trạng | Việc cần làm | Điều không được suy ra |
|---|---|---|
| Hồ sơ mới tiếp nhận | Phân loại, kiểm tra ngày đến hạn, giao người theo dõi | Đã đủ điều kiện miễn |
| Thiếu chứng từ xác định ngày sự kiện | Yêu cầu bổ sung có mục tiêu và thông báo phần còn chưa xác định | Kỳ sắp đến hạn tự chuyển sang không phải đóng |
| Có biện pháp xử lý tạm được phê duyệt | Lưu phạm vi, người duyệt, ngày hết hiệu lực và cách đối soát | Quyết định miễn cuối cùng đã có |
| Khách vẫn nộp trong lúc chờ | Nhận diện nguồn tiền, phân bổ theo quy tắc hiện hành, lưu khả năng phải điều chỉnh | Nộp tiền đồng nghĩa từ bỏ quyền miễn |
| Được chấp thuận có kỳ đã qua | Tính lại các kỳ thuộc phạm vi, sửa đúng lớp và đối soát | Phải hủy toàn bộ lịch sử thu |
| Không được chấp thuận | Giải thích kết luận và xử lý nghĩa vụ theo căn cứ, mở đường khiếu nại phù hợp | Có thể tự trích một nguồn tiền khác không có thẩm quyền |

Phải kiểm soát cả lịch nhắc thu và các lệnh đã gửi sang đối tác. Tắt thông báo trong ứng dụng không hủy một lệnh trích nợ đang chờ. Nếu một lệnh thu hoàn tất sau khi miễn được thực hiện, ghi nhận tiền thật và đưa qua luồng giải phóng/hoàn phù hợp; không loại bỏ thông báo thành công để làm sổ nhìn “đúng”.

Cũng cần có báo cáo kỳ sắp kết thúc gia hạn nhưng hồ sơ đang chờ. Báo cáo giúp con người xử lý đúng thời điểm và thẩm quyền, không tạo quyền gia hạn mới ngoài căn cứ. Nếu đánh giá hiệu lực hoặc xử lý tạm là một nghiệp vụ độc lập, phải có người nhận bàn giao và kết quả, không để hồ sơ miễn phí âm thầm quyết định thay.

## 8. Luồng nghiệp vụ có điểm chặn

```mermaid
flowchart TD
    A["Nhận yêu cầu và mã hồ sơ gốc"] --> B["Nhận diện người và quyền lợi miễn phí"]
    B --> C{"Trùng hồ sơ hoặc cùng sự kiện?"}
    C -- "Có" --> D["Liên kết và bổ sung vào hồ sơ đúng"]
    C -- "Không" --> E["Chọn phiên bản tại sự kiện"]
    D --> E
    E --> F["Kiểm tra hiệu lực và điều kiện sự kiện"]
    F --> G{"Đủ căn cứ ra quyết định?"}
    G -- "Chưa" --> H["Bổ sung có mục tiêu và theo dõi kỳ đến hạn"]
    H --> F
    G -- "Đủ" --> I{"Được chấp thuận?"}
    I -- "Không" --> J["Thông báo căn cứ và bàn giao nghĩa vụ còn lại"]
    I -- "Có" --> K["Chốt cấu phần mức cơ sở và kỳ áp dụng"]
    K --> L["Lập chênh lệch từng kỳ và kiểm tra xung đột"]
    L --> M["Duyệt thực hiện và ghi nhận chống trùng"]
    M --> N["Cập nhật lịch phí và đối soát kết quả"]
    N --> O{"Có tiền khách cần giải phóng?"}
    O -- "Có" --> P["Xác minh nguồn quyền nhận và xử lý hoàn hoặc chuyển"]
    O -- "Không" --> Q["Bàn giao nghĩa vụ và quyền lợi theo đúng phạm vi"]
    P --> Q
    J --> R["Theo dõi phản hồi và đóng khi đủ bằng chứng"]
    Q --> R
```

Quyết định và thực hiện là hai điểm khác nhau. Nếu bước cập nhật lịch chỉ thành công ở ba trong bốn kỳ đã qua, hồ sơ không được báo hoàn tất toàn bộ. Phải thể hiện ba kỳ đã xong, một kỳ còn lỗi, số tiền ảnh hưởng, người xử lý và cách tránh chạy lại ba kỳ đã đúng.

Nhánh hoàn tiền cũng có vòng đời riêng. Có thể hoàn tất việc ghi nhận quyền miễn nhưng khoản hoàn đang chờ ngân hàng. Thông báo cần dùng hai kết luận tách biệt thay vì giữ một trạng thái “đã chi trả” cho cả quyền miễn và tiền hoàn.

## 9. Ví dụ hoàn chỉnh: miễn phí cho hợp đồng của con khi bố có sự kiện

### 9.1. Dữ kiện và quy tắc giả lập

**Toàn bộ ca HD-808 sau đây là giả lập để học cách phân tích.** Không áp mức phí, phạm vi, thời hạn hoặc cách dừng bổ trợ của ca cho bất kỳ sản phẩm dẫn nguồn nào.

| Nội dung | Dữ kiện ca |
|---|---|
| Bên mua | Ông Nam, mã `P-NAM` |
| Người được bảo hiểm chính và sức khỏe | Con gái An, mã `P-AN` |
| Người được bảo hiểm của quyền miễn | Ông Nam, qua bổ trợ `WP-NAM` |
| Người thụ hưởng tử vong của An | Bà Thảo theo chỉ định hiện có |
| Hiệu lực WP-R3 | Từ 01/01/2024; tại sự kiện đã xác minh còn hiệu lực và không có khôi phục mới |
| Sự kiện được xác định | 18/08/2026; bộ phận có thẩm quyền đã xác nhận thỏa định nghĩa và điều kiện WP-R3 |
| Thông báo/hồ sơ đủ/chấp thuận | 20/08, 15/10 và 20/10/2026, lưu thành ba mốc khác nhau |
| Kỳ phí | Hàng quý, ngày đầu các tháng 01, 04, 07, 10 |
| Phạm vi quyền miễn | Phí `MAIN-AN` cơ sở tối đa 4 triệu và `ACC-AN` tối đa 0,3 triệu mỗi kỳ quý |
| Không thuộc quyền miễn | `HEALTH-AN`, phí đóng thêm và phần tăng sau sự kiện |
| Bắt đầu và kết thúc | Kỳ đến hạn đầu sau sự kiện; các kỳ trước 01/10/2029, nếu nghĩa vụ đủ điều kiện vẫn tồn tại |
| Quy tắc WP-NAM của ca | Khi quyền miễn được duyệt, ngừng tính phí riêng WP-NAM từ kỳ đầu được miễn; phần đã tính cùng kỳ phải điều chỉnh |
| Tiền nộp trong lúc chờ | `R-101`, 5,4 triệu ngày 01/10, đã xác minh nhận thật và phân bổ toàn bộ vào kỳ tháng 10 theo lịch cũ |
| Yêu cầu tiền sau điều chỉnh | Ông Nam chọn hoàn phần dư; chưa có lệnh hoàn nào trước đó |

Kết luận đủ điều kiện về sự kiện đã được cho như dữ kiện học tập; BA không suy ra nó từ tên bệnh. Quy tắc ngừng phí riêng WP-NAM từ kỳ đầu là quy tắc **riêng của ca**, không phải cách thực hiện mặc định của mọi quyền miễn.

Lịch trước quyết định:

| Cấu phần | Phí kỳ 01/07 | Phí kỳ 01/10 đã tạo theo lịch cũ | Vai trò |
|---|---:|---:|---|
| MAIN-AN | 4.000.000 | 4.000.000 | Phí chính của An |
| ACC-AN | 300.000 | 300.000 | Bổ trợ tai nạn của An |
| HEALTH-AN | 900.000 | 900.000 | Bổ trợ sức khỏe của An |
| WP-NAM | 200.000 | 200.000 | Phí của quyền miễn bảo vệ sự kiện trên ông Nam |
| **Tổng** | **5.400.000** | **5.400.000** | Không gồm đóng thêm tự nguyện |

Kỳ 01/07 đã được thanh toán đầy đủ trước sự kiện. Quy tắc WP-R3 không miễn kỳ chứa ngày sự kiện, không tính theo ngày còn lại; do đó không hoàn một phần kỳ tháng 7 chỉ vì sự kiện ở tháng 8.

### 9.2. Chọn kỳ đầu và xác định phần nghĩa vụ còn lại

Kỳ đầu sau 18/08 là **01/10/2026**, dù hồ sơ chỉ đủ ngày 15/10 và được duyệt 20/10. Cần lập lại kỳ tháng 10 theo hai lý do điều chỉnh khác nhau:

| Dòng | Nghĩa vụ cũ | Điều chỉnh do ngừng phí WP-NAM | Nghĩa vụ trước miễn `G` | Quyền miễn `W` | Khách còn phải thanh toán `N` |
|---|---:|---:|---:|---:|---:|
| MAIN-AN | 4.000.000 | 0 | 4.000.000 | 4.000.000 | 0 |
| ACC-AN | 300.000 | 0 | 300.000 | 300.000 | 0 |
| HEALTH-AN | 900.000 | 0 | 900.000 | 0 | 900.000 |
| WP-NAM | 200.000 | -200.000 | 0 | 0 | 0 |
| **Tổng** | **5.400.000** | **-200.000** | **5.200.000** | **4.300.000** | **900.000** |

Các phép kiểm tra:

```text
Nghĩa vụ trước miễn sau sửa lịch:   5.400.000 - 200.000 = 5.200.000
Quyền miễn kỳ tháng 10:            4.000.000 + 300.000 = 4.300.000
Khách còn phải thanh toán:         5.200.000 - 4.300.000 = 900.000
Tiền R-101 được giải phóng:        5.400.000 - 900.000 = 4.500.000
```

**Không báo quyền miễn là 4,5 triệu.** Trong 4,5 triệu giải phóng có 4,3 triệu do miễn và 0,2 triệu do ngừng phí bổ trợ theo quy tắc ca. Tách hai lý do giúp giải thích số tiền và tránh cộng 0,2 triệu một lần nữa khi dựng kỳ sau.

Cũng không báo “hợp đồng miễn phí hoàn toàn”: 900.000 phí sức khỏe vẫn là nghĩa vụ của ông Nam, đã được R-101 thanh toán. Các kỳ sau vẫn phải có đường thu phí này nếu không có thay đổi hợp lệ khác.

### 9.3. Sửa phân bổ và theo dõi tiền hoàn

R-101 tồn tại thật và không bị ngân hàng đảo. Hệ thống giải phóng phần phân bổ không còn cần dùng theo kết quả trên, giữ 900.000 thanh toán HEALTH-AN. Quyền miễn được ghi vào đúng dòng MAIN-AN và ACC-AN; không biến R-101 thành tiền của doanh nghiệp rồi mất truy vết người nộp.

| Mốc | Tiền R-101 đang phân bổ | Tiền R-101 còn chờ xử lý | Hoàn đã đối soát thành công | Trong phần chờ đã giữ để hoàn | Tổng nguồn gốc |
|---|---:|---:|---:|---:|---:|
| Trước thực hiện quyết định | 5.400.000 | 0 | 0 | 0 | 5.400.000 |
| Sau sửa lịch và phân bổ | 900.000 | 4.500.000 | 0 | 0 | 5.400.000 |
| Duyệt `HF-808`, giữ nguồn | 900.000 | 4.500.000 | 0 | 4.500.000 | 5.400.000 |
| Đã gửi lệnh, chưa có kết quả cuối | 900.000 | 4.500.000 | 0 | 4.500.000 | 5.400.000 |
| Ngân hàng xác nhận thành công, đã đối soát | 900.000 | 0 | 4.500.000 | 0 | 5.400.000 |

Ba cột tiền phân bổ/chờ/hoàn thành công cộng thành 5,4 triệu tại mọi mốc. Giữ nguồn là một thuộc tính của tiền đang chờ, không cộng như tiền mới. Quyền miễn 4,3 triệu không được cộng vào phương trình tiền R-101; đó là kết quả thực hiện quyền lợi khác với nguồn tiền khách chuyển.

Trước khi gửi HF-808 phải có căn cứ quyền nhận, thông tin người nhận được xác minh và phê duyệt. Không gửi cho bà Thảo chỉ vì bà có tên thụ hưởng tử vong của An. Nếu đối tác mất phản hồi, tra soát HF-808 trước; không tạo lệnh hoàn mới hoặc để một yêu cầu chuyển tiền vào kỳ sau sử dụng phần 4,5 triệu đã giữ.

### 9.4. Lịch tương lai và phần tăng sau sự kiện

Giả sử một sửa đổi riêng, hợp lệ, làm MAIN-AN tăng thành 5 triệu mỗi quý và HEALTH-AN thành 1 triệu từ 01/01/2027. Trong ca này, WP-R3 bảo vệ mức cơ sở, không bảo vệ phần tăng sau sự kiện. ACC-AN vẫn 300.000; WP-NAM không còn thu phí.

| Kỳ | MAIN-AN | ACC-AN | HEALTH-AN | Tổng `G` | Miễn `W` | Khách còn phải đóng `N` |
|---|---:|---:|---:|---:|---:|---:|
| 01/10/2026 | 4.000.000 | 300.000 | 900.000 | 5.200.000 | 4.300.000 | 900.000 |
| 01/01/2027, sau sửa đổi | 5.000.000 | 300.000 | 1.000.000 | 6.300.000 | 4.300.000 | 2.000.000 |
| Kỳ 01/07/2029, nếu các cấu phần vẫn tồn tại như trên | 5.000.000 | 300.000 | 1.000.000 | 6.300.000 | 4.300.000 | 2.000.000 |
| Kỳ 01/10/2029, sau hết quyền miễn của ca | 5.000.000 | 300.000 | 1.000.000 | 6.300.000 | 0 | 6.300.000 |

Bảng cuối dùng giả định không có thay đổi khác; không phải cam kết biểu phí tương lai. Một yêu cầu đóng thêm tự nguyện 1,5 triệu không được đưa vào phần miễn hoặc công nợ bắt buộc. Nếu khách chọn thực hiện, xử lý như khoản riêng theo sản phẩm, không dùng 4,3 triệu quyền miễn để tài trợ.

### 9.5. Ba lý do thiết kế cần giải thích được

1. **Lưu phạm vi tới dòng phí:** MAIN và ACC được miễn nhưng HEALTH không. Cờ ở cấp hợp đồng không đủ để vừa ngừng nhắc phần đã miễn vừa tiếp tục thu đúng 900.000 hoặc 2 triệu ở các kỳ khác nhau.
2. **Tách quyết định và thực hiện:** quyết định 20/10 có kỳ áp dụng 01/10. Có thể lịch miễn đã đúng nhưng HF-808 còn chờ, nên phải theo dõi hai kết quả mà không thông báo tiền đã về sớm.
3. **Giữ nguyên nguồn và phiên bản:** R-101 cho biết tiền của ai; WP-R3 cho biết vì sao miễn 4,3 triệu. Thay lịch phí không được biến tiền gốc thành không tồn tại hoặc lấy phiên bản phí năm 2027 để miễn lại kỳ tháng 10/2026.

### 9.6. Ba ngoại lệ độc lập của ca

Các nhánh sau là lựa chọn thay thế ca thành công, **không cộng dồn** với nhau.

- **Nhánh A, chỉ mới nộp một phần:** R-101 thực tế chỉ là 500.000, chưa có nguồn khác. Sau miễn, nghĩa vụ khách là 900.000, còn thiếu 400.000. Không có tiền dư để hoàn và không thể phát lệnh 4,5 triệu chỉ từ quyết định miễn.
- **Nhánh B, sự kiện không đủ điều kiện:** bộ phận có thẩm quyền kết luận WP-R3 không chi trả, không có căn cứ ngừng phí riêng trong nhánh này. Kỳ tháng 10 giữ nghĩa vụ 5,4 triệu và R-101 đã hoàn tất. Không áp bảng miễn rồi ghi âm quyền lợi để làm báo cáo cân; phải lưu kết luận từ chối và giải thích.
- **Nhánh C, kết quả hoàn quay lại:** sau lần chi 4,5 triệu thành công, ngân hàng xác nhận toàn bộ tiền được trả lại và doanh nghiệp đã nhận lại thật. Ghi tăng tiền chờ theo giao dịch quay lại có liên kết; không hồi sinh nghĩa vụ MAIN/ACC đã được miễn. Khoản hoàn vẫn cần giải quyết cho đúng người nhận và nguồn quay lại không được ghi hai lần vì hai thông báo giống nhau.

## 10. Miễn phí không thay thế điều kiện bảo vệ và sổ hạn mức

Phải chọn phiên bản hợp đồng có hiệu lực tại **ngày sự kiện của từng quyền lợi**. Quyền miễn xét sự kiện của ông Nam; hồ sơ y tế của An xét ngày sự kiện theo HEALTH-AN. Ngày duyệt miễn không phải mốc mặc định để đổi quyền lợi sức khỏe hoặc đổi người được bảo hiểm.

Trong một mô hình có tài khoản, miễn nghĩa vụ định kỳ không tự có nghĩa mọi khoản khấu trừ dừng lại. Có thể sản phẩm thực hiện bằng ghi có rồi tiếp tục khấu trừ theo điều khoản; có thể miễn một loại chi phí cụ thể; có thể chỉ bảo đảm phần phí được xác định. Cần kiểm tra cơ chế để không vừa ngừng khấu trừ vừa ghi khoản hỗ trợ cho cùng phí, hoặc tiếp tục thu cùng phần đã được miễn mà không có căn cứ.

### 10.1. Ví dụ bổ sung và nhiều hồ sơ dùng chung hạn mức

**Ví dụ sức khỏe độc lập về cách dùng hạn mức, gắn An nhưng không dùng tiền miễn làm quỹ.** Giả lập HEALTH-H2 có trần năm 100 triệu, đã sử dụng 30 triệu; mức khấu trừ 5 triệu cho mỗi sự kiện. Các số chi phí dưới đây đã qua điều kiện phạm vi và giới hạn nhỏ; thứ tự chốt hợp lệ là C1 ban đầu, C1 bổ sung, rồi C2.

| Bước | Chi phí thuộc phạm vi sau giới hạn nhỏ | Kết quả theo khấu trừ | Phần chi thêm ở bước này | Sử dụng quỹ năm sau bước |
|---|---:|---:|---:|---:|
| C1 ban đầu | 50 triệu | 50 - 5 = 45 triệu | 45 triệu | 30 + 45 = 75 triệu |
| C1 bổ sung cùng sự kiện | Tổng lũy kế C1 là 62 triệu | 62 - 5 = 57 triệu lũy kế | 57 - 45 = 12 triệu | 75 + 12 = 87 triệu |
| C2, sự kiện khác | 25 triệu | 25 - 5 = 20 triệu | Min(20, 100 - 87) = 13 triệu | 100 triệu |

Ở bước C1 bổ sung không trừ 5 triệu lần thứ hai và không tính 62 triệu như một hồ sơ mới bên cạnh 50 triệu cũ. C2 chỉ còn được chi 13 triệu theo quỹ chung của ví dụ. Tiền 4,3 triệu miễn phí không bổ sung vào trần 100 triệu, cũng không được trừ vào quyền lợi C1.

Nếu C1 bổ sung và C2 được xử lý đồng thời khi màn hình cùng thấy còn 25 triệu, phải tái kiểm tra quyền sử dụng quỹ ở điểm chốt theo thứ tự đã quy định. Không cùng chấp thuận 12 và 20 triệu trên 25 triệu còn lại. Khoản giữ chỗ cần tách khỏi đã chi, nhưng không để hai hồ sơ cùng sử dụng phần đã được giữ hợp lệ.

### 10.2. Trường hợp hiệu lực cần được xem xét lại

Một kỳ từng bị ghi chưa đóng có thể được xác nhận thuộc phạm vi miễn sau đó. Đừng chỉ sửa công nợ mà bỏ qua các tác động đã lan sang hiệu lực, từ chối quyền lợi hoặc thông báo khách hàng. Cần lập danh sách kết quả bị ảnh hưởng và chuyển đánh giá lại có thẩm quyền.

Điều này không cho phép tự động chấp thuận toàn bộ hồ sơ sức khỏe. Quyết định đánh giá lại vẫn phải xét phiên bản, phạm vi, loại trừ, chứng từ, khấu trừ, giới hạn và số đã sử dụng tại đúng mốc. Cũng không tự động “khôi phục” hợp đồng từ ngày hôm nay nếu bản chất là sửa một kết luận hiệu lực quá khứ sai do chưa thực hiện quyền miễn.

## 11. Hồ sơ trùng, nhiều quyền miễn và thay đổi quyết định

### 11.1. Trùng yêu cầu không phải hai lần quyền lợi

Ông Nam nộp qua ứng dụng và đại lý gửi lại qua email không làm phát sinh hai quyền miễn cho kỳ tháng 10. Nhận diện theo người, hợp đồng, quyền lợi, sự kiện và chứng từ; lưu cả hai nguồn tiếp nhận nhưng chọn một hồ sơ chủ trì. Bản sao giấy tờ có mã tệp khác không phải bằng chứng của một sự kiện khác.

Khi bước thực hiện bị mất phản hồi, người vận hành phải tra cứu kết quả theo mã nghiệp vụ trước khi tạo thao tác mới. Tái gửi cùng yêu cầu có thể trả lại kết quả đã thực hiện; không được miễn tiếp 4,3 triệu để kỳ phí thành số âm. Báo cáo cần tách số hồ sơ tiếp nhận, số sự kiện và số kỳ được thực hiện, tránh hiểu nhầm hiệu suất tăng vì bản gửi trùng.

### 11.2. Hai quyền lợi cùng phủ một phần phí

Trước hết đọc quy tắc phối hợp của sản phẩm: có thể một quyền lợi chấm dứt khi quyền lợi kia được chấp thuận, có thể có cơ chế không thực hiện trùng, hoặc quyền lợi có bản chất khác nhau. Không cộng các số danh nghĩa chỉ vì hai quyết định đều có chữ “được duyệt”.

Trong mô hình miễn nghĩa vụ không thực hiện trùng, theo dõi theo từng dòng và kỳ: nghĩa vụ còn đủ điều kiện là bao nhiêu, đã được quyền lợi nào xử lý, phần còn lại dành cho quyền lợi khác là bao nhiêu. Nếu cả hai quyền lợi không phải miễn cùng một nghĩa vụ mà một bên trả tiền độc lập, phải giữ cơ chế riêng theo điều khoản, không áp trần của mô hình này một cách máy móc.

### 11.3. Chứng từ mới làm đổi ngày hoặc phạm vi

Một bản bệnh án bổ sung có thể sửa mốc sự kiện. Cần phân biệt bổ sung để hoàn thiện bằng chứng với bằng chứng mới làm thay kết luận đã duyệt. Chỉ người có thẩm quyền mới thay quyết định; ghi phiên bản thay thế, lý do, phạm vi kỳ bị tác động và kết quả chênh lệch.

Nếu phải thu hồi hoặc điều chỉnh quyền miễn đã thực hiện, không xóa kỳ cũ và không trích tiền khách một cách tự động. Lập riêng: chênh lệch nghĩa vụ, tiền đã hoàn hoặc đã phân bổ, nguồn đang còn, căn cứ xử lý và phương thức được phép. Phần đã chi thật vẫn là lịch sử đã chi, không chuyển thành “chưa chi” chỉ để số dư về đúng hình mong muốn.

### 11.4. Dừng quyền miễn và đổi lịch

Sự kiện dừng có thể là hết thời hạn, cấu phần chấm dứt, hợp đồng kết thúc hoặc điều kiện khác của sản phẩm. Xác định dừng phần nào, kỳ nào và có tác động tới quyền lợi đã thực hiện không. Không đặt mọi điều kiện dừng dưới một cờ “đã khỏi bệnh”, vì có sản phẩm không tổ chức quyền lợi theo việc tái đánh giá tình trạng định kỳ.

Khi đổi tần suất, bản đồ kỳ cũ/kỳ mới phải ngăn cùng khoảng nghĩa vụ được miễn hai lần. Khóa kết quả nền dùng để tính, kiểm tra các kỳ đã thu hoặc đã miễn, lưu cách chuyển phần còn lại theo quy tắc. Một thao tác đổi lịch thành công về kỹ thuật nhưng sinh thêm một khoản miễn độc lập là lỗi nghiệp vụ.

## 12. Bàn giao và thông báo có thể sử dụng được

| Nơi nhận | Gói bàn giao tối thiểu | Bằng chứng hoàn thành |
|---|---|---|
| Quản lý hợp đồng | Quyết định, điều khoản, phạm vi/kỳ đầu/kỳ cuối và cấu phần còn thu | Lịch và phiên bản đã cập nhật, phần còn lỗi được chỉ rõ |
| Thu phí/đối tác thanh toán | Nghĩa vụ mới, lệnh thu phải điều chỉnh/hủy, tiền đến muộn | Kết quả đối soát từng lệnh, không chỉ đã gửi yêu cầu |
| Kế toán và đối soát quyền lợi | Quyền miễn theo kỳ, lý do giảm phí khác, nguồn tiền được giải phóng | Báo cáo cân giữa nghĩa vụ, quyền miễn, tiền và khoản hoàn |
| Giải quyết quyền lợi khác | Những kỳ/phiên bản hiệu lực bị ảnh hưởng và kết luận cần xem lại | Mã công việc nhận bàn giao, chủ xử lý và phản hồi |
| Phục vụ khách hàng | Cách giải thích số được miễn, còn đóng, đã nộp và hoàn | Thông báo đúng người, đúng trạng thái, có đường hỏi lại |
| Theo dõi quyền miễn | Lịch tương lai, điều kiện dừng, cảnh báo hết thời hạn | Kỳ mới chạy đúng và ngoại lệ có người chịu trách nhiệm |

Thông báo trong ca giả lập, sau khi lịch đã được đối soát nhưng lệnh hoàn còn chờ, có thể diễn đạt:

> Quyết định MD-808/01 xác nhận quyền miễn cho phí chính và bổ trợ tai nạn thuộc phạm vi từ kỳ 01/10/2026. Kỳ này phần phí còn phải thanh toán là 900.000 đồng và đã được thanh toán từ khoản R-101. Phần tiền 4.500.000 đồng được giải phóng đang xử lý hoàn theo yêu cầu HF-808; chưa có xác nhận hoàn thành từ ngân hàng. Phí sức khỏe và phần tăng sau sự kiện không thuộc phạm vi quyết định miễn này.

Đây là mẫu **giả lập**, không phải thư gửi khách hàng thật. Nếu HF-808 đã thành công, thay đúng trạng thái và bằng chứng; nếu chỉ mới dự kiến, không dùng “đang hoàn” như thể lệnh đã được phê duyệt.

Điều kiện đóng nghiệp vụ miễn cần tách phạm vi: quyết định được ghi nhận, các kỳ quá khứ trong phạm vi đã thực hiện, lịch tương lai kiểm tra thành công, thông báo và các việc phụ thuộc đã có bàn giao rõ. Không cần giả vờ tiền hoàn đã xong để đóng phần cập nhật lịch; cũng không được bỏ việc hoàn trong hàng chờ không có chủ sở hữu.

## 13. Tiêu chí nghiệm thu minh họa

Các AC sau áp dụng **quy tắc giả lập HD-808**; không phải tiêu chí nhận quyền lợi của một sản phẩm thực tế.

**AC1 — Đúng người của quyền miễn**
- Given: P-NAM là người được bảo hiểm WP-NAM, còn P-AN là người được bảo hiểm chính.
- When: tiếp nhận sự kiện của P-AN nhưng không có sự kiện của P-NAM thuộc WP-R3.
- Then: không tự mở quyền miễn WP-NAM; kiểm tra đúng quyền lợi tương ứng và lưu kết quả phân loại.

**AC2 — Phiên bản tại sự kiện**
- Given: WP-R3 áp dụng tại 18/08/2026, trên hệ thống hiện có WP-R4 mới hơn.
- When: xét hồ sơ YC-808.
- Then: dùng WP-R3 và các thỏa thuận áp dụng; không thay bằng R4 chỉ vì đó là bản đang hiển thị mặc định.

**AC3 — Kỳ đầu không theo ngày duyệt**
- Given: sự kiện 18/08, chấp thuận 20/10, lịch quý như ca.
- When: lập lịch miễn.
- Then: kỳ đầu là 01/10; kỳ 01/07 không được miễn hoặc hoàn theo ngày lẻ.

**AC4 — Tách giảm phí riêng khỏi quyền miễn**
- Given: nghĩa vụ cũ tháng 10 là 5,4 triệu.
- When: thực hiện MD-808/01.
- Then: ghi giảm phí WP-NAM 0,2 triệu riêng, quyền miễn 4,3 triệu, nghĩa vụ khách 0,9 triệu; không báo miễn 4,5 triệu.

**AC5 — Tiền đã thu được bảo toàn**
- Given: R-101 đã nhận và phân bổ đủ 5,4 triệu, chưa hoàn.
- When: đối soát sau thực hiện.
- Then: còn phân bổ 0,9 triệu và giải phóng 4,5 triệu; nguồn tổng vẫn 5,4 triệu, không có tiền mới do quyền miễn sinh ra.

**AC6 — Không hoàn vượt tiền thật**
- Given: nhánh thay thế chỉ nhận 0,5 triệu cho kỳ tháng 10.
- When: quyền miễn được thực hiện đầy đủ.
- Then: khách còn thiếu 0,4 triệu; không tạo lệnh hoàn dù quyền miễn là 4,3 triệu.

**AC7 — Mất phản hồi không thực hiện trùng**
- Given: yêu cầu thực hiện MAIN-AN kỳ 01/10 mất phản hồi nhưng đã ghi thành công.
- When: người vận hành gửi lại cùng nghiệp vụ.
- Then: truy xuất kết quả hiện có, không ghi miễn thêm 4 triệu hoặc đưa dòng nghĩa vụ về âm.

**AC8 — Hồ sơ gửi lại là bổ sung**
- Given: email đại lý có cùng sự kiện và chứng từ như YC-808.
- When: nhận qua kênh thứ hai.
- Then: liên kết vào hồ sơ chủ trì, không tạo quyền miễn thứ hai; vẫn lưu dấu vết nguồn tiếp nhận.

**AC9 — Phần tăng sau sự kiện vẫn phải đóng**
- Given: kỳ 01/01/2027 có MAIN 5 triệu, ACC 0,3 triệu, HEALTH 1 triệu theo sửa đổi đã duyệt.
- When: áp WP-R3 cơ sở.
- Then: miễn 4,3 triệu và khách còn đóng 2 triệu; không tự miễn phần tăng MAIN 1 triệu.

**AC10 — Hết thời hạn phải có nghĩa vụ rõ**
- Given: quyền miễn của ca chỉ bao gồm các kỳ trước 01/10/2029.
- When: tạo kỳ 01/10/2029 với các cấu phần vẫn tồn tại.
- Then: không áp miễn cho kỳ đó, thông báo nghĩa vụ theo lịch và có cảnh báo chuyển tiếp trước kỳ.

**AC11 — Hoàn tiền cần kết quả cuối**
- Given: HF-808 đã gửi nhưng chưa có kết quả ngân hàng.
- When: xem thông tin khách hàng.
- Then: hiển thị đang xử lý/tra soát và giữ nguồn, không ghi đã hoàn; lệnh mới không được dùng lại 4,5 triệu đã giữ.

**AC12 — Khấu trừ và bổ sung hồ sơ sức khỏe**
- Given: HEALTH-H2 có C1 đã chi 45 triệu từ tổng hợp lệ 50 triệu, khấu trừ 5 triệu/sự kiện.
- When: chứng từ bổ sung làm tổng hợp lệ thành 62 triệu.
- Then: xét lũy kế mục tiêu 57 triệu, chi thêm 12 triệu trong quỹ còn lại; không trừ khấu trừ lần hai hoặc làm mới trần.

**AC13 — Hai hồ sơ không cùng dùng một phần quỹ**
- Given: quỹ sức khỏe còn 25 triệu trước C1 bổ sung và C2; thứ tự chốt quy định C1 bổ sung trước.
- When: hai thao tác đề nghị lần lượt 12 và 20 triệu xử lý đồng thời.
- Then: tái kiểm tra ở điểm chốt, C1 thêm 12 và C2 tối đa 13; tổng phần mới không vượt 25 triệu.

**AC14 — Đổi quyết định giữ lịch sử**
- Given: một quyết định miễn đã được thực hiện và có tiền hoàn thành công.
- When: quyết định thay thế có thẩm quyền thay phạm vi.
- Then: ghi liên kết và chênh lệch từng kỳ, giữ lịch sử thực hiện/đã chi; không tự xóa tiền hoàn hoặc tự trích tiền thu hồi.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả cụ thể | Cách sửa trong đặc tả |
|---|---|---|
| Xét sự kiện trên người nộp tiền mà không kiểm tra người của quyền miễn | Một người chỉ chuyển khoản thay cũng làm cả hợp đồng ngừng thu | Gắn sự kiện với đúng quan hệ người được bảo hiểm của quyền miễn |
| Dùng cờ miễn ở cấp hợp đồng | Phí HEALTH 900.000 bị bỏ sót hoặc MAIN vẫn bị nhắc | Xác định phạm vi theo cấu phần và kỳ nghĩa vụ |
| Dùng ngày duyệt làm kỳ đầu | Kỳ 01/10 đáng được xét miễn bị bỏ qua do quyết định 20/10 | Tính kỳ theo mốc sự kiện và câu chữ điều khoản |
| Miễn cả kỳ chứa sự kiện theo ngày lẻ | Kỳ tháng 7 đã đóng bị hoàn sai dù WP-R3 chỉ áp kỳ sau | Có kiểm thử trước/đúng/sau ngày đến hạn |
| Lấy số tiền giải phóng làm số quyền miễn | Báo miễn 4,5 triệu thay vì 4,3 triệu và trùng 0,2 triệu phí dừng | Tách giảm nghĩa vụ do chấm dứt bổ trợ với thực hiện quyền miễn |
| Coi quyền miễn là tiền mặt | Nhánh chỉ nhận 500.000 vẫn phát lệnh hoàn 4,5 triệu | Đối soát quyền lợi riêng với nguồn tiền thật |
| Vừa giảm công nợ vừa ghi quyền miễn như tiền khách | Một phần nghĩa vụ bị xử lý hai lần | Chọn mô hình biểu diễn rõ, nghiệm thu phương trình từng kỳ |
| Ngừng mọi khấu trừ tài khoản khi nhận hồ sơ | Sản phẩm có cơ chế đóng thay/khấu trừ bị vận hành sai trước quyết định | Phân loại cơ chế và trạng thái, chỉ điều chỉnh theo căn cứ đã phê duyệt |
| Mặc định hồ sơ đang chờ được dừng nộp | Kỳ ngoài phạm vi miễn bị quá hạn mà khách không được biết | Theo dõi kỳ đến hạn và truyền đạt nghĩa vụ hiện tại, xử lý tạm riêng |
| Áp mức phí hiện tại cho mọi kỳ lịch sử | Phần tăng sau sự kiện được miễn sai hoặc kỳ cũ tính theo biểu mới | Khóa phiên bản phí/quyền lợi dùng cho từng dòng |
| Cộng hai quyền miễn trên cùng nghĩa vụ | Dòng phí bị âm hoặc hai lần hỗ trợ cho một phần không cho phép trùng | Đọc quy tắc phối hợp, kiểm tra số đã thực hiện theo dòng và kỳ |
| Gửi lại lệnh hoàn khi mất phản hồi | Khách nhận hai lần từ một phần tiền dư | Tra soát mã lệnh, giữ nguồn và xác minh kết quả trước thao tác mới |
| Đổi thụ hưởng thành đổi người nhận hoàn | Tiền R-101 được gửi cho người không có quyền | Kiểm tra căn cứ quyền nhận tiền hoàn độc lập với chỉ định tử vong |
| Reset khấu trừ/hạn mức sức khỏe khi miễn phí | C1 bổ sung hoặc C2 vượt quỹ năm vì quyền miễn bị hiểu là hợp đồng mới | Dùng phiên bản tại sự kiện và sổ hạn mức liên tục theo đúng người/quyền lợi |

## 15. Bài thực hành

Mỗi bài dưới đây là **tình huống giả lập độc lập**. Chỉ dùng dữ kiện của bài đó; không cộng số tiền hoặc lịch sử giữa các bài.

### Bài 1 — Kỳ đầu, phạm vi miễn và tiền đã nộp

Hợp đồng A có ngày đến hạn 01/01, 01/04, 01/07, 01/10. Một sự kiện đủ điều kiện xảy ra 15/03. Quy tắc giả lập chỉ miễn kỳ đến hạn sau sự kiện và trước 01/10 cùng năm. Phí MAIN 3 triệu và ACC 0,4 triệu được miễn; HEALTH 0,8 triệu không được miễn. Phí quyền miễn 0,1 triệu được ngừng từ kỳ đầu được miễn sau khi duyệt, không thu lại trong các kỳ sau. Kỳ tháng 1 đã đóng đủ 4,3 triệu. Khách cũng đã đóng 4,3 triệu theo lịch cũ cho kỳ tháng 4; chưa hoàn hoặc chuyển nguồn nào.

Hãy xác định kỳ được miễn, quyền miễn từng kỳ, nghĩa vụ khách kỳ tháng 4 và số tiền được giải phóng từ nguồn tháng 4. Kỳ tháng 10 còn đóng bao nhiêu nếu các cấu phần khác không đổi?

<details>
<summary>Đáp án và cách đối chiếu</summary>

Kỳ được miễn là 01/04 và 01/07; kỳ 01/01 không thuộc phạm vi, 01/10 đã tới mốc dừng. Mỗi kỳ miễn MAIN 3 triệu + ACC 0,4 triệu = 3,4 triệu; tổng thực hiện hai kỳ là 6,8 triệu, không phải khoản tiền mặt trả ngay cho khách.

Kỳ tháng 4: nghĩa vụ cũ 4,3 triệu, giảm phí quyền miễn 0,1 triệu còn 4,2 triệu; trừ quyền miễn 3,4 triệu còn nghĩa vụ khách 0,8 triệu. Nguồn tháng 4 đã nhận 4,3 triệu nên giải phóng 3,5 triệu, gồm 3,4 triệu do miễn và 0,1 triệu do ngừng phí. Chỉ báo tiền hoàn thành công sau đúng quy trình và bằng chứng thanh toán.

Kỳ tháng 7 có nghĩa vụ trước miễn 4,2 triệu và khách còn 0,8 triệu. Kỳ tháng 10 không còn quyền miễn nhưng phí bổ trợ miễn đã chấm dứt theo dữ kiện, nên khách còn đóng 4,2 triệu chứ không tự khôi phục phí 0,1 triệu. Kỳ tháng 1 vẫn giữ nguyên 4,3 triệu đã đóng, không hoàn theo số ngày sau 15/03.

</details>

### Bài 2 — Cùng quyết định, hai kênh và hai lần mất phản hồi

Quyết định B miễn 2,7 triệu cho một kỳ có nghĩa vụ 3 triệu; khách đã nộp đủ 3 triệu, chưa có điều chỉnh khác. Lần thực hiện B qua màn hình đã thành công nhưng mất phản hồi. Một nhân viên khác nhập lại từ email, tạo mã hồ sơ tiếp nhận mới. Sau khi giải phóng 2,7 triệu, lệnh hoàn `HB-01` cũng mất phản hồi; chưa có kết quả đối soát cuối.

Hãy nêu số nghĩa vụ khách, số tiền giải phóng, cách xử lý hồ sơ từ email và hai điểm chống trùng. Tại thời điểm cuối dữ kiện, có được báo “đã hoàn 2,7 triệu” không?

<details>
<summary>Đáp án và cách đối chiếu</summary>

Nghĩa vụ khách là 3 - 2,7 = 0,3 triệu, đã được nguồn tiền thanh toán. Phần được giải phóng là 2,7 triệu; số thực hiện quyền miễn của kỳ vẫn chỉ 2,7 triệu. Liên kết hồ sơ email với cùng sự kiện/quyền lợi/kỳ và hồ sơ chủ trì, không tạo một quyền miễn thứ hai vì khác mã tiếp nhận.

Điểm chống trùng thứ nhất nằm ở thực hiện quyền miễn: tra kết quả của quyết định B trên dòng nghĩa vụ trước khi làm tiếp; trả lại kết quả đã thành công, không miễn thêm 2,7 triệu. Điểm thứ hai nằm ở lệnh hoàn: giữ nguồn cho HB-01 và tra soát, không tạo HB-02 chỉ vì chưa thấy phản hồi.

Chưa được báo đã hoàn. Cần nêu “đang xác minh kết quả HB-01”; số tiền chờ xử lý và giữ nguồn phải hiện đúng. Không biến HB-01 thành thất bại chỉ vì quá thời gian kỹ thuật, cũng không coi việc giảm nghĩa vụ đã thành công là bằng chứng ngân hàng đã trả tiền.

</details>

### Bài 3 — Bằng chứng mới sau khi đã hoàn tiền

Dùng một ca độc lập có số giống HD-808: trước điều chỉnh kỳ 01/10 có nghĩa vụ 5,4 triệu, khách đã nộp đủ. Quyết định ban đầu ghi miễn 4,3 triệu và ngừng phí quyền miễn 0,2 triệu cùng từ 01/10, giữ 0,9 triệu và đã hoàn 4,5 triệu thành công. Sau đó quyết định thay thế có thẩm quyền xác nhận ngày sự kiện đúng là 02/10; theo quy tắc riêng của bài, cả kỳ đầu miễn và kỳ đầu ngừng phí phải chuyển sang 01/01 năm sau.

Không có khoản thanh toán mới hoặc căn cứ miễn khác. Hãy xác định chênh lệch kỳ tháng 10 và các việc phải tách. Có được xóa khoản hoàn hoặc tự trích lại 4,5 triệu từ tài khoản ngân hàng của khách không?

<details>
<summary>Đáp án và cách đối chiếu</summary>

Kỳ tháng 10 không thuộc miễn và cũng không được ngừng phí quyền miễn theo quyết định mới. Nghĩa vụ trở về 5,4 triệu thay vì 0,9 triệu; chênh lệch nghĩa vụ là 4,5 triệu. Cần điều chỉnh riêng 4,3 triệu quyền miễn và 0,2 triệu phí từng được giảm, có liên kết quyết định thay thế.

Lịch sử tiền vẫn cho thấy thu 5,4 triệu, đã hoàn 4,5 triệu và còn 0,9 triệu phân bổ. Không được giả vờ khoản hoàn chưa xảy ra hoặc giải phóng thêm nguồn. Phần chênh lệch cần được chuyển xử lý theo căn cứ, thẩm quyền, thông báo và phương thức thu hồi/thanh toán được phép; bài không cho phép tự động trích nợ.

Lập riêng các đầu việc: sửa lịch và quyền miễn, đối soát tiền đã chi, đánh giá ảnh hưởng hiệu lực/quyền lợi khác, thông báo giải thích và xử lý tranh chấp nếu có. Tính ra chênh lệch số học không tự tạo quyền khấu trừ bất kỳ nguồn nào của khách. Giữ nguyên báo cáo đã biết gì tại thời điểm quyết định đầu và vì sao kết luận thay đổi.

</details>

### Bài 4 — Miễn đóng phí và hai hồ sơ sức khỏe

Một quyền miễn đã được thực hiện đúng cho hợp đồng C. Quyền lợi sức khỏe riêng có trần năm 80 triệu, đã sử dụng 35 triệu; khấu trừ 2 triệu mỗi sự kiện. C1 có chi phí thuộc phạm vi 32 triệu, đã chi theo đúng khấu trừ. Sau đó C1 bổ sung làm tổng chi phí thuộc phạm vi của cùng sự kiện thành 40 triệu. C2 là sự kiện khác có quyền lợi sau khấu trừ và giới hạn nhỏ là 12 triệu. Quy tắc bài yêu cầu chốt C1 bổ sung trước C2, không có giữ chỗ khác.

Tính C1 ban đầu, C1 bổ sung và C2; giải thích quyền miễn có tác động gì tới trần và khấu trừ. Nếu hai hồ sơ cuối cùng cùng xử lý, điểm kiểm tra nào bắt buộc?

<details>
<summary>Đáp án và cách đối chiếu</summary>

C1 ban đầu: 32 - 2 = 30 triệu, còn trong quỹ 45 triệu nên chi 30; sử dụng năm thành 65 triệu, còn 15. C1 lũy kế sau bổ sung: 40 - 2 = 38 triệu; phần thêm là 38 - 30 = 8 triệu, quỹ còn 7. C2 có mục tiêu 12 triệu nhưng chỉ còn 7 triệu nên chi 7. Sử dụng năm cuối cùng bằng 35 + 30 + 8 + 7 = 80 triệu.

Không khấu trừ thêm 2 triệu lần nữa trên riêng chứng từ C1 bổ sung; không xem 40 triệu là chi phí của một sự kiện mới. Miễn đóng phí không tăng trần 80 triệu, không bỏ khấu trừ và không tạo lại 45 triệu quỹ khi chuyển kỳ thu phí.

Tại điểm chốt, kiểm tra lại số quỹ đã sử dụng/giữ hợp lệ theo thứ tự bài cho, cùng đúng người, năm và quyền lợi. Hai màn hình cùng thấy 15 triệu không được cùng chi thêm 8 và 12 triệu. Quy trình phải phát hiện xung đột, tính lại hoặc chờ thay vì chỉ cảnh báo sau thanh toán.

</details>

### Bài 5 — Hai quyền miễn có phần phủ nhau

Kỳ D có MAIN 3 triệu và bổ trợ X 0,6 triệu. Hai quyền lợi miễn đều đã được duyệt về điều kiện, nhưng quy tắc phối hợp **giả lập của bài** không chấm dứt quyền nào: A được ưu tiên miễn MAIN tối đa 3 triệu; B có thể miễn MAIN tối đa 2 triệu và X tối đa 0,6 triệu, chỉ trên phần nghĩa vụ chưa được miễn. Không có cơ chế trả tiền độc lập. Khách chưa nộp tiền kỳ này.

Hãy lập kết quả từng dòng, tổng miễn và nghĩa vụ còn lại. Nếu nhận lại cùng yêu cầu B hoặc nếu X chấm dứt hợp lệ trước kỳ đến hạn, cần xử lý thế nào?

<details>
<summary>Đáp án và cách đối chiếu</summary>

A thực hiện 3 triệu trên MAIN; MAIN không còn phần đủ điều kiện chưa miễn để B sử dụng. B chỉ thực hiện 0,6 triệu trên X. Tổng miễn là 3,6 triệu, nghĩa vụ khách bằng không; không cộng 3 + 2 + 0,6 = 5,6 triệu. Không có tiền khách đã nộp nên không có nguồn để hoàn 3,6 triệu.

Nhận lại B phải trả về/liên kết kết quả đã thực hiện trên từng dòng, không miễn thêm X một lần nữa. Nếu X đã chấm dứt hợp lệ trước kỳ, nghĩa vụ X bằng không nên B không thực hiện 0,6 triệu; A vẫn miễn 3 triệu MAIN nếu các điều kiện khác giữ nguyên. Không chuyển trần của X sang MAIN nếu không có quy tắc cho phép.

Đây là quy tắc phối hợp riêng của bài. Sản phẩm có điều khoản chấm dứt quyền miễn khác khi một quyền được chấp thuận phải theo điều khoản đó, không lấy cơ chế A/B trong bài để thay thế. Mục tiêu là chứng minh tổng thực hiện khớp nghĩa vụ và cơ chế thực tế, không tối đa hóa số tiền từ hai tên quyền lợi.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao sự kiện của bên mua chưa chắc làm phát sinh miễn phí trên hợp đồng do họ mua?
2. Ngày chấp thuận khác kỳ đầu được miễn ở điểm nào, và cần kiểm thử biên gì?
3. Vì sao tiền giải phóng 4,5 triệu trong HD-808 không đồng nghĩa quyền miễn 4,5 triệu?
4. Khách đã nộp tiền trong lúc chờ có làm mất quyền yêu cầu miễn không; cần lưu gì để xử lý sau?
5. Một quyền miễn có làm tài khoản dừng mọi khoản khấu trừ và làm mới hạn mức sức khỏe không?
6. Phân biệt gửi lại thao tác, bổ sung hồ sơ và thay đổi quyết định đã duyệt.
7. Khi hai quyền lợi cùng đề nghị miễn một dòng phí, phải hỏi gì trước khi cộng tiền?
8. Cần bằng chứng gì để đóng phần thực hiện lịch miễn, và phần hoàn tiền có thể ở trạng thái nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Cần xác định đúng người được bảo hiểm của quyền lợi miễn, quyền lợi được cấp và điều kiện sự kiện. Bên mua, người nộp tiền và người được bảo hiểm của quyền miễn có thể khác nhau; không suy từ quan hệ gia đình hoặc nguồn chuyển tiền.
2. Ngày chấp thuận là mốc ban hành kết luận. Kỳ đầu theo câu chữ điều khoản và mốc sự kiện/điều kiện được định nghĩa. Kiểm thử trước, đúng và sau ngày đến hạn, cũng như kỳ nằm đúng mốc kết thúc; không tự lấy ngày duyệt hoặc tính ngày lẻ.
3. Có 4,3 triệu quyền miễn và 0,2 triệu giảm phí do dừng WP-NAM. Hai nguyên nhân cùng giải phóng tiền nhưng khác bản chất và kỳ áp dụng; cộng nhầm sẽ sai báo cáo và dễ xử lý lại 0,2 triệu.
4. Việc nộp tiền không tự là từ bỏ quyền lợi. Lưu nguồn nhận thật, người nộp, phân bổ, trạng thái và chỉ dẫn; khi có quyết định thì sửa đúng dòng, xác minh quyền nhận và xử lý phần tiền được giải phóng theo căn cứ.
5. Không. Cơ chế khấu trừ/ghi có phải theo sản phẩm; quyền lợi sức khỏe vẫn xét phiên bản tại sự kiện, điều kiện, khấu trừ và số quỹ đã dùng. Không dùng số miễn làm tiền cộng vào trần.
6. Gửi lại cần tra kết quả tránh thực hiện trùng; bổ sung gắn hồ sơ/sự kiện cũ; thay quyết định cần thẩm quyền, phiên bản và chênh lệch. Cả ba đều không được xóa lịch sử tiền đã chi hoặc tạo hạn mức mới chỉ vì khác mã thao tác.
7. Hỏi cơ chế thực hiện, phạm vi giao nhau, quy tắc ưu tiên/chấm dứt/phối hợp và số đã thực hiện theo dòng kỳ. Nếu chỉ miễn nghĩa vụ không trùng thì không vượt phần đủ điều kiện; nếu quyền lợi trả tiền độc lập phải xét đúng cơ chế riêng.
8. Cần kết quả từng kỳ, đối soát nghĩa vụ/quyền miễn, lịch tương lai, xử lý xung đột và bàn giao có người nhận. Hoàn tiền có thể còn chờ hoặc tra soát trong công việc riêng có chủ sở hữu; không báo đã hoàn khi mới giải phóng nguồn hoặc gửi lệnh.

</details>

## 17. Checklist nghiệm thu

- [ ] Đã xác định đúng người được bảo hiểm của quyền miễn và tách khỏi người nộp tiền.
- [ ] Đã ghi rõ vai trò bên mua, người được bảo hiểm chính và người thụ hưởng theo từng quyền lợi.
- [ ] Đã chọn điều khoản, thỏa thuận riêng và phiên bản có hiệu lực tại sự kiện.
- [ ] Đã phân biệt sự kiện, điều kiện, bằng chứng còn thiếu và căn cứ loại trừ.
- [ ] Đã lưu mốc hiệu lực/khôi phục, sự kiện, nhận đủ hồ sơ và chấp thuận riêng.
- [ ] Đã định nghĩa kỳ đầu, kỳ cuối và kiểm thử trước/đúng/sau mốc đến hạn.
- [ ] Đã liệt kê cấu phần, mức cơ sở, trần và khoản không được miễn.
- [ ] Đã tách giảm phí do chấm dứt bổ trợ khỏi số thực hiện quyền miễn.
- [ ] Đã xác định cách xử lý kỳ đã đóng, kỳ thiếu và tiền đến sau quyết định.
- [ ] Đã chọn mô hình nghĩa vụ/quyền miễn không giảm hoặc ghi nhận hai lần.
- [ ] Đã kiểm soát phần tăng, thêm quyền lợi hoặc đổi tần suất sau sự kiện.
- [ ] Đã kiểm tra nhiều quyền miễn cùng phủ một nghĩa vụ theo điều khoản phối hợp.
- [ ] Đã liên kết hồ sơ bổ sung và nhận diện cùng sự kiện qua nhiều kênh.
- [ ] Đã chống trùng tại điểm thực hiện từng dòng, không chỉ khi nhận hồ sơ.
- [ ] Đã đối soát nguồn tiền, phần giải phóng, giữ nguồn và hoàn thành công.
- [ ] Đã xác minh người có quyền nhận hoàn, lệnh mất phản hồi và tiền quay lại.
- [ ] Đã giữ riêng tài khoản, khấu trừ và các quyền lợi bảo vệ theo đúng cơ chế.
- [ ] Đã xét lũy kế chứng từ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung hạn mức.
- [ ] Đã lập đầu việc đánh giá lại hiệu lực/quyền lợi nếu kết quả lịch sử bị ảnh hưởng.
- [ ] Đã có thông báo, người nhận bàn giao và tiêu chí đóng riêng cho lịch miễn/tiền hoàn.

## 18. Kết luận

Phân tích tốt quyền lợi miễn đóng phí phải nối được ba tầng: **vì sao được hưởng**, **nghĩa vụ nào được xử lý ở từng kỳ** và **tiền thật đã đi đâu**. Một quyết định chấp thuận không thay thế lịch thực hiện, một lịch thực hiện không chứng minh tiền hoàn đã về, và cả hai không thay thế điều kiện của quyền lợi bảo vệ khác.

Hãy kiểm tra chất lượng đặc tả bằng câu hỏi cụ thể: với một người, một phiên bản, một sự kiện và một kỳ đến hạn, có giải thích được số trước miễn, số được miễn, số khách còn phải đóng và số tiền đã xử lý không? Nếu câu trả lời cần một cờ chung ở cấp hợp đồng hoặc cần xóa giao dịch cũ để cân sổ, mô hình chưa đủ chắc để vận hành.

## 19. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Tham chiếu Điều 17–19 và Điều 37 để phân biệt căn cứ hợp đồng, phạm vi và nghĩa vụ phí; không suy ra quyền miễn tự động từ một sự kiện sức khỏe.
2. [Sun Life — Quy tắc và Điều khoản Bảo hiểm sức khỏe, Miễn đóng phí bệnh hiểm nghèo 2025, Sống Chắc](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-ciw25-song-chac.pdf). Điều 1–2 minh họa điều kiện, kỳ bắt đầu, khoản ngoài phạm vi và phối hợp quyền lợi theo đúng sản phẩm.
3. [Prudential Việt Nam — Sản phẩm Bảo hiểm Miễn đóng phí, quyền lợi và câu hỏi thường gặp](https://www.prudential.com.vn/vi/san-pham-bao-hiem/san-pham-ban-cung/san-pham-bao-hiem-mien-dong-phi/). Minh họa một đối tượng/sự kiện và phạm vi sản phẩm được miễn khác; trang tóm lược không thay thế điều khoản hợp đồng cụ thể.

Các nguồn chính thức được kiểm tra tại mốc soạn bài 17/12/2026. HD-808, WP-R3, HEALTH-H2 và toàn bộ bài tập là dữ liệu giả lập; mọi tỷ lệ, phạm vi, điều kiện dừng và phép tính của ca chỉ có giá trị trong giả định đã nêu.
