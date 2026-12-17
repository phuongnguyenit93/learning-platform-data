# Chi phí dọn dẹp, cứu chữa và hạn chế tổn thất

> **Trọng tâm:** Đừng xét quyền lợi chỉ bằng tên trên hóa đơn. Cần xác định công việc thực sự đã làm, tài sản hoặc tổn thất mà công việc đó phục vụ, căn cứ bảo hiểm và phần chi phí không trùng với khoản khác.
>
> **Nguyên tắc cốt lõi:** Quyết định hành động khẩn cấp vì an toàn và quyết định thanh toán bảo hiểm là hai việc khác nhau. Khi nhận hồ sơ bổ sung, phải tính lại nghĩa vụ lũy kế theo đúng phiên bản và bộ giới hạn của sự kiện, không cấp thêm một hạn mức cho mỗi hóa đơn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cứu chữa, hạn chế tổn thất, dọn dẹp, sửa chữa, giám định và nâng cấp tài sản.
- Chuyển một gói dịch vụ hỗn hợp thành những dòng chi phí có căn cứ và bằng chứng riêng.
- Đánh giá tính cần thiết, hợp lý theo hoàn cảnh lúc quyết định, không chỉ theo kết quả cuối cùng.
- Xác định chủ thể chịu chi phí, chủ thể có quyền yêu cầu và người nhận tiền hợp lệ.
- Dùng hợp đồng và điều khoản có hiệu lực đối với sự kiện, kể cả khi công việc hoặc hóa đơn đến sau tái tục.
- Mô hình hóa giới hạn con, giới hạn chung, khấu trừ và mức sử dụng mà không trừ chồng tiền đã chi với cam kết chưa chi.
- Xử lý bổ sung, chứng từ trùng, điều chỉnh giảm và nhiều hồ sơ cùng sử dụng một hạn mức.
- Viết quyết định và tiêu chí chấp nhận có thể đối chiếu lại từng khoản tiền.

## 1. Phạm vi và cách dùng nguồn

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm tài sản và kỹ thuật. Đầu ra là một quyết định có thể giải thích: khoản nào được nhận xét theo căn cứ nào, cần bổ sung điều gì, được tính bao nhiêu và còn phải thanh toán cho ai. Đây không phải hướng dẫn tác nghiệp chữa cháy, xử lý kết cấu nguy hiểm hay chất thải. Những công việc đó cần do người có chuyên môn và thẩm quyền thực hiện.

**Căn cứ pháp luật được kiểm chứng:** Khoản 3 Điều 51 Luật Kinh doanh bảo hiểm nêu khoản chi ngoài tiền bồi thường: chi phí phòng ngừa, hạn chế thiệt hại phải cần thiết, hợp lý theo thỏa thuận; đồng thời xét khoản phát sinh khi thực hiện hướng dẫn của doanh nghiệp bảo hiểm. Điều 53 phân biệt chi phí giám định do doanh nghiệp bảo hiểm chi trả. Vì vậy, không được gom mọi khoản sau sự cố vào tiền sửa tài sản hoặc một quỹ dọn dẹp duy nhất. [Bản hợp nhất 31/VBHN-VPQH, Điều 51 và 53, trang 26](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=26).

Hai tài liệu sản phẩm cho thấy cần đọc đúng cấu trúc thỏa thuận:

- **Bảo Việt, Quy tắc mọi rủi ro tài sản 4257/QĐ-BHBV, ngày 24/07/2019:** Điều kiện chung 9 đặt việc giảm thiệt hại cùng thông báo và cung cấp thông tin trong quy trình khiếu nại. Việc có nghĩa vụ hành động không tự xác định số tiền mọi dịch vụ sẽ được thanh toán. Đây là ví dụ từ tài liệu cụ thể, không phải thời hạn hay quyền lợi áp dụng chung. [Quy tắc chính thức, Điều kiện 9, trang 7–8](https://baovietonline.com.vn/uploads/attachment/quy-tac-bao-hiem-bao-hiem-moi-rui-ro-tai-san-vi.pdf#page=7).
- **MSIG Việt Nam, mẫu bảo hiểm mọi rủi ro xây dựng:** Phần I gắn chi phí dọn dẹp sau sự cố với số tiền ghi riêng trong bảng kê. Bản ghi nhớ 2 còn xử lý sửa chữa tạm như một phần của sửa chữa cuối cùng khi không làm tăng tổng chi phí. Đây là ví dụ về hai cách định danh chi phí khác nhau, không phải căn cứ lấy hạn mức xây dựng áp sang mọi hợp đồng tài sản. [Mẫu chính thức, Phần I và Bản ghi nhớ 2, trang 4–5](https://www.msig.com.vn/sites/default/files/downloads/CAR%20wording%20-%20MR%20%28VN%29.pdf#page=4).

Các mô hình dữ liệu, bảng quyết định và toàn bộ số liệu dưới đây là **thiết kế học tập giả lập**, không phải điều khoản của các doanh nghiệp vừa dẫn. Khi triển khai, bộ phận nghiệp vụ và pháp chế phải xác nhận căn cứ áp dụng, tính hiệu lực và cách vận hành giới hạn trước khi cấu hình. Không dùng giả định trong bài để thu hẹp một nghĩa vụ theo pháp luật hoặc một quyền lợi của hợp đồng thực tế.

## 2. Phân loại theo mục đích, không theo nhãn hóa đơn

### 2.1. Sáu nhóm phải tách trước khi tính

| Nhóm | Câu hỏi quyết định | Ví dụ mô tả công việc | Rủi ro nếu phân loại sai |
|---|---|---|---|
| Cứu chữa, ứng phó sự cố | Công việc nhằm xử lý tình trạng nguy hiểm hoặc cứu tài sản nào? | Dịch vụ ứng cứu do đơn vị đủ năng lực thực hiện | Nhầm mọi chi phí ứng cứu đều là thiệt hại vật chất |
| Hạn chế tổn thất | Công việc nhằm ngăn phần thiệt hại nào tăng thêm? | Di chuyển hàng còn sử dụng được sang khu an toàn; bảo quản tạm | Chỉ nhìn hàng đã hỏng, bỏ chi phí bảo vệ hàng chưa hỏng |
| Dọn dẹp sau tổn thất | Phải thu gom, phân loại, vận chuyển, xử lý những gì và vì sao? | Thu gom mảnh vỡ, vận chuyển phế thải theo khối lượng được xác nhận | Biến tổng hóa đơn vệ sinh cơ sở thành chi phí của sự kiện |
| Sửa chữa, phục hồi | Công việc đưa tài sản nào về trạng thái được thỏa thuận? | Thay đoạn vách bị thiệt hại; sửa thiết bị | Tính lại phần tháo dỡ đã có trong đơn giá sửa chữa |
| Giám định, xác định tổn thất | Ai yêu cầu, ai thuê và ai có nghĩa vụ chịu chi phí? | Khảo sát nguyên nhân, đánh giá mức độ thiệt hại | Dùng hết giới hạn chi phí của người được bảo hiểm cho khoản khác bản chất |
| Bảo trì, nâng cấp, kinh doanh | Có phải xử lý suy giảm có sẵn, tăng công năng hoặc hoạt động thông thường? | Sơn lại toàn kho theo thiết kế mới; vệ sinh định kỳ | Gọi một cải tạo mong muốn là biện pháp khẩn cấp |

Một hoạt động có thể phục vụ nhiều mục đích. Thuê xe nâng vừa di chuyển hàng khỏi vùng bị ảnh hưởng vừa chuyển máy sang vị trí mới theo kế hoạch cải tạo. Cần tách thời gian máy, nhân công, tuyến vận chuyển hoặc khối lượng có thể chứng minh, không chọn toàn bộ hóa đơn cho nhóm có hạn mức cao nhất.

“Cứu chữa” trong bài mô tả mục tiêu ứng phó, không mặc định là một quyền lợi độc lập trong mọi sản phẩm. Nhãn vận hành nội bộ chỉ có ích nếu nối được với điều khoản, thỏa thuận hoặc căn cứ pháp luật tương ứng. Nếu chưa xác định được căn cứ, trạng thái đúng là chờ làm rõ, không phải tự tạo một quyền lợi mới.

### 2.2. Trình tự thời gian không thay thế mục đích

Dọn bùn ngay sau sự cố có thể vừa mở lối cho đơn vị ứng cứu vừa làm sạch cơ sở. Ngược lại, một công việc thực hiện vài ngày sau vẫn có thể nhằm hạn chế hư hại tiếp tục diễn ra nếu có bằng chứng phù hợp. Không dùng quy tắc “trong ngày là cứu chữa, sau ngày là dọn dẹp”.

Hồ sơ cần ghi hai lớp:

1. **Dữ kiện:** công việc, người thực hiện, thời gian, địa điểm, tài sản liên quan, khối lượng và chi phí.
2. **Kết luận:** công việc được xếp vào nhóm nào, vì mục tiêu gì, theo căn cứ nào và ai xác nhận.

Hai lớp không ghi đè nhau. Khi bằng chứng mới làm thay đổi kết luận, vẫn giữ được dữ kiện đã nhận và lý do đổi đánh giá.

### 2.3. Chỉ dẫn của doanh nghiệp bảo hiểm không phải câu trả lời cho mọi khoản

Cần phân biệt ba loại trao đổi:

- Tiếp nhận thông báo và hướng dẫn gửi hồ sơ.
- Hướng dẫn công việc cụ thể để kiểm soát thiệt hại hoặc phục vụ xử lý sự kiện.
- Quyết định chấp nhận phạm vi, mức chi hoặc thanh toán.

Một email “vui lòng gửi báo giá dọn dẹp” không tự tương đương với chỉ dẫn thuê toàn bộ dịch vụ. Ngược lại, khi có hướng dẫn thực hiện công việc cụ thể, hồ sơ phải giữ nội dung, người gửi, thẩm quyền, phạm vi và chi phí liên quan để đánh giá đúng nghĩa vụ, không bỏ qua chỉ vì biểu mẫu chưa có ô tương ứng.

Nếu hướng dẫn ban đầu bằng điện thoại, quy trình nên lưu bản ghi nhận có thời điểm và xác nhận tiếp theo phù hợp. Không tự bịa lại sự chấp thuận hoặc thay ngày một chứng từ để hoàn thiện hồ sơ.

## 3. Đánh giá cần thiết, hợp lý và gói bằng chứng

### 3.1. Đánh giá theo hoàn cảnh ra quyết định

Tính cần thiết trả lời: nếu không thực hiện công việc, nguy cơ thiệt hại hoặc yêu cầu xử lý nào được dự kiến? Tính hợp lý trả lời: phạm vi, quy mô và chi phí của phương án có tương xứng với tình huống và khả năng lựa chọn lúc đó không?

Không đòi người xử lý khẩn cấp biết trước kết quả. Một biện pháp hợp lý có thể không cứu được toàn bộ tài sản. Ngược lại, việc tài sản được bảo vệ thành công không chứng minh mọi phụ phí nhà cung cấp đưa ra đều hợp lý. Người phân tích cần đặc tả căn cứ và thẩm quyền đánh giá, không tự thay chuyên gia kỹ thuật kết luận hiệu quả ứng cứu.

Ví dụ học tập: đơn vị chuyên môn đề nghị chuyển ngay lô hàng ra khỏi khu có nguy cơ bị ảnh hưởng tiếp. Cuối cùng khu đó không bị thiệt hại thêm. Không thể chỉ dựa vào kết quả này để kết luận chi phí chuyển hàng là vô ích. Cần xem cảnh báo, tình trạng thực tế, phương án khả thi và quyết định đã có ở thời điểm thực hiện.

### 3.2. Không yêu cầu một bộ chứng từ giống nhau cho mọi công việc

| Câu hỏi cần chứng minh | Bằng chứng có thể phù hợp | Phần chưa đủ nếu chỉ có một tài liệu |
|---|---|---|
| Công việc có liên quan sự kiện không? | Nhật ký sự cố, vị trí, ảnh, lệnh công việc, biên bản hiện trường | Hóa đơn ghi chung “dịch vụ hỗ trợ” |
| Công việc có thực hiện không? | Nghiệm thu, nhật ký nhân công hoặc thiết bị, xác nhận bàn giao | Báo giá chưa được chấp nhận hoặc thực hiện |
| Khối lượng có hợp lý không? | Phiếu cân, số chuyến, giờ làm, diện tích và cách đo | Tổng tiền không có đơn vị tính |
| Đơn giá có căn cứ không? | Hợp đồng dịch vụ, bảng giá, báo giá so sánh nếu khả thi | Một báo giá sau sự kiện nhưng không rõ phạm vi |
| Có theo hướng dẫn không? | Chỉ dẫn và bản xác nhận phạm vi, người có thẩm quyền | Tin nhắn chỉ yêu cầu bổ sung thông tin |
| Có chi phí không liên quan không? | Tách dòng công việc, phân bổ được xác nhận | Hóa đơn gộp cả vệ sinh định kỳ và ứng cứu |
| Có thanh toán hoặc công nợ thật không? | Chứng từ chuyển tiền, xác nhận công nợ, đối chiếu cọc | Chỉ có tên người mua trên hóa đơn |
| Có phần trùng hoặc giảm giá không? | Hóa đơn điều chỉnh, bảng đối chiếu nhà cung cấp và dự toán sửa | Mỗi bộ phận khai riêng mà không nối cùng công việc |

Đây là gợi ý thiết kế gói bằng chứng, không phải danh sách hồ sơ bắt buộc của mọi sản phẩm. Khi thiếu một tài liệu, cần nêu đúng câu hỏi chưa trả lời và khả năng dùng chứng cứ thay thế phù hợp. Không yêu cầu “bổ sung toàn bộ hồ sơ” nếu chỉ còn thiếu khối lượng một chuyến vận chuyển.

### 3.3. Chi phí thực tế, báo giá, cọc và quyết toán

Bốn con số thường khác nhau:

- **Báo giá:** đề nghị của nhà cung cấp cho một phạm vi công việc.
- **Giá trị hợp đồng dịch vụ:** khoản các bên đã thỏa thuận, có thể còn điều chỉnh theo khối lượng.
- **Chi phí phát sinh được xác minh:** giá trị công việc đủ căn cứ sau đối soát.
- **Nghĩa vụ bảo hiểm được duyệt:** phần được chấp nhận sau đánh giá phạm vi và quy tắc tính.

Tiền cọc không được cộng vào chi phí thêm một lần khi hóa đơn quyết toán đã bao gồm cọc. Một chứng từ đã trả không tự làm khoản đó thuộc bảo hiểm; một công nợ chưa trả cũng không tự là khoản không có thật. Điều kiện ghi nhận và thanh toán phải dựa vào căn cứ của hồ sơ.

Đối với thuế, giảm giá, phần thu hồi, hoàn tiền hoặc khoản bên khác đã chịu, phải ghi rõ cơ sở số tiền dùng để tính. Không có một quy tắc trừ chung có thể tự áp cho mọi quan hệ thuế, hợp đồng dịch vụ và hợp đồng bảo hiểm.

### 3.4. Gói công việc hỗn hợp cần một khóa phân bổ

Giả sử hóa đơn 100 triệu gồm vận chuyển hàng an toàn, thu gom phế thải và dọn vệ sinh một khu không bị ảnh hưởng. Bảng phân bổ nên có:

- Dòng công việc gốc và tổng giá trị hóa đơn.
- Tỷ lệ hoặc khối lượng phân bổ cùng phương pháp xác định.
- Nhóm chi phí được đề nghị và nhóm được chấp nhận.
- Phần chưa rõ và phần không thuộc yêu cầu hiện tại.
- Người xác nhận phân bổ và bằng chứng tương ứng.

Tổng các phần phân bổ phải đối chiếu được với tổng gốc. Phần bị loại ở một quyền lợi không được chuyển tên sang quyền lợi khác mà không đánh giá lại bản chất. Trường hợp có hai căn cứ cùng có thể áp dụng, chỉ một khoản chi thực được phân bổ theo quyết định hợp lệ, không nhân đôi.

## 4. Phiên bản hợp đồng, thời gian và các bên

### 4.1. Một ngày hóa đơn không đủ để chọn kỳ bảo hiểm

Ít nhất cần lưu thời điểm sự kiện, khoảng thời gian công việc, ngày chứng từ, ngày nhận hồ sơ và ngày quyết định. Từ đó xác định điều khoản nào điều chỉnh mối liên hệ giữa công việc và sự kiện, cùng điều kiện về thời gian, địa điểm và chấp thuận nếu có.

Việc nhận hóa đơn sau ngày tái tục không tự làm chi phí chuyển sang hợp đồng mới. Cũng không mặc nhiên mọi dịch vụ sau sự kiện đều quay về hợp đồng cũ. Một hoạt động bảo trì mới, một nguy cơ mới hoặc một sự kiện độc lập cần được phân tích riêng theo dữ kiện và thỏa thuận.

Khi có sửa đổi giữa kỳ, cần phân biệt thời điểm ký, thời điểm có hiệu lực và phạm vi sửa đổi. Không lấy một hạn mức mới cao hơn để tính lại sự kiện cũ nếu chưa có căn cứ cho hiệu lực đó.

### 4.2. Tách ba câu hỏi về người

| Câu hỏi | Vai trò cần xác định | Chứng cứ cần nối |
|---|---|---|
| Ai mua bảo hiểm? | Bên mua, người đại diện ký kết | Hợp đồng, thẩm quyền đại diện |
| Quyền lợi của ai được bảo vệ? | Người được bảo hiểm, quyền lợi đối với tài sản | Bảng kê, điều khoản, sở hữu hoặc quan hệ liên quan |
| Ai có quyền nhận khoản tiền này? | Người được bảo hiểm, người thụ hưởng hoặc bên nhận được chỉ định hợp lệ | Thỏa thuận, ủy quyền, chỉ dẫn thanh toán và phạm vi hiệu lực |

Nhà cung cấp dịch vụ dọn dẹp không đương nhiên trở thành người thụ hưởng chỉ vì đã xuất hóa đơn. Bên thuê đã trả tiền thay chủ tài sản cũng chưa đủ để kết luận họ có quyền yêu cầu bảo hiểm hoặc nhận tiền trực tiếp. Cần tách nghĩa vụ bảo hiểm với việc các bên hoàn trả chi phí cho nhau.

Nếu doanh nghiệp bảo hiểm thanh toán trực tiếp nhà cung cấp theo thỏa thuận phù hợp, khoản đó phải giảm đúng công nợ và nghĩa vụ của hồ sơ. Không vừa trả nhà cung cấp vừa hoàn cho người được bảo hiểm cùng một dòng chi phí.

### 4.3. Sổ chi phí và sổ giới hạn cần cùng nhận diện một sự kiện

Một sự kiện có thể sinh nhiều yêu cầu: ứng cứu, vận chuyển tạm, dọn dẹp, sửa chữa và hóa đơn điều chỉnh. Mã hồ sơ tiếp nhận chỉ là mã công việc xử lý. Nó không tự tạo sự kiện mới hoặc bộ khấu trừ mới.

Khóa nghiệp vụ nên nối được: hợp đồng, phiên bản, tài sản hoặc địa điểm, sự kiện, quyền lợi, kỳ giới hạn và dòng công việc thực tế. Khi hai hồ sơ có cùng nhà cung cấp và số tiền nhưng phục vụ hai sự kiện khác nhau, chỉ đánh dấu nghi trùng để xác minh. Không tự xóa một yêu cầu hợp lệ vì trùng một thuộc tính.

## 5. Chuỗi tính tiền và kiểm soát hạn mức

### 5.1. Không bắt đầu bằng một tỷ lệ phần trăm

Thứ tự phân tích phù hợp là:

1. Xác định căn cứ cho từng nhóm chi phí và quan hệ với sự kiện.
2. Xác minh phần chi phí cần thiết, hợp lý, không trùng và cơ sở số tiền.
3. Xác định giới hạn riêng, giới hạn chung, kỳ áp dụng và phần đã sử dụng.
4. Áp dụng khấu trừ, tỷ lệ hoặc quy tắc phân bổ theo đúng trình tự đã được xác nhận.
5. Tính lại nghĩa vụ lũy kế, so với quyết định trước và lập phần thay đổi.
6. Đối chiếu tiền đã chi, cam kết chưa chi và người nhận trước khi tạo lệnh thanh toán.

Đây là khung phân tích; trình tự toán cụ thể phụ thuộc từng căn cứ. Không tự giả định mọi chi phí đều nằm trong số tiền bảo hiểm tài sản, đều được trả ngoài giới hạn đó, hoặc đều chịu chung một mức khấu trừ. Nếu tài liệu không rõ, phải mở câu hỏi nghiệp vụ, không âm thầm chọn cách có lợi cho việc viết công thức.

### 5.2. Ba cấu trúc giới hạn khác nhau

| Cấu trúc minh họa | Hệ quả cần đặc tả | Sai lầm thường gặp |
|---|---|---|
| Một giới hạn con nằm trong giới hạn chung | Dùng một khoản có thể làm giảm cả khả dụng giới hạn con và chung | Cộng hai trần thành hai quyền lợi độc lập |
| Một khoản có giới hạn riêng ngoài một phần quyền lợi khác | Phải xác định rõ quan hệ ngoài phần nào và có tổng trần nào khác không | Hiểu “ngoài tiền bồi thường” là không còn giới hạn hoặc điều kiện nào |
| Giới hạn bằng tỷ lệ với mức tiền tối đa | Cần xác định mẫu số, thời điểm xác định và thứ tự so sánh | Lấy tỷ lệ của tổng tiền khai thay vì cơ sở được thỏa thuận |

Nếu một điều khoản nói tỷ lệ của tổn thất, cần làm rõ đó là tổn thất khai báo, thiệt hại được chấp nhận, số tiền sau khấu trừ hay một đại lượng khác. Không tự dùng cùng tên “tổn thất” cho mọi số trong bảng tính.

### 5.3. Công thức chỉ dùng sau khi quy tắc đã chốt

Trong một mô hình học tập có hai nhóm M và D, nếu thỏa thuận xác nhận trần nhóm áp trước một khấu trừ chung, có thể biểu diễn:

```text
M_duoc_tinh = min(M_hop_le_luy_ke, tran_M_su_kien)
D_duoc_tinh = min(D_hop_le_luy_ke, tran_D_su_kien)
Nghia_vu_de_xuat = max(0, M_duoc_tinh + D_duoc_tinh - khau_tru_su_kien)
Nghia_vu_duyet = ap_dung_cac_gioi_han_chung_va_phan_bo_da_xac_nhan(Nghia_vu_de_xuat)
Phan_thay_doi = Nghia_vu_duyet_moi - Nghia_vu_duyet_truoc
```

Công thức này không mô tả mọi sản phẩm. Nếu khấu trừ riêng theo quyền lợi, nếu có tỷ lệ dưới giá trị, hoặc nếu quan hệ giữa chi phí và tiền bồi thường khác đi, phải thay đúng mô hình và kiểm thử lại. Không ghép công thức của sản phẩm này với mẫu số của sản phẩm khác.

### 5.4. Cam kết chưa chi không bao gồm tiền đã chi

Trong thiết kế sổ này, mức sử dụng được tính từ hai tập không giao nhau:

```text
Muc_su_dung = tien_da_chi_duoc_tinh_vao_gioi_han + cam_ket_duyet_con_chua_chi
Kha_dung = gioi_han - muc_su_dung
```

Dự phòng nghiệp vụ hoặc ước tính xử lý không mặc nhiên là cam kết đã được duyệt. Nếu hệ thống giữ chỗ tạm trong lúc thẩm định, phải đặt tên, quy tắc và trạng thái riêng để không nhầm với số tiền được chấp nhận.

Khi trả 20 từ một cam kết chưa chi 50, sổ chuyển thành đã chi tăng 20 và cam kết chưa chi giảm 20. Mức sử dụng không đổi. Nếu hệ thống vừa giữ cam kết 50 vừa cộng tiền trả 20, cùng nghĩa vụ đã bị tính hai lần.

### 5.5. Giải phóng giới hạn cần lý do và căn cứ

Chi phí giảm không luôn làm quyền lợi giảm: một nhóm có thể vẫn ở trần sau điều chỉnh. Ngược lại, nghĩa vụ giảm khi đã trả đủ có thể phát sinh khoản cần thu hồi, không phải một lệnh thanh toán âm. Thời điểm được phục hồi khả dụng phải theo điều khoản và quy tắc sổ đã xác nhận, không chỉ theo việc nhận hóa đơn giảm giá.

Việc đóng hồ sơ hành chính cũng không chứng minh cam kết đã được chi hoặc đã hết hiệu lực. Muốn giải phóng phải chỉ rõ khoản nào được hủy, thay thế, thanh toán hoặc thu hồi, bởi quyết định có thẩm quyền nào.

## 6. Luồng xử lý nghiệp vụ

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu và ưu tiên an toàn] --> B[Nhận diện sự kiện tài sản địa điểm]
    B --> C{Đủ căn cứ chọn phiên bản?}
    C -->|Chưa| D[Làm rõ thời gian và phạm vi]
    D --> B
    C -->|Đủ| E[Tách công việc và chủ thể chịu chi phí]
    E --> F[Đối chiếu chứng từ và công việc đã yêu cầu]
    F --> G{Có dấu hiệu trùng?}
    G -->|Có| H[Xác minh và nối bản thay thế]
    H --> F
    G -->|Không hoặc đã rõ| I[Phân loại căn cứ theo từng dòng]
    I --> J{Đủ bằng chứng cần thiết hợp lý?}
    J -->|Chưa| K[Yêu cầu bổ sung đúng câu hỏi]
    K --> F
    J -->|Đủ| L{Có căn cứ chấp nhận?}
    L -->|Không| M[Kết luận phần không chấp nhận có lý do]
    L -->|Có| N[Tính chi phí hợp lệ lũy kế]
    N --> O[Áp quy tắc khấu trừ và giới hạn]
    O --> P{Có giới hạn dùng chung?}
    P -->|Có| Q[Đối chiếu sổ và quyết định phân bổ]
    P -->|Không| R[Đối chiếu nghĩa vụ cũ và tiền đã chi]
    Q --> R
    R --> S[Duyệt thay đổi và cam kết chưa chi]
    S --> T[Xác minh người nhận và khoản còn trả]
    T --> U[Thanh toán đối soát lưu dấu vết]
    M --> V[Lưu căn cứ và tiếp nhận xem xét lại]
    U --> V
    V -->|Có chứng cứ mới| F
```

Luồng phân nhánh theo dòng công việc, không ép cả hồ sơ cùng kết quả. Nếu phần vận chuyển đã đủ căn cứ nhưng chi phí xử lý phế thải còn thiếu phiếu cân, cần xem xét khả năng quyết định phần tách được theo quy trình thực tế. Không sử dụng sơ đồ này để bỏ qua phê duyệt bắt buộc hoặc chia nhỏ hồ sơ nhằm vượt thẩm quyền.

Một kết luận không chấp nhận vẫn phải ghi dòng công việc, căn cứ, người phê duyệt và khả năng xem xét lại. Khi có tài liệu mới, không bắt đầu một yêu cầu độc lập với hạn mức mới; phải nối được phiên bản quyết định cũ.

## 7. Ví dụ hoàn chỉnh: một sự kiện, nhiều nhóm chi phí và hóa đơn sau tái tục

### 7.1. Dữ kiện và giả định của COST-HỌC

**Toàn bộ hợp đồng, tên tổ chức, điều khoản và số tiền trong ca này là giả lập.** Mục tiêu là kiểm tra phân loại, tính lũy kế và sổ giới hạn; không mô phỏng trọn vẹn một sản phẩm đang bán.

Công ty Kho Minh Hà là bên mua và người được bảo hiểm đối với kho K1. Đơn vị Dịch vụ An Toàn thực hiện ứng cứu và dọn dẹp. Công ty bảo hiểm Học Tập là doanh nghiệp giải quyết hồ sơ. Không có chỉ định người thụ hưởng khác cho khoản chi trong ca. Thanh toán trực tiếp nhà cung cấp chỉ được thực hiện theo ủy quyền và xác nhận công nợ hợp lệ; việc xuất hóa đơn tự nó không đủ.

Sự kiện E1 tại K1 xảy ra ngày 20/11/2026. Hợp đồng V1 có kỳ giới hạn từ 01/12/2025 đến hết 30/11/2026. V2 tái tục từ 01/12/2026, có giới hạn cao hơn nhưng không áp dụng cho E1. Giả định V1 đã xác nhận chi phí hợp lý trực tiếp gắn E1 có thể hoàn tất trong 60 ngày sau sự kiện theo hồ sơ và hướng dẫn phù hợp; không phải cứ phát sinh sau hết hạn là bị loại hoặc được nhận tự động.

Các bên có thẩm quyền đã xác nhận phạm vi của E1 và cách áp dụng các quy tắc sau trong ca, bao gồm việc chúng không thay thế nghĩa vụ bắt buộc khác:

| Quy tắc V1 giả lập | Giá trị hoặc cách áp dụng |
|---|---|
| Nhóm M | Chi phí ứng phó và hạn chế thiệt hại được chấp nhận theo căn cứ của từng công việc |
| Trần M | 100 triệu đồng cho E1 |
| Nhóm D | Dọn dẹp sau E1, khối lượng và mức giá được xác minh |
| Trần D | 80 triệu đồng cho E1 |
| Khấu trừ | 10 triệu đồng một lần cho tổng M và D của E1, sau trần nhóm |
| Trần chi phí chung mỗi sự kiện | 200 triệu đồng sau khấu trừ |
| Trần chi phí chung trong kỳ V1 | 260 triệu đồng cho M và D tại các địa điểm thuộc phạm vi |
| Mức sử dụng trước E1 | 110 triệu đồng của các sự kiện khác: đã chi 80, cam kết chưa chi 30 |
| Cơ sở số tiền | Triệu đồng; đã loại phần thuế được khấu trừ, khoản giảm giá hoặc hoàn trả đã biết; không có bảo hiểm khác trùng phạm vi trong ca chính |
| Chi phí giám định G | Do doanh nghiệp bảo hiểm trực tiếp thuê và chịu; tách ngoài bảng M/D của ca |

Như vậy, trước E1 khả dụng chung V1 là 260 − 110 = **150 triệu đồng**. Không lấy 260 trừ thêm cả 110 và các thành phần 80, 30 vì 110 đã gồm hai phần đó.

### 7.2. Hồ sơ lần đầu

Đơn vị chuyên môn xác nhận công việc đã thực hiện và tính phù hợp. Bảng này là kết quả sau đối chiếu bằng chứng, không phải quyết định chỉ dựa vào lời ghi trên hóa đơn.

| Mã công việc | Nội dung | Số tiền khai | Kết quả lần đầu | Căn cứ xử lý |
|---|---|---:|---:|---|
| M1 | Dịch vụ ứng phó, kiểm soát ảnh hưởng tiếp tục của sự cố | 32 | M: 32 | Nhật ký, nghiệm thu, đơn giá đủ căn cứ |
| M2 | Di chuyển và bảo quản lô hàng còn sử dụng được | 18 | M: 18 | Danh mục hàng, vị trí, khối lượng và mục tiêu rõ |
| D1 | Thu gom, vận chuyển phần phế thải đã xác minh | 60 | D: 60 | Khối lượng được nghiệm thu và đối chiếu |
| D2 | Phần phân loại, vận chuyển bổ sung | 10 | Chờ xác minh | Chưa đối chiếu đủ khối lượng, không kết luận trùng hay loại |
| X1 | Cải tạo bố trí, sơn lại khu không bị ảnh hưởng | 20 | Không đưa vào M/D | Công việc nâng cấp độc lập, ngoài căn cứ chi phí E1 của ca |
| G1 | Giám định do Học Tập trực tiếp thuê | 12 | Theo sổ G riêng | Không trừ vào trần M/D hoặc tính lại cho Minh Hà |

Tổng chi phí M đủ căn cứ là 50; D đủ căn cứ là 60. D2 chưa được đưa vào số duyệt. Đừng đổi “chờ chứng cứ” thành “không thuộc bảo hiểm”, và đừng cộng G1 vào tiền yêu cầu của người được bảo hiểm.

```text
M lần đầu = min(32 + 18, 100) = 50
D lần đầu = min(60, 80) = 60
Nghĩa vụ đề xuất = 50 + 60 - 10 = 100
Nghĩa vụ E1 sau các trần còn lại = min(100, 200, 150) = 100
```

Ngày 25/11/2026, nghĩa vụ E1 được duyệt 100. Sau đó đã thanh toán 60, còn cam kết chưa chi 40. Sổ V1 cho toàn bộ sự kiện là: đã chi 80 + 60 = 140; cam kết chưa chi 30 + 40 = 70; mức sử dụng 210; khả dụng **50**.

Phân biệt khả dụng 50 của toàn kỳ với khoản còn trả 40 của E1. Khả dụng không phải số tiền tùy ý được chi cho E1; E1 chỉ có thể nhận thêm nếu có nghĩa vụ được xác lập và còn các giới hạn liên quan.

### 7.3. Hồ sơ bổ sung đến sau tái tục

Ngày 12/12/2026 nhận các tài liệu:

- M3: công việc bảo quản bổ sung 20 triệu, có hướng dẫn cụ thể và bằng chứng thực hiện phù hợp căn cứ của ca.
- D2: chứng minh đủ phần 10 triệu từng chờ xác minh.
- D3: 20 triệu dọn dẹp bổ sung, đã nghiệm thu và không nằm trong D1 hoặc D2.
- Một bản sao hóa đơn D1 được bộ phận khác đính kèm lại.

M3, D2, D3 đều được xác nhận gắn E1 và đáp ứng điều kiện thời gian của V1 giả lập. Bản sao D1 chỉ nối thêm bằng chứng, không làm tăng chi phí. V2 không được chọn chỉ vì ngày tiếp nhận là 12/12.

```text
M hợp lệ lũy kế = 32 + 18 + 20 = 70
D hợp lệ lũy kế = 60 + 10 + 20 = 90
M được tính = min(70, 100) = 70
D được tính = min(90, 80) = 80
Nghĩa vụ đề xuất lũy kế E1 = 70 + 80 - 10 = 140
Khả dụng dành cho E1 khi tính lại = 260 - 110 = 150
Nghĩa vụ E1 mới = min(140, 200, 150) = 140
Phần tăng nghĩa vụ = 140 - 100 = 40
Còn phải trả E1 = 140 - 60 đã trả = 80
```

“Khả dụng dành cho E1 khi tính lại” loại mức sử dụng của chính E1 cũ khỏi phần bị trừ; nếu lấy khả dụng hiển thị 50 rồi chặn toàn bộ nghĩa vụ mới ở 50 sẽ tính sai. Một cách tương đương là xét phần tăng 40 với khả dụng 50, với điều kiện không bỏ sót thay đổi các trần và quan hệ phân bổ.

| Khoản đối chiếu | Trước bổ sung | Sau bổ sung | Ý nghĩa |
|---|---:|---:|---|
| Nghĩa vụ E1 | 100 | 140 | Tăng 40, không tăng 140 |
| Tiền đã chi E1 | 60 | 60 | Chưa phát sinh thanh toán mới |
| Cam kết E1 còn chưa chi | 40 | 80 | Thay 40 bằng 80, không cộng 80 thành 120 |
| Mức sử dụng sự kiện khác | 110 | 110 | Không thay đổi vì bổ sung E1 |
| Mức sử dụng chung V1 | 210 | 250 | Tăng đúng 40 |
| Khả dụng chung V1 | 50 | 10 | V2 không bị dùng |

Chi phí M và D đủ căn cứ trước trần là 160. Trong cấu hình ca, 10 bị giới hạn ở nhóm D và 10 là khấu trừ, nên nghĩa vụ là 140. Đây không phải hai lần khấu trừ 10. Phần tăng được duyệt 40 cũng khác khoản còn trả 80: 80 bao gồm 40 đã được duyệt từ lần đầu nhưng chưa thanh toán.

### 7.4. Đối soát cọc và người nhận

Giả sử Minh Hà đã cọc nhà cung cấp 30, còn công nợ dịch vụ hợp lệ được xác định riêng. Số cọc không làm chi phí tăng thêm 30. Muốn Học Tập trả trực tiếp một phần cho nhà cung cấp phải có chỉ dẫn hợp lệ và đối chiếu khoản đã trả thay.

Một phương án giả lập được duyệt: trong 80 còn phải trả, chuyển 50 cho nhà cung cấp theo ủy quyền và 30 cho Minh Hà theo phần hoàn trả được xác nhận. Tổng lệnh vẫn là 80, không phải 80 + 50. Phân bổ người nhận không làm tăng nghĩa vụ E1 hoặc tạo thêm trần D.

Nếu có tranh chấp công nợ dịch vụ, không kết luận bên nào đúng chỉ từ vai trò bên mua bảo hiểm. Có thể cần giữ phần chỉ dẫn thanh toán chưa rõ, đồng thời xử lý phần tách được theo căn cứ và thẩm quyền. Không tự gửi tiền vào tài khoản thay thế do một người không đủ quyền cung cấp.

### 7.5. Các lựa chọn thiết kế và lý do

1. **Tách dòng công việc khỏi dòng chứng từ:** một công việc có thể có báo giá, hóa đơn và bản điều chỉnh; nếu lấy số file đính kèm làm số chi phí sẽ trùng.
2. **Giữ hai sổ M/D và G:** tránh dùng hạn mức chi phí của ca cho một khoản do doanh nghiệp bảo hiểm trực tiếp chịu; cũng tránh hoàn trả lại G1 lần hai.
3. **Tính E1 lũy kế:** giữ đúng khấu trừ một lần và trần nhóm dù bổ sung sau tái tục.
4. **Tách nghĩa vụ và dòng tiền:** giải thích vì sao tăng nghĩa vụ 40 nhưng còn phải trả 80, đồng thời kiểm soát người nhận.
5. **Lưu căn cứ cho phần chờ:** D2 có thể chuyển sang chấp nhận sau chứng cứ mới mà không xóa quyết định lần đầu hoặc tạo sự kiện giả.

Các lý do trên có thể kiểm tra được bằng bảng đối chiếu, không chỉ là khẩu hiệu “lưu lịch sử”.

## 8. Biến thể độc lập: trùng, điều chỉnh và tranh chấp giới hạn

**Mỗi biến thể dưới đây bắt đầu từ trạng thái cuối mục 7.3, trừ khi nêu khác. Không cộng các biến thể thành một chuỗi thực tế.**

### 8.1. Cùng công việc được kê vào dọn dẹp và sửa chữa

Hóa đơn mới có 15 triệu tháo dỡ. Dự toán sửa chữa tài sản đã bao gồm đúng công việc này. Cần nối mã công việc và kiểm tra khối lượng, không chỉ so tên hóa đơn. Nếu đúng cùng phần việc, tổng chi phí chỉ được ghi nhận một lần theo căn cứ phân loại đã duyệt.

Nếu tháo dỡ phục vụ hai mục tiêu khác nhau, phải xác nhận cách phân bổ và phần nào đã nằm trong giá sửa. Không lấy toàn bộ 15 vào D rồi lại giữ nguyên toàn bộ đơn giá sửa. Khi một khoản được chuyển nhóm, phải điều chỉnh cả hai sổ liên quan, không chỉ thêm vào nhóm đích.

### 8.2. Hóa đơn giảm nhưng nghĩa vụ chưa giảm tương ứng

Tại cuối mục 7.3, D hợp lệ là 90 nhưng chỉ được tính 80. Nhà cung cấp xác nhận giảm 10 của đúng D3; không phải hoàn tiền cho một khoản khác. D hợp lệ còn 80, phần được tính vẫn 80. Nghĩa vụ E1 vẫn là 140; không giải phóng 10 chỉ vì tổng hóa đơn giảm 10.

Đây là điểm kiểm thử quan trọng cho mọi cấu trúc có trần. Chỉ lấy “số tiền điều chỉnh chứng từ” làm “số tiền điều chỉnh bảo hiểm” sẽ sai ngay cả khi chứng từ điều chỉnh hoàn toàn hợp lệ.

### 8.3. Điều chỉnh lớn hơn và cam kết chưa chi

Biến thể độc lập: tổng phần giảm được xác nhận của D là 30 so với D hợp lệ 90. D còn 60. M vẫn 70, nên nghĩa vụ E1 mới bằng 70 + 60 − 10 = **120**.

Nếu vẫn chỉ mới chi 60, cam kết chưa chi giảm từ 80 xuống 60, nghĩa vụ giảm 20. Mức sử dụng chung V1 từ 250 xuống 230 và khả dụng tăng từ 10 lên 30 theo quyết định điều chỉnh hợp lệ của ca. Không cần tạo giao dịch thu hồi khi khoản giảm còn nằm trong phần chưa chi.

Biến thể khác, nếu đã trả đủ 140: xuất hiện chênh lệch đã trả vượt nghĩa vụ mới là 20. Không tạo “chi trả −20”. Phải theo dõi khoản cần đối soát hoặc thu hồi và căn cứ phục hồi giới hạn tương ứng. Không mặc định tiền chưa thu hồi đã sẵn sàng chi cho một yêu cầu khác.

### 8.4. Hai hồ sơ cùng nhìn thấy 10 còn lại

Khả dụng chung V1 sau mục 7.3 là 10. Hai hồ sơ độc lập E3 và E4 cùng đề xuất nghĩa vụ ròng tăng 6 và 9; đã xét xong các điều kiện, trần riêng và khấu trừ của từng sự kiện. Không có khoản nào trong 6 và 9 đã nằm trong mức sử dụng 250.

Nếu hai người cùng duyệt theo ảnh chụp số dư cũ, tổng sử dụng có thể thành 265, vượt 260. Cần một quyết định phân bổ có căn cứ và ghi sổ thống nhất. Không lấy thứ tự tải hồ sơ hoặc thời điểm nhân viên bấm duyệt làm quy tắc ưu tiên mặc nhiên.

Giả sử **riêng ca này** các bên đủ thẩm quyền đã xác nhận phân bổ phần 10 theo tỷ lệ 6:9. Khi đó E3 được 4, E4 được 6; tổng đúng 10, phần chưa được phân bổ là 2 và 3. Đây không phải nguyên tắc chia chung của pháp luật hay mọi hợp đồng. Nếu chưa có căn cứ phân bổ, phải chuyển xử lý thẩm quyền, không tự chọn người thắng.

### 8.5. Chi phí để tuân thủ yêu cầu môi trường

Một hóa đơn có cả xử lý phần phế thải E1 và cải tạo hệ thống xử lý chung cho những năm sau. Yêu cầu của cơ quan có thẩm quyền là bằng chứng về nghĩa vụ công việc, không tự thay thế căn cứ xác định bên bảo hiểm chịu khoản nào.

Cần tách phạm vi, nguyên nhân, địa điểm, thời gian và cách tính của từng phần. Công việc liên quan ô nhiễm, khu ngoài địa điểm, chất thải đặc thù hoặc nâng cấp tiêu chuẩn có thể cần điều khoản và thẩm định riêng. Không dùng nhãn “bắt buộc thực hiện” để tự trả toàn bộ, cũng không gạt toàn bộ vì có một phần nâng cấp.

### 8.6. Biện pháp thất bại và tài sản không thiệt hại thêm

Một khoản bảo quản không đạt kết quả như kỳ vọng. Kết luận cần dựa vào bằng chứng về mục tiêu, phương án được lựa chọn, hoàn cảnh và điều kiện áp dụng; không dùng kết quả thất bại làm lý do tự động từ chối. Tương tự, việc hàng đã được cứu không tự loại chi phí vì “không có thiệt hại ở hàng đó”.

Người phân tích phải đặc tả ai có quyền xác nhận đánh giá chuyên môn và cách ghi lý do. Không cho hệ thống tự suy tính cần thiết chỉ từ cột số tiền tài sản bị hỏng.

## 9. Đầu ra phân tích và tiêu chí chấp nhận

### 9.1. Bộ dữ liệu quyết định tối thiểu

| Nhóm thông tin | Trường hoặc quan hệ cần có | Ví dụ trong ca |
|---|---|---|
| Nhận diện | Hợp đồng, phiên bản, kỳ, địa điểm, tài sản, sự kiện | V1, K1, E1 |
| Chủ thể | Bên mua, người được bảo hiểm, bên chịu chi, người nhận, thẩm quyền | Minh Hà, An Toàn, Học Tập |
| Công việc | Mục đích, phạm vi, thời gian, khối lượng, đơn vị tính | M2 bảo quản lô hàng |
| Chứng cứ | Bản gốc, phiên bản, tài liệu thay thế, điểm còn thiếu | D2 cần đối chiếu khối lượng |
| Phạm vi | Nhóm đề nghị, nhóm chấp nhận, căn cứ và lý do | D3 thuộc D theo quy tắc ca |
| Cơ sở tiền | Khai báo, được xác minh, giảm giá, thuế, phần trùng | D lũy kế 90 |
| Quy tắc tính | Trần, khấu trừ, quan hệ chung, thứ tự và người xác nhận | D trần 80 trước khấu trừ chung |
| Quyết định | Nghĩa vụ cũ, mới, chênh lệch, người duyệt | 100 → 140, tăng 40 |
| Sổ và dòng tiền | Đã chi, cam kết chưa chi, khả dụng, chỉ dẫn thanh toán | Đã chi 60, còn 80 |
| Điều chỉnh | Nguyên nhân, chứng từ giảm, ảnh hưởng thực tế lên nghĩa vụ | D giảm 10 nhưng vẫn ở trần |

Không nhất thiết đặt tên trường giống bảng này. Điều quan trọng là người kiểm tra có thể lần ngược từ một khoản thanh toán đến công việc, bằng chứng và quy tắc mà không cần hỏi lại trí nhớ của người xử lý.

### 9.2. Tiêu chí chấp nhận nghiệp vụ

1. Khi hóa đơn chứa cả ứng cứu và vệ sinh định kỳ, hệ thống cho phép tách dòng và lưu căn cứ phân bổ; không ép toàn hóa đơn vào một nhóm.
2. Một chỉ dẫn gửi báo giá không được hiển thị như quyết định chấp nhận chi phí; mỗi loại xác nhận có trạng thái và thẩm quyền riêng.
3. Công việc thiếu khối lượng được giữ ở trạng thái chờ với câu hỏi cụ thể; không tự chuyển thành bị loại hoặc được duyệt bằng 0 mà mất lý do.
4. Khi chứng cứ bổ sung làm D2 đủ căn cứ, quyết định mới nối được trạng thái cũ và không tạo một sự kiện khác.
5. E1 nhận hồ sơ ngày 12/12 vẫn dùng V1 theo giả định thời gian của ca; hạn mức V2 không bị dùng.
6. Nếu công việc không đáp ứng quan hệ với E1 hoặc điều kiện thời gian, không tự đưa vào V1 chỉ vì số hợp đồng cũ được nhập sẵn.
7. Bản sao D1 không làm tăng D lũy kế; một hóa đơn thật cho công việc khác không bị loại chỉ vì trùng nhà cung cấp và số tiền.
8. G1 do doanh nghiệp bảo hiểm thuê được theo dõi riêng; không trừ vào quỹ M/D của ca và không hoàn cho Minh Hà lần hai.
9. Lần đầu M 50 và D 60 cho nghĩa vụ 100 theo quy tắc ca; khấu trừ 10 được ghi nhận ở cấp E1.
10. Bổ sung M 20 và D 30 làm nghĩa vụ lũy kế 140, tăng 40; khấu trừ không áp thêm một lần.
11. Sau bổ sung, tiền đã chi 60 và cam kết chưa chi 80 cùng thể hiện nghĩa vụ 140, không thành 180 hoặc 200.
12. Khi trả 20 từ cam kết 80, đã chi E1 thành 80 và cam kết còn 60; mức sử dụng không tăng.
13. Trước khi duyệt phần tăng, đối chiếu cả trần nhóm, trần sự kiện và trần chung kỳ; không dùng một số dư duy nhất thay mọi giới hạn.
14. Hai hồ sơ dùng cùng quỹ không thể cùng ghi nhận vượt khả dụng; nếu chưa có căn cứ phân bổ phải chuyển xử lý đúng thẩm quyền.
15. D giảm từ 90 xuống 80 không làm nghĩa vụ 140 thay đổi; mọi giải phóng giới hạn phải dựa trên kết quả tính lại.
16. D giảm từ 90 xuống 60 khi mới trả 60 làm cam kết còn 60 và nghĩa vụ 120; không tạo một giao dịch thu hồi không tồn tại.
17. Một yêu cầu đổi người nhận không làm đổi tổng nghĩa vụ; lệnh thanh toán phải nối ủy quyền, công nợ và phần đã trả.
18. Mọi thay đổi phạm vi, số tiền hoặc sổ giới hạn lưu được người duyệt, thời điểm, lý do và bản quy tắc sử dụng; không sửa mất kết quả cũ.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Coi mọi chi sau sự cố là dọn dẹp | Gom sửa chữa, giám định, nâng cấp vào cùng quỹ | Phân loại theo công việc, mục đích và căn cứ |
| Có nghĩa vụ ứng cứu nên trả mọi hóa đơn | Bỏ bước xác định cần thiết, hợp lý và trách nhiệm | Tách nghĩa vụ hành động với quyết định tài chính |
| Phải có chấp thuận trước trong mọi tình huống | Áp điều kiện không có trong căn cứ, cản trở ứng phó an toàn | Xác nhận quy tắc của từng khoản, cơ chế ghi nhận khẩn cấp |
| Không cứu được tài sản thì không trả chi phí | Đánh giá bằng kết quả thay cho hoàn cảnh ra quyết định | Lưu nhận định và bằng chứng ở thời điểm lựa chọn |
| Tài sản chưa hỏng nên không có chi hạn chế | Bỏ chi phí bảo vệ phần chưa bị thiệt hại | Xác định mục tiêu và điều kiện quyền lợi |
| Hóa đơn ghi đúng tên nhóm là đủ | Không kiểm chứng khối lượng, phạm vi và phần trùng | Nối hóa đơn với công việc được xác minh |
| Cọc cộng thêm vào quyết toán | Tính một khoản tiền hai lần | Đối chiếu cọc, phát sinh và số còn nợ |
| Tháo dỡ có trong giá sửa vẫn kê thêm D | Nhân đôi công việc qua hai bộ phận | Dùng khóa công việc và đối chiếu phạm vi đơn giá |
| Ngày hóa đơn mới nên dùng V2 | Dùng sai phiên bản và nguồn hạn mức | Phân biệt sự kiện, công việc, chứng từ và tiếp nhận |
| Tạo sự kiện mới cho mỗi lần bổ sung | Khấu trừ hoặc hạn mức bị đặt lại | Tính lũy kế trên E1 và giữ lịch sử quyết định |
| Lấy trần D cộng với trần chung | Tăng quyền lợi không có căn cứ | Mô hình quan hệ bao gồm, bổ sung và độc lập |
| Trừ đã chi khỏi cam kết vốn đã gồm tiền đó rồi lại trừ cả hai | Làm thiếu khả dụng hoặc nghĩa vụ | Định nghĩa rõ cam kết còn chưa chi, không giao với đã chi |
| Chi phí giảm bao nhiêu, giải phóng bấy nhiêu | Sai khi vẫn vướng trần | Tính lại nghĩa vụ trước khi đổi sổ |
| Duyệt theo số dư đọc trước của từng hồ sơ | Hai quyết định cộng lại vượt trần | Ghi nhận thống nhất và kiểm tra lại tại lúc duyệt |
| Ai gửi hóa đơn thì trả người đó | Trả sai chủ thể hoặc trả trùng nhà cung cấp | Xác minh quyền yêu cầu, quyền nhận và ủy quyền |
| Chuyển mọi khoản môi trường thành quyền lợi dọn dẹp | Trộn nghĩa vụ tuân thủ và trách nhiệm bảo hiểm | Tách phần việc, loại trừ, mở rộng và thẩm quyền |
| Thiếu một phiếu cân thì giữ toàn bộ hồ sơ | Trì hoãn cả khoản đã đủ căn cứ | Xem xét phần tách được, bổ sung đúng câu hỏi |
| Đóng hồ sơ là tự hủy cam kết | Làm số dư đẹp nhưng nghĩa vụ thực còn | Giải phóng bằng quyết định và đối soát có căn cứ |

## Bài thực hành

Các bài tập độc lập, đơn vị triệu đồng. Chỉ dùng quy tắc được nêu; không bổ sung giả định từ ca khác hoặc sản phẩm thật.

### Bài 1. Một hóa đơn, bốn bản chất

Hóa đơn 60 gồm: 20 bảo quản hàng có nguy cơ hỏng thêm, 25 thu gom phế thải sự kiện, 10 vệ sinh định kỳ khu không ảnh hưởng, 5 công việc đang thiếu xác nhận khối lượng. Tất cả số tiền đã rõ cơ sở thuế. Căn cứ của bài cho phép nhóm hạn chế và dọn dẹp nếu đủ bằng chứng; không có trần hoặc khấu trừ để tính ở bước này.

Hãy phân loại số đã đủ căn cứ và số chưa quyết định. Nếu nhà cung cấp gửi bản sao cùng hóa đơn qua một bộ phận khác thì tổng khai báo có tăng thành 120 không? Cần yêu cầu bổ sung điều gì cho phần 5?

<details>
<summary>Đáp án bài 1</summary>

- 20 được xem xét trong nhóm hạn chế; 25 trong nhóm dọn dẹp, với giả định các bằng chứng khác đã đủ như đề.
- 10 vệ sinh định kỳ độc lập không đưa vào chi phí sự kiện này; lưu lý do, không đổi tên thành hạn chế tổn thất.
- 5 chờ xác nhận khối lượng và quan hệ công việc. Yêu cầu đúng biên bản, nhật ký hoặc chứng cứ thay thế phù hợp, không đòi làm lại toàn bộ hồ sơ.
- Bản sao không làm tăng chi phí. Nối về hóa đơn và công việc gốc; tổng hóa đơn vẫn 60, phần đã đủ căn cứ cho hai nhóm là 45, không phải 120 hoặc 60 được duyệt.

</details>

### Bài 2. Bổ sung sau khi đã trả một phần

Theo cấu hình COST-HỌC V1, một sự kiện khác có M 40, D 50 được xác nhận; khấu trừ 10 một lần sau trần nhóm M 100/D 80. Không vướng trần chung. Nghĩa vụ lần đầu 80, đã trả 30, cam kết chưa chi 50. Hồ sơ bổ sung hợp lệ làm M tăng 15 và D tăng 40.

Tính nghĩa vụ mới, phần tăng và khoản còn phải trả. Một nhân viên đề nghị tạo cam kết mới 115 bên cạnh cam kết 50 vì “đây là hồ sơ bổ sung”. Hãy kiểm tra.

<details>
<summary>Đáp án bài 2</summary>

M lũy kế 55, D lũy kế 90 nhưng chỉ được tính 80. Nghĩa vụ mới 55+80−10=125; phần tăng 125−80=45; còn trả 125−30=95.

Cam kết chưa chi phải thay từ 50 thành 95, không cộng thêm một nghĩa vụ độc lập. Số 115 của nhân viên cũng sai phép tính và không thể dùng để duyệt. Khấu trừ không trừ lại trên riêng hóa đơn bổ sung. Trước khi ghi sổ thực tế vẫn cần đối chiếu các giới hạn và tính đồng thời, dù đề đã cho không vướng trần chung.

</details>

### Bài 3. Giảm chi phí khi đang ở trần

Một sự kiện theo cấu hình M 100/D 80, khấu trừ 10 có M 70 và D 95, nghĩa vụ 140. Chưa thay đổi M và không vướng trần chung. Xét hai nhánh độc lập:

1. D được điều chỉnh giảm 12.
2. D được điều chỉnh giảm 25; đã trả 60, cam kết chưa chi 80.

Tính tác động lên nghĩa vụ và cam kết. Vì sao không dùng trực tiếp 12 hoặc 25 để giảm số tiền bảo hiểm phải chịu?

<details>
<summary>Đáp án bài 3</summary>

1. D còn 83, phần được tính vẫn 80. Nghĩa vụ 70+80−10=140, chưa có giảm nghĩa vụ.
2. D còn 70, phần được tính 70. Nghĩa vụ 70+70−10=130, giảm 10 so với 140. Đã trả 60 nên cam kết chưa chi còn 70, thay cho 80.

Trần D hấp thụ một phần giảm chi phí: không thể đồng nhất điều chỉnh hóa đơn với điều chỉnh trách nhiệm. Phải lưu cả giá trị hợp lệ trước trần và kết quả sau trần để giải thích được sự khác biệt.

</details>

### Bài 4. Giới hạn dùng chung và phân bổ

Một kỳ có trần 300, đã chi 180 và cam kết còn chưa chi 90. Hai yêu cầu A, B đề xuất nghĩa vụ ròng tăng 18 và 27, chưa nằm trong mức sử dụng. Giả định các bên có thẩm quyền đã xác nhận chia phần khả dụng theo tỷ lệ 18:27 cho hai yêu cầu này.

Tính khả dụng, phần được phân bổ và tổng mức sử dụng sau ghi nhận. Nếu không có thỏa thuận phân bổ như đề, có được tự dùng thời gian bấm duyệt làm ưu tiên không?

<details>
<summary>Đáp án bài 4</summary>

Khả dụng 300−180−90=30. Tổng đề xuất 45, tỷ lệ 2:3 nên A nhận 12 và B nhận 18. Tổng ghi nhận tăng 30, mức sử dụng cuối 300; phần chưa được phân bổ là 6 và 9.

Không được coi A hoặc B có thể tự duyệt trọn 18 hay 27 dựa trên số dư 30 mà không đối chiếu yêu cầu còn lại. Nếu thiếu căn cứ phân bổ, cần chuyển quyết định đúng thẩm quyền; thứ tự bấm duyệt không tự trở thành quy tắc hợp đồng.

</details>

### Bài 5. Hóa đơn mới, người nhận mới và sự kiện cũ

E8 xảy ra ngày 28/11 trong V1; V2 tái tục từ 01/12. V1 của bài cho phép chi phí trực tiếp gắn E8 hoàn tất trong 60 ngày nếu đáp ứng điều kiện. Ngày 10/12 nhận hóa đơn dọn dẹp; bằng chứng cho thấy công việc phù hợp E8. Hóa đơn ghi bên thuê kho đã đặt dịch vụ, trong khi chủ kho là người được bảo hiểm. Một email chỉ ghi “đã nhận hồ sơ, đề nghị gửi báo giá” của nhân viên bảo hiểm. Nhà cung cấp yêu cầu nhận toàn bộ tiền bảo hiểm vào tài khoản mới qua tin nhắn của một người chưa xác minh thẩm quyền.

Nêu quyết định có thể đưa ra về phiên bản, điều gì chưa đủ để kết luận người nhận, và vì sao email không giải quyết xong mọi câu hỏi. Không tự tạo số tiền để tính.

<details>
<summary>Đáp án bài 5</summary>

Phiên bản cần xét là V1 theo quan hệ E8 và điều kiện thời gian được đề xác nhận; ngày hóa đơn không tự chuyển sang V2. Vẫn phải đánh giá phạm vi, chi phí và các giới hạn của V1, không mặc nhiên chấp nhận toàn bộ hóa đơn.

Cần làm rõ ai thực sự chịu chi phí, quyền yêu cầu của chủ kho và bên thuê, căn cứ hoàn trả hoặc ủy quyền thanh toán, công nợ và tài khoản nhận hợp lệ. Không thanh toán theo một tin nhắn chưa xác minh. Email nhận hồ sơ và yêu cầu báo giá không tương đương chỉ dẫn thuê công việc hoặc phê duyệt số tiền. Chưa đủ dữ kiện để kết luận số phải trả hay trả toàn bộ cho ai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khoản ghi “cứu chữa” chưa đủ để xác định quyền lợi?
2. Có thể kết luận chi phí không cần thiết chỉ vì biện pháp không thành công không?
3. Cần phân biệt những mốc thời gian nào trước khi dùng hợp đồng tái tục?
4. Hạn mức con nằm trong trần chung có được cộng thành hai nguồn tiền độc lập không?
5. Tăng nghĩa vụ 40 có nhất thiết chỉ còn phải trả 40 không?
6. Khi thanh toán từ một cam kết đã được duyệt, mức sử dụng hạn mức thay đổi thế nào trong mô hình sổ của bài?
7. Vì sao chi phí giám định và chi phí người được bảo hiểm tự thuê cần được nhận diện riêng?
8. Hai bộ hồ sơ cùng ghi một nhà cung cấp có đủ để kết luận trùng không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chưa rõ công việc, mục đích, quan hệ với sự kiện và căn cứ áp dụng. Nhãn hóa đơn không thay thế đánh giá phạm vi và bằng chứng.
2. Không. Cần xem hoàn cảnh lúc quyết định, phương án hợp lý, mục tiêu và điều kiện liên quan; kết quả là một phần dữ kiện, không phải quy tắc từ chối tự động.
3. Sự kiện, thời gian công việc, hiệu lực phiên bản hoặc sửa đổi, ngày chứng từ, ngày tiếp nhận và quyết định. Mỗi mốc phục vụ câu hỏi khác nhau.
4. Không. Phải mô hình quan hệ bao gồm và mức sử dụng ở cả hai tầng; chỉ cấu trúc đã xác nhận mới quyết định giới hạn có độc lập hay không.
5. Không. Có thể còn nghĩa vụ cũ chưa thanh toán. Trong ca E1, tăng 40 nhưng đã trả 60 trên nghĩa vụ 140 nên còn 80.
6. Nếu chuyển đúng từ cam kết chưa chi sang đã chi, tổng mức sử dụng không tăng. Hai phần phải không giao nhau, không giữ nguyên cam kết rồi cộng thêm tiền trả.
7. Cần xác định bên yêu cầu, bên thuê, bên có nghĩa vụ chịu chi phí và căn cứ ghi sổ; không tự đưa mọi chi phí chuyên gia vào quỹ dọn dẹp hoặc hoàn một khoản hai lần.
8. Không. Phải đối chiếu sự kiện, công việc, thời gian, khối lượng và chứng từ gốc; cùng nhà cung cấp có thể phục vụ nhiều công việc thật khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định sự kiện, địa điểm và tài sản liên quan từng công việc.
- [ ] Đã ghi riêng thời gian sự kiện, thực hiện, chứng từ và tiếp nhận.
- [ ] Đã chọn đúng phiên bản, sửa đổi và kỳ giới hạn áp dụng.
- [ ] Đã nêu rõ căn cứ cho công việc hoàn tất sau kỳ bảo hiểm.
- [ ] Đã tách bên mua, người được bảo hiểm và chủ thể nhận tiền.
- [ ] Đã xác minh thẩm quyền của chỉ dẫn và ủy quyền liên quan.
- [ ] Đã phân biệt hướng dẫn gửi hồ sơ, hướng dẫn công việc và chấp thuận thanh toán.
- [ ] Đã tách ứng phó, hạn chế, dọn dẹp, sửa chữa, giám định và nâng cấp.
- [ ] Đã làm rõ mục tiêu của biện pháp ở thời điểm ra quyết định.
- [ ] Đã có căn cứ đánh giá cần thiết, hợp lý mà không thay chuyên gia kỹ thuật.
- [ ] Đã tách công việc hỗn hợp bằng phương pháp phân bổ có thể kiểm tra.
- [ ] Đã xác định cơ sở tiền, thuế, cọc, giảm giá và hoàn trả liên quan.
- [ ] Đã đối chiếu khối lượng, đơn giá và công nợ, không chỉ tổng hóa đơn.
- [ ] Đã kiểm tra một công việc có nằm trong dự toán sửa chữa khác không.
- [ ] Đã nối bản sao, chứng từ thay thế và phiên bản điều chỉnh, không nhân đôi chi phí.
- [ ] Đã ghi đúng câu hỏi còn thiếu cho phần chờ chứng cứ.
- [ ] Đã xem xét phần đủ căn cứ có thể xử lý tách hay không.
- [ ] Đã định nghĩa quan hệ giới hạn con, sự kiện, kỳ và quỹ dùng chung.
- [ ] Đã xác nhận thứ tự khấu trừ, tỷ lệ và các giới hạn, không tự dùng công thức chung.
- [ ] Đã tính nghĩa vụ lũy kế khi nhận bổ sung và giữ khấu trừ đúng cấp.
- [ ] Đã tách nghĩa vụ, đã chi và cam kết còn chưa chi thành các số không trùng.
- [ ] Đã kiểm tra khả dụng chung khi có nhiều hồ sơ hoặc địa điểm.
- [ ] Đã xác định căn cứ phân bổ và thẩm quyền khi yêu cầu vượt phần còn lại.
- [ ] Đã tính lại tác động thực của điều chỉnh giảm trước khi giải phóng giới hạn.
- [ ] Đã đối soát người nhận, khoản trả trực tiếp, khoản hoàn trả và công nợ còn lại.
- [ ] Đã lưu dữ kiện, lý do, người duyệt, quy tắc và lịch sử quyết định để xem xét lại.

## Tổng kết

Một hóa đơn sau sự cố có thể chứa nhiều bản chất chi phí, nhiều căn cứ trách nhiệm và nhiều người liên quan. Phân tích tốt bắt đầu từ công việc, mục tiêu và chứng cứ, sau đó mới đến trần, khấu trừ và số tiền còn phải trả.

Điểm khó không nằm ở phép cộng cuối cùng mà ở việc giữ đúng sự kiện, phiên bản, phạm vi công việc và mức sử dụng qua nhiều lần bổ sung. Nếu người đọc giải thích được vì sao E1 tăng nghĩa vụ 40 nhưng còn trả 80, vì sao giảm D 10 chưa làm giảm nghĩa vụ, và vì sao hai hồ sơ không thể cùng dùng trọn một số dư 10, họ đã nắm được phần cốt lõi của bài.

## Tài liệu tham khảo

1. [Chính phủ: Bản hợp nhất 31/VBHN-VPQH, Luật Kinh doanh bảo hiểm, Điều 51 và 53, trang 26](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=26). Tra ranh giới giữa tiền bồi thường, chi phí hạn chế thiệt hại và giám định; áp dụng cùng căn cứ hiệu lực tương ứng.
2. [Bảo Việt: Quy tắc mọi rủi ro tài sản 4257/QĐ-BHBV, Điều kiện chung 9, trang 7–8](https://baovietonline.com.vn/uploads/attachment/quy-tac-bao-hiem-bao-hiem-moi-rui-ro-tai-san-vi.pdf#page=7). Ví dụ cấu trúc nghĩa vụ và bằng chứng của một bộ quy tắc; không thay cho bảng kê và sửa đổi của hợp đồng cụ thể.
3. [MSIG Việt Nam: Mẫu mọi rủi ro xây dựng, Phần I và Bản ghi nhớ 2, trang 4–5](https://www.msig.com.vn/sites/default/files/downloads/CAR%20wording%20-%20MR%20%28VN%29.pdf#page=4). Ví dụ việc ghi riêng chi phí dọn dẹp và phân biệt sửa tạm với sửa cuối cùng; không chuyển điều kiện của mẫu này sang ca COST-HỌC.
