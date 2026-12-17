# Phối hợp xin ý kiến tái bảo hiểm trước khi chấp nhận

> Có phản hồi của nhà tái bảo hiểm chưa đồng nghĩa với đã thu xếp được phần trách nhiệm cần nhượng, và thu xếp tái bảo hiểm xong chưa đồng nghĩa với khách hàng đã có bảo hiểm. BA phải nối được đúng rủi ro, phiên bản điều kiện, phần tham gia, thời hạn và bằng chứng xác nhận để người có thẩm quyền quyết định mà không dựa vào một nhãn “đã đồng ý” thiếu ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ý kiến chuyên môn, chào điều kiện, chấp nhận có điều kiện và cam kết nhận tái theo cơ chế của thỏa thuận áp dụng.
- Xác định lý do phải xin ý kiến, đúng đối tượng và đúng phạm vi cần chuyển ra ngoài khả năng tự động của chương trình tái bảo hiểm.
- Lập gói chuyển thẩm định có phiên bản, nguồn dữ liệu, câu hỏi rõ và phạm vi chia sẻ được kiểm soát.
- Đối chiếu phần giữ lại, phần tái tự động và phần tái tùy ý theo cùng cơ sở, không cộng các lớp hoặc tỷ lệ không tương thích.
- Mô hình hóa phản hồi, điều kiện còn mở, thời hạn, thay đổi và việc giữ hoặc giải phóng năng lực.
- Thiết kế cổng bàn giao cho quyết định nhận bảo hiểm gốc và phát hành, có xử lý bổ sung, trùng và cập nhật đồng thời.
- Giữ riêng quyền lợi khách hàng với phân bổ trách nhiệm tái bảo hiểm, dùng đúng phiên bản tại ngày xảy ra sự kiện.

## 1. Phạm vi: thu xếp đầu vào cho quyết định, không thay quyết định

Bài học tập trung vào phối hợp giữa thẩm định bảo hiểm gốc và bộ phận tái bảo hiểm trước khi chấp nhận một hồ sơ. Đầu ra cần thiết không phải là “đã gửi email”, mà là kết luận có căn cứ: hồ sơ nào đã được xem xét, phần hỗ trợ nào sử dụng được, phần nào còn thiếu, ai được quyết định bước tiếp theo và quyết định đó còn phù hợp đến khi nào.

Phạm vi này bao gồm bảo hiểm nhân thọ và phi nhân thọ ở cấp độ phân tích nghiệp vụ. Tình huống chính sử dụng bảo hiểm tài sản để làm rõ số tiền và điều kiện tham gia. Khi áp dụng cho nhân thọ, phải thay cơ sở tính bằng quy tắc riêng của chương trình: cùng người được bảo hiểm, quyền lợi, số tiền rủi ro, các hồ sơ liên quan, đồng tiền và thời điểm quan sát. Không lấy công thức tài sản áp nguyên cho sinh mạng.

Đây không phải bài hướng dẫn lựa chọn nhà tái bảo hiểm, chào tái thực tế, xác định điều kiện thị trường hay tư vấn pháp lý. Việc phê duyệt đối tác, cấu trúc nhượng, thẩm quyền và cách hình thành cam kết phải do các chức năng chuyên môn xác nhận.

**Toàn bộ tên doanh nghiệp, mã hợp đồng, số tiền, ngưỡng, điều kiện, thời hạn và diễn biến tình huống dưới đây là giả lập.** Chúng không mô tả khẩu vị nhận bảo hiểm hoặc quy trình thật của các tổ chức được dẫn ở cuối bài.

### 1.1 Hai quan hệ cần giữ riêng

Một quan hệ là hợp đồng bảo hiểm gốc giữa doanh nghiệp bảo hiểm và khách hàng. Quan hệ khác là thu xếp tái bảo hiểm cho trách nhiệm của doanh nghiệp. Phản hồi của nhà tái không tự biến thành lời chấp nhận gửi khách hàng.

Điều 29 của Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, xác định doanh nghiệp bảo hiểm gốc vẫn chịu trách nhiệm với bên mua dù đã nhượng tái; nhà tái không thanh toán không cho phép trì hoãn nghĩa vụ gốc. Khoản 2–3 quy định riêng việc đóng phí và yêu cầu chi trả trực tiếp giữa khách hàng với nhà tái, có ngoại lệ theo thỏa thuận trong hợp đồng. [Đọc Điều 29 trên bản chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=18).

Hệ quả cho đặc tả: màn hình thu xếp tái bảo hiểm không được là nguồn tự động quyết định khoản chi trả của khách hàng. Màn hình giải quyết quyền lợi có thể cần đối chiếu tái bảo hiểm để quản lý thu hồi, nhưng vẫn phải bắt đầu từ hợp đồng gốc và sự kiện thuộc phạm vi của hợp đồng đó.

### 1.2 Hiểu nguồn tham khảo đúng giới hạn

Trong bài, **treaty** là chương trình tái bảo hiểm có phạm vi và cơ chế được thỏa thuận trước; **facultative** là thu xếp tùy ý cho rủi ro hoặc phần trách nhiệm riêng. Tên gọi không tự chứng minh hồ sơ đủ điều kiện tự động.

Các trang chuyên môn của [SCOR](https://www.scor.com/en/our-solutions/property-casualty/facultative-reinsurance) và [Munich Re](https://www.munichre.com/us-non-life/en/solutions/reinsurance/facultative-reinsurance.html) trình bày tái bảo hiểm tùy ý như giải pháp cho những rủi ro riêng cần năng lực hoặc cấu trúc ngoài phạm vi thông thường của treaty. Chúng cũng cho thấy có cấu trúc theo từng rủi ro, theo chương trình và các dạng kết hợp.

Vì vậy, sơ đồ trong bài là **mô hình thiết kế giả lập**, không phải bằng chứng rằng mọi trường hợp phải xin chấp thuận thủ công. Dự án phải lấy điều kiện và quy trình thực tế từ thỏa thuận đã được phê duyệt, thay vì suy ra từ tên sản phẩm hay tên đối tác.

## 2. Năm kết quả không được gộp thành “nhà tái đồng ý”

| Kết quả nhận được | Ý nghĩa có thể sử dụng | Điều không được suy diễn |
|---|---|---|
| Đã nhận hồ sơ | Bên nhận xác nhận đã nhận một gói xác định | Đã đánh giá rủi ro hoặc chấp nhận tham gia |
| Ý kiến chuyên môn | Góp ý về hồ sơ, điều kiện hoặc nhu cầu chứng cứ | Cam kết cung cấp năng lực |
| Chào điều kiện | Có đề nghị về phần nhận, phí, điều kiện và hiệu lực chào | Đã hoàn tất cơ chế giao kết tái bảo hiểm |
| Chấp thuận còn điều kiện tiên quyết | Có hướng đi nếu các điều kiện được thỏa mãn đúng thỏa thuận | Điều kiện tự hết chỉ vì đã tải tài liệu lên |
| Cam kết nhận tái được xác lập | Có bằng chứng đáp ứng cơ chế xác lập theo thỏa thuận áp dụng | Mọi phần rủi ro, mọi phiên bản hoặc mọi thời kỳ đều được hỗ trợ |

“Cam kết được xác lập” trong bài chỉ là tên trạng thái nghiệp vụ. Dự án phải định nghĩa bằng chứng nào đủ tạo trạng thái này: thỏa thuận ký, xác nhận điện tử, chấp nhận chào và thông báo, hay cơ chế khác được pháp chế và bộ phận tái bảo hiểm xác nhận. Không mặc định phải có cùng một chuỗi thao tác ở mọi hợp đồng.

Ví dụ, [Swiss Re mô tả nền tảng SwiftRe theo chuỗi submit–quote–bind](https://www.swissre.com/reinsurance/our-capabilities/property-casualty-re/facultative-coverage.html). Điểm rút ra cho mô hình là cần phân biệt các mốc nghiệp vụ; không phải cứ hệ thống có nút “quote” thì nút đó tạo cam kết.

### 2.1 Không dùng một trường cho nhiều kết luận

Thay cho một trường “trạng thái tái bảo hiểm”, nên phân biệt:

- Trạng thái gói gửi: nháp, được duyệt chia sẻ, đã gửi, đã nhận, bị thay thế.
- Trạng thái xem xét: đang chờ, yêu cầu thêm, có chào, không tham gia, đóng.
- Trạng thái điều kiện: chưa có bằng chứng, đã nhận bằng chứng, đang kiểm tra, đã đáp ứng, bị bác.
- Trạng thái phần tham gia: chưa phân bổ, dự kiến, đang giữ theo quy tắc, cam kết, giải phóng.
- Trạng thái quyết định bảo hiểm gốc: chưa quyết định, cần xét lại, được duyệt theo điều kiện, từ chối hoặc kết thúc.

Một yêu cầu có thể đã nhận chào nhưng vẫn đang chờ tài liệu. Một phần tham gia có thể đã từng cam kết nhưng phải được đánh giá lại khi đề nghị bảo hiểm thay đổi. Không xóa lịch sử để ép tất cả vào trạng thái hiện tại duy nhất.

## 3. Xác định đúng chủ thể và đơn vị rủi ro

Trong bảo hiểm con người, người đóng phí chưa chắc là người có sinh mạng được thẩm định. Trong bảo hiểm tài sản, người nộp hồ sơ chưa chắc là chủ sở hữu toàn bộ tài sản. Đặt sai chủ thể ở đầu gói gửi sẽ làm sai cả tổng mức, dữ liệu chia sẻ và điều kiện nhà tái đã xem xét.

| Vai trò | Cần thể hiện trong gói | Sai lầm cần chặn |
|---|---|---|
| Bên mua bảo hiểm | Định danh, tư cách đại diện, trách nhiệm khai báo và xác nhận | Gắn dữ liệu sức khỏe của bên mua cho người được bảo hiểm |
| Người được bảo hiểm hoặc chủ thể có quyền lợi được bảo vệ | Định danh, quyền lợi, người hoặc tài sản/phạm vi liên quan | Chỉ dùng tên thương mại hoặc địa chỉ liên hệ để xác định rủi ro |
| Người thụ hưởng hoặc bên được nhận tiền theo thỏa thuận | Vai trò, phạm vi quyền nhận, nguồn xác nhận nếu liên quan | Gán quyền ký thay bên mua chỉ vì được chỉ định nhận tiền |
| Doanh nghiệp bảo hiểm gốc | Đơn vị nhượng, đầu mối và người được phê duyệt quyết định | Để người tư vấn xác lập phần nhượng ngoài thẩm quyền |
| Nhà tái bảo hiểm | Đúng pháp nhân, đầu mối, phạm vi quyền và thỏa thuận sử dụng | Coi mọi đơn vị cùng tập đoàn có quyền nhận thay nhau |
| Môi giới tái bảo hiểm nếu có | Vai trò truyền tin, phạm vi ủy quyền và bằng chứng chuyển tiếp | Coi email “đang thu xếp” là cam kết của nhà tái |

Cần phân biệt **một rủi ro** với **một hồ sơ**. Một rủi ro có thể xuất hiện ở nhiều lần gửi, nhiều kênh hoặc nhiều hợp đồng. Ngược lại, một hợp đồng có thể chứa nhiều địa điểm, quyền lợi hoặc đơn vị rủi ro.

Đơn vị cần cộng gộp phải có định nghĩa: theo người, theo địa điểm, theo cụm cháy, theo sự kiện, theo quyền lợi hay theo nhóm kinh doanh. Không gộp hai kho vì cùng bên mua khi thỏa thuận tính theo rủi ro riêng; cũng không tách hai hồ sơ để né quy tắc cộng gộp cùng một sinh mạng.

## 4. Khi nào cần xin ý kiến hoặc chuyển thu xếp riêng?

Không chỉ trường hợp “số tiền lớn” mới cần chuyển. Một hồ sơ nhỏ hơn trần số tiền vẫn có thể nằm ngoài phạm vi tự động vì hoạt động, địa bàn, quyền lợi hoặc lịch sử.

Bảng dưới là khung câu hỏi dành cho BA. Quyết định cụ thể phải gắn với quy tắc đã được phê duyệt.

| Nhóm kiểm tra | Câu hỏi phải trả lời | Đầu ra cần ghi |
|---|---|---|
| Phạm vi chương trình | Đúng sản phẩm, loại rủi ro, địa bàn, thời kỳ không? | Điều khoản áp dụng và kết quả thuộc/không thuộc/chưa rõ |
| Năng lực theo rủi ro | Tổng mức cần nhận có vượt khả năng được dùng không? | Cơ sở tính, tập hồ sơ và phần thiếu |
| Giới hạn cộng gộp | Rủi ro đang góp vào nhóm tập trung nào? | Mã nhóm, ảnh chụp danh mục, số còn khả dụng |
| Điều kiện nhận tự động | Có trường hợp phải chuyển hoặc xin chấp thuận riêng không? | Lý do và tuyến xử lý |
| Phạm vi chuyên môn | Có yếu tố cần ý kiến chuyên biệt không? | Câu hỏi cụ thể và người chịu trách nhiệm |
| Điều kiện khác biệt | Đề nghị gốc có rộng hơn phần hỗ trợ hiện có không? | Bảng chênh lệch phạm vi |
| Thay đổi hồ sơ | Tăng số tiền, thêm quyền lợi, đổi địa điểm hoặc có thông tin mới? | Đánh giá tác động lên kết quả cũ |
| Điều kiện đối tác | Đối tác và thẩm quyền có còn được phép sử dụng không? | Kết quả kiểm tra đối tác tại thời điểm chốt |

Không tự sửa hồ sơ để làm biến mất lý do chuyển. Chẳng hạn, phát hiện giới hạn tự động bị vượt không có nghĩa hệ thống được tự giảm số tiền bảo hiểm khách hàng yêu cầu. Giảm số tiền là một phương án mới, cần đánh giá, giải thích và xác nhận theo quy trình bảo hiểm gốc.

“Không thuộc tự động” cũng không đồng nghĩa “phải từ chối khách hàng”. Có thể cần thu xếp riêng, xét mức giữ lại khác bởi đúng cấp, đề xuất phương án khác hoặc kết thúc nếu không có phương án được duyệt. Hệ thống nên nêu **lý do và việc tiếp theo**, không biến chuyển tuyến thành kết luận rủi ro cuối cùng.

## 5. Gói xin ý kiến phải là một ảnh chụp có thể đối chiếu

Một gói tốt trả lời được: “Xin ai xem xét điều gì, dựa trên bộ dữ kiện nào, cho phần trách nhiệm nào và cần phản hồi trước mốc nào?”

### 5.1 Các nhóm dữ liệu tối thiểu

| Nhóm | Ví dụ nội dung | Căn cứ cần lưu |
|---|---|---|
| Nhận diện gói | Mã vụ việc, lần gửi, phiên bản, người lập và người duyệt | Quan hệ với hồ sơ gốc, không chỉ tên tệp |
| Chủ thể và đối tượng | Đúng người được bảo hiểm, danh mục tài sản/địa điểm, quyền lợi | Nguồn định danh và nguồn phân vai |
| Phương án bảo hiểm gốc | Số tiền, giới hạn phụ, khấu trừ, điều khoản, thời kỳ, đồng tiền | Mã phiên bản điều kiện, không chỉ bản tóm tắt |
| Đánh giá đã có | Kết quả thẩm định, yếu tố chưa rõ, nhận xét chuyên môn | Người kết luận, ngày đánh giá, giới hạn sử dụng |
| Lịch sử liên quan | Hồ sơ cùng rủi ro, tổn thất, mức đang có và đang xử lý | Ngày quan sát, trạng thái, kiểm soát trùng |
| Phương án nhượng | Phần giữ lại, phần tự động được dùng, phần cần xin riêng | Cùng cơ sở so sánh, phân bổ theo quyền lợi nếu khác |
| Chứng cứ | Khảo sát, bảng kê, hồ sơ y khoa hoặc tài chính phù hợp | Danh mục tài liệu và phiên bản từng mục |
| Câu hỏi xin ý kiến | Hỏi về điều kiện, năng lực, ngoại lệ hay ý kiến chuyên môn? | Kết quả mong đợi và phạm vi trả lời |
| Quản lý phản hồi | Người nhận được phép, thời hạn, kênh và thông tin liên hệ | Mốc thời gian có múi giờ, quyền truy cập |
| Phê duyệt chia sẻ | Phạm vi đã được duyệt, thông tin cần che, căn cứ áp dụng | Ai duyệt và gói thực tế đã gửi |

Không đưa toàn bộ lịch sử sức khỏe vào gói chỉ vì đối tác có thể hỏi. Pháp chế và phụ trách dữ liệu cần xác nhận căn cứ, phạm vi chia sẻ và cách quản lý dữ liệu. Điều 20 nêu nghĩa vụ bảo mật thông tin khách hàng. [Nguồn chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=13).

### 5.2 Tệp giống tên không chứng minh cùng nội dung

Danh mục gói gửi cần chỉ ra:

- Tài liệu nào thuộc phiên bản này, tài liệu nào bị thay thế.
- Bản trả lời câu hỏi và phương án gốc tại đúng lần gửi.
- Phần nào được che khi chuyển ra ngoài và lý do.
- Bằng chứng gửi thành công và, nếu cơ chế yêu cầu, bằng chứng nhận.
- Cách liên kết phản hồi với đúng gói được đánh giá.

Nếu tệp khảo sát cùng tên được thay nội dung sau ngày gửi, phản hồi cũ vẫn gắn với bản đã gửi. Không để đường dẫn luôn mở “tệp mới nhất” trở thành bằng chứng rằng nhà tái đã đọc bản mới.

## 6. Đọc phản hồi theo từng phần, không chỉ đọc câu mở đầu

Một phản hồi có thể nhận một phần, từ chối một quyền lợi, thay khấu trừ, giới hạn thời kỳ hoặc yêu cầu làm rõ. BA cần biến các chi tiết đó thành đối tượng kiểm tra, không chỉ đính kèm email rồi đánh dấu hoàn tất.

| Thành phần phản hồi | Câu hỏi cần làm rõ |
|---|---|
| Mục đích | Ý kiến kỹ thuật, chào hay xác nhận theo cơ chế có giá trị cam kết? |
| Gói được xem xét | Mã hồ sơ, phiên bản điều kiện, danh mục chứng cứ nào? |
| Phần nhận | Số tiền hoặc tỷ lệ, cơ sở gross/net, từng quyền lợi hay từng lớp? |
| Phạm vi | Đối tượng, địa điểm, hiểm họa, lãnh thổ, loại trừ nào? |
| Thời kỳ | Ngày giờ bắt đầu/kết thúc; có khớp phương án gốc không? |
| Điều kiện | Điều kiện trước khi cam kết, trước phát hành, sau hiệu lực hay yêu cầu thông tin? |
| Giá và điều khoản | Cơ sở phí, điều kiện thanh toán, văn bản nào chi phối? |
| Hiệu lực chào | Hạn chấp nhận, mốc phải phát hành/thông báo, cách gia hạn? |
| Tư cách người trả lời | Có được xác nhận cho pháp nhân và phần tham gia đó không? |
| Kết quả xác lập | Cần hành động tiếp theo nào, ai thực hiện, bằng chứng nào chứng minh? |

### 6.1 Điều kiện có thời điểm hoàn thành khác nhau

Không cho một ô “đã bổ sung tài liệu” đóng mọi điều kiện:

1. **Điều kiện trước khi nhận tái:** chưa đáp ứng thì chưa tính phần đó là hỗ trợ đã xác lập.
2. **Điều kiện cần hoàn thành trước phát hành theo thỏa thuận:** phải kiểm tra ở cổng phát hành, không chỉ ở ngày thẩm định.
3. **Nghĩa vụ sau khi hiệu lực:** có đầu mối và hạn theo dõi; không coi nó đã hoàn tất tại ngày bàn giao.
4. **Yêu cầu làm rõ:** cần kết luận bên có thẩm quyền xem câu trả lời là đủ.
5. **Điều kiện không chấp nhận được đối với phương án gốc:** cần thương lượng hoặc phương án mới, không lặng lẽ đẩy sang khách hàng.

Phân loại dựa trên nội dung thỏa thuận, không dựa vào một từ tiếng Anh đơn lẻ. Nếu câu chữ chưa rõ, giữ “cần làm rõ” và chuyển người có thẩm quyền; không tự suy ra điều kiện đã được miễn.

### 6.2 Tách hạn phản hồi, hạn chào và thời kỳ bảo vệ

Giả sử trong mô hình giả lập:

- Mong nhận phản hồi trước 16:00 ngày 09/06, UTC+7.
- Chào có thể được chấp nhận đến 17:00 ngày 10/06, UTC+7.
- Hợp đồng dự kiến bắt đầu lúc 00:00 ngày 01/07.
- Thỏa thuận còn yêu cầu hoàn tất thông báo phát hành trước một mốc riêng.

Nhận phản hồi trễ mốc mong muốn không tự làm chào vô hiệu. Ngược lại, phản hồi đến đúng lịch công việc không chứng minh chào còn được phép chấp nhận tại lúc người có thẩm quyền bấm xác nhận. Cần lưu mốc thực tế và đối chiếu đúng quy tắc biên, gồm thời điểm bằng nhau có được tính hay không.

## 7. So sánh năng lực trên cùng cơ sở

### 7.1 Công thức chỉ dùng khi cấu trúc cho phép

Trong **mô hình tỷ lệ đơn giản giả lập**, mọi phần cùng chia sẻ một trách nhiệm gốc, cùng phạm vi, thời kỳ, đồng tiền và cơ sở số tiền:

    Phần thiếu = Số tiền cần bố trí
                 - phần giữ lại đã được duyệt
                 - phần tự động đủ điều kiện sử dụng
                 - phần tùy ý đã xác lập phù hợp

Công thức này không dùng để cộng các lớp vượt mức bồi thường như thể là các phần tỷ lệ ngang nhau. Một hợp đồng nhận lớp 10 tỷ vượt trên 5 tỷ không đồng nghĩa nhận 10 tỷ từ đồng tổn thất đầu tiên. Cần mô hình hóa điểm bắt đầu lớp, độ dày lớp, cơ sở tổn thất, số lần khôi phục nếu có và quy tắc cộng gộp tương ứng.

Ngay cả cấu trúc tỷ lệ cũng phải kiểm tra trùng: phần tự động và phần tùy ý có đang cùng tính cho một phần trách nhiệm không? Có giới hạn phụ hoặc loại trừ chỉ làm một quyền lợi thiếu hỗ trợ không? Số tổng đủ chưa chứng minh mọi dòng phạm vi đều đủ.

### 7.2 Bảng kiểm tra phải có chiều phạm vi

Ví dụ giả lập, phương án gốc cần bố trí 60 tỷ cho cháy và ngập, hai hiểm họa cùng nằm trong phạm vi đề nghị. Phần giữ lại 12 tỷ và phần tự động 28 tỷ đều đủ điều kiện trên cùng cơ sở; phần cần thu xếp thêm là 20 tỷ.

Nếu nhà tái A xác lập 12 tỷ **chỉ cháy**, nhà tái B xác lập 8 tỷ cho cả hai hiểm họa, thì:

| Chiều kiểm tra | Giữ lại | Tự động | A phù hợp | B phù hợp | Phần chưa bố trí |
|---|---:|---:|---:|---:|---:|
| Cháy, cùng cơ sở 60 tỷ | 12 | 28 | 12 | 8 | 0 |
| Ngập, cùng cơ sở phân bổ giả lập | 12 | 28 | 0 | 8 | 12 |

Bảng này minh họa đối chiếu phạm vi, không phải cách tính bồi thường ngập hoặc đề xuất cấu trúc nhượng thực tế. Nếu giới hạn phụ của ngập dùng một cơ sở khác, phải có bảng riêng do nghiệp vụ xác nhận, không tiếp tục dùng dòng 60 tỷ.

Không được hiển thị “đủ 60 tỷ, có thể nhận” bằng cách bỏ chữ **chỉ cháy**.

### 7.3 Tiền tệ và số đo không tương đương

Nếu giữ lại ghi bằng VND, chào bằng USD, phải lưu cơ sở chuyển đổi đã được phê duyệt, thời điểm tỷ giá và quy tắc kiểm tra lại. Không mặc định phần USD luôn đủ khi VND tăng.

Cũng không trộn:

- Số tiền bảo hiểm với tổn thất lớn nhất dự kiến.
- Tổng trách nhiệm gốc với phần trách nhiệm ròng.
- Hạn mức một rủi ro với hạn mức một sự kiện hoặc một năm.
- Năng lực dự kiến với năng lực đã xác lập.
- Năng lực thu xếp tái với hạn mức quyền lợi còn lại của khách hàng.

## 8. Luồng phối hợp và trách nhiệm bàn giao

```mermaid
flowchart TD
    A["Khóa phương án gốc và đơn vị rủi ro"] --> B["Kiểm tra phạm vi tự động và phần cần xin"]
    B --> C["Duyệt gói và quyền chia sẻ"]
    C --> D["Gửi gói có phiên bản"]
    D --> E["Ghi nhận phản hồi đúng gói"]
    E --> F{"Thiếu chứng cứ hoặc chưa rõ điều kiện?"}
    F -->|"Có"| G["Yêu cầu bổ sung hoặc làm rõ"]
    G --> D
    F -->|"Không"| H["Đối chiếu phần nhận và điều kiện"]
    H --> I{"Đủ hỗ trợ đúng phạm vi và thời kỳ?"}
    I -->|"Không"| J["Thu xếp tiếp hoặc trình phương án khác"]
    J --> H
    I -->|"Có"| K["Hoàn tất xác lập theo thỏa thuận"]
    K --> L["Kiểm tra lại phiên bản và bàn giao"]
    L --> M["Người có thẩm quyền xét bảo hiểm gốc"]
```

Sơ đồ có 13 nút. Nhánh “thu xếp tiếp” có thể dẫn tới kết thúc hồ sơ nếu không tìm được phương án được duyệt; vòng lặp không có nghĩa phải chờ vô hạn.

| Công việc | Đầu mối chịu trách nhiệm trong mô hình | Đầu ra không được thiếu |
|---|---|---|
| Xác định nhu cầu nhận bảo hiểm | Thẩm định gốc | Phương án và câu hỏi chuyển tái |
| Chuẩn bị, gửi và theo dõi thu xếp | Chuyên viên tái bảo hiểm | Gói, danh sách đối tác, bằng chứng gửi và phản hồi |
| Xác nhận điều kiện chuyên môn | Đúng chức năng thẩm định/chuyên gia | Kết luận trên phiên bản chứng cứ xác định |
| Phê duyệt sử dụng đối tác và thỏa thuận | Chức năng được phân quyền | Phạm vi và thời hạn quyền |
| Xác lập phần nhận tái | Người có thẩm quyền của các bên theo cơ chế áp dụng | Cam kết và điều kiện còn phải theo dõi |
| Quyết định bảo hiểm gốc | Cấp có thẩm quyền của doanh nghiệp bảo hiểm | Quyết định, điều kiện và phạm vi được duyệt |
| Đề nghị phương án với khách hàng | Bộ phận được giao giao tiếp | Tài liệu phù hợp và dấu vết xác nhận |
| Phát hành | Đơn vị phát hành | Đối chiếu cuối phương án, bằng chứng và điều kiện hiệu lực |

Đừng dùng việc nhà tái trả lời để tự nâng quyền người thẩm định gốc. Hai cấp thẩm quyền có mục đích khác nhau: một bên xác lập phần tái, bên kia quyết định nghĩa vụ bảo hiểm gốc.

Trước khi đóng bước phối hợp, cần phân biệt “đã chuẩn bị bản bàn giao”, “đã chuyển thành công”, “bên nhận đã nhận trách nhiệm” và “bên nhận đã có quyết định”. Không tự ghi mã biên nhận cho một tác vụ còn thất bại.

## 9. Ví dụ hoàn chỉnh: đủ tổng số tiền nhưng chưa đủ căn cứ chấp nhận

### 9.1 Dữ kiện và quy tắc giả lập

Tình huống này độc lập với bảng minh họa cháy/ngập ở mục 7.2. Mọi khoản dưới đây tính bằng **tỷ VND** và cùng chia sẻ trách nhiệm trên cơ sở tỷ lệ đơn giản của ví dụ; không có lớp vượt mức bồi thường.

Doanh nghiệp bảo hiểm gốc **Sao Việt Mẫu** đang xem hồ sơ **APP-910**:

| Thành phần | Dữ kiện đã được xác định |
|---|---|
| Bên mua | Công ty Minh An Mẫu, đơn vị thuê và vận hành kho |
| Người được bảo hiểm | Công ty Kho vận Sông Lam Mẫu, chủ sở hữu tài sản trong danh mục |
| Bên dự kiến nhận tiền theo thỏa thuận | Ngân hàng Hồng Hà Mẫu trong phạm vi quyền được ghi tại điều khoản dự kiến; chưa được suy ra là đại diện ký thay |
| Tài sản | Kho A: 40; kho B: 20; không trùng giữa hai bảng kê |
| Đơn vị rủi ro | R910: hai kho thuộc một đơn vị để kiểm tra năng lực theo kết luận chuyên môn giả lập |
| Đề nghị gốc | G3; số tiền 60; phạm vi cháy, nổ theo điều kiện D3 |
| Khấu trừ bảo hiểm gốc | 0,2 mỗi sự kiện theo D3; không phải phần giữ lại của doanh nghiệp bảo hiểm |
| Thời kỳ đề nghị | Từ 00:00 ngày 01/07/2027 đến trước 00:00 ngày 01/07/2028, UTC+7 |
| Phần giữ lại đã được duyệt | 12 theo quyết định RET-910/01 |
| Phần tự động đủ điều kiện | 28 theo kiểm tra TP27-v2/CHK910; không trùng với phần tùy ý |
| Phần cần thu xếp tùy ý | 60 − 12 − 28 = 20 |
| Hồ sơ chuyên môn | Danh mục tài sản S3; khảo sát ban đầu SUR1; câu trả lời thẩm định Q3 |
| Phạm vi phê duyệt riêng | Cấp TBR-01 được xác lập phần nhượng; cấp UW-02 quyết định bảo hiểm gốc |

Trong quy tắc giả lập, việc xác lập nhận tái trước phát hành được phép khi: có chào cuối cùng đúng gói; điều kiện tiên quyết đã được xác nhận hoàn thành; TBR-01 chấp nhận trong hạn; có thông điệp xác nhận theo cơ chế đã thỏa thuận. Số hợp đồng gốc phải được thông báo trong hai ngày làm việc sau phát hành. Nghĩa vụ sau phát hành này được theo dõi riêng, không phải bằng chứng rằng hợp đồng gốc đã được phát hành.

Tất cả thỏa thuận trong ca chính đều dùng VND, cùng phạm vi D3 và cùng thời kỳ đề nghị. Không có quyền lợi hoặc giới hạn phụ cần tính trên cơ sở khác. Nếu một trong các giả định này thay đổi, bảng cộng số tiền phải được đánh giá lại.

### 9.2 Diễn biến và ý nghĩa đúng của từng mốc

| Mốc năm 2027, UTC+7 | Điều đã xảy ra trong kịch bản | Kết luận được phép |
|---|---|---|
| 03/06 | Chuyên viên lập gói PACK910-G3-E1; danh mục chứng cứ MAN910/1 | Có một bộ gửi xác định, chưa có phần tùy ý được xác lập |
| 04/06 | Nhà tái A gửi A-O1: đề nghị nhận 12, còn điều kiện xác minh thông tin khảo sát | Có chào có điều kiện, chưa tính 12 là phần đã thu xếp xong |
| 05/06 | Nhà tái B gửi B-O1: chào 8; chưa có chấp nhận và xác nhận theo cơ chế giả lập | Có chào 8, chưa phải cam kết 8 |
| 06/06 | Nhận bản khảo sát bổ sung SUR2; người thẩm định xác nhận đã làm rõ điểm còn thiếu | Điều kiện chuyên môn đã có kết luận; chưa chứng minh nhà tái đã xem SUR2 |
| 06/06 | PACK910-G3-E2/MAN910/2 được duyệt, chuyển cho A và B; có biên nhận | Gói chứng cứ đã đổi E1 → E2; G3/D3 chưa đổi |
| 07/06 | A-O2 nhận 12 và B-O2 nhận 8, đều ghi G3/E2, cùng D3, không còn điều kiện tiên quyết mở | Có hai chào cuối cùng phù hợp, còn phải hoàn tất bước xác lập |
| 07/06, 10:05 và 11:40 | TBR-01 chấp nhận trong hạn; nhận A-C2 và B-C2 theo cơ chế quy định | Phần tùy ý 12 + 8 = 20 được xác lập cho phạm vi đã nêu |
| 08/06 | Bộ phận tái bảo hiểm chốt HANDOFF-910/02, bên UW-02 xác nhận đã nhận bản bàn giao | Hoàn tất chuyển trách nhiệm; chưa suy ra UW-02 đã quyết định bảo hiểm gốc |

Chào A-O2 và B-O2 trong ví dụ đều cho phép chấp nhận đến hết 17:00 ngày 10/06/2027, UTC+7. Các bằng chứng ngày 07/06 đáp ứng mốc đó. Việc hết hạn chào sau khi đã xác lập hợp lệ không tự hủy phần đã xác lập; phải đọc điều kiện của cam kết, không dùng nhầm đồng hồ của chào để đổi trạng thái cam kết.

### 9.3 Phân tích trước và sau khi bổ sung

Tại cuối ngày 05/06:

- Đề nghị gốc là 60.
- Giữ lại đã duyệt là 12; phần tự động đủ điều kiện là 28.
- Có hai chào 12 và 8, nhưng chưa hoàn thành cơ chế xác lập.
- Phần tùy ý **đã xác lập** là 0; phần còn phải thu xếp theo cổng giả lập là 20.
- Không thể lập kết luận “đủ tái” chỉ vì tổng các con số xuất hiện trong email bằng 60.

Tại cuối ngày 07/06, sau khi có A-C2 và B-C2:

| Thành phần phân bổ | Số tiền | Trạng thái | Căn cứ |
|---|---:|---|---|
| Giữ lại | 12 | Được duyệt dùng cho R910/G3 | RET-910/01 |
| Tái tự động | 28 | Kiểm tra phù hợp đã hoàn tất | TP27-v2/CHK910 |
| Tái tùy ý A | 12 | Xác lập đúng G3/E2/D3 | A-O2, chấp nhận TBR-01 và A-C2 |
| Tái tùy ý B | 8 | Xác lập đúng G3/E2/D3 | B-O2, chấp nhận TBR-01 và B-C2 |
| Tổng bố trí | 60 | Đủ trên cơ sở của ca chính | 12 + 28 + 12 + 8 |
| Phần thiếu | 0 | Không còn thiếu về phân bổ đã kiểm tra | 60 − 60 |

Phần A chiếm 20% của 60; phần B chiếm 8/60, xấp xỉ 13,3333%. Trong ca này, **số tiền VND là cơ sở chính**; tỷ lệ chỉ để giải thích. Không làm tròn B thành 13% rồi coi phần bố trí vẫn đúng 8. Nếu thỏa thuận thực tế lấy tỷ lệ làm cơ sở, phải áp dụng quy tắc làm tròn được xác nhận cho cấu trúc đó.

### 9.4 Bản bàn giao đã điền, không phải biểu mẫu trống

Các mã bằng chứng dưới đây là dữ kiện giả lập đã tồn tại trong diễn biến, không phải yêu cầu hệ thống tự tạo bằng chứng ngoài thực tế.

| Thành phần HANDOFF-910/02 | Giá trị và kết luận đã chốt ngày 08/06 |
|---|---|
| Chủ thể/rủi ro | APP-910; bên mua Minh An Mẫu; người được bảo hiểm Kho vận Sông Lam Mẫu; R910 |
| Phiên bản bảo hiểm gốc | G3; D3; S3; 60 tỷ VND; cháy, nổ; thời kỳ 01/07/2027–01/07/2028 theo mốc đã nêu |
| Chứng cứ đã gửi và được phản hồi | PACK910-G3-E2; MAN910/2 gồm S3, Q3, SUR2 và D3; A-O2/B-O2 cùng dẫn gói E2 |
| Giữ lại và phần tự động | 12 theo RET-910/01; 28 theo TP27-v2/CHK910 |
| Phần tùy ý | A: 12 theo A-C2; B: 8 theo B-C2; không chồng phần |
| Điều kiện trước xác lập | Điểm khảo sát được chuyên viên xác nhận, A/B trả chào mới E2; không còn mục tiên quyết mở |
| Hiệu lực chào và xác lập | Chấp nhận ngày 07/06 trong hạn 10/06 17:00 UTC+7, đúng TBR-01 và cơ chế giả lập |
| Nghĩa vụ còn theo dõi | Thông báo số hợp đồng trong hai ngày làm việc sau phát hành, đầu mối RI-OPS-01 |
| Kết quả so sánh | Đủ 60, phần thiếu 0 trên cùng cơ sở và phạm vi |
| Bộ căn cứ phải khớp khi chốt | APP-910/R910; G3/D3/S3; PACK910-G3-E2/MAN910/2; RET-910/01; TP27-v2/CHK910; A-C2/B-C2; đúng phạm vi quyền TBR-01 và UW-02 tại hành động tương ứng |
| Bằng chứng chuyển bước | HANDOFF-910/02 đã gửi; UW-RCV-910/02 xác nhận bên UW-02 đã nhận |
| Kết luận của bước tái | Đủ đầu vào thu xếp để UW-02 xem quyết định bảo hiểm gốc G3 |
| Việc chưa được chứng minh | Chưa có quyết định cuối UW-02, xác nhận cuối của bên mua, kết quả thu phí và hợp đồng phát hành trong dữ kiện ca |
| Kiểm tra lại khi dùng | Nếu G3, E2, D3, thẩm quyền hoặc phạm vi đã thay đổi, chuyển đánh giá tác động trước khi tái sử dụng |

Điểm kết thúc đúng của ca là **đã bàn giao đủ đầu vào về tái bảo hiểm**, không phải “khách hàng đã được bảo vệ 60 tỷ từ ngày 08/06”. Ngày bắt đầu đề nghị vẫn là 01/07 và các điều kiện của bảo hiểm gốc phải được xử lý đúng quy trình.

Trước khi ghi kết luận bàn giao, phải đối chiếu bộ căn cứ vừa kiểm tra với phiên bản hiện hành và phạm vi quyền còn sử dụng được. Nếu G4, gói chứng cứ mới hoặc thay đổi năng lực xuất hiện giữa lúc kiểm tra và chốt, giữ kết quả G3 dưới đúng lịch sử và yêu cầu đánh giá tác động; không công bố rằng nó đã xét dữ kiện mới. Trong ca chính, UW-RCV-910/02 chứng minh bên nhận đã tiếp nhận HANDOFF-910/02, không chứng minh một lần cập nhật sau đó hoặc quyết định bảo hiểm gốc.

### 9.5 Ba quyết định thiết kế và lý do lựa chọn

**Quyết định 1: tách mã gói chứng cứ khỏi phiên bản phương án.** SUR2 làm thay đổi căn cứ xem xét, nhưng không thay đổi G3/D3 trong ca. Hai chiều phiên bản giúp chỉ ra vì sao phải có phản hồi E2 mà không bịa rằng khách hàng đã chọn một sản phẩm mới.

**Quyết định 2: lưu từng phần tham gia cùng cơ sở và trạng thái.** Chỉ một tổng “20 tỷ được chào” không cho biết A còn điều kiện và B chưa được chấp nhận. Dòng phân bổ cần chỉ ra số tiền đã xác lập dùng được tại thời điểm kiểm tra, đồng thời vẫn giữ chào cũ để truy vết.

**Quyết định 3: cổng bàn giao không tự phát hành.** Bằng chứng RI đủ chỉ giải quyết một nhóm điều kiện nội bộ. Giữ cổng bảo hiểm gốc riêng tránh việc phản hồi đối tác thay thế xác nhận khách hàng, quyết định có thẩm quyền hoặc điều kiện hiệu lực.

### 9.6 Các nhánh ngoại lệ cần được nghiệm thu

1. **A-C2 đến cho E1 chứ không phải E2:** giữ phản hồi, gắn đúng gói; yêu cầu tái xác nhận ảnh hưởng. Không sửa mã gói trong phản hồi để làm khớp.
2. **B chỉ nhận 6 thay vì 8:** phần bố trí là 12 + 28 + 12 + 6 = 58; còn thiếu 2. Cần thu xếp tiếp hoặc trình phương án mới; không tự tăng phần giữ lại.
3. **Khách hàng tăng số tiền lên 66 sau bàn giao:** tạo G4, đánh giá phần tự động/giữ lại/phần tùy ý và phạm vi cam kết. Không lấy kết luận G3/60 để duyệt G4/66.
4. **TBR-01 không còn quyền lúc chấp nhận:** chuyển kiểm tra thẩm quyền và cách khắc phục; không hợp thức hóa bằng cách lấy ngày tạo chào làm ngày quyết định.
5. **Gửi HANDOFF-910/02 thất bại hoặc chưa rõ kết quả:** nếu biết chắc chưa gửi thành công thì giữ chuẩn bị xong/chờ chuyển lại; nếu mất phản hồi thì ghi cần đối soát, không kết luận đã nhận hoặc chắc chắn thất bại. Thử lại cùng mã và cùng nội dung phải đối chiếu kết quả đã có, không tạo thêm phần nhượng hay biên nhận giả. Nếu cần sửa nội dung, lập bản mới và giữ quan hệ với bản cũ.

### 9.7 Tiêu chí chấp nhận Given–When–Then cho ca chính

| Mã | Given — dữ kiện đã có | When — hành động | Then — kết quả cần thấy |
|---|---|---|---|
| AC01 | A-O1 còn điều kiện, B-O1 chưa hoàn tất xác lập | Tính phần tùy ý cuối 05/06 | Không dùng 12 + 8 như phần đã xác lập; hiện phần còn phải thu xếp 20 |
| AC02 | Có SUR2 nhưng phản hồi đang dẫn E1 | Người dùng đề nghị đóng điều kiện | Yêu cầu kết luận trên đúng gói, không đổi liên kết phản hồi cũ |
| AC03 | A-C2/B-C2 đúng G3/E2/D3, đúng thẩm quyền và thời kỳ | Đối chiếu phân bổ cuối 07/06 | Ghi 12 + 28 + 12 + 8 = 60, thiếu 0, kèm căn cứ từng phần |
| AC04 | B chỉ xác lập 6 trong biến thể độc lập | Kiểm tra mức bố trí | Hiện 58 và phần thiếu 2; chặn kết luận đủ theo quy tắc ca |
| AC05 | G4/66 được chốt sau HANDOFF G3/60 | Đơn vị bảo hiểm gốc dùng bản bàn giao cũ | Báo sai phiên bản và yêu cầu đánh giá tác động |
| AC06 | Hành động gửi lại mang cùng mã bản bàn giao, cùng nội dung | Nhận xác nhận lặp | Cập nhật một lần gửi/nhận hợp lệ, không tăng số tiền hoặc sinh phần nhượng thứ hai |
| AC07 | TBR-01 hết quyền trước lúc chấp nhận trong biến thể | Yêu cầu xác lập phần tái | Không ghi hoàn thành dựa trên quyền tại ngày lập chào; chuyển đúng cấp |
| AC08 | Đã có UW-RCV-910/02 nhưng chưa có quyết định gốc và phát hành | Hiển thị kết quả ca | Ghi đã bàn giao đầu vào tái, không ghi hợp đồng gốc đã có hiệu lực |
| AC09 | Kết quả kiểm tra dựa trên G3/E2, nhưng G4 hoặc bộ căn cứ liên quan đã đổi trước lúc chốt | Ghi kết luận bàn giao cho hồ sơ hiện hành | Không dùng kết quả G3 như kết quả G4; giữ căn cứ cũ, chặn công bố đủ trên bản mới và giao đánh giá tác động cho đúng cấp |

## 10. Bổ sung, yêu cầu trùng và nhiều hồ sơ cùng dùng năng lực

### 10.1 Bổ sung phải khép đúng câu hỏi

Mỗi yêu cầu bổ sung nên có mã, mục cần làm rõ, người có thể cung cấp, ngày cần nhận, tài liệu phù hợp và người được kết luận. Một tệp mới có thể trả lời một phần của nhiều câu hỏi; một câu hỏi có thể cần nhiều tài liệu.

Luồng cần giữ riêng:

- Đã nhận được tệp.
- Đã kiểm tra đúng người, đúng tài sản hoặc đúng phiên bản.
- Đã đánh giá đủ trả lời câu hỏi chuyên môn.
- Đã gửi phần bổ sung cần thiết cho bên tái.
- Đã được bên có thẩm quyền xác nhận điều kiện liên quan được đáp ứng.

Không để nhân viên tiếp nhận tự đóng điều kiện kỹ thuật của nhà tái chỉ bằng dấu “tài liệu hợp lệ”. Nếu bổ sung làm rủi ro khác đi, cần xác định gói nào bị thay thế và bên nào phải phản hồi lại.

### 10.2 Phân biệt bốn loại trùng

| Hiện tượng | Cách nhận diện nghiệp vụ | Cách xử lý cần thiết |
|---|---|---|
| Gửi lại cùng thông điệp | Cùng mã gửi, cùng nội dung, cùng đích | Ghi nhận lần giao nhận; không tạo yêu cầu hoặc phần tham gia mới |
| Hai kênh cùng xin cho một rủi ro | Khác mã vụ việc nhưng cùng ý định/phương án/rủi ro | Cảnh báo điều phối, chỉ định đầu mối, giữ lịch sử hai kênh |
| Gói bổ sung | Cùng vụ việc, có chứng cứ hoặc câu trả lời mới | Tạo phiên bản gói; liên kết điều kiện và phản hồi, không coi là nhu cầu mới độc lập |
| Hai nhu cầu hợp lệ dùng chung giới hạn | Hai hồ sơ khác nhau nhưng cùng người/nhóm rủi ro theo thỏa thuận | Giữ hai hồ sơ; tính cộng gộp theo quy tắc, không tự gộp thành một hợp đồng |

Một khách hàng có nhiều hợp đồng không tự là gửi trùng. Một tài sản xuất hiện ở hai bảng kê cũng chưa đủ kết luận cùng quyền lợi hoặc cùng trách nhiệm. Cần kết quả phân giải của nghiệp vụ trước khi loại khỏi tổng mức.

### 10.3 Giữ năng lực không đồng nghĩa cam kết nhận tái

Nếu có cơ chế giữ chỗ trong chương trình thực tế, phải làm rõ:

- Giữ cho đối tượng, hồ sơ, quyền lợi và phiên bản nào.
- Giữ số tiền theo cơ sở nào, còn hiệu lực đến khi nào.
- Ai có quyền tạo, tăng, gia hạn, chuyển sang cam kết hoặc giải phóng.
- Trạng thái nào được tính vào năng lực khả dụng.
- Gửi trùng và thử lại có dùng cùng khóa nghiệp vụ không.
- Khi thay phiên bản, phần cũ được thay thế, điều chỉnh hay giải phóng ở mốc nào.

Một chào thị trường không mặc nhiên giữ năng lực cho doanh nghiệp. Trên giao diện phải phân biệt **khả năng có thể xin**, **giữ chỗ được xác nhận** và **phần đã cam kết**.

Ví dụ giả lập về một quỹ năng lực nội bộ riêng, không cộng vào ca APP-910: trần 30, đã cam kết 18, đang giữ hợp lệ cho X là 7. Còn khả dụng là 30 − 18 − 7 = 5. Hồ sơ Y xin giữ 6 phải chờ, giảm theo phương án được duyệt hoặc chuyển cấp; không thể chỉ trừ phần cam kết rồi cho rằng còn 12. Gửi lại yêu cầu X không tạo lần giữ 7 thứ hai.

### 10.4 Kiểm soát hai hồ sơ chốt cùng lúc

Nếu hai hồ sơ cùng đọc số còn khả dụng là 5 và mỗi hồ sơ xin 4, kiểm tra độc lập trước khi ghi có thể cùng cho qua. Nghiệp vụ cần yêu cầu kết quả cuối không vượt trần, không nhất thiết áp đặt một công nghệ khóa cụ thể.

Tại lúc chốt, cần kiểm tra lại phiên bản nguồn và mức đang giữ/cam kết. Một giao dịch phải được xử lý sau hoặc đánh giá lại khi ảnh chụp không còn đúng. Nếu hệ thống chưa xác định được lần ghi thành công, trạng thái phải là “cần đối soát”, không được tạo lần giữ mới để bù cho việc chưa nhận phản hồi.

## 11. Thay đổi, phản hồi muộn và cổng phát hành

### 11.1 Thay đổi nào cần đánh giá tác động?

Không dùng quy tắc “chỉ đổi số tiền mới phải xin lại”. Những thay đổi sau có thể ảnh hưởng phạm vi đã được xem xét:

- Tăng hoặc giảm số tiền, thay cơ sở giá trị, thay nhóm quyền lợi.
- Đổi người được bảo hiểm, đối tượng tài sản, địa điểm hoặc hoạt động.
- Thêm quyền lợi, mở rộng phạm vi, hạ khấu trừ, sửa giới hạn phụ.
- Dời ngày bắt đầu, kéo dài thời kỳ hoặc thay đồng tiền.
- Có kết quả y khoa, khảo sát, tài chính hoặc lịch sử tổn thất mới.
- Thay đổi khác biệt đã làm cơ sở cho chào hoặc miễn điều kiện.
- Đối tác, thẩm quyền, chương trình hoặc giới hạn sử dụng thay đổi.

Đầu ra đánh giá tác động có thể là “không ảnh hưởng phần X, có căn cứ và người duyệt”, “cần xác nhận lại A”, “cần gói mới cho cả A/B” hoặc “phương án không còn dùng được”. Không phải mọi thay đổi đều buộc gửi lại toàn bộ, nhưng không được tự coi mọi thay đổi là không trọng yếu.

### 11.2 Phản hồi đến muộn không được thay lời khai hiện tại

Phản hồi cho G2 nhận khi hồ sơ đã ở G3 phải được lưu đúng G2. Người dùng có thể xem lịch sử và đánh giá khả năng dùng lại, nhưng muốn dùng cho G3 phải có kết luận phù hợp từ đúng cấp.

Nếu phản hồi có dữ kiện mới quan trọng, tạo việc xem xét ảnh hưởng lên hồ sơ đang xử lý hoặc hợp đồng đã phát hành. Không sửa ngày hiệu lực hợp đồng gốc hoặc sửa ngầm kết luận cũ để làm quá trình trông liên tục.

### 11.3 Cổng phát hành phải đọc đúng trạng thái đã chốt

Trong mô hình có yêu cầu bố trí tái trước chấp nhận, đặc tả cổng phát hành nên kiểm tra:

1. Đúng bản quyết định bảo hiểm gốc và phương án cuối.
2. Đúng bằng chứng xác lập phần tái hoặc ngoại lệ đã được đúng cấp phê duyệt theo chính sách thực tế.
3. Phạm vi, thời kỳ, tiền tệ và phần trách nhiệm không có khoảng trống chưa được xử lý.
4. Các điều kiện phải xong trước phát hành đã có kết luận.
5. Dữ kiện trọng yếu không đổi từ lúc kiểm tra tới lúc chốt.
6. Khách hàng đã được cung cấp và xác nhận đúng điều kiện cần thiết của phương án gốc.
7. Các điều kiện phí, chứng từ và thời điểm hiệu lực của bảo hiểm gốc được đáp ứng theo quy tắc riêng.
8. Có chủ sở hữu cho nghĩa vụ phải làm sau phát hành.

Khi có khoảng trống, hệ thống không tự cho phát hành chỉ vì kinh doanh đã hẹn khách hàng. Cũng không tự làm hợp đồng đã có hiệu lực mất hiệu lực vì phát hiện lỗi nội bộ sau đó. Sai sót sau phát hành cần xử lý theo hợp đồng và pháp luật bởi chức năng có thẩm quyền.

## 12. Nối với giải quyết quyền lợi và thu hồi tái bảo hiểm

Để giải quyết một sự kiện, cần dựng lại hai bức tranh riêng:

- **Bảo hiểm gốc:** phiên bản có hiệu lực tại ngày giờ xảy ra sự kiện, quyền lợi, đối tượng, loại trừ, khấu trừ, giới hạn và số tiền còn được chi trả.
- **Tái bảo hiểm:** thỏa thuận/phần nhượng phù hợp cho trách nhiệm đó, cơ sở theo dõi, thời kỳ, điều kiện thông báo và dữ liệu thu hồi theo quy trình riêng.

Không dùng ngày nhận hồ sơ yêu cầu thay ngày xảy ra sự kiện để chọn phiên bản quyền lợi. Không dùng bản sửa mới nhất của chương trình tái để diễn giải lại hợp đồng gốc cũ.

### 12.1 Ví dụ độc lập về hạn mức chung

Ví dụ giả lập, đơn vị triệu VND:

- Quyền lợi H của hợp đồng gốc áp dụng tại ngày sự kiện có hạn mức năm 500.
- Đã trả cho các yêu cầu khác là 150.
- Đang giữ hợp lệ cho yêu cầu C1 là 100; đó là giữ chỗ, chưa phải số đã trả.
- Yêu cầu C2 có tổn thất đủ điều kiện trước khấu trừ là 300; khấu trừ cố định 20 mỗi sự kiện; không có đồng chi trả hoặc giới hạn khác trong ví dụ.
- Chính sách phân bổ giả lập: số đang giữ hợp lệ phải trừ khỏi mức còn khả dụng cho hồ sơ khác; chi trả C2 không được vượt số khả dụng tại lúc chốt.

Tính trước ràng buộc hạn mức: 300 − 20 = 280. Mức còn khả dụng cho C2: 500 − 150 − 100 = 250. Số có thể phân bổ cho C2 theo dữ kiện là min(280, 250) = 250, không phải 280.

Nếu nhận lại bộ bổ sung của C1, không tạo giữ chỗ 100 lần nữa. Nếu C1 được chốt trả 80 và giải phóng 20, phải chuyển giữ chỗ sang số đã trả một cách nhất quán; không vừa giữ 100 vừa cộng thêm 80 đã trả cho cùng phần trách nhiệm. C2 có thể được xem xét tiếp theo đúng quy trình, không tự nâng khoản đã quyết định mà thiếu hồ sơ và thẩm quyền.

Những số này không cho biết nhà tái sẽ hoàn lại bao nhiêu. Muốn tính phần thu hồi, phải áp dụng thỏa thuận tái tương ứng. **Tỷ lệ nhượng không phải tỷ lệ cắt quyền lợi của khách hàng.**

### 12.2 Hồ sơ bổ sung và yêu cầu trùng cần liên kết hai luồng

Khi một yêu cầu quyền lợi bị gửi lại, bộ phận bồi thường phải phân giải trùng theo quy trình sản phẩm. Khi gửi thông báo/đòi thu hồi tái tương ứng, cần kế thừa mã trách nhiệm và các phiên bản đã xác định, tránh thu hồi hai lần cho cùng một khoản.

Nếu bổ sung làm thay đổi giá trị tổn thất, giữ cả phiên bản số liệu cũ và mới cùng lý do. Đã nhận chứng từ, đã duyệt quyền lợi, đã trả khách hàng và đã thu hồi từ nhà tái là bốn mốc khác nhau. Chênh lệch hoặc tranh chấp ở luồng thu hồi không được tự biến thành kết luận khách hàng không có quyền lợi.

## 13. Dữ liệu và màn hình để người xử lý không hiểu sai

### 13.1 Mô hình quan hệ nghiệp vụ tối thiểu

| Đối tượng | Mục đích | Quan hệ cần giữ |
|---|---|---|
| Hồ sơ bảo hiểm gốc | Ý định tham gia và chủ thể | Có nhiều phương án theo thời gian |
| Phương án gốc | Điều kiện, số tiền, thời kỳ và phiên bản | Dẫn tới gói chứng cứ và kết quả thẩm định |
| Vụ việc xin ý kiến | Điều phối một nhu cầu chuyển tái | Có thể có nhiều đối tác và nhiều lần gửi |
| Gói gửi | Ảnh chụp thông tin đã chuyển | Có danh mục tài liệu; không bị sửa ngầm |
| Yêu cầu bổ sung/điều kiện | Theo dõi việc còn mở | Liên kết gói, câu hỏi, chứng cứ và người kết luận |
| Phản hồi/chào | Ghi đúng nội dung và thời hạn | Dẫn gói được xem xét, không tự đi theo “mới nhất” |
| Phần tham gia | Số tiền/tỷ lệ/lớp và trạng thái | Dẫn căn cứ xác lập, phạm vi và thỏa thuận |
| Phân bổ năng lực | Giữ hoặc sử dụng theo cơ chế thực tế | Có khóa rủi ro, phiên bản và lịch sử thay đổi |
| Bản bàn giao | Kết luận đã chốt và người nhận | Khóa bộ căn cứ; ghi cả phần còn mở |
| Quyết định gốc | Quyết định thuộc trách nhiệm doanh nghiệp bảo hiểm | Không thay bằng phản hồi tái |
| Nghĩa vụ sau phát hành | Theo dõi thông báo hoặc điều kiện đúng hạn | Liên kết hợp đồng phát hành và chủ sở hữu |

Đây là mô hình khái niệm, không bắt buộc tạo đúng số bảng dữ liệu. Khi thiết kế chi tiết có thể chia hoặc gộp đối tượng, nhưng không được đánh mất các phân biệt về trách nhiệm và thời gian.

### 13.2 Bảng điều phối nên ưu tiên “còn thiếu gì?”

Mỗi dòng nên cho thấy:

- Rủi ro và phương án đang xét, người chịu trách nhiệm.
- Phần cần bố trí, phần đã xác lập phù hợp và phần thiếu.
- Điều kiện chặn, người đang giữ việc và mốc cần xử lý.
- Chào nào sắp hết hạn chấp nhận nhưng chưa được xác lập.
- Phản hồi nào dẫn phiên bản cũ.
- Bản bàn giao đã chuyển hay còn chờ xác nhận.
- Nghĩa vụ nào còn mở sau phát hành.

Không nên đặt nút “duyệt nhận” cạnh một đèn xanh chỉ biểu thị “đã gửi”. Các nhãn như “được chào 20”, “đã xác lập 12”, “còn thiếu 8” có giá trị hơn màu xanh không giải thích.

Người tư vấn có thể chỉ cần biết hồ sơ cần thêm thông tin nào và khi nào có phương án; không mặc định cần xem phí tái, toàn bộ báo cáo y khoa hoặc lý do nội bộ của mọi nhà tái. Phân quyền theo công việc và dữ liệu, không chỉ theo khả năng mở màn hình.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong yêu cầu nghiệp vụ |
|---|---|---|
| Coi “đã nhận” là “đã nhận tái” | Bỏ qua phần năng lực chưa có cam kết | Tách mốc giao nhận, đánh giá, chào và xác lập |
| Cộng chào có điều kiện vào phần đã bố trí | Quyết định trên bằng chứng chưa đủ | Phân loại điều kiện và người được đóng; cộng đúng trạng thái |
| Dùng chào cho bản cũ vì số tiền không đổi | Không phản ánh thông tin rủi ro mới | Liên kết gói chứng cứ và đánh giá tác động phiên bản |
| Cộng các lớp vượt mức như phần tỷ lệ | Tạo năng lực giả ở phần tổn thất không được nhận | Mô hình hóa cơ sở, điểm bắt đầu và độ dày lớp |
| Đủ tổng tiền nhưng sai hiểm họa/thời kỳ | Có khoảng trống không được hiển thị | So khớp từng chiều phạm vi trước khi tổng hợp |
| Tự tăng giữ lại khi thiếu phần tái | Vượt thẩm quyền và khẩu vị nội bộ | Trình cấp được phép, không dùng phép tính để thay quyết định |
| Gửi lại tạo yêu cầu giữ năng lực mới | Chiếm dụng hoặc tính nhượng hai lần | Dùng khóa nghiệp vụ, phân giải trùng và đối soát lần ghi |
| Giải phóng phần cũ trước khi phần thay thế hợp lệ | Xuất hiện khoảng trống trong quá trình đổi | Quy định thời điểm thay thế, giữ/điều chỉnh/giải phóng có kiểm soát |
| Chỉ kiểm tra hạn vào lúc nhận email | Chấp nhận chào đã hết hạn hoặc sai cơ chế | Kiểm tra tại lúc người có thẩm quyền xác lập |
| Chuyển điều kiện nhà tái thẳng vào hợp đồng gốc | Thay quyền lợi mà khách hàng chưa được giải thích/xác nhận | Đánh giá chuyên môn, phê duyệt và xác nhận phương án gốc riêng |
| Nhà tái chưa trả nên giữ khoản phải trả khách hàng | Nhầm quản lý thu hồi với nghĩa vụ hợp đồng gốc | Hai luồng trách nhiệm, trạng thái và căn cứ quyết định riêng |
| Gửi toàn bộ dữ liệu cho mọi đối tác | Chia sẻ vượt nhu cầu hoặc sai người nhận | Duyệt gói, quyền truy cập, phạm vi tài liệu và căn cứ chia sẻ |

## 15. Bài thực hành

Các bài sau **độc lập**, không cộng dồn số liệu và không mặc định có chứng cứ ngoài đề. Mọi quy tắc là giả lập. Với bài yêu cầu tính phân bổ, các phần đều theo mô hình tỷ lệ đơn giản trừ khi đề nêu khác; chỉ phần được xác lập phù hợp mới được tính là đã thu xếp xong.

### Bài 1 — Đọc trạng thái trước khi cộng tiền

**Đầu vào:** Hồ sơ X1 cần bố trí 40 tỷ VND, giữ lại được duyệt 10, phần tự động đủ điều kiện 20. Các phần đều cùng phạm vi và thời kỳ. Có ba thông điệp:

- A chỉ xác nhận đã nhận gói, không đưa ra số tiền nhận.
- B chào 6, chưa hoàn thành bước chấp nhận/xác nhận được quy tắc ca yêu cầu.
- C đã xác lập nhận 4, đúng gói hiện tại, đúng thẩm quyền và không còn điều kiện tiên quyết mở.

**Đầu ra:** Lập bảng kết luận cho từng thông điệp; tính phần đã bố trí và phần thiếu; viết một câu trạng thái cho người xử lý mà không nói khách hàng đã có bảo hiểm.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

- A chỉ chứng minh giao nhận gói, không có năng lực nào được xác lập trong dữ kiện.
- B có chào 6, chưa được tính vào phần đã xác lập.
- C đóng góp 4 trên cơ sở đã cho.
- Đã bố trí: 10 + 20 + 4 = 34; phần thiếu: 40 − 34 = 6.
- Câu trạng thái phù hợp: “Hồ sơ X1 đã bố trí 34/40 tỷ trên phương án hiện tại; còn cần hoàn tất 6 tỷ và kiểm tra các điều kiện bảo hiểm gốc.”
- Khi B hoàn tất hợp lệ cho cùng phương án, có thể đánh giá lại; không dùng triển vọng đó làm kết quả hiện tại.

</details>

### Bài 2 — Tổng tiền đủ nhưng phạm vi chưa đủ

**Đầu vào:** Hồ sơ X2 có số tiền 50 tỷ VND, phạm vi cháy và nổ. Ca giả lập kiểm tra cả hai hiểm họa trên cùng cơ sở 50; không có giới hạn phụ hoặc cấu trúc lớp. Giữ lại 10 và phần tự động 25 đều phù hợp cả hai hiểm họa. A xác lập 10 chỉ cho cháy; B xác lập 5 cho cả cháy và nổ. Mọi phần cùng thời kỳ; không có phê duyệt giữ lại bổ sung.

**Đầu ra:** Lập hai dòng đối chiếu cháy/nổ; chỉ ra phần thiếu và đề xuất hai hướng xử lý cần được phê duyệt. Không tự sửa điều kiện khách hàng đã yêu cầu.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Chiều phạm vi | Giữ lại | Tự động | A | B | Tổng phù hợp | Thiếu |
|---|---:|---:|---:|---:|---:|---:|
| Cháy | 10 | 25 | 10 | 5 | 50 | 0 |
| Nổ | 10 | 25 | 0 | 5 | 40 | 10 |

Có thể thu xếp thêm 10 phù hợp cho nổ hoặc thương lượng để A mở phạm vi theo cơ chế được các bên chấp nhận. Hướng khác là trình phương án gốc thay đổi hoặc mức giữ lại khác nếu chính sách cho phép; chỉ thực hiện sau đúng phê duyệt và quy trình xác nhận khách hàng.

Không ghi “đủ 50 cho cả hai” và không tự loại nổ khỏi hợp đồng để làm bảng khớp. Đây là kiểm tra bố trí của ca, không phải phép tính số bồi thường.

</details>

### Bài 3 — Dùng đúng phiên bản và đúng đồng hồ

**Đầu vào:** APP-X3 có G2/E1 cho địa điểm L1. Phần tùy ý 8 đã được xác lập cho G2/E1 theo thỏa thuận riêng. Ngày 04/05/2027, phương án đang xin quyết định trở thành G3/E2 vì đổi địa điểm sang L2, số tiền không đổi. Chưa có kết luận rằng cam kết G2 có thể dùng cho G3.

Ngày 05/05 lúc 09:00 UTC+7 nhận thêm thông điệp R1, vẫn dẫn G2/E1. Cùng ngày có chào R2 cho G3/E2, hiệu lực chấp nhận đến hết 17:00 ngày 05/05; theo quy tắc ca, phải có chấp nhận đúng quyền trong hạn mới xác lập được phần mới. Đến 06/05 lúc 08:00 mới có người có thẩm quyền đề nghị chấp nhận R2. Không có bằng chứng gia hạn.

**Đầu ra:** Kết luận cách lưu R1, khả năng dùng cam kết cũ cho phương án mới, tình trạng R2 và việc tiếp theo. Nêu rõ điều gì chưa thể kết luận.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

- Lưu R1 đúng G2/E1, có ngày nhận thực tế 05/05. Không sửa liên kết thành G3 để khớp hồ sơ hiện hành.
- Số tiền không đổi không chứng minh địa điểm mới nằm trong phần đã xem xét. Cam kết G2 vẫn có lịch sử và điều kiện riêng; dữ kiện chưa cho phép dùng nó để kết luận đủ hỗ trợ G3.
- R2 chưa được chấp nhận trong hạn theo cơ chế của ca. Hành động lúc 08:00 ngày 06/05 không được ghi lùi về ngày 05/05.
- Cần xin chào mới hoặc gia hạn/xác nhận phù hợp từ bên được phép và đánh giá phạm vi G3, rồi thực hiện đúng cơ chế.
- Không kết luận cam kết G2 đã bị hủy chỉ vì G3 xuất hiện; cũng không kết luận nó tự chuyển sang L2. Cần người có thẩm quyền xác nhận hiệu lực, thay thế và giải phóng theo thỏa thuận.
- Hạn chấp nhận chào R2 khác thời kỳ bảo vệ. Đề không cung cấp sự kiện bảo hiểm hay hợp đồng phát hành nên không thể suy ra quyền lợi khách hàng.

</details>

### Bài 4 — Giữ năng lực, gửi trùng và điều chỉnh có kiểm soát

**Đầu vào:** Một quỹ năng lực nội bộ có trần 24 tỷ VND; đã cam kết 14. X có giữ chỗ hợp lệ 6, mã HOLD-X/1, đã được ghi thành công. Y là nhu cầu độc lập, xin giữ 5. Chính sách giả lập trừ cả phần cam kết và giữ hợp lệ khi tính khả dụng. Thông điệp tạo HOLD-X/1 được nhận lại lần nữa, nội dung không đổi.

**Đầu ra:** Tính số khả dụng hiện tại; quyết định có thể ghi giữ Y/5 không; xử lý thông điệp lặp. Sau đó giải **biến thể riêng**: mức giữ của X đã được đúng cấp phê duyệt giảm còn 4, thay thế mức 6 và ghi thành công; không có biến động khác. Tính khả năng giữ Y và số còn lại.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

- Trạng thái gốc: khả dụng 24 − 14 − 6 = 4. Y xin 5 nên không thể ghi giữ đủ 5 theo trần ca; thiếu 1.
- Thông điệp HOLD-X/1 lặp chỉ đối chiếu kết quả đã ghi. Không trừ thêm 6 và không tạo lần giữ thứ hai.
- Biến thể thay thế X/6 bằng X/4: khả dụng 24 − 14 − 4 = 6.
- Nếu Y/5 được duyệt và chốt trên trạng thái này, tổng sử dụng là 14 + 4 + 5 = 23; còn 1.
- Không cộng cả 6 cũ lẫn 4 mới. Không coi giảm từ 6 xuống 4 là giải phóng toàn bộ 6.
- Nếu Y và một hồ sơ khác chốt đồng thời, phải kiểm tra lại phiên bản quỹ tại lúc ghi; kết quả đọc trước đó không phải giấy phép vượt 24.

</details>

### Bài 5 — Thiết kế bản bàn giao khi còn thiếu phần xác lập

**Đầu vào độc lập:**

- APP-X5, người được bảo hiểm là Công ty Tài sản X5 Mẫu; bên mua là Công ty Vận hành X5 Mẫu; bên nhận tiền theo điều khoản dự kiến là Ngân hàng X5 Mẫu, không được ký thay bên mua.
- Phương án G4; điều kiện D4; gói E3, danh mục tài liệu MAN-X5/3; số tiền 80 tỷ VND; cùng phạm vi cháy, nổ; thời kỳ dự kiến từ 00:00 ngày 01/09/2027 đến trước 00:00 ngày 01/09/2028, UTC+7.
- Cấu trúc tỷ lệ đơn giản: giữ lại 16 theo RET-X5/1; phần tự động 40 đủ điều kiện theo CHK-X5/3. Không có quyền tự tăng hai phần này.
- Nhà tái A đã xác lập 16 cho G4/D4/E3, có A-C3; không còn điều kiện tiên quyết mở.
- Nhà tái B chào 8 cho G4/D4/E3, có B-O3, hạn chấp nhận đến hết 17:00 ngày 14/08/2027 UTC+7. Theo cơ chế ca, B chỉ xác lập khi điều kiện khảo sát được người có thẩm quyền xác nhận, doanh nghiệp chấp nhận đúng quyền và nhận xác nhận B-C3. Hiện thiếu cả kết luận điều kiện và B-C3.
- Ngày kiểm tra là 12/08/2027. Tệp bổ sung SUR-X5/4 đã được nhận nhưng chưa được thẩm định. Chưa tạo gói E4 và chưa gửi B. Chuyên viên tiếp nhận đề nghị đánh dấu “đã đủ 80” vì đã có tệp.
- RI-01 là người điều phối; SUR-01 có quyền kết luận khảo sát; RI-02 có quyền chấp nhận chào; UW-03 có quyền quyết định bảo hiểm gốc. Không có quyết định UW-03, xác nhận cuối của bên mua hoặc hợp đồng phát hành.
- **Biến thể riêng để kiểm thử mất phản hồi:** giả sử bộ cuối đã được xác nhận như nhánh B hoàn tất, tổng bố trí hợp lệ là 80; RI-01 gửi nội dung đã khóa dưới mã HANDOFF-X5/1, nhưng hết thời gian chờ và chưa biết bên UW-03 đã nhận hay chưa. Không có biên nhận trong dữ kiện biến thể; không suy ra việc này đã xảy ra ở trạng thái hiện tại.

**Đầu ra:**

1. Lập bản bàn giao điền bằng dữ kiện có thật trong đề, gồm phiên bản, phần đã bố trí, phần thiếu, việc chặn, chủ sở hữu và việc chưa được chứng minh.
2. Viết bảng quyết định tối thiểu bốn nhánh: trạng thái hiện tại; biến thể B hoàn tất đúng hạn cho gói đã được xác nhận; biến thể G5 xuất hiện trước lúc chốt; biến thể mất phản hồi HANDOFF-X5/1. Tách kết luận số tiền khỏi trạng thái chuyển trách nhiệm.
3. Viết bốn tiêu chí Given–When–Then về không đóng điều kiện từ tệp mới, chống dùng gói cũ, chống ghi trùng khi thử lại và đối soát bản bàn giao chưa rõ kết quả. Không tự tạo B-C3 hoặc biên nhận UW ngoài dữ kiện của từng nhánh.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

**Bản bàn giao trạng thái hiện tại** có thể được lập như sau; đây là nội dung đề xuất để chuyển việc, chưa chứng minh đã chuyển thành công:

| Thành phần | Giá trị từ đề |
|---|---|
| Hồ sơ/chủ thể | APP-X5; bên mua Vận hành X5 Mẫu; người được bảo hiểm Tài sản X5 Mẫu; ngân hàng có quyền nhận theo điều khoản dự kiến, không có quyền ký thay |
| Bộ đang được kiểm tra | G4/D4/E3, MAN-X5/3; 80 tỷ VND; cháy, nổ; đúng thời kỳ đề đã nêu |
| Phần đã có căn cứ | Giữ lại 16 RET-X5/1; tự động 40 CHK-X5/3; A 16 A-C3 |
| Tổng đã bố trí trên G4/E3 | 16 + 40 + 16 = 72; phần thiếu 8 |
| B hiện tại | Có B-O3/8; chưa kết luận khảo sát và chưa có B-C3; chưa tính là đã xác lập |
| Bổ sung | Đã nhận SUR-X5/4; chưa có đánh giá, E4 hoặc bằng chứng B đã xem |
| Việc chặn | SUR-01 đánh giá; RI-01 kiểm soát phiên bản gói và yêu cầu B xác nhận khi cần; RI-02 hoàn tất bước có thẩm quyền trong hạn hợp lệ |
| Mốc theo dõi | Hạn chào B đến hết 14/08/2027 17:00 UTC+7; không phải tự động gia hạn |
| Kết luận hiện tại | Chưa đủ căn cứ bố trí 80; chưa đủ điều kiện đóng bước thu xếp theo quy tắc ca |
| Việc chưa được chứng minh | B-C3, tiếp nhận UW, quyết định UW-03, xác nhận cuối bên mua, phát hành và hiệu lực gốc |

Không dùng MAN-X5/3 để khẳng định SUR-X5/4 đã được gửi. Nếu đánh giá kết luận phải tạo E4, cần phản hồi đúng E4 và đánh giá ảnh hưởng tới A, tự động và giữ lại; không chỉ thay số E3 trên một tài liệu cũ.

| Nhánh | Kết luận năng lực | Việc tiếp theo |
|---|---|---|
| Hiện tại | 72 đã bố trí phù hợp G4/E3; thiếu 8 | Giữ mở phần B và kiểm soát tác động SUR-X5/4 |
| Biến thể độc lập: mọi bên có thẩm quyền xác nhận gói cuối phù hợp, các phần 16/40/16 còn dùng được, B xác lập 8 đúng hạn | Đủ 80 theo bộ cuối đã xác nhận | Bàn giao đầu vào để UW-03 quyết định; vẫn không tự phát hành |
| Biến thể độc lập: G5 làm thay đổi phạm vi trước khi chốt | Kết luận G4 không được dùng mặc nhiên cho G5 | Tạm chặn chốt trên G5, đánh giá lại ảnh hưởng và phản hồi cần thiết |
| Biến thể độc lập: đủ 80 trên bộ cuối nhưng mất phản hồi HANDOFF-X5/1 | Phép đối chiếu 80 vẫn chỉ đúng bộ cuối đã xác nhận; chưa chứng minh UW-03 tiếp nhận | Giữ trạng thái chuyển cần đối soát; tra kết quả theo cùng mã/nội dung, chỉ ghi đã nhận khi có bằng chứng; không tạo phần nhận tái mới để thử gửi lại |

Ví dụ tiêu chí nghiệm thu:

- **Given** SUR-X5/4 mới được nhận và chưa có kết luận SUR-01; **When** chuyên viên tiếp nhận muốn đóng điều kiện B; **Then** hệ thống chỉ ghi trạng thái đã nhận, giữ điều kiện mở và người xử lý SUR-01.
- **Given** bản bàn giao đã chuẩn bị cho G4 và G5 được chốt trước lúc chuyển; **When** người dùng hoàn tất bàn giao cho hồ sơ hiện tại; **Then** hệ thống yêu cầu đánh giá lại bộ căn cứ, không tự thay nhãn G4 thành G5.
- **Given** một lệnh ghi phần tham gia đã có kết quả thành công theo khóa nghiệp vụ; **When** thông điệp được gửi lại cùng nội dung; **Then** trả đúng kết quả cũ/đối soát, không tạo thêm 8 hoặc ghi nhận lần nhượng mới.
- **Given** biến thể đã đủ 80 nhưng HANDOFF-X5/1 mất phản hồi và chưa có biên nhận; **When** RI-01 yêu cầu thử gửi lại; **Then** đối soát hoặc thử lại đúng mã/nội dung, không ghi UW-03 đã nhận trước khi có bằng chứng, không tăng phần bố trí và không đổi bộ đã khóa dưới cùng mã.

Bản trả lời tốt không chỉ có phép cộng 72 + 8 = 80. Nó chỉ ra **8 còn thiếu bằng chứng gì**, ai có thể hoàn thành và tại sao bản bàn giao chưa chứng minh quyết định bảo hiểm gốc.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao “đã gửi nhà tái” không đủ để cho hồ sơ qua cổng quyết định?
2. Một chào nêu số tiền nhận nhưng còn điều kiện khảo sát có thể được tính vào phần đã thu xếp xong ngay không?
3. Vì sao số tiền không đổi vẫn có thể phải đánh giá lại phản hồi khi có chứng cứ hoặc địa điểm mới?
4. Trong cấu trúc tỷ lệ, đủ tổng số tiền có chứng minh đủ cho mọi quyền lợi không?
5. Hạn chấp nhận chào khác gì với thời kỳ bảo vệ và nghĩa vụ sau phát hành?
6. Gửi lại cùng yêu cầu giữ năng lực khác gì với hồ sơ mới hợp lệ cùng dùng một giới hạn?
7. Quyền lợi khách hàng được xác định từ phần tái bảo hiểm hay từ hợp đồng gốc tại ngày sự kiện?
8. Một bản bàn giao tốt phải nêu việc gì còn mở thay vì chỉ ghi “đủ tái”?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. Gửi chỉ chứng minh một bước truyền tin; còn phải biết đúng gói, phản hồi, điều kiện, phần nhận, cơ chế xác lập và người có thẩm quyền.
2. Không mặc định. Phải đọc điều kiện và quy tắc thời điểm; tài liệu đã tải lên chưa phải kết luận điều kiện được đáp ứng.
3. Vì phản hồi dựa trên đối tượng và chứng cứ cụ thể. Số tiền chỉ là một chiều; địa điểm, phạm vi hoặc chất lượng thông tin có thể thay đổi rủi ro.
4. Không. Phải khớp phạm vi, thời kỳ, đồng tiền, cơ sở và tránh chồng phần; một quyền lợi có thể còn khoảng trống dù tổng số học đủ.
5. Hạn chấp nhận quyết định khi nào có thể hoàn tất hành động nhận chào theo cơ chế. Thời kỳ bảo vệ cho biết phần trách nhiệm được nhận cho khoảng nào. Nghĩa vụ sau phát hành có sự kiện kích hoạt, đầu mối và hạn riêng.
6. Gửi lại cùng khóa/nội dung không tăng nhu cầu; hồ sơ mới có thể cần tính cộng gộp nhưng không được xóa hoặc gộp tùy tiện. Cả hai cần phân giải theo đơn vị rủi ro và ý định.
7. Từ hợp đồng gốc đúng phiên bản hiệu lực tại ngày giờ sự kiện, áp dụng phạm vi, khấu trừ, giới hạn và số còn lại. Thu hồi tái là luồng trách nhiệm riêng.
8. Cần nêu đúng bộ phiên bản, phần đã xác lập, điều kiện, khoảng trống, hạn và chủ sở hữu; phân biệt đã chuẩn bị/đã chuyển/đã nhận/đã quyết định. Không tạo bằng chứng cho việc còn chưa xảy ra.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Đã xác định rõ bên mua, người được bảo hiểm, người thụ hưởng/bên nhận tiền và thẩm quyền đại diện.
- [ ] Đơn vị rủi ro và cơ sở cộng gộp đã được nghiệp vụ xác nhận.
- [ ] Lý do chuyển xin ý kiến hoặc thu xếp riêng có căn cứ từ quy tắc đang áp dụng.
- [ ] Phương án gốc, điều kiện, chứng cứ và chương trình tái có mã phiên bản riêng.
- [ ] Gói thực tế đã gửi có danh mục tài liệu và phạm vi chia sẻ được duyệt.
- [ ] Ý kiến chuyên môn, giao nhận, chào và cam kết được phân biệt.
- [ ] Phản hồi dẫn được đúng gói, chủ thể, quyền lợi và thời kỳ.
- [ ] Mỗi phần nhận có số tiền/tỷ lệ/lớp, cơ sở, trạng thái và căn cứ.
- [ ] Không cộng các lớp hoặc các phần không cùng phạm vi, tiền tệ và thời kỳ.
- [ ] Điều kiện tiên quyết, điều kiện phát hành và nghĩa vụ sau hiệu lực được theo dõi riêng.
- [ ] Hạn chào, múi giờ, biên thời gian và cơ chế xác lập được định nghĩa.
- [ ] Thẩm quyền đối tác và người quyết định được kiểm tra tại thời điểm liên quan.
- [ ] Bổ sung, tài liệu sai đối tượng và phản hồi phiên bản cũ có nhánh xử lý.
- [ ] Gửi trùng, thử lại, giữ/giải phóng năng lực và chốt đồng thời không làm tăng giả số tiền.
- [ ] Bản bàn giao ghi kết luận đã có, việc còn mở, người nhận và bằng chứng chuyển bước.
- [ ] Quyết định gốc, xác nhận khách hàng, phát hành và hiệu lực không bị suy ra từ trạng thái tái.
- [ ] Luồng quyền lợi dùng đúng phiên bản ngày sự kiện, khấu trừ, hạn mức và phân bổ còn khả dụng.
- [ ] Theo dõi thu hồi tái không tự làm giảm hoặc trì hoãn nghĩa vụ đối với khách hàng.

Điểm kiểm tra cuối cùng không phải “có email của nhà tái chưa?”, mà là: **người quyết định có thể chứng minh mình đang dựa vào phần hỗ trợ nào, cho phiên bản nào, với điều kiện gì và còn phải làm gì trước khi nhận nghĩa vụ với khách hàng?**

## 18. Tài liệu tham khảo và giới hạn sử dụng

Các nguồn dưới đây đã được mở để đối chiếu. Chúng cung cấp nguyên tắc pháp lý hoặc mô tả sản phẩm/thị trường; không phải nguồn của ngưỡng, số tiền, điều kiện hoặc quy trình giả lập trong bài.

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 29 tại trang in 18–19 để đối chiếu trách nhiệm khi tái bảo hiểm; Điều 20 để đọc nghĩa vụ bảo mật. Không dùng bài học thay cho việc rà soát pháp luật áp dụng.
2. [SCOR — Facultative Reinsurance](https://www.scor.com/en/our-solutions/property-casualty/facultative-reinsurance). Tham khảo vai trò của thu xếp theo rủi ro riêng khi chương trình thông thường không phù hợp, giới hạn hoặc cần cấu trúc khác.
3. [Munich Re US — Facultative Reinsurance: Certificate & Program/Facility Solutions](https://www.munichre.com/us-non-life/en/solutions/reinsurance/facultative-reinsurance.html). Tham khảo sự đa dạng cấu trúc tỷ lệ/phi tỷ lệ, chứng nhận theo rủi ro và chương trình kết hợp; không coi cấu trúc một thị trường là quy tắc chung tại Việt Nam.
4. [Swiss Re — Facultative P&C reinsurance capacity](https://www.swissre.com/reinsurance/our-capabilities/property-casualty-re/facultative-coverage.html). Tham khảo mô tả chuỗi submit–quote–bind và giải pháp cho các nhóm nghiệp vụ; cơ chế có giá trị cam kết vẫn phải được xác định từ thỏa thuận cụ thể.
