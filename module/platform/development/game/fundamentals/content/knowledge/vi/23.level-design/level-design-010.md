# Cải tiến bố cục dựa trên quan sát chơi thử

> **Trọng tâm bài học:** Biến quan sát chơi thử thành một quyết định sửa bố cục có câu hỏi, bằng chứng và điều kiện kiểm tra lại rõ ràng. **Nguyên tắc cốt lõi:** Tách điều đã quan sát khỏi cách diễn giải, giữ quyền dừng và phạm vi dữ liệu, rồi chỉ kết luận trong giới hạn của thiết kế so sánh; một median đẹp hoặc fixture chạy đúng không chứng minh tác dụng lên người chơi thật.

## Mục tiêu học tập

- Chuyển phàn nàn mơ hồ về bố cục thành một câu hỏi có nhiệm vụ, điểm quyết định và bằng chứng cần quan sát.
- Tách sự kiện quan sát được, lời người chơi, diễn giải của nhóm và phương án thay đổi.
- Chuẩn bị lượt quan sát tự nguyện với phạm vi dữ liệu rõ ràng, quyền bỏ qua nhiệm vụ và quyền dừng.
- So sánh hai bản bố cục mà không đánh đồng lượt đầu, lượt đã học đường, thiết bị khác nhau hay thành công có gợi ý.
- Tính thời gian hoạt động sau khi hợp nhất khoảng tạm dừng; báo riêng hoàn thành, hết thời gian, tự dừng và lỗi kỹ thuật.
- Viết một phiếu quyết định có thể bác bỏ, kèm kiểm tra hồi quy và điều kiện thử lại.

Một bố cục có thể vượt qua kiểm tra đường đi mà vẫn khiến người chơi không biết nên đi đâu. Một bản sửa có thể làm số giây hoàn thành giảm nhưng đồng thời khiến người dùng tay cầm khó chọn đúng nhánh hơn. Cũng có thể bản sửa chẳng giúp gì: người thử nhanh hơn đơn giản vì đã nhớ đường từ lần trước.

Bài này hướng dẫn biến quan sát chơi thử thành một vòng cải tiến có thể giải thích và kiểm tra lại. Ta không tìm một con số để bảo vệ bố cục mình thích. Ta tìm bằng chứng đủ cụ thể để quyết định **sửa gì, vì sao sửa, giữ nguyên điều gì và cần học thêm điều gì**.

Toàn bộ lượt chơi, mã người thử và kết quả số trong ví dụ là **dữ liệu tổng hợp do bài học tạo ra**. Không có người được tuyển, không có buổi chơi thật và không có kết luận thực nghiệm về một trò chơi ngoài đời. Mã chỉ kiểm tra hợp đồng phân tích dữ liệu; nó không chứng minh biển chỉ dẫn dễ nhìn, màn chơi vui hay sản phẩm có khả năng tiếp cận đầy đủ.

## 1. Bối cảnh và điều kiện chuẩn bị

Kiến thức đầu vào: trạng thái người chơi, mục tiêu màn, checkpoint, đường đi chính/nhánh phụ, sự kiện gameplay và một ngôn ngữ lập trình cơ bản. Ví dụ dùng JavaScript độc lập chạy bằng Node.js, không cần engine hoặc thư viện ngoài.

Không cần có hệ thống analytics trực tuyến để bắt đầu. Với một nguyên mẫu nhỏ, một người điều phối, ghi chú có cấu trúc và bản dựng xác định đã có thể phát hiện nhiều câu hỏi hữu ích. Tuy nhiên, không có công cụ nào miễn cho nhóm việc xin phép, bảo vệ dữ liệu và kiểm tra cách diễn giải.

## 2. Câu hỏi thiết kế phải đi trước phép đo

### 2.1. Từ “người chơi bị lạc” đến một quyết định cụ thể

Trong trò chơi nhà kính, mục tiêu là lấy nước rồi quay lại tưới một luống cây. Ở ngã rẽ đầu tiên, nhánh trái dẫn tới trạm nước, nhánh phải tới gian trang trí tùy chọn. Nhóm thiết kế thấy vài lượt đi vào gian trang trí và muốn “làm đường đi rõ hơn”.

Câu đó còn thiếu ít nhất bốn điều:

1. Người chơi được yêu cầu hoàn thành việc gì? Nếu họ đang tự khám phá, ghé nhánh phụ không đương nhiên là lỗi.
2. Tại ngã rẽ, họ đã có đủ thông tin để biết nơi cần tới chưa?
3. Ta muốn giảm lựa chọn nhầm trong lượt tìm trạm nước, hay muốn loại bỏ toàn bộ hành vi khám phá?
4. Bản sửa sẽ thay đổi biển chỉ dẫn, cấu trúc lối đi, camera, điều khiển hay nhiều thứ cùng lúc?

Một câu hỏi đủ hẹp cho vòng đầu là:

> Trong nhiệm vụ tìm trạm nước lần đầu, việc chuyển biển “Trạm nước” từ tường bên phải ra phía trước ngã rẽ có làm tín hiệu định hướng dễ sử dụng hơn, mà không làm tăng khó khăn thao tác hoặc che lối phụ không?

Đây vẫn là câu hỏi, chưa phải kết luận rằng vị trí biển là nguyên nhân. Camera, chữ nhỏ, mục tiêu không rõ hoặc vùng tương tác của gian trang trí đều là giải thích cạnh tranh.

### 2.2. Chọn loại bằng chứng theo câu hỏi

| Câu hỏi | Bằng chứng phù hợp | Không đủ để kết luận |
|---|---|---|
| Ở đâu xuất hiện trở ngại? | Vị trí, thứ tự hành động, trạng thái nhiệm vụ, video nếu được phép | Chỉ điểm đánh giá “hay/dở” cuối buổi |
| Người chơi nghĩ nhánh này dẫn tới đâu? | Câu hỏi trung lập sau đoạn chơi, lời giải thích gắn với thời điểm | Chỉ tọa độ di chuyển |
| Bản dựng có phát hiện đến đích đúng không? | Sự kiện có thẩm quyền từ gameplay và ca kiểm thử | Một người quan sát nghĩ rằng đã xong |
| Biển có thể đọc trong bản xuất không? | Kiểm tra font, camera, thiết bị, kích thước chữ và quan sát thực tế | Chỉ tồn tại một node Text trong scene |
| Hai bản có khác nhau về trải nghiệm lần đầu? | Phân nhóm/lịch thử phù hợp, điều kiện tương đương, kết quả theo nhóm | Một người chơi A rồi B và nhanh hơn ở B |

Hướng dẫn của Games User Research phân biệt câu hỏi đo lường với câu hỏi tìm hiểu nguyên nhân, đồng thời khuyên chọn phương pháp từ điều cần học thay vì từ sự tiện dụng của công cụ. Trong bài này, bảng phân loại và quy tắc phân tích là thiết kế giảng dạy riêng cho tình huống nhà kính. [Chọn phương pháp chơi thử](https://gamesuserresearch.com/choose-the-right-playtest-method/).

### 2.3. Giữ quyền khám phá của người chơi

Đích đến của vòng sửa không phải là ép mọi người đi theo một đường. Một nhánh tùy chọn có thể là phần thưởng cho tò mò. Nếu bài thử yêu cầu tự do khám phá, số lần ghé gian trang trí là hành vi cần hiểu, không phải số lỗi phải giảm về không.

Vì thế, phiếu quan sát nên phân biệt:

- **Đi nhầm so với nhiệm vụ hiện tại:** chọn nhánh không dẫn tới trạm nước trong lần lựa chọn đầu.
- **Khám phá có chủ đích:** người chơi nói họ biết lối chính nhưng muốn xem nhánh phụ.
- **Quay lại lấy thông tin:** đi ngược để đọc biển, kiểm tra bản đồ hoặc tìm gợi ý.
- **Mắc kẹt thật:** không thể tiến tới trạng thái hoàn thành trong điều kiện đang có.
- **Chưa rõ:** thiếu video, nhiệm vụ thay đổi hoặc lời giải thích mâu thuẫn với dấu vết.

Một nhãn “wrong” trong ví dụ mã là quy ước của nhiệm vụ cụ thể, không phải phán xét người chơi thiếu kỹ năng. Nếu mục tiêu đổi thành khám phá toàn bộ nhà kính, bộ mã hóa hành vi phải đổi phiên bản.

## 3. Quan sát, diễn giải, giả thuyết và bản sửa là bốn lớp khác nhau

### 3.1. Một bản ghi nên cho người khác kiểm tra lại

Ví dụ ghi chú tổng hợp:

| Lớp | Nội dung minh họa |
|---|---|
| Quan sát | Ở lần vào ngã rẽ đầu, robot quay phải, dừng trước gian trang trí rồi quay lại. Không có gợi ý từ người điều phối trước hành động này. |
| Lời người chơi giả lập để minh họa | “Tôi nghĩ tấm biển bên kia thuộc căn phòng bên phải.” |
| Diễn giải | Liên kết thị giác giữa biển và nhánh đi có thể gây hiểu nhầm. |
| Giả thuyết cạnh tranh | Chữ không đọc được; mục tiêu “lấy nước” chưa được hiểu; camera giấu lối trái; người chơi chủ ý khám phá. |
| Phương án | Đưa biển ra vị trí nhìn trực diện trước khi chọn nhánh, giữ nguyên chữ và đường đi. |
| Bằng chứng cần thêm | Kiểm tra biển trên các cấu hình camera/chữ; quan sát lượt đầu tương đương; hỏi trung lập sau lựa chọn. |

Trong nghiên cứu thật, chỉ đặt trong ngoặc kép điều thực sự được nói và được phép sử dụng; không dựng lời người tham gia cho báo cáo. Các câu ở bảng này được đánh dấu là minh họa, không phải trích dẫn một buổi nghiên cứu.

GOV.UK hướng dẫn ghi điều đã thấy/nghe trước khi suy ra ý nghĩa, rồi tổng hợp thành phát hiện và hành động. Có thể dùng nguyên tắc đó để chống việc biến sở thích bố cục của nhóm thành “tiếng nói người chơi”. [Phân tích một phiên nghiên cứu](https://www.gov.uk/service-manual/user-research/analyse-a-research-session).

### 3.2. Ghi một quan sát trên một đơn vị

Ghi chú “khó thấy biển và điều khiển tệ nên không vui” trộn ba vấn đề. Một bản ghi tốt hơn tách thành:

- Robot đi qua vùng quyết định nhưng không có lần quay camera về biển.
- Ở menu trước khi vào màn, nút xác nhận trên tay cầm không khớp lời nhắc.
- Sau nhiệm vụ, người chơi cho biết họ không hiểu vì sao không lấy được nước.

Ba quan sát có thể liên quan, nhưng chưa đủ bằng chứng rằng chúng có cùng nguyên nhân. Nếu nhóm đổi cả menu, camera và biển rồi thấy kết quả khác đi, vòng đó chỉ đánh giá được **gói sửa**, không xác định riêng tác dụng của biển.

### 3.3. Không đọc tâm trí từ đường đi

Dừng lâu có thể do đọc chữ, suy nghĩ, nghe âm thanh, kiểm tra tay cầm, trò chuyện hoặc rời khỏi bàn. Tọa độ đứng yên không chứng minh người chơi bối rối. Tương tự:

- Camera quay về một hướng không chứng minh mắt đã nhìn chữ.
- Một sự kiện “biển nằm trong frustum” không chứng minh chữ đủ lớn hoặc không bị che.
- Đường đi ngắn không chứng minh người chơi tự tin.
- Ít nhấn nút không chứng minh điều khiển dễ.
- Hoàn thành không chứng minh người chơi đã hiểu cơ chế và có thể áp dụng ở tình huống mới.

Khi không biết, ghi “chưa xác định”, rồi quyết định phương pháp nào giúp phân biệt. Một câu hỏi sau đoạn chơi như “Lúc đến ngã rẽ, bạn dự định đi đâu?” hữu ích hơn “Bạn có thấy biển khó đọc không?”, vì câu thứ hai đã đưa sẵn cách giải thích.

### 3.4. Theo dõi bằng chứng trái với giả thuyết

Nếu một người thấy rõ biển nhưng vẫn chọn gian trang trí vì thích khám phá, đó không phải dữ liệu phải bỏ đi. Nó có thể cho thấy vấn đề nằm ở cách giao nhiệm vụ, hoặc việc chọn nhánh phụ không gây hại như nhóm tưởng.

Phiếu giả thuyết nên có cột “điều sẽ khiến chúng ta đổi ý”. Ví dụ:

- Khi biển được đọc chính xác nhưng người chơi vẫn không hiểu nhiệm vụ, cần xem lại mục tiêu.
- Khi bản B làm chữ dễ đọc nhưng chặn tương tác với lối phụ, phải sửa bố trí hoặc loại B.
- Khi hiệu quả chỉ xuất hiện ở người đã chơi A, cần tách hiệu ứng học đường.
- Khi chỉ lỗi điều khiển làm lệch đường đi, sửa hướng dẫn/điều khiển trước khi quy cho bố cục.

## 4. Chuẩn bị quan sát mà không biến người thử thành công cụ đo

### 4.1. Quyền tham gia, phạm vi ghi và quyền dừng

Một buổi thật cần thông tin dễ hiểu trước khi bắt đầu: mục tiêu, hoạt động, dữ liệu thu, người được xem, việc ghi hình/ghi âm nếu có, thời hạn giữ và cách liên hệ khi muốn dừng hoặc rút lại sự đồng ý. Được tham gia không đồng nghĩa được ghi mặt; được lưu ghi chú nội bộ không đồng nghĩa được công bố đoạn video.

Hướng dẫn GOV.UK về đồng ý tham gia và quản lý dữ liệu là tài liệu phương pháp tham khảo. Khi triển khai, tổ chức phải kiểm tra yêu cầu và quy trình áp dụng cho chính mình; bài học này không đưa ra kết luận tuân thủ pháp luật. [Đồng ý có thông tin](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research), [quyền riêng tư dữ liệu nghiên cứu](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy).

Trong hoạt động thiết kế:

- Giải thích rằng ta đang thử trò chơi, không chấm điểm cá nhân.
- Cho phép bỏ qua câu hỏi, nghỉ hoặc kết thúc mà không phải cố “làm cho xong”.
- Không yêu cầu tiết lộ chẩn đoán y tế để được sử dụng cỡ chữ, cách điều khiển hay thiết bị quen thuộc.
- Không tắt hỗ trợ tiếp cận chỉ để làm hai lượt “giống nhau”; giữ hỗ trợ cần thiết và ghi điều kiện.
- Nếu cần hỗ trợ để người chơi tiếp tục, ưu tiên hỗ trợ; đánh dấu can thiệp thay vì cố giữ một số liệu sạch.
- Không kéo dài trải nghiệm gây khó chịu để thu đủ số lần thất bại.

### 4.2. Dừng nhiệm vụ khác rút dữ liệu

Hai tình huống cần quy trình riêng:

1. Người tham gia dừng nhiệm vụ nhưng vẫn cho phép sử dụng dữ liệu đã thu trong phạm vi thỏa thuận. Báo kết quả là tự dừng, không gán thời gian hoàn thành.
2. Người tham gia rút quyền sử dụng dữ liệu. Ngừng xử lý theo quyền bị rút và thực hiện quy trình dữ liệu tương ứng, không giữ lại vì “lượt đó rất quan trọng”.

Mã ví dụ có một cờ đơn giản để minh họa cổng phân tích. Đây **không phải** hệ thống quản lý đồng ý, xóa dữ liệu hay nhật ký pháp lý. Nếu dữ liệu đã được gửi sang video, bảng tính, bản sao lưu hoặc dịch vụ phân tích, một lệnh lọc trong RAM không xóa những bản sao ấy.

### 4.3. Giữ mẫu dữ liệu nhỏ đúng mục đích

Để tìm lỗi ở ngã rẽ, nhóm có thể chỉ cần:

- Mã lượt và mã giả của người tham gia trong phạm vi nghiên cứu.
- Phiên bản bản dựng, bố cục, camera, nhiệm vụ và giao thức.
- Thiết bị/cấu hình liên quan đến câu hỏi.
- Thời điểm vào vùng quyết định, lựa chọn nhánh, gợi ý, kết thúc.
- Ghi chú được phép sử dụng gắn với sự kiện.

Không tự động thu tên tài khoản, toàn bộ bàn phím, địa chỉ máy, thông tin sức khỏe, trò chuyện riêng hoặc ảnh khuôn mặt nếu mục tiêu không cần. Mã giả không bảo đảm ẩn danh: một video, giọng nói, lịch hẹn hoặc tổ hợp thiết bị hiếm vẫn có thể nhận diện người.

Báo cáo rộng thường chỉ cần bản tổng hợp và trích đoạn đã được cho phép, không cần quyền truy cập mọi tệp gốc. Tách danh bạ hẹn lịch khỏi dữ liệu hành vi; giới hạn người xem và có lịch xóa phù hợp.

Trong quy trình thật, một ghi chú hoặc đoạn ghi màn hình cũng có thể chứa dữ liệu cá nhân. Phạm vi xem và chia sẻ cần được kiểm tra trước khi mang vào buổi phân tích; không mặc định toàn bộ nhóm phát triển được xem mọi bản gốc. [GOV.UK về ghi chú và ghi hình nghiên cứu](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions).

### 4.4. Nhiệm vụ không nên tiết lộ bản sửa

Nhiệm vụ tốt: “Lấy nước và quay lại tưới luống đang được đánh dấu.”

Nhiệm vụ dẫn dắt: “Hãy nhìn biển mới ở giữa ngã rẽ rồi đi tới trạm nước.”

Câu thứ hai có thể dùng để kiểm tra tương tác sau khi đọc biển, nhưng không dùng để kết luận người chơi tự tìm thấy biển. Nếu mục tiêu là khả năng tìm đường lần đầu, không cho luyện đúng tuyến đó trước.

Giữ lời điều phối, mức gợi ý và thời điểm can thiệp được mô tả trước. Nếu lệch giao thức vì một lý do hợp lý, giữ ghi chú lệch đó trong báo cáo thay vì tự xóa để kết quả trông đồng nhất.

## 5. Thiết kế vòng thay đổi nhỏ và so sánh được

Hướng dẫn điều phối chơi thử của Games User Research nhấn mạnh nhiệm vụ không tiết lộ sẵn cách làm và lời hỏi không đưa ý kiến của người điều phối vào câu trả lời. Các nhiệm vụ nhà kính trong bài là ví dụ tự xây dựng áp dụng sự phân biệt đó. [Điều phối nghiên cứu trò chơi](https://gamesuserresearch.com/running-a-games-user-research-study/).

### 5.1. Viết phiếu thay đổi trước khi nhìn kết quả B

Phiếu minh họa cho nhà kính:

| Mục | Quy ước của vòng này |
|---|---|
| Vấn đề quan sát | Lựa chọn nhánh đầu có thể không khớp mục tiêu tìm nước |
| Giả thuyết | Vị trí biển hiện tại tạo liên kết sai với phòng bên phải |
| A | Biển cùng nội dung trên tường bên phải |
| B | Biển cùng nội dung phía trước ngã rẽ |
| Giữ nguyên | Hình học phòng, tốc độ, camera, nhiệm vụ, tài nguyên, cấu hình hỗ trợ trong cùng nhóm |
| Tín hiệu chính | Lựa chọn nhánh đầu theo nhiệm vụ, với mẫu số lựa chọn đã biết |
| Kết quả cần theo dõi thêm | Hoàn thành, gợi ý, tự dừng, lỗi kỹ thuật, tương tác lối phụ |
| Bảo vệ | Không thêm mắc kẹt, không che chữ/điều khiển, không mất quyền khám phá |
| Quyết định có thể có | Giữ candidate, sửa tiếp, bỏ B hoặc chưa đủ bằng chứng |

“Chỉ một thay đổi” là một chiến lược giảm mơ hồ, không phải luật cứng cấm sửa gói lỗi. Nếu cần thay cả camera và bố cục để bản dựng sử dụng được, hãy nói rõ ta đang đánh giá một gói. Đừng đổi tên nhiều can thiệp thành “tối ưu trải nghiệm” rồi cho rằng đã tìm được nguyên nhân.

### 5.2. Hai cấu hình giống nhau trên giấy chưa chắc giống trong bản dựng

Bộ kiểm tra trong bài so sánh các trường khai báo. Nó phát hiện tốc độ B khác A nếu tốc độ nằm trong manifest. Nó không phát hiện:

- Một script engine khác vô tình tăng tốc ở B.
- Font B thiếu dấu tiếng Việt do đóng gói tài nguyên.
- Một colliding shape chặn lối.
- Thời gian tải, độ trễ điều khiển hoặc hiệu năng khác.
- Nhà phát triển can thiệp bằng console trong một lượt.
- Người chơi đã xem video lời giải trước đó.

Vì thế cần gắn manifest với bản xuất thật, kiểm tra hash/phiên bản theo quy trình dự án và chạy smoke test trong cùng điều kiện trước buổi quan sát. Ghi lại build, cấu hình, thiết bị và các lỗi đã biết. Manifest là lời khai có thể kiểm tra, không phải chứng cứ tự động về mọi bit trong bản dựng.

### 5.3. Lượt đầu và lượt quay lại trả lời câu hỏi khác nhau

Nếu cùng người chơi A rồi B trên cùng đường, lượt B mang theo trí nhớ. Đổi thứ tự thành B rồi A giúp quan sát ảnh hưởng thứ tự, nhưng không làm họ “quên” đường. Có thể cân nhắc:

- Nhóm người chưa gặp màn: phù hợp để khám phá khả năng định hướng lần đầu.
- Thiết kế lặp lại trong cùng người: có thể so sánh cảm nhận/khả năng thao tác sau quen, nhưng phải giữ cặp và báo thứ tự.
- Hai bài toán tương đương thay vì hai bản cùng tuyến: giảm một phần nhớ đường, nhưng độ tương đương phải được kiểm tra, không tự giả định.
- Nhóm chuyên gia nội bộ: tốt cho kiểm tra chức năng, không đại diện người mới.

Khi dùng cặp, mỗi hiệu số phải thuộc đúng một người và điều kiện tương ứng. NIST định nghĩa quan sát ghép cặp theo quan hệ tự nhiên giữa hai phép đo; bài này chỉ sử dụng phần hiệu số mô tả, không triển khai kiểm định thống kê hay diễn giải nhân quả. [Quan sát ghép cặp](https://www.itl.nist.gov/div898/handbook/prc/section3/prc311.htm).

### 5.4. Không san phẳng khác biệt cần thấy

Tay cầm và bàn phím có thể khác cơ chế chọn hướng. Người dùng cỡ chữ lớn có thể thấy ít không gian hơn. Người đã quen game khám phá khác người mới chơi. Một số khác biệt cần giữ cố định trong vòng hẹp; số khác cần phân nhóm.

Không nên tạo hàng chục nhóm chỉ để tìm nhóm có kết quả đẹp. Xác định trước những chiều liên quan đến câu hỏi, báo nhóm còn thiếu và tránh suy ra danh tính từ nhóm quá nhỏ. Với ví dụ tổng hợp, ta tách thiết bị và giữ profile chữ lớn như nhau; không suy rằng mọi người dùng chữ lớn có cùng nhu cầu hay kỹ năng.

### 5.5. Giao thức nói thành lời và đo tốc độ không thể trộn vô tư

Yêu cầu người chơi liên tục giải thích có thể làm thay đổi nhịp hành động. Tương tự, người điều phối hỏi ngay giữa ngã rẽ sẽ ảnh hưởng thời gian và quyết định. Nếu muốn biết vì sao, một lượt quan sát định tính có hỏi lại là hữu ích. Nếu muốn so tốc độ trong điều kiện ít can thiệp, cần giao thức khác và ghi rõ.

Không lấy thời gian ở một lượt vừa chơi vừa trao đổi so với lượt im lặng như thể chỉ có bố cục đổi. Mã minh họa giả định mọi bản ghi cho cùng giao thức đã được chuẩn bị tương ứng; nó không suy được điều đó từ âm thanh.

### 5.6. Vòng cải tiến và các điểm dừng

Sơ đồ sau mô tả vòng làm việc, không phải một bộ máy tự động quyết định thay nhóm. Quyền rút dữ liệu và quyền dừng vẫn có hiệu lực trong mọi bước.

```mermaid
flowchart TD
  Q["Câu hỏi thiết kế cụ thể"] --> P["Phạm vi tham gia và dữ liệu rõ ràng"]
  P --> B["Baseline và candidate có phiên bản"]
  B --> T["Kiểm tra kỹ thuật và giao thức"]
  T --> O["Quan sát tự nguyện trong điều kiện đã ghi"]
  O --> V{"Dữ liệu được phép và hợp đồng hợp lệ?"}
  V -->|Không| X["Dừng phân tích phần không hợp lệ; xử lý quyền hoặc nguồn lỗi"]
  X --> Q
  V -->|Có| G["Tách nhóm, cơ hội, can thiệp và kết quả đầu cuối"]
  G --> H["Đối chiếu quan sát và giải thích cạnh tranh"]
  H --> C["Chọn thay đổi và dự đoán có thể bác bỏ"]
  C --> R["Hồi quy kỹ thuật rồi quan sát lại phù hợp"]
  R --> D["Giữ, sửa, bỏ hoặc chưa rõ; ghi phạm vi kết luận"]
  D --> Q
```

## 6. Hợp đồng sự kiện và thước đo trước khi phân tích

### 6.1. Bắt đầu đồng hồ ở quyền điều khiển, không phải ở nút tải màn

Các mốc có thể cần tách:

- Yêu cầu tải scene.
- Scene đã sẵn sàng.
- Người chơi được trao quyền điều khiển.
- Trạng thái mục tiêu đã được trình bày.
- Đi vào vùng quyết định.
- Chọn nhánh.
- Gameplay xác nhận hoàn thành.
- Kết thúc quan sát.

Trong mã, thời điểm 0 là mốc điều khiển đã sẵn sàng theo giao thức tổng hợp. Không có phép đo tải scene. Trong engine, nên dùng đồng hồ đơn điệu trong cùng phiên để tính khoảng thời gian; thời gian hệ thống có thể bị điều chỉnh. Godot 4.5 ghi rõ sự phân biệt giữa đồng hồ hệ thống và các hàm tick đơn điệu. [Godot Time](https://docs.godotengine.org/en/4.5/classes/class_time.html).

### 6.2. Trừ hợp các khoảng tạm dừng, không trừ từng khoảng chồng nhau

Quy ước khoảng là nửa mở: [bắt đầu, kết thúc). Tạm dừng [2,7) và [5,9) có hợp [2,9), dài 7 giây. Một đoạn 10 giây còn 3 giây hoạt động, không phải âm hoặc 1 giây.

Với sự kiện ở mốc 9, khoảng dừng đã hết. Sự kiện đúng mốc 2 nằm trong khoảng dừng. Hợp đồng này giúp xử lý biên nhất quán; engine adapter phải ánh xạ sự kiện pause/resume vào cùng miền đồng hồ.

Không tự trừ mọi thời gian đứng yên. Đứng đọc biển là một phần trải nghiệm nhiệm vụ. Chỉ trừ khoảng đã được định nghĩa trước là không có cơ hội thao tác, chẳng hạn nghỉ được ghi nhận. Nếu muốn phân tích cả thời gian thực ngoài đời, báo riêng thời gian treo tường và thời gian hoạt động, không thay thế lẫn nhau.

### 6.3. Các kết quả đầu cuối không thay cho nhau

| Kết quả | Ý nghĩa trong ví dụ | Xử lý |
|---|---|---|
| complete | Có đúng một sự kiện goal ở cuối lượt | Có thời gian hoàn thành |
| timeout | Hết giới hạn của nhiệm vụ | Không tạo thời gian hoàn thành giả |
| stopped | Người thử tự dừng, vẫn cho phép phân tích phần đã thu | Báo riêng; không tự coi là thất bại kỹ năng |
| technical | Lỗi kỹ thuật làm lượt không phù hợp để đánh giá bố cục | Tách khỏi nhóm so sánh; vẫn báo số lỗi |
| no opportunity | Không có mốc vào vùng quyết định | Không đưa vào mẫu số đánh giá lựa chọn tại ngã rẽ |
| returning | Lượt đã có tiếp xúc trước | Tách khỏi lượt đầu |

Trong ứng dụng thật, lý do không có cơ hội tới ngã rẽ có thể là một lỗi bố cục trước đó. Không được xóa vấn đề ấy khỏi bức tranh chung. Ta chỉ nói nó không thuộc mẫu số của **câu hỏi tại ngã rẽ**. Phải mở vấn đề riêng ở đoạn trước nếu cần.

Tương tự, lỗi kỹ thuật của B có thể làm người dùng dừng nhiều hơn. Tách để phân tích nguyên nhân không có nghĩa bỏ qua khi quyết định bản dựng nào sẵn sàng.

### 6.4. Thời gian chỉ của người hoàn thành là thống kê có điều kiện

Median hoàn thành trả lời: “Trong những lượt đã hoàn thành ở nhóm này, thời gian giữa nằm ở đâu?”

Nó không trả lời: “Mọi người sẽ cần bao lâu?” Những người hết thời gian hoặc tự dừng không có giá trị hoàn thành trong mã. Bản sửa có thể làm chỉ còn những người rất nhanh hoàn thành, khiến median đẹp hơn trong khi kết quả tổng thể xấu đi.

Báo cùng nhau:

- Số người/lượt đủ điều kiện, không chỉ phần trăm.
- Hoàn thành, tự dừng, hết thời gian.
- Số lượt có gợi ý và hoàn thành không gợi ý.
- Số lựa chọn đầu biết được và số lựa chọn không khớp nhiệm vụ.
- Thời gian mô tả của nhóm hoàn thành với nhãn điều kiện.
- Lỗi kỹ thuật và trường hợp chưa có cơ hội.

Không gán timeout thành đúng 30 giây hoàn thành. Nó chỉ cho biết chưa thấy hoàn thành trong cửa sổ đó. Bài này không dùng phân tích sống còn; nếu một nghiên cứu cần xử lý dữ liệu bị kiểm duyệt để suy luận thời gian, phải chọn phương pháp và giả định thích hợp riêng.

### 6.5. Một lựa chọn khác với nhiều hành động

Một người quay sai năm lần không tương đương năm người đều chọn sai lần đầu. Trong mã:

- firstWrong đếm kết quả lựa chọn đầu của mỗi lượt có dữ liệu.
- wrongActions là tổng hành động lựa chọn không khớp ở một lượt.
- choiceKnown giữ mẫu số những lượt có sự kiện lựa chọn.
- Không có choice được ghi thành null, không ngầm coi là đúng.

Đếm người, lượt và hành động là ba thước đo khác nhau. Khi báo cáo, nói rõ đang dùng thước nào và có bao nhiêu người độc lập. Mã chặn cùng một mã người bị đánh dấu “lần đầu” hai lần; đây là kiểm tra tính nhất quán của fixture, không phải giải pháp nhận dạng hay chống gian lận ngoài đời.

## 7. Ví dụ hoàn chỉnh: di chuyển biển trong nhà kính

### 7.1. Đầu vào đã biết

A và B cùng chữ “Trạm nước”, cùng đường đi, tốc độ 3 đơn vị/giây, camera topdown-1 và seed fixed-garden-1. Chỉ signPosition đổi từ right-wall sang front-of-fork. Mỗi bản có layoutRev riêng để không trộn log.

Nhiệm vụ find-water-and-return và giao thức fork-study-1 giống nhau. Mỗi người ở nhóm lượt đầu chỉ xuất hiện một lần. Profile large-text là cấu hình của ví dụ; số đo không đại diện cho một nhóm dân số.

Dữ liệu có 21 bản ghi:

- 16 bản ghi lõi cho A/B và hai thiết bị.
- 2 bản ghi không được phân tích: không cho phép hoặc đã rút quyền.
- 2 lượt quay lại của cùng một người, được tách riêng.
- 1 lượt dừng trước vùng quyết định.

Trong 16 bản ghi lõi, một bản B/bàn phím có lỗi kỹ thuật. Còn 15 lượt đầu được đưa vào bốn nhóm mô tả. Không có suy luận về ngẫu nhiên hóa, cỡ mẫu đại diện hay tác động nhân quả.

### 7.2. Đầu ra cần tạo

1. Kiểm tra manifest và từng dòng được phép phân tích.
2. Loại dữ liệu không có quyền trước khi đọc chi tiết nhiệm vụ của nó.
3. Từ chối log mâu thuẫn thay vì xuất một báo cáo nửa hợp lệ.
4. Giữ các mẫu số và nhóm riêng.
5. Tính thời gian hoàn thành sau hợp pause.
6. Xuất hiệu số cặp quay lại như mô tả, không gộp vào lượt đầu.
7. Xác nhận không sửa dữ liệu đầu vào.

### 7.3. Lý do chọn các quyết định trong mô hình

- **Hàm thuần thay vì gửi analytics:** người học kiểm tra được ngay bằng dữ liệu tổng hợp, không tạo luồng dữ liệu cá nhân hoặc phụ thuộc dịch vụ.
- **Manifest khác đúng một trường khai báo:** bảo vệ câu hỏi hẹp, đồng thời nêu rõ không chứng minh engine thực thi đúng manifest.
- **Đầu ra chứa số lượng thay vì chỉ phần trăm:** một thay đổi từ 2/4 lên 3/4 không bị ngụy trang thành một kết luận chắc chắn bằng con số phần trăm.
- **Lượt quay lại riêng:** giữ hiệu ứng học đường nhìn thấy được.
- **Dừng/timeout/lỗi kỹ thuật riêng:** tránh tạo thời gian hoàn thành hoặc lý do tâm lý không có bằng chứng.
- **Trừ hợp pause:** hai nguồn báo pause chồng nhau không làm trừ hai lần.
- **Kiểm tra trước khi trả kết quả:** log lỗi buộc người phân tích quay lại nguồn dữ liệu, không âm thầm bỏ dòng bất lợi.
- **Không xuất ghi chú tự do:** mô hình không cần nội dung riêng tư để tính ví dụ.

### 7.4. Các nhánh ngoại lệ phải nhìn thấy

Nếu một người rút quyền: dữ liệu của họ không đi vào phân tích nhiệm vụ; quy trình thực tế còn phải xử lý các bản sao ngoài RAM.

Nếu build khác manifest: trả lỗi và kiểm tra lại, không sửa nhãn B thành A cho khớp kết quả.

Nếu thời gian đảo hoặc sự kiện gameplay nằm trong khoảng pause: trả lỗi hợp đồng; không suy “người chơi có phản ứng âm thời gian”.

Nếu chưa tới ngã rẽ: báo noOpportunity, không tăng mẫu số lựa chọn và vẫn giữ lý do ở mức tổng quan.

Nếu không có người hoàn thành: median là null, không phải 0. Nếu không có cặp hợp lệ: danh sách hiệu số rỗng, không tự ghép hai người khác nhau.

Nếu một người có hai lần A quay lại: hàm pairedDeltas bỏ cặp mơ hồ, không tự chọn lần A chậm nhất để làm B trông đẹp. Ở sản phẩm thật nên báo và giải quyết quy tắc chọn lượt đã định trước, không dùng hàm này như một công cụ suy luận thống kê.

## 8. Ví dụ JavaScript tự chứa

Lưu khối dưới thành một tệp .js và chạy bằng Node.js. Chương trình không đọc tệp, không kết nối mạng, không ghi dữ liệu và không điều khiển trò chơi. Tất cả timestamp là số nguyên mili giây của miền thời gian tổng hợp trong cùng một lượt.

```javascript
"use strict";

// Pure, synthetic-only fixture. Node.js; no dependencies, files or network.
let checks = 0;
function ok(value, message = "assertion") {
  checks++;
  if (!value) throw new Error(message);
}
function eq(a, b, message = "equal") {
  ok(JSON.stringify(a) === JSON.stringify(b), message);
}
function rejects(fn, message = "must reject") {
  let threw = false;
  try { fn(); } catch { threw = true; }
  ok(threw, message);
}
const copy = value => JSON.parse(JSON.stringify(value));
function need(value, message) {
  if (!value) throw new Error(message);
}
function text(value, name) {
  need(typeof value === "string" && value.length > 0, name);
}
function ms(value, name) {
  need(Number.isSafeInteger(value) && value >= 0, name);
}

const plan = {
  protocol: "fork-study-1",
  task: "find-water-and-return",
  changedField: "signPosition",
  variants: {
    A: {
      layoutRev: "garden-A1",
      signPosition: "right-wall",
      signText: "Trạm nước",
      geometry: "rooms-1",
      playerSpeed: 3,
      camera: "topdown-1",
      seed: "fixed-garden-1"
    },
    B: {
      layoutRev: "garden-B1",
      signPosition: "front-of-fork",
      signText: "Trạm nước",
      geometry: "rooms-1",
      playerSpeed: 3,
      camera: "topdown-1",
      seed: "fixed-garden-1"
    }
  }
};

function validatePlan(p) {
  text(p.protocol, "protocol");
  text(p.task, "task");
  need(p.changedField === "signPosition", "unsupported intervention");
  const keys = [
    "layoutRev", "signPosition", "signText", "geometry",
    "playerSpeed", "camera", "seed"
  ].sort();
  const a = p.variants.A, b = p.variants.B;
  need(a && b, "two variants required");
  for (const v of [a, b]) {
    need(JSON.stringify(Object.keys(v).sort()) === JSON.stringify(keys),
      "variant schema");
    for (const k of keys.filter(k => k !== "playerSpeed")) text(v[k], k);
    need(Number.isFinite(v.playerSpeed) && v.playerSpeed > 0, "speed");
  }
  need(a.layoutRev !== b.layoutRev, "distinct revisions");
  const changed = keys.filter(k =>
    k !== "layoutRev" && a[k] !== b[k]);
  need(changed.length === 1 && changed[0] === p.changedField,
    "declared single-factor contract violated");
  return true;
}

// Union of half-open pauses [start,end), wholly inside [lo,hi].
// Overlap is counted once, not subtracted repeatedly.
function pauseUnion(pauses, lo, hi) {
  ms(lo, "lo"); ms(hi, "hi");
  need(hi >= lo && Array.isArray(pauses), "pause domain");
  const sorted = pauses.map(p => {
    need(p && typeof p === "object", "pause object");
    ms(p.start, "pause start"); ms(p.end, "pause end");
    need(p.start < p.end && p.start >= lo && p.end <= hi,
      "pause bounds");
    return { start: p.start, end: p.end };
  }).sort((a, b) => a.start - b.start || a.end - b.end);
  const out = [];
  for (const p of sorted) {
    const last = out[out.length - 1];
    if (!last || p.start > last.end) out.push({ ...p });
    else last.end = Math.max(last.end, p.end);
  }
  return out;
}
function activeUntil(start, at, merged) {
  return at - start - merged.reduce((sum, p) =>
    sum + Math.max(0, Math.min(at, p.end) - p.start), 0);
}
function inPause(at, merged) {
  return merged.some(p => p.start <= at && at < p.end);
}
function median(xs) {
  if (xs.length === 0) return null;
  const a = [...xs].sort((x, y) => x - y);
  const m = Math.floor(a.length / 2);
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
}
const statuses = new Set(["complete", "timeout", "stopped", "technical"]);
const eventKinds = new Set(["fork", "choice", "hint", "goal"]);

// Permission gate precedes task/event inspection.
// Denied records in this fixture have no task details at all.
function permission(row) {
  need(row && typeof row === "object", "record");
  text(row.id, "id");
  need(typeof row.analysisAllowed === "boolean", "permission");
  need(typeof row.withdrawn === "boolean", "withdrawn");
  return row.analysisAllowed && !row.withdrawn;
}
function validateAllowed(row, p) {
  for (const k of ["person", "device", "profile", "protocol", "task"])
    text(row[k], k);
  need(["A", "B"].includes(row.variant), "variant");
  need(["first", "returning"].includes(row.exposure), "exposure");
  need(row.protocol === p.protocol && row.task === p.task, "protocol/task");
  need(row.layoutRev === p.variants[row.variant].layoutRev, "layout revision");
  ms(row.sequence, "session sequence");
  ms(row.startMs, "start"); ms(row.endMs, "end");
  need(row.endMs >= row.startMs, "time reversed");
  need(statuses.has(row.status), "status");
  const merged = pauseUnion(row.pauses, row.startMs, row.endMs);
  need(Array.isArray(row.events), "events");
  let previousT = row.startMs, previousSeq = -1, forkCount = 0, goals = 0;
  for (const e of row.events) {
    ms(e.t, "event time"); ms(e.seq, "event sequence");
    need(e.seq > previousSeq && e.t >= previousT, "event ordering");
    need(e.t >= row.startMs && e.t <= row.endMs, "event bounds");
    need(eventKinds.has(e.type), "event type");
    // A timestamp at pause.end is active; pause.start is inactive.
    need(!inPause(e.t, merged), "gameplay event during pause");
    if (e.type === "fork") {
      forkCount++;
      need(forkCount === 1, "exactly one first opportunity event at most");
    }
    if (e.type === "choice") {
      need(forkCount === 1 && typeof e.correct === "boolean", "choice contract");
    }
    if (e.type === "goal") {
      goals++;
      need(e.t === row.endMs && e === row.events[row.events.length - 1],
        "goal must be terminal event");
    }
    previousT = e.t; previousSeq = e.seq;
  }
  need(row.status === "complete" ? goals === 1 : goals === 0,
    "terminal state and goal disagree");
  return merged;
}
function derive(row, merged) {
  const fork = row.events.find(e => e.type === "fork");
  const choices = row.events.filter(e => e.type === "choice");
  const hints = row.events.filter(e => e.type === "hint");
  return {
    id: row.id,
    person: row.person,
    variant: row.variant,
    sequence: row.sequence,
    device: row.device,
    profile: row.profile,
    exposure: row.exposure,
    status: row.status,
    opportunity: !!fork,
    firstWrong: choices.length === 0 ? null : !choices[0].correct,
    wrongActions: choices.filter(e => !e.correct).length,
    assisted: hints.length > 0,
    completeActiveMs: row.status === "complete"
      ? activeUntil(row.startMs, row.endMs, merged) : null
  };
}

function summarize(rows, p) {
  validatePlan(p);
  need(Array.isArray(rows), "rows");
  const ids = new Set(), people = new Set(), allowed = [];
  const counts = {
    supplied: rows.length,
    excludedPermission: 0,
    technical: 0,
    noOpportunity: 0,
    returning: 0,
    freshEligible: 0
  };
  // Validate before generating any report. Never emit a partial report.
  for (const row of rows) {
    const permitted = permission(row);
    need(!ids.has(row.id), "duplicate row id");
    ids.add(row.id);
    if (!permitted) { counts.excludedPermission++; continue; }
    const merged = validateAllowed(row, p);
    if (row.exposure === "first") {
      need(!people.has(row.person), "person counted fresh twice");
      people.add(row.person);
    }
    allowed.push(derive(row, merged));
  }
  const fresh = [];
  for (const r of allowed) {
    if (r.status === "technical") counts.technical++;
    else if (!r.opportunity) counts.noOpportunity++;
    else if (r.exposure === "returning") counts.returning++;
    else { counts.freshEligible++; fresh.push(r); }
  }
  const buckets = new Map();
  for (const r of fresh) {
    const key = JSON.stringify([r.variant, r.device, r.profile]);
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(r);
  }
  const groups = [...buckets.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, rs]) => {
      const [variant, device, profile] = JSON.parse(key);
      const completed = rs.filter(r => r.status === "complete");
      const unassisted = completed.filter(r => !r.assisted);
      const chose = rs.filter(r => r.firstWrong !== null);
      return {
        variant, device, profile,
        n: rs.length,
        complete: completed.length,
        timeout: rs.filter(r => r.status === "timeout").length,
        stopped: rs.filter(r => r.status === "stopped").length,
        choiceKnown: chose.length,
        firstWrong: chose.filter(r => r.firstWrong).length,
        medianCompletedMs: median(completed.map(r => r.completeActiveMs)),
        unassistedComplete: unassisted.length,
        medianUnassistedMs: median(unassisted.map(r => r.completeActiveMs))
      };
    });
  return { counts, groups, allowed };
}

// Descriptive paired rows; never merged into fresh first-exposure results.
// Reject duplicate variant attempts rather than selecting the best attempt.
function pairedDeltas(allowed) {
  const byPerson = new Map();
  for (const r of allowed.filter(r =>
    r.exposure === "returning" && r.opportunity &&
    r.status === "complete" && !r.assisted)) {
    if (!byPerson.has(r.person)) byPerson.set(r.person, []);
    byPerson.get(r.person).push(r);
  }
  const out = [];
  for (const [person, rs] of byPerson) {
    const a = rs.filter(r => r.variant === "A");
    const b = rs.filter(r => r.variant === "B");
    if (a.length !== 1 || b.length !== 1) continue;
    if (a[0].sequence === b[0].sequence ||
        a[0].device !== b[0].device || a[0].profile !== b[0].profile) continue;
    out.push({
      person, order: a[0].sequence < b[0].sequence ? "AB" : "BA",
      deltaMs: b[0].completeActiveMs - a[0].completeActiveMs
    });
  }
  return out.sort((a, b) => a.person.localeCompare(b.person));
}

function run(id, variant, device, status, endSeconds, wrong, extra = {}) {
  const events = [{ seq: 0, t: 1000, type: "fork" }];
  events.push({ seq: 1, t: 2000, type: "choice", correct: !wrong });
  if (extra.hinted) events.push({ seq: 2, t: 4000, type: "hint" });
  if (status === "complete")
    events.push({ seq: events.length, t: endSeconds * 1000, type: "goal" });
  return {
    id, person: id, variant, device, profile: "large-text",
    sequence: 0, exposure: "first",
    protocol: plan.protocol, task: plan.task,
    layoutRev: plan.variants[variant].layoutRev,
    status, analysisAllowed: true, withdrawn: false,
    startMs: 0, endMs: endSeconds * 1000,
    pauses: extra.pauses || [], events
  };
}
const rows = [
  run("a1", "A", "pad", "complete", 12, true),
  run("a2", "A", "pad", "complete", 20, true,
    { hinted: true, pauses: [{ start: 6000, end: 8000 }] }),
  run("a3", "A", "pad", "timeout", 30, true),
  run("a4", "A", "pad", "stopped", 8, false),
  run("b1", "B", "pad", "complete", 8, false),
  run("b2", "B", "pad", "complete", 10, false),
  run("b3", "B", "pad", "complete", 12, true),
  run("b4", "B", "pad", "timeout", 30, false),
  run("a5", "A", "keyboard", "complete", 10, true),
  run("a6", "A", "keyboard", "complete", 12, false),
  run("a7", "A", "keyboard", "complete", 14, true),
  run("a8", "A", "keyboard", "timeout", 30, true),
  run("b5", "B", "keyboard", "complete", 9, false),
  run("b6", "B", "keyboard", "complete", 11, true),
  run("b7", "B", "keyboard", "stopped", 7, false),
  { ...run("b8", "B", "keyboard", "technical", 2, false), events: [] },
  { id: "no-permission", analysisAllowed: false, withdrawn: false },
  { id: "withdrawn", analysisAllowed: true, withdrawn: true },
  { ...run("return-A", "A", "pad", "complete", 11, false),
    person: "repeat-person", exposure: "returning", sequence: 1 },
  { ...run("return-B", "B", "pad", "complete", 7, false),
    person: "repeat-person", exposure: "returning", sequence: 2 },
  { ...run("before-fork-stop", "B", "pad", "stopped", 2, false),
    events: [] }
];

const before = JSON.stringify(rows);
const report = summarize(rows, plan);
eq(report.counts, {
  supplied: 21, excludedPermission: 2, technical: 1,
  noOpportunity: 1, returning: 2, freshEligible: 15
});
eq(JSON.stringify(rows), before, "input remains unchanged");
function group(v, d) {
  return report.groups.find(g => g.variant === v && g.device === d);
}
eq([group("A", "pad").complete, group("A", "pad").n], [2, 4]);
eq(group("A", "pad").medianCompletedMs, 15000);
eq(group("A", "pad").medianUnassistedMs, 12000);
eq(group("B", "pad").medianCompletedMs, 10000);
eq([group("B", "pad").firstWrong, group("B", "pad").choiceKnown], [1, 4]);
eq([group("B", "keyboard").complete, group("B", "keyboard").n], [2, 3]);
eq(group("B", "keyboard").medianCompletedMs, 10000);
eq(pairedDeltas(report.allowed), [
  { person: "repeat-person", order: "AB", deltaMs: -4000 }
]);
eq(summarize([...rows].reverse(), plan).groups, report.groups,
  "row order does not change groups");
eq(pauseUnion([{ start: 2, end: 7 }, { start: 5, end: 9 }], 0, 10),
  [{ start: 2, end: 9 }]);
eq(activeUntil(0, 10, [{ start: 2, end: 9 }]), 3);
eq(activeUntil(0, 5, [{ start: 2, end: 9 }]), 2);
eq(inPause(9, [{ start: 2, end: 9 }]), false);
eq(inPause(2, [{ start: 2, end: 9 }]), true);
eq(median([]), null);
eq(median([8, 1, 3, 2]), 2.5);
rejects(() => summarize([...rows, rows[0]], plan));
const changedPlan = copy(plan);
changedPlan.variants.B.playerSpeed = 4;
rejects(() => summarize(rows, changedPlan), "second declared factor");
const wrongBuild = copy(rows);
wrongBuild[0].layoutRev = "garden-unknown";
rejects(() => summarize(wrongBuild, plan));
const badTimes = copy(rows);
badTimes[0].events[1].t = 999;
rejects(() => summarize(badTimes, plan));
const badPause = copy(rows);
badPause[0].pauses = [{ start: 1000, end: 3000 }];
rejects(() => summarize(badPause, plan));
const duplicateFresh = copy(rows);
duplicateFresh[4].person = "a1";
rejects(() => summarize(duplicateFresh, plan));
const contradictory = copy(rows);
contradictory[0].status = "timeout";
rejects(() => summarize(contradictory, plan));
const noChoice = copy(rows);
noChoice[0].events.splice(1, 1);
const noChoiceReport = summarize(noChoice, plan);
eq(noChoiceReport.groups.find(g => g.variant === "A" && g.device === "pad")
  .choiceKnown, 3, "missing choice never silently becomes correct");
eq(summarize([], plan).groups, []);
eq(pairedDeltas([...report.allowed, {
  ...report.allowed.find(r => r.id === "return-A"), id: "repeat-extra"
}]), [], "ambiguous repeated attempts are not cherry-picked");

// Independent integer-grid oracle for interval union, not a copy of the merge.
let seed = 20261217;
function next(n) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % n;
}
for (let trial = 0; trial < 500; trial++) {
  const pauses = [];
  for (let k = 0; k < 6; k++) {
    const start = next(20);
    pauses.push({ start, end: start + 1 + next(20 - start) });
  }
  const merged = pauseUnion(pauses, 0, 20);
  const occupied = Array.from({ length: 20 }, (_, t) =>
    pauses.some(p => p.start <= t && t < p.end));
  const expected = occupied.filter(Boolean).length;
  eq(merged.reduce((sum, p) => sum + p.end - p.start, 0), expected);
  for (let t = 0; t <= 20; t++) {
    eq(activeUntil(0, t, merged),
      occupied.slice(0, t).filter(x => !x).length);
  }
}

console.log(JSON.stringify({
  syntheticOnly: true,
  counts: report.counts,
  groups: report.groups,
  pairedDescriptiveOnly: pairedDeltas(report.allowed),
  checks
}, null, 2));

```

### 8.1. Kết quả cần đối chiếu

Phần counts phải là:

```json
{
  "supplied": 21,
  "excludedPermission": 2,
  "technical": 1,
  "noOpportunity": 1,
  "returning": 2,
  "freshEligible": 15
}
```

Các nhóm có kết quả sau; median chỉ tính người hoàn thành trong chính nhóm, sau khi trừ pause hợp lệ:

| Bản/thiết bị | Đủ điều kiện | Hoàn thành | Hết giờ | Tự dừng | Chọn nhánh không khớp lần đầu / đã biết | Median hoàn thành | Hoàn thành không gợi ý |
|---|---:|---:|---:|---:|---:|---:|---:|
| A/bàn phím | 4 | 3 | 1 | 0 | 3/4 | 12 giây | 3 |
| A/tay cầm | 4 | 2 | 1 | 1 | 3/4 | 15 giây | 1 |
| B/bàn phím | 3 | 2 | 0 | 1 | 1/3 | 10 giây | 2 |
| B/tay cầm | 4 | 3 | 1 | 0 | 1/4 | 10 giây | 3 |

Dòng a2 mất 20 giây theo đồng hồ lượt, có pause [6,8) giây, nên thời gian hoạt động là 18 giây. A/tay cầm có hai lượt hoàn thành 12 và 18 giây: median 15. Nhưng a2 có gợi ý, nên median của nhóm hoàn thành không gợi ý chỉ dựa trên a1 và là 12 giây.

Cặp quay lại repeat-person có thứ tự AB, thời gian A 11 giây, B 7 giây, hiệu số B−A bằng −4.000 ms. Đó là một mô tả của cặp tổng hợp, **không** chứng minh vị trí biển tiết kiệm bốn giây.

Bộ kiểm tra đi kèm xuất checks = 11028. Phần lớn kiểm tra dùng một oracle lưới số nguyên độc lập để đối chiếu thuật toán hợp pause ở 500 bộ dữ liệu xác định. Số assertion không phải số người thử, độ phủ nhu cầu tiếp cận hay chứng cứ chất lượng trải nghiệm.


## 9. Đọc kết quả mà không kể một câu chuyện vượt bằng chứng

### 9.1. Ta biết điều gì từ fixture?

Ta biết chính xác các sự kiện đã được tạo trong mảng và cách chương trình phân loại chúng. Với fixture này:

- Cả hai nhóm B có ít lựa chọn đầu không khớp nhiệm vụ hơn theo các mẫu số đã ghi.
- Trong những người hoàn thành của từng nhóm, median B thấp hơn A.
- Nhóm B/tay cầm có ba lượt hoàn thành thay vì hai.
- Nhóm B/bàn phím chỉ có ba lượt đủ điều kiện vì một lỗi kỹ thuật; trong ba lượt ấy có một lượt tự dừng.
- Một người quay lại nhanh hơn sau khi đã gặp A; thứ tự AB cần được giữ trong báo cáo.
- Hai dòng không được phép phân tích không có chi tiết nhiệm vụ trong fixture và không đi vào thống kê hành vi.

Đó là phát biểu mô tả có thể kiểm tra bằng chương trình, không phải kết luận về dân số người chơi. Thực tế chưa có ai nhìn thấy biển A hoặc B.

### 9.2. Ta chưa biết điều gì?

Ta chưa biết:

- Biển B có đọc được trên bản xuất với cỡ chữ thật không.
- B có làm mất thông tin ở vùng màn hình nhỏ hoặc che đường phụ không.
- Người dùng bàn phím tự dừng vì bố cục, vì điều khiển hay vì một lý do ngoài nhiệm vụ.
- Gợi ý của người điều phối có ảnh hưởng bao nhiêu.
- Các khác biệt số liệu có lặp lại ở những người chưa biết đường khác không.
- Trong một nhóm có trải nghiệm khác, B có tạo trở ngại mới không.
- Một thay đổi nhỏ có lợi về tìm đường có làm mất cảm giác khám phá mà nhóm muốn giữ không.

Một báo cáo hữu ích không giấu phần chưa biết dưới câu “cần thêm dữ liệu”. Nó nêu **dữ liệu nào**, **để phân biệt điều gì**, **khi nào nhóm sẽ đổi quyết định**.

### 9.3. Vì sao chưa nên tự động chấp nhận B?

Nếu chỉ nhìn median, ta dễ chọn B. Nhưng đây là dữ liệu tổng hợp, mẫu nhỏ và có đầu cuối không hoàn thành. Kể cả khi là quan sát thật, ta còn phải kiểm tra:

1. Có vấn đề chặn hoàn thành, khả năng tiếp cận hoặc chất lượng bản dựng nào mới không?
2. Các lượt mới và điều kiện thử có thực sự phù hợp câu hỏi không?
3. Có sự kiện lựa chọn bị mất hoặc log sai revision không?
4. Người chơi có chủ đích khám phá nhánh phụ không?
5. B có được đọc và hiểu, hay người chơi tình cờ chọn đúng?
6. Kết quả có phụ thuộc thứ tự, lời nhắc hay người điều phối không?

Quyết định hợp lý cho bài học là **giữ B như một candidate để kiểm tra thực tế có mục tiêu**, chưa tuyên bố B tốt hơn hay thay luôn baseline. Nếu một lỗi vật lý khiến không thể tương tác với trạm nước trong B, phải sửa lỗi trước buổi đánh giá mới; không đem người thử vào để xác nhận lỗi đã biết.

### 9.4. Không biến thăm dò thành kiểm định sau khi nhìn số

Đổi thước chính từ “lựa chọn đầu” sang “thời gian người hoàn thành” chỉ vì thước sau đẹp hơn là lựa chọn kết quả. Cũng tương tự, nhóm có thể vô thức:

- Chỉ giữ những người hoàn thành.
- Bỏ người tự dừng vì “không tập trung”.
- Chọn một trong nhiều nhóm thiết bị để báo.
- Thử nhiều bản biển rồi chỉ công bố bản tốt nhất mà không nói đã thử nhiều.
- Dừng thu ngay khi kết quả đủ thuận mắt.
- Dùng một ngưỡng nội bộ như thể đó là tiêu chuẩn đã được kiểm chứng rộng.

Vòng thăm dò được phép làm nảy sinh giả thuyết mới. Hãy gắn nhãn nó là thăm dò và dùng một vòng xác nhận phù hợp tiếp theo. Với một nguyên mẫu nhỏ, mục tiêu có thể là phát hiện và sửa trở ngại cụ thể, không phải ước lượng phần trăm tăng trưởng cho mọi người chơi.

## 10. Từ phát hiện sang một bản thay đổi có thể bảo vệ

### 10.1. Ưu tiên theo hậu quả, không theo người nói lớn nhất

Một bảng ưu tiên có thể giữ các chiều riêng:

| Chiều | Câu hỏi |
|---|---|
| Hậu quả | Có chặn mục tiêu, làm mất tiến trình, gây thao tác không mong muốn hay chỉ thêm một đoạn quay lại? |
| Điều kiện xuất hiện | Cấu hình nào, điểm nào, bước nào của nhiệm vụ? |
| Độ lặp lại đã quan sát | Bao nhiêu người độc lập, bao nhiêu cơ hội hợp lệ? |
| Mức chắc của cơ chế | Có tái hiện kỹ thuật, lời giải thích, video hợp lệ hay chỉ tương quan vị trí? |
| Chi phí/thời gian sửa | Có thể sửa cục bộ và hồi quy nhanh không? |
| Rủi ro bản sửa | Có ảnh hưởng camera, đường phụ, checkpoint, hỗ trợ tiếp cận hay dữ liệu lưu? |

Không cần nhân các mức “cao/vừa/thấp” thành một điểm chính xác giả. Một vấn đề chỉ thấy một lần nhưng làm mất checkpoint vẫn có thể cần xử lý ngay. Một ý kiến được lặp nhiều lần chưa chắc chỉ ra đúng cơ chế. Tần suất thấy trong một mẫu thuận tiện không tự là tần suất trong sản phẩm thật.

### 10.2. Viết một giả thuyết sửa có đường bác bỏ

Ví dụ phiếu:

- **Phát hiện:** ở các lượt được phép xem lại, một số lựa chọn ngã rẽ không khớp mục tiêu; thông tin hiện có chưa tách được đọc biển và chủ ý khám phá.
- **Cơ chế nghi ngờ:** biển gắn thị giác với gian bên phải thay vì nhánh tới nước.
- **Thay đổi:** đặt biển tại vùng trước ngã rẽ, giữ chữ, kích thước và hình học.
- **Dự đoán:** trong lượt đầu với nhiệm vụ như nhau, bớt lựa chọn đầu không khớp mà không tăng can thiệp.
- **Bằng chứng bác bỏ:** người chơi đọc đúng biển nhưng vẫn không hiểu mục tiêu; B che lối; người chơi không tiếp cận được; kết quả chỉ có sau khi đã học đường.
- **Kiểm tra trước buổi:** đường đi/va chạm, vùng tương tác, checkpoint, camera, chữ lớn, thiết bị, log.
- **Kết luận được phép:** chỉ trong phạm vi điều kiện và người đã quan sát; không biến một vòng thành bảo đảm toàn bộ sản phẩm.

Phiếu này nối thiết kế với bước tiếp theo. Nó tốt hơn “sửa biển cho đẹp” vì một người khác biết chính xác cần giữ gì và khi nào phải xem lại.

### 10.3. Sửa nhỏ không có nghĩa bỏ qua hệ thống

Di chuyển một biển có thể làm:

- Che nội dung khác ở camera gần.
- Chiếm lối đi của capsule.
- Chặn tương tác trên cảm ứng.
- Tăng mật độ thông tin khi mở HUD.
- Xung đột với highlight hoặc chỉ dẫn không màu.
- Không được nạp trong bản dịch dài hơn.
- Lưu sai trạng thái một khi checkpoint đã qua điểm quyết định.

Vì vậy, phạm vi can thiệp có thể nhỏ nhưng phạm vi hồi quy không nhất thiết nhỏ bằng. Chọn các ca liên quan tới phụ thuộc thực tế, không cần chạy mọi thứ trong sản phẩm cho mỗi thay đổi một chữ.

### 10.4. Đừng “sửa người chơi”

Các phản ứng không nên là:

- “Họ không đọc nên thêm đoạn chữ dài bắt buộc.”
- “Họ dùng chữ lớn nên tắt chữ lớn trong bài thử.”
- “Họ hay hỏi nên không tính lượt.”
- “Cứ khóa nhánh phụ để tất cả đi đúng.”
- “Cho người điều phối nhắc trước ngã rẽ nhưng không ghi vào log.”

Một bản sửa tốt tạo cơ hội hiểu và hành động, đồng thời giữ lựa chọn có chủ đích. Nếu nhóm muốn đổi mục tiêu từ khám phá sang hướng dẫn tuyến tính, đó là quyết định thiết kế lớn hơn và phải được đánh giá theo mục tiêu mới.

## 11. Tổ chức lượt kiểm tra lại và giữ bằng chứng xuyên phiên bản

### 11.1. Kiểm tra kỹ thuật trước, quan sát trải nghiệm sau

Một chuỗi thực dụng:

1. Đóng gói candidate B với định danh riêng.
2. Kiểm tra đường, cửa, tương tác, điểm xuất phát và khả năng hoàn thành trong điều kiện thiết kế.
3. Kiểm tra biển với camera, HUD, bản dịch và cấu hình hỗ trợ liên quan.
4. Kiểm tra log có đúng revision, cùng đồng hồ và không phát goal trước xác nhận gameplay.
5. Chạy thử giao thức nội bộ để biết lời nhiệm vụ và thao tác điều phối có gây dẫn dắt không.
6. Chỉ khi sẵn sàng mới tổ chức quan sát tự nguyện phù hợp câu hỏi.

Ca kiểm thử hình học không thay thế quan sát, nhưng quan sát cũng không phải cách thay thế cho việc sửa một lỗi kỹ thuật đã tái hiện chắc chắn.

Một nguyên tắc đánh giá hữu ích là sửa các rào cản kỹ thuật đã biết trước khi mời người dùng và không coi một cá nhân đại diện cho mọi nhu cầu. W3C WAI trình bày điều này trong ngữ cảnh đánh giá web; áp dụng vào trò chơi ở đây là suy luận phương pháp, không phải tuyên bố rằng kiểm tra web chứng nhận một bản game. [WAI về đánh giá với người dùng](https://www.w3.org/WAI/test-evaluate/involving-users/).

### 11.2. So sánh phù hợp hơn thay vì chỉ “chạy lại”

Nếu vấn đề là tìm đường lần đầu, hãy tìm điều kiện lượt đầu phù hợp thay vì để cùng người chạy cho đến khi nhớ. Nếu nghiên cứu trong cùng người, giữ thứ tự, điều kiện và nội dung đã gặp; đừng gộp với những người mới.

Trong lượt sau, lưu cả phát hiện cũ:

- Lỗi có còn xuất hiện ở đúng điều kiện ban đầu không?
- Cơ chế mình nghĩ có được bằng chứng hỗ trợ không?
- Có trở ngại mới ở chỗ khác không?
- Mức độ tự chủ có tăng, hay chỉ có gợi ý hiệu quả hơn?
- Những nhóm chưa quan sát vẫn là nhóm chưa quan sát.

Không tìm thấy lại trong một buổi nhỏ không chứng minh đã xóa hoàn toàn lỗi. Nếu bản sửa thay đổi cơ chế được tái hiện kỹ thuật và kiểm thử hồi quy đạt, có thể nói phần kỹ thuật đã được sửa. Còn tác dụng lên trải nghiệm vẫn cần phát biểu theo bằng chứng quan sát thực tế.

### 11.3. Quy trình “giữ, sửa, bỏ hoặc chưa biết”

| Tình huống | Quyết định minh họa |
|---|---|
| Candidate thêm lỗi chặn mục tiêu | Không giữ như bản sẵn sàng, sửa hoặc quay lại baseline |
| Vấn đề cũ vẫn còn, cơ chế nghi ngờ không được hỗ trợ | Xem lại giả thuyết, không cứ tăng kích thước cùng một biển |
| Có tín hiệu tốt ở nhóm liên quan, không thấy hồi quy trong phạm vi đã thử | Có thể giữ có điều kiện, ghi phạm vi và lỗ hổng còn lại |
| Giao thức hoặc log lỗi | Sửa công cụ/giao thức; không kết luận bố cục từ dữ liệu hỏng |
| Nhóm nhỏ và kết quả trái chiều | Báo chưa rõ, chỉ ra vòng tiếp theo có thể phân biệt |
| Hai cách đều đạt nhưng tạo trải nghiệm khác | Quyết định bằng mục tiêu thiết kế, không giả danh dữ liệu chọn hộ |

Mỗi quyết định nên có người chịu trách nhiệm và mốc xem lại trong quy trình dự án. Không cần biến bài học thành một hệ thống quản lý công việc; chỉ cần bản ghi để lần sau không lặp lại tranh luận từ đầu.

### 11.4. Bản báo cáo ngắn nên chứa gì?

Một mẫu tự chứa:

> **Câu hỏi:** vị trí biển trước ngã rẽ có hỗ trợ tìm trạm nước trong lượt đầu không?  
> **Can thiệp:** A tường phải; B phía trước; giữ nguyên các biến khai báo.  
> **Dữ liệu:** chỉ tổng hợp trong bài, 21 bản ghi, 15 lượt đầu hợp lệ theo quy tắc.  
> **Mô tả:** báo bốn nhóm và các kết quả đầu cuối, không chỉ median.  
> **Diễn giải:** tín hiệu trong fixture phù hợp với giả thuyết nhưng không có bằng chứng người thật.  
> **Quyết định:** giữ B như candidate, cần kiểm tra build và quan sát phù hợp; chưa tuyên bố cải thiện.  
> **Hồi quy:** đường phụ, chữ lớn, camera, tương tác và log revision.  
> **Chưa biết:** lý do tự dừng, khả năng đọc/hiểu thật, hiệu ứng học, nhóm chưa được thử.

Khi dùng dữ liệu thật, phần dữ liệu phải nêu người/lượt độc lập, cách chọn, giao thức, chênh lệch điều kiện và các ca bị tách. Tránh đưa liên kết tới kho dữ liệu nhạy cảm cho toàn bộ người đọc chỉ để làm báo cáo “có bằng chứng”.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Hướng xử lý cụ thể |
|---|---|---|
| “B nhanh hơn nhiều” nhưng ít người hoàn thành | Chỉ nhìn người còn lại trong nhóm hoàn thành | Hiện số hoàn thành/dừng/timeout cùng median có điều kiện |
| Một người tạo hàng chục lỗi | Đếm hành động như người độc lập | Tách người, lượt, hành động và lựa chọn đầu |
| Lượt B luôn tốt hơn | B luôn được thử sau A | Giữ thứ tự; không trộn với lượt đầu; thiết kế lại so sánh |
| Thời gian hoạt động âm hoặc quá nhỏ | Trừ các pause chồng nhau nhiều lần | Hợp nhất khoảng trước khi trừ; kiểm tra oracle lưới |
| Điểm hoàn thành xuất hiện khi menu kết quả mở | UI tự tăng hoặc suy diễn kết quả | Dùng sự kiện gameplay có thẩm quyền và snapshot xác nhận |
| Không có choice được tính là đúng | Mặc định boolean khi thiếu dữ liệu | Dùng trạng thái chưa biết và mẫu số choiceKnown |
| Người chơi tự dừng bị ghi là chậm | Gán end time thành completion | Giữ stopped, không tạo thời gian hoàn thành |
| Bảng A/B có cùng người “lần đầu” hai lần | Không kiểm tra exposure và định danh phạm vi nghiên cứu | Từ chối bản ghi mâu thuẫn, tìm nguồn và quy tắc chọn lượt |
| Sửa biển nhưng đồng thời tốc độ tăng | Nhiều biến thay đổi không được ghi | So manifest, kiểm tra build, đánh giá gói hoặc tách vòng |
| Số liệu tốt nhưng một cấu hình bị chặn | Gộp nhóm hoặc chỉ kiểm tra profile mặc định | Báo phân nhóm liên quan, hồi quy hỗ trợ và điều kiện còn thiếu |
| “Có trong camera” được báo là “đã đọc” | Nhầm khả năng hiển thị với nhận thức | Kiểm tra build/font và dùng bằng chứng quan sát thích hợp |
| Báo cáo trích lời gây bất ngờ cho người thử | Phạm vi sử dụng không rõ hoặc chia sẻ quá rộng | Kiểm tra quyền sử dụng và khán giả, giảm/ẩn chi tiết không cần |
| Không tái hiện được kết quả vòng trước | Thiếu build, layout, seed hoặc phiên bản nhiệm vụ | Lưu định danh và snapshot cấu hình tối thiểu cùng kết quả |
| Log lỗi bị lặng lẽ bỏ qua | Công cụ ưu tiên xuất số hơn bảo toàn hợp đồng | Dừng báo cáo khi dữ liệu hợp đồng sai, sửa nguồn rồi chạy lại |
| Nhóm chọn đúng đường nhưng không hiểu mục tiêu | Thước đo chỉ đo hành động cuối | Thêm câu hỏi/transfer phù hợp, không coi đúng đường là hiểu |
| “Không có lỗi” sau một lượt | Suy rộng từ mẫu nhỏ hoặc không có cơ hội | Nêu số cơ hội, điều kiện đã thử và phạm vi chưa biết |

Một hàng trong bảng là hướng điều tra, không phải công thức chẩn đoán tất cả tình huống. Ví dụ, B luôn thử sau A chỉ là rủi ro ảnh hưởng thứ tự; muốn biết nó tác động bao nhiêu phải có thiết kế và dữ liệu phù hợp, không thể sửa bằng một phép trừ tự phát.

## Bài thực hành

Mỗi bài dưới độc lập. Không cộng sửa đổi của bài trước vào bài sau trừ khi đề nói rõ. Có thể nối các assertion vào cuối chương trình mẫu; không cần engine hoặc dữ liệu thật.

### Bài 1 — Tách quan sát khỏi kết luận

Một ghi chú tổng hợp viết:

> “Người chơi không chú ý nên biển không có tác dụng; cần làm chữ nhấp nháy.”

Dữ kiện thực có: tại mốc 4 giây, robot vào nhánh phải; tại mốc 7 giây quay lại. Không có dữ liệu ánh mắt, âm thanh hay lời giải thích.

Yêu cầu:

1. Viết một câu quan sát không suy tâm trí.
2. Liệt kê ba giải thích cạnh tranh.
3. Đề xuất một thay đổi bố cục nhỏ, không dùng nhấp nháy.
4. Nêu một bằng chứng có thể bác bỏ giả thuyết của bạn.

### Bài 2 — Khoảng tạm dừng và biên

Một lượt có start = 0, end = 10.000 ms; hai pause [2.000,7.000) và [5.000,9.000).

Yêu cầu tính hợp pause, thời gian hoạt động ở end, thời gian hoạt động tại 5.000 ms, và xác định một gameplay event ở 2.000/9.000 ms có hợp lệ theo quy tắc pause không. Viết ít nhất bốn assertion dùng các hàm đã có.

Sau đó giải thích vì sao không được trừ thêm toàn bộ thời gian robot đứng yên để “loại nhiễu”.

### Bài 3 — Mẫu số thay đổi, đừng chỉ cập nhật phần trăm

Bắt đầu từ rows gốc. Thay riêng b8 thành một lượt timeout hợp lệ dài 30 giây, với fork ở 1 giây và choice không khớp ở 2 giây. Không đổi người, thiết bị hay profile.

Yêu cầu dự đoán rồi kiểm tra:

- counts.technical và counts.freshEligible.
- n, complete, timeout, stopped của B/bàn phím.
- firstWrong/choiceKnown của nhóm ấy.
- medianCompletedMs.

Vì sao median không đổi nhưng kết luận “B tốt hơn” vẫn không tự động mạnh hơn?

### Bài 4 — Công cụ kiểm tra được điều gì?

Tạo bản sao plan và đổi playerSpeed của B từ 3 thành 4. Chương trình phải từ chối theo hợp đồng nào?

Tiếp theo giả định manifest vẫn ghi 3 nhưng một script engine ngoài chương trình thực sự chạy B ở tốc độ 4. Bộ phân tích có phát hiện không? Viết hai bước kiểm tra bản dựng có thể làm trước nghiên cứu mà không cần người thử thật. Không khẳng định hash manifest tự chứng minh engine hành xử đúng.

### Bài 5 — Cặp đúng, suy luận sai

Tạo một mảng mới chỉ gồm bốn lượt returning được phép phân tích, cùng protocol/task/device/profile:

- p1: A 11 giây ở sequence 1, B 7 giây ở sequence 2.
- p2: B 9 giây ở sequence 1, A 10 giây ở sequence 2.

Tất cả complete, không hint, có fork và choice hợp lệ. Dùng summarize để kiểm tra và pairedDeltas trên allowed.

Yêu cầu:

1. Ghi hiệu số B−A và thứ tự cho từng người.
2. Tính median hai hiệu số.
3. Nêu vì sao không được nói “B làm mọi người nhanh hơn 2,5 giây”.
4. Thêm một lần A nữa cho p1; công cụ xử lý cặp p1 thế nào và vì sao?

### Bài 6 — Viết quyết định cho vòng sửa

Dùng bảng kết quả gốc, không sửa dữ liệu. Viết phiếu quyết định tối đa tám dòng gồm:

- Một phát biểu mô tả đúng.
- Một phát biểu không được phép từ dữ liệu này.
- Quyết định với candidate B.
- Hai kiểm tra kỹ thuật trước buổi thử.
- Một câu hỏi quan sát tiếp theo.
- Một điều kiện khiến bạn bỏ hoặc sửa B.
- Phạm vi dữ liệu/quyền dừng cần giữ.

Mục tiêu không phải viết câu “cần thêm dữ liệu” chung chung. Hãy nêu dữ liệu nào giúp phân biệt cơ chế nào.

<details>
<summary>Đáp án gợi ý và cách kiểm tra bài tập</summary>

### Đáp án bài 1

Quan sát phù hợp: “Trong dấu vết tổng hợp, robot vào nhánh phải tại 4 giây và quay lại tại 7 giây.” Nếu biết đó là lựa chọn đầu và nhiệm vụ tìm nước ở nhánh trái, có thể thêm hai điều ấy với nguồn dữ kiện; không tự thêm khi chưa được cung cấp.

Ba giải thích: người chơi chủ đích khám phá; biển nằm ngoài vùng đọc được; họ chưa hiểu mục tiêu hoặc ý nghĩa biển. Cũng có thể điều khiển/camera gây lệch.

Một thay đổi nhỏ: chuyển biển ra trước điểm phân nhánh, giữ nội dung/kích thước/đường. Không cần thêm hiệu ứng nhấp nháy và không được mặc định tăng kích thích là giải pháp.

Bằng chứng bác bỏ ví dụ: người chơi đọc lại đúng thông tin và nói rõ biết trạm nước ở nhánh trái nhưng chọn phải có chủ đích; khi ấy “không thấy biển” không giải thích hành động. Lời nói cũng cần được đặt cạnh hành vi và bối cảnh, không phải chân lý tuyệt đối.

### Đáp án bài 2

Hợp là [2.000,9.000), dài 7.000 ms. Hoạt động ở cuối là 3.000 ms. Tại 5.000 là 2.000 ms. Sự kiện đúng 2.000 nằm trong pause nên bị từ chối; sự kiện đúng 9.000 nằm ngoài pause nên không bị từ chối vì pause.

```javascript
const exercisePause = pauseUnion([
  { start: 2000, end: 7000 },
  { start: 5000, end: 9000 }
], 0, 10000);
eq(exercisePause, [{ start: 2000, end: 9000 }]);
eq(activeUntil(0, 10000, exercisePause), 3000);
eq(activeUntil(0, 5000, exercisePause), 2000);
eq(inPause(2000, exercisePause), true);
eq(inPause(9000, exercisePause), false);
```

Đứng yên có thể là đọc, cân nhắc hoặc chủ ý chờ. Tự trừ nó sẽ thay đổi thước đo sau khi nhìn hành vi và có thể loại đúng phần trải nghiệm đang muốn hiểu. Chỉ trừ theo định nghĩa trước và các mốc đủ tin cậy.

### Đáp án bài 3

```javascript
const exerciseRows = copy(rows);
const indexB8 = exerciseRows.findIndex(r => r.id === "b8");
exerciseRows[indexB8] = run(
  "b8", "B", "keyboard", "timeout", 30, true
);
const exerciseReport = summarize(exerciseRows, plan);
const exerciseGroup = exerciseReport.groups.find(
  g => g.variant === "B" && g.device === "keyboard"
);
eq(exerciseReport.counts.technical, 0);
eq(exerciseReport.counts.freshEligible, 16);
eq([
  exerciseGroup.n, exerciseGroup.complete,
  exerciseGroup.timeout, exerciseGroup.stopped
], [4, 2, 1, 1]);
eq([exerciseGroup.firstWrong, exerciseGroup.choiceKnown], [2, 4]);
eq(exerciseGroup.medianCompletedMs, 10000);
```

Hai lượt complete vẫn là 9 và 11 giây, median 10 giây. Nhưng nhóm nay có thêm một lượt chưa hoàn thành trong cửa sổ và thêm lựa chọn đầu không khớp. Việc sửa một lỗi dữ liệu thành một lượt hợp lệ làm mẫu số và phân bố kết quả khác; không thể coi median bất biến là bằng chứng toàn bộ trải nghiệm bất biến. Đây vẫn là dữ liệu tổng hợp, không phải quan sát người thật.

### Đáp án bài 4

validatePlan phát hiện có hai trường nội dung thay đổi ngoài layoutRev: signPosition và playerSpeed. Nó từ chối vì câu hỏi đã khai báo chỉ thay signPosition. Đây không phải tuyên bố rằng mọi nghiên cứu phải chỉ có một biến; chỉ là hợp đồng vòng minh họa.

Nếu engine chạy khác manifest, chương trình không có dữ liệu để biết. Hai bước kiểm tra có thể là:

- Gắn manifest vào đúng artifact/bản dựng, kiểm tra revision và cấu hình được load ở runtime, không chỉ tên tệp.
- Chạy smoke test đo dịch chuyển trong số tick cố định, kiểm tra collider, camera và ảnh/font ở profile liên quan; so với hợp đồng dự án.

Kiểm thử dịch chuyển trong engine vẫn không chứng minh người chơi thấy biển, nhưng giúp loại một nhiễu kỹ thuật đã biết.

### Đáp án bài 5

```javascript
function returning(id, person, variant, seconds, sequence) {
  return {
    ...run(id, variant, "pad", "complete", seconds, false),
    person, exposure: "returning", sequence
  };
}
const exercisePairs = [
  returning("p1-A", "p1", "A", 11, 1),
  returning("p1-B", "p1", "B", 7, 2),
  returning("p2-B", "p2", "B", 9, 1),
  returning("p2-A", "p2", "A", 10, 2)
];
const derivedPairs = summarize(exercisePairs, plan).allowed;
eq(pairedDeltas(derivedPairs), [
  { person: "p1", order: "AB", deltaMs: -4000 },
  { person: "p2", order: "BA", deltaMs: -1000 }
]);
eq(median(pairedDeltas(derivedPairs).map(p => p.deltaMs)), -2500);

const ambiguousPairs = summarize([
  ...exercisePairs, returning("p1-A-extra", "p1", "A", 13, 3)
], plan).allowed;
eq(pairedDeltas(ambiguousPairs), [
  { person: "p2", order: "BA", deltaMs: -1000 }
]);
```

p1 có thứ tự AB, hiệu số −4.000 ms; p2 BA, −1.000 ms; median hai hiệu số là −2.500 ms. Có thứ tự hai chiều không xóa trí nhớ, chênh lệch cá nhân hay các nhiễu khác; hai cặp tổng hợp không đại diện cho mọi người. Hàm không chọn một trong hai A của p1 vì như thế có thể tạo lựa chọn thuận kết quả; cần quy tắc trước và phạm vi phân tích rõ.

### Đáp án bài 6

Một phiếu có thể viết:

1. Trong fixture, B/tay cầm có 3/4 lượt complete và median người complete 10 giây; A là 2/4 và 15 giây.
2. Không được suy rằng người thật đọc biển B tốt hơn hoặc B tạo tác động nhân quả.
3. Giữ B làm candidate, chưa thay baseline vì chưa có bằng chứng người thật và còn lỗi kỹ thuật/đầu cuối cần hiểu.
4. Kiểm tra đường/va chạm/tương tác trạm nước; kiểm tra biển ở camera, font lớn và thiết bị mục tiêu.
5. Quan sát lượt đầu phù hợp nhiệm vụ, rồi hỏi trung lập về dự định khi chọn nhánh để phân biệt hiểu mục tiêu với khám phá.
6. Bỏ hoặc sửa B nếu che lối phụ, chặn tương tác hoặc thêm trở ngại ở cấu hình hỗ trợ.
7. Giữ phạm vi dữ liệu đã đồng ý và quyền nghỉ/dừng; không biến dừng thành thất bại kỹ năng.
8. Báo nhóm/điều kiện chưa thử và tách lượt đã biết đường.

Có nhiều quyết định hợp lý khác. Điều bắt buộc là không dùng số tổng hợp để giả vờ đã tổ chức nghiên cứu hoặc bảo đảm cải thiện.

</details>

## Câu hỏi tự kiểm tra

Trước khi đem candidate ra quan sát thật, tự trả lời:

1. Một đồ thị chứng minh đi tới đích được khác gì việc người chơi hiểu đường?
2. Một người nhanh hơn ở B sau khi đã chơi A cho biết điều gì và không cho biết điều gì?
3. Vì sao median complete phải đặt cạnh các kết quả không hoàn thành?
4. Tại sao dừng nhiệm vụ và rút quyền dùng dữ liệu không cùng một trạng thái?
5. Vì sao một sự kiện thiếu choice phải là chưa biết, không phải lựa chọn đúng?
6. Manifest khác đúng một trường có bảo đảm chỉ một khác biệt trong engine không?
7. Khi nào sửa nhiều yếu tố trong một vòng là chấp nhận được?
8. Phát hiện quan trọng nào sẽ khiến bạn bác bỏ bản sửa mình thích?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Đồ thị chỉ chứng minh tồn tại đường/trạng thái hợp lệ trong mô hình. Người chơi còn phải nhận ra thông tin, hiểu nhiệm vụ và điều khiển được trong bản dựng thật; đi được về mặt hình thức không chứng minh hiểu đường.
2. Ta mô tả được hiệu số của đúng cặp và thứ tự AB. Không tách được hiệu ứng bố cục khỏi nhớ đường, quen điều khiển hay các khác biệt điều kiện chỉ bằng việc thấy lượt B nhanh hơn; đảo thứ tự cũng không tự xóa trí nhớ.
3. Median complete chỉ mô tả những lượt đã hoàn thành. Nếu bản sửa làm nhiều người dừng hoặc timeout hơn, nhóm còn hoàn thành có thể nhanh hơn nhưng trải nghiệm chung tệ hơn; phải báo mẫu số, đầu cuối và gợi ý cạnh nhau.
4. Dừng nhiệm vụ kết thúc hoạt động; dữ liệu cũ có thể còn được dùng nếu quyền vẫn có hiệu lực. Rút quyền dùng dữ liệu thay đổi cổng xử lý/chia sẻ theo phạm vi đã rút; lọc trong RAM không xóa video, bản sao hoặc kho ngoài chương trình.
5. Thiếu choice nghĩa là chưa có bằng chứng về lựa chọn, không phải bằng chứng chọn đúng. Giữ null và mẫu số choiceKnown giúp tránh làm tỉ lệ đẹp giả khi log mất hoặc chưa có cơ hội.
6. Không. Manifest chỉ kiểm tra các trường đã khai báo; script, collider, font hay cấu hình thực nạp có thể khác. Cần gắn artifact với revision và chạy ca kiểm tra runtime thích hợp trước khi diễn giải số liệu.
7. Có thể sửa một gói khi cần giải quyết lỗi phụ thuộc hoặc tạo bản sử dụng được. Phải khai báo đúng gói can thiệp, hồi quy phần liên quan và không gán tác dụng riêng cho một thành phần chưa được tách.
8. Ví dụ B chặn tương tác, che lối phụ, gây trở ngại ở chữ lớn, hoặc người chơi đọc đúng biển mà vẫn không hiểu mục tiêu đều có thể bác bỏ giả thuyết/bản sửa. Quyết định phải theo hậu quả và bằng chứng đã định, không theo sở thích hay chỉ median thuận lợi.

</details>

## Checklist nghiệm thu

Trước một vòng cải tiến, xác minh từng điều kiện sau:

- [ ] Câu hỏi thiết kế có nhiệm vụ và điểm quyết định cụ thể.
- [ ] Ghi chú tách quan sát, lời nói, diễn giải và đề xuất.
- [ ] Có giả thuyết cạnh tranh và điều có thể bác bỏ.
- [ ] Phạm vi ghi/sử dụng dữ liệu và quyền dừng được giải thích dễ dùng.
- [ ] Candidate, baseline, nhiệm vụ và giao thức có định danh không mơ hồ.
- [ ] Chênh lệch điều kiện đã khai báo, kiểm tra build không chỉ dựa vào nhãn.
- [ ] Lượt đầu, lượt quay lại, thiết bị và hỗ trợ liên quan không bị trộn vô ý.
- [ ] Đồng hồ, pause và kết quả đầu cuối có hợp đồng nhất quán.
- [ ] Báo cả mẫu số, gợi ý, tự dừng, timeout, lỗi kỹ thuật và thiếu cơ hội.
- [ ] Hồi quy đường đi, tương tác, checkpoint, camera/chữ và dữ liệu được chọn theo phụ thuộc.
- [ ] Quyết định nói rõ giữ/sửa/bỏ/chưa biết cùng bước học tiếp theo.
- [ ] Không mô tả kiểm thử mã hoặc dữ liệu tổng hợp như bằng chứng người chơi thực tế.

Vòng cải tiến có giá trị khi bản sửa gắn được với một vấn đề quan sát, có điều kiện kiểm tra lại và sẵn sàng bị bác bỏ. Không phải mọi câu hỏi thiết kế đều cần một thống kê phức tạp, nhưng mọi kết luận đều cần đúng phạm vi bằng chứng.

## Tài liệu tham khảo

Các nguồn gốc sau đã được đối chiếu khi soạn. Chúng hỗ trợ phương pháp hoặc API được nêu, không xác nhận các con số, ngưỡng, bộ dữ liệu hay quyết định nhà kính của bài. Các nguồn GOV.UK mô tả thực hành của họ; không tự động là quy định pháp lý cho mọi dự án.

1. [Games User Research — Choose the right playtest method](https://gamesuserresearch.com/choose-the-right-playtest-method/): chọn phương pháp từ câu hỏi đo lường/tìm hiểu, tránh dùng một loại dữ liệu để trả lời mọi câu hỏi.
2. [GOV.UK — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): giải thích hoạt động, phạm vi dữ liệu, tự nguyện và quyền dừng/rút.
3. [GOV.UK — Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session): phân biệt điều quan sát với diễn giải và chuyển phát hiện thành hành động.
4. [GOV.UK — Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy): giảm dữ liệu, giới hạn truy cập và cẩn trọng khi chia sẻ đầu ra.
5. [NIST/SEMATECH — Analysis of paired observations](https://www.itl.nist.gov/div898/handbook/prc/section3/prc311.htm): quan hệ ghép cặp và hiệu số theo cặp; bài không triển khai kiểm định t hay tuyên bố suy luận thống kê.
6. [Godot 4.5 — Time](https://docs.godotengine.org/en/4.5/classes/class_time.html): đồng hồ đơn điệu cho khoảng thời gian; cần tích hợp và kiểm tra riêng ở bản engine thực tế.

7. [Games User Research — Running a games user research study](https://gamesuserresearch.com/running-a-games-user-research-study/): cấu trúc điều phối, nhiệm vụ không dẫn dắt và câu hỏi trung lập trong chơi thử.
8. [GOV.UK — Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions): ghi chú theo quan sát và phạm vi sử dụng tư liệu ghi lại.
9. [W3C WAI — Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/): giới hạn suy rộng từ từng người và quan hệ giữa kiểm tra kỹ thuật với quan sát; nguồn này có phạm vi web, không chứng nhận trò chơi.
