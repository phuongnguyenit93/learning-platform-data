# Thu hồi và phát hành lại bộ hợp đồng bị sai thông tin

> Thu hồi một bộ chứng từ sai không đồng nghĩa với hủy hợp đồng, xóa quyền lợi hoặc tạo một kỳ bảo hiểm mới. Một quy trình sửa đúng phải chứng minh được sai ở đâu, ai có quyền kết luận cách sửa, bản nào được thay thế và căn cứ nào vẫn được dùng cho sự kiện đã xảy ra.

## Mục tiêu học tập

- Phân loại sai sót trên chứng từ, sai dữ liệu hợp đồng và yêu cầu thay đổi quyền lợi để chọn đúng tuyến xử lý.
- Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và tài liệu chịu ảnh hưởng, không sửa lan theo một nhãn khách hàng.
- Thiết kế việc thu hồi bản giấy, kiểm soát bản điện tử và phát hành bản thay thế mà vẫn bảo toàn lịch sử.
- Tách thời điểm tạo tài liệu, bàn giao, thay thế chứng từ và hiệu lực của nội dung hợp đồng.
- Đặc tả bộ bằng chứng, thẩm quyền và cổng chốt để không phát hành lại từ một phiên bản lỗi thời.
- Kiểm chứng yêu cầu bổ sung, yêu cầu trùng, sửa đồng thời và nhiều hồ sơ dùng chung một hạn mức sau cấp lại.
- Xây dựng tiêu chí nghiệm thu và bản bàn giao đủ rõ cho phát hành, dịch vụ hợp đồng và giải quyết quyền lợi.

## 1. Phạm vi: sửa bộ chứng từ nhưng không viết lại giao dịch bảo hiểm

Bài này tập trung vào tình huống đã có bộ hợp đồng hoặc giấy chứng nhận được tạo ra, sau đó phát hiện thông tin sai. Sai sót có thể được phát hiện ở doanh nghiệp bảo hiểm, đại lý, bên mua, người được bảo hiểm, đơn vị nhận chứng nhận hoặc trong lúc tiếp nhận yêu cầu quyền lợi.

BA cần làm rõ ba câu hỏi trước khi thiết kế nút “phát hành lại”:

1. **Sai ở lớp nào?** Nguồn khai báo, kết quả thẩm định, dữ liệu hợp đồng, mẫu biểu, ánh xạ sang chứng từ hay chính thao tác giao nhận?
2. **Sửa để thể hiện lại nội dung đã có hay để thay đổi nội dung?** Hai việc này có thể dùng chung một màn hình tiếp nhận nhưng không được có cùng cổng duyệt mặc định.
3. **Điều gì đã phát sinh trước lúc phát hiện sai?** Hợp đồng có thể đã được giao kết, có hiệu lực, đóng phí, phát sinh sự kiện hoặc được bên thứ ba dựa vào.

Việc một tệp chưa được khách hàng tải xuống không tự chứng minh chưa có nghĩa vụ. Ngược lại, việc tài liệu đã được giao không tự chứng minh mọi nội dung in trên đó đúng với căn cứ giao kết. Khi có bất nhất về quyền lợi, chủ thể hay hiệu lực, quy trình phải đưa ra tuyến xác minh và người có thẩm quyền kết luận, không để công cụ tạo PDF tự lựa chọn cách hiểu.

### 1.1 Căn cứ tham khảo và giới hạn áp dụng

Điều 17–20 của Luật Kinh doanh bảo hiểm, trong Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, đề cập nội dung hợp đồng, bằng chứng giao kết, điều khoản loại trừ và nghĩa vụ của doanh nghiệp. Điều 24 xử lý trường hợp điều khoản không rõ ràng có nhiều cách hiểu. Vì vậy, một luồng sửa chứng từ cần được đối chiếu với nội dung và nghĩa vụ thực tế, không chỉ với bản ghi hệ thống. [Nguồn chính thức của Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

AIA công bố riêng các nhóm yêu cầu sửa thông tin cá nhân, điều chỉnh nội dung và thay người thụ hưởng. Biểu mẫu POS02_2026.11 còn tách các nội dung điều chỉnh theo sản phẩm và người được bảo hiểm. Đây là ví dụ về việc phân tuyến theo bản chất thay đổi, không phải thủ tục mặc định cho mọi doanh nghiệp. [Danh mục biểu mẫu AIA](https://www.aia.com.vn/vi/dich-vu/thay-doi-thong-tin-hop-dong.html), [POS02_2026.11](https://www.aia.com.vn/content/dam/vn-wise/dich-vu/thay-doi-thong-tin-hop-dong-bao-hiem/2026/POS02-PYC-dieu-chinh-noi-dung-HDBH-2026-11.pdf).

Các mã hồ sơ, sản phẩm, thời điểm, ngưỡng, quyền phê duyệt và điều kiện chi trả trong phần còn lại là **giả lập để học phân tích nghiệp vụ**. Chúng không mô tả quy trình đang áp dụng tại các doanh nghiệp được dẫn nguồn. Bài không tự kết luận hậu quả pháp lý cho một hợp đồng thực tế.

### 1.2 Thu hồi, cấp lại, sửa đổi và hủy là những việc khác nhau

| Hoạt động | Mục tiêu phân tích | Không được tự suy ra |
|---|---|---|
| Ngừng phân phối bản sai | Hạn chế sử dụng thêm một chứng từ đang có vấn đề | Khách hàng chưa từng nhận hoặc chưa phát sinh trách nhiệm |
| Thu hồi bản giấy | Theo dõi từng bản đã in/giao và kết quả thu nhận | Xóa được mọi bản sao đã tồn tại |
| Đánh dấu bản điện tử được thay thế | Giúp tra cứu đúng bản hiện hành, giữ quan hệ với lịch sử | Vô hiệu hóa được tệp người nhận đã lưu ở nơi khác |
| Cấp lại bản sao/phó bản | Cung cấp lại chứng từ theo đúng căn cứ đã có | Tạo thêm quyền lợi hoặc bắt đầu lại thời hạn bảo hiểm |
| Sửa thể hiện sai | Đưa nội dung tài liệu về đúng kết luận đã được duyệt | Có quyền sửa mọi trường chỉ vì gọi là lỗi in |
| Sửa đổi nội dung hợp đồng | Thực hiện thay đổi đã được xem xét, thỏa thuận và duyệt phù hợp | Có hiệu lực từ ngày hợp đồng gốc hoặc không cần giải thích lại |
| Hủy/chấm dứt hợp đồng | Xử lý quan hệ bảo hiểm theo căn cứ riêng | Chỉ là một bước kỹ thuật để có thể tạo tài liệu mới |

Tên chức năng nên phản ánh việc thực sự thực hiện. Nếu một hệ thống dùng từ “hủy bản”, cần chỉ rõ đó là hủy lệnh in, ngừng dùng một mã chứng từ hay xử lý hiệu lực hợp đồng. Không dùng chung một trạng thái `CANCELLED` cho cả ba.

## 2. Phân loại lỗi bằng chênh lệch và căn cứ, không bằng mức độ dễ sửa

Một lỗi gõ tên có thể vẫn liên quan đến nhận diện nhầm người. Một địa chỉ có vẻ là thông tin liên lạc có thể thực ra là địa điểm rủi ro được bảo hiểm. Vì vậy, “không thay đổi số tiền” không đủ để xếp yêu cầu vào nhóm sửa hành chính.

### 2.1 Bảng phân loại khởi đầu

| Loại vấn đề | Ví dụ | Căn cứ cần đối chiếu | Tuyến đề xuất trong thiết kế |
|---|---|---|---|
| Sai thể hiện, nguồn đã thống nhất | Dấu thanh trong tên bị biến đổi khi tạo chứng nhận, định danh vẫn khớp | Bản khai đã xác nhận, dữ liệu định danh đã duyệt, dữ liệu hợp đồng, bản tài liệu | Kiểm tra định danh, duyệt sửa thể hiện, phát hành bản thay thế |
| Sai dữ liệu nền nhưng chưa rõ tác động | Ngày sinh trong dữ liệu hợp đồng khác hồ sơ đã xác nhận | Nguồn ban đầu, tài liệu xác minh, phí, điều kiện tham gia, quyết định thẩm định | Đánh giá ảnh hưởng trước khi quyết định cách sửa |
| Sai chủ thể hoặc vai trò | Tài liệu của người A mang dữ liệu hoặc người thụ hưởng của B | Quan hệ người–vai trò–quyền lợi, mã tham gia, quyết định chỉ định | Chặn sửa tự động; chuyên viên xem xét phạm vi và quyền liên quan |
| Bất nhất điều kiện được chấp thuận và bản phát hành | Bản in thiếu một loại trừ hoặc có hạn mức khác | Nội dung giao kết, giải thích, phản hồi, quyết định, tài liệu đã giao | Tuyến nghiệp vụ/pháp chế theo thẩm quyền; không mặc định nguồn nội bộ thắng |
| Yêu cầu mới được gửi kèm báo lỗi | Đang sửa tên thì đề nghị tăng hạn mức hoặc đổi người thụ hưởng | Yêu cầu thay đổi riêng, quyền yêu cầu, thẩm định và chấp thuận nếu cần | Tách mục sửa lỗi và mục thay đổi nội dung |
| Lỗi phân phối | Đúng nội dung nhưng gửi nhầm người | Đối tượng nhận, kênh, gói đã gửi, phạm vi dữ liệu đã lộ | Xử lý giao nhận và sự cố thông tin; không chỉ gửi lại đúng người |
| Tệp hỏng hoặc thiếu trang | Tệp PDF lỗi font, thiếu phụ lục | Danh mục bộ tài liệu, phiên bản mẫu, bản nguồn đã duyệt | Xác định đầy đủ thành phần phải thay và kiểm tra toàn bộ bộ |

Bảng này là bộ câu hỏi để phân tuyến, không phải bảng tự động quyết định tính hợp lệ của hợp đồng. Trường hợp chưa đủ chứng cứ được giữ ở trạng thái chưa kết luận, có chủ sở hữu và yêu cầu làm rõ cụ thể.

### 2.2 Mỗi trường sai cần một dòng đối chiếu

Thay vì ghi “hợp đồng sai thông tin”, yêu cầu nên có tối thiểu:

- Thực thể và vai trò bị tác động: bên mua, người được bảo hiểm, người thụ hưởng, tài sản hoặc thành viên nhóm.
- Đường dẫn nghiệp vụ của trường: ví dụ tên hiển thị trên chứng nhận C17, không phải mọi tên trong hồ sơ.
- Giá trị đang thể hiện và giá trị được đề nghị.
- Nguồn hỗ trợ cho từng giá trị, phiên bản và người đã xác nhận nguồn.
- Phân loại ban đầu và tác động có thể có tới phí, quyền lợi, hiệu lực, giao nhận, quyền tiếp cận.
- Người kết luận, phạm vi kết luận và phần chưa được phép sửa.

Nếu một tài liệu có ba lỗi, không buộc cả ba phải có cùng cách giải quyết. Tuy nhiên, trước khi phát hành một bộ thay thế, phải có kết luận rõ liệu ba phần có thể tách riêng hay phải cùng chốt một gói. Không lấy việc một lỗi đã rõ làm căn cứ đóng cả yêu cầu.

## 3. Đúng người và đúng nguồn trước khi thu hồi

### 3.1 Phân biệt quyền báo lỗi với quyền quyết định nội dung

Người được bảo hiểm có thể phát hiện tên mình sai và cung cấp tài liệu xác minh. Điều đó chưa tự chứng minh họ có quyền thay mọi nội dung do bên mua xác lập. Người thụ hưởng có thể được ghi trong hợp đồng nhưng không mặc nhiên được nhận toàn bộ hồ sơ thẩm định của người được bảo hiểm.

| Chủ thể/tác nhân | Việc cần làm rõ | Giới hạn phải được thiết kế |
|---|---|---|
| Bên mua bảo hiểm | Quyền yêu cầu, xác nhận thông tin, nhận bộ thay thế | Tư cách đại diện nếu là tổ chức; phạm vi được nhận dữ liệu của người khác |
| Người được bảo hiểm | Nhận diện, xác nhận thông tin của mình, quyền liên quan theo loại hợp đồng | Không gộp với bên mua chỉ vì dùng cùng số điện thoại |
| Người thụ hưởng | Đúng người, đúng tỷ lệ/phạm vi quyền lợi được chỉ định | Sửa cách hiển thị tên khác với thay đổi chỉ định |
| Đại lý/người nộp hộ | Được nộp, nhận hoặc giao tài liệu tới đâu | Không suy quyền duyệt từ quyền hỗ trợ nộp hồ sơ |
| Chuyên viên dịch vụ hợp đồng | Phân loại, yêu cầu bổ sung, xử lý trường được phân quyền | Không tự sửa kết quả thẩm định hoặc hậu quả pháp lý |
| Thẩm định/đơn vị sản phẩm | Đánh giá thay đổi về rủi ro, giá, cấu hình | Ý kiến chuyên môn chưa thay mọi quyết định khác |
| Đầu mối pháp chế hoặc thẩm quyền giải thích | Kết luận phạm vi xử lý bất nhất, tranh chấp, hiệu lực | Phải có mã kết luận và giới hạn áp dụng; không chỉ ghi “đã hỏi” |
| Phát hành/giao nhận | Tạo, kiểm tra, phân phối đúng bộ đã duyệt | Không tự thay dữ liệu nền để tài liệu qua kiểm tra |

Khi người đại diện thay đổi giữa tiếp nhận và chốt, phải kiểm tra lại quyền ở hành động tương ứng. Giấy ủy quyền đã có lúc mở yêu cầu không phải bằng chứng quyền đó vẫn bao phủ việc nhận tài liệu sau này.

### 3.2 Không đặt một thứ tự ưu tiên nguồn cho mọi mâu thuẫn

Bản khai, báo giá, quyết định thẩm định, thư chấp thuận, hợp đồng, phụ lục và dữ liệu vận hành có thể cùng tồn tại. Mục tiêu đối chiếu là giải thích nguồn nào chứng minh điều gì, không phải luôn chọn bản có ngày cập nhật mới nhất.

Một bảng nguồn nên tách:

1. Nguồn đã được các bên xác nhận.
2. Kết luận nghiệp vụ đang áp dụng.
3. Bản đã giao và bằng chứng giao nhận.
4. Dữ liệu hệ thống đã được đồng bộ hoặc còn chờ.
5. Kết luận xử lý bất nhất, nếu đã được người có thẩm quyền ban hành.

Chẳng hạn, một giá trị trong hồ sơ thẩm định không tự chứng minh khách hàng đã được giải thích và chấp thuận nội dung đó. Nếu bản đã phát hành có quyền lợi khác, không được sửa ngầm rồi dùng bản mới để bác yêu cầu đã phát sinh. Quy trình phải giữ bản cũ, phạm vi bất nhất và tuyến xử lý thích hợp.

## 4. Tách các trục trạng thái để biết việc gì thực sự đã xong

Trạng thái “đã cấp lại” rất dễ che khuất việc khách hàng chưa nhận được bản đúng hoặc bản giấy sai vẫn đang trên đường giao. Thiết kế cần ít nhất các trục sau.

| Trục | Ví dụ trạng thái | Bằng chứng chuyển trạng thái |
|---|---|---|
| Yêu cầu sửa | Tiếp nhận, chờ xác minh, chờ quyết định, được duyệt, bị từ chối, kết thúc | Phiếu nhận, kết luận theo từng mục, quyết định đóng |
| Phạm vi nội dung | Chưa phân loại, sửa thể hiện, sửa nội dung, cần xử lý tranh chấp | Bảng chênh lệch và kết luận có thẩm quyền |
| Bản chứng từ cũ | Đang lưu hành, yêu cầu ngừng dùng, được thay thế để tra cứu, lưu lịch sử | Danh mục bản, mốc thay thế, liên kết tới bản mới |
| Thu hồi vật lý | Chưa liên hệ, đã yêu cầu, đang vận chuyển, đã nhận, không thu được, ngoại lệ được duyệt | Biên bản từng bản in, biên nhận, lý do và người chấp thuận ngoại lệ |
| Bản mới | Dự thảo, chờ kiểm, duyệt tạo, đã phát hành, giao thất bại, đã giao | Kết quả kiểm tra, xác nhận nguồn phát hành, bằng chứng giao |
| Hợp đồng/quyền lợi | Theo lịch sử hiệu lực và các thay đổi được duyệt | Căn cứ hợp đồng, phụ lục và mốc hiệu lực tương ứng |
| Thông tin cho hệ thống nhận | Chưa gửi, đã gửi, nhận kỹ thuật, tiếp nhận nghiệp vụ, lỗi/chưa rõ kết quả | Biên nhận đúng phiên bản, phạm vi dữ liệu và tác nhân nhận |

Một bản giấy có thể không thu được nhưng việc cấp lại vẫn được phép tiếp tục theo một ngoại lệ đã duyệt. Ngoại lệ đó phải nêu kiểm soát thay thế và người chịu trách nhiệm, không được tự chuyển trạng thái vật lý thành “đã nhận”.

Tương tự, “đã yêu cầu xóa thư” không chứng minh người nhận đã xóa mọi bản sao. Hồ sơ cần lưu điều đã làm và kết quả xác minh được, không đưa ra cam kết kỹ thuật không thể kiểm chứng.

### 4.1 Điều kiện đóng nên được chia theo kết quả

Có thể theo dõi riêng ba mốc:

- **Đóng phần sửa:** bộ đúng đã được tạo theo quyết định và kiểm tra đạt.
- **Đóng phần giao nhận:** đúng người nhận đã được giao hoặc đã xử lý ngoại lệ theo căn cứ được duyệt.
- **Đóng vụ việc:** các bản cũ, nơi nhận liên quan, hệ thống phụ thuộc và vấn đề còn mở đã có kết quả hoặc chuyển trách nhiệm được bên nhận xác nhận.

Nếu một nhiệm vụ còn mở được chuyển sang bộ phận khác, cần phân biệt “đã chuyển trách nhiệm” với “vấn đề đã giải quyết”. Báo cáo không nên tính hai trạng thái này như nhau.

## 5. Thời gian: ngày tạo bản mới không phải ngày bắt đầu lại bảo hiểm

### 5.1 Các mốc phải lưu riêng

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm phát hiện | Bắt đầu biết hoặc nhận phản ánh về sai sót |
| Thời điểm tiếp nhận yêu cầu | Nguồn tiếp nhận ghi nhận đúng người/yêu cầu |
| Ngày bản gốc được tạo và giao | Tái dựng bản nào đã tồn tại và được ai nhận |
| Ngày kết luận cách xử lý | Thẩm quyền xác định sửa gì, không sửa gì và trên cơ sở nào |
| Ngày bản thay thế được tạo/giao | Theo dõi thao tác chứng từ và phân phối |
| Thời điểm bản cũ bị đánh dấu thay thế để tra cứu | Cơ sở lựa chọn bản hiển thị hiện tại, không tự quyết hiệu lực quyền lợi |
| Thời điểm có hiệu lực của nội dung | Xác định quyền, nghĩa vụ trong khoảng áp dụng theo căn cứ được duyệt |
| Ngày sự kiện bảo hiểm | Chọn phạm vi, khấu trừ và hạn mức có hiệu lực cho sự kiện |
| Thời điểm ghi nhận kết quả | Phân biệt dữ kiện được biết sau với thời điểm nó có hiệu lực |

Ví dụ, bản thay thế được tạo ngày 08/01 không có nghĩa bảo vệ bắt đầu từ ngày 08/01. Cũng không được gán mọi nội dung trên bản mới có hiệu lực từ ngày hợp đồng gốc chỉ vì bản mới mang cùng số hợp đồng.

### 5.2 Ba tình huống phải được xử lý khác nhau

**Tình huống A — sửa cách hiển thị:** kết luận có thẩm quyền xác nhận cùng một người, nội dung quyền lợi không đổi. Bản mới diễn đạt lại đúng thông tin theo phạm vi đã duyệt. Lịch sử sự kiện, phí và hạn mức không được khởi tạo lại.

**Tình huống B — nội dung thay đổi từ một mốc mới:** khách hàng yêu cầu thay đổi và kết quả được duyệt có hiệu lực từ một ngày xác định. Bản thay thế có thể thể hiện cả phần cũ và phần thay đổi, nhưng hệ thống giải quyết quyền lợi phải chọn theo ngày sự kiện và phạm vi của thay đổi, không theo ngày khách hàng tải tệp.

**Tình huống C — đang tranh luận nội dung gốc:** chưa có kết luận đủ căn cứ về quyền lợi đã được giao kết. Không lấy dữ liệu được “sửa” trong hệ thống làm lời giải. Đánh dấu bất nhất, chuyển người có thẩm quyền và giữ bằng chứng để xử lý cả yêu cầu hiện tại lẫn sự kiện đã phát sinh.

Thời gian cân nhắc, thời gian chờ, tái tục hoặc thời hạn phản hồi không được tự đặt lại từ ngày in lại. Nếu có quy định hoặc kết luận riêng về một mốc, phải lưu đúng căn cứ đó trong hồ sơ; không suy từ tên tác vụ cấp lại.

## 6. Bộ dữ liệu và bảng ảnh hưởng tối thiểu

### 6.1 Dữ liệu của một vụ sửa/cấp lại

| Nhóm | Dữ liệu nghiệp vụ cần có | Câu hỏi kiểm chứng |
|---|---|---|
| Định danh | Mã vụ việc, hợp đồng, kỳ, người/tài sản, quyền lợi, vai trò | Đúng phạm vi hay chỉ cùng tên? |
| Người yêu cầu | Tư cách, bằng chứng xác minh, quyền đại diện, kênh và mốc nhận | Ai được yêu cầu và ai được nhận bản mới? |
| Chênh lệch | Từng trường, giá trị cũ/đề nghị/được duyệt, vị trí trên từng tài liệu | Có mục nào chưa được kết luận nhưng bị thay cùng? |
| Nguồn | Mã, phiên bản, người xác nhận, mốc có hiệu lực, phạm vi sử dụng | Nguồn mới có thay nội dung đã duyệt không? |
| Quyết định | Loại xử lý, phạm vi cho phép, phần giữ nguyên, điều kiện, thẩm quyền | Được sửa thể hiện hay thay nghĩa vụ? |
| Danh mục bộ tài liệu | Tài liệu giữ nguyên, thay thế, thu hồi, dự thảo, bản phát hành mới | Bộ mới có thiếu trang hoặc trộn phiên bản không? |
| Phân phối | Bản in, người nhận, kênh, lần gửi, kết quả, bản sao đã biết | Bản sai đã ra những đâu? |
| Hiệu lực | Lịch sử nội dung hợp đồng, hiệu lực chứng từ và mốc ghi nhận | Có phân biệt lịch sử với bản đang hiển thị không? |
| Tiền và hạn mức | Phí, phân bổ, khoản đã trả, giữ chỗ, điều chỉnh đã duyệt | Cấp lại có vô tình nhân đôi giao dịch không? |
| Đồng bộ | Nơi nhận, dữ liệu gửi, phiên bản nền, biên nhận và phần còn mở | Bên nhận đã dùng đúng bản chưa? |
| Nhật ký | Ai, hành động gì, trước/sau, kết quả, quan hệ thử lại | Có tái dựng được lần sửa không? |

Không cần đưa toàn bộ dữ liệu nhạy cảm vào mọi bản bàn giao. Có thể giao mã nguồn và phạm vi kết luận cho bộ phận đủ quyền, thay vì gửi tài liệu y khoa hoặc giấy tờ định danh nguyên vẹn cho người chỉ cần in/giao hợp đồng.

### 6.2 Bảng ảnh hưởng không chỉ liệt kê nơi cần in lại

Một thay đổi có thể tác động tới:

- Chứng nhận, trang thông tin hợp đồng, phụ lục hoặc thư xác nhận.
- Danh sách thành viên và quan hệ người được bảo hiểm–người phụ thuộc.
- Cổng khách hàng, ứng dụng đại lý và đơn vị phân phối được phép nhận.
- Đơn vị bảo lãnh, tiếp nhận quyền lợi hoặc quản lý hạn mức.
- Phí, hóa đơn hoặc đối soát, nhưng chỉ khi có nghiệp vụ điều chỉnh tương ứng.
- Bằng chứng giao nhận và các mốc phụ thuộc vào giao nhận.
- Nhà tái bảo hiểm hoặc hệ thống khác nếu phạm vi thay đổi thực sự liên quan và việc chia sẻ được phép.

Mỗi dòng cần người xử lý, nội dung tối thiểu phải gửi, tiêu chí nhận đúng và kết quả. “Đã gửi email thông báo tất cả” không thay được bảng ảnh hưởng có phạm vi.

## 7. Luồng nghiệp vụ thu hồi và phát hành lại

```mermaid
flowchart TD
    A["Nhận phản ánh và xác minh quyền yêu cầu"] --> B["Khóa phạm vi bản sai và danh mục nơi đã nhận"]
    B --> C["Đối chiếu nguồn và phân loại từng chênh lệch"]
    C --> D{"Đủ căn cứ và đúng thẩm quyền?"}
    D -->|"Chưa"| E["Yêu cầu làm rõ hoặc chuyển tuyến xử lý"]
    E --> C
    D -->|"Có"| F["Duyệt cách sửa, hiệu lực và kế hoạch thu hồi"]
    F --> G["Ngừng phân phối bản sai và theo dõi từng bản"]
    G --> H["Tạo bộ thay thế từ đúng nguồn đã duyệt"]
    H --> I["Kiểm tra chênh lệch, phần giữ nguyên và phiên bản nền"]
    I --> J{"Đủ điều kiện chốt hiện tại?"}
    J -->|"Không"| E
    J -->|"Có"| K["Ghi phát hành và quan hệ thay thế"]
    K --> L["Giao bản đúng, đối soát bên nhận và hệ thống liên quan"]
    L --> M["Đóng từng phần và lưu lịch sử cùng việc còn mở"]
```

Sơ đồ thể hiện 13 nút nghiệp vụ, không yêu cầu công nghệ khóa hay cơ chế ký cụ thể. Tùy sản phẩm, thu hồi và chuẩn bị bản thay thế có thể chạy song song, nhưng cổng chốt phải xét đúng điều kiện đã được duyệt.

### 7.1 Kiểm soát trước hành động có hậu quả

Trước khi ghi phát hành bản thay thế, cần kiểm tra lại:

1. Vụ việc vẫn đúng hợp đồng, kỳ, đối tượng và phạm vi được duyệt.
2. Nguồn, quyết định, mẫu và danh mục bộ tài liệu chưa bị thay bằng bản khác chưa đánh giá.
3. Không có yêu cầu mới làm thay đổi nhận diện, nội dung hoặc quyền nhận chưa được xử lý.
4. Quyền lập, duyệt, tạo và phân phối còn phù hợp tại hành động đó.
5. Điều kiện thu hồi đã đạt hoặc ngoại lệ cho phép tiếp tục đã được duyệt, chưa hết phạm vi.
6. Không có lần phát hành thay thế cho cùng ý định đã thành công mà chưa được đối soát.
7. Bản mới được đối chiếu cả trường sửa và trường phải giữ nguyên.

Nếu kết quả nguồn đã thay đổi, cần kiểm tra lại phần liên quan trước khi chốt. Không tự quay về bản cũ chỉ để làm cho kết quả kiểm tra khớp.

### 7.2 Thất bại và mất phản hồi không giống nhau

- Nếu đã xác minh lệnh chưa được ghi, có thể thử lại theo quyền và điều kiện hiện tại.
- Nếu chưa rõ kết quả vì mất phản hồi, phải tra cứu ý định cấp lại tại nguồn trước. Không tạo một số hợp đồng hoặc một bản thay thế độc lập chỉ để tránh chờ.
- Nếu nguồn đã ghi bản mới nhưng bên nhận chưa cập nhật, tiếp tục đúng bản đã có và đối soát giao nhận, không coi đó là một yêu cầu sửa khác.
- Nếu nội dung đã đổi, phải tạo một vòng xử lý mới có quan hệ với vòng trước; không gửi nội dung mới dưới mã bằng chứng cũ.

## 8. Ví dụ hoàn chỉnh: sai tên trên chứng nhận, bản giấy đã ra ngoài

### 8.1 Dữ kiện và phạm vi kết luận

Toàn bộ tình huống dưới đây là giả lập. Doanh nghiệp bảo hiểm mẫu quản lý hợp đồng sức khỏe nhóm `POL-G114`, do Công ty An Minh là bên mua. Nhân viên Lê Minh An là người được bảo hiểm `N17`, mã tham gia `COV-N17`; người thụ hưởng của quyền lợi tử vong là người có mã `B09`, không thay đổi trong vụ này. Người phụ trách nhân sự `HR-02` của An Minh được ủy quyền nhận bộ chứng từ nhóm và gửi yêu cầu sửa thể hiện, không được tự thay quyền lợi cá nhân.

| Đối tượng/căn cứ | Dữ kiện đã xác định trong case |
|---|---|
| Kỳ và nội dung đang áp dụng | `POL-G114/P1`, từ 00:00 ngày 01/01/2027 đến trước 00:00 ngày 01/01/2028 |
| Quyền lợi liên quan đến ví dụ hạn mức | Nội trú bồi hoàn chi phí đủ điều kiện, hạn mức năm 100 triệu đồng cho N17; khấu trừ 2 triệu đồng mỗi sự kiện; không đồng chi trả trong ví dụ |
| Hồ sơ đã xác nhận | `DECL-114/v3`, ghi Lê Minh An; quan hệ N17–COV-N17 được xác minh bởi `ID-CHECK/4` |
| Quyết định nhận | `UW-114/D2`, đúng N17, hạn mức nội trú 100 triệu; không bị thay trong vụ sửa tên |
| Nguồn hợp đồng | `POL-DATA/5`, tên Lê Minh An; kỳ, phí, quyền lợi và B09 khớp bộ đã được chấp thuận |
| Bộ phát hành sai | `PACK-114/v1`, tạo 04/01; chứng nhận `CERT-N17/v1` hiển thị “Lê Mình An” do ánh xạ dấu thanh của mẫu `TPL/7` |
| Thành phần khác | `CERT-N18/v1`, quy tắc `TC/3` và bảng quyền lợi `BEN/2` đều đúng; không được sửa vì không thuộc lỗi |
| Kết luận xử lý | `REVIEW-114/01` ngày 07/01 của `AUTH-SVC-02`: cùng người N17; chỉ sửa tên hiển thị theo nguồn đã xác minh; không đổi nội dung bảo hiểm, phí, kỳ hay chỉ định B09 |
| Yêu cầu mới gửi kèm | HR-02 đề nghị xem xét tăng hạn mức N17 lên 150 triệu; được tách thành `CHANGE-114/02`, chưa có quyết định và không nằm trong bản thay thế |

Kết luận “chỉ sửa thể hiện” là **dữ kiện đã được thẩm quyền giả lập xác nhận**, không phải suy luận rằng mọi lỗi dấu tên đều có thể tự sửa. Nếu `ID-CHECK/4` chưa đủ xác định cùng người, vụ việc chưa được đi theo nhánh này.

### 8.2 Xác định đúng bản cần thu hồi

Bản v1 đã có ba bản in được ghi nhận. Chứng nhận điện tử cũng đã được hiển thị tại cổng nhóm. Đội xử lý lập danh mục thay vì chỉ hỏi bên mua “đã gửi lại hợp đồng chưa”.

| Bản đã biết | Nơi nhận/tình trạng lúc mở yêu cầu 06/01 | Hành động và bằng chứng kết thúc |
|---|---|---|
| `PRINT-114/P01` của CERT-N17/v1 | HR-02 đã nhận ngày 05/01 | Hoàn trả ngày 08/01; `RETURN-P01/01` xác nhận đúng bản và tình trạng |
| `PRINT-114/P02` của CERT-N17/v1 | Đang qua đơn vị giao nhận, chưa có xác nhận giao cuối | Chặn giao, theo dõi; nguồn giao nhận xác nhận hoàn về ngày 10/01 bằng `RETURN-P02/01` |
| `PRINT-114/P03` của CERT-N17/v1 | Bản lưu vận hành chưa phân phối | Chuyển kho lưu bản thay thế/hết sử dụng vận hành theo `ARCHIVE-P03/01`, không xóa lịch sử |
| `DOC-114/E01` | Cổng nhóm đã cung cấp, có thể đã được tải | Ngừng phát hành đường dẫn hiện hành tới bản sai; lưu quan hệ thay thế và lịch sử; thông báo đúng phạm vi tới người nhận được phép |

Đội xử lý không tuyên bố tệp E01 đã biến mất khỏi mọi máy. Danh mục chỉ thể hiện việc ngừng phân phối tiếp, thông tin đã gửi và bằng chứng trả lời đã có. Bản giấy hoặc bản điện tử được bên ngoài giữ vẫn có thể cần đối chiếu trong khi xử lý sự kiện lịch sử.

Ngày 08/01, P02 chưa về. `EX-114/01` cho phép cấp bản sửa trước khi hoàn tất thu hồi vật lý P02, với điều kiện theo dõi đến cùng, không tiếp tục giao P02 và có đầu mối nhận ngoại lệ. Vì vậy, P02 vẫn mang trạng thái đang thu hồi, không được đánh dấu đã nhận để qua cổng.

### 8.3 Ba quyết định thiết kế và lý do lựa chọn

**Quyết định 1 — giữ nội dung hợp đồng P1, tạo phiên bản chứng từ mới.** Bản sai chỉ ở cách thể hiện tên đã được xác minh. Hệ thống giữ N17, COV-N17, nghĩa vụ phí, lịch sử và hạn mức; tạo `CERT-N17/v2` thay cho CERT-N17/v1 trong tra cứu hiện hành. Điều này tránh việc một lỗi tài liệu tạo thêm một lần tham gia hoặc một hạn mức năm.

**Quyết định 2 — tách CHANGE-114/02.** Đề nghị tăng lên 150 triệu không được đi cùng lệnh sửa tên. Dữ liệu người dùng mong muốn khác với nội dung được duyệt. Nếu cộng hai việc vào một nút, bản cấp lại có thể mở rộng bảo vệ mà chưa có căn cứ thẩm định, phí và chấp thuận.

**Quyết định 3 — tách hoàn tất phát hành lại khỏi hoàn tất thu hồi.** Ngoại lệ EX-114/01 cho phép cấp lại khi P02 đang được theo dõi. Trạng thái hai việc không ép nhau thành cùng một nhãn. Vụ việc chỉ được đóng toàn bộ sau khi kết quả thu hồi và các nơi nhận liên quan đã được đối soát theo điều kiện case.

### 8.4 Các mốc đã thực hiện

| Mốc | Hành động và bằng chứng | Ý nghĩa đúng |
|---|---|---|
| 06/01, 09:10 | HR-02 gửi `REQ-114/01`; dịch vụ hợp đồng kiểm quyền bằng `AUTH-HR/2` | Đã tiếp nhận đúng người yêu cầu, chưa được tự sửa |
| 06/01, 10:00 | Đối chiếu nguồn và bản đã giao, mở `DIFF-114/01`; dừng phân phối tiếp CERT-N17/v1 | Đã khoanh vùng bản sai, không hủy hợp đồng P1 |
| 07/01, 14:00 | REVIEW-114/01 chốt phạm vi sửa; CHANGE-114/02 được chuyển riêng và chưa duyệt | Chỉ tên hiển thị được phép thay |
| 08/01, 09:00 | P01 đã về; P02 còn đang thu hồi; EX-114/01 được duyệt cho tình trạng cụ thể đó | Điều kiện thu hồi để cấp lại đạt theo ngoại lệ, không phải đã thu đủ |
| 08/01, 10:00 | `CHECK-114/02` so sánh dự thảo mới với nguồn, kiểm cả phần giữ nguyên | Chưa chỉ dựa vào một ô tên đã đúng |
| 08/01, 10:15 | `OPS-04` chốt `SNAP-114/r8`; nguồn phát hành ghi `REISSUE-114/01` thành công | CERT-N17/v2 và PACK-114/v2 tồn tại, có quan hệ thay thế đúng |
| 09/01, 11:00 | HR-02 nhận bộ v2 qua kênh đã duyệt; `DELIVERY-114/02` và `ACK-HR/02` khớp danh mục | Phần giao bản đúng hoàn tất trong case |
| 09/01, 15:00 | Dịch vụ hợp đồng và đầu mối quyền lợi xác nhận cập nhật quan hệ bản thay thế, không đổi P1 hoặc sổ hạn mức | Bên nhận đã tiếp nhận đúng phạm vi |
| 10/01, 09:30 | P02 hoàn về, đối chiếu đủ danh mục; `CLOSE-114/01` được duyệt | Vụ sửa và thu hồi kết thúc, CHANGE-114/02 vẫn là yêu cầu riêng chưa được chấp thuận |

### 8.5 Bản bàn giao đã điền và kiểm tra cuối

Bản bàn giao giả lập `HANDOFF-114/02` không chỉ nói “đã sửa hợp đồng”. Nó ghi đủ kết quả và phạm vi còn giữ nguyên.

| Thành phần | Giá trị đã chốt trong case |
|---|---|
| Hợp đồng và đối tượng | POL-G114/P1, N17, COV-N17; không tạo người hoặc lần tham gia mới |
| Loại xử lý | Sửa tên hiển thị theo REVIEW-114/01; không phải sửa quyền lợi |
| Chênh lệch được phép | CERT-N17: “Lê Mình An” → “Lê Minh An” |
| Bộ thay thế | PACK-114/v2; CERT-N17/v2, thư giải thích `LETTER-114/02`; CERT-N18/v1, TC/3, BEN/2 được tái sử dụng đúng phiên bản theo danh mục |
| Quan hệ bản cũ | CERT-N17/v1 được thay thế để dùng hiện hành; bản gốc và bằng chứng giao v1 giữ trong lịch sử |
| Nội dung bảo hiểm | P1, kỳ, phí, N17, COV-N17, B09 và hạn mức 100 triệu giữ nguyên; không đưa 150 triệu của CHANGE-114/02 vào v2 |
| Bằng chứng kiểm tra | DIFF-114/01, ID-CHECK/4, CHECK-114/02 và REVIEW-114/01 |
| Căn cứ chốt | SNAP-114/r8 gồm DECL-114/v3, POL-DATA/5, UW-114/D2, TPL/8 đã sửa ánh xạ, danh mục tài liệu và tình trạng thu hồi lúc chốt, AUTH-SVC/3, AUTH-HR/2, EX-114/01 |
| Quyền và kết quả | OPS-04 được tạo theo phạm vi; AUTH-SVC-02 duyệt; nguồn xác nhận REISSUE-114/01; không dùng quyền gửi để thay quyền duyệt |
| Giao nhận và hệ thống nhận | DELIVERY-114/02, ACK-HR/02; biên nhận `ACK-SVC/02`, `ACK-CLAIM/02` ngày 09/01 |
| Thu hồi | P01, P02 đã nhận về theo biên bản; P03 lưu đúng trạng thái; E01 đã ngừng phân phối hiện hành, giữ lịch sử và thông tin thông báo |
| Phần ngoài phạm vi | CHANGE-114/02 còn chờ thẩm định/yêu cầu phù hợp; không coi đóng vụ sửa là từ chối hay chấp thuận tăng hạn mức |
| Kết thúc | CLOSE-114/01 ngày 10/01; người duyệt đóng đối chiếu đủ kết quả và không còn mục mở của REQ-114/01 |

Tại 10:15 ngày 08/01, cổng ghi kiểm tra lại SNAP-114/r8 vẫn là nền hiện hành; quyền lập/duyệt và EX-114/01 còn phù hợp. Ảnh chụp liên kết đúng DIFF-114/01, ID-CHECK/4, REVIEW-114/01, CHECK-114/02, dự thảo CERT-N17/v2 và LETTER-114/02, cùng các nguồn/phiên bản trong bảng; danh mục giữ nguyên CERT-N18/v1, TC/3, BEN/2. Trạng thái thu hồi ở ảnh chụp này là P01 đã về, P02 chưa về nhưng có EX-114/01 và P03 đã lưu đúng; kết quả RETURN-P02/01 ngày 10/01 không được gán ngược thành bằng chứng đã có ngày 08/01. Nguồn tạo chứng từ xác nhận ghi thành công cho đúng ý định REISSUE-114/01. Đây là dữ kiện của lời giải, không suy từ việc người dùng bấm nút. Việc thu hồi P02 hoàn tất sau đó được bổ sung vào hồ sơ đóng, không làm sai lệch ảnh chụp tình trạng ngày 08/01.

### 8.6 Sự kiện trước ngày cấp lại và hạn mức dùng chung

Ngày 09/01, một yêu cầu quyền lợi của N17 được nhận cho sự kiện ngày 05/01. Trong case, REVIEW-114/01 đã xác nhận việc sửa tên không đổi nội dung P1. Quyền lợi liên quan đến sự kiện vẫn được xét theo P1 có hiệu lực ngày 05/01, không phải bắt đầu lại từ ngày tạo CERT-N17/v2.

Giả định riêng cho phép tính trong case:

- Chi phí đủ điều kiện của sự kiện mới: 60 triệu đồng.
- Khấu trừ: 2 triệu đồng mỗi sự kiện, đã được áp dụng đúng một lần trong phép tính này.
- Hạn mức năm của cùng N17, quyền lợi và kỳ: 100 triệu đồng.
- Sổ `LIM-N17/7` trước khi xét mới có 40 triệu đã trả và 10 triệu đang giữ cho một sự kiện khác; không có điều chỉnh khác.
- Khoản giữ là số quyền lợi dự kiến tiêu dùng hạn mức, không phải tổng hóa đơn.
- Quy tắc giả lập `CLAIM-R/2` yêu cầu tính khả dụng sau cả khoản đã trả và khoản giữ hợp lệ.

```text
Khả dụng tại LIM-N17/7 = 100 - 40 - 10 = 50 triệu
Quyền lợi trước giới hạn còn lại = 60 - 2 = 58 triệu
Khoản có thể giữ cho yêu cầu mới = min(58, 50) = 50 triệu
Sau giữ: đã trả 40 + giữ cũ 10 + giữ mới 50 = 100 triệu
```

Sổ dùng mã N17–quyền lợi–kỳ và quan hệ sự kiện, không dùng mã tệp CERT-N17/v2 làm một tài khoản hạn mức mới. Nếu người nộp bổ sung chứng từ hoặc gửi lại cùng yêu cầu mới dưới mã tiếp nhận khác, phải nối vào cùng sự kiện sau khi xác minh, không giữ thêm 50 triệu lần nữa.

Nếu đồng thời có yêu cầu khác muốn giữ 8 triệu, không cho cả hai dựa vào cùng số khả dụng 50 rồi vượt 100. Cần một kết quả phân bổ được nguồn hạn mức chấp nhận trên cùng nền hiện tại; yêu cầu đến sau hoặc chưa chốt được phải tính lại theo trạng thái đã ghi. Bài không yêu cầu một cơ chế kỹ thuật cụ thể.

### 8.7 Các nhánh ngoại lệ của case

| Biến thể độc lập | Quyết định xử lý đúng | Không được làm |
|---|---|---|
| Xác minh cho thấy hai tên thuộc hai người khác nhau | Dừng nhánh sửa thể hiện, chuyển đánh giá sai chủ thể và tác động | Chỉ đổi tên để hai bản trông giống nhau |
| Bản v1 thể hiện hạn mức 150 nhưng nguồn nội bộ ghi 100 | Giữ cả bằng chứng, chuyển thẩm quyền xem xét nội dung giao kết/bất nhất | Sửa về 100 rồi mặc định sự kiện cũ chỉ được 100 |
| P02 chưa về và EX-114/01 chưa được duyệt | Chưa qua điều kiện thu hồi theo quy tắc case; có đầu mối xử lý ngoại lệ | Ghi “đã thu hồi” hoặc tự bỏ điều kiện |
| Nguồn tạo bản mới mất phản hồi | Đối soát REISSUE-114/01 tại nguồn; chưa tạo ý định cấp lại thứ hai | Cấp thêm một số tham gia hoặc bộ khác không liên kết |
| Nguồn xác minh REISSUE-114/01 thất bại trước ghi, chưa có v2 hoặc quan hệ thay thế nào được tạo | Giữ bằng chứng thất bại; kiểm tra lại nền, quyền và tình trạng thu hồi rồi mới thử lại cùng ý định theo quy tắc | Báo đã phát hành/giao v2, đặt lại hợp đồng hoặc nhân đôi giao dịch để bù lỗi |
| POL-DATA/6 đến trước khi chốt, sửa nhận diện N17 | Kiểm tra ảnh hưởng và kết luận lại; không dùng SNAP-114/r8 cũ | Ghi bản mới từ nền đã bị thay |
| HR-02 hết quyền nhận trước giao v2 | Kiểm tra người nhận hợp lệ, giữ lịch sử lần gửi đã có và cập nhật kế hoạch | Gửi tiếp dữ liệu nhạy cảm theo quyền cũ |
| Khách hàng gửi tài liệu mới cho CHANGE-114/02 | Gắn đúng yêu cầu tăng hạn mức, kiểm tra tác động nếu có; không sửa v2 tự động | Coi mọi tệp bổ sung đều là chứng cứ của REQ-114/01 |

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc sau là đề xuất cho sản phẩm/hệ thống giả lập, cần được nghiệp vụ duyệt trước triển khai thực tế.

### 9.1 Quy tắc cốt lõi

- **BR01:** Một yêu cầu sửa phải chỉ ra hợp đồng, kỳ, đối tượng/vai trò và tài liệu chịu ảnh hưởng; không chỉ có tên khách hàng.
- **BR02:** Mỗi mục chênh lệch phải có phân loại, căn cứ và kết quả; trường chưa kết luận không được sửa theo các trường đã duyệt.
- **BR03:** Sửa thể hiện không được tự thay mã người, mã tham gia, phạm vi, phí, hiệu lực hoặc quan hệ hạn mức.
- **BR04:** Bất nhất về quyền lợi hoặc nội dung giao kết phải qua thẩm quyền phù hợp; không mặc định dữ liệu thẩm định thay cho bằng chứng giao kết.
- **BR05:** Yêu cầu thay đổi mới phát hiện trong vụ sửa được tách hoặc liên kết bằng phạm vi rõ ràng, không đi nhờ quyền sửa lỗi.
- **BR06:** Thu hồi theo từng bản/kênh được biết; ngoại lệ không thu được phải có quyết định và kiểm soát thay thế, không tạo kết quả thu nhận giả.
- **BR07:** Bộ mới phải có danh mục thành phần và quan hệ thay thế; bản cũ giữ để đối chiếu lịch sử.
- **BR08:** Mốc chứng từ và mốc nội dung có hiệu lực được lưu riêng; mọi thay đổi hiệu lực cần căn cứ được duyệt.
- **BR09:** Cổng chốt phải kiểm tra lại nguồn, quyền và trạng thái ý định cấp lại tại lúc ghi; nền thay đổi thì đánh giá lại phần ảnh hưởng.
- **BR10:** Gửi lại cùng ý định không được tạo thêm tham gia, giao dịch phí hay hạn mức; kết quả chưa rõ phải được đối soát tại nguồn.
- **BR11:** Nơi nhận phụ thuộc xác nhận đúng phiên bản/phạm vi; thông báo gửi đi không tự chứng minh đã được tiếp nhận nghiệp vụ.
- **BR12:** Đóng vụ sửa không được đóng ngầm yêu cầu thay đổi mới, yêu cầu quyền lợi hoặc sự cố thông tin có mã riêng.

### 9.2 Tiêu chí Given–When–Then

| Mã | Given — điều kiện đã có | When — hành động | Then — kết quả phải kiểm chứng |
|---|---|---|---|
| AC01 | REQ-114/01 xác định N17 nhưng người nộp chưa có bằng chứng quyền yêu cầu | Tiếp nhận xử lý | Có thể ghi nhận phản ánh, nhưng chưa tạo bản sửa hoặc gửi bộ đầy đủ như thể quyền đã xác minh |
| AC02 | REVIEW-114/01 chỉ cho sửa tên hiển thị | Tạo CERT-N17/v2 | Tên đúng nguồn; mã tham gia, kỳ, phí, B09 và hạn mức vẫn giữ như phạm vi được duyệt |
| AC03 | CHANGE-114/02 đề nghị 150 triệu chưa được duyệt | Tạo bộ v2 của REQ-114/01 | Bộ v2 không chứa hạn mức 150; hai yêu cầu có quan hệ nhưng không dùng chung kết luận |
| AC04 | P02 chưa về, EX-114/01 chưa tồn tại | Kiểm tra điều kiện thu hồi theo case | Chưa đạt; lưu lý do, không đổi trạng thái P02 thành đã nhận |
| AC05 | P02 chưa về nhưng EX-114/01 đã cho phép tiếp tục có điều kiện | Kiểm tra lại đúng tình trạng và quyền | Có thể cấp lại trong phạm vi ngoại lệ; nhiệm vụ thu hồi P02 vẫn mở |
| AC06 | PACK-114/v2 giữ CERT-N18/v1 và TC/3 theo danh mục | Nghiệm thu bộ mới | Đủ thành phần, không nhân bản quyền lợi N18 hoặc đổi nhầm phiên bản điều khoản |
| AC07 | Nguồn đã ghi REISSUE-114/01 nhưng giao diện mất phản hồi | Người dùng thử lại | Tra cứu cùng ý định và dùng kết quả nguồn; không tạo tham gia hoặc bộ mới độc lập |
| AC08 | POL-DATA/6 xuất hiện trước chốt và có thay đổi nhận diện | Ghi từ SNAP-114/r8 cũ | Chặn sử dụng kết quả cũ; kiểm tra ảnh hưởng và cập nhật căn cứ trước khi phát hành |
| AC09 | Bản sửa chỉ thay thể hiện tên, P1 không đổi theo REVIEW-114/01 | Xét sự kiện ngày 05/01 nhận ngày 09/01 | Dùng P1 đúng ngày sự kiện; không dùng ngày tạo v2 để xóa khoảng bảo vệ hoặc đặt lại hạn mức |
| AC10 | LIM-N17/7 trước đó có khả dụng 50; trên LIM-N17/8, cùng sự kiện đã giữ 50 | Tiếp nhận lại hoặc bổ sung chứng từ cùng sự kiện | Gắn đúng yêu cầu sau xác minh; không tạo thêm khoản giữ 50 từ lần tiếp nhận mới |
| AC11 | Một nơi nhận mới chỉ trả ACK kỹ thuật, chưa xác nhận áp dụng quan hệ thay thế | Đóng vụ sửa | Giữ rõ việc cần đối soát; không ghi nhận mọi hệ thống đã cập nhật nghiệp vụ |
| AC12 | P01/P02 đã về, P03 lưu đúng, E01 ngừng phân phối hiện hành, nơi nhận đã đối soát theo kế hoạch | Duyệt CLOSE-114/01 | Đóng REQ-114/01 với bằng chứng, không tự đóng CHANGE-114/02 chưa có kết quả |
| AC13 | Nguồn xác minh REISSUE-114/01 thất bại trước ghi, chưa tạo v2 hoặc quan hệ thay thế | Thử lại sau khi quyền và nền đã được kiểm lại | Tiếp tục cùng ý định nếu còn đủ điều kiện; chỉ ghi thành công khi có kết quả nguồn, không biến thất bại này thành mất phản hồi chưa rõ hoặc báo đã giao |

## 10. Hồ sơ bổ sung, trùng và thay đổi đồng thời

### 10.1 Bổ sung phải trả lời đúng mục thiếu

Một tệp có thể giúp xác minh tên nhưng không chứng minh quyền đại diện. Cần gắn phản hồi vào mục cần làm rõ: danh tính, nội dung được chấp thuận, quyền nhận, bản cũ hay phương án mới. Kết quả của từng mục có người đánh giá và phạm vi sử dụng.

Nếu người dùng gửi bản chỉnh sửa, lưu quan hệ thay thế với bản trước. Không xóa tài liệu đã được dùng cho một quyết định lịch sử. Nếu kết luận dựa vào bản cũ cần xem lại, tạo tác vụ đánh giá ảnh hưởng thay vì âm thầm thay tệp đính kèm.

### 10.2 Phân biệt các kiểu trùng

| Kiểu trùng | Dấu hiệu | Hành động cần có |
|---|---|---|
| Trùng lần gửi | Cùng ý định, cùng tài liệu, người nộp nhấn nhiều lần | Một vụ xử lý; nhiều biên nhận tiếp nhận nếu cần, không nhiều bản thay thế độc lập |
| Nhiều người báo cùng lỗi | Đại lý và bên mua cùng báo CERT-N17/v1 | Liên kết phản ánh vào cùng lỗi, xác minh quyền giao tiếp riêng từng người |
| Tài liệu bổ sung trùng nội dung | Cùng bản được tải qua hai kênh | Giữ nguồn tiếp nhận, không tự coi là hai bằng chứng độc lập |
| Yêu cầu khác cùng hợp đồng | Một vụ sửa tên, một vụ đổi người thụ hưởng | Không gộp chỉ theo số hợp đồng; đánh giá khả năng ảnh hưởng và thứ tự chốt |
| Tái phát lỗi ở bộ khác | Cùng mẫu lỗi nhưng nhiều hợp đồng | Có sự cố chung và từng phạm vi hợp đồng; không tự sửa hàng loạt ngoài kết luận được duyệt |
| Hồ sơ quyền lợi nộp lại sau cấp lại | Cùng sự kiện nhưng khác mã tài liệu tham chiếu | Đối chiếu quan hệ người–sự kiện–quyền lợi, không đặt lại hạn mức |

### 10.3 Hai yêu cầu sửa cùng một bộ

Giả sử vụ A sửa tên và vụ B sửa chỉ định thụ hưởng. Nếu B được duyệt trong khi A đang tạo dự thảo, có ba khả năng cần quy tắc rõ:

- A phải kiểm tra lại và tạo bộ từ nền mới đã duyệt, giữ đủ chấp thuận của B.
- A và B được gộp thành một bộ thay thế có hai phạm vi và hai căn cứ đầy đủ.
- Một vụ được tạm giữ để vụ còn lại chốt trước, sau đó đánh giá ảnh hưởng.

Không chọn cách thứ tư là phát hành bản A từ nền cũ rồi vô tình xóa thay đổi B. Mọi phương án cần xác định quan hệ thay thế, bản nào là hiện hành và bộ nào đã được giao cho người nào.

Nếu một giao dịch giữ hạn mức hoặc thu phí chạy đồng thời, vụ sửa chứng từ không được tự điều chỉnh sổ đó để khớp bản mới. Chỉ nghiệp vụ đã được duyệt mới được tạo điều chỉnh, có tham chiếu và không làm mất dấu giao dịch gốc.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Dùng “hủy hợp đồng” để mở nút cấp lại | Có thể ghi sai tình trạng nghĩa vụ, phí và yêu cầu quyền lợi | Tách lệnh chứng từ khỏi xử lý hiệu lực hợp đồng |
| Coi mọi lỗi tên là lỗi hành chính | Sửa nhầm người, vai trò hoặc phạm vi bảo hiểm | Xác minh cùng chủ thể và đánh giá tác động trước phân tuyến |
| Lấy nguồn cập nhật mới nhất làm đúng tuyệt đối | Gạt bỏ nội dung đã giao kết hoặc bằng chứng khách hàng có | Bảng nguồn và kết luận xử lý bất nhất theo thẩm quyền |
| Thu hồi bằng cách xóa bản cũ | Mất dấu bản đã giao và căn cứ sự kiện lịch sử | Giữ bản bất biến, quan hệ thay thế và quyền truy cập thích hợp |
| Đánh dấu toàn bộ bản giấy đã về từ một biên nhận | Bỏ sót bản đang lưu hành | Danh mục từng bản và kết quả thực tế; ngoại lệ riêng |
| Khẳng định đã xóa mọi PDF bên ngoài | Tạo kỳ vọng không thể kiểm chứng | Chỉ báo điều đã kiểm soát: ngừng phân phối, thông báo, phản hồi đã nhận |
| Đổi ngày hiệu lực thành ngày in lại | Tạo khoảng trống hoặc kỳ bảo hiểm giả | Lưu riêng thời gian nội dung và thời gian chứng từ |
| Cấp lại tạo mã tham gia/hạn mức mới | Nhân đôi quyền lợi hoặc xóa lịch sử sử dụng | Giữ đúng định danh và sổ quyền lợi theo phạm vi |
| Đưa thay đổi mới vào bản sửa lỗi | Vượt quyền duyệt, thiếu thẩm định và chấp thuận | Tách dòng/yêu cầu, quyết định và điều kiện phát hành |
| Chỉ kiểm trường đã sửa | Thay nhầm phí, điều khoản, người thụ hưởng hoặc trang không liên quan | Kiểm cả chênh lệch được phép và phần buộc giữ nguyên |
| Dùng kết quả kiểm trước khi nền đổi | Phát hành lại bản lỗi thời hoặc mất thay đổi vừa chốt | Kiểm tra lại nền và quyền tại hành động ghi/gửi |
| Thử lại bằng một ý định mới khi mất phản hồi | Tạo nhiều bộ hiện hành, nhiều giao dịch liên quan | Đối soát cùng ý định ở nguồn trước khi tạo mới |
| Đồng nhất giao cho đại lý với giao cho bên mua | Báo sai hoàn tất, sai mốc phụ thuộc vào giao nhận | Lưu từng chặng, quyền nhận và căn cứ của mốc giao hợp lệ |
| Coi đóng vụ sửa là đóng mọi hồ sơ liên quan | Mất yêu cầu tăng quyền lợi hoặc yêu cầu bồi thường đang chờ | Đóng theo mã và phạm vi; chuyển trách nhiệm có biên nhận |
| Gửi toàn bộ hồ sơ nguồn cho mọi nơi nhận | Lộ thông tin không cần thiết | Phạm vi dữ liệu tối thiểu và quyền nhận theo nhiệm vụ |

## 12. Bài thực hành

Mỗi bài độc lập với ví dụ chính và với các bài khác. Tất cả quy tắc và dữ kiện dưới đây là giả lập. Không sử dụng kết quả một bài làm đầu vào bài sau.

### Bài 1 — Phân loại trước khi sửa

**Đầu vào:** Hợp đồng tài sản `P-A`, bên mua và người được bảo hiểm là Công ty Ánh Dương. Tài sản được nhận bảo hiểm là kho `LOC-01` tại số 20 đường H, thể hiện đúng trong bản khai đã xác nhận, quyết định và dữ liệu hợp đồng. Bản PDF ghi số 02 đường H do mẫu đảo vị trí chữ số. Một yêu cầu khác của cùng bên mua xin đổi kho được bảo hiểm sang `LOC-02` tại số 30 đường K từ tháng tới; yêu cầu này chưa được thẩm định hoặc chấp thuận. Người đại diện hợp lệ đã gửi cả hai nội dung trên một thư.

**Đầu ra:** Lập hai dòng chênh lệch với phân loại, căn cứ cần kiểm và hành động được phép ngay. Nêu một điều không được tự suy ra từ việc các nguồn nội bộ đang thống nhất.

### Bài 2 — Đóng phần nào khi bản giấy chưa thu được?

**Đầu vào:** Vụ `R-B` sửa một lỗi trình bày đã được duyệt, không đổi quyền lợi. Có ba bản giấy sai: B1 đã về kho, B2 đang trong quá trình hoàn trả, B3 thất lạc. Quy tắc sản phẩm mẫu cho phép cấp bản thay thế khi có ngoại lệ được trưởng dịch vụ phê duyệt; thông báo cho người nhận cũ là điều kiện phải hoàn tất để đóng toàn bộ vụ việc. Ngoại lệ `EX-B/1` đã cho phép B2/B3 chưa về, yêu cầu theo dõi B2 và ghi nhận không thể thu B3 sau xác minh. Bản mới đã phát hành đúng và bên mua đã nhận, nhưng chưa có bằng chứng gửi thông báo cho nơi từng giữ B3. Không có người khác được ủy quyền tự bỏ điều kiện thông báo.

**Đầu ra:** Nêu trạng thái ba bản cũ, phần nào đã hoàn tất, điều gì còn chặn đóng toàn bộ và bằng chứng cần bổ sung. Không được biến ngoại lệ thành biên nhận vật lý.

### Bài 3 — Bản cấp lại và hạn mức không nhân đôi

**Đầu vào:** Sản phẩm nội trú mẫu của người `N-C` có hạn mức năm 120 triệu, không có giới hạn phụ khác trong bài; khấu trừ 3 triệu mỗi sự kiện, không đồng chi trả. Việc cấp `CERT-C/v2` ngày 12/03 chỉ sửa cách viết tên; kết luận đã duyệt xác nhận quyền lợi và kỳ không đổi. Sự kiện S3 xảy ra 10/03, chi phí đủ điều kiện 50 triệu. Sổ trước S3 có 60 triệu đã trả và 15 triệu đang giữ cho S2. Quy tắc tính khả dụng trừ cả đã trả và giữ hợp lệ. Chưa giữ cho S3. Ngày 14/03 người nộp gửi bổ sung cho S3 dưới mã tiếp nhận mới, không tăng chi phí và không phải sự kiện mới.

**Đầu ra:** Tính khoản có thể giữ cho S3 và tổng sử dụng sau giữ. Nêu cách xử lý lần bổ sung ngày 14/03 và căn cứ phiên bản phải dùng. Không tự tạo một hạn mức mới từ CERT-C/v2.

### Bài 4 — Mất phản hồi khi phát hành lại

**Đầu vào:** Nguồn phát hành nhận ý định `RE-D/01` cho hợp đồng `P-D`, người `N-D`, thay tài liệu v1 bằng v2, không đổi nội dung bảo hiểm. Máy người dùng không nhận được phản hồi. Một người khác đề nghị bấm “cấp bộ mới” và chọn ý định `RE-D/02`. Quy tắc mẫu yêu cầu đối soát ý định cũ trước; chỉ cùng người có quyền mới được tiếp tục. Khi tra nguồn bằng RE-D/01, nguồn trả về: đã ghi thành công `DOC-D/v2`, có mã xác nhận, chưa có kết quả giao nhận. Các dữ kiện nguồn và quyền không thay đổi trong bài.

**Đầu ra:** Viết luồng xử lý ngắn, nêu rõ điều đã xong/đang chờ, cách xử lý đề nghị RE-D/02 và hai tiêu chí Given–When–Then. Không tạo biên nhận giao nhận chưa có.

### Bài 5 — Thiết kế cổng chốt và bản bàn giao

**Đầu vào hiện tại:** Vụ `R-E` được phép sửa tên hiển thị của người `N-E` trên `CERT-E/v1` thuộc `P-E/P1`, không đổi kỳ, phí, hạn mức 90 triệu hay người thụ hưởng `BEN-E`. Nguồn gồm `DECL-E/3`, dữ liệu hợp đồng `PD-E/5`, kết luận `REV-E/2`, mẫu `TPL-E/4` và danh mục `MAN-E/7`. Quyền `AUTH-E/3` cho `OPS-E` lập/chuyển, `APP-E` duyệt; bên mua có người nhận `REC-E` đã xác minh đúng quyền. Chỉ có một bản giấy sai E1; đã thu về và đối chiếu bằng `RETURN-E/1`. Chưa có bản thay thế được ghi tại nguồn. Dự thảo v2 đã qua kiểm tra nội dung, nhưng chưa thực hiện cổng chốt. Không có đề nghị tăng quyền lợi trong dữ kiện hiện tại.

**Các biến thể độc lập, không cộng dồn:**

- **A:** Ngay trước ghi, tất cả nguồn/quyền giữ nguyên và nguồn xác nhận chưa có ý định cấp lại thành công khác. Sau lệnh ghi, nguồn xác nhận `RE-E/1` thành công, nhưng chưa có bằng chứng giao cho REC-E.
- **B:** Trước ghi xuất hiện `PD-E/6`, thay thông tin nhận diện N-E; chưa có đánh giá ảnh hưởng.
- **C:** Quyền lập/chuyển của OPS-E bị thu hồi trước khi ghi; quyết định REV-E/2 không bị hủy theo dữ kiện.
- **D:** Lệnh ghi của ý định RE-E/1 mất phản hồi, chưa tra được kết quả nguồn. Không có dữ kiện khẳng định đã ghi hoặc chưa ghi.
- **E:** Nguồn xác minh RE-E/1 thất bại trước khi tạo bản v2 hoặc quan hệ thay thế; chưa có kết quả thành công. Nguồn, phạm vi và quyền vẫn như đầu vào sau kiểm lại, RETURN-E/1 còn phù hợp. Chưa thực hiện lần thử lại.

**Đầu ra:** Thiết kế bảng quyết định năm dòng A–E, liệt kê thành phần ảnh chụp trước chốt, viết bản bàn giao đã điền cho A và năm GWT bao phủ năm nhánh. Trong bản bàn giao A phải tách ghi phát hành thành công khỏi giao nhận còn chờ; không tự tạo mã biên nhận của khách hàng.

## 13. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Đáp án gợi ý bài 1 — Hai nội dung, hai căn cứ</summary>

| Dòng | Phân loại và kiểm tra | Hành động |
|---|---|---|
| PDF 02 → 20 đường H cho LOC-01 | Có dấu hiệu sai thể hiện; vẫn phải kiểm đúng tài sản, bản đã giao và kết luận thẩm quyền về ảnh hưởng của bất nhất | Khoanh vùng chứng từ, đối chiếu và xin duyệt sửa theo phạm vi; chưa tự chốt chỉ từ việc dễ sửa |
| LOC-01 → LOC-02 tại địa chỉ khác | Yêu cầu thay đối tượng/địa điểm rủi ro từ mốc mới | Tách yêu cầu thay đổi, chuyển đánh giá rủi ro, phí và chấp thuận theo sản phẩm; không đưa LOC-02 vào bản sửa thể hiện |

Nguồn nội bộ thống nhất không tự chứng minh nội dung pháp lý đối với bên mua hoặc bên thứ ba đã rõ. Cần giữ PDF sai và bằng chứng giao, kết luận cách xử lý theo thẩm quyền. Sửa một chứng từ không cho phép tự thay kho hoặc xóa quyền lợi của sự kiện đã xảy ra.

</details>

<details>
<summary>Đáp án gợi ý bài 2 — Ngoại lệ không làm biến mất việc còn mở</summary>

- B1: đã nhận về theo bằng chứng; lưu đúng trạng thái và lịch sử.
- B2: đang thu hồi, tiếp tục theo dõi; không ghi đã nhận.
- B3: thất lạc; chỉ được ghi kết quả không thể thu sau xác minh đúng điều kiện EX-B/1, không coi là đã thu.
- Phát hành bản thay thế và giao bên mua đã hoàn tất theo dữ kiện bài.
- Việc thông báo cho nơi từng giữ B3 chưa có bằng chứng. Điều kiện đó còn mở; chưa được đóng toàn bộ như đã xử lý hết.

Cần bổ sung kết quả gửi/nhận hoặc kết luận xử lý ngoại lệ mới từ đúng người được quyền nếu thực tế không thể hoàn tất. Ngoại lệ EX-B/1 đã có không được diễn giải thành quyền bỏ mọi điều kiện. Có thể báo tiến độ “bản mới đã giao; thu hồi B2 và thông báo liên quan B3 còn theo dõi”, đúng với phạm vi đã biết.

</details>

<details>
<summary>Đáp án gợi ý bài 3 — Cùng người, cùng kỳ, cùng sổ</summary>

```text
Khả dụng trước S3 = 120 - 60 - 15 = 45 triệu
Sau khấu trừ của S3 = 50 - 3 = 47 triệu
Khoản có thể giữ S3 = min(47, 45) = 45 triệu
Tổng sau giữ = 60 + 15 + 45 = 120 triệu
```

CERT-C/v2 không tạo thêm 120 triệu. Đối chiếu kết luận cấp lại và nội dung hợp đồng có hiệu lực ngày 10/03; ngày tạo tài liệu 12/03 không loại S3 ra khỏi khoảng bảo vệ trong dữ kiện.

Lần bổ sung 14/03 được xác minh và liên kết S3. Không áp dụng khấu trừ thêm như một sự kiện khác, không giữ thêm 45 triệu và không tính lại số đã trả/giữ bằng cách quên giao dịch trước. Nếu nội dung bổ sung thực sự thay đổi chi phí hoặc kết luận, cần một bước đánh giá/điều chỉnh riêng có dấu vết, nhưng biến thể đó không nằm trong đề.

</details>

<details>
<summary>Đáp án gợi ý bài 4 — Tiếp tục đúng kết quả nguồn đã có</summary>

1. Giữ RE-D/01 là ý định đang đối soát, không tạo RE-D/02 như một lần cấp lại độc lập.
2. Xác minh quyền người thao tác và dùng mã xác nhận nguồn cho DOC-D/v2.
3. Hiển thị phần tạo bản thay thế đã thành công, phần giao nhận chưa có kết quả.
4. Tiếp tục đúng tác vụ phân phối DOC-D/v2 theo người nhận và quyền được duyệt; theo dõi kết quả, không tạo một hợp đồng/quyền lợi mới.
5. Liên kết lần nhấn thử lại vào nhật ký, không làm mất lần phản hồi bị thiếu.

Hai GWT ví dụ:

- Given nguồn ghi RE-D/01 đã thành công với DOC-D/v2, When người dùng thử lại sau mất phản hồi, Then trả về đúng kết quả đã có và không tạo tài liệu/ý định độc lập cho cùng việc.
- Given chưa có kết quả giao DOC-D/v2, When hiển thị tiến độ hoặc bàn giao, Then ghi “đã tạo bản thay thế, chờ giao/đối soát giao”, không ghi khách hàng đã nhận.

</details>

<details>
<summary>Đáp án gợi ý bài 5 — Năm nhánh và bản bàn giao có giới hạn</summary>

Ảnh chụp đề xuất `SNAP-E/r7` cần chỉ đúng P-E/P1, N-E, phạm vi tên hiển thị, DECL-E/3, PD-E/5, REV-E/2, TPL-E/4, MAN-E/7, kết quả kiểm dự thảo, RETURN-E/1, AUTH-E/3, người nhận REC-E và trạng thái ý định ở nguồn. Ảnh chụp là bộ căn cứ để kiểm tra, không tự chứng minh việc ghi đã thành công.

| Nhánh | Kết luận | Hành động và giới hạn |
|---|---|---|
| A | Có thể chốt theo nền còn hợp lệ; sau đó có RE-E/1 thành công | Ghi bản mới/quan hệ thay thế đúng phạm vi, dùng kết quả nguồn; giao REC-E còn chờ |
| B | Kết quả kiểm cũ không đủ cho PD-E/6 | Giữ bằng chứng, đánh giá ảnh hưởng nhận diện và duyệt lại phần cần thiết; chưa phát hành từ SNAP-E/r7 |
| C | OPS-E không còn quyền hành động tại chốt | Chặn thao tác và chuyển người có quyền theo quy trình; không tự hủy REV-E/2 hoặc hợp đồng |
| D | Kết quả ghi chưa rõ | Đối soát RE-E/1 tại nguồn; chưa nói thành công/thất bại và không tạo ý định mới cho cùng việc |
| E | Đã xác minh thất bại trước ghi, khác nhánh D | Có thể tiếp tục thử lại cùng ý định theo quy tắc vì nền/quyền đã kiểm lại còn đạt; hiện chưa có v2, không báo thành công hoặc giao nhận |

Bản bàn giao A có thể ghi:

| Thành phần | Giá trị theo dữ kiện |
|---|---|
| Hợp đồng/đối tượng | P-E/P1, N-E; sửa tên hiển thị trên CERT-E |
| Quyết định | REV-E/2; không đổi kỳ, phí, 90 triệu hoặc BEN-E |
| Nguồn kiểm | DECL-E/3, PD-E/5, TPL-E/4, MAN-E/7, kiểm dự thảo và RETURN-E/1 |
| Thẩm quyền | OPS-E lập/chuyển, APP-E duyệt theo AUTH-E/3 còn phù hợp ở nhánh A |
| Kết quả nguồn | RE-E/1 thành công, bản thay thế v2; quan hệ với v1 được ghi theo phạm vi |
| Phân phối | REC-E là người nhận đã xác minh; chưa có bằng chứng giao, không đặt mã ACK giả |
| Việc tiếp theo | Giao đúng v2, đối soát kết quả với REC-E và nơi nhận liên quan, rồi đánh giá điều kiện đóng |

Năm GWT:

1. Given nguồn/quyền và phạm vi A còn khớp, When chốt và nhận xác nhận thành công RE-E/1, Then ghi kết quả v2 đúng P-E/P1, giữ nguyên nội dung đã nêu và để giao nhận còn chờ.
2. Given PD-E/6 đến trước ghi và chưa đánh giá ảnh hưởng, When dùng kết quả cũ để chốt, Then chưa cho phát hành, mở đánh giá lại phần nhận diện, giữ dấu phiên bản nguồn.
3. Given quyền OPS-E bị thu hồi nhưng REV-E/2 chưa bị hủy, When OPS-E ghi/chuyển, Then chặn hành động do thiếu quyền, không kết luận quyết định hoặc hợp đồng bị hủy.
4. Given RE-E/1 mất phản hồi và nguồn chưa được đối soát, When thử lại, Then giữ trạng thái chưa rõ và tra cứu đúng ý định trước khi tạo tác vụ có thể trùng.
5. Given nguồn xác minh RE-E/1 thất bại trước ghi và nền/quyền/RETURN-E/1 vẫn đạt sau kiểm lại, When chuẩn bị thử lại, Then tiếp tục đúng ý định theo quy tắc, giữ kết quả thất bại trước đó và chưa báo v2 đã có hoặc đã giao cho đến khi có bằng chứng tương ứng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao thu hồi toàn bộ bản giấy không tự chứng minh hợp đồng đã hết hiệu lực?
2. Khi tên chỉ sai một dấu, cần xác minh những gì trước khi coi là lỗi thể hiện?
3. Một yêu cầu tăng hạn mức đi kèm báo lỗi có được đưa luôn vào bản cấp lại không?
4. Vì sao cần lưu ngày tạo bản thay thế và ngày hiệu lực nội dung riêng nhau?
5. Cổng khách hàng đã ẩn tệp cũ có đủ để khẳng định không còn ai dùng được bản cũ không?
6. Cần xử lý thế nào khi mất phản hồi sau lệnh cấp lại?
7. Bản mới có mã tài liệu khác thì lịch sử đã trả và khoản đang giữ hạn mức được xử lý ra sao?
8. Khi nào có thể nói vụ sửa đã đóng, và việc đóng đó có ảnh hưởng gì tới yêu cầu thay đổi riêng đang chờ?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Thu hồi là kết quả quản lý chứng từ; hiệu lực và nghĩa vụ phải dựa vào căn cứ riêng của hợp đồng và quyết định được phép. Bản đã giao, sự kiện hoặc quyền của bên liên quan không biến mất chỉ vì đã lấy lại giấy.
2. Kiểm cùng chủ thể, định danh và vai trò, nguồn đã xác nhận, bản đã giao, tác động tới phí/quyền lợi/hiệu lực và kết luận thẩm quyền về phạm vi sửa.
3. Không. Đó là nội dung thay đổi cần phạm vi, quyền, thẩm định/phí/chấp thuận phù hợp. Có thể liên kết hoặc gộp gói sau khi đủ căn cứ, không đi nhờ quyền sửa lỗi.
4. Một mốc là hoạt động tạo chứng từ, một mốc xác định nội dung quyền/nghĩa vụ được áp dụng. Gộp hai mốc có thể gây khoảng trống bảo vệ, hồi tố sai hoặc đặt lại hạn mức.
5. Không. Người nhận có thể đã tải, in hoặc chuyển bản sao. Chỉ báo việc kiểm soát đã làm và kết quả có bằng chứng, giữ lịch sử để đối chiếu.
6. Đối soát ý định ở nguồn, phân biệt chưa rõ với thất bại đã xác minh. Nếu đã thành công thì tiếp tục đúng bản; không tạo một ý định độc lập dẫn tới trùng.
7. Giữ và liên kết đúng người/quyền lợi/kỳ/sự kiện. Sửa tài liệu không tự tạo sổ mới hoặc xóa giao dịch. Điều chỉnh sổ chỉ theo nghiệp vụ được duyệt, có tham chiếu.
8. Khi mọi điều kiện trong phạm vi sửa/thu hồi/giao nhận/đối soát đã có kết quả hoặc được chuyển trách nhiệm đúng quy tắc, có người duyệt đóng và bằng chứng. Yêu cầu riêng vẫn theo trạng thái và thẩm quyền của nó, không tự được chấp thuận hoặc hủy.

</details>

## 15. Checklist nghiệm thu đặc tả

- [ ] Tên tác vụ phân biệt rõ thu hồi chứng từ, sửa nội dung, cấp lại và hủy/chấm dứt hợp đồng.
- [ ] Mỗi chênh lệch xác định đúng hợp đồng, kỳ, người/tài sản, vai trò và tài liệu.
- [ ] Đã kiểm quyền báo lỗi, yêu cầu, xác nhận, duyệt và nhận tài liệu theo từng hành động.
- [ ] Có nguồn và phiên bản hỗ trợ cho giá trị cũ, giá trị đề nghị và giá trị được duyệt.
- [ ] Không mặc định nguồn nội bộ hoặc nguồn mới nhất giải quyết mọi bất nhất nội dung giao kết.
- [ ] Đã tách sửa thể hiện khỏi thay đổi rủi ro, phí, quyền lợi, người thụ hưởng và hiệu lực.
- [ ] Có danh mục tài liệu bị thay và thành phần phải giữ nguyên trong bộ mới.
- [ ] Có danh sách bản giấy, bản điện tử, kênh và nơi nhận đã biết của bộ sai.
- [ ] Ngoại lệ thu hồi ghi đúng kết quả, người duyệt và kiểm soát thay thế, không tạo biên nhận giả.
- [ ] Bản cũ được lưu theo quyền và có quan hệ thay thế, không bị xóa lịch sử.
- [ ] Ngày tạo/giao chứng từ tách khỏi lịch sử hiệu lực nội dung hợp đồng.
- [ ] Không tự đặt lại thời gian cân nhắc, thời gian chờ, phí hoặc kỳ bảo hiểm từ ngày in lại.
- [ ] Cổng chốt kiểm tra lại nền nguồn, quyền, điều kiện và ý định đã tồn tại ở nguồn.
- [ ] Có nhánh mất phản hồi, thất bại đã xác minh, thử lại và xung đột đồng thời.
- [ ] Kiểm cả trường sửa và phần không được phép đổi, không chỉ so tổng phí/số trang.
- [ ] Hệ thống quyền lợi truy được phiên bản có hiệu lực ngày sự kiện và căn cứ sửa.
- [ ] Bổ sung và yêu cầu trùng không tạo thêm tham gia, khoản giữ hoặc hạn mức.
- [ ] Bản bàn giao tách lập/gửi/nhận kỹ thuật/tiếp nhận nghiệp vụ và việc còn mở.
- [ ] Phân phối theo dữ liệu tối thiểu, đúng người nhận và quyền đang phù hợp.
- [ ] Đóng vụ sửa có bằng chứng và không đóng ngầm các yêu cầu thay đổi/quyền lợi có mã riêng.

Trọng tâm áp dụng: mỗi lần cấp lại phải nối được **sai sót → căn cứ kết luận → phạm vi sửa → bản thay thế → giao nhận → lịch sử hiệu lực và hạn mức**. Nếu một mắt xích chưa được chứng minh, trạng thái cần nói rõ đang chờ gì thay vì dùng bản PDF mới để che khoảng trống đó.

## 16. Tài liệu tham khảo và cách sử dụng

1. [Chính phủ — Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu Điều 17–20 và Điều 24 khi xác định căn cứ nội dung, chứng từ và cách xử lý bất nhất. Nguồn này không quy định nguyên trạng thái hay luồng cấp lại giả lập trong bài.
2. [AIA Việt Nam — Kiểm tra, thay đổi thông tin hợp đồng bảo hiểm](https://www.aia.com.vn/vi/dich-vu/thay-doi-thong-tin-hop-dong.html) và [phiếu POS02_2026.11](https://www.aia.com.vn/content/dam/vn-wise/dich-vu/thay-doi-thong-tin-hop-dong-bao-hiem/2026/POS02-PYC-dieu-chinh-noi-dung-HDBH-2026-11.pdf). Ví dụ thực tế về việc phân loại nội dung yêu cầu; phải kiểm mẫu, sản phẩm và quy định áp dụng cho hồ sơ cụ thể, không sao chép điều kiện của một doanh nghiệp thành quy tắc chung.
3. [AIA Việt Nam — mẫu báo mất/yêu cầu cấp lại phó bản POS08_201410V3](https://www.aia.com.vn/content/dam/vn/vi/form-library/Yeu-cau-cap-lai-pho-ban-hoac-bao-mat-hop-dong-bao-hiem.pdf). Đây là **biểu mẫu lịch sử năm 2014**, dùng để quan sát việc tách bản gốc/phó bản, người nhận và cam kết liên quan; không dùng làm hướng dẫn thủ tục hiện hành hoặc suy ra hậu quả pháp lý cho mọi vụ sửa thông tin. Nguồn được mở ngày 17/12/2026.
