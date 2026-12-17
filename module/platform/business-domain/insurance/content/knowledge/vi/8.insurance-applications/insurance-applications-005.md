# Khai báo bảo hiểm hiện hữu và lịch sử yêu cầu bồi thường

> Một hợp đồng đang có hiệu lực và một hồ sơ bồi thường đang chờ xử lý là hai loại thông tin khác nhau, nhưng cần được nối đúng người, đối tượng và thời gian. Khai báo tốt không chỉ trả lời “có hay không”, mà còn giúp người thẩm định phân biệt điều đã xác nhận, điều khách hàng chưa biết và điều còn phải đối chiếu, không tự biến một dấu hiệu bất thường thành kết luận gian lận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Đặc tả phần khai báo bảo hiểm khác theo từng người được bảo hiểm, tài sản và quyền lợi, thay vì chỉ theo bên mua.
- Tách trạng thái hợp đồng, trạng thái hồ sơ yêu cầu và trạng thái thanh toán.
- Thiết kế khoảng lịch sử, ngày chốt dữ liệu và các câu trả lời chưa xác định mà không mất dấu thông tin.
- Phân biệt nhiều hợp đồng, nhiều quyền lợi, hồ sơ bổ sung và yêu cầu gửi trùng.
- Chuẩn bị bộ bàn giao thẩm định có nguồn chứng minh và phiên bản xác nhận của đúng chủ thể.
- Nêu được cách nối khai báo với phiên bản hợp đồng tại ngày sự kiện và sổ hạn mức dùng chung theo sản phẩm.

## 1. Phạm vi nghiệp vụ và giới hạn của khai báo

Bài học nằm trong quy trình lập hồ sơ tham gia bảo hiểm: thu thập, xác nhận và bàn giao thông tin về các bảo hiểm đã có cùng các yêu cầu bồi thường hoặc trả tiền bảo hiểm trước đây. Bài không thay thế quy trình thẩm định rủi ro, không quy định biểu phí và không hướng dẫn khách hàng lựa chọn hay hủy một sản phẩm.

Tất cả tên người, doanh nghiệp, hợp đồng, thời điểm, số tiền và quy tắc trong ví dụ dưới đây đều là dữ liệu học tập giả lập. Chúng không phải điều kiện của bất kỳ doanh nghiệp bảo hiểm thực tế nào. Khi triển khai, phải dùng bộ câu hỏi, phạm vi thu thập, quy tắc sản phẩm và phân quyền đã được doanh nghiệp phê duyệt.

Phần khai báo phục vụ ba câu hỏi khác nhau:

| Câu hỏi | Đầu vào cần thu thập | Điều không được suy ra tự động |
|---|---|---|
| Người hoặc tài sản này đã có bảo hiểm nào? | Hợp đồng, quyền lợi, đối tượng, thời hạn, trạng thái, nguồn thông tin | Có nhiều hợp đồng đồng nghĩa bị cấm tham gia thêm |
| Đã có sự kiện và yêu cầu nào cần khai báo? | Sự kiện, ngày xảy ra, mã hồ sơ, số yêu cầu, kết quả, khoản đã trả | Đã từng yêu cầu đồng nghĩa sẽ bị từ chối |
| Có điều gì cần làm rõ trước khi thẩm định? | Thông tin thiếu, khác biệt giữa lời khai và chứng từ, phần chưa xác minh | Khác biệt dữ liệu đồng nghĩa khách hàng cố ý che giấu |

BA phải làm rõ đầu ra của phân hệ này là **bộ dữ liệu khai báo có thể kiểm chứng**, không phải một quyết định chi trả hay chấp thuận bảo hiểm thay cho bộ phận có thẩm quyền.

## 2. Căn cứ đọc và cách chuyển thành yêu cầu hệ thống

Luật Kinh doanh bảo hiểm đặt ra trách nhiệm cung cấp thông tin khi giao kết. Việc xử lý vi phạm có điều kiện pháp lý riêng, không thể chỉ dựa vào một ô bỏ trống. Điều 49 quy định bảo hiểm trùng trong bối cảnh bảo hiểm tài sản; không nên lấy tên gọi đó gắn cho mọi trường hợp một người có nhiều hợp đồng. Khi đặc tả quyết định pháp lý, cần pháp chế xác nhận căn cứ và phạm vi áp dụng. Tham khảo Điều 21, 22 và 49 của [Luật Kinh doanh bảo hiểm, văn bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Từ góc độ thiết kế nghiệp vụ, nên tách ba lớp cấu hình:

1. **Câu hỏi khai báo:** hỏi về sản phẩm nào, người nào, khoảng thời gian nào, có bao gồm yêu cầu đang chờ hay đã rút không.
2. **Kiểm tra dữ liệu:** thiếu số hợp đồng, ngày không hợp lệ, số tiền không rõ đơn vị, nhiều bản ghi có khả năng cùng sự kiện.
3. **Quyết định nghiệp vụ:** cần bổ sung gì, chuyển ai xem xét, có được tiếp tục bước thẩm định hay không.

Lớp thứ ba phải có người chịu trách nhiệm và phiên bản quy tắc. Không dùng một điều kiện kỹ thuật như “không tìm thấy trong hệ thống nội bộ” để kết luận “không có bảo hiểm khác”.

## 3. Xác định đúng người và đối tượng cần khai báo

### 3.1 Bên mua không phải lúc nào cũng là người có lịch sử rủi ro

Trong hồ sơ sức khỏe hoặc nhân thọ, người cần đối chiếu lịch sử thường là người được bảo hiểm mà câu hỏi áp dụng. Bên mua có thể hỗ trợ kê khai nhưng không được mặc nhiên xem là nguồn biết đầy đủ lịch sử của tất cả thành viên.

| Vai trò | Ví dụ trong hồ sơ giả lập | Trách nhiệm dữ liệu cần đặc tả |
|---|---|---|
| Bên mua bảo hiểm | Chị Thu mua bảo hiểm cho chồng | Xác nhận phần thuộc trách nhiệm của mình, cung cấp quan hệ và thẩm quyền phù hợp |
| Người được bảo hiểm | Anh Minh là người có quyền lợi sức khỏe được đề nghị | Rà soát thông tin thuộc bản thân theo quy trình xác nhận được phê duyệt |
| Người thụ hưởng | Con trai Bình được chỉ định ở hợp đồng nhân thọ khác | Không vì là người thụ hưởng mà tự động trở thành người khai lịch sử điều trị của Minh |
| Bên mua hợp đồng nhóm hiện hữu | Công ty K mua bảo hiểm cho nhân viên | Cung cấp xác nhận tham gia hoặc đầu mối hỗ trợ trong phạm vi được phép |
| Người nhập liệu | Nhân viên tư vấn ghi nhận câu trả lời | Ghi rõ đang nhập thay, không được đổi câu trả lời theo suy đoán |
| Người thẩm định | Chuyên viên tiếp nhận hồ sơ tham gia | Xử lý các điểm chưa rõ và lưu căn cứ quyết định theo thẩm quyền |

Một hợp đồng nhóm có thể cùng bên mua nhưng bao gồm nhiều người được bảo hiểm. Không ghép lịch sử của đồng nghiệp vào Minh chỉ vì cùng số hợp đồng nhóm.

### 3.2 Đối với tài sản, phải xuống đúng cấp đối tượng

Một công ty có ba kho không có nghĩa cả ba kho đều được bảo hiểm dưới mọi hợp đồng. Bản khai cần liên kết từng hợp đồng với tài sản, địa điểm, quyền lợi hoặc phạm vi thực sự liên quan.

Ví dụ, cùng địa chỉ có thể có nhà xưởng, hàng tồn kho và máy thuê của bên thứ ba. Trùng địa chỉ chỉ là lý do cần đối chiếu, không đủ để hợp nhất các đối tượng. Ngược lại, địa chỉ được chuẩn hóa khác cách viết vẫn có thể là cùng kho; nên lưu cả địa chỉ khách hàng khai và mã địa điểm đã đối chiếu.

## 4. Làm rõ “bảo hiểm hiện hữu” trước khi tạo biểu mẫu

### 4.1 Tách tập hợp được hỏi khỏi trạng thái thực tế

“Hiện hữu” có thể được doanh nghiệp dùng để hỏi về các hợp đồng còn hiệu lực tại ngày khai, nhưng câu hỏi cụ thể cũng có thể yêu cầu cả hồ sơ đang xin tham gia hoặc hợp đồng đã kết thúc trong một khoảng lịch sử. BA không được tự mở rộng hay thu hẹp câu hỏi mà thiếu phê duyệt nghiệp vụ.

Nên cấu hình rõ:

- Ngày chốt khai báo và múi giờ nếu có thời điểm cụ thể.
- Loại bảo hiểm và quyền lợi nằm trong phạm vi câu hỏi.
- Có thu thập bảo hiểm nhóm, bảo hiểm cá nhân và quyền lợi qua chủ sử dụng lao động không.
- Có hỏi hồ sơ đang đề nghị, đã được chấp thuận nhưng chưa phát hành hay không.
- Có hỏi bảo hiểm đã hết hiệu lực, tạm dừng, hủy hoặc thay thế trong khoảng lịch sử không.
- Mức chi tiết được yêu cầu khi khách hàng chỉ có thẻ bảo hiểm nhóm, không giữ toàn bộ hợp đồng.

Mỗi dòng phải có trạng thái riêng, không gom “đang tham gia” và “đang nộp hồ sơ” thành một giá trị.

### 4.2 Hai trục trạng thái cần giữ riêng

| Trục trạng thái | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Trạng thái theo lời khai | Đang hiệu lực, đã hết hạn, đang đề nghị, chưa rõ | Khách hàng mô tả tình hình tại ngày chốt |
| Mức xác minh | Chưa đối chiếu, đã xem chứng từ, còn mâu thuẫn, xác nhận được một phần | Doanh nghiệp biết chắc tới mức nào và từ nguồn nào |

“Đang hiệu lực, chưa đối chiếu” là một tổ hợp hợp lệ ở bản nháp. Không được đổi thành “đã xác nhận hiệu lực” chỉ vì khách hàng đã nhập đủ các trường.

### 4.3 Không dùng một số tiền cho mọi quyền lợi

Một hợp đồng có thể chứa số tiền bảo hiểm tử vong, giới hạn bồi hoàn y tế mỗi năm, giới hạn phụ cho một lần điều trị và trợ cấp theo ngày. Những đại lượng đó không cộng thẳng với nhau để tạo “tổng bảo hiểm hiện có”.

Mỗi số tiền cần đi cùng:

- Loại quyền lợi và cơ chế chi trả: bồi hoàn chi phí, khoán hoặc cơ chế khác đã xác định.
- Đồng tiền và đơn vị; phân biệt đồng, nghìn đồng, triệu đồng.
- Cấp áp dụng: mỗi người, gia đình, sự kiện, năm hợp đồng, địa điểm hoặc đối tượng khác.
- Thời hạn và phiên bản điều khoản liên quan.
- Nguồn: khách hàng ước tính, giấy chứng nhận, bảng quyền lợi hay xác nhận của đơn vị bảo hiểm.

Số tiền bảo hiểm là trần hoặc đại lượng hợp đồng theo cách định nghĩa của sản phẩm, không phải số tiền chắc chắn sẽ được nhận trong tương lai.

## 5. Định nghĩa khoảng lịch sử yêu cầu bồi thường

### 5.1 Chọn loại ngày dùng để lọc

Một yêu cầu có thể có ngày sự kiện, ngày thông báo, ngày nộp, ngày nhận đủ chứng từ, ngày quyết định và ngày thanh toán khác nhau. Câu hỏi về “sự kiện trong ba năm” không tương đương câu hỏi về “yêu cầu đã nộp trong ba năm”.

Ví dụ cấu hình học tập:

> Khai các sự kiện thuộc phạm vi câu hỏi xảy ra từ ngày 01/07/2023 đến hết ngày 30/06/2026, gồm yêu cầu đã trả, đang giải quyết, đã bị từ chối hoặc đã rút. Chốt lời khai lúc 17:00 ngày 30/06/2026, giờ Việt Nam.

Với cấu hình này:

| Dữ kiện | Cách xử lý trong bộ khai báo |
|---|---|
| Sự kiện 30/06/2023, nộp yêu cầu 05/07/2023 | Không thuộc khoảng theo ngày sự kiện; vẫn có thể thuộc câu hỏi khác nếu được cấu hình riêng |
| Sự kiện 01/07/2023, chưa có hồ sơ chính thức | Thuộc khoảng; ghi chưa có mã hồ sơ nếu câu hỏi yêu cầu khai sự kiện đó |
| Sự kiện 30/06/2026, chưa có kết quả | Thuộc khoảng; để trạng thái đang xử lý, không điền số đã trả bằng số yêu cầu |
| Sự kiện trong khoảng nhưng đã rút yêu cầu | Vẫn thuộc tập được hỏi trong ví dụ này, lưu lý do rút nếu đã biết |
| Bổ sung chứng từ 02/07/2026 cho sự kiện 10/06/2026 | Không làm thay đổi ngày sự kiện; cập nhật bằng phiên bản bổ sung |

Không lấy ví dụ này làm quy định ba năm chung cho thị trường. Khoảng hồi cứu và loại trạng thái được hỏi phải gắn với bộ câu hỏi cụ thể.

### 5.2 Phân biệt không có với chưa biết

Một thiết kế hữu ích có tối thiểu các khả năng: **có**, **không**, **chưa rõ/cần kiểm tra**, và **chưa trả lời**. Trạng thái cuối là chưa hoàn tất thao tác, không phải câu trả lời phủ định.

Khi “chưa rõ”, cần ghi người sẽ kiểm tra, dữ kiện thiếu và cách bổ sung. Không buộc khách hàng chọn “không” chỉ để qua màn hình. Việc có cho phép chuyển tiếp hồ sơ trong trường hợp này hay không là quy tắc phê duyệt riêng, không phải quyết định của giao diện.

## 6. Mô hình dữ liệu tối thiểu

### 6.1 Dòng khai báo hợp đồng khác

| Nhóm | Trường đề xuất | Điểm kiểm soát |
|---|---|---|
| Định danh khai báo | Mã dòng khai báo, hồ sơ tham gia, phiên bản | Mã dòng nội bộ vẫn có ngay khi chưa biết số hợp đồng ngoài |
| Đối tượng | Mã người hoặc tài sản, vai trò, quan hệ với bên mua | Không suy từ người đăng nhập |
| Hợp đồng | Doanh nghiệp bảo hiểm, số hợp đồng hoặc chứng nhận, cá nhân/nhóm | Không yêu cầu khách hàng bịa số khi chưa có |
| Quyền lợi | Tên/mã quyền lợi, cơ chế trả, phạm vi được biết | Giữ bản gốc khách hàng khai và giá trị chuẩn hóa riêng |
| Hiệu lực | Ngày bắt đầu, kết thúc, trạng thái tại ngày chốt | “Chưa rõ ngày kết thúc” phải nhìn thấy được |
| Số tiền | Giá trị, đồng tiền, đơn vị, cấp giới hạn | Không cộng khác loại, khác đồng tiền |
| Chứng minh | Loại chứng từ, mã tệp, trang, ngày đối chiếu | Một ảnh thẻ không chứng minh đầy đủ mọi điều khoản |
| Xác nhận | Người khai, người rà soát, thời điểm, phiên bản câu hỏi | Người nhập thay không tự thay người xác nhận |

### 6.2 Dòng lịch sử yêu cầu

Mối quan hệ nên được biểu diễn như sau:

`Người/tài sản → Sự kiện → Hồ sơ theo hợp đồng/quyền lợi → Lần nộp/bổ sung → Quyết định → Giao dịch thanh toán`

| Nhóm | Dữ liệu cần có | Không nhầm với |
|---|---|---|
| Sự kiện | Mã sự kiện nội bộ, ngày, mô tả ngắn, đối tượng | Ngày gửi ảnh chứng từ |
| Yêu cầu | Doanh nghiệp xử lý, mã hồ sơ gốc, hợp đồng và quyền lợi | Mã lần truyền dữ liệu |
| Khoản tiền | Số yêu cầu, số chấp thuận, số đã trả, đồng tiền | Ba trạng thái của cùng một con số |
| Trạng thái | Đang bổ sung, đang xem xét, chấp thuận, từ chối, đã rút, đã đóng | Suy luận rằng đóng luôn là đã trả |
| Diễn biến | Ngày trạng thái, lý do theo nguồn, tham chiếu quyết định | Một kết luận do nhân viên tự diễn giải |
| Bổ sung | Mã lần bổ sung, liên kết hồ sơ gốc, loại tài liệu | Hồ sơ yêu cầu mới |
| Liên hệ bản ghi | Trùng nghi vấn, trùng đã xác minh, khác quyền lợi cùng sự kiện | Tự xóa một dòng có vẻ giống |
| Nguồn và xác minh | Khách hàng khai, tài liệu đã xem, phạm vi xác nhận | Kết quả tra cứu không đầy đủ bị coi là toàn bộ lịch sử |

Không bắt buộc lưu toàn bộ hồ sơ y tế hay tài liệu tổn thất vào phân hệ tham gia nếu chỉ cần chỉ mục và chứng cứ tối thiểu. Trường tự do cũng cần hướng dẫn để tránh nhập thông tin nhạy cảm không phục vụ câu hỏi.

## 7. Đọc đúng lịch sử: trạng thái, bổ sung và số tiền

### 7.1 Không có thanh toán chưa chắc không có yêu cầu

Một người có thể đã nộp yêu cầu nhưng đang chờ kết quả. “Số đã trả = 0” không có nghĩa “chưa từng yêu cầu”. Tương tự, hồ sơ bị rút có thể vì gửi nhầm kênh hoặc khách hàng chưa đủ chứng từ; chưa biết lý do thì phải ghi chưa biết, không tự gắn nhãn bất lợi.

Nếu số tiền được điều chỉnh hoặc thu hồi, lưu giao dịch liên quan và cách tổng hợp đã thống nhất. Không lặng lẽ sửa số đã trả cũ thành số ròng rồi khiến bản khai trước đây không còn tái hiện được.

### 7.2 Hồ sơ bổ sung không phải sự kiện mới

Hướng dẫn PRUOnline minh họa việc tra cứu theo số hồ sơ và bổ sung thông tin cho yêu cầu đang xử lý. Đây là ví dụ thực tế cho việc giữ quan hệ giữa hồ sơ gốc và lần bổ sung, không phải quy tắc của mọi cổng dịch vụ. Xem phần theo dõi tình trạng trong [hướng dẫn yêu cầu giải quyết quyền lợi qua PRUOnline](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline-de-gqqlbh.pdf).

Trong thiết kế đề xuất, mỗi tệp bổ sung phải gắn được với:

1. Hồ sơ và sự kiện đang được làm rõ.
2. Nội dung yêu cầu bổ sung nào, hoặc là tài liệu khách hàng tự cung cấp thêm.
3. Người nộp, thời điểm nhận và phiên bản tài liệu.
4. Trạng thái kiểm tra: mới nhận, đọc được, đúng đối tượng, đủ nội dung hay cần làm rõ.

“Đã tải tệp lên” không đồng nghĩa “đã hoàn tất yêu cầu bổ sung”. Ảnh rõ nhưng thuộc một người khác vẫn không đáp ứng nội dung cần xác minh.

### 7.3 Hồ sơ nghi trùng cần quyết định có căn cứ

Các tín hiệu có ích gồm cùng số hồ sơ ngoài, cùng đối tượng, cùng ngày sự kiện, cùng hóa đơn và cùng quyền lợi. Tuy nhiên:

- Cùng sự kiện có thể phát sinh các quyền lợi khác nhau hợp lệ.
- Cùng tên có thể là hai người khác nhau.
- Cùng hóa đơn có thể được dùng để giải thích phần chi phí đã được bên khác trả; không vì vậy mà tự kết luận có hành vi sai.
- Hai lần gửi cùng yêu cầu qua ứng dụng và quầy có thể là một hồ sơ nghiệp vụ với hai mã tiếp nhận.

Hệ thống có thể gắn cờ chờ đối chiếu và giữ nguồn ban đầu. Chỉ hợp nhất sau khi người được phân quyền xác nhận quan hệ; để lại dấu vết mã bị liên kết, lý do và người xử lý.

## 8. Phân biệt ba tình huống nhiều bảo hiểm

| Tình huống | Câu hỏi BA cần đặt | Cách đặc tả an toàn |
|---|---|---|
| Một người có nhiều hợp đồng hoặc quyền lợi | Chúng trả theo chi phí, số tiền khoán hay cơ chế khác? | Lưu riêng từng quyền lợi, chưa tự khấu trừ chéo |
| Nhiều bên liên quan đến cùng một khoản chi | Khoản nào đã được trả, chứng từ xác nhận gì, sản phẩm đang xét phối hợp ra sao? | Kiểm tra tới từng khoản chi và điều khoản áp dụng |
| Nhiều yêu cầu dùng chung một giới hạn | Chung theo người, gia đình, năm, sự kiện hay nhóm khác? | Định danh đúng sổ hạn mức và các khoản đã trả/giữ chỗ |

Một ví dụ công bố của Prudential nêu chứng từ xác nhận khoản đã được chương trình khác thanh toán khi xem xét phần còn lại cho quyền lợi cụ thể. Điều này cho thấy dữ liệu về bên chi trả khác cần gắn với sản phẩm đang xét; không chứng minh rằng mọi hợp đồng đều lấy chi phí trừ đi khoản đã nhận. Xem [câu hỏi liên quan về quyền lợi bảo hiểm của Prudential](https://www.prudential.com.vn/vi/cham-soc-khach-hang/giai-quyet-quyen-loi-bao-hiem/cau-hoi-lien-quan/).

### 8.1 Không biến khai báo bảo hiểm khác thành máy tính quyền lợi chung

Phân hệ tham gia cần thu đủ dữ liệu để người thẩm định hiểu bảo hiểm hiện có. Phân hệ giải quyết quyền lợi cần thêm bằng chứng, điều khoản và số dư tại thời điểm xét. Một tờ khai chỉ ghi “được công ty khác trả 25 triệu” chưa chứng minh rằng 25 triệu đó áp dụng đúng dòng chi phí đang yêu cầu.

Với trợ cấp khoán trong sản phẩm giả lập, dữ kiện cần có thể là số ngày đủ điều kiện và mức trợ cấp. Với bồi hoàn, cần đối chiếu từng chi phí đủ điều kiện và khoản bên khác đã thanh toán. Không lấy phép tính của loại này áp sang loại kia.

### 8.2 Khai báo không tạo hay tiêu dùng hạn mức

Khi khách hàng điền “đã yêu cầu 40 triệu”, bản khai chỉ ghi nhận thông tin. Nó không tự giữ chỗ 40 triệu trong hệ thống bồi thường, không giảm hạn mức và không tạo lệnh chi. Nếu có liên thông, phải phân biệt rõ dữ liệu tham khảo với lệnh nghiệp vụ đã được phê duyệt.

## 9. Luồng thu thập và bàn giao

```mermaid
flowchart TD
    A["Chọn đúng người hoặc tài sản"] --> B["Nạp câu hỏi và ngày chốt"]
    B --> C["Khai bảo hiểm khác và lịch sử yêu cầu"]
    C --> D{"Có điểm chưa rõ hoặc thiếu?"}
    D -->|"Có"| E["Lập mục cần bổ sung và người xử lý"]
    E --> F["Nhận chứng cứ và ghi mức xác minh"]
    D -->|"Không"| F
    F --> G["Đối chiếu quan hệ sự kiện, hồ sơ, lần nộp"]
    G --> H{"Có xung đột hoặc nghi trùng?"}
    H -->|"Có"| I["Người có thẩm quyền đối chiếu"]
    I --> J["Lưu kết quả cùng căn cứ"]
    H -->|"Không"| J
    J --> K["Đúng chủ thể rà soát và xác nhận phiên bản"]
    K --> L["Bàn giao thẩm định cùng điểm còn mở"]
    L --> M["Thông tin mới tạo phiên bản bổ sung"]
    M --> F
```

Một hồ sơ có thể đầy đủ trường nhưng chưa đủ chứng cứ. Bởi vậy cần hai nhãn riêng: **hoàn tất câu trả lời** và **đủ điều kiện chuyển bước theo quy tắc**. Nếu doanh nghiệp cho phép chuyển có điều kiện, hồ sơ bàn giao vẫn phải hiển thị các điểm chưa xác minh; không được đổi chúng thành đã xác nhận.

## 10. Ví dụ hoàn chỉnh: khai báo bảo hiểm của anh Minh

### 10.1 Hồ sơ tham gia và dữ liệu hợp đồng

Hồ sơ giả lập `AP-805` do chị Thu là bên mua lập cho anh Minh là người được bảo hiểm. Bản khai `D1` chốt lúc 17:00 ngày 30/06/2026. Ngày hiệu lực mong muốn của sản phẩm mới là 01/07/2026, nhưng tại thời điểm khai chưa có quyết định chấp thuận và chưa có căn cứ xác định bảo hiểm mới đã có hiệu lực.

Bộ câu hỏi của bài tập yêu cầu khai các quyền lợi sức khỏe hiện có và các sự kiện từ 01/07/2023 đến 30/06/2026 liên quan tới người được bảo hiểm. Phần bảo hiểm nhân thọ được hỏi riêng. Anh Minh đã rà soát phần lịch sử của mình; chị Thu xác nhận phần thuộc bên mua theo quy trình giả lập.

| Mã khai báo | Thông tin có tại ngày chốt | Kết quả ghi nhận |
|---|---|---|
| `P1` | Hợp đồng nhóm `G-26` do Công ty K mua cho nhân viên Minh, hiệu lực 01/01–31/12/2026 | Đang hiệu lực theo giấy chứng nhận đã xem; liên kết đúng Minh |
| `P2` | Hợp đồng cá nhân `L-20`, Thu là bên mua, Minh là người được bảo hiểm, Bình là người thụ hưởng của quyền lợi được chỉ định | Ghi đúng ba vai trò; lưu riêng quyền lợi khoán và quyền lợi khác nếu có |
| `P3` | Thẻ sức khỏe nhóm ở nơi làm việc cũ `G-25`, chấm dứt tham gia ngày 31/12/2025 | Không đưa vào số quyền lợi đang hiệu lực; vẫn liên kết nếu có yêu cầu thuộc lịch sử được hỏi |
| `P4` | Hồ sơ mới `AP-805` đang đề nghị | Không ghi thành hợp đồng đang hiệu lực |

Bảng quyền lợi `G-26/v1` áp dụng cho sự kiện trước 01/07/2026 trong ví dụ; `G-26/v2` tăng một số giới hạn cho sự kiện từ 01/07/2026. Việc bảng mới được nhận ngày 02/07 không thay ngày hiệu lực nghiệp vụ đã ghi trên tài liệu.

### 10.2 Lịch sử khách hàng cung cấp

Tất cả số tiền dưới đây tính bằng triệu đồng Việt Nam. Mỗi dòng thể hiện một sự kiện của Minh trong phạm vi câu hỏi; các mã hồ sơ là mã giả lập.

| Sự kiện | Ngày sự kiện | Hồ sơ gốc | Thông tin tại ngày chốt | Số đã trả |
|---|---|---|---|---:|
| `E-51` | 12/02/2025 | `G-C051`, thuộc `G-25` | Đã đóng, có xác nhận thanh toán | 12 |
| `E-61` | 15/02/2026 | `G-C061`, thuộc `G-26` | Đã trả | 30 |
| `E-62` | 20/04/2026 | `G-C062`, thuộc `G-26` | Đã trả | 32 |
| `E-63` | 25/05/2026 | `G-C063`, thuộc `G-26` | Đã duyệt 10, chưa chi; có giữ chỗ 10 trên sổ hạn mức của sản phẩm giả lập | 0 |
| `E-64` | 10/06/2026 | `G-C064`, thuộc `G-26` | Yêu cầu chi phí 40; đang chờ xác nhận bên trả khác; đã nộp bổ sung một lần | 0 |

Ngày 24/06, Minh tải thêm chứng từ cho `G-C064`. Ngày 25/06, một bản tiếp nhận ở quầy lặp lại cùng hồ sơ, cùng quyền lợi, cùng chứng từ và được xác minh là gửi lại. Hai lần nộp không tạo thêm sự kiện, không cộng thêm 40 vào số tiền yêu cầu của hồ sơ gốc. Quan hệ bản gửi lại được lưu để truy vết, không xóa dấu vết tiếp nhận.

Với đúng tập dữ liệu này, bộ tổng hợp nên thể hiện:

- Năm sự kiện thuộc khoảng hỏi, có năm hồ sơ gốc đang được liệt kê.
- Hai hồ sơ đã trả trong năm hợp đồng `G-26/2026`, tổng 62; không cộng 12 của `G-25` vào số đã dùng của năm này.
- Một khoản đã duyệt nhưng chưa trả là 10; không gộp vào “đã trả 72”.
- Một hồ sơ `G-C064` còn chờ; không biến số yêu cầu 40 thành số đã duyệt hoặc đã trả.
- Một lần bổ sung và một lần gửi lại đã xác minh, được trình bày như diễn biến của `G-C064`, không tăng số hồ sơ gốc.

Nếu cần chỉ số “tổng đã trả trong khoảng lịch sử”, kết quả từ bảng là 74. Chỉ số này khác “đã trả trên hạn mức `G-26/2026`” là 62. Mọi báo cáo phải đặt tên rõ tập hợp và kỳ tính, không chỉ hiển thị một con số không có nhãn.

### 10.3 Thông tin mới sau ngày chốt

Ngày 02/07, Minh nhận xác nhận từ bên trả khác: 25 trong số 40 chi phí của `E-64` đã được thanh toán. Chứng từ đủ để xác minh đúng các khoản chi đang xét. Đây là thông tin mới sau `D1`.

Cách xử lý bộ khai báo:

1. Giữ `D1` như đã được xác nhận ngày 30/06.
2. Tạo phần bổ sung `D2`, liên kết `E-64/G-C064`, ghi ngày nhận và nguồn xác nhận 25.
3. Hiển thị khác biệt: từ “chưa có chứng từ khoản bên khác trả” sang “đã xác minh khoản bên khác trả 25”.
4. Yêu cầu rà soát/xác nhận lại phần thay đổi theo phân quyền; không tạo lại lịch sử năm sự kiện.
5. Chuyển thông tin mới cho người đang thẩm định `AP-805`, ghi rõ hồ sơ được tiếp tục hay cần xem lại theo quy tắc nội bộ.

Không lấy dữ liệu sau ngày chốt để kết luận khách hàng đã biết chính xác kết quả đó vào ngày 30/06. Cần phân biệt điều đã biết lúc khai với điều được cập nhật sau này.

### 10.4 Kiểm tra kết nối hạn mức, không suy quyền lợi từ bản khai

Để minh họa việc bàn giao dữ liệu, giả sử bộ phận giải quyết quyền lợi đã xác minh toàn bộ điều kiện cần thiết của `E-64`. Sản phẩm **giả lập** quy định cho tình huống này:

- Chi phí được xem xét trước phối hợp là 40; khoản 25 đã được bên khác trả cho đúng chi phí đó được trừ trước.
- Khấu trừ của hồ sơ là 2, sau bước trừ khoản bên khác trả.
- Giới hạn mỗi sự kiện theo `G-26/v1` là 20.
- Hạn mức năm của Minh theo `v1` là 100; đã trả 62 và giữ chỗ 10 cho hồ sơ khác, chưa gồm `G-C064`.
- Hợp đồng và quyền lợi có hiệu lực cho sự kiện; không còn loại trừ, giới hạn phụ hoặc điều kiện khác tác động trong bài toán.

```text
Phần sau phối hợp và khấu trừ = max(40 - 25 - 2, 0) = 13
Số dư có thể phân bổ trước G-C064 = 100 - 62 - 10 = 28
Số xem xét cho G-C064 = min(13, 20, 28) = 13
Số dư sau khi giữ chỗ hợp lệ thêm 13 = 100 - 62 - 10 - 13 = 15
```

Sự kiện xảy ra 10/06 nên không dùng hạn mức năm 150 của `v2`, dù hồ sơ bổ sung được nhận 02/07. Thứ tự trừ tiền ở phép tính trên là giả định riêng đã cho, không phải công thức chung cho sản phẩm bồi hoàn.

Việc giữ chỗ 13 chỉ do luồng bồi thường hợp lệ thực hiện. Nếu bản gửi lại `G-C064` đến cùng lúc, nó không được giữ thêm 13. Khi sổ hạn mức đã thay đổi do hồ sơ khác, phải kiểm tra lại số dư tại thao tác phân bổ, không dùng con số 28 từ màn hình cũ để cam kết.

Giả sử quyền lợi trợ cấp khoán độc lập của `L-20` có đủ điều kiện chi trả 0,5 mỗi ngày cho bốn ngày. Theo giả định riêng này, số tính là 2; không lấy 2 trừ tiếp vào phép tính của `G-26` nếu quy tắc đã cho không yêu cầu. Hồ sơ quyền lợi khoán vẫn phải được ghi riêng, không bị gọi là bản gửi trùng của hồ sơ bồi hoàn.

Ví dụ này chỉ kiểm tra tính nhất quán của dữ liệu bàn giao và điều khoản giả lập. Nó không cho phép người nhập bản khai phê duyệt 13 hoặc 2, cũng không quyết định việc chấp thuận hồ sơ mới `AP-805`.

### 10.5 Bộ bàn giao hoàn chỉnh và ba lựa chọn thiết kế

Bộ bàn giao đủ dùng gồm danh sách `P1–P4`, bảng năm sự kiện, nguồn đã xem, quan hệ các lần nộp của `G-C064`, phiên bản câu hỏi, `D1`, phần bổ sung `D2` và danh sách điểm còn mở. Không sao chép toàn bộ hồ sơ nhạy cảm vào mọi màn hình.

Bản bàn giao giả lập `HANDOFF-805/01` dưới đây ghi **kết quả đã xác định trong kịch bản**, không phải danh sách trường trống. Mã bản bàn giao là nhãn học tập, không phải chứng cứ ngoài đời.

| Thành phần | Nội dung được bàn giao | Kiểm soát và bước tiếp theo |
|---|---|---|
| Hồ sơ và vai trò | `AP-805`; Thu là bên mua/người đang khai; Minh là người được bảo hiểm; Bình có vai trò thụ hưởng đã nêu tại `P2` | Không dùng mã Thu tổng hợp lịch sử Minh, không cấp quyền xem sức khỏe cho Bình |
| Phạm vi và ngày chốt | Sức khỏe được hỏi riêng với nhân thọ; lịch sử theo ngày sự kiện từ 01/07/2023 đến hết 30/06/2026; `D1` chốt 17:00 ngày 30/06/2026, giờ Việt Nam | Lưu cùng phiên bản câu hỏi; không đổi biên theo ngày nộp |
| Tập hợp đồng | `P1/G-26` hiệu lực theo giấy chứng nhận đã xem; `P2/L-20` tách quyền lợi; `P3/G-25` đã kết thúc; `P4/AP-805` đang đề nghị | Không suy bảo hiểm mới đã có hiệu lực từ ngày mong muốn |
| Lịch sử đã tổng hợp | Năm sự kiện/năm hồ sơ trong bảng 10.2; đã trả 74 trong tập này, trong đó `G-26/2026` đã trả 62; `G-C063` duyệt 10, trả 0 | Tổng 74 không bao gồm phép minh họa khoán độc lập `L-20` ở mục 10.4; không cộng giữ chỗ thành số đã trả |
| Nguồn và quan hệ nộp | Giấy chứng nhận `P1`, xác nhận thanh toán `E-51`, nguồn trạng thái/tiền theo bảng 10.2; bổ sung 24/06 và bản quầy 25/06 của `G-C064` | Giữ chỉ mục tài liệu tương ứng và căn cứ xác minh bản quầy là gửi lại; không nhân đôi yêu cầu 40 |
| Bản chốt `D1` | Minh đã rà soát lịch sử, Thu xác nhận phần thuộc bên mua theo kịch bản; `G-C064` còn chờ xác nhận bên trả khác | Tái hiện nguyên trạng, không điền hồi tố khoản 25 vào lời khai ngày 30/06 |
| Bổ sung `D2` ngày 02/07 | Nguồn xác nhận khoản 25 thuộc đúng chi phí `E-64/G-C064` đã được đối chiếu | Chờ rà soát/xác nhận phần thay đổi theo phân quyền; tài liệu đã kiểm tra không có nghĩa khách hàng đã xác nhận bản mới |
| Người nhận và trạng thái chuyển | Người đang thẩm định `AP-805`; bộ chuyển gồm `D1`, `D2`, bảng khác biệt và chỉ mục nguồn | Chưa có bằng chứng nhận thì giữ trạng thái chờ, không báo bàn giao thành công |
| Ranh giới chi trả | `E-64` chọn `G-26/v1`; giả định mục 10.4 cho số xem xét 13 và số dư sau giữ chỗ hợp lệ 15 | Chỉ đối chiếu cho luồng bồi thường, không phát lệnh giữ tiền hoặc quyết định chấp thuận `AP-805` |

Kết quả cuối kịch bản là `D1` đã chốt, `D2` có chứng cứ mới đã đối chiếu nhưng còn bước xác nhận thay đổi và ghi nhận chuyển thông tin. Đây là **bản bàn giao có điểm còn mở rõ ràng**, không phải kết luận thẩm định hoàn tất. Nếu quy tắc nội bộ chặn chuyển trước xác nhận, giữ `D2` chờ; nếu cho chuyển có điều kiện, người nhận phải thấy nhãn chưa xác nhận. Không tự chọn nhánh thay người có thẩm quyền.

Ba lựa chọn thiết kế cần giải thích được:


1. **Tách sự kiện khỏi lần nộp:** giúp đếm đúng năm sự kiện và không tăng lịch sử do tải thêm tệp. Đổi lại phải duy trì liên kết và quy trình xử lý nghi trùng.
2. **Giữ bản khai theo thời điểm:** giúp tái hiện khách hàng đã xác nhận gì ngày 30/06. Đổi lại mọi thông tin mới cần chỉ rõ phần thay đổi và người xác nhận.
3. **Tách khai báo khỏi sổ chi trả:** tránh biến dữ liệu do khách hàng nhập thành lệnh giữ hạn mức hoặc chi tiền. Đổi lại màn hình cần trình bày rõ “tham khảo”, “đã xác minh” và “đã phê duyệt” thay vì một nhãn duy nhất.

Nếu thiếu chứng từ xác nhận khoản 25, `D2` có thể ghi khách hàng cung cấp thông tin mới nhưng mức xác minh vẫn chưa đủ; phép tính chi trả ở trên chưa được dùng để ra quyết định. Nếu phát hiện bản quầy thực ra là quyền lợi khác, bỏ quan hệ trùng theo thẩm quyền, giữ lý do và tạo đúng liên kết quyền lợi, không xóa lịch sử xử lý.

## 11. Kiểm soát sửa đổi, quyền truy cập và trải nghiệm khai báo

### 11.1 Sửa thông tin không làm mất bản đã xác nhận

Trước khi khách hàng xác nhận, có thể cho sửa bản nháp với dấu vết phù hợp. Sau xác nhận, thay đổi cần chỉ ra giá trị cũ, mới, lý do, người cập nhật, thời điểm và ảnh hưởng đến bước đang xử lý.

Một quy tắc nội bộ có thể cho phép sửa lỗi gõ tên công ty mà không yêu cầu xác nhận lại toàn bộ hồ sơ, nhưng thêm một sự kiện chưa khai phải đi luồng khác. BA cần ma trận mức độ thay đổi đã được phê duyệt; không tự định nghĩa mọi thay đổi là “nhỏ”.

### 11.2 Chỉ hiện dữ liệu đúng người cần biết

Nhân viên tư vấn có thể cần biết hồ sơ đang thiếu xác nhận, nhưng không mặc nhiên cần xem toàn bộ nội dung chẩn đoán hoặc lý do chi tiết của mọi yêu cầu trước đây. Nên phân quyền theo vai trò và mục đích xử lý, che dữ liệu trên thông báo, ghi nhận truy cập nhạy cảm và đặt thời hạn lưu theo chính sách đã được phê duyệt.

Không mặc định được phép tra cứu chéo tại doanh nghiệp bảo hiểm khác. Việc xác minh bên ngoài phải có cơ sở, phạm vi và thẩm quyền phù hợp; bản khai không phải giấy cho phép truy cập mọi dữ liệu liên quan.

### 11.3 Viết câu hỏi để khách hàng trả lời đúng

Thay vì hỏi một câu dài “Đã từng có bảo hiểm, yêu cầu hoặc bị từ chối chưa?”, nên tách câu theo mục đích. Mỗi câu có khoảng thời gian rõ, giải thích ngắn và cách thêm nhiều dòng.

Ví dụ lời nhắc trong cấu hình giả lập:

> Với từng người được bảo hiểm, vui lòng liệt kê các hợp đồng sức khỏe hiện có theo phạm vi câu hỏi này, kể cả bảo hiểm nhóm mà bạn được tham gia. Nếu chưa có số hợp đồng, chọn “chưa rõ” và bổ sung giấy chứng nhận hoặc thông tin đầu mối khi có; không nhập một số tự đặt.

Thông báo lỗi nên nêu hành động cụ thể: “Bạn đã chọn Có nhưng chưa thêm dòng khai báo” hoặc “Số đã trả chưa có đơn vị tiền tệ”. Tránh thông báo mang tính buộc tội như “Lịch sử không trung thực” khi hệ thống chỉ phát hiện thiếu dữ liệu.

## 12. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc sau là đề xuất đặc tả cho hệ thống giả lập, phải được nghiệp vụ phê duyệt trước khi dùng thật.

| Mã | Quy tắc | Kiểm soát đầu ra |
|---|---|---|
| `BR-01` | Mỗi câu trả lời gắn một đối tượng và phiên bản bộ câu hỏi | Không chia sẻ lời khai của Minh sang thành viên khác |
| `BR-02` | Trường chưa trả lời không tự đổi thành Không | Bản nháp chỉ rõ còn thiếu |
| `BR-03` | Mỗi khoản tiền có loại khoản, đồng tiền và đơn vị | Không lẫn số yêu cầu, duyệt và trả |
| `BR-04` | Bộ lọc lịch sử dùng loại ngày và biên được cấu hình | Có thể tái hiện vì sao một sự kiện được đưa vào |
| `BR-05` | Bổ sung chứng từ giữ liên kết hồ sơ gốc | Không tăng số sự kiện hay tự mở quyền lợi mới |
| `BR-06` | Nghi trùng chỉ được hợp nhất khi có xác minh có thẩm quyền | Giữ mã tiếp nhận và quyết định liên kết |
| `BR-07` | Kết quả không tìm thấy ở nguồn hạn chế không đồng nghĩa không có | Mức xác minh phản ánh phạm vi nguồn |
| `BR-08` | Sau xác nhận, thông tin mới đi qua phiên bản bổ sung | Không ghi đè bản đã bàn giao |
| `BR-09` | Thông tin khai báo không tự phát sinh lệnh giữ hạn mức hoặc chi tiền | Luồng bồi thường chịu trách nhiệm giao dịch |
| `BR-10` | Khi kết nối chi trả, dùng đúng phiên bản hiệu lực tại sự kiện và đúng sổ hạn mức | Lưu tham chiếu phiên bản và kỳ, không chỉ số dư |

Một số tiêu chí Given–When–Then tương ứng:

1. **Đúng chủ thể:** Given Thu đăng nhập và khai cho Minh, When thêm hợp đồng nhóm của Công ty K, Then hệ thống lưu Minh là người được bảo hiểm, K là bên mua hợp đồng nhóm, Thu là người đang khai; không thay K bằng Thu.
2. **Chưa rõ:** Given khách hàng chọn Có nhưng chưa biết số hợp đồng, When lưu bản nháp, Then lưu dòng với mã nội bộ và điểm cần bổ sung, không tạo số hợp đồng ngoài giả.
3. **Đúng khoảng:** Given bộ câu hỏi dùng ngày sự kiện 01/07/2023–30/06/2026, When nhập sự kiện 30/06/2023 và ngày nộp 05/07/2023, Then không đưa nó vào tổng của khoảng này chỉ vì ngày nộp nằm trong khoảng.
4. **Bổ sung:** Given `G-C064` đã tồn tại, When nhận chứng từ liên kết đúng hồ sơ, Then tăng lịch sử tài liệu nhưng không tăng số hồ sơ gốc.
5. **Trùng đã xác minh:** Given bản quầy đã xác nhận là gửi lại của `G-C064`, When tổng hợp, Then số tiền yêu cầu của hồ sơ vẫn 40, nguồn quầy vẫn được truy vết.
6. **Khác quyền lợi:** Given cùng sự kiện có một yêu cầu bồi hoàn và một yêu cầu trợ cấp khoán, When rà soát nghi trùng, Then không tự hợp nhất chỉ theo ngày và người.
7. **Bản chốt:** Given `D1` đã xác nhận, When nhận khoản thanh toán bên khác ngày 02/07, Then tạo thay đổi có nguồn trong `D2`, còn `D1` tái hiện nguyên trạng ngày 30/06.
8. **Phiên bản và hạn mức:** Given `E-64` thuộc `v1` và hồ sơ đã có giữ chỗ hợp lệ, When gửi lại cùng yêu cầu, Then không dùng `v2` hoặc giữ chỗ lần hai; kiểm tra trên đúng sổ hạn mức trước thao tác phân bổ hợp lệ.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ hỏi theo người mua | Bỏ sót hoặc gán nhầm lịch sử của người được bảo hiểm | Đặt câu hỏi theo từng đối tượng có liên quan |
| Chỉ nhận câu trả lời Có/Không và mặc định Không | Khách hàng đi tiếp với dữ kiện chưa kiểm tra | Tách chưa rõ, chưa trả lời và quy trình bổ sung |
| Ghi đang tham gia cho cả hồ sơ đang đề nghị | Phóng đại bảo hiểm đã có hiệu lực | Tách trạng thái đề nghị khỏi hợp đồng hiệu lực |
| Đếm số lần tải tệp như số yêu cầu | Lịch sử bị tăng giả và gây hiểu nhầm cho thẩm định | Dùng quan hệ sự kiện, hồ sơ, lần nộp |
| Đồng nhất đã đóng với đã trả | Báo cáo sai số tiền và kết quả | Lưu trạng thái quyết định, thanh toán riêng |
| Dùng ngày thanh toán để lọc câu hỏi về sự kiện | Sai phạm vi lịch sử | Gắn chỉ số với đúng loại ngày được hỏi |
| Cộng số tiền khoán với hạn mức bồi hoàn | Tạo “tổng bảo vệ” không có ý nghĩa | Tổng hợp theo loại quyền lợi và đơn vị |
| Đổi yêu cầu 40 thành đã trả 40 | Làm sai lịch sử và hạn mức | Giữ riêng yêu cầu, chấp thuận, thanh toán |
| Dùng bảng quyền lợi mới cho sự kiện cũ | Sai dữ liệu bàn giao và kết quả minh họa | Chọn phiên bản có hiệu lực tại ngày sự kiện |
| Kết luận xấu từ một dòng mâu thuẫn | Gây quyết định bất lợi thiếu căn cứ | Ghi điểm cần làm rõ, nguồn và người xử lý có thẩm quyền |
| Ghi đè lịch sử khi có kết quả mới | Không chứng minh được lời khai lúc giao kết | Lưu ảnh chụp xác nhận và phiên bản bổ sung |
| Coi bản khai là lệnh giữ hạn mức | Chiếm hạn mức sai hoặc bị giữ hai lần | Tách luồng khai báo và giao dịch chi trả |

## 14. Bài thực hành

Các bài dưới đây độc lập trừ khi đề ghi rõ; không cộng tiền hoặc sự kiện giữa các bài.

### Bài 1. Chọn đúng tập lịch sử

Bộ câu hỏi giả lập yêu cầu khai các sự kiện xảy ra từ 01/01/2024 đến hết 31/12/2025, gồm đã rút và đang xử lý. Không có câu hỏi riêng theo ngày nộp. Có bốn dòng:

- A: sự kiện 31/12/2023, nộp 03/01/2024, trả 5 triệu.
- B: sự kiện 01/01/2024, nộp 10/01/2024, đã rút.
- C: sự kiện 31/12/2025, nộp 02/01/2026, đang xử lý.
- D: sự kiện 01/01/2026, chưa nộp yêu cầu.

Xác định các dòng thuộc khoảng được hỏi và giải thích vì sao không thể chỉ lọc theo ngày nộp.

### Bài 2. Sửa bảng khai báo sai vai trò

Hợp đồng nhóm `G-X` do Công ty X mua cho nhân viên Lan. Chồng Lan là bên mua hồ sơ cá nhân mới `AP-X`, Lan là người được bảo hiểm được đề nghị; mẹ Lan là người thụ hưởng được chỉ định trong một hợp đồng nhân thọ riêng. Quy trình giả lập yêu cầu Lan rà soát lịch sử của mình, chồng xác nhận phần bên mua; nhân viên chỉ nhập thay. Nhân viên nhập liệu đưa cả ba người vào cột “chủ hợp đồng” và liên kết lịch sử của Lan theo mã chồng.

Đầu ra: lập bảng tối thiểu bốn dòng về chủ thể, vai trò, hồ sơ/hợp đồng và trách nhiệm xác nhận; chỉ ra khóa lịch sử cần sửa. Nêu ai rà soát lịch sử theo quy trình đã cho và giải thích có được mặc nhiên cho mẹ Lan xem toàn bộ hồ sơ sức khỏe chỉ vì bà là người thụ hưởng không.

### Bài 3. Đếm hồ sơ và số tiền

Một người có sự kiện `E1` với hồ sơ `C1` yêu cầu 18 triệu, bổ sung hai lần và gửi lại một lần đã xác minh là trùng. `C1` được duyệt 12 triệu, đã thanh toán 7 triệu và còn 5 triệu chưa trả. Cùng sự kiện có hồ sơ trợ cấp khoán `C2` khác quyền lợi, đã trả 2 triệu. Sự kiện `E2` có hồ sơ `C3` bị từ chối, số yêu cầu 6 triệu, số trả 0.

Đếm số sự kiện, số hồ sơ gốc và tổng đã trả từ đúng dữ liệu này. Có thể trình bày “đã trả 14 triệu” bằng cách cộng 12 với 2 không? Nêu dữ liệu phải giữ khi liên kết bản gửi lại.

### Bài 4. Chọn phiên bản và kiểm tra hạn mức dùng chung

Một sản phẩm bồi hoàn giả lập có `v1` áp dụng cho sự kiện trước 01/08/2026: hạn mức năm 80 triệu, giới hạn mỗi sự kiện 15 triệu. `v2` áp dụng từ 01/08, hạn mức năm 120 triệu. Một sự kiện xảy ra 20/07; hồ sơ bổ sung đến 05/08. Chi phí đủ điều kiện trước phối hợp là 30 triệu, bên khác đã trả đúng các khoản này 12 triệu; khấu trừ 3 triệu được áp dụng sau bước đó. Hạn mức năm `v1` đã trả 60 triệu, giữ chỗ 8 triệu cho hồ sơ khác, chưa gồm hồ sơ đang xét. Mọi điều kiện khác đã được xác minh là thỏa mãn. Không có trợ cấp khoán hoặc yếu tố khác.

Tính số xem xét tối đa cho hồ sơ. Nếu một bản gửi lại của cùng yêu cầu đến ngay sau khi giữ chỗ thành công, nó có được giữ thêm tiền không? Nêu việc phải kiểm tra khi một hồ sơ khác cũng đang phân bổ cùng sổ hạn mức.

### Bài 5. Thiết kế bàn giao có thông tin mới

Bản khai `D1` của hồ sơ mới `AP-Z` được xác nhận ngày 30/09/2026, có một yêu cầu cũ `C9` đang xử lý, chưa biết số được duyệt và chưa có thanh toán. Ngày 04/10/2026 nhận thư ghi quyết định ngày 03/10: duyệt 9 triệu, chưa trả. Ngày 06/10 nhận chứng từ ghi thanh toán 9 triệu ngày 05/10. Tất cả khoản tiền là triệu đồng Việt Nam. Không phát sinh thêm yêu cầu hoặc sự kiện.

Quy trình giả lập yêu cầu giữ lịch sử tại thời điểm khai và khách hàng xác nhận từng phần bổ sung trước khi chuyển chuyên viên thẩm định U1; nhân viên chỉ nhập thay. Đề chưa cung cấp bằng chứng khách hàng đã xác nhận phần bổ sung hoặc U1 đã nhận.

Đầu ra:

1. Lập bảng ba phiên bản `D1/D2/D3`: ngày biết thông tin, ngày quyết định/ngày trả, số duyệt/số trả, nguồn, trạng thái xác nhận và trạng thái chuyển. Không tự tạo bằng chứng còn thiếu.
2. Thiết kế nhánh ngoại lệ nếu chứng từ ngày 06/10 thực ra thuộc hồ sơ `C8`, không phải `C9`.
3. Viết ba Given–When–Then: không ghi đè `D1`, không tăng số hồ sơ, và U1 chỉ nhận đúng bản đã xác nhận.

## 15. Gợi ý tự đối chiếu bài tập

<details>
<summary>Bài 1: Phạm vi theo ngày sự kiện</summary>

B và C thuộc khoảng. A ở trước biên đầu, D ở sau biên cuối. Trạng thái đã rút không loại B vì câu hỏi đã nêu rõ có bao gồm. C vẫn thuộc khoảng dù nộp sau 31/12/2025. Lọc theo ngày nộp sẽ đưa nhầm A vào và có thể bỏ C ra. Cần ghi rõ loại ngày, hai biên và phạm vi trạng thái cùng phiên bản câu hỏi.

</details>

<details>
<summary>Bài 2: Vai trò và quyền truy cập</summary>

Giữ Công ty X là bên mua `G-X`, Lan là người được bảo hiểm và đối tượng lịch sử. Chồng là bên mua hồ sơ cá nhân mới, không phải người mang lịch sử của Lan. Mẹ Lan là người thụ hưởng của hợp đồng riêng, cần gắn đúng hợp đồng/quyền lợi đó. Bảng sửa có bốn dòng: Công ty X/bên mua `G-X`; Lan/người được bảo hiểm `G-X` và được đề nghị tại `AP-X`; chồng/bên mua `AP-X`; mẹ/người thụ hưởng của hợp đồng riêng. Theo dữ kiện đề, Lan rà soát lịch sử gắn mã Lan, chồng xác nhận phần bên mua; nhân viên không tự xác nhận thay. Không được mặc nhiên mở toàn bộ dữ liệu sức khỏe cho mẹ Lan chỉ dựa trên vai trò thụ hưởng.

</details>

<details>
<summary>Bài 3: Tách diễn biến và các loại số tiền</summary>

Có hai sự kiện và ba hồ sơ gốc: `C1`, `C2`, `C3`. Hai lần bổ sung và một lần gửi lại không tạo hồ sơ gốc mới. Tổng đã trả là 7 + 2 + 0 = 9 triệu, không phải 14 triệu. Con số 12 của `C1` là đã duyệt; phần 5 còn lại chưa thanh toán. Giữ mã tiếp nhận gửi lại, thời điểm, kênh, tham chiếu `C1`, căn cứ xác minh, người quyết định liên kết và tài liệu liên quan. Không hợp nhất `C2` vào `C1` chỉ vì cùng `E1`.

</details>

<details>
<summary>Bài 4: Sự kiện cũ, bảng quyền lợi và sổ hạn mức</summary>

Dùng `v1` vì sự kiện xảy ra 20/07. Phần sau phối hợp và khấu trừ là max(30 − 12 − 3, 0) = 15 triệu. Số dư có thể phân bổ trước hồ sơ là 80 − 60 − 8 = 12 triệu. Số xem xét tối đa bằng min(15, 15, 12) = 12 triệu. Bản gửi lại đã xác minh cùng yêu cầu không được giữ thêm 12. Việc kiểm tra và giữ chỗ phải bảo đảm tính nhất quán trên cùng sổ hạn mức; nếu có giao dịch khác thay đổi số dư, kiểm tra lại trước phân bổ. Không dùng 120 chỉ vì chứng từ tới tháng 8. Các phép tính và thứ tự khấu trừ chỉ áp dụng giả định đề bài.

</details>

<details>
<summary>Bài 5: Phiên bản bàn giao</summary>

| Bản | Ngày biết thông tin và nguồn | Ngày quyết định / ngày trả | Số duyệt / đã trả | Xác nhận và chuyển |
|---|---|---|---|---|
| `D1` | 30/09: bản khai đã xác nhận | Chưa có / chưa có | Chưa biết / 0 | Giữ nguyên xác nhận của `D1`; chưa có bằng chứng giao nhận U1 trong đề |
| `D2` | 04/10: thư quyết định cho `C9` | 03/10 / chưa có | 9 / 0 | Chờ khách hàng xác nhận phần bổ sung, chưa được chuyển U1 |
| `D3` | 06/10: chứng từ thanh toán `C9` | Vẫn 03/10 / 05/10 | 9 / 9 | Chờ xác nhận phần bổ sung; không sao chép xác nhận `D1`; chưa được chuyển U1 |

Mỗi bản liên kết nguồn, người cập nhật, phần thay đổi và mã hồ sơ gốc `C9`; toàn bộ vẫn là một hồ sơ của một sự kiện. Ngày nhận không thay cho ngày quyết định hoặc ngày chi. Sau khi xác nhận hợp lệ, mỗi lần chuyển phải lưu đúng phiên bản và kết quả giao nhận riêng, không tự coi lưu thành công là U1 đã nhận.

Nếu chứng từ ngày 06/10 thuộc `C8`, cách ly khỏi thay đổi `C9`, ghi lý do không khớp và yêu cầu chứng cứ đúng. Bản `D3` dự kiến chưa đủ căn cứ để chốt; không chuyển `C9` thành đã trả 9 chỉ vì có một tệp thanh toán.

Ba tiêu chí mẫu:

- Given `D1` đã xác nhận, When lưu thư nhận 04/10, Then `D1` vẫn tái hiện trạng thái tại 30/09, `D2` liên kết riêng và ngày quyết định ghi 03/10.
- Given `C9` đã có mã hồ sơ gốc, When nhận thư quyết định và chứng từ thanh toán đúng `C9`, Then số hồ sơ gốc vẫn bằng một; tài liệu là các diễn biến, không phải yêu cầu mới.
- Given `D2/D3` chưa có xác nhận khách hàng, When yêu cầu chuyển U1, Then chặn chuyển và nêu bước thiếu; sau xác nhận hợp lệ mới gửi đúng phiên bản cùng nguồn và ghi kết quả nhận. Khi tái hiện `D2` phải thấy duyệt 9/trả 0, không lấy kết quả trả của `D3` điền ngược lại.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao không thể dùng mã bên mua làm khóa duy nhất cho lịch sử yêu cầu?
2. “Không có kết quả tra cứu” khác “khách hàng xác nhận không có bảo hiểm khác” như thế nào?
3. Vì sao trạng thái đã đóng chưa đủ để tính tổng đã trả?
4. Khi nào cùng sự kiện có hai hồ sơ nhưng không phải gửi trùng?
5. Bổ sung tài liệu sau ngày tăng hạn mức có làm sự kiện cũ được dùng hạn mức mới không?
6. Phải ghi gì để phân biệt số yêu cầu, số được duyệt và số đã trả?
7. Tại sao luồng khai báo không được tự giữ chỗ trên sổ hạn mức?
8. Thông tin mới sau bản khai đã xác nhận cần được bàn giao ra sao?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Một bên mua có thể mua cho nhiều người hoặc tài sản; cần khóa đối tượng và liên kết hợp đồng/quyền lợi để không gán nhầm lịch sử.
2. Kết quả tra cứu chỉ phản ánh nguồn và phạm vi tìm kiếm. Lời xác nhận là một dữ kiện khác, gắn người khai, câu hỏi và ngày chốt; cả hai đều phải giữ mức xác minh phù hợp.
3. Hồ sơ có thể đóng do đã rút, từ chối hoặc lý do khác; muốn tính tiền cần dữ liệu quyết định và giao dịch thanh toán.
4. Khi chúng áp dụng các hợp đồng hoặc quyền lợi khác nhau và có căn cứ tách; không hợp nhất chỉ vì cùng người và ngày.
5. Không tự động. Cần chọn phiên bản có hiệu lực cho sự kiện theo hợp đồng; ngày nhận bổ sung không thay ngày xảy ra sự kiện.
6. Loại khoản tiền, giá trị, đồng tiền, đơn vị, ngày/trạng thái và nguồn. Những đại lượng này có thể khác nhau hoặc chưa biết.
7. Bản khai có thể chưa xác minh và không phải quyết định bồi thường; nếu tự giữ sẽ gây chiếm hạn mức sai, trùng hoặc vượt phạm vi thẩm quyền.
8. Giữ bản chốt, tạo phần bổ sung có nguồn, khác biệt, người xác nhận và thông báo đúng người xử lý theo quy tắc; không gán kiến thức mới về quá khứ.

</details>

## 17. Checklist nghiệm thu phần khai báo

- [ ] Mỗi câu hỏi xác định rõ người hoặc tài sản mà nó áp dụng.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người nhập thay được tách đúng.
- [ ] Phạm vi bảo hiểm hiện hữu nêu rõ có bao gồm nhóm và hồ sơ đang đề nghị không.
- [ ] Khoảng lịch sử có loại ngày, biên thời gian và ngày chốt rõ ràng.
- [ ] Có phân biệt Không, Có, Chưa rõ và Chưa trả lời.
- [ ] Không ép khách hàng tự đặt số hợp đồng hoặc số tiền không biết.
- [ ] Hợp đồng, quyền lợi và đối tượng được liên kết riêng.
- [ ] Số tiền có đồng tiền, đơn vị, loại khoản và cấp giới hạn.
- [ ] Trạng thái xử lý, quyết định và thanh toán không bị gộp.
- [ ] Sự kiện, hồ sơ gốc và lần bổ sung có mã/liên kết đủ để đếm đúng.
- [ ] Nghi trùng có quy trình đối chiếu, không tự kết luận hoặc xóa nguồn.
- [ ] Thông tin khách hàng khai được phân biệt với thông tin đã xác minh.
- [ ] Bản xác nhận và thay đổi sau đó có thể tái hiện theo thời điểm.
- [ ] Điểm chưa rõ được giao người xử lý và hiển thị trong bàn giao.
- [ ] Liên thông chi trả dùng đúng phiên bản tại ngày sự kiện và đúng sổ hạn mức theo sản phẩm.
- [ ] Bản khai không tự tạo giữ chỗ, cam kết chi trả hoặc quyết định thẩm định.
- [ ] Quyền truy cập, thông báo và tài liệu đính kèm chỉ dùng dữ liệu cần thiết.
- [ ] Có tiêu chí thử cho thời gian biên, nhiều người, bổ sung, gửi lại và thông tin mới sau ngày chốt.

## 18. Tài liệu tham khảo và cách sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026: Luật Kinh doanh bảo hiểm, nguồn Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 21–22 về thông tin và Điều 49 về bảo hiểm trùng, đồng thời kiểm tra căn cứ áp dụng trước khi xây dựng quyết định pháp lý.
2. [Prudential Việt Nam: Câu hỏi liên quan về quyền lợi bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/giai-quyet-quyen-loi-bao-hiem/cau-hoi-lien-quan/). Ví dụ sản phẩm cụ thể về chứng từ khoản đã được chương trình khác chi trả, không phải quy tắc phối hợp chung.
3. [Prudential Việt Nam: Hướng dẫn yêu cầu giải quyết quyền lợi qua website PRUOnline, bản ghi cập nhật tháng 08/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline-de-gqqlbh.pdf). Tham khảo cách liên kết số hồ sơ, tình trạng và thông tin bổ sung; không sao chép quy trình của doanh nghiệp này thành chuẩn bắt buộc.

Các nguồn đã được mở để đối chiếu khi soạn bài. Toàn bộ mô hình trường, mã, quy tắc minh họa, ngưỡng, công thức và bài tập là thiết kế học tập của bài; cần được thẩm định nghiệp vụ, sản phẩm và pháp chế khi áp dụng thực tế.
