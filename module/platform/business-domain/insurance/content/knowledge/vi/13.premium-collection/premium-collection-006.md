# Thu phí đầu tiên cho hồ sơ chưa được phát hành

> Thu phí đầu tiên là tiếp nhận và quản lý một khoản tiền gắn với yêu cầu bảo hiểm đang được xem xét, không phải thao tác tự động chấp thuận bảo hiểm. Người phân tích nghiệp vụ phải giữ được đường đi của tiền, phiên bản yêu cầu và căn cứ bảo vệ trong thời gian chờ, kể cả khi hồ sơ bị thay đổi, từ chối hoặc rút lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người thực tế thanh toán trong một hồ sơ chưa phát hành.
- Xác định đúng đối tượng thu phí bằng mã hồ sơ yêu cầu bảo hiểm, thay vì bắt buộc phải có số hợp đồng chính thức.
- Tách trạng thái thanh toán, nhận tiền, đối soát, phân bổ tiền và quyết định phát hành; giải thích được vì sao các trạng thái này không thay thế nhau.
- Mô hình hóa điều kiện kiểm tra phí đầu tiên khi báo phí thay đổi, khách hàng đóng nhiều lần, đóng thừa hoặc giao dịch bị đảo.
- Xác định căn cứ xem xét bảo hiểm tạm thời, không suy diễn mọi quyền lợi của hợp đồng dự kiến đều được bảo vệ.
- Đặc tả xử lý hồ sơ rút lại, từ chối, bổ sung chứng từ và giao dịch trùng mà không sử dụng một khoản tiền hai lần.
- Bàn giao được bảng quy tắc, dữ liệu chứng minh, ngoại lệ và tiêu chí nghiệm thu cho bộ phận thu phí, thẩm định, phát hành và giải quyết quyền lợi.

## 1. Bài toán nghiệp vụ và ranh giới của bài học

### 1.1. Vì sao có tiền trước khi có hợp đồng phát hành?

Trong nhiều luồng tiếp nhận yêu cầu bảo hiểm, khách hàng gửi hồ sơ và nộp khoản phí đầu tiên trong khi doanh nghiệp vẫn đang kiểm tra hồ sơ, đánh giá rủi ro hoặc chờ khách hàng xác nhận điều kiện chấp thuận. Hệ thống thu phí vì vậy phải xử lý một đối tượng chưa có đầy đủ thuộc tính của hợp đồng đã phát hành.

Ví dụ, mã hồ sơ yêu cầu bảo hiểm HS-006 đã được tạo, nhưng số hợp đồng chưa có. Nếu màn hình đóng phí chỉ chấp nhận số hợp đồng, nhân viên có thể tìm cách dùng một số tạm không được kiểm soát. Ngược lại, nếu hệ thống coi việc có mã hồ sơ và có tiền là đủ để phát hành, nó có thể vượt qua điều kiện thẩm định hoặc chấp thuận của bên mua.

Bài toán đúng gồm bốn câu hỏi độc lập:

1. Doanh nghiệp đang tiếp nhận tiền cho hồ sơ nào, người nào và phiên bản đề nghị nào?
2. Khoản tiền nào đã được xác minh và còn có thể sử dụng cho phí đầu tiên?
3. Hồ sơ đã đáp ứng những điều kiện nào để chuyển sang bước phát hành?
4. Nếu có sự kiện trong thời gian chờ, căn cứ nào được dùng để xem xét quyền lợi?

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm tại điểm giao giữa thu phí đầu tiên, thẩm định và phát hành. Các khái niệm BA cơ bản như cách phỏng vấn, vẽ lưu đồ hay viết yêu cầu không được giảng lại. Mọi mô hình trạng thái và mã dữ liệu dưới đây là đề xuất thiết kế phục vụ phân tích, không phải một chuẩn dữ liệu bắt buộc cho mọi doanh nghiệp.

### 1.2. Căn cứ pháp lý khác quy tắc sản phẩm như thế nào?

Điều 36 Luật Kinh doanh bảo hiểm yêu cầu doanh nghiệp cấp bảo hiểm tạm thời trong nhân thọ từ mốc thực nhận đủ cả hai: yêu cầu bảo hiểm và khoản phí tạm tính của bên mua. Thời hạn, số tiền và điều kiện tạm thời là nội dung thỏa thuận; giai đoạn này chấm dứt khi doanh nghiệp chấp nhận hoặc từ chối bảo hiểm, hoặc theo trường hợp khác đã thỏa thuận. Điều 37 khoản 2 điều chỉnh gia hạn cho kỳ phí tiếp theo sau khi đã đóng một hoặc một số kỳ, không mặc định áp dụng cho thiếu phí đầu tiên. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH, Điều 36–37](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf)

Hệ quả phân tích là phải xác định đúng loại sản phẩm, giao dịch và phiên bản điều kiện áp dụng trước khi xây quy tắc. Không lấy quy định riêng của bảo hiểm nhân thọ để gán cho mọi sản phẩm sức khỏe hoặc phi nhân thọ; cũng không dùng thời gian gia hạn của hợp đồng đang duy trì để hợp thức hóa hồ sơ ban đầu chưa đủ điều kiện.

### 1.3. Ba loại phát biểu phải được gắn nhãn

| Loại phát biểu | Ví dụ | Cách dùng trong đặc tả |
|---|---|---|
| Căn cứ pháp lý đã kiểm chứng | Quy định về bảo hiểm tạm thời trong nhân thọ | Ghi văn bản, điều khoản, phạm vi và ngày kiểm tra |
| Điều kiện của một sản phẩm/kênh cụ thể | Điều kiện bắt đầu, chấm dứt bảo vệ tạm thời của một phiên bản sản phẩm | Chỉ áp dụng khi hồ sơ thực sự thuộc phiên bản đó |
| Quy tắc thiết kế hoặc dữ liệu học tập | Hồ sơ giả định cần đủ 12 triệu đồng trước khi đủ điều kiện tiền | Gắn nhãn giả định, có người sở hữu quy tắc và không trình bày như luật |

Tất cả tên người, mã hồ sơ, số tiền, thời điểm và điều kiện định lượng trong các tình huống học tập của bài đều là dữ liệu tổng hợp. Chúng không mô tả khách hàng thật hoặc cam kết của một doanh nghiệp bảo hiểm đang hoạt động.

## 2. Xác định các bên và đối tượng thu phí trước phát hành

### 2.1. Bốn vai trò không được gộp thành “khách hàng”

| Vai trò | Nội dung cần xác định | Không được tự suy ra |
|---|---|---|
| Bên mua bảo hiểm | Người đứng tên yêu cầu giao kết, xác nhận đề nghị và chịu nghĩa vụ theo thỏa thuận | Là người đứng tên tài khoản chuyển tiền |
| Người được bảo hiểm | Người có tính mạng, sức khỏe hoặc đối tượng liên quan được đề nghị bảo hiểm | Có quyền sửa mọi nội dung của bên mua |
| Người thụ hưởng | Người được chỉ định hoặc được xác định theo căn cứ áp dụng để nhận quyền lợi | Là người nhận hoàn phí đầu tiên |
| Người thanh toán | Người thực hiện nộp tiền bằng kênh được phép | Tự động trở thành bên mua hoặc người thụ hưởng |

Trong thiết kế, một người có thể mang nhiều vai trò, nhưng mỗi quan hệ phải được ghi nhận riêng. Không tạo bốn bản sao hồ sơ cá nhân nếu đã có định danh được xác minh; cũng không gộp các vai trò chỉ vì tên giống nhau.

Ví dụ tổng hợp: Lan là bên mua, Minh là người được bảo hiểm, An là người thụ hưởng dự kiến, còn Nam dùng tài khoản của mình để thanh toán theo cơ chế được doanh nghiệp chấp nhận. Thông báo báo phí mới cần được xác nhận bởi đúng chủ thể có thẩm quyền đối với yêu cầu bảo hiểm. Việc Nam đã chuyển tiền không thay thế xác nhận đó.

Điều khoản thanh toán trực tuyến AIA có phân biệt người sử dụng dịch vụ với bên mua, và đặt điều kiện đối với trường hợp người thanh toán không phải bên mua. Đây là ví dụ về quy tắc của một kênh cụ thể, không phải quyền thanh toán hộ vô điều kiện ở mọi doanh nghiệp. [AIA Việt Nam, Điều khoản thanh toán trực tuyến, Mục I.2 và II.4–6](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html)

### 2.2. Mã hồ sơ không phải số hợp đồng

Đối tượng thu ban đầu nên liên kết với mã hồ sơ yêu cầu bảo hiểm đã được kiểm tra tồn tại. Khi phát hành, cần lưu quan hệ từ mã hồ sơ sang hợp đồng chính thức, không thay thế dấu vết cũ bằng số hợp đồng mới rồi làm mất lịch sử.

Bộ khóa nghiệp vụ tối thiểu nên phân biệt:

- Mã hồ sơ yêu cầu bảo hiểm: xác định hồ sơ đang được xử lý.
- Mã phiên bản đề nghị: xác định gói quyền lợi, định kỳ đóng phí và phí đang được xem xét.
- Mã chỉ dẫn thanh toán: hướng dẫn tiền đang được thu cho mục đích nào.
- Mã giao dịch bên cung cấp dịch vụ: dùng nhận diện giao dịch nguồn.
- Mã khoản tiền đã nhận: dùng trong sổ tiền của doanh nghiệp.
- Mã phân bổ: chỉ ra một phần tiền đã được gắn vào nghĩa vụ hoặc mục đích nào.
- Số hợp đồng: chỉ có khi đã tạo theo quy trình được phê duyệt.
- Mã người được bảo hiểm và nhóm hạn mức: phục vụ kiểm tra liên hồ sơ khi sản phẩm có yêu cầu.

Một khoản chuyển tiền có thể được tiếp nhận dù nội dung chuyển khoản chưa đủ để nhận diện hồ sơ. Khi đó trạng thái phù hợp là tiền chưa xác định được đích, không phải tự tạo hồ sơ yêu cầu bảo hiểm hay dùng tên người nộp để chọn đại hồ sơ gần nhất.

## 3. Tách ba loại thời điểm và nguồn bằng chứng

### 3.1. Thời điểm kinh tế, thời điểm ghi nhận và thời điểm xử lý

Một giao dịch có thể có nhiều mốc thời gian:

| Mốc | Ý nghĩa phân tích | Nguồn minh chứng đề xuất |
|---|---|---|
| Khởi tạo thanh toán | Khách hàng bắt đầu thao tác | Nhật ký kênh và chỉ dẫn thanh toán |
| Tài khoản người nộp bị ghi nợ | Ngân hàng đã thực hiện một bước ở phía người trả | Thông tin ngân hàng hoặc chứng từ cần xác minh |
| Doanh nghiệp nhận tiền theo quy tắc kênh | Mốc nghiệp vụ được quy tắc nhận tiền chấp nhận | Bằng chứng từ ngân hàng/đối tác và quy tắc có phiên bản |
| Hệ thống tiếp nhận thông báo | Thông tin được nhận về doanh nghiệp | Nhật ký tích hợp |
| Đối soát hoàn tất | Giao dịch được kiểm tra khớp theo phạm vi đối soát | Kết quả đối soát |
| Tiền được phân bổ | Số tiền được dành cho mục đích cụ thể | Bản ghi phân bổ |
| Thẩm định chấp thuận | Quyết định chuyên môn về yêu cầu | Quyết định thẩm định có thẩm quyền |
| Phát hành và hiệu lực | Các mốc được xác định theo quy trình và căn cứ sản phẩm | Chứng từ phát hành, điều kiện và dữ liệu hiệu lực |

Không đặt một trường chung “ngày đóng phí” rồi dùng cho cả tám mục đích. Trường tổng hợp để hiển thị vẫn có thể cần, nhưng phải chỉ rõ nó đại diện cho mốc nào và dẫn về dữ liệu gốc.

### 3.2. Thông báo đến chậm không cho phép sửa lịch sử tùy ý

Giả sử nguồn ngân hàng được chấp nhận chứng minh doanh nghiệp nhận tiền lúc 09:00, nhưng thông báo vào hệ thống lúc 09:20. Theo quy tắc của kênh đang áp dụng, mốc nghiệp vụ có thể là 09:00; hệ thống phải giữ cả 09:00 và 09:20.

Ngược lại, ảnh chụp màn hình của người nộp hiển thị lúc 09:00 không tự động chứng minh doanh nghiệp đã nhận tiền đúng lúc đó. Nhân viên phải kiểm tra loại chứng cứ và quy tắc nguồn. Trạng thái “chờ xác minh thời điểm nhận” là một kết quả nghiệp vụ hợp lệ.

Mốc nhận tiền có thể ảnh hưởng đánh giá bảo hiểm tạm thời, nên thao tác hiệu chỉnh cần lưu người quyết định, lý do, bằng chứng trước/sau và các quyết định đã bị ảnh hưởng. Không để một nhân viên chỉnh ngày tiền về nhằm làm hồ sơ trông đủ điều kiện mà không có căn cứ.

### 3.3. Thời điểm xảy ra sự kiện và phiên bản được áp dụng

Đối với hồ sơ có thông báo sự kiện trong giai đoạn chờ, cần dựng lại dòng thời gian: lúc hoàn tất yêu cầu, lúc đáp ứng điều kiện tiền, lúc chấp thuận/từ chối, lúc rút hồ sơ và lúc xảy ra sự kiện. Ngày khách hàng gửi thông báo hoặc bổ sung giấy tờ không thay thế ngày xảy ra sự kiện.

Nếu sự kiện thuộc thời gian bảo hiểm tạm thời, phải xem xét căn cứ tạm thời có hiệu lực tại thời điểm đó. Nếu thuộc hợp đồng đã hiệu lực, dùng phiên bản hợp đồng và sửa đổi có hiệu lực tại ngày sự kiện. Không lấy bản hiện đang hiển thị trên cổng bán hàng để thay cho hồ sơ lịch sử.

## 4. Đặc tả yêu cầu thu phí đầu tiên

### 4.1. Một yêu cầu thu phải trả lời được điều gì?

Trước khi tạo hướng dẫn thanh toán, cần xác định các dữ liệu sau:

| Nhóm dữ liệu | Nội dung nghiệp vụ |
|---|---|
| Hồ sơ đích | Mã hồ sơ, trạng thái tiếp nhận, bên mua, người được bảo hiểm |
| Đề nghị hiện hành | Mã phiên bản, sản phẩm chính, sản phẩm bổ sung, định kỳ đóng, đồng tiền |
| Số tiền đề nghị thu | Phí tạm tính, phần đã có hợp lệ, phần còn cần nộp, cách xử lý đóng thừa |
| Hiệu lực yêu cầu thu | Điều kiện còn được sử dụng; cách vô hiệu hóa khi rút hoặc có báo phí thay thế |
| Kênh nhận | Tài khoản/kênh được phép, định danh tham chiếu, quy tắc nhận tiền và chứng từ |
| Thanh toán hộ | Điều kiện chấp nhận, quan hệ và chứng cứ cần có nếu áp dụng |
| Truyền thông | Thông báo đã nhận tiền khác với thông báo chấp thuận bảo hiểm |
| Chủ thể xử lý | Ai kiểm tra khoản chưa rõ, ai quyết định phân bổ, ai duyệt hoàn |

Không phải hồ sơ nào cũng được yêu cầu nộp tiền ngay tại cùng một bước. BA phải hỏi quy trình sản phẩm đang thu trước thẩm định, sau đề nghị chấp thuận có điều kiện, hay theo một cơ chế khác. Điều kiện đó cần hiển thị được cho vận hành, không chỉ nằm trong mã chương trình.

### 4.2. Phân biệt phí tạm tính với phí cuối cùng

Phí tạm tính là số tiền dùng theo cơ chế nộp hồ sơ tại thời điểm đang xem xét. Phí cuối cùng phục vụ phát hành có thể thay đổi do kết quả thẩm định, quyền lợi được chấp thuận, định kỳ đóng hoặc lựa chọn mới của bên mua. Hai giá trị có thể bằng nhau, nhưng không vì thế được coi là một trường dữ liệu duy nhất.

Ví dụ tổng hợp: đề nghị v1 có phí 12 triệu đồng; sau thẩm định, đề nghị v2 cần 13,2 triệu đồng. Có 12 triệu đã nhận không có nghĩa giao dịch trước đây bị sai. Nó có nghĩa phải đánh giá lại phần còn thiếu theo v2, đồng thời giữ nguyên căn cứ đã dùng cho v1.

Phí của sản phẩm bổ sung phải có khả năng truy vết riêng. Nếu một quyền lợi không được chấp thuận, không tự biến phí dự kiến của quyền lợi đó thành tiền đóng thêm cho sản phẩm chính. Cần căn cứ và lựa chọn hợp lệ cho đích sử dụng mới.

### 4.3. Hướng dẫn thanh toán không phải giấy bảo đảm quyền lợi

Nội dung gửi khách hàng nên thể hiện rõ mã hồ sơ, số tiền, đồng tiền, kênh hợp lệ, tham chiếu và trạng thái đang xem xét. Nếu hiển thị thông tin bảo vệ tạm thời, phải dẫn tới đúng điều kiện áp dụng và không diễn đạt như bảo vệ đầy đủ của hợp đồng chính.

Ví dụ thông điệp thiết kế: “Khoản tiền được tiếp nhận cho hồ sơ HS-006. Hồ sơ đang chờ kết quả xem xét. Thông tin về bảo hiểm tạm thời, nếu áp dụng, được xác định theo điều kiện đã cung cấp cho hồ sơ.” Đây là mẫu minh họa cần được bộ phận có thẩm quyền duyệt, không phải thông báo pháp lý dùng ngay cho mọi sản phẩm.

## 5. Tiếp nhận, đối soát và phân bổ tiền

### 5.1. Tiếp nhận tiền khác phân bổ phí

Tiền có thể đã vào tài khoản doanh nghiệp nhưng chưa đủ thông tin để gắn vào hồ sơ. Ngược lại, một chỉ dẫn phân bổ có thể đã được lập nhưng chưa được thực hiện vì giao dịch nguồn còn chờ xác minh. Cần tách hai sự thật này.

Một mô hình đơn giản có ba lớp:

1. Giao dịch nguồn: thông tin ngân hàng hoặc đối tác cung cấp.
2. Khoản tiền được ghi nhận: số tiền doanh nghiệp chấp nhận quản lý sau các kiểm tra tương ứng.
3. Sử dụng tiền: phân bổ, giữ cho một yêu cầu, hoàn hoặc đảo theo sự kiện được phê duyệt.

Không cần bắt buộc mọi doanh nghiệp có ba bảng cơ sở dữ liệu tương ứng. Điều quan trọng là người xử lý trả lời được mỗi đồng đang thuộc lớp nào, được phép làm gì và còn vướng điều kiện nào.

### 5.2. Bảo toàn số tiền khả dụng

Trong mô hình học tập này, tại một thời điểm chốt:

```text
Tiền nhận hợp lệ ròng
= Tiền đã phân bổ còn hiệu lực
+ Tiền đã hoàn thành công
+ Tiền đang giữ cho yêu cầu hoàn
+ Tiền chưa phân bổ và chưa bị giữ.
```

“Ròng” ở đây đã loại phần bị đảo hợp lệ; một khoản bị đảo không tiếp tục nằm trong các vế còn lại. Cách trình bày báo cáo thực tế có thể khác, nhưng không được đếm một số tiền ở hai trạng thái sử dụng cuối cùng.

Ví dụ: nhận hợp lệ 13,5 triệu đồng, phân bổ 13,2 triệu và giữ 0,3 triệu chờ hoàn. Tiền chưa phân bổ có thể dùng tiếp là 0, không phải 0,3 triệu. Khi hoàn thành công, chuyển 0,3 triệu từ phần đang giữ sang phần đã hoàn; tổng tiền nhận không tăng hoặc giảm chỉ vì đổi trạng thái yêu cầu hoàn.

Trong trường hợp hoàn thất bại, không tự động giải phóng tiền để một tiến trình khác phân bổ. Phải biết thất bại chắc chắn hay kết quả chưa rõ, nguyên nhân là gì và ai có quyền quyết định mở lại số dư.

### 5.3. Đóng nhiều lần, sai số tiền và giao dịch chưa rõ

| Tình huống | Hướng phân tích đúng |
|---|---|
| Một hồ sơ được đóng nhiều lần | Cộng các khoản đủ điều kiện còn khả dụng, giữ chi tiết từng nguồn |
| Một chuyển khoản dự kiến dùng cho nhiều hồ sơ | Cần chỉ dẫn chia tiền và tổng phân bổ không vượt phần khả dụng |
| Thiếu phí | Thông báo phần thiếu theo phiên bản hiện hành; không tự coi hồ sơ được bảo vệ đầy đủ |
| Thừa phí | Giữ riêng phần thừa, xác định đích theo căn cứ; không tự đầu tư hay chuyển cho hồ sơ khác |
| Sai tham chiếu | Đưa hàng đợi xác minh với bằng chứng và người xử lý |
| Khác đồng tiền | Không cộng trực tiếp; cần cơ chế chuyển đổi và chấp thuận nếu được sản phẩm/kênh cho phép |
| Giao dịch báo thành công rồi bị đảo | Giữ lịch sử, đánh giá lại tính đủ tiền và quyết định phụ thuộc |
| Có tiền nhưng hồ sơ đã đóng | Chặn phân bổ tự động, phân loại khoản đến muộn và xem xét hoàn |

Số tiền bị giữ vì nghi ngờ hoặc cần kiểm tra không mặc nhiên được tính là phí hợp lệ để phát hành. Quy tắc giữ tiền và quy tắc đánh giá bảo hiểm tạm thời phải được chủ sở hữu nghiệp vụ xác nhận riêng; không để một cờ chung vô tình quyết định cả hai.

## 6. Mô hình trạng thái và luồng quyết định

### 6.1. Dùng các trục trạng thái độc lập

| Trục | Ví dụ trạng thái thiết kế |
|---|---|
| Hồ sơ | Đã tiếp nhận, chờ bổ sung, đang thẩm định, chờ bên mua xác nhận, chấp thuận, từ chối, rút lại, đã phát hành |
| Khoản tiền | Chờ xác minh, nhận hợp lệ, chưa xác định đích, bị giữ, bị đảo |
| Phân bổ tiền | Chưa phân bổ, phân bổ một phần, đủ theo phiên bản, đã đảo phân bổ |
| Yêu cầu hoàn | Chưa lập, chờ kiểm tra, đã duyệt, đang thực hiện, thành công, thất bại, chưa rõ kết quả |
| Bảo vệ | Chưa xác định, không có căn cứ hiện tại, tạm thời theo điều kiện, theo hợp đồng có hiệu lực |

Không dùng “đã đóng phí” làm trạng thái cuối cùng của hồ sơ. Hồ sơ có thể đủ tiền nhưng đang chờ xác nhận đề nghị mới; cũng có thể đang xem xét bảo hiểm tạm thời trong khi chưa phát hành.

Trạng thái bảo vệ nên có căn cứ, khoảng thời gian và phiên bản điều kiện đi kèm. Một nhãn “đang bảo vệ” không đủ để trả lời quyền lợi nào, đối với ai và tới thời điểm nào.

### 6.2. Luồng tổng quát cho hồ sơ chưa phát hành

Sơ đồ có 13 nút, mô tả phân luồng nghiệp vụ chứ không quyết định tự động quyền lợi bảo hiểm.

```mermaid
flowchart TD
    A["Hồ sơ và đề nghị có định danh"] --> B["Kiểm tra điều kiện tạo yêu cầu thu"]
    B --> C["Cung cấp chỉ dẫn thanh toán"]
    C --> D["Tiếp nhận thông tin giao dịch"]
    D --> E{"Có bằng chứng nhận tiền hợp lệ?"}
    E -- "Chưa" --> F["Chờ xác minh và thông báo đúng trạng thái"]
    F --> E
    E -- "Có" --> G["Đối soát, nhận diện nguồn và hồ sơ"]
    G --> H{"Đích tiền và quyền sử dụng đã rõ?"}
    H -- "Chưa" --> F
    H -- "Có" --> I["Phân bổ theo phiên bản còn hiệu lực"]
    I --> J{"Kết quả xem xét hồ sơ"}
    J -- "Thiếu điều kiện hoặc đổi đề nghị" --> K["Bổ sung, thu thêm hoặc xác nhận lại"]
    K --> B
    J -- "Đủ điều kiện phát hành" --> L["Kiểm tra lần cuối và bàn giao phát hành"]
    J -- "Từ chối hoặc rút lại" --> M["Khóa phân bổ mới và xử lý hoàn có căn cứ"]
```

Đánh giá bảo hiểm tạm thời là một luồng liên quan cần đọc dòng thời gian và điều kiện riêng. Nó không được rút gọn thành nhánh “đã đối soát thì có bảo vệ” trong sơ đồ thanh toán.

### 6.3. Điểm chốt trước khi phát hành

Ngay trước thao tác phát hành, cần kiểm tra lại trạng thái hiện tại của hồ sơ, phiên bản đã được chấp thuận, tiền khả dụng, cờ giữ có liên quan và các yêu cầu rút hoặc thay đổi vừa đến. Một kết quả kiểm tra thành công cách đó nhiều giờ không bảo đảm vẫn còn đúng.

Nếu hai tiến trình cùng thao tác, thiết kế phải có cơ chế bảo đảm một bên không phát hành trên dữ liệu đã bị bên kia thay đổi. BA không cần chọn công nghệ khóa cụ thể, nhưng phải đặc tả kết quả bắt buộc: không phát hành theo đề nghị cũ, không sử dụng lại tiền đã được giữ hoàn và có thông tin để xử lý khi thao tác xung đột.

## 7. Bảo hiểm tạm thời: không “không có số hợp đồng là không có quyền lợi”

### 7.1. Hai suy diễn đối lập đều nguy hiểm

Suy diễn thứ nhất: đã nộp phí đầu tiên thì mọi quyền lợi dự kiến đều được bảo hiểm. Suy diễn thứ hai: chưa phát hành hợp đồng thì chắc chắn không có trách nhiệm bảo hiểm nào. Cả hai đều bỏ qua căn cứ và điều kiện thực tế.

Cần tạo một hồ sơ chứng minh tối thiểu cho đánh giá tạm thời:

- Sản phẩm, phiên bản điều kiện và bằng chứng đã cung cấp cho bên mua.
- Người được bảo hiểm và phạm vi tập hợp hồ sơ phải kiểm tra chung.
- Mốc nhận yêu cầu, mức độ hoàn tất và điều kiện cần thiết của yêu cầu.
- Khoản phí tạm tính được yêu cầu, phần đủ điều kiện và thời điểm tương ứng.
- Các sự kiện có thể chấm dứt giai đoạn tạm thời.
- Loại sự kiện được xem xét, loại trừ và giới hạn riêng.
- Cách xử lý phí đã nộp khi có quyết định quyền lợi.
- Nguồn dữ liệu chưa rõ và người có thẩm quyền kết luận.

### 7.2. Đọc một điều khoản thật nhưng không biến thành quy tắc chung

Điều 33 tài liệu mẫu AIA Trọn Vẹn Cân Bằng V072024 mô tả một quyền lợi tạm thời cho trường hợp tử vong do tai nạn, có điều kiện về hồ sơ, phí và điểm kết thúc. Điều khoản còn xem xét nhiều hồ sơ của cùng người được bảo hiểm và quy định cách xử lý phí khi chấp thuận chi trả. Ví dụ này cho thấy giới hạn tạm thời cần được đọc riêng, không lấy toàn bộ quyền lợi hợp đồng dự kiến để áp vào giai đoạn chờ. [AIA, Quy tắc và điều khoản Trọn Vẹn Cân Bằng V072024, Điều 33](https://www.aia.com.vn/content/dam/vn-wise/san-pham/bao-ve-cuoc-song-va-tiet-kiem/tron-ven-can-bang/pdf/UL4-Quy-tac-va-Dieu-khoan-mau-01072024.pdf.coredownload.inline.pdf)

Đây là tài liệu mẫu có phiên bản cụ thể, không chứng minh sản phẩm còn được phân phối hay mọi hồ sơ hiện tại áp dụng chính điều khoản này. Khi triển khai, phải lấy đúng bộ điều khoản và thỏa thuận thực sự gắn với hồ sơ.

### 7.3. Tiền đủ và hồ sơ đủ là hai điều kiện cần được xác minh

Điều kiện nhận yêu cầu và điều kiện nhận phí phải có bằng chứng riêng ở phía doanh nghiệp. Khách hàng đã ký xong hồ sơ nhưng chưa gửi hoặc doanh nghiệp chưa nhận được thì chưa thể dùng mốc hoàn tất đó thay cho mốc nhận yêu cầu. Tương tự, tài khoản người nộp bị ghi nợ chưa tự chứng minh doanh nghiệp thực nhận khoản phí tạm tính.

Trong một quy tắc học tập yêu cầu đồng thời hồ sơ hoàn tất đã được doanh nghiệp nhận và đủ phí tạm tính hợp lệ, mốc đạt cả hai không sớm hơn mốc điều kiện đến sau. Không dùng phép so mốc này để tự quyết phạm vi quyền lợi hoặc bỏ qua các điều kiện tạm thời đã thỏa thuận.

Ví dụ tổng hợp: hồ sơ hoàn tất và được doanh nghiệp nhận lúc 08:00 ngày 04/06, khoản tiền đủ điều kiện cuối cùng được nhận lúc 09:00 ngày 05/06. Theo quy tắc học tập nói trên, không được ghi giai đoạn tạm thời bắt đầu từ 04/06 chỉ vì hồ sơ đã hoàn tất. Nếu thời điểm nhận tiền đang tranh chấp, kết quả là cần xác minh, không phải chọn thời điểm thuận tiện cho quy trình.

### 7.4. Cùng người được bảo hiểm, nhiều hồ sơ và một giới hạn

Một người được bảo hiểm có thể xuất hiện trong nhiều hồ sơ, nhiều kênh hoặc nhiều yêu cầu quyền lợi. Nếu điều kiện sản phẩm có giới hạn chung, cần xác định đúng phạm vi tập hợp: theo người, sản phẩm, loại quyền lợi, sự kiện, doanh nghiệp hay thời kỳ nào.

Không được vừa tính mỗi hồ sơ như có toàn bộ hạn mức riêng, vừa cộng các hồ sơ vào báo cáo “tổng kiểm soát”. Giới hạn chung phải được áp dụng trong quyết định phê duyệt và giữ phần đang sử dụng, không chỉ dùng phát hiện sai sau khi đã trả.

Quyền lợi tạm thời và hoàn phí có thể liên quan nhau. Trước khi hoàn phần phí của hồ sơ có thông báo sự kiện, cần kiểm tra căn cứ áp dụng và trạng thái yêu cầu quyền lợi để tránh tạo kết quả xung đột. Việc kiểm tra không phải lý do giữ tiền vô thời hạn; phải có người xử lý và bước giải quyết rõ.

## 8. Báo phí thay đổi và chấp thuận có điều kiện

### 8.1. Một đề nghị mới phải có quan hệ với đề nghị cũ

Khi thẩm định dẫn tới thay đổi phí hoặc quyền lợi, cần giữ tối thiểu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Phiên bản trước | Đã thu theo đề nghị nào? Có phần tiền nào đang phân bổ? |
| Nội dung thay đổi | Phí, quyền lợi, sản phẩm bổ sung hay điều kiện nào khác? |
| Chủ thể xác nhận | Ai phải đồng ý và bằng cách nào? |
| Trạng thái thay thế | Đề nghị cũ còn được dùng cho việc gì, không được dùng cho việc gì? |
| Chênh lệch phí | Cần thu thêm, hoàn bớt hay xin chỉ dẫn sử dụng tiền? |
| Thời điểm áp dụng | Khi nào đề nghị mới được chấp thuận và có tác động gì? |
| Tác động lịch sử | Có thay đổi đánh giá trước đây hay chỉ ảnh hưởng quyết định sắp tới? |

Không xóa đề nghị v1 khi có v2. Nếu quyền lợi hoặc phí tại v1 từng được dùng để đưa ra thông báo, hồ sơ cần giữ được nội dung đã thông báo cùng thời điểm.

### 8.2. Các nhánh thay đổi điển hình

- Tăng phí: thu phần thiếu sau khi có đề nghị và xác nhận phù hợp; không lấy khoản tiền chưa rõ nguồn để bù.
- Giảm phí: tách phần thừa khỏi phí cần cho phát hành; xác định có hoàn hay sử dụng khác theo chỉ dẫn hợp lệ.
- Loại bỏ sản phẩm bổ sung: làm rõ phần tiền tương ứng; không báo vẫn có quyền lợi bổ sung chỉ vì đã từng thu.
- Thay đổi định kỳ: tính lại nghĩa vụ kỳ đầu theo đề nghị mới, không chia số tiền năm bằng phép tính cơ học nếu quy tắc phí khác.
- Bên mua không đồng ý: đi theo luồng xử lý đề nghị không được chấp nhận hoặc rút hồ sơ, không coi là công nợ phí tiếp theo.
- Đề nghị hết hạn hoặc hồ sơ bị đóng: không cho nộp thêm vào chỉ dẫn cũ để tự mở lại hồ sơ.

### 8.3. Không sửa bảo vệ quá khứ chỉ bằng cách sửa báo phí

Một báo phí mới không tự động mở rộng bảo hiểm tạm thời cho sự kiện đã xảy ra. Phải phân biệt đề nghị mua bảo hiểm, thỏa thuận tạm thời, quyết định chấp thuận và hiệu lực hợp đồng.

Nếu hệ thống chỉ giữ “phí hiện hành”, một sự kiện ở giai đoạn v1 có thể bị so nhầm với mức tiền v2. Kết quả có thể là báo thiếu tiền cho một thời điểm mà v2 chưa tồn tại, hoặc ghi nhận bảo vệ rộng hơn căn cứ tại ngày sự kiện. Đặc tả phải yêu cầu truy vấn lịch sử theo thời điểm, không chỉ lấy bản mới nhất.

## 9. Từ chối, rút hồ sơ và hoàn khoản phí đầu tiên

### 9.1. Đóng hồ sơ không đồng nghĩa đã hoàn tiền

Một hồ sơ bị từ chối có thể vẫn còn tiền chưa phân bổ, tiền đã phân bổ cần giải phóng, một giao dịch chưa rõ kết quả hoặc yêu cầu quyền lợi tạm thời đang được xem xét. Cần kết thúc cả việc xem xét hồ sơ lẫn quản lý tiền, nhưng hai phần không nhất thiết hoàn tất cùng lúc.

Tối thiểu cần phân biệt ba quyết định:

1. Quyết định chuyên môn hoặc yêu cầu hợp lệ làm hồ sơ không tiếp tục.
2. Quyết định số tiền được hoàn và căn cứ tính.
3. Kết quả thực hiện hoàn trên kênh thanh toán.

Thông báo “hồ sơ đã rút” không nên được hiểu là khách hàng đã nhận lại tiền. Tương tự, lệnh hoàn đã được duyệt không chứng minh giao dịch hoàn thành công.

### 9.2. Người nhận hoàn không mặc định là người thụ hưởng

Phải xác định căn cứ người nhận, chủ thể được quyền yêu cầu, nguồn tiền và ràng buộc kênh. Không kết luận chỉ bằng cách chọn tên bên mua, người nộp hoặc người thụ hưởng.

Ví dụ, điều khoản thanh toán trực tuyến AIA có quy định riêng cho hoàn giao dịch dùng thẻ thanh toán quốc tế. Điều này minh họa rằng đích hoàn phải xét thêm kênh gốc, chứ không chỉ đọc trường người nhận trên hồ sơ. [AIA Việt Nam, Điều khoản thanh toán trực tuyến, Mục II.12–13](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html)

Không suy rộng ví dụ đó thành mọi khoản tiền ở mọi doanh nghiệp đều phải hoàn cho người thanh toán hoặc cùng một phương tiện. Đặc tả cần dẫn rõ nguồn áp dụng cho từng loại giao dịch.

### 9.3. Kiểm soát trùng và kết quả chưa rõ

Khi khách hàng gửi yêu cầu hoàn lần hai, phải kiểm tra yêu cầu trước đang ở đâu. Nếu lệnh đầu đã gửi nhưng chưa biết thành công, không tạo một lệnh mới độc lập làm tăng số tiền có thể hoàn.

Một yêu cầu bổ sung chứng từ không phải yêu cầu hoàn mới. Nên giữ mã hồ sơ hoàn, phiên bản tài liệu và kết quả xác minh; nếu tạo bản ghi tiếp nhận mới để phục vụ vận hành, vẫn phải liên kết về cùng nghĩa vụ hoàn.

Khoản khấu trừ hoặc chi phí, nếu có, phải có căn cứ áp dụng, số tiền và người phê duyệt. Không đặt quy tắc chung “trừ phí xử lý” cho mọi trường hợp hồ sơ chưa phát hành.

## 10. Giao dịch trùng, phân bổ đồng thời và dữ liệu đến muộn

### 10.1. Bốn loại trùng phải phân biệt

| Loại trùng | Ví dụ tổng hợp | Kết quả mong muốn |
|---|---|---|
| Trùng thông báo kỹ thuật | Đối tác gửi lại cùng mã giao dịch ba lần | Một khoản tiền nguồn, có nhật ký các lần nhận |
| Hai giao dịch tiền thật | Người nộp chuyển hai lần với hai mã khác nhau | Hai khoản tiền; kiểm tra đóng thừa, không xóa một giao dịch |
| Trùng hồ sơ yêu cầu | Hai hồ sơ có cùng người và đề nghị gần giống nhau | Xác minh quan hệ; không tự gộp hoặc tự hủy |
| Trùng yêu cầu sử dụng tiền | Hai nhân viên cùng phân bổ/hoàn một khoản | Chỉ một phần sử dụng được chốt trong phạm vi số dư |

Cùng số tiền và cùng ngày không đủ để kết luận một giao dịch là bản sao. Ngược lại, hai thông báo có mã thông điệp khác nhau vẫn có thể nói về cùng giao dịch nguồn.

### 10.2. Một khoản tiền không được hứa cho hai mục đích

Giả sử tiền chưa phân bổ là 2 triệu đồng. Nhân viên A yêu cầu dùng 1,5 triệu bổ sung phí; nhân viên B yêu cầu giữ 1 triệu để hoàn. Nếu hai màn hình cùng đọc số dư 2 triệu và cùng hoàn tất, tổng cam kết là 2,5 triệu.

Yêu cầu nghiệp vụ phải nói rõ: kiểm tra và chốt quyền sử dụng cần bảo đảm tính nhất quán. Kết quả có thể là yêu cầu tới sau bị từ chối, phải kiểm tra lại số dư hoặc chuyển hàng đợi xử lý. Không chấp nhận số dư âm tạm thời rồi hy vọng đối soát sửa sau.

Cùng nguyên tắc đó áp dụng cho hạn mức chung của nhiều yêu cầu quyền lợi. Tiền đã trả và phần được giữ hợp lệ cho hồ sơ khác đều có thể ảnh hưởng phần còn dùng, tùy đúng điều kiện sản phẩm; không chỉ trừ số đã trả.

### 10.3. Sự kiện đến muộn cần được xử lý theo quan hệ nhân quả

- Hồ sơ đã rút rồi giao dịch mới được báo về: ghi nhận tiền, không khôi phục hồ sơ chỉ vì có tiền.
- Đã đủ tiền rồi phát hiện một khoản bị đảo: đánh giá lại số dư và quyết định liên quan, không xóa lịch sử từng đủ.
- Phát hành đang chờ rồi nhận đề nghị mới: kiểm tra phiên bản trước khi chốt, tránh dùng đề nghị đã bị thay thế.
- Thông báo hoàn báo lỗi nhưng tiền thực tế đã về: cần xác minh kết quả cuối cùng, không hoàn lại lần nữa theo trạng thái lỗi trung gian.
- Bổ sung tài liệu sự kiện sau khi hồ sơ bị đóng: đọc lại mốc sự kiện và căn cứ lịch sử, không từ chối chỉ bằng trạng thái hiện tại.

BA cần mô tả điều kiện tái đánh giá, chủ thể quyết định và thông báo sửa kết quả nếu có. Không để sự kiện đến muộn cập nhật âm thầm mà các bộ phận liên quan vẫn dùng kết luận cũ.

## 11. Dữ liệu và các bất biến phải bàn giao

### 11.1. Bộ dữ liệu tối thiểu có thể giải trình

| Đối tượng | Thuộc tính nghiệp vụ cần cân nhắc |
|---|---|
| Hồ sơ yêu cầu | Mã, các bên, sản phẩm, trạng thái, mốc hoàn tất, mốc rút/từ chối |
| Phiên bản đề nghị | Mã phiên bản, cấu phần phí, quyền lợi, định kỳ, trạng thái xác nhận, phiên bản bị thay thế |
| Căn cứ tạm thời | Điều kiện, phạm vi, mốc bắt đầu/kết thúc, nhóm giới hạn và nguồn chứng minh |
| Tiền nguồn | Mã giao dịch, kênh, đồng tiền, số tiền, người nộp, tham chiếu, thời điểm và bằng chứng |
| Phân bổ | Khoản nguồn, hồ sơ, phiên bản, số tiền, trạng thái, người/tiến trình tạo, lý do đảo |
| Hoàn | Lý do, căn cứ người nhận và kênh, số tiền giữ, phê duyệt, tham chiếu thực hiện, kết quả cuối |
| Phát hành | Quyết định thẩm định, xác nhận bên mua, kiểm tra tiền cuối cùng, mốc phát hành và hiệu lực |
| Sự kiện/quyền lợi | Ngày sự kiện, hồ sơ liên quan, tài liệu bổ sung, kiểm tra trùng, sử dụng giới hạn |

Dữ liệu thanh toán hiển thị cho bộ phận giải quyết quyền lợi chỉ nên gồm phần cần để kiểm chứng nghĩa vụ và thời điểm. Không cần sao chép toàn bộ số tài khoản, số thẻ hoặc tài liệu định danh sang mọi màn hình.

### 11.2. Các bất biến nghiệp vụ

Một đặc tả khả dụng nên chuyển các bất biến sau thành kiểm tra có thể quan sát:

1. Mỗi giao dịch nguồn đã nhận chỉ được ghi nhận một lần theo khóa nhận diện được quy tắc kênh xác nhận.
2. Tổng phân bổ, hoàn và giữ chưa giải phóng không vượt tiền nguồn còn hợp lệ.
3. Một khoản tiền chưa rõ hồ sơ không tự động hoàn tất điều kiện tiền của hồ sơ bất kỳ.
4. Đủ tiền theo đề nghị cũ không đồng nghĩa đủ tiền theo đề nghị hiện hành.
5. Tiền đủ không thay thế quyết định thẩm định hoặc xác nhận cần có.
6. Chỉ dẫn thanh toán hết hiệu lực không tự mở lại yêu cầu bảo hiểm.
7. Phát hành không được dùng kết quả kiểm tra phiên bản đã lỗi thời.
8. Một sự kiện phải được đánh giá bằng căn cứ có hiệu lực tại đúng thời điểm liên quan.
9. Hồ sơ bổ sung không tạo thêm quyền lợi hoặc nghĩa vụ hoàn chỉ vì có mã tiếp nhận mới.
10. Mọi hiệu chỉnh có ảnh hưởng tiền hoặc bảo vệ phải giữ được trước/sau và người có thẩm quyền.

Các bất biến này là yêu cầu kiểm soát của mô hình học tập. Cách triển khai thực tế cần phối hợp thu phí, kế toán, thẩm định, pháp chế và giải quyết quyền lợi.

## 12. Ví dụ hoàn chỉnh: tiền đã về nhưng hồ sơ chưa thể phát hành

### 12.1. Dữ liệu và quy tắc tổng hợp

Doanh nghiệp giả định Học Bình An đang xử lý hồ sơ HS-006:

| Dữ kiện | Giá trị |
|---|---|
| Bên mua | Lan |
| Người được bảo hiểm | Minh, mã NDBH-M |
| Người thụ hưởng dự kiến | An |
| Người thanh toán | Nam; thanh toán hộ đã được xác minh theo quy trình giả định |
| Đề nghị v1 | Sản phẩm nhân thọ giả định NT-01; phí kỳ đầu 12.000.000 đồng |
| Cấu phần v1 | Phí sản phẩm chính 10.000.000; phí bổ sung 2.000.000 đồng |
| Hoàn tất và doanh nghiệp nhận yêu cầu | Cùng lúc 08:00 ngày 04/06/2026, múi giờ UTC+07; có bằng chứng tiếp nhận |
| Đề nghị v2 | Phí kỳ đầu 13.200.000 đồng, gồm chính 11.200.000 và bổ sung 2.000.000 |
| Thời điểm lập v2 | 16:00 ngày 05/06/2026 sau kết quả thẩm định có điều kiện; chưa phải quyết định chấp nhận bảo hiểm cuối cùng |
| Bên mua xác nhận v2 | 09:00 ngày 06/06/2026 |
| Điều kiện phát hành giả định | Có quyết định phù hợp, bên mua xác nhận v2, đủ 13.200.000 đồng hợp lệ và không có yêu cầu dừng đang hiệu lực |
| Mốc chấp nhận bảo hiểm cuối cùng, phát hành và hiệu lực giả định | Ba mốc riêng nhưng cùng là 15:00 ngày 06/06/2026, sau kiểm tra cuối cùng |

Quy tắc tiền giả định: khoản nhận qua kênh ngân hàng được tính theo mốc doanh nghiệp nhận tiền do nguồn ngân hàng đã xác minh cung cấp. Thời điểm nhân viên nhập phân bổ không thay thế mốc đó. Hồ sơ này chấp nhận đóng nhiều lần; phần tiền thừa bị giữ riêng để xử lý.

Quy tắc tạm thời giả định TT-01 v1: bắt đầu khi hồ sơ hoàn tất đã được doanh nghiệp nhận và doanh nghiệp đã nhận đủ 12.000.000 đồng phí tạm tính hợp lệ; kết thúc khi doanh nghiệp chấp nhận bảo hiểm cuối cùng, từ chối hoặc bên mua rút hồ sơ hợp lệ, tùy mốc đến trước. Trong ca này, chấp nhận cuối cùng trùng mốc phát hành; không suy thành quy tắc mọi bảo hiểm tạm thời đều đợi phát hành mới kết thúc. Xác nhận v2 của Lan là sự đồng ý của bên mua với đề nghị có điều kiện, không thay cho quyết định chấp nhận cuối cùng của doanh nghiệp. Đề nghị v2 chỉ thay đổi điều kiện tiền để phát hành; trong tình huống này không thay đổi TT-01 v1, không tự mở rộng quyền lợi tạm thời và không đặt lại mốc bắt đầu. Không áp dụng quy tắc giả định này cho sản phẩm thật.

Quy tắc phần thừa giả định: hoàn theo nguồn chuyển ngân hàng ban đầu sau khi kiểm chứng đích và thẩm quyền, có xác nhận cần thiết của Lan và Nam; không chuyển cho An chỉ vì An là người thụ hưởng. Không có khấu trừ hoặc khoản tiền sử dụng cho mục đích khác trong tình huống.

### 12.2. Các giao dịch nguồn

| Mã | Doanh nghiệp nhận tiền | Hệ thống nhận thông tin | Số tiền | Ghi chú |
|---|---|---|---:|---|
| GD-01 | 10:00 ngày 04/06 | 10:05 ngày 04/06 | 8.000.000 | Hợp lệ, đúng HS-006 |
| GD-02 | 09:00 ngày 05/06 | 09:20 ngày 05/06 | 4.000.000 | Hợp lệ; thông báo kỹ thuật được gửi lại hai lần |
| GD-03 | 10:00 ngày 06/06 | 10:03 ngày 06/06 | 1.500.000 | Hợp lệ, nộp thêm sau khi Lan đồng ý v2 |

Cả ba đều do Nam thanh toán, cùng đồng Việt Nam. Không có giao dịch bị đảo, không có khoản giữ kiểm tra nguồn và không có hồ sơ khác sử dụng số tiền này. Các lần gửi lại GD-02 không phải hai khoản tiền mới.

Tổng tiền thật nhận: 8.000.000 + 4.000.000 + 1.500.000 = 13.500.000 đồng.

### 12.3. Diễn biến và kết quả phải ghi nhận

| Thời điểm | Sự thật mới | Kết luận nghiệp vụ |
|---|---|---|
| 04/06 lúc 08:00 | Hồ sơ hoàn tất đã được doanh nghiệp nhận, chưa có khoản tiền nhận hợp lệ | Chưa đạt điều kiện tiền của TT-01 v1 hoặc phát hành |
| 04/06 lúc 10:00 | Nhận GD-01 là 8 triệu | Còn thiếu 4 triệu theo v1; không phát hành |
| 05/06 lúc 09:00 | Nhận GD-02 là 4 triệu | Đạt 12 triệu theo v1; mốc bắt đầu tạm thời theo giả định |
| 05/06 lúc 09:20 | Thông tin GD-02 vào hệ thống | Giữ hai mốc; không ghi 09:20 thay cho 09:00 |
| 05/06 lúc 11:00 | Nhân viên chốt phân bổ 12 triệu cho v1 | Không lùi/đẩy mốc nhận tiền chỉ vì thao tác nhập liệu |
| 05/06 lúc 16:00 | Có đề nghị có điều kiện v2 cần 13,2 triệu, chưa chấp nhận cuối cùng | Chờ Lan xác nhận và bổ sung 1,2 triệu; chưa phát hành |
| 06/06 lúc 09:00 | Lan xác nhận v2 | Đủ điều kiện xác nhận; vẫn thiếu 1,2 triệu |
| 06/06 lúc 10:00 | Nhận GD-03 là 1,5 triệu | Có thể dùng 1,2 triệu bổ sung; thừa 0,3 triệu |
| 06/06 lúc 15:00 | Kiểm tra cuối PASS, doanh nghiệp chấp nhận cuối cùng và phát hành | Có số hợp đồng, hiệu lực theo giả định; tạm thời kết thúc tại mốc chấp nhận cuối cùng trùng lúc này |
| 08/06 lúc 14:00 | Xác nhận hoàn 0,3 triệu thành công | Kết thúc nghĩa vụ phần thừa, không thay đổi phí đã phân bổ 13,2 triệu |

Khi chuyển từ v1 sang v2, hệ thống phải giữ được liên kết khoản 12 triệu cũ và quyết định tái gắn mục đích sử dụng theo v2. Không ghi nhận thêm một lần nhận tiền 12 triệu để làm cho số liệu của v2 trông đầy đủ.

Thông báo lúc 06/06 10:00 có thể nói đã đủ tiền theo đề nghị hiện hành, nhưng chưa được nói hợp đồng đã phát hành nếu bước phát hành còn chờ. Thông báo lúc 15:00 phải dẫn về số hợp đồng và căn cứ hiệu lực đã được chốt, không chỉ lặp thông báo nhận GD-03.

### 12.4. Sổ phân bổ cuối cùng

| Khoản nguồn | Dùng cho phí theo v2 | Phần thừa được hoàn | Tổng đã xử lý |
|---|---:|---:|---:|
| GD-01 | 8.000.000 | 0 | 8.000.000 |
| GD-02 | 4.000.000 | 0 | 4.000.000 |
| GD-03 | 1.200.000 | 300.000 | 1.500.000 |
| Tổng | 13.200.000 | 300.000 | 13.500.000 |

Trước khi hoàn thành công: 13.500.000 = 13.200.000 phân bổ + 300.000 giữ hoàn + 0 chưa phân bổ khả dụng. Sau khi hoàn thành công: 13.500.000 = 13.200.000 phân bổ + 300.000 đã hoàn + 0 còn giữ + 0 khả dụng.

Không cộng thông báo GD-02 gửi lại vào tổng. Nếu cộng nhầm thêm hai lần, báo cáo sẽ dư 8 triệu đồng dù tiền thật không hề tăng.

### 12.5. Phiếu bàn giao đã điền

```text
PHIẾU KIỂM TRA THU PHÍ ĐẦU TIÊN – DỮ LIỆU TỔNG HỢP

Hồ sơ: HS-006
Bên mua: Lan | Người được bảo hiểm: Minh/NDBH-M
Người thanh toán: Nam | Người thụ hưởng dự kiến: An
Đề nghị dùng cho phát hành: v2, bên mua xác nhận 06/06/2026 09:00 UTC+07
Phí kỳ đầu cần có: 13.200.000 VND
Tiền nguồn hợp lệ: GD-01 8.000.000; GD-02 4.000.000; GD-03 1.500.000
Tổng thực nhận: 13.500.000 VND
Phân bổ phí: 13.200.000 VND
Giữ xử lý phần thừa: 300.000 VND từ GD-03
Tiền chưa phân bổ có thể dùng tiếp: 0 VND

Thẩm định: kết quả có điều kiện phù hợp với v2 đã lưu
Xác nhận bên mua: hợp lệ, gắn đúng v2
Yêu cầu rút/dừng đang hiệu lực: không có tại lần kiểm tra 06/06 15:00
Giao dịch bị đảo/nguồn chưa rõ: không có
Thông báo lặp: GD-02, đã khử trùng theo giao dịch nguồn
Căn cứ tạm thời: TT-01 v1, khoảng 05/06 09:00 đến 06/06 15:00
Quyền lợi tạm thời: đọc TT-01 v1; không suy ra quyền lợi đầy đủ từ phiếu này
Doanh nghiệp chấp nhận bảo hiểm cuối cùng: 06/06 15:00, sau kiểm tra cuối
Phát hành: được bàn giao và ghi nhận tại 06/06 15:00; trùng mốc chấp nhận trong ca này
Hiệu lực hợp đồng: 06/06 15:00, theo giả định riêng của tình huống
Phần thừa: hồ sơ hoàn HT-006; đích nguồn GD-03 đã xác minh
Kết quả hoàn: 300.000 VND thành công 08/06 14:00, tham chiếu HT-006-KQ
Chứng cứ: nguồn ngân hàng, v1/v2, xác nhận, quyết định và kết quả hoàn đã liên kết
```

Phiếu bàn giao không chứa số tài khoản thật và không quyết định quyền lợi thay bộ phận giải quyết quyền lợi. Nó cung cấp dữ kiện để các bộ phận tiếp theo không phải suy đoán lại đường đi của tiền.

### 12.6. Ba quyết định thiết kế và lý do

**Quyết định 1: giữ riêng mốc nhận tiền và mốc hệ thống biết.** Nếu chỉ lưu 09:20 của GD-02, một sự kiện lúc 09:10 có thể bị đánh giá sai theo quy tắc tình huống. Giữ cả hai mốc giúp kiểm chứng chậm thông tin mà không tạo dữ liệu lịch sử giả.

**Quyết định 2: quản lý chênh lệch theo phiên bản thay vì ghi đè phí.** v1 giải thích vì sao đã thu 12 triệu; v2 giải thích vì sao cần 13,2 triệu để phát hành. Một trường phí bị ghi đè không chứng minh được cả hai quyết định này.

**Quyết định 3: giữ 300.000 đồng cho hoàn trước khi gửi lệnh.** Nếu chỉ ghi ghi chú “sẽ hoàn”, tiến trình khác vẫn có thể dùng số tiền đó. Giữ tiền tạo ràng buộc có thể kiểm thử; kết quả hoàn sau đó chỉ chuyển trạng thái sử dụng, không làm phát sinh nguồn tiền mới.

## 13. Các nhánh ngoại lệ và sự kiện trong thời gian chờ

Các nhánh dưới đây độc lập với kết quả phát hành thành công ở mục 12. Không cộng số tiền của chúng vào sổ cuối cùng của HS-006.

### 13.1. Bên mua rút hồ sơ trước khi GD-03 được nhận

Giả sử Lan rút hồ sơ hợp lệ lúc 09:30 ngày 06/06, trước GD-03 lúc 10:00. Khi tiền tới, hệ thống vẫn cần ghi nhận giao dịch thật nhưng không được tự mở lại hồ sơ. Chỉ dẫn thu cũ phải bị chặn sử dụng tiếp hoặc dẫn sang xử lý ngoại lệ.

Không thể kết luận số hoàn chỉ bằng phí kỳ đầu 13,2 triệu. Cần kiểm tra tiền thật đã nhận, số đã sử dụng hợp lệ, khoản giữ, căn cứ khấu trừ nếu có và ràng buộc liên quan quyền lợi tạm thời. Trong giả định không có khoản khấu trừ, không có nghĩa vụ quyền lợi xung đột và toàn bộ tiền đều hoàn được, số được xem xét là tiền thật nhận, không phải số trên báo phí.

### 13.2. Có thông báo sự kiện trước phát hành nhưng bổ sung hồ sơ sau

Giả sử một sự kiện được thông báo xảy ra lúc 12:00 ngày 05/06, và tài liệu bổ sung đến ngày 10/06. Cần kiểm tra TT-01 v1 ở thời điểm 05/06 12:00, không dùng thời điểm bổ sung để gán căn cứ hợp đồng ngày 06/06.

Quy trình phân tích gồm:

1. Xác minh người được bảo hiểm và thời điểm sự kiện từ nguồn phù hợp.
2. Dựng lại khoảng thời gian tạm thời và các điều kiện trước sự kiện.
3. Xác định sự kiện có thuộc phạm vi TT-01 v1 hay không; chưa đủ dữ kiện thì yêu cầu bổ sung có mục đích.
4. Kiểm tra các hồ sơ/yêu cầu khác cùng người và cùng phạm vi giới hạn.
5. Phân biệt tài liệu bổ sung cho yêu cầu cũ với yêu cầu mới độc lập.
6. Chỉ sau đó xác định số tiền, khấu trừ, giới hạn và cách xử lý phí theo đúng căn cứ.

Không khẳng định chi trả chỉ từ việc thời điểm nằm trong khoảng tạm thời. Phạm vi, loại trừ và điều kiện chứng minh vẫn phải được kiểm tra. Ngược lại, không từ chối chỉ vì tại ngày tiếp nhận tài liệu hồ sơ ban đầu đã kết thúc.

### 13.3. Một giao dịch bị đảo sau khi từng được dùng để đạt đủ tiền

Giả sử GD-02 bị xác nhận đảo trước phát hành. Phần tiền hợp lệ còn lại cần được tính lại; không tiếp tục dùng 4 triệu đã đảo để chứng minh đủ phí. Các quyết định dựa vào dữ kiện tiền trước đó phải được đánh dấu cần đánh giá lại.

Không tự quyết rằng bảo hiểm tạm thời “chưa bao giờ tồn tại” hoặc hợp đồng “chắc chắn vô hiệu”. Đó là kết luận cần căn cứ điều kiện, nguyên nhân đảo và thẩm quyền chuyên môn. Nhiệm vụ của thiết kế là giữ bằng chứng, ngăn quyết định mới dựa trên số dư sai và chuyển đúng người giải quyết tác động lịch sử.

### 13.4. Hồ sơ chưa phát hành nhưng có cùng người và giới hạn với hồ sơ khác

Trong một ví dụ tổng hợp độc lập, một nhóm quyền lợi tạm thời có hạn mức chung 120 triệu đồng cho cùng người theo điều kiện giả định. Đã chi 40 triệu, đang giữ hợp lệ 30 triệu cho yêu cầu khác; số còn có thể giữ là 50 triệu.

Hai yêu cầu mới đủ điều kiện ở bước kiểm tra phạm vi có số dự kiến lần lượt 80 và 60 triệu. Quy tắc xử lý của ví dụ là xét theo thứ tự phê duyệt hợp lệ và phải giữ hạn mức ngay khi chốt. Nếu yêu cầu 80 triệu được chốt trước, nó chỉ có thể giữ tối đa 50 triệu theo dữ kiện; yêu cầu 60 triệu sau đó không còn hạn mức để giữ.

```text
Hạn mức 120 - đã chi 40 - giữ hiện hữu 30 = còn 50 triệu.
Giữ mới cho yêu cầu thứ nhất: 50 triệu.
Còn khả dụng cho yêu cầu thứ hai: 0 triệu.
```

Đây không phải công thức chi trả chung của thị trường và không thay thế việc giải thích vì sao bị giới hạn. Đặc tả còn phải có cách thông báo phần không được đáp ứng, tranh chấp thứ tự nếu phát sinh, và giải phóng phần giữ khi quyết định liên quan bị hủy hợp lệ.

## 14. Tiêu chí nghiệm thu theo tình huống nghiệp vụ

Các tiêu chí sau là mẫu cho quy tắc tổng hợp của bài. Khi dùng trong dự án, phải thay bằng căn cứ sản phẩm, kênh và thẩm quyền đã được chấp thuận.

| Mã | Given – dữ kiện đã có | When – sự kiện | Then – kết quả phải quan sát |
|---|---|---|---|
| AC-01 | HS-006 tồn tại, chưa có số hợp đồng, v1 được phép thu | Tạo chỉ dẫn thanh toán | Có mã chỉ dẫn gắn HS-006/v1; không bắt buộc bịa số hợp đồng |
| AC-02 | Một mã nguồn GD-02 đã tạo khoản nhận 4 triệu | Nhận lại cùng giao dịch nguồn hai lần | Tổng tiền chỉ tăng một lần 4 triệu; vẫn có nhật ký thông báo lặp |
| AC-03 | Chỉ có ảnh người nộp báo bị trừ tiền, chưa có nguồn được chấp nhận | Nhân viên kiểm tra đủ phí | Hiển thị chờ xác minh; không tự xác nhận doanh nghiệp đã nhận |
| AC-04 | Hồ sơ hoàn tất 04/06 08:00; đủ 12 triệu tại 05/06 09:00 theo TT-01 v1 | Xác định mốc tạm thời | Lưu 05/06 09:00 và căn cứ; không dùng thời điểm nhập phân bổ 11:00 |
| AC-05 | Có 12 triệu, đề nghị v2 cần 13,2 triệu và chưa được xác nhận | Yêu cầu phát hành | Bị chặn với lý do thiếu xác nhận và thiếu 1,2 triệu; không chỉ báo lỗi chung |
| AC-06 | v2 đã xác nhận, nhận thêm 1,5 triệu hợp lệ | Phân bổ tiền | Chỉ dùng thêm 1,2 triệu; 0,3 triệu được tách đúng trạng thái |
| AC-07 | 0,3 triệu đã được giữ cho HT-006 | Tiến trình khác xin dùng 0,3 triệu | Không được sử dụng lại; số dư khả dụng là 0 |
| AC-08 | Hồ sơ đã rút hợp lệ trước khi khoản mới được báo về | Tiếp nhận giao dịch mới | Ghi nhận tiền thật nhưng không tự mở lại hoặc phát hành |
| AC-09 | Yêu cầu hoàn đầu đã gửi, kết quả chưa rõ | Nhận yêu cầu hoàn lần nữa | Liên kết kiểm tra yêu cầu cũ; không tạo thêm khả năng hoàn cùng khoản |
| AC-10 | Có tài liệu bổ sung cho cùng sự kiện trước phát hành | Tiếp nhận tài liệu sau phát hành | Gắn yêu cầu cũ, xem căn cứ tại ngày sự kiện; không đổi thành sự kiện mới |
| AC-11 | Hai yêu cầu cùng tranh phần hạn mức còn 50 triệu | Chốt đồng thời | Tổng giữ mới không vượt 50 triệu, kết quả và thứ tự có thể giải trình |
| AC-12 | Kiểm tra phát hành dựa v2 đã PASS nhưng hồ sơ vừa có yêu cầu dừng hiệu lực | Chốt phát hành | Kiểm tra lại và không chốt theo kết quả cũ |

Ngoài kết quả màn hình, nghiệm thu cần kiểm tra dữ liệu tiền, bằng chứng, thông báo và thao tác tiếp theo. Một giao diện báo “không phát hành” nhưng hệ thống vẫn gửi sự kiện kích hoạt hợp đồng là không đạt.

Các trường hợp bất đồng nguồn, không rõ kết quả hoặc cần thẩm quyền phải có đầu ra cụ thể: mã công việc, chủ sở hữu, thông tin thiếu và bước xử lý tiếp. Không dùng “lỗi hệ thống” để che một trạng thái nghiệp vụ chưa kết luận.

## 15. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong bảo hiểm | Cách sửa yêu cầu |
|---|---|---|
| Bắt buộc có số hợp đồng mới cho nộp phí đầu tiên | Không quản lý được giai đoạn trước phát hành hoặc phát sinh số giả | Dùng mã hồ sơ và quan hệ sang hợp đồng sau này |
| Gộp người nộp với bên mua | Sai chủ thể xác nhận đề nghị hoặc hoàn tiền | Tách vai trò và căn cứ thanh toán hộ |
| Xem nhận tiền là chấp thuận bảo hiểm | Bỏ qua thẩm định và tạo thông báo quyền lợi sai | Tách điều kiện tiền, quyết định và phát hành |
| Xem chưa phát hành là chắc chắn không bảo vệ | Bỏ sót xem xét bảo hiểm tạm thời | Lưu căn cứ và dòng thời gian tạm thời |
| Dùng thời điểm nhập phân bổ làm thời điểm nhận | Sai đánh giá sự kiện giữa hai mốc | Lưu các mốc cùng bằng chứng nguồn |
| Ghi đè phí v1 bằng v2 | Không giải thích được khoản đã thu và phần thiếu | Giữ phiên bản và quan hệ thay thế |
| Tính thông báo gửi lại thành tiền mới | Phát hành khi không đủ tiền thật hoặc hoàn thừa | Khử trùng theo giao dịch nguồn, không chỉ mã thông điệp |
| Xóa một trong hai khoản chuyển giống nhau | Làm mất tiền thật khách hàng đã nộp | Phân biệt hai giao dịch với hai thông báo |
| Để tiền chờ hoàn vẫn khả dụng | Một khoản bị dùng cho cả phát hành và hoàn | Giữ quyền sử dụng số tiền trước khi gửi lệnh |
| Hoàn tự động cho người thụ hưởng | Sai đối tượng nhận hoàn và sai ràng buộc kênh | Kiểm tra căn cứ chủ thể, nguồn và đích |
| Dùng điều khoản mới nhất cho sự kiện cũ | Sai phạm vi, khấu trừ hoặc giới hạn | Truy vết phiên bản tại thời điểm sự kiện |
| Xét mỗi yêu cầu quyền lợi độc lập khi có giới hạn chung | Tổng cam kết vượt hạn mức sản phẩm | Tập hợp đúng nhóm, tính cả phần giữ hợp lệ và chốt nhất quán |
| Coi bổ sung chứng từ là yêu cầu mới | Hoàn hoặc trả quyền lợi trùng | Liên kết hồ sơ gốc, quản lý phiên bản chứng từ |
| Áp dụng 60 ngày gia hạn cho mọi phí đầu tiên | Mở rộng điều kiện không có căn cứ | Phân biệt giao dịch ban đầu với kỳ phí tiếp theo |

### Theo dõi vận hành bằng chỉ số có ý nghĩa

Nên theo dõi ít nhất: số tiền chưa xác định đích, hồ sơ đủ tiền nhưng chờ phát hành theo nguyên nhân, tiền đang giữ hoàn theo trạng thái, giao dịch có kết quả chưa rõ, và trường hợp phải sửa kết luận do dữ liệu đến muộn.

Chỉ số cần có mẫu số và phạm vi. Ví dụ “tỷ lệ đủ tiền chưa phát hành” phải nói rõ nhóm hồ sơ, thời điểm chốt và có bao gồm chờ xác nhận đề nghị hay không. Không kết luận bộ phận phát hành xử lý chậm nếu hồ sơ thực tế chưa có xác nhận cần thiết.

Thời hạn xử lý trong báo cáo phải lấy theo cam kết hoặc quy tắc thực tế. Các mốc thời gian trong bài là dữ liệu minh họa, không tạo ra thời hạn pháp lý hoặc cam kết dịch vụ cho doanh nghiệp.

## 16. Bài thực hành

### Bài tập 1. Phân biệt sự thật đã biết với kết luận chưa được phép

Dữ liệu tổng hợp độc lập: HS-A chưa phát hành, bên mua Hạnh, người được bảo hiểm Phúc, người thụ hưởng Linh. Tú là người đứng tên tài khoản chuyển 6 triệu đồng. Hồ sơ cần 6 triệu theo đề nghị hiện hành; hệ thống chỉ có ảnh Tú báo đã bị trừ tiền, chưa có bằng chứng nhận tiền được quy tắc kênh chấp nhận. Chưa xác minh cơ chế thanh toán hộ. Không có thêm dữ liệu.

Yêu cầu đầu ra: lập bốn vai trò; nêu ba kết luận chưa được phép; chỉ ra tối thiểu ba thông tin cần xác minh trước khi đánh giá điều kiện tiền. Không tự bổ sung quyền lợi tạm thời.

<details>
<summary>Đáp án tự đối chiếu</summary>

Hạnh là bên mua; Phúc là người được bảo hiểm; Linh là người thụ hưởng; Tú là người thanh toán. Chưa được kết luận doanh nghiệp đã nhận 6 triệu, hồ sơ đã đủ điều kiện phát hành, hoặc Tú có quyền nhận mọi khoản hoàn.

Cần xác minh giao dịch nguồn và trạng thái nhận, hồ sơ/phiên bản đích, điều kiện thanh toán hộ và chủ thể có thẩm quyền, đồng tiền/số tiền thực nhận và quy tắc thời điểm của kênh. Có thể ghi nhận thông tin khách hàng cung cấp để tra soát, nhưng chưa dùng ảnh làm kết quả nhận tiền cuối cùng. Không có căn cứ kết luận có hoặc không có bảo hiểm tạm thời chỉ từ các dữ kiện này.

</details>

### Bài tập 2. Tính số dư và nhận diện thông báo lặp

Dữ liệu tổng hợp độc lập: HS-B cần 9 triệu đồng theo v1 đã được xác nhận. GD-B1 nhận hợp lệ 5 triệu; GD-B2 nhận hợp lệ 4 triệu. Đối tác gửi GD-B2 tổng cộng ba thông báo nhưng cùng một giao dịch nguồn. Sau đó có GD-B3 riêng biệt nhận hợp lệ 2 triệu. Theo quy tắc bài tập, phí cần dùng không đổi, phần thừa giữ để hoàn; không có đảo, không có khoản giữ khác.

Yêu cầu đầu ra: tổng tiền thật, tiền phân bổ, phần thừa và phương trình bảo toàn trước hoàn. Giải thích vì sao không được xóa GD-B3 chỉ vì “hồ sơ đã đủ”.

<details>
<summary>Đáp án tự đối chiếu</summary>

Tổng tiền thật bằng 5 + 4 + 2 = 11 triệu đồng. Phân bổ 9 triệu cho v1, giữ 2 triệu để hoàn, còn khả dụng cho sử dụng khác là 0. Phương trình: 11 = 9 đã phân bổ + 2 giữ hoàn + 0 đã hoàn + 0 khả dụng.

Ba thông báo GD-B2 chỉ tạo một khoản 4 triệu. GD-B3 có giao dịch nguồn riêng nên là tiền thật nhận thêm, không phải bản sao; phải quản lý phần thừa thay vì xóa. Nếu yêu cầu hoàn chưa rõ kết quả, 2 triệu tiếp tục bị kiểm soát, không được hoàn lần nữa bằng yêu cầu độc lập.

</details>

### Bài tập 3. Đề nghị mới, thiếu xác nhận và tiền nộp dư

Dữ liệu tổng hợp độc lập: HS-C có v1 cần 10 triệu, đã nhận và phân bổ đủ 10 triệu. Thẩm định đưa ra v2 cần 11,4 triệu; điều kiện phát hành của bài tập yêu cầu bên mua xác nhận v2 và đủ tiền theo v2. Người thanh toán nộp thêm 1,6 triệu hợp lệ nhưng bên mua chưa xác nhận v2. Không có yêu cầu rút hoặc đảo giao dịch; phần thừa không được tự dùng cho hồ sơ khác.

Yêu cầu đầu ra: tính tiền thật và chênh lệch nếu v2 được xác nhận; quyết định có phát hành ngay không; mô tả hai việc phải hoàn tất trước phát hành và cách giữ lịch sử v1.

<details>
<summary>Đáp án tự đối chiếu</summary>

Tiền thật nhận là 11,6 triệu đồng. Nếu v2 được xác nhận và các điều kiện khác không đổi, cần thêm 1,4 triệu cho phí; còn thừa 0,2 triệu. Chưa được phát hành vì tiền nộp thêm không thay xác nhận của bên mua.

Cần lấy xác nhận hợp lệ gắn v2, rồi kiểm tra/chốt lại phân bổ và trạng thái hồ sơ ngay trước phát hành. Giữ v1, khoản 10 triệu đã thu và quyết định chuyển mục đích sang v2; không tạo nguồn nhận 10 triệu mới. Phần 0,2 triệu phải được tách xử lý theo căn cứ. Không có dữ kiện để tự xác định ngày hiệu lực hoặc mở rộng quyền lợi tạm thời.

</details>

### Bài tập 4. Rút hồ sơ và hoàn có kết quả chưa rõ

Dữ liệu tổng hợp độc lập: HS-D nhận hợp lệ 7 triệu đồng, chưa phát hành. Bên mua rút hợp lệ. Theo quy tắc giả định đã được xác minh cho bài tập, toàn bộ 7 triệu được hoàn, không có khấu trừ hoặc quyền lợi xung đột. HT-D đã giữ đủ 7 triệu và gửi lệnh hoàn. Hệ thống báo hết thời gian chờ; đối tác chưa xác nhận thành công hoặc thất bại cuối cùng. Khách hàng gửi thêm một yêu cầu hoàn cùng khoản.

Yêu cầu đầu ra: số dư có thể phân bổ tiếp, cách xử lý yêu cầu mới, ba bằng chứng cần kiểm tra và hai câu thông báo không được gửi như sự thật đã xác minh.

<details>
<summary>Đáp án tự đối chiếu</summary>

Số dư có thể phân bổ tiếp là 0 vì toàn bộ 7 triệu đang được giữ cho HT-D. Yêu cầu mới phải liên kết về HT-D, kiểm tra nghĩa vụ và kết quả lệnh cũ; không tạo thêm lệnh hoàn có khả năng trả trùng.

Cần kiểm tra tham chiếu lệnh/nguồn tiền, trạng thái cuối từ đối tác và bằng chứng đích hoàn/thẩm quyền theo quy tắc đã áp dụng. Hết thời gian chờ không chứng minh tiền chưa đi. Không nói “đã hoàn thành công” khi chưa có xác nhận, cũng không nói “hoàn thất bại, bạn hãy yêu cầu lại từ đầu” như một kết luận chắc chắn. Có thể thông báo đang xác minh kết quả và nêu bước tiếp theo có chủ sở hữu.

</details>

### Bài tập 5. Sự kiện trước phát hành và hạn mức dùng chung

Dữ liệu tổng hợp độc lập: hai hồ sơ HS-E1, HS-E2 cùng người được bảo hiểm P. Căn cứ tạm thời TT-E v1 áp dụng tại thời điểm sự kiện, chỉ cho nhóm quyền lợi đang xét; giới hạn chung là 90 triệu đồng. Trong nhóm đó đã chi 20 triệu và đang giữ hợp lệ 15 triệu cho một yêu cầu khác. Không có khấu trừ; hai yêu cầu mới đều đã kiểm tra đủ điều kiện phạm vi, lần lượt dự kiến 40 triệu và 30 triệu.

Quy tắc giả định của bài tập là phê duyệt lần lượt yêu cầu 40 triệu trước rồi yêu cầu 30 triệu, giữ hạn mức ngay khi chốt. Sự kiện xảy ra trước phát hành; tài liệu bổ sung đến sau phát hành. Bản điều kiện trên cổng hiện tại là v2, không có hiệu lực hồi tố với sự kiện. Không có thay đổi nào khác.

Yêu cầu đầu ra: xác định phiên bản phải dùng, phần hạn mức còn trước hai yêu cầu mới, số tối đa có thể giữ cho từng yêu cầu theo thứ tự cho sẵn, và cách tiếp nhận tài liệu bổ sung mà không tạo yêu cầu trùng.

<details>
<summary>Đáp án tự đối chiếu</summary>

Dùng TT-E v1 tại ngày sự kiện, không dùng v2 chỉ vì tài liệu đến sau hoặc cổng đang hiển thị v2. Hạn mức còn là 90 - 20 - 15 = 55 triệu đồng. Yêu cầu đầu giữ 40 triệu; còn 15 triệu cho yêu cầu sau, dù số dự kiến ban đầu của nó là 30 triệu. Tổng giữ mới 55 triệu, không vượt phần còn.

Tài liệu bổ sung được liên kết vào đúng yêu cầu/sự kiện cũ, có phiên bản và kết quả xác minh. Kiểm tra định danh người, hồ sơ, sự kiện và yêu cầu đã tồn tại để tránh nhân đôi. Số 15 triệu của yêu cầu sau chỉ là kết quả theo quy tắc bài tập; thông báo phải nêu giới hạn đã áp dụng, không gọi đó là công thức chung cho mọi sản phẩm.

</details>

## 17. Câu hỏi tự kiểm tra

1. Tại sao một khoản phí đầu tiên có thể gắn với mã hồ sơ mà chưa có số hợp đồng?
2. Người thực tế chuyển tiền khác bên mua thì phải tách những thông tin nào?
3. Tại sao ngân hàng báo người nộp bị ghi nợ chưa luôn chứng minh doanh nghiệp đã nhận phí hợp lệ?
4. Đủ tiền theo v1 nhưng có v2 chưa được bên mua xác nhận thì còn thiếu điều kiện nào?
5. Trong nhân thọ, phải kiểm chứng doanh nghiệp thực nhận hai đầu vào nào để xác định mốc bảo hiểm tạm thời? Vì sao mốc đó không chứng minh đã được mọi quyền lợi dự kiến?
6. Có thể dùng tiền đang giữ cho hoàn để phát hành rồi bù lại sau không?
7. Tài liệu bổ sung sau phát hành cho sự kiện trước phát hành cần được đánh giá bằng căn cứ nào?
8. Khi nhiều hồ sơ cùng người sử dụng một giới hạn chung, vì sao chỉ trừ số đã chi là chưa đủ?

<details>
<summary>Gợi ý trả lời tám câu hỏi</summary>

1. Vì đối tượng hiện tại là yêu cầu giao kết đang được xem xét. Cần nhận diện và quản lý tiền trước khi quan hệ hợp đồng chính thức được tạo; sau đó giữ liên kết lịch sử.
2. Tách định danh/quan hệ người nộp, bên mua, người được bảo hiểm, người thụ hưởng; thêm điều kiện thanh toán hộ, thẩm quyền xác nhận và căn cứ hoàn.
3. Đó là một mốc phía người trả. Kết luận nhận phí cần bằng chứng và quy tắc được chấp nhận cho kênh tương ứng, kể cả khả năng giao dịch chưa hoàn tất hoặc bị đảo.
4. Cần kiểm tra xác nhận đúng v2, mức tiền cần theo v2 và các điều kiện thẩm định/phát hành còn lại. Thanh toán không thay xác nhận.
5. Kiểm chứng cả yêu cầu bảo hiểm lẫn phí tạm tính đã được doanh nghiệp nhận, không chỉ hồ sơ đã ký hoặc ảnh ghi nợ. Phạm vi, thời hạn và số tiền tạm thời phải theo thỏa thuận áp dụng; nhận đủ hai đầu vào không tự biến đề nghị chưa được chấp nhận thành bảo vệ đầy đủ của hợp đồng chính.
6. Không trong mô hình kiểm soát của bài, vì khoản đó đã có cam kết sử dụng. Muốn thay đổi phải có giải phóng hoặc quyết định hợp lệ trước, không tạo thiếu hụt.
7. Căn cứ có hiệu lực tại thời điểm sự kiện: thỏa thuận tạm thời nếu thuộc giai đoạn đó, hoặc phiên bản hợp đồng có hiệu lực nếu đã có. Ngày nhận bổ sung không thay ngày sự kiện.
8. Vì phần đã giữ hợp lệ cho yêu cầu khác có thể tiếp tục chiếm hạn mức theo quy tắc sản phẩm. Phải kiểm tra cả phạm vi tập hợp và cơ chế chốt đồng thời để không hứa vượt mức.

</details>

## 18. Checklist nghiệm thu đặc tả thu phí đầu tiên

- [ ] Xác định sản phẩm và phạm vi nghiệp vụ thu phí đầu tiên, không lẫn tái tục.
- [ ] Ghi rõ đâu là luật, điều kiện sản phẩm, quy tắc kênh hoặc giả định thiết kế.
- [ ] Có mã hồ sơ trước phát hành và quan hệ truy vết sang số hợp đồng.
- [ ] Tách bên mua, người được bảo hiểm, người thụ hưởng và người thanh toán.
- [ ] Có căn cứ chấp nhận thanh toán hộ nếu tình huống phát sinh.
- [ ] Phí tạm tính, phí cuối cùng và cấu phần sản phẩm bổ sung được phân biệt.
- [ ] Mỗi đề nghị và xác nhận của bên mua có phiên bản, trạng thái và thời điểm.
- [ ] Mốc nhận tiền, nhận thông tin, đối soát và phân bổ không bị nhập làm một.
- [ ] Quy tắc nguồn bằng chứng và hiệu chỉnh mốc thời gian có người chịu trách nhiệm.
- [ ] Phân biệt thông báo lặp với hai giao dịch tiền thật.
- [ ] Số dư khả dụng loại phần đã phân bổ, đã hoàn hoặc đang được giữ.
- [ ] Đóng thiếu, đóng thừa, sai tham chiếu, tiền đến muộn và đảo tiền có nhánh xử lý.
- [ ] Bảo hiểm tạm thời có bằng chứng doanh nghiệp nhận cả yêu cầu lẫn phí tạm tính, mốc đầu/cuối và phạm vi riêng; không đồng nhất mốc chấp nhận với phát hành khi chúng khác nhau.
- [ ] Không dùng đủ tiền thay cho quyết định thẩm định hoặc điều kiện phát hành.
- [ ] Có lần kiểm tra cuối trước phát hành khi trạng thái hoặc đề nghị có thể thay đổi.
- [ ] Rút/từ chối hồ sơ không bị đồng nhất với hoàn tiền thành công.
- [ ] Người nhận hoàn và kênh hoàn được xác định bằng căn cứ, không suy từ người thụ hưởng.
- [ ] Hồ sơ bổ sung và yêu cầu trùng được liên kết, không làm tăng tiền hoặc quyền lợi.
- [ ] Sự kiện được đọc theo phiên bản có hiệu lực tại ngày xảy ra và giới hạn liên hồ sơ nếu áp dụng.
- [ ] Tiêu chí nghiệm thu kiểm tra cả dữ liệu, thông báo, tính đồng thời và khả năng giải trình.

## 19. Tài liệu tham khảo

Các nguồn sơ cấp dưới đây được kiểm tra ngày 17/12/2026. Liên kết dùng để đối chiếu đúng nội dung đã dẫn, không chứng minh một điều khoản mẫu áp dụng cho mọi sản phẩm hoặc mọi thời điểm. Khi dùng cho dự án thật, cần xác nhận lại văn bản và bộ điều kiện thực sự điều chỉnh hồ sơ.

1. [Văn phòng Quốc hội, Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, bản đăng Công báo](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf). Dùng đối chiếu Điều 36 về bảo hiểm tạm thời trong nhân thọ và Điều 37 khoản 2 về phạm vi gia hạn phí. Không dùng làm nguồn cho các con số giả định trong bài.
2. [AIA Việt Nam, Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html). Trang ghi hiệu lực từ 11/09/2025; dùng minh họa sự phân biệt người thanh toán/bên mua và ràng buộc hoàn của kênh. Không suy thành quy tắc thanh toán hộ hoặc hoàn tiền chung toàn ngành.
3. [AIA Việt Nam, Quy tắc và điều khoản mẫu sản phẩm Trọn Vẹn Cân Bằng, V072024](https://www.aia.com.vn/content/dam/vn-wise/san-pham/bao-ve-cuoc-song-va-tiet-kiem/tron-ven-can-bang/pdf/UL4-Quy-tac-va-Dieu-khoan-mau-01072024.pdf.coredownload.inline.pdf). Dùng đối chiếu cấu trúc Điều 33 về bảo hiểm tạm thời. Tình huống HS-006, TT-01, các hạn mức và bài tập là thiết kế học tập độc lập, không tái hiện quy tắc định lượng của tài liệu này.
