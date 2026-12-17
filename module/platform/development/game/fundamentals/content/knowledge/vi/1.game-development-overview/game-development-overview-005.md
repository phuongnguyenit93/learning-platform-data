# Phân biệt nguyên mẫu, bản thử nghiệm và sản phẩm hoàn chỉnh

> **Trọng tâm bài học:** Phân biệt nguyên mẫu, bản thử nghiệm và sản phẩm hoàn chỉnh bằng mục đích, phạm vi cam kết và bằng chứng của đúng bản dựng, không bằng vẻ đẹp hay số màn chơi. **Nguyên tắc cốt lõi:** Chỉ kết luận trong giới hạn phép thử; một bản dựng chỉ đủ điều kiện phát hành khi những cam kết và tiêu chí bắt buộc của chính nó đã được nghiệm thu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại một bản dựng dựa trên câu hỏi cần kiểm chứng và người sẽ sử dụng nó.
- Phân biệt việc chứng minh một cơ chế có triển vọng với việc chứng minh một sản phẩm sẵn sàng phát hành.
- Viết phạm vi, điều kiện vào và điều kiện ra cho một đợt thử nghiệm.
- Chỉ ra bằng chứng còn thiếu trước khi chuyển từ nguyên mẫu sang bản thử nghiệm hoặc sản phẩm phát hành.

## 1. Bốn câu hỏi để nhận diện một bản dựng

Một trò chơi có thể chạy được mà vẫn chỉ là nguyên mẫu. Một bản có hình ảnh đẹp vẫn có thể chưa đủ ổn định để đưa cho người chơi bên ngoài. Ngược lại, một game rất nhỏ với vài màn chơi có thể là sản phẩm hoàn chỉnh nếu nó thực hiện đầy đủ lời hứa đã công bố và người chơi sử dụng được từ đầu đến cuối.

Điểm phân biệt không nằm chủ yếu ở số dòng mã, dung lượng tải về hay vẻ ngoài. Nó nằm ở **mục đích của bản dựng, phạm vi cam kết, bằng chứng đã có và rủi ro còn được chấp nhận**. Bài học này dùng ba nhóm để ra quyết định trong một dự án game; đây là cách phân loại phục vụ làm việc, không phải hệ tên gọi bắt buộc cho mọi studio.

**Bản dựng (build)** là một phiên bản có thể chạy hoặc được phân phối để chạy, được tạo từ mã nguồn, tài nguyên và cấu hình xác định. Một dự án trong editor và một gói người chơi tải về có thể dùng cùng mã nguồn nhưng không phải cùng đối tượng kiểm thử: gói phân phối còn có bước cài đặt, quyền truy cập, đường dẫn tài nguyên và môi trường chạy thực tế.

Trước khi gắn nhãn cho build, trả lời bốn câu hỏi:

| Câu hỏi | Điều cần ghi rõ | Ví dụ |
| --- | --- | --- |
| Bản này tồn tại để làm gì? | Quyết định hoặc giả thuyết cần kiểm chứng | Người mới có nhận ra mục tiêu thu thập sao không? |
| Ai được dùng nó? | Nhóm người chơi, thiết bị và điều kiện hỗ trợ | Năm người thử nội bộ, có người quan sát |
| Điều gì được phép chưa hoàn thiện? | Giới hạn được thông báo trước | Đồ họa hình khối; chỉ một màn; không lưu tiến độ |
| Bằng chứng nào cho phép đi tiếp? | Kết quả đo, quan sát và điều kiện nghiệm thu | Người chơi tự bắt đầu được; không mắc kẹt trong luồng chính |

Một nhãn như `beta` mà không trả lời được bốn câu hỏi này rất dễ gây hiểu nhầm. Cũng không nên mô tả tiến độ bằng “đã xong 80%” nếu chưa biết 20% còn lại chứa những rủi ro gì: một lỗi mất dữ liệu lưu có thể quan trọng hơn hàng chục hiệu ứng còn thiếu.

## 2. Nguyên mẫu: xây để học và ra quyết định

### 2.1. Mục đích và sản phẩm đầu ra

**Nguyên mẫu (prototype)** là cách hiện thực hóa đủ một phần ý tưởng để kiểm chứng một hoặc một nhóm giả thuyết có liên hệ. Đầu ra quan trọng không chỉ là một game chạy được mà là **điều nhóm đã học được và quyết định tiếp theo**.

Ví dụ:

- Nguyên mẫu luật chơi bằng giấy kiểm tra việc chọn đường có tạo quyết định thú vị hay chỉ có một lựa chọn hiển nhiên.
- Nguyên mẫu điều khiển dùng nhân vật hình chữ nhật kiểm tra cảm giác tăng tốc, dừng và quay đầu.
- Nguyên mẫu kỹ thuật kiểm tra cách hiển thị một số lượng đối tượng đã định trên cấu hình mục tiêu.
- Nguyên mẫu âm thanh kiểm tra người chơi có nhận biết việc nhặt vật phẩm mà không nhìn vào bộ đếm.

Mỗi nguyên mẫu phải giữ lại những yếu tố cần cho câu hỏi. Nếu đang kiểm tra cảm giác nhảy, độ trễ nhập liệu, camera và va chạm có thể quan trọng hơn giao diện cài đặt. Nếu đang kiểm tra khả năng đọc đường đi, không thể bỏ hết tín hiệu thị giác rồi kết luận người chơi không hiểu thiết kế màn chơi.

### 2.2. Độ hoàn thiện có chọn lọc

Nguyên mẫu không đồng nghĩa với làm cẩu thả mọi thứ. Nó chấp nhận **độ hoàn thiện không đồng đều có chủ đích**:

- Cơ chế cần kiểm chứng phải đủ chính xác để kết quả quan sát có ý nghĩa.
- Những phần không liên quan có thể đơn giản hóa, thay bằng dữ liệu giả hoặc thao tác thủ công.
- Phần thay thế phải được ghi lại, để người xem không hiểu nó là tính năng đã có thật.

Ví dụ một nguyên mẫu nhiều người chơi dùng hai nhân vật điều khiển trên cùng máy có thể kiểm tra luật phối hợp. Nó **không** chứng minh đồng bộ mạng, độ trễ hay khả năng chịu tải máy chủ đã đạt yêu cầu.

### 2.3. Khi nào nguyên mẫu thành công?

Nguyên mẫu có thể thành công dù ý tưởng bị loại bỏ. Nếu nhóm phát hiện sớm rằng điều khiển cảm ứng không phù hợp với trải nghiệm cần đạt, việc dừng hoặc đổi hướng có thể là kết quả tốt hơn tiếp tục sản xuất tài nguyên đắt tiền.

Một báo cáo nguyên mẫu nên có:

1. Giả thuyết và giới hạn của phép thử.
2. Bản dựng hoặc vật liệu đã dùng để thử.
3. Quan sát, dữ liệu và những yếu tố gây nhiễu.
4. Quyết định: giữ ý tưởng, điều chỉnh, làm phép thử khác hoặc dừng.
5. Những điều chưa thể kết luận.

Không mặc định mã nguyên mẫu phải bỏ đi. Có nguyên mẫu dùng để bỏ sau khi học, cũng có phần được phát triển tiếp. Việc giữ lại cần dựa trên khả năng bảo trì, kiểm thử, cấu trúc dữ liệu và mức độ phù hợp với sản phẩm, không chỉ dựa vào việc “nó đang chạy”.

## 3. Bản thử nghiệm: xây để kiểm tra với điều kiện xác định

**Bản thử nghiệm (test build)** là bản được chuẩn bị cho một hoạt động thử có mục tiêu, đối tượng và cách thu nhận kết quả rõ ràng. Nó có thể vẫn thiếu nội dung hoặc còn lỗi đã biết, nhưng cần đủ ổn định và đủ hướng dẫn để người thử thực hiện được phần việc dự kiến.

Trong cách phân loại của bài này, nhóm “bản thử nghiệm” nhấn mạnh giai đoạn đánh giá một trải nghiệm đã được tích hợp tương đối, thay vì chỉ một phép thử ý tưởng. Tuy vậy, **nguyên mẫu cũng có thể được đem đi thử nghiệm**. Hai cách gọi không loại trừ nhau tuyệt đối: một tên nói về mục đích học, tên còn lại có thể nói về cách phân phối và tổ chức phép thử.

### 3.1. Thử điều gì?

| Hoạt động | Câu hỏi chủ yếu | Bằng chứng phù hợp |
| --- | --- | --- |
| Chơi thử trải nghiệm (playtest) | Người chơi hiểu, quyết định và cảm nhận như thế nào? | Quan sát, hành vi trong phiên, phỏng vấn sau chơi |
| Kiểm thử chức năng | Luật và hệ thống có thực hiện đúng đặc tả không? | Ca thử có đầu vào, kết quả mong đợi và kết quả thực tế |
| Kiểm thử tương thích, hiệu năng | Bản dựng chạy thế nào trên cấu hình đã xác định? | Cấu hình, phiên bản build, số liệu đo và bước tái hiện |
| Kiểm thử vận hành nếu có dịch vụ | Kết nối, cập nhật và khôi phục hoạt động ra sao? | Kịch bản gián đoạn và kết quả phục hồi |

Một phiên chơi thử có thể phát hiện lỗi chức năng, nhưng “người chơi thấy vui” không thay thế việc kiểm tra lưu game. Tương tự, “không gặp crash trong phiên này” không chứng minh trải nghiệm dễ hiểu hoặc game không còn lỗi.

### 3.2. Gói bàn giao tối thiểu cho người thử

Một gói thử hữu ích nên nêu:

- Mã build, nền tảng và cấu hình đã được nhóm kiểm tra trước.
- Cách mở game, thao tác chính, cách thoát và mục đích phiên thử.
- Nội dung cần thử, nội dung chưa có và lỗi đã biết có thể ảnh hưởng phép thử.
- Cách báo lỗi: đang làm gì, mong đợi gì, thực tế xảy ra gì, cách tái hiện nếu biết.
- Loại dữ liệu được ghi nhận; chỉ thu thập dữ liệu cần thiết và thông báo phù hợp với hoạt động thử.

Không hướng dẫn trước đáp án của một phép thử khả năng tự khám phá. Nếu cần biết người mới có tìm ra mục tiêu không, người quan sát phải tránh chỉ ngay vị trí mục tiêu. Nếu buộc phải hỗ trợ, ghi lại thời điểm và nội dung trợ giúp thay vì tính phiên đó như một lần tự hoàn thành.

Nền tảng có thể cung cấp kênh thử riêng với sản phẩm chính. Chẳng hạn, tài liệu [Steam Playtest](https://partner.steamgames.com/doc/features/playtest) mô tả một ứng dụng thử gắn với nhưng tách khỏi game chính. Điều này minh họa việc **tổ chức quyền truy cập thử nghiệm** không đồng nghĩa với tuyên bố game đã hoàn chỉnh.

### 3.3. Alpha, beta không phải bằng chứng tự thân

Nhiều nhóm dùng `alpha` cho giai đoạn còn tích hợp tính năng và `beta` cho giai đoạn tập trung ổn định, cân bằng hoặc kiểm tra rộng hơn. Nhưng nội hàm cụ thể thay đổi theo dự án. Cần ghi định nghĩa của nhóm, ví dụ:

- `alpha nội bộ`: luồng chơi chính chạy đầu-cuối; còn cho phép thay đổi cơ chế; chỉ nhóm phát triển dùng.
- `beta kín`: phạm vi tính năng của đợt phát hành đã chốt; người thử ngoài nhóm được tham gia; tập trung lỗi và trải nghiệm trên cấu hình mục tiêu.

Đây là **quy ước ví dụ**, không phải tiêu chuẩn chung. Đổi tên file từ `prototype` thành `beta` không bổ sung bất kỳ bằng chứng chất lượng nào.

## 4. Sản phẩm hoàn chỉnh: thực hiện một cam kết đã xác định

**Sản phẩm hoàn chỉnh cho một lần phát hành** là phiên bản đáp ứng phạm vi và tiêu chí chất lượng mà nhóm đã chốt cho người chơi, trên nền tảng đã công bố, với khả năng phân phối và hỗ trợ tương ứng.

“Hoàn chỉnh” không có nghĩa là có mọi ý tưởng từng xuất hiện trong danh sách mong muốn. Nó cũng không có nghĩa là không còn bất kỳ lỗi nào hoặc sẽ không được cập nhật nữa. Cần phân biệt:

- **Hoàn tất phạm vi:** nội dung và tính năng đã cam kết hiện diện, hoặc cam kết đã được điều chỉnh minh bạch trước khi bàn giao.
- **Đạt chất lượng chấp nhận:** các tiêu chí bắt buộc được kiểm tra; rủi ro còn lại được đánh giá và có người chịu trách nhiệm quyết định.
- **Sẵn sàng sử dụng:** người chơi tải hoặc cài được, bắt đầu được, nhận được trải nghiệm đã mô tả và thoát hoặc quay lại được như thiết kế.
- **Sẵn sàng vận hành:** nhóm biết build nào đang phân phối, nhận báo lỗi ở đâu và xử lý sự cố thế nào.

Một game một màn chơi có thể hoàn chỉnh nếu nó được thiết kế và giới thiệu đúng là trải nghiệm một màn. Ngược lại, game có nhiều màn vẫn chưa sẵn sàng nếu mở từ bản cài sạch bị thiếu tài nguyên hoặc chức năng lưu đã hứa thường xuyên làm mất tiến độ.

### 4.1. Kiểm tra ở ranh giới sản phẩm, không chỉ trong editor

Đối tượng nghiệm thu phải là **đúng gói sẽ phân phối**, với cấu hình phân phối tương ứng. Cần kiểm tra đường đi của người chơi từ khởi chạy đến kết thúc, thay vì chỉ mở từng cảnh riêng trong môi trường phát triển.

Những phần cần xem xét tùy phạm vi gồm:

- Cài đặt, khởi chạy, nhập liệu, giao diện và thông báo lỗi.
- Tiến trình bắt đầu, chơi, thắng hoặc thua, chơi lại và thoát.
- Lưu, tải và cập nhật dữ liệu nếu sản phẩm có hứa các chức năng này.
- Hình ảnh, âm thanh, quyền sử dụng tài nguyên và phần ghi công phù hợp.
- Cấu hình hỗ trợ và hạn chế đã công bố; dịch vụ mạng nếu thực sự có trong sản phẩm.

Khi phát hành qua một cửa hàng, tiêu chí nội bộ còn phải được đối chiếu với quy trình nền tảng. Ví dụ, [Steamworks Review Process](https://partner.steamgames.com/doc/store/review_process) tách việc xét duyệt trang cửa hàng và bản dựng. Được xét duyệt không thay thế phép thử trải nghiệm, còn “chạy tốt trên máy lập trình viên” cũng không tự đáp ứng quy trình phát hành.

### 4.2. Lỗi tồn đọng phải được phân loại theo ảnh hưởng

Đừng dùng cùng một ngưỡng chấp nhận cho mọi lỗi:

- Lỗi chặn luồng chơi chính hoặc gây mất dữ liệu lưu cần được xử lý như rủi ro nghiêm trọng.
- Lỗi ảnh hưởng một thiết bị đã công bố hỗ trợ không thể bị bỏ qua chỉ vì nhóm chưa sở hữu thiết bị đó.
- Một lỗi căn chỉnh chữ nhỏ có thể được chấp nhận tạm thời nếu nó không che thông tin quan trọng, không vi phạm tiêu chí phát hành và đã có quyết định rõ ràng.

Các ví dụ trên định hướng đánh giá, không phải một bảng mức lỗi áp dụng cho mọi game. Mức ưu tiên phải dựa vào khả năng xảy ra, mức ảnh hưởng, khả năng phục hồi và phạm vi người chơi bị tác động.

## 5. Bảng đối chiếu nhanh

| Tiêu chí | Nguyên mẫu | Bản thử nghiệm | Sản phẩm hoàn chỉnh cho lần phát hành |
| --- | --- | --- | --- |
| Mục đích chính | Học và loại bỏ bất định | Kiểm chứng trải nghiệm hoặc chất lượng trong điều kiện xác định | Bàn giao trải nghiệm đã cam kết |
| Câu hỏi điển hình | Cơ chế này có đáng phát triển không? | Người chơi và hệ thống gặp vấn đề gì? | Người chơi mục tiêu có sử dụng trọn vẹn được không? |
| Phạm vi | Hẹp theo giả thuyết | Theo kế hoạch thử, có thể là một phần game | Theo phạm vi phát hành đã chốt |
| Người dùng | Nhóm phát triển hoặc nhóm thử phù hợp | Người thử với điều kiện truy cập rõ ràng | Người chơi thuộc đối tượng công bố |
| Độ hoàn thiện | Có chọn lọc theo phép thử | Đủ để tạo kết quả thử có ý nghĩa | Đạt tiêu chí sản phẩm và nền tảng liên quan |
| Lỗi có thể chấp nhận | Lỗi không làm sai kết luận; phải biết giới hạn | Lỗi không chặn mục tiêu phép thử; phải công bố lỗi liên quan | Lỗi tồn đọng qua quyết định chấp nhận rủi ro; không phá tiêu chí bắt buộc |
| Bằng chứng cần có | Quan sát gắn với giả thuyết | Kết quả ca thử, phản hồi, đo lường có mã build | Bộ nghiệm thu, bằng chứng trên gói phát hành và kế hoạch hỗ trợ |
| Kết quả tiếp theo | Dừng, điều chỉnh hoặc đầu tư tiếp | Sửa, cân bằng, mở rộng thử hoặc tạo ứng viên phát hành | Phân phối và theo dõi chất lượng sau phát hành |

Một bản có thể giữ nhiều nhãn theo các trục khác nhau, chẳng hạn “vertical slice dùng làm bản thử nghiệm kín”. Khi báo cáo, hãy ghi cả mục đích và mức sẵn sàng, thay vì cố ép mọi bản vào một thang tuyến tính duy nhất.

## 6. Những tên gọi gần nhau nhưng không đồng nghĩa

### 6.1. Proof of concept và prototype

**Proof of concept (PoC)** thường tập trung chứng minh một khả năng hay hướng giải pháp khả thi. Prototype thường giúp quan sát cách một ý tưởng hoạt động khi được hiện thực hóa. Ranh giới có thể chồng lấn.

Ví dụ, hiển thị được dữ liệu địa hình từ một định dạng mới là bằng chứng kỹ thuật hẹp. Nó chưa chứng minh người chơi thấy đường đi dễ đọc hoặc camera của game dễ điều khiển. Hãy ghi kết luận đúng độ rộng của phép thử.

### 6.2. Vertical slice

**Vertical slice** có thể hiểu là một phần chơi đại diện được tích hợp đủ các mặt liên quan để nhóm đánh giá trải nghiệm và cách sản xuất ở mức chất lượng hướng tới. Nó chú trọng **độ sâu của một phần đại diện**, không phải hoàn thành mọi nội dung.

Một màn ngắn với điều khiển, hình ảnh, âm thanh và giao diện nhất quán có thể là vertical slice. Mười màn chỉ có hình khối vẫn có ích để thử bố cục, nhưng không tự chứng minh nhóm đã làm chủ toàn bộ chuỗi sản xuất tài nguyên hoàn thiện. Unity Learn đưa vertical slice vào nội dung lập kế hoạch mốc trong [Milestones](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/milestones); trong dự án cụ thể, nhóm vẫn phải định nghĩa phần nào là đại diện và chất lượng nào cần đạt.

### 6.3. Demo, MVP và release candidate

- **Demo:** phần trải nghiệm chọn để giới thiệu cho một đối tượng. Một demo có thể rất trau chuốt nhưng bỏ qua cài đặt, nội dung hoặc hệ thống còn lại. Chất lượng demo không đủ để suy ra toàn bộ sản phẩm đã xong.
- **Minimum viable product (MVP):** phạm vi nhỏ nhất đủ cung cấp giá trị cho đối tượng đã chọn và kiểm chứng giả thuyết sản phẩm tương ứng. MVP không phải quyền bỏ qua độ ổn định và tính trung thực của lời hứa.
- **Release candidate (RC):** ứng viên được đề xuất làm bản phát hành, còn phải qua gate nghiệm thu đã chốt. Nếu phát hiện lỗi chặn, nhóm sửa và tạo ứng viên mới; chữ `RC` không tự biến bản đó thành bản đạt chuẩn.

Đừng dùng tên phiên bản như thước đo phần trăm: `0.9` không bảo đảm “xong 90%”, và `1.0` không phải phép kiểm tra chất lượng.

## 7. Chuyển giai đoạn bằng bằng chứng

Quy trình hợp lý có vòng quay lại, không phải cứ đi qua đủ tên mốc là được phát hành:

```mermaid
flowchart TD
    A["Xác định giả thuyết và rủi ro"] --> B["Tạo nguyên mẫu có phạm vi hẹp"]
    B --> C["Quan sát và ghi bằng chứng"]
    C --> D{"Có cơ sở đầu tư tiếp?"}
    D -->|"Chưa rõ"| A
    D -->|"Không"| E["Dừng hoặc đổi hướng"]
    D -->|"Có"| F["Tích hợp và chuẩn bị bản thử nghiệm"]
    F --> G["Chạy kế hoạch thử trên build xác định"]
    G --> H{"Đạt gate phát hành?"}
    H -->|"Chưa đạt"| I["Sửa lỗi hoặc điều chỉnh phạm vi minh bạch"]
    I --> F
    H -->|"Đạt"| J["Chốt gói phát hành và hỗ trợ"]
```

**Điều kiện vào** cho một đợt thử bảo đảm phép thử có thể diễn ra: build mở được, người thử có quyền truy cập, nhiệm vụ đủ rõ và lỗi đã biết không chặn nhiệm vụ đó.

**Điều kiện ra** quy định kết quả cần có để quyết định: ca thử bắt buộc hoàn thành, lỗi chặn đã được giải quyết và bằng chứng gắn với đúng build. Không đặt điều kiện ra là “đã tổ chức buổi thử” vì một buổi thử có thể kết thúc mà chưa trả lời được câu hỏi.

Tách ba quyết định vốn dễ bị gộp:

1. **Thiết kế đáng tiếp tục không?** Cần bằng chứng về cơ chế, người chơi và mục tiêu trải nghiệm.
2. **Nhóm có thể sản xuất phần còn lại không?** Cần bằng chứng về tích hợp, chi phí và quy trình tạo nội dung.
3. **Build này đủ điều kiện phân phối không?** Cần bằng chứng nghiệm thu và sẵn sàng vận hành.

Một video đẹp thường không trả lời đủ cả ba.

## 8. Sản phẩm mẫu: hồ sơ phân loại game 2D “Bắt Sao”

Đây là tình huống học tập giả định. Các số lượng và tiêu chí dưới đây là lựa chọn của dự án minh họa, không phải chuẩn ngành hay kết quả khảo sát thực tế.

### 8.1. Chốt trải nghiệm và phạm vi trước

“Bắt Sao” là game chơi đơn trên máy tính, dùng bàn phím để điều khiển nhân vật nhặt sao. Một lượt có sáu sao và thời lượng 60 giây. Người chơi thắng nếu thu đủ sáu sao trong thời gian hợp lệ; nếu hết giờ mà chưa đủ thì thua.

Phạm vi dự kiến của lần phát hành nhỏ:

- Ba màn độc lập, mỗi màn dùng cùng luật lượt chơi.
- Có hướng dẫn điều khiển, bắt đầu, tạm dừng, kết quả, chơi lại và thoát.
- Có bật/tắt âm thanh và nhớ tùy chọn đó khi mở lại.
- Không có tài khoản, bảng xếp hạng trực tuyến hoặc lưu tiến độ giữa màn. Việc không có các chức năng này được mô tả rõ, không quảng cáo như thể đã có.

Nhóm thống nhất thời gian chỉ chạy ở trạng thái đang chơi. Tạm dừng và mất focus cửa sổ đều dừng đồng hồ. Sao cuối được tính nếu sự kiện nhặt có thời điểm nhỏ hơn 60 giây; sự kiện từ mốc 60 giây trở đi không được tính vào lượt đã kết thúc. Quy tắc biên phải được xác định trước khi viết ca thử, thay vì để kết quả phụ thuộc tình cờ vào thứ tự cập nhật.

### 8.2. Thẻ nguyên mẫu P-01

| Trường | Nội dung |
| --- | --- |
| Câu hỏi | Người mới có hiểu mục tiêu và phân biệt đường đi tới sao hay không? |
| Phạm vi có | Một màn, hình khối đơn giản, di chuyển, nhặt sao, đồng hồ và kết quả |
| Cố ý chưa có | Mỹ thuật hoàn thiện, tùy chọn âm thanh và lưu tùy chọn |
| Cách thử | Năm người lần đầu chơi; quan sát không gợi ý mục tiêu trong phần đầu |
| Bằng chứng ghi | Thời điểm nhận ra mục tiêu, vị trí lạc hướng, câu hỏi và trợ giúp phát sinh |
| Quyết định dự kiến | Giữ hoặc thay tín hiệu mục tiêu trước khi sản xuất thêm màn |

Giả sử bốn người tự nhận ra mục tiêu, một người không thấy sao cuối vì sao trùng màu nền. Nhóm có cơ sở sửa tín hiệu thị giác và thử lại. Không được kết luận “80% mọi người chơi hiểu game” từ năm người được chọn thuận tiện; kết quả chỉ mô tả mẫu nhỏ trong điều kiện vừa thử.

Nếu P-01 cần người phát triển bấm một phím debug để khởi động lượt, điều đó có thể chấp nhận trong phép thử được giám sát. Nó đồng thời là bằng chứng P-01 **chưa** đáp ứng luồng bắt đầu độc lập của sản phẩm.

### 8.3. Kế hoạch thử T-02

Sau khi sửa tín hiệu sao, nhóm tạo gói có luồng bắt đầu và chơi lại, gắn mã `T-02`. Người thử không phải mở editor. Kế hoạch chia rõ thử trải nghiệm và thử chức năng:

| Mã | Đầu vào hoặc thao tác | Kết quả mong đợi |
| --- | --- | --- |
| UX-01 | Người mới mở gói và xem hướng dẫn | Biết cách bắt đầu, di chuyển và mục tiêu sáu sao mà không có lời nhắc từ người quan sát |
| FN-01 | Nhặt đủ sao khi thời gian sự kiện cuối là 59,9 giây | Kết thúc thắng đúng một lần |
| FN-02 | Chưa đủ sao ở mốc 60 giây | Kết thúc thua; sự kiện sau đó không đổi kết quả |
| FN-03 | Tạm dừng khi đồng hồ còn 25 giây, chờ rồi tiếp tục | Thời gian chờ tạm dừng không bị trừ; lượt tiếp tục từ trạng thái hợp lệ |
| FN-04 | Chọn chơi lại sau kết thúc | Sáu sao, bộ đếm và thời gian được đặt lại; không giữ dữ liệu lượt cũ |
| ENV-01 | Mở cùng gói trên từng cấu hình đã chốt trong kế hoạch thử | Có kết quả khởi chạy và đo hiệu năng riêng cho từng cấu hình |

UX-01 cần quan sát con người; nó không được thay thế bằng một kiểm thử chỉ xác nhận nút “Bắt đầu” gọi đúng hàm. Ngược lại, quan sát người chơi nhấn nút một lần không thay thế toàn bộ ca thử tạm dừng và kết thúc lượt.

Giả sử T-02 có lỗi hiếm khiến chọn chơi lại tạo hai bộ đếm thời gian. Nhóm chưa nên chốt bản phát hành. Lỗi này có thể phá luật 60 giây trong lượt sau, dù lần chơi đầu diễn ra bình thường. Báo lỗi phải kèm mã T-02 và chuỗi thao tác để nhóm tái hiện, không chỉ ghi “đồng hồ kỳ lạ”.

### 8.4. Hồ sơ quyết định cho RC-01

Sau khi sửa lỗi, thêm đủ ba màn và hoàn thiện âm thanh, nhóm tạo `RC-01`. Sản phẩm bàn giao của bước phân loại không phải một lời nhận xét chung mà là hồ sơ sau:

```yaml
build: RC-01
vai_tro: ung_vien_phat_hanh
pham_vi:
  - Ba man choi don, moi luot sau sao trong 60 giay
  - Bat dau, tam dung, ket qua, choi lai, thoat
  - Bat tat am thanh va nho tuy chon
khong_cam_ket:
  - Tai khoan va choi mang
  - Luu tien do giua cac man
bang_chung_bat_buoc:
  - Ma goi phan phoi duoc ghi nhan va doi chieu
  - Ma tran thu chuc nang, bien thoi gian va choi lai dat
  - Khoi chay tu ban cai sach tren cac cau hinh ho tro dat
  - Kiem tra nho tuy chon am thanh dat
  - Mo ta phat hanh khop voi tinh nang trong goi
quyet_dinh: cho_nghiem_thu
```

Hồ sơ này là **mẫu hợp đồng nghiệm thu**, không phải khẳng định RC-01 đã được chạy thử. Khi dùng thật, mỗi dòng bằng chứng phải dẫn tới kết quả đã ghi, có người chịu trách nhiệm và đúng mã build.

Ba lý do thiết kế hồ sơ theo cách này:

1. **Ghi phạm vi và phần không cam kết** ngăn đánh đồng game nhỏ với game dang dở, đồng thời tránh hứa nhầm tính năng trực tuyến.
2. **Gắn bằng chứng với gói phân phối** ngăn dùng kết quả của T-02 hoặc một cảnh trong editor để bảo đảm cho RC-01.
3. **Giữ quyết định riêng khỏi bằng chứng** buộc người nghiệm thu xem kết quả thực tế trước khi đổi từ ứng viên sang bản được phát hành.

Trường hợp biên: RC-01 chơi được cả ba màn nhưng không nhớ tùy chọn âm thanh sau khi mở lại. Vì đây là chức năng đã cam kết, nhóm có hai hướng rõ ràng: sửa và kiểm tra lại trên ứng viên mới; hoặc điều chỉnh phạm vi phát hành có chủ đích và sửa mọi mô tả liên quan trước khi nghiệm thu. Không được lặng lẽ bỏ qua chỉ vì chức năng này “không phải gameplay”.

Nếu lỗi làm hỏng luồng chơi chính, việc đơn giản ghi lỗi vào danh sách tồn đọng không khiến gate đạt. Ngược lại, một ý tưởng trang phục mới chưa từng nằm trong phạm vi không phải điều kiện bắt buộc để RC-01 hoàn chỉnh.

### 8.5. Kết luận đúng ở từng mốc

- **P-01:** có bằng chứng ban đầu về khả năng hiểu mục tiêu và điểm cần sửa; chưa chứng minh sẵn sàng phát hành.
- **T-02:** đã có gói cho phép thử trải nghiệm tích hợp; lỗi chơi lại vẫn ngăn chốt bản phát hành.
- **RC-01:** có phạm vi và hợp đồng nghiệm thu; chỉ được coi là bản phát hành đạt chuẩn khi bằng chứng bắt buộc thực sự đạt.

Sự thay đổi quan trọng là mức độ cam kết và bằng chứng, không phải chỉ thay hình chữ nhật bằng nhân vật đẹp.

### 8.6. Kiểm tra hồ sơ bằng một chương trình tự chứa

Sản phẩm của bài học là **hồ sơ ra quyết định**, không phải mã nguồn toàn bộ game. Chương trình JavaScript sau kiểm tra một phần có thể tự động hóa của hồ sơ: mỗi tiêu chí bắt buộc phải có đúng một bản ghi, kết quả phải đạt, bằng chứng phải có mã và phải gắn với ứng viên đang xét. Nó không tự chơi game và không thể xác minh một báo cáo do người nhập có trung thực hay không.

Lưu riêng khối mã dưới đây thành `release-gate.cjs` trong thư mục thực hành của bạn rồi chạy `node release-gate.cjs` với Node.js đã cài. Chương trình không dùng thư viện ngoài, không kết nối mạng và không tự phát hành sản phẩm. Năm tiêu chí tương ứng hồ sơ RC-01 ở trên; các bản ghi là **dữ liệu giả lập**, không phải kết quả kiểm thử đã thực hiện.

```javascript
"use strict";

const required = [
  "package-id", "gameplay-and-time-boundary", "clean-install",
  "audio-preference", "release-description"
];

function evaluate(build, requirements, evidence) {
  if (typeof build !== "string" || build.trim() === "" ||
      !Array.isArray(requirements) || requirements.length === 0 ||
      requirements.some(id => typeof id !== "string" || id.trim() === "") ||
      new Set(requirements).size !== requirements.length ||
      !Array.isArray(evidence)) {
    throw new Error("Ho so hoac danh sach tieu chi khong hop le");
  }

  const missing = [];
  const failed = [];
  for (const id of requirements) {
    const matches = evidence.filter(record => record && record.check === id);
    if (matches.length > 1) {
      throw new Error("Ban ghi trung, can doi chieu: " + id);
    }
    const record = matches[0];
    if (!record || record.build !== build ||
        typeof record.proof !== "string" || record.proof.trim() === "" ||
        !["pass", "fail"].includes(record.result)) {
      missing.push(id);
    } else if (record.result === "fail") {
      failed.push(id);
    }
  }

  return {
    decision: failed.length ? "BLOCKED" : missing.length ? "PENDING" : "ELIGIBLE",
    missing,
    failed
  };
}

const pass = required.map((check, index) => ({
  check,
  build: "RC-01",
  result: "pass",
  proof: "SIM-RC01-" + (index + 1)
}));

// Truong hop bien: da choi du man nhung khong nho tuy chon am thanh.
const audioBug = pass.map(record => record.check === "audio-preference"
  ? { ...record, result: "fail" } : record);
console.log("Loi am thanh: " + evaluate("RC-01", required, audioBug).decision);

// Ket qua dat tu build cu khong duoc tinh thanh dat cho ung vien moi.
const oldBuild = pass.map(record => ({ ...record, build: "T-02" }));
console.log("Bang chung cu: " + evaluate("RC-01", required, oldBuild).decision);
console.log("Du ho so: " + evaluate("RC-01", required, pass).decision);

try {
  evaluate("RC-01", required, [...pass, pass[0]]);
} catch (error) {
  console.log("Trung ban ghi: " + error.message);
}
```

Kết quả mong đợi:

```text
Loi am thanh: BLOCKED
Bang chung cu: PENDING
Du ho so: ELIGIBLE
Trung ban ghi: Ban ghi trung, can doi chieu: package-id
```

`ELIGIBLE` chỉ nghĩa là các bản ghi đầu vào thỏa gate nội bộ được mô hình hóa. Người nghiệm thu vẫn phải đối chiếu mã bằng chứng với báo cáo thực tế, kiểm tra đúng gói phân phối và xác nhận danh sách tiêu chí đã bao phủ phạm vi. Không được đổi mọi bản ghi thành `pass` để “làm xanh” báo cáo.

Ba lựa chọn thiết kế đáng chú ý:

1. **Tách danh sách tiêu chí khỏi kết quả:** không có tiêu chí nào biến mất chỉ vì chưa có bản ghi kiểm thử. Danh sách rỗng bị từ chối thay vì tự động đạt.
2. **Không coi thiếu bằng chứng là đạt hoặc thất bại chức năng:** sai mã build, thiếu mã báo cáo hoặc chưa thử tạo `PENDING`; lỗi chức năng đã xác định tạo `BLOCKED`. Cả hai đều chưa được chốt phát hành.
3. **Dừng khi trùng bản ghi:** chương trình không tùy tiện chọn dòng đầu hoặc dòng cuối giữa hai kết quả có thể mâu thuẫn. Nhóm phải đối chiếu rồi tạo một bộ kết quả hợp lệ.

## 9. Quản lý bản dựng để kết quả thử có giá trị

Một ghi nhận “hôm qua đã thử thấy ổn” khó sử dụng nếu hôm nay mã nguồn, tài nguyên hoặc cấu hình đã đổi. Với mỗi bản đem thử, nên ghi mã build, nguồn tạo bản, nền tảng và cấu hình liên quan. Nếu thay đổi ảnh hưởng phần đã nghiệm thu, cần xác định ca nào phải chạy lại.

Giữ bản đã thử để có thể đối chiếu, nhưng không nên giữ vô hạn mọi bản và mọi dữ liệu người chơi. Lưu giữ theo nhu cầu của dự án, giới hạn truy cập phù hợp và tránh đưa thông tin riêng tư không cần thiết vào log.

Khi chuyển từ nguyên mẫu sang sản phẩm, quyết định rõ:

- Phần nào được giữ lại sau khi xem xét chất lượng.
- Phần nào cần viết lại vì đang phụ thuộc dữ liệu giả, phím debug hoặc thao tác thủ công.
- Phần nào nên loại bỏ vì giả thuyết đã bị bác bỏ.
- Bài học thiết kế nào cần giữ dù mã nguồn không được giữ.

“Chỉ cần thêm đồ họa” thường là ước lượng sai nếu nguyên mẫu chưa có xử lý vòng đời lượt, hệ thống lưu cần thiết, luồng giao diện hoặc cách phân phối. Hãy liệt kê khoảng trống cụ thể thay vì ước lượng từ vẻ ngoài.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng trailer để chứng minh game hoàn chỉnh | Không có bằng chứng về cài đặt, điều khiển và luồng chơi thật | Nghiệm thu đúng gói chạy được, kèm các đường đi đầu-cuối |
| Tạo nhiều màn trước khi kiểm chứng cơ chế cốt lõi | Chi phí sửa hoặc bỏ nội dung tăng khi giả thuyết sai | Thử rủi ro trọng yếu bằng nguyên mẫu hẹp rồi mới mở rộng sản xuất |
| Để nguyên nhãn `beta` nhưng không định nghĩa phạm vi | Người thử và nhóm phát triển hiểu khác nhau về phần cần đánh giá | Kèm thẻ build, giới hạn đã biết và mục tiêu của đợt thử |
| Cho rằng bạn bè chơi vui là đã kiểm tra đủ | Mẫu thiên lệch và dễ bỏ qua lỗi biên, cấu hình hoặc chức năng | Kết hợp người thử phù hợp với ca chức năng, cấu hình và dữ liệu có mã build |
| Dùng kết quả thử của T-02 để duyệt RC-01 sau khi thay mã hoặc tài nguyên | Bằng chứng không còn gắn với đúng ứng viên; lỗi mới có thể bị che khuất | Gắn báo cáo với mã gói, xác định phần thay đổi và chạy lại các ca bị ảnh hưởng trước khi chốt |
| Bỏ âm thanh đã hứa khỏi phạm vi sau khi thấy lỗi nhưng không sửa mô tả phát hành | Người chơi vẫn kỳ vọng tính năng cũ; hồ sơ và sản phẩm không khớp | Hoặc sửa lỗi trên ứng viên mới, hoặc chốt phạm vi giảm một cách minh bạch và đối chiếu lại mọi lời hứa trước nghiệm thu |

## Bài thực hành

### Bài 1. Phân loại theo bằng chứng

Ba nhóm đưa ra ba bản sau:

- A: một phòng chơi, nhân vật hình khối, chỉ kiểm tra cảm giác nhảy; người phát triển hỗ trợ khởi động.
- B: hai màn có giao diện; 12 người ngoài nhóm sẽ kiểm tra cách hiểu nhiệm vụ; còn lỗi âm thanh đã được ghi rõ.
- C: một màn duy nhất được giới thiệu đúng là trải nghiệm một màn; gói cài sạch, bắt đầu, kết thúc và chơi lại đã qua ca thử bắt buộc; có kênh báo lỗi.

Với mỗi bản, ghi nhóm phân loại chính, câu hỏi nó đang trả lời và một điều chưa thể suy ra chỉ từ mô tả. Không dùng số màn làm tiêu chí duy nhất.

### Bài 2. Sửa kết luận quá mức

Một nguyên mẫu phối hợp hai người chạy bằng hai bộ phím trên cùng máy. Sau năm lượt chơi, nhóm viết: “Chế độ trực tuyến của game đã được chứng minh; có thể mở rộng cho người chơi qua Internet.”

Viết lại kết luận đúng phạm vi. Nêu hai câu hỏi kỹ thuật mà phép thử hiện tại chưa trả lời và một phép thử tiếp theo có phạm vi hẹp.

### Bài 3. Viết gate cho một ứng viên phát hành

Game giải đố dự kiến có năm màn, lưu màn đã mở và hỗ trợ bàn phím trên một cấu hình máy tính đã xác định. Build hiện tại chơi được đủ năm màn nhưng mất tiến độ khi đóng cửa sổ.

Viết một bảng có ba cột: cam kết, bằng chứng cần có, quyết định hiện tại. Bao gồm luồng chơi chính, lưu/tải và khởi chạy từ gói phân phối. Phân biệt “đủ nội dung” với “đạt gate phát hành”.

### Bài 4. Đối chiếu hồ sơ có bằng chứng xung đột

Một nhóm chuẩn bị `RC-08` cho game một màn. Bộ tiêu chí đã chốt gồm `package-id`, `gameplay`, `clean-install` và `save-preference`. Hồ sơ gửi nghiệm thu gồm:

| Tiêu chí | Build ghi trong báo cáo | Kết quả | Mã bằng chứng |
| --- | --- | --- | --- |
| package-id | RC-08 | pass | PKG-08 |
| gameplay | RC-08 | pass | PLAY-08 |
| clean-install | RC-07 | pass | INSTALL-07 |
| save-preference | RC-08 | pass | PREF-08-A |
| save-preference | RC-08 | fail | PREF-08-B |

Nộp một phiếu quyết định gồm: kết luận hiện tại; các bằng chứng chưa dùng được hoặc cần đối chiếu; hai việc tối thiểu phải hoàn thành trước khi xét lại. Không chọn bản ghi cuối cùng chỉ vì nó nằm cuối bảng, không xóa tiêu chí để hồ sơ đạt. Giải thích vì sao hình ảnh đẹp và việc chơi hết màn trên máy phát triển không giải quyết được hai vấn đề trong bảng.

### Gợi ý đối chiếu bài thực hành

<details>
<summary>Xem hướng phân tích</summary>

**Bài 1:** A là nguyên mẫu cho cảm giác điều khiển; chưa chứng minh luồng dùng độc lập hoặc nội dung hoàn chỉnh. B là bản thử nghiệm trải nghiệm có đối tượng và giới hạn; còn cần dữ liệu thực tế và kết quả chất lượng trước khi phát hành. C có cơ sở được xem là sản phẩm hoàn chỉnh trong phạm vi một màn nếu bộ tiêu chí và bằng chứng thực sự đầy đủ; mô tả chưa cho biết toàn bộ yêu cầu nền tảng hoặc nghĩa vụ phân phối nào khác có áp dụng hay không. Số màn không quyết định mức sẵn sàng.

**Bài 2:** Có bằng chứng ban đầu rằng hai người có thể thực hiện luật phối hợp trong điều kiện cùng máy. Chưa có bằng chứng về tác động độ trễ, mất kết nối hoặc tính nhất quán trạng thái qua mạng. Phép thử tiếp theo có thể chỉ gồm hai máy và một tương tác phối hợp, đo việc hai phía nhận cùng kết quả khi có điều kiện độ trễ được xác định, thay vì thêm ngay nhiều màn.

**Bài 3:** Bằng chứng chơi đầu-cuối của năm màn chỉ đáp ứng phần nội dung và luồng chính đã thử. Cam kết lưu/tải cần các ca đóng/mở lại, khôi phục đúng màn và xử lý dữ liệu không hợp lệ theo thiết kế. Lỗi mất tiến độ khiến gate lưu/tải chưa đạt nên chưa chốt phát hành. Khởi chạy còn phải thử từ đúng gói phân phối trên cấu hình mục tiêu, không suy từ kết quả trong editor.

**Bài 4:** Chưa đủ điều kiện chốt `RC-08`. Báo cáo `INSTALL-07` chỉ ghi `RC-07`, chưa chứng minh cài sạch `RC-08`; hai báo cáo `PREF-08-A` và `PREF-08-B` mâu thuẫn nên chưa thể dùng như một kết quả đạt. Hai việc tối thiểu là kiểm tra cài sạch đúng gói `RC-08`, rồi đối chiếu điều kiện và cách tái hiện hai phép thử lưu tùy chọn để xử lý lỗi hoặc xác định nguyên nhân chênh lệch. Nếu cần sửa build thì tạo ứng viên mới và đánh giá lại các ca bị ảnh hưởng. Vẻ đẹp và kết quả trong môi trường phát triển không chứng minh được hành vi cài sạch hay độ ổn định lưu tùy chọn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nguyên mẫu khiến nhóm quyết định dừng dự án vẫn có thể được coi là thành công?
2. Một bản có thể vừa là vertical slice vừa là bản thử nghiệm không? Hai nhãn này mô tả điều gì khác nhau?
3. Vì sao được gắn nhãn RC chưa đủ để gọi là bản phát hành đạt chuẩn?
4. Vì sao cần biết mã build khi đọc báo cáo lỗi hoặc kết quả nghiệm thu?
5. Khi một chức năng đã hứa chưa đạt, điều chỉnh phạm vi khác việc che giấu lỗi ở điểm nào?

<details>
<summary>Xem gợi ý trả lời</summary>

1. Vì nó trả lời được giả thuyết và giúp tránh đầu tư vào hướng không phù hợp. Thành công được đánh giá theo chất lượng học và quyết định, không chỉ theo việc tiếp tục phát triển.
2. Có. Vertical slice mô tả một phần đại diện tích hợp với độ sâu cần thiết; bản thử nghiệm mô tả vai trò của build trong hoạt động đánh giá có kế hoạch.
3. RC là ứng viên. Nó phải qua các tiêu chí bắt buộc, và bằng chứng phải gắn với chính gói được đề xuất phát hành.
4. Vì mã nguồn, tài nguyên và cấu hình thay đổi có thể làm xuất hiện hoặc biến mất lỗi. Không có mã build thì khó tái hiện và không biết bằng chứng còn áp dụng cho bản đang xét hay không.
5. Điều chỉnh phạm vi là quyết định có chủ đích trước nghiệm thu: nhóm đánh giá ảnh hưởng, sửa mô tả và tiêu chí liên quan, rồi kiểm tra sản phẩm theo cam kết mới. Che giấu lỗi là vẫn để người chơi tin vào cam kết cũ nhưng âm thầm bỏ qua chức năng không đạt; hồ sơ khi đó không phản ánh sản phẩm thực tế.

</details>

## Checklist nghiệm thu hồ sơ phân loại

- [ ] Ghi rõ mã build và gói phân phối đang được xem xét, không chỉ tên dự án.
- [ ] Nêu mục đích cụ thể: kiểm chứng giả thuyết, tổ chức phép thử hay bàn giao một phạm vi phát hành.
- [ ] Liệt kê người dùng, nền tảng và điều kiện hỗ trợ áp dụng cho kết luận.
- [ ] Tách tính năng đã cam kết khỏi phần cố ý chưa có và ý tưởng chưa nằm trong phạm vi.
- [ ] Với nguyên mẫu, ghi giả thuyết, kết quả quan sát và giới hạn suy luận, kể cả khi quyết định dừng.
- [ ] Với bản thử nghiệm, có điều kiện vào, nhiệm vụ thử, cách báo lỗi và điều kiện ra kiểm chứng được.
- [ ] Với ứng viên phát hành, có bằng chứng luồng đầu-cuối trên đúng gói chạy độc lập thay vì chỉ trong editor.
- [ ] Kiểm tra các biên có liên quan: hết giờ, tạm dừng, chơi lại và lưu tùy chọn theo cam kết của dự án.
- [ ] Chưa đánh dấu đạt khi thiếu bằng chứng, sai mã build hoặc tồn tại kết quả mâu thuẫn chưa đối chiếu.
- [ ] Nếu sửa hoặc giảm phạm vi, cập nhật mô tả và chạy lại các ca bị ảnh hưởng trước khi quyết định.

## Ghi nhớ

- **Nguyên mẫu:** đủ để học đúng một điều quan trọng; thành phẩm chính là bằng chứng và quyết định.
- **Bản thử nghiệm:** đủ để nhóm người xác định đánh giá một phạm vi xác định và tạo dữ liệu có thể dùng được.
- **Sản phẩm hoàn chỉnh:** đủ để thực hiện lời hứa phát hành, với bằng chứng nghiệm thu, gói phân phối và khả năng hỗ trợ tương ứng.

Trước khi nói “game đã xong”, hãy thay câu đó bằng một câu có thể kiểm tra: **build nào, cho ai, trong phạm vi nào, trên nền tảng nào và đã có bằng chứng gì**.

## Tài liệu tham khảo

- [Unity Learn — Milestones](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/milestones): tham khảo cách dùng các mốc phát triển và vertical slice để lập kế hoạch từ ý tưởng tới game hoàn thiện.
- [Steamworks — Steam Playtest](https://partner.steamgames.com/doc/features/playtest): tham khảo cách tách hoạt động thử với người chơi khỏi ứng dụng game chính; không dùng cơ chế cấp quyền thử làm bằng chứng game đã hoàn chỉnh.
- [Steamworks — Review Process](https://partner.steamgames.com/doc/store/review_process): đối chiếu bước xét duyệt trang giới thiệu và bản dựng khi chuẩn bị phát hành trên Steam. Các ví dụ gate nội bộ trong bài là đề xuất học tập, không thay thế yêu cầu của nền tảng.
