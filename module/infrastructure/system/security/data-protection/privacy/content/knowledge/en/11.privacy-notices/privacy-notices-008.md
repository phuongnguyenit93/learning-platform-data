# Thông báo nhiều lớp (layered notice)

> **Chương:** Thông báo quyền riêng tư  
> **Phạm vi:** Thiết kế cách thông tin về xử lý dữ liệu cá nhân được trình bày thành các lớp dễ hiểu, đúng thời điểm và có thể truy cập đầy đủ. Bài học liên kết thông báo minh bạch với xác định mục đích, tối thiểu hóa dữ liệu, Privacy by Design, đồng ý và lựa chọn, chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **thông báo nhiều lớp (layered privacy notice)** là gì và vì sao nó hữu ích khi phải truyền đạt nhiều thông tin mà không làm người dùng quá tải.
2. Phân biệt **lớp tóm tắt**, **lớp thông tin chi tiết**, **thông báo đúng ngữ cảnh (just-in-time notice)** và **cơ chế lấy đồng ý**, tránh xem chúng là một.
3. Lập bản đồ giữa mục đích, trường dữ liệu, người nhận, căn cứ xử lý, thời hạn, quyền và **vị trí xuất hiện** của từng nội dung trong giao diện.
4. Thiết kế mẫu layered notice cho web, mobile, biểu mẫu, API tích hợp và quy trình không có màn hình.
5. Xây dựng kiến trúc quản lý nội dung, ngôn ngữ, phiên bản, thay đổi và bằng chứng hiển thị mà không biến nhật ký thành kho dữ liệu cá nhân thừa.
6. Kiểm thử khả năng tìm thấy, dễ hiểu, tiếp cận (accessibility), nhất quán với luồng dữ liệu thực tế và hiệu quả khi mục đích thay đổi.

## 1. Vì sao cần thông báo nhiều lớp?

Một ứng dụng có thể thu email để gửi vé, lưu mã đặt chỗ để xác nhận, dùng một nhà cung cấp gửi thư, lưu log bảo mật và cho phép người dùng đăng ký bản tin. Nếu phải đưa mọi thông tin về người chịu trách nhiệm, các mục đích, căn cứ xử lý, người nhận, thời hạn, quyền, chuyển dữ liệu và liên hệ vào một đoạn dài ngay trước nút **Đăng ký**, người dùng dễ bỏ qua.

Tuy nhiên, chỉ đặt liên kết “Chính sách quyền riêng tư” ở chân trang cũng có thể khiến người dùng **không biết thông tin quan trọng đúng lúc cần quyết định**.

**Thông báo nhiều lớp** là cách tổ chức thông tin quyền riêng tư thành những cấp độ:

- **Lớp đầu (first layer):** tóm tắt rõ các nội dung quan trọng cho quyết định đang diễn ra, đặt tại điểm hoặc thời điểm thích hợp.
- **Lớp tiếp theo (detailed layer):** cung cấp thông tin đầy đủ, có cấu trúc, dễ tìm, dễ đọc và liên kết trực tiếp từ lớp đầu.
- **Thông báo theo ngữ cảnh (just-in-time):** nhắc nội dung cụ thể ngay trước khi một tính năng bắt đầu thu hoặc sử dụng dữ liệu đặc biệt đáng chú ý, ví dụ vị trí chính xác. Đây thường là **biện pháp bổ trợ**, không phải một “lớp thứ ba” bắt buộc ở mọi hệ thống.

Tư tưởng là **thông tin đúng lúc, đủ trọng tâm ở phần đầu, có đường đi rõ đến toàn bộ thông tin cần thiết**. “Nhiều lớp” không có nghĩa được giấu phần bất lợi vào trang thứ năm, hoặc chỉ giải thích mục đích quan trọng sau khi người dùng đã gửi dữ liệu.

### 1.1. Ví dụ ngay trên form

Giả sử biểu mẫu đăng ký hội thảo có email và một ô tùy chọn nhận bản tin.

**Tóm tắt tại biểu mẫu:**

> Chúng tôi dùng email để gửi vé và thông báo liên quan đến sự kiện bạn đăng ký. Chỉ gửi bản tin khi bạn chọn nhận theo điều kiện áp dụng. Đơn vị cung cấp dịch vụ, bên nhận dữ liệu, thời hạn lưu giữ và cách thực hiện quyền của bạn được giải thích trong [Thông báo quyền riêng tư cho người đăng ký].

**Trang chi tiết:** nêu rõ tổ chức chịu trách nhiệm, nhóm dữ liệu, mục đích và căn cứ áp dụng, việc dùng nhà cung cấp gửi thư, thời hạn hoặc tiêu chí xác định, chuyển dữ liệu nếu có, quyền và cách liên hệ.

**Nhắc đúng ngữ cảnh:** nếu người dùng chuyển sang chức năng “Gửi SMS nhắc lịch”, giải thích rằng cần số điện thoại, mục đích dùng số và bên gửi SMS trước khi thu thập. Không mặc định lấy số điện thoại của mọi người từ đầu.

Bản tóm tắt minh họa không thay thế một thông báo pháp lý hoàn chỉnh: văn bản thực tế phải được rà soát theo quy định, hoạt động xử lý và nhóm người dùng cụ thể.

## 2. Phân biệt layered notice với consent và điều khoản sử dụng

| Công cụ | Chức năng | Có thể thay thế layered notice không? |
| --- | --- | --- |
| **Privacy notice** | Cho chủ thể biết hoạt động xử lý dữ liệu và những thông tin liên quan theo quy định | Là nội dung cốt lõi được trình bày theo lớp |
| **Layered notice** | Cách tổ chức và cung cấp thông tin minh bạch theo thứ tự dễ tiếp cận | Không phải một căn cứ xử lý riêng |
| **Just-in-time notice** | Đưa thông tin liên quan ngay khi một xử lý cụ thể sắp diễn ra | Bổ trợ cho thông báo chi tiết và lớp đầu |
| **Consent/choice** | Ghi nhận lựa chọn của chủ thể khi hoạt động dựa vào đồng ý hoặc phải có lựa chọn | Không; được thông báo không đồng nghĩa đã đồng ý |
| **Cookie banner/CMP** | Điều khiển các lựa chọn liên quan cookie, SDK hoặc công nghệ tương ứng theo pháp luật áp dụng | Không thay thông báo đầy đủ; thường phải liên kết tới phần chi tiết |
| **Điều khoản dịch vụ** | Xác định quan hệ, quyền và nghĩa vụ trong việc sử dụng dịch vụ | Không nên gộp khiến thông tin xử lý dữ liệu bị che khuất |
| **Hộp kiểm “đã đọc”** | Có thể ghi nhận một thao tác giao diện theo mục đích phù hợp | Không tự chứng minh đồng ý hợp lệ hoặc việc người dùng đã hiểu |

**Lỗi tư duy quan trọng:** ghi “Người dùng đã mở trang privacy notice, vậy chúng ta có quyền gửi quảng cáo” là sai. Việc cung cấp thông tin chỉ giải quyết **nghĩa vụ minh bạch**, còn cơ sở xử lý, lựa chọn và giới hạn mục đích phải được đánh giá độc lập.

Ngược lại, khi xử lý cần thiết cho một giao dịch dựa trên căn cứ khác, việc thông báo **không nhất thiết phải đi kèm ô xin đồng ý cho cùng mục đích**; cách triển khai phải tuân thủ quy định áp dụng.

## 3. Lớp đầu phải trả lời những gì?

Lớp đầu là điểm neo giúp người dùng hiểu ngay điều đang xảy ra. Không có một thứ tự hay danh sách nội dung ngắn **bắt buộc giống nhau ở mọi quốc gia và mọi tình huống**. Một thiết kế tốt thường làm rõ:

1. **Ai xử lý?** Tên tổ chức/đầu mối chịu trách nhiệm mà người dùng có thể nhận biết.
2. **Dữ liệu nào đang được thu hoặc dùng?** Nêu loại dữ liệu liên quan trực tiếp ở bước đó.
3. **Để làm gì?** Mục đích đủ cụ thể, không chỉ “nâng cao trải nghiệm”.
4. **Điểm bất ngờ hoặc đáng chú ý nào?** Ví dụ chia sẻ cho đối tác độc lập, dùng vị trí chính xác, tạo hồ sơ suy luận, dùng tiếp cho quảng cáo.
5. **Người dùng có lựa chọn hoặc quyền gì ngay lúc này?** Chẳng hạn tắt chức năng vị trí, không chọn bản tin, hoặc mở trung tâm quyền riêng tư.
6. **Xem chi tiết ở đâu?** Liên kết có tên mô tả rõ, dẫn trực tiếp đến nội dung phù hợp với ngữ cảnh hiện tại.

Nếu luật áp dụng yêu cầu một nội dung nào đó phải được thông báo **tại thời điểm thu thập** hoặc theo hình thức cụ thể, không được đẩy nó sang lớp sâu và làm người dùng khó tiếp cận.

### 3.1. Ưu tiên theo “mức quan trọng cho quyết định”

Hãy tự hỏi: Nếu chỉ đọc 2–3 câu đầu, người dùng có hiểu được **mục đích chính** và phát hiện điều khác với kỳ vọng hợp lý của họ không?

Ví dụ nền tảng định vị có thể cần nhấn mạnh **theo dõi vị trí khi chạy nền** ở lớp đầu thay vì chỉ nói “dùng thông tin để cung cấp dịch vụ”. Với một biểu mẫu hỗ trợ đơn hàng, việc dùng email để phản hồi là khá trực tiếp, nhưng việc chuyển toàn bộ nội dung ticket sang hệ thống phân tích AI bên ngoài có thể là điều quan trọng cần minh bạch hơn.

### 3.2. Không biến lớp đầu thành quảng cáo

Các câu như “Dữ liệu của bạn luôn hoàn toàn an toàn”, “Chúng tôi không bao giờ chia sẻ” hoặc “Chúng tôi chỉ dùng khi cần” dễ tạo ấn tượng sai nếu không chứng minh được.

Thay bằng mô tả kiểm chứng được:

- “Chúng tôi dùng địa chỉ email để gửi xác nhận đơn hàng.”
- “Thông tin giao hàng được chia sẻ với đơn vị vận chuyển được phân công.”
- “Thông tin về các nhà cung cấp và cách quản lý dữ liệu được trình bày tại phần Người nhận dữ liệu.”
- “Bạn có thể thay đổi lựa chọn nhận bản tin tại Trung tâm lựa chọn.”

Không nên tuyên bố một thời hạn cụ thể nếu chưa xác minh chính sách hoặc quy định có hiệu lực.

## 4. Lớp chi tiết: đầy đủ nhưng vẫn dễ tìm

Lớp chi tiết là nơi người dùng có thể hiểu **toàn bộ hoạt động xử lý liên quan**, với độ chi tiết phù hợp và đáp ứng yêu cầu minh bạch của pháp luật áp dụng. Nó không chỉ là một trang pháp lý dài không có cấu trúc.

### 4.1. Khung nội dung tham khảo

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| **Đơn vị chịu trách nhiệm** | Tổ chức nào quyết định mục đích/phương tiện xử lý theo vai trò pháp lý áp dụng? Liên hệ bằng cách nào? |
| **Loại dữ liệu** | Thu trực tiếp, nhận từ bên khác, tự sinh hoặc suy luận những dữ liệu nào? |
| **Mục đích** | Vì sao thu thập và xử lý từng nhóm dữ liệu? Hoạt động nào là tùy chọn? |
| **Căn cứ xử lý** | Từng hoạt động được đánh giá theo căn cứ/điều kiện nào theo pháp luật áp dụng? |
| **Nguồn dữ liệu** | Nếu nhận gián tiếp, nguồn hoặc nhóm nguồn nào được dùng và có nghĩa vụ giải thích nào? |
| **Bên nhận/chia sẻ** | Ai nhận dữ liệu, nhóm đối tác nào, xử lý để làm gì và theo vai trò nào? |
| **Chuyển dữ liệu** | Có chuyển/cho truy cập từ địa bàn pháp lý khác, biện pháp/điều kiện nào cần nêu theo luật? |
| **Thời hạn lưu** | Thời hạn hoặc tiêu chí xác định cho từng nhóm mục đích, ngoại lệ hợp lệ và xử lý cuối kỳ? |
| **Quyền của chủ thể** | Quyền nào có thể áp dụng, cách yêu cầu, điều kiện/ngoại lệ theo luật? |
| **Lựa chọn** | Cách cấp/rút đồng ý khi áp dụng, quản lý kênh liên lạc, cookie/SDK theo yêu cầu? |
| **Tự động hóa và suy luận** | Có tạo hồ sơ hoặc quyết định tự động đáng chú ý; nghĩa vụ giải thích cụ thể là gì? |
| **Bảo vệ dữ liệu** | Biện pháp ở mức phù hợp để người dùng hiểu, không tiết lộ bí mật hệ thống? |
| **Thay đổi thông báo** | Phiên bản nào áp dụng, khi nào cập nhật, cách thông báo thay đổi đáng kể? |
| **Khiếu nại/liên hệ** | Kênh hỗ trợ, đầu mối quyền riêng tư và cơ chế theo quy định áp dụng? |

Các mục trên là **khung thiết kế**, không phải bản sao nguyên văn của một đạo luật. Ví dụ trong GDPR, các Điều 12–14 quy định yêu cầu về sự minh bạch và thông tin cần cung cấp; nội dung và thời điểm có thể khác khi dữ liệu thu trực tiếp hay nhận từ nguồn khác. Khi làm cho một hệ thống cụ thể, cần đối chiếu luật, loại hình và thời điểm áp dụng thay vì sao chép máy móc.

### 4.2. Cấu trúc chi tiết theo mục đích, không chỉ tên bộ phận

Một cấu trúc hữu ích cho trang chi tiết:

- **Khi bạn đăng ký:** dữ liệu đăng ký, mục đích cung cấp dịch vụ, bên gửi xác nhận, hạn lưu.
- **Khi bạn dùng tính năng tùy chọn:** dữ liệu bổ sung, lựa chọn, phạm vi xử lý.
- **Khi chúng tôi bảo vệ dịch vụ:** log bảo mật, giới hạn truy cập và lưu giữ.
- **Khi dữ liệu được chia sẻ:** đối tác xử lý, bên nhận độc lập và mục đích liên quan.
- **Khi bạn thực hiện quyền:** cách truy cập, sửa, xóa, quản lý lựa chọn và ngoại lệ phù hợp.

Cách này giúp người dùng tìm nội dung liên quan đến **hành động** hơn là đoán dữ liệu thuộc phòng “Marketing”, “IT” hay “Operations”.

## 5. Thông báo đúng ngữ cảnh (just-in-time)

Thông báo theo ngữ cảnh xuất hiện **trước hoặc sát thời điểm** dữ liệu được thu hay dùng vào mục đích cụ thể, thay vì chỉ được mô tả sâu trong một trang tĩnh.

Ví dụ:

| Ngữ cảnh | Thông báo ngắn phù hợp | Hành vi phải đi cùng |
| --- | --- | --- |
| Bật vị trí chính xác | “Dùng vị trí để tìm điểm dịch vụ gần bạn khi bạn bật chức năng này.” | Chỉ yêu cầu quyền thiết bị phù hợp tại thời điểm cần; không theo dõi nền nếu không được phép |
| Tải ảnh giấy tờ | “Tài liệu này được dùng để kiểm tra điều kiện theo thủ tục đã nêu.” | Giới hạn loại tệp, nơi nhận và người xem; không lưu ảnh vào log |
| Kết nối danh bạ | “Ứng dụng muốn truy cập liên hệ để bạn chọn người cần mời.” | Giải thích rõ có tải lên toàn bộ hay chỉ lựa chọn, và chỉ xử lý trong phạm vi phù hợp |
| Mở phân tích tùy chọn | “Nếu bạn bật, dữ liệu tương tác được dùng cho [mục đích cụ thể].” | Không tự bật SDK/luồng xử lý dựa vào đồng ý trước khi đủ điều kiện |
| Xuất hồ sơ cho đối tác | “Những trường sau sẽ được chuyển đến [bên nhận] để [mục đích].” | Kiểm tra quyền, mục đích và trường được phép truyền |
| Chọn nhận SMS | “Số điện thoại chỉ phục vụ tin nhắn nhắc lịch khi tính năng này được bật.” | Không yêu cầu số khi không dùng tính năng |

**Thông báo tại thời điểm dùng không bù được hành vi đã xảy ra trước đó.** Nếu SDK đã gửi dữ liệu trước khi hiển thị giải thích, một popup xuất hiện sau đó không khiến thao tác cũ tự động hợp lệ.

### 5.1. Tránh làm người dùng quen với popup

Nếu cứ mỗi thao tác đều có modal dài, người dùng sẽ học cách nhấn bỏ qua. Chỉ dùng nhắc theo ngữ cảnh khi nó thực sự giúp ra quyết định hoặc đáp ứng yêu cầu thông báo, không biến nó thành rào cản không cần thiết. Với hoạt động lặp lại, có thể dùng giải thích ngắn đúng nơi và đường truy cập liên tục đến lớp chi tiết.

## 6. Sơ đồ hành trình của một layered notice

```mermaid
flowchart TD
    START[Người dùng bắt đầu một tác vụ] --> CONTEXT[Nhận diện thao tác, dữ liệu và mục đích]
    CONTEXT --> FIRST[Lớp đầu: thông tin trọng tâm ngay tại điểm thu]
    FIRST --> DETAIL[Lớp chi tiết: đầy đủ, dễ truy cập]
    FIRST --> CHOICE{Tác vụ có lựa chọn cần ghi nhận?}
    CHOICE -->|Không| PROCESS[Chỉ xử lý theo căn cứ và phạm vi đã được đánh giá]
    CHOICE -->|Có| GATE[Thu lựa chọn hợp lệ và kiểm tra trạng thái]
    GATE --> PROCESS
    PROCESS --> EVENT{Phát sinh mục đích hoặc dữ liệu mới?}
    EVENT -->|Có| JIT[Giải thích đúng ngữ cảnh trước khi xử lý mới]
    JIT --> REVIEW[Đánh giá căn cứ, quyền và thay đổi notice nếu cần]
    REVIEW --> PROCESS
    EVENT -->|Không| END[Tiếp tục theo giới hạn mục đích và vòng đời]
    DETAIL --> RIGHTS[Đường tới quyền, liên hệ, lưu giữ và bên nhận]
```

Sơ đồ cho thấy **thông báo** và **lựa chọn** nằm ở các bước có quan hệ nhưng không đồng nhất. Việc đã cung cấp lớp đầu và chi tiết không thay thế đánh giá căn cứ; việc có một checkbox cũng không thay thế minh bạch.

## 7. Ví dụ xuyên suốt: đăng ký sự kiện trên web

**Bối cảnh giả định:** một ứng dụng cho người dùng đăng ký tham dự sự kiện, nhận vé qua email và có thể chọn SMS hoặc bản tin. Hệ thống dùng dịch vụ gửi thư thuê ngoài và có báo cáo đếm số lượt đăng ký. Những nội dung dưới đây chỉ là **mẫu giảng dạy**, không phải thông báo pháp lý sử dụng nguyên bản.

### 7.1. Bản đồ mục đích trước khi viết notice

| Trường/luồng | Mục đích | Lớp đầu | Lớp chi tiết | Just-in-time |
| --- | --- | --- | --- | --- |
| `email`, `eventId` | Gửi vé và thông tin sự kiện | Nói rõ ngay biểu mẫu | Căn cứ, bên gửi thư, hạn lưu, quyền | Không cần popup nếu biểu mẫu đã rõ |
| `phone` | Gửi SMS tùy chọn | Nêu rõ bên cạnh lựa chọn SMS | Bên nhận, phạm vi, lưu giữ và điều kiện | Hiện khi người dùng bật SMS |
| `newsletterChoice` | Quản lý bản tin theo lựa chọn | Tách khỏi gửi vé | Nội dung lựa chọn, cách rút, phiên bản | Khi mở lựa chọn nhận bản tin nếu cần |
| Log bảo mật | Bảo vệ ứng dụng | Có thể tóm tắt nếu phù hợp | Dữ liệu log, mục đích, hạn lưu, người xem | Thường không cần popup mỗi request |
| Thống kê lượt đăng ký | Đo số vé/sự kiện | Có thể nêu trong tóm tắt chung | Loại dữ liệu, cách tổng hợp, mức nhận diện | Không nếu dùng số tổng hợp phù hợp |
| Dữ liệu nhà cung cấp gửi email | Giao vé | Dẫn tới thông tin bên nhận | Nêu vai trò, loại dữ liệu, điều kiện và địa điểm khi cần | Chỉ dùng nhắc riêng nếu có điều mới đáng chú ý |

Nếu có công nghệ thu cookie/ID quảng cáo, bổ sung **mục đích riêng** và lớp thông tin/lựa chọn phù hợp. Không để một câu “để cải thiện trải nghiệm” bao trùm mọi SDK.

### 7.2. Ví dụ lớp đầu trên form

```text
Đăng ký tham dự

Email *: __________________
Sự kiện: [Tên sự kiện]

Chúng tôi dùng email để gửi vé và thông tin liên quan đến
sự kiện bạn đăng ký. Dữ liệu chỉ được chia sẻ với nhà cung
cấp hỗ trợ gửi vé trong phạm vi cần thiết.

[Xem thông báo quyền riêng tư cho đăng ký sự kiện]

[ ] Tôi muốn nhận bản tin về các sự kiện khác (tùy chọn).

[Đăng ký]
```

Nội dung “chỉ chia sẻ với nhà cung cấp gửi vé” trong ví dụ giả định **chỉ đúng nếu bản đồ dữ liệu thực tế xác nhận** không có bên nhận khác phải nêu. Không dùng lời cam kết tuyệt đối khi còn các bên nhận hoặc mục đích khác chưa được kiểm kê.

Cần tách phần giao dịch và bản tin vì **lựa chọn nhận bản tin không phải điều kiện đương nhiên để nhận vé**. Một số hệ thống còn có cookie/SDK: tùy loại công nghệ và quy định áp dụng, cơ chế lựa chọn cần được hiển thị/thi hành riêng.

### 7.3. Ví dụ lớp chi tiết (một đoạn ngắn)

```markdown
## Thông tin dành cho người đăng ký sự kiện

**Đơn vị chịu trách nhiệm:** [Tên đơn vị và liên hệ đã xác minh].

**Dữ liệu:** Email, mã sự kiện và mã đăng ký; số điện thoại
chỉ khi người dùng chọn chức năng SMS.

**Mục đích:** Gửi vé và cập nhật sự kiện; SMS nhắc lịch khi
được bật; bản tin là một hoạt động riêng có lựa chọn phù hợp.

**Căn cứ xử lý:** [Nêu cơ sở đã được bộ phận có thẩm quyền
đánh giá cho từng mục đích, theo pháp luật áp dụng].

**Bên nhận:** [Nhà cung cấp gửi thư/SMS, vai trò và phạm vi
thực tế; nơi dữ liệu có thể được xử lý khi cần công bố].

**Lưu giữ:** [Thời hạn hoặc tiêu chí xác định cho từng nhóm
dữ liệu, cùng ngoại lệ phù hợp nếu có].

**Quyền và lựa chọn:** [Kênh yêu cầu truy cập, sửa, xóa,
rút lại đồng ý khi áp dụng và các quyền khác phù hợp].

**Liên hệ:** [Kênh bảo vệ dữ liệu/đơn vị chịu trách nhiệm].
```

Các dấu ngoặc vuông là **chỗ cần điền sau khi xác minh**; không nên xuất bản với placeholder. Nội dung chi tiết thực tế có thể cần thêm nguồn dữ liệu, thông tin về quyết định tự động, quyền khiếu nại, chuyển dữ liệu và các mục khác theo luật.

### 7.4. Mẫu nhắc SMS đúng ngữ cảnh

> Bạn chọn nhận tin nhắn nhắc lịch. Chúng tôi cần số điện thoại để gửi tin qua nhà cung cấp SMS được phê duyệt. Có thể tắt tính năng này theo hướng dẫn; xem [Chi tiết sử dụng số điện thoại].

Nếu SMS chỉ là tiện ích tùy chọn, tắt SMS không nên ngăn nhận vé qua email khi điều kiện giao dịch vẫn được đáp ứng. Nếu việc xử lý SMS dựa vào đồng ý, hệ thống phải **lưu và kiểm tra trạng thái lựa chọn**, không suy ra từ việc người dùng chỉ đọc thông báo.

## 8. Thiết kế cho mobile, màn hình nhỏ và ứng dụng đa kênh

Layered notice phải thích ứng với khả năng hiển thị, không biến việc đọc thông tin chi tiết thành một trò tìm kiếm.

### 8.1. Mobile

- Đặt lớp đầu gần trường dữ liệu/nút kích hoạt, không đẩy toàn bộ nội dung vào một dòng chữ siêu nhỏ.
- Dùng tiêu đề rõ và liên kết có tên ý nghĩa, ví dụ **“Cách chúng tôi dùng vị trí”**, thay vì “Xem thêm”.
- Mở lớp chi tiết với điều hướng trở lại dễ dàng, giữ trạng thái biểu mẫu nhưng không tự gửi dữ liệu trước khi người dùng hoàn tất hành động.
- Với quyền hệ điều hành (camera, vị trí, danh bạ), giải thích mục đích **trước hoặc sát bước xin quyền**, không dùng quyền của OS làm toàn bộ privacy notice.
- Tránh việc bottom sheet che khuất lựa chọn từ chối hoặc yêu cầu bắt người dùng kéo qua nhiều màn hình mới thấy mục đích quan trọng.

### 8.2. Đa ngôn ngữ

Thông báo tiếng Việt và ngôn ngữ khác cần nhất quán về **mục đích, người nhận, thời hạn và quyền**. Không chỉ dịch từ vựng: cần kiểm tra câu chữ dễ hiểu với người dùng bản địa, thuật ngữ pháp lý và độ dài trên thiết bị nhỏ.

Trạng thái thiếu bản dịch không nên dẫn đến hiển thị một **bản cũ sai mục đích**. Có thể thiết kế fallback có kiểm soát, cảnh báo và chặn phát hành xử lý mới khi thông báo phù hợp chưa sẵn sàng.

### 8.3. Ngoại tuyến, tổng đài, giấy tờ và người cần hỗ trợ

Người dùng không phải lúc nào cũng có màn hình:

- Biểu mẫu giấy: lớp đầu cạnh trường, tài liệu chi tiết kèm theo hoặc cách nhận bản in.
- Tổng đài: lời giải thích ngắn qua giọng nói và lựa chọn nhận bản chi tiết phù hợp.
- Kiosk: lớp đầu hiển thị trên thiết bị, có cách truy cập hoặc in trang chi tiết.
- Người không có kết nối internet: không chỉ in một QR code mà không có phương án khác nếu điều đó ngăn tiếp cận nội dung bắt buộc.
- Người cần hỗ trợ tiếp cận: ngôn ngữ rõ ràng, phương tiện thay thế, khả năng nghe/đọc và điều hướng phù hợp.

**Điểm kiểm tra:** Người dùng có nhận được thông tin cần thiết **trước khi cung cấp dữ liệu**, ngay cả khi không thể mở website dài?

## 9. Khả năng tiếp cận (accessibility) và ngôn ngữ dễ hiểu

Layered notice giúp giảm tải nhận thức chỉ khi thiết kế thực sự dễ dùng. Với web/app, cân nhắc các nguyên tắc của WCAG và tiêu chuẩn áp dụng trong dự án:

1. **Thứ bậc tiêu đề hợp lý:** một tiêu đề chính, các heading theo cấp để screen reader điều hướng được.
2. **Liên kết có mô tả:** “Xem mục Dữ liệu chia sẻ với đơn vị vận chuyển” tốt hơn “Bấm vào đây”.
3. **Không chỉ dùng màu:** trạng thái mở/đóng, dấu bắt buộc hay lựa chọn cần có nhãn rõ ràng.
4. **Hỗ trợ bàn phím:** focus rõ, thứ tự tab hợp lý, mở và đóng modal/accordion không làm mất focus.
5. **Đọc được trên màn hình nhỏ:** chữ đủ lớn, khoảng cách phù hợp, tránh bắt cuộn ngang.
6. **Dễ hiểu:** câu ngắn, thuật ngữ được giải thích, ví dụ gắn với chức năng, không nhồi nhiều phủ định.
7. **Không lừa người dùng:** mục đích bất ngờ không bị che sau các accordion mặc định hoặc nội dung ít tương phản.
8. **Thử với người dùng thật:** kiểm tra họ hiểu mục đích và khả năng truy cập, không chỉ đo số lần bấm link.

Một trang có thể đạt nhiều kiểm tra kỹ thuật nhưng vẫn khó hiểu vì thuật ngữ quá trừu tượng. **Khả năng tiếp cận và tính minh bạch có liên quan nhưng không đồng nhất**: nên kiểm thử cả hai.

## 10. Cấu trúc nội dung dưới dạng dữ liệu có phiên bản

Để tránh mỗi màn hình tự viết câu chữ khác nhau, có thể quản lý thông báo trong một hệ thống nội dung hoặc **notice registry**. Registry không tự tạo ra quyền xử lý; nó giúp quản lý văn bản đã được phê duyệt và liên kết với hoạt động xử lý.

### 10.1. Mô hình thông tin tối thiểu

| Trường | Vai trò |
| --- | --- |
| `notice_id` | Mã ổn định của thông báo theo nhóm dịch vụ/ngữ cảnh |
| `version` | Phiên bản nội dung đã phê duyệt |
| `locale` | Ngôn ngữ trình bày |
| `processing_activity_ids` | Hoạt động xử lý được mô tả trong thông báo |
| `first_layer_text` | Câu tóm tắt đã được duyệt theo ngữ cảnh |
| `detail_sections` | Các mục chi tiết, ID heading và nội dung |
| `contextual_prompts` | Nội dung nhắc tại điểm phát sinh tính năng nếu có |
| `owner` | Đầu mối nghiệp vụ chịu trách nhiệm mô tả đúng xử lý |
| `privacy_legal_review` | Trạng thái và tham chiếu duyệt phù hợp |
| `effective_at` | Thời điểm phiên bản bắt đầu áp dụng |
| `retired_at` | Khi không còn dùng phiên bản này để thu/xử lý mới |
| `related_choices` | Tham chiếu cơ chế đồng ý/lựa chọn **nếu áp dụng**, không suy ra đồng ý từ notice |

Trạng thái `DRAFT`, `UNDER_REVIEW`, `APPROVED`, `RETIRED` cần được quản lý rõ; trang ứng dụng không được tự chọn một bản nháp chưa được duyệt.

### 10.2. Ví dụ YAML minh họa

```yaml
notice_id: event-registration
version: "2026-11-v2"
locale: vi
status: APPROVED
processing_activity_ids:
  - deliver_event_ticket
  - send_optional_sms
  - send_optional_newsletter
accountable_owner: event-operations
review_reference: privacy-review-example
effective_at: "2026-11-30T00:00:00Z"
first_layer:
  title: Thông tin quyền riêng tư khi đăng ký
  summary: >-
    Email được dùng để gửi vé và cập nhật về sự kiện.
    SMS và bản tin là các tính năng tùy chọn được giải thích riêng.
  details_anchor: /privacy/event-registration#data-use
detail_sections:
  - id: data-use
    title: Dữ liệu và mục đích
  - id: recipients
    title: Bên nhận dữ liệu
  - id: retention
    title: Lưu giữ và xóa
  - id: rights
    title: Quyền và liên hệ
contextual_prompts:
  - trigger: enable_sms_reminder
    content_id: sms-reminder-info
```

**Quan trọng:** ví dụ lược bỏ nội dung pháp lý chi tiết, các tham chiếu trong ví dụ không phải hệ thống thực. `status: APPROVED` là giá trị mô phỏng, không chứng minh tổ chức nào đã phê duyệt. Trong production, registry phải có người duyệt, kiểm soát quyền sửa, bản nội dung đầy đủ có thể truy xuất và cơ chế xuất bản thực.

Không nhất thiết phải lưu thông báo dưới dạng YAML; CMS có phân quyền/phiên bản cũng phù hợp nếu đáp ứng cùng yêu cầu.

## 11. Tích hợp notice vào Spring Boot và frontend

Một cách triển khai là phục vụ **nội dung theo notice ID, locale và phiên bản** đã được duyệt. Frontend render lớp đầu ở ngữ cảnh tương ứng và liên kết trực tiếp đến mục cần đọc.

### 11.1. DTO nội dung thông báo

Ví dụ Java 17, Spring Boot; đây là **mẫu cấu trúc**, không phải bộ mã biên dịch độc lập.

```java
import java.net.URI;
import java.time.Instant;

public record NoticeSummaryResponse(
    String noticeId,
    String version,
    String locale,
    String title,
    String summary,
    URI detailsUrl,
    Instant effectiveAt
) {}
```

**Không đưa hồ sơ người dùng vào payload notice nếu không cần.** Nội dung thông báo thường là tài nguyên công khai/tương đối tĩnh; có thể phục vụ từ hệ thống nội dung thay vì ghép thêm email, user ID hoặc lịch sử tracking.

### 11.2. Service chỉ trả phiên bản được phép xuất bản

```java
import org.springframework.stereotype.Service;

@Service
public class PrivacyNoticeService {
    private final PrivacyNoticeRepository repository;

    public PrivacyNoticeService(PrivacyNoticeRepository repository) {
        this.repository = repository;
    }

    public NoticeSummaryResponse publishedSummary(
            String noticeId, String locale) {

        var notice = repository.findPublishedCurrent(noticeId, locale)
            .orElseThrow(NoticeNotFoundException::new);

        return new NoticeSummaryResponse(
            notice.id(),
            notice.version(),
            notice.locale(),
            notice.title(),
            notice.firstLayerSummary(),
            notice.detailsUrl(),
            notice.effectiveAt());
    }
}
```

`PrivacyNoticeRepository`, `NoticeNotFoundException` và kiểu bản ghi được trả về là các thành phần ứng dụng tự định nghĩa. `findPublishedCurrent` phải thực sự lọc đúng phiên bản đã duyệt và thời gian hiệu lực; đoạn mã không tự thực hiện quá trình phê duyệt hoặc xác minh luật.

### 11.3. Controller ví dụ

```java
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/privacy/notices")
public class PrivacyNoticeController {
    private final PrivacyNoticeService service;

    public PrivacyNoticeController(PrivacyNoticeService service) {
        this.service = service;
    }

    @GetMapping("/{noticeId}/summary")
    public NoticeSummaryResponse getSummary(
            @PathVariable String noticeId,
            @RequestParam(defaultValue = "vi") String locale) {
        return service.publishedSummary(noticeId, locale);
    }
}
```

Cần **allowlist và xử lý locale/notice ID** ở server, hạn chế lộ nội dung bản nháp, cấu hình cache phù hợp và xử lý fallback khi không có bản dịch. Nếu API phục vụ một phiên bản cụ thể để chứng minh thông tin đã hiển thị ở thời điểm trước, đường tra cứu phiên bản phải được quản trị quyền và tính bất biến nội dung.

### 11.4. Mẫu HTML có liên kết rõ ràng

```html
<section aria-labelledby="privacy-brief-title">
  <h2 id="privacy-brief-title">Thông tin quyền riêng tư</h2>
  <p>
    Chúng tôi dùng email để gửi vé và thông báo về sự kiện này.
    Việc nhận bản tin là tùy chọn và được quản lý riêng.
  </p>
  <a href="/privacy/event-registration#data-use">
    Xem chi tiết cách sử dụng và chia sẻ dữ liệu đăng ký
  </a>
</section>

<label for="newsletter-choice">
  <input id="newsletter-choice" type="checkbox"
         name="newsletter" value="yes">
  Tôi muốn nhận bản tin về các sự kiện khác
</label>
```

Đây là ví dụ HTML giao diện, **không tự ghi nhận đồng ý hợp lệ**: backend cần kiểm tra cách người dùng lựa chọn, mục đích, nội dung, bằng chứng và các điều kiện khác khi hoạt động dựa vào đồng ý. Checkbox không được bật sẵn trong ví dụ. Không được đồng nhất việc bấm liên kết notice với lựa chọn nhận bản tin.

Nếu nội dung được render từ CMS, phải phòng ngừa nội dung HTML nguy hiểm (ví dụ XSS), phân quyền người biên tập và kiểm tra thay đổi trước xuất bản.

## 12. Kiểm tra tính nhất quán giữa notice và xử lý thực tế

Một notice đẹp có thể vẫn sai nếu hoạt động thực tế đã thay đổi.

**Ví dụ:** Trang nói “Chỉ dùng email để gửi vé”, nhưng code cũng chuyển email sang analytics hoặc CRM tiếp thị. Vấn đề không được giải quyết chỉ bằng cách đổi câu trên trang thành “có thể dùng để phân tích”; tổ chức còn phải đánh giá **mục đích mới, căn cứ, tính cần thiết, bên nhận, quyền và giới hạn xử lý**.

### 12.1. Liên kết với data inventory

Với mỗi hoạt động xử lý, cần biết:

```text
processing_activity_id
  -> fields collected / generated
  -> purpose and reviewed basis
  -> accountable owner
  -> systems and recipients
  -> retention and deletion paths
  -> applicable user rights / choices
  -> notice_id + version + relevant section
```

Mối liên hệ này giúp xác định **thay đổi kỹ thuật nào cần cập nhật thông báo** và phát hiện trường đã đưa vào API nhưng chưa được mô tả trong thông báo tương ứng.

### 12.2. Ma trận đối chiếu trước khi phát hành

| Thay đổi sản phẩm | Điều cần xác minh ở notice | Điều cần kiểm soát ngoài notice |
| --- | --- | --- |
| Thêm trường số điện thoại bắt buộc | Vì sao cần, được thông báo tại điểm thu chưa? | Tính cần thiết, căn cứ, validation, lưu giữ |
| Thêm lựa chọn SMS | Lớp đầu/contextual prompt có rõ mục đích? | Preference/consent khi áp dụng, provider, gửi đúng scope |
| Thêm analytics SDK | Có nêu dữ liệu, mục đích, bên nhận và lựa chọn thích hợp? | Chặn SDK cho đến khi đáp ứng điều kiện xử lý |
| Thay nhà cung cấp email | Thông tin bên nhận/nhóm bên nhận có cần cập nhật? | Hợp đồng, vai trò, địa điểm, bảo mật, xóa |
| Tăng thời hạn lưu hồ sơ | Tiêu chí và lời giải thích có còn chính xác? | Xác minh nghĩa vụ, tính cần thiết và lịch xóa |
| Thêm mục đích dự đoán hành vi | Có cần lớp đầu nhấn mạnh tác động và thông báo đầy đủ? | Xác định căn cứ, giảm dữ liệu, PIA/DPIA |
| Chuyển dữ liệu sang địa bàn khác | Thông tin chuyển dữ liệu phải cung cấp có được cập nhật? | Điều kiện chuyển dữ liệu và đánh giá bên nhận |
| Đổi quy trình yêu cầu xóa | Kênh liên hệ/hướng dẫn có còn hoạt động? | Workflow quyền, tích hợp các kho dữ liệu |

**Notice không hợp pháp hóa hồi tố một hoạt động đã thực hiện sai.** Cần đánh giá trước khi mở luồng mới, cập nhật thông báo đúng thời điểm và chỉ triển khai khi các điều kiện xử lý thực sự được đáp ứng.

## 13. Quản lý phiên bản, phát hành và thông báo thay đổi

Thông báo quyền riêng tư phải là **sản phẩm được quản trị**, không phải nội dung tự do mà bất kỳ team nào sửa cũng được.

### 13.1. Một quy trình thay đổi

```mermaid
flowchart TD
    A[Đề xuất tính năng / đối tác / mục đích] --> B[Owner cập nhật data flow và mục đích]
    B --> C[Privacy/Legal rà soát nghĩa vụ và mức ảnh hưởng]
    C --> D{Cần cập nhật thông báo?}
    D -->|Có| E[Soạn lớp đầu, chi tiết và prompt theo ngữ cảnh]
    D -->|Không| F[Ghi lý do không cần cập nhật]
    E --> G[Review tính chính xác, ngôn ngữ, accessibility]
    G --> H[Phê duyệt và gắn phiên bản hiệu lực]
    H --> I[Đồng bộ web/mobile/API/các ngôn ngữ]
    F --> J[Kiểm tra control xử lý đã đáp ứng]
    I --> J
    J --> K[Kiểm thử trước phát hành]
    K --> L[Theo dõi và lưu bằng chứng phiên bản]
```

Một notice được phê duyệt cần có **người chịu trách nhiệm, nội dung chính xác, ngày hiệu lực, phạm vi xử lý và trạng thái**. Người soạn UX có thể hỗ trợ độ rõ ràng; quyết định pháp lý/căn cứ cần người có thẩm quyền đánh giá.

### 13.2. Phiên bản không phải công cụ “giữ consent cũ cho mọi mục đích mới”

Nếu đổi một lỗi chính tả, có thể cập nhật phiên bản nội dung theo chính sách quản trị. Nếu bổ sung mục đích độc lập hoặc bên nhận có ảnh hưởng đáng kể, cần đánh giá liệu phải **thông báo bổ sung, thu lựa chọn mới hoặc các điều kiện khác** theo luật.

Không chỉ thay `noticeVersion=3` trên backend rồi coi mọi user trước đây đã đọc phiên bản 3. Phải phân biệt:

- Phiên bản **được xuất bản**.
- Phiên bản **được trình bày** trong một sự kiện hoặc hành trình khi cần chứng minh.
- Phiên bản **liên quan đến lựa chọn đã ghi nhận**, nếu cơ sở xử lý dựa vào đồng ý.
- Phiên bản **hiện hành cho người mới**.
- Tính phù hợp của hoạt động **đã bắt đầu trước đó** khi mục đích/điều kiện thay đổi.

### 13.3. Những kênh cần đồng bộ

Một lần thay đổi có thể ảnh hưởng website, app mobile, email onboarding, kiosk, biểu mẫu giấy, script tổng đài, API dành cho đối tác, trang chính sách của dịch vụ con và nội dung ở ngôn ngữ khác.

Không phát hành một privacy notice mới trên web trong khi ứng dụng mobile vẫn hiển thị bản cũ sai mục đích suốt nhiều tháng. Có thể dùng một content registry tập trung, API hoặc checklist phát hành để điều phối, nhưng phải kiểm thử **nội dung cuối cùng người dùng thực sự thấy**.

## 14. Bằng chứng hiển thị: đủ để giải trình nhưng không theo dõi quá mức

Đôi khi tổ chức cần chứng minh phiên bản thông báo đã được cung cấp theo cách phù hợp tại thời điểm thu thập dữ liệu. Cần tránh phản ứng quá mức bằng cách ghi toàn bộ lịch sử cuộn trang, tọa độ chuột, IP và ảnh chụp màn hình của từng người.

**Ví dụ metadata tối thiểu có thể cân nhắc:**

```json
{
  "noticeId": "event-registration",
  "noticeVersion": "2026-11-v2",
  "locale": "vi",
  "flowId": "event-registration-web",
  "displayEvent": "FIRST_LAYER_RENDERED",
  "recordedAt": "2026-11-30T09:00:00Z"
}
```

Đây là **sự kiện kỹ thuật về hiển thị**, không chứng minh người dùng đã đọc/hiểu hoặc đã đồng ý. Nếu liên kết với người dùng, event này là dữ liệu cá nhân và phải có mục đích, quyền truy cập, hạn lưu phù hợp. Có trường hợp chỉ cần bằng chứng hệ thống đã phân phối bản thông báo tại một phiên bản, không cần lưu sự kiện cá nhân.

### 14.1. Những câu hỏi trước khi lưu bằng chứng

- Phải chứng minh **nội dung được công bố và có thể truy cập**, hay phải chứng minh **lựa chọn cá nhân được ghi nhận**?
- Luật, hợp đồng hoặc quy trình giải trình thực sự cần mức bằng chứng nào?
- Có thể lưu phiên bản nội dung cùng lịch sử phát hành mà không theo dõi từng người không?
- Nếu cần tham chiếu người dùng, có thể dùng mã định danh nội bộ và hạn chế quyền tra cứu không?
- Thời hạn lưu sự kiện là bao lâu, và nó có bị gửi sang analytics/SDK không?
- Nếu người dùng thay đổi ngôn ngữ hoặc dùng app offline, làm sao biết bản nào đã được hiển thị?

**Không tạo sự kiện `CONSENT_GRANTED` chỉ vì `NOTICE_VIEWED`.** Đây là hai hành vi và hai loại bằng chứng khác nhau.

## 15. Quyền của chủ thể dữ liệu phải tìm thấy được từ lớp đầu

Layered notice cần tạo đường đi thực tế đến việc thực hiện quyền, không chỉ mô tả quyền ở cuối trang.

Ví dụ người dùng có thể cần:

- Xem thông tin về hoạt động xử lý, truy cập hoặc nhận bản sao dữ liệu trong phạm vi quyền áp dụng.
- Yêu cầu sửa dữ liệu không chính xác.
- Yêu cầu xóa hoặc hạn chế xử lý theo điều kiện và ngoại lệ hợp lệ.
- Phản đối một số hoạt động xử lý khi luật cho phép.
- Thay đổi/rút lựa chọn nếu hoạt động dựa vào đồng ý.
- Liên hệ đầu mối riêng tư hoặc cơ quan giải quyết khiếu nại theo quy định áp dụng.

**Thiết kế liên kết phù hợp:** từ form hoặc trang chi tiết người dùng có thể đi tới **“Yêu cầu truy cập hoặc xóa dữ liệu”**, **“Quản lý nhận bản tin”**, **“Liên hệ về quyền riêng tư”**, thay vì phải tìm trong nhiều cấp menu.

### 15.1. Khi có yêu cầu xóa

Thông báo có thể giải thích rằng dữ liệu phục vụ bản tin và dữ liệu chứng từ giao dịch có **căn cứ/thời hạn độc lập**. Khi người dùng yêu cầu xóa, hệ thống phải tra cứu data inventory, xác định nơi lưu và ngoại lệ hợp lệ rồi xử lý; không được dùng câu trong notice để tự kết luận rằng “tất cả dữ liệu có thể giữ vô thời hạn”.

**Thông báo là lời giải thích**, còn thực thi quyền cần quy trình có người chịu trách nhiệm, các hệ thống tham gia, bằng chứng thao tác và phản hồi trạng thái trung thực.

## 16. Trường hợp dữ liệu được thu gián tiếp

Một tình huống khó là tổ chức **nhận dữ liệu cá nhân từ đối tác, hệ thống khác, nguồn công khai hoặc dữ liệu suy luận**, chứ không có màn hình thu trực tiếp từ chủ thể.

Ở đây, “lớp đầu tại điểm thu” có thể không tồn tại. Cần xác định nghĩa vụ minh bạch, thời điểm, ngoại lệ và kênh thông báo theo khung pháp luật áp dụng.

Ví dụ:

- Dữ liệu được đối tác chuyển để hoàn thành một quy trình liên quan người dùng.
- Hệ thống tạo điểm phân nhóm dựa trên nhiều sự kiện.
- Tổ chức nhận thông tin liên hệ từ cơ quan hoặc doanh nghiệp khác trong một nhiệm vụ được phép.
- Một kho dữ liệu công khai được kết hợp với dữ liệu tài khoản.

Các bước thiết kế:

1. Xác minh nguồn, vai trò pháp lý của các bên, mục đích và cơ sở xử lý.
2. Xác định **người cần được thông báo**, loại thông tin và thời điểm theo quy định áp dụng.
3. Chọn kênh dễ tiếp cận: email khi phù hợp, ứng dụng khi người dùng đăng nhập, thư, cổng tra cứu hoặc phương án đặc thù được cho phép.
4. Tạo bản tóm tắt trọng tâm cho ngữ cảnh liên quan, liên kết đến bản đầy đủ.
5. Đánh giá các ngoại lệ hợp lệ nếu có; **không tự xem “khó liên hệ” là miễn nghĩa vụ**.
6. Ghi nhận quyết định và kiểm tra hoạt động xử lý thực tế.

Trong GDPR, Điều 13 và Điều 14 phân biệt một số nghĩa vụ thông tin khi dữ liệu **được thu từ chủ thể** và **không được thu từ chủ thể**. Đây là ví dụ tham khảo về cấu trúc pháp lý; dự án tại Việt Nam hoặc địa bàn khác phải kiểm tra luật hiện hành của chính mình.

## 17. Nhóm người dùng và dữ liệu có rủi ro cao

Một layered notice hiệu quả cần phù hợp với người tiếp nhận thông tin, không chỉ loại sản phẩm.

### 17.1. Trẻ em và người cần hỗ trợ

Nếu dịch vụ dành cho trẻ em hoặc nhóm người dùng dễ bị tổn thương, phải xem xét mức độ dễ hiểu, ngôn ngữ, biểu tượng, thiết kế tương tác và yêu cầu pháp lý riêng về người đại diện, độ tuổi hoặc bảo vệ dữ liệu đặc biệt.

Không giả định một hình minh họa dễ thương có thể thay nội dung đầy đủ, hoặc việc trẻ bấm một nút đồng nghĩa đáp ứng mọi điều kiện đồng ý. Có thể cần nhiều cách trình bày cho các nhóm người liên quan.

### 17.2. Dữ liệu sức khỏe, sinh trắc học, vị trí chính xác

Các dữ liệu đặc biệt hoặc xử lý có mức tác động cao thường đòi hỏi **ngữ cảnh rõ ràng hơn và quyền truy cập chặt hơn**, bên cạnh các điều kiện xử lý bổ sung theo luật.

Ví dụ ứng dụng chăm sóc sức khỏe cho phép tải ảnh xét nghiệm: lớp đầu nên chỉ rõ ảnh được dùng để làm gì, ai xem, có gửi ra ngoài không; lớp chi tiết giải thích về bên nhận, thời hạn và quyền. Nếu bổ sung mô hình suy luận để phân loại rủi ro, cần đánh giá mục đích và rủi ro mới chứ không chỉ sửa một câu “cải thiện dịch vụ”.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đặt link privacy ở footer | Người dùng khó biết mục đích ngay tại điểm thu | Tóm tắt ngắn ở ngữ cảnh liên quan, link trực tiếp |
| Đưa toàn bộ thông báo thành một modal rất dài | Quá tải, dễ bỏ qua, khó đọc trên mobile | Lớp đầu trọng tâm và lớp chi tiết có cấu trúc |
| Che việc chia sẻ quảng cáo vào accordion sâu | Người dùng có thể không hiểu điều đáng chú ý | Đưa xử lý bất ngờ/quan trọng lên nơi dễ thấy |
| Coi mở notice là đồng ý | Nhầm minh bạch với căn cứ xử lý | Tách notice, lựa chọn và lưu bằng chứng tương ứng |
| Đưa mục đích “cải thiện trải nghiệm” chung chung | Không giải thích xử lý cụ thể | Viết mục đích có thể kiểm chứng, gắn trường và bên nhận |
| Mô tả một nơi lưu nhưng bỏ qua đối tác | Notice không khớp luồng thực tế | Liên kết data inventory và review tích hợp |
| “Chúng tôi không bao giờ chia sẻ” dù có nhà cung cấp | Gây hiểu sai, thiếu minh bạch | Nêu bên nhận/nhóm bên nhận và phạm vi thực tế |
| Tạo popup sau khi SDK đã gửi dữ liệu | Thông báo quá muộn | Thông báo và kiểm tra điều kiện trước xử lý |
| Dùng cùng một notice cho mọi tính năng không liên quan | Mất ngữ cảnh và mục đích chi tiết | Có lớp đầu riêng theo flow, nội dung đầy đủ được liên kết |
| Nội dung tiếng Anh mới, tiếng Việt cũ | Thông tin người dùng thấy không nhất quán | Quản lý phiên bản và quy trình dịch đồng bộ |
| Chỉ phục vụ bản chi tiết qua QR code | Người không có thiết bị/mạng khó truy cập | Có phương thức thay thế phù hợp |
| Bắt người dùng đồng ý mới được đọc notice | Đảo ngược minh bạch và lựa chọn | Cho truy cập thông báo trước quyết định |
| Không quản lý phiên bản khi thay mục đích | Không biết bản nào áp dụng; không xem xét điều kiện mới | Registry, review, ngày hiệu lực và lịch sử xuất bản |
| Lưu từng thao tác cuộn chuột “để chứng minh đã đọc” | Tạo dữ liệu hành vi thừa | Chỉ ghi bằng chứng thực sự cần, có hạn lưu |
| Link quyền riêng tư dẫn trang lỗi hoặc không tìm thấy | Quyền chỉ tồn tại trên giấy | Kiểm thử link, kênh yêu cầu và hành trình thực tế |

## 19. Kiểm thử layered notice

Cần kiểm tra cả **nội dung** lẫn **cách người dùng trải nghiệm**.

### 19.1. Ma trận kiểm thử chấp nhận

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Người dùng mở form đăng ký | Tóm tắt mục đích chính thấy được gần nơi thu dữ liệu |
| Chọn xem chi tiết | Link mở đúng thông báo/section theo ngữ cảnh, không phải trang rỗng |
| Người dùng từ chối bản tin | Vẫn đăng ký vé nếu đáp ứng điều kiện khác, không có luồng tiếp thị dựa trên lựa chọn bị từ chối |
| Bật SMS | Giải thích số điện thoại xuất hiện đúng lúc; chỉ thu khi cần |
| Màn hình mobile nhỏ | Nội dung không bị che, link và checkbox dùng được |
| Dùng bàn phím hoặc screen reader | Tiêu đề, focus, nhãn và điều hướng hợp lý |
| Ngôn ngữ Việt/Anh | Mục đích và điều kiện cốt lõi nhất quán, không dùng bản lỗi thời |
| API thêm một bên nhận | Có đánh giá tác động và bản notice được cập nhật trước thời điểm cần |
| SDK thu dữ liệu tùy chọn | Không truyền dữ liệu trước khi điều kiện xử lý được đáp ứng |
| Người dùng thực hiện quyền | Có đường dẫn hoạt động tới kênh xử lý đúng |
| Trang chi tiết thay phiên bản | Thời điểm, trạng thái xuất bản và bản được hiển thị có thể kiểm tra |
| Hệ thống offline/kiosk | Có phương thức thông báo phù hợp dù không mở internet |
| Dữ liệu thu gián tiếp | Có quyết định về nghĩa vụ, thời điểm và kênh thông báo theo luật áp dụng |

### 19.2. Test tích hợp cho notice API

Ví dụ kiểm tra DTO trả về đủ dữ liệu để frontend hiển thị lớp đầu và link:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class NoticeSummaryResponseTest {
    @Test
    void publishedSummaryHasUsableDetailsLink() {
        var response = new NoticeSummaryResponse(
            "event-registration",
            "2026-11-v2",
            "vi",
            "Thông tin quyền riêng tư khi đăng ký",
            "Email được dùng để gửi vé.",
            URI.create("/privacy/event-registration#data-use"),
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertEquals("vi", response.locale());
        assertTrue(response.summary().contains("Email"));
        assertTrue(response.detailsUrl().toString()
                .contains("#data-use"));
    }
}
```

Test này chỉ xác minh cấu trúc dữ liệu mẫu, **không chứng minh đường dẫn thực sự mở, nội dung đã đầy đủ hay người dùng đọc được**. Cần thêm integration test kiểm tra endpoint trả đúng bản `APPROVED`, frontend render/anchor đúng, đánh giá accessibility và test end-to-end với các luồng thu dữ liệu.

### 19.3. Đo hiệu quả nhưng không tối ưu sai mục tiêu

Có thể theo dõi:

- Tỷ lệ người dùng tìm được thông tin họ quan tâm trong một bài usability test.
- Mức độ hiểu đúng **ai xử lý, vì sao và có lựa chọn gì** qua câu hỏi ngắn.
- Tỷ lệ link tới trang chi tiết hoạt động, số lỗi 404, lỗi locale/phiên bản.
- Số tính năng hoặc consumer đã thay đổi nhưng notice chưa được rà soát.
- Số phát hiện dữ liệu thực tế không khớp nội dung thông báo.
- Kết quả kiểm thử bàn phím, screen reader và thiết bị nhỏ.
- Số yêu cầu quyền riêng tư không thể hoàn tất vì hướng dẫn hoặc kênh liên hệ sai.

**Không coi tỷ lệ đồng ý cao hoặc tỷ lệ click vào notice thấp là thành công.** Nếu mục tiêu sản phẩm là khiến người dùng bỏ qua lựa chọn hoặc không đọc phần quan trọng, thông báo đã đi sai mục đích. Việc đo lường bản thân cũng cần tối thiểu hóa, tránh thêm hệ thống theo dõi hành vi đọc nội dung mà không có căn cứ.

## 20. Layered notice trong PIA/DPIA và Privacy by Design

**Privacy by Design** đòi hỏi tính minh bạch được thiết kế ngay khi xác định mục đích và dòng dữ liệu. Layered notice không phải bước dán một liên kết vào cuối sprint.

Một **PIA/DPIA** hoặc đánh giá tương ứng, khi yêu cầu theo khung pháp luật và mức rủi ro, có thể hỏi:

1. Mục đích xử lý đã đủ rõ để giải thích trong một hoặc hai câu đầu không? Nếu không, có cần **phân tách mục đích**?
2. Nhóm dữ liệu nào có rủi ro cao hoặc có thể gây bất ngờ? Có cần thông báo đúng ngữ cảnh và biện pháp bổ sung?
3. Dữ liệu được thu trực tiếp hay gián tiếp? Người dùng có đường tiếp cận thông tin phù hợp không?
4. Những bên nhận, hệ thống phân tích, SDK, địa điểm xử lý và hạn lưu nào phải được giải thích?
5. Người dùng có thể thực hiện quyền hoặc rút lựa chọn (khi áp dụng) bằng cách nào?
6. Nhóm dễ bị tổn thương có hiểu nội dung, có phương thức hỗ trợ tiếp cận không?
7. Khi phạm vi xử lý thay đổi, notice, consent/preference, data catalog và hệ thống thực tế được cập nhật cùng nhau ra sao?
8. Nếu phát hiện nội dung thông báo không đúng thực tế, ai có thẩm quyền tạm dừng luồng, sửa, đánh giá tác động và phản hồi phù hợp?

**Một thông báo rõ không thể biến việc thu thập quá mức thành cần thiết.** Nếu người dùng phải đọc năm lớp giải thích mới hiểu vì sao sản phẩm yêu cầu GPS liên tục, câu hỏi kỹ thuật và nghiệp vụ vẫn là **có thực sự cần GPS liên tục không?**

## 21. Bài tập vận dụng

### Bài tập 1 — Viết lớp đầu cho biểu mẫu

**Bối cảnh:** Ứng dụng bán vé yêu cầu email để gửi vé, có nhà cung cấp gửi thư. Người dùng có thể chọn nhận bản tin tùy chọn. Trang chỉ ghi: “Bằng việc tiếp tục, bạn đồng ý tất cả chính sách.”

**Yêu cầu:** Viết lớp tóm tắt 2–4 câu, một liên kết có nhãn rõ và cách tách lựa chọn bản tin. Liệt kê ít nhất bốn nội dung cần trình bày trong lớp chi tiết.

**Gợi ý:** Phân biệt email gửi vé với bản tin; giải thích bên nhận và thời hạn theo dữ liệu thực tế; đưa kênh quyền và thông tin về tổ chức chịu trách nhiệm trong lớp chi tiết; không dùng “tiếp tục = đồng ý mọi mục đích”.

### Bài tập 2 — Vị trí chính xác trên mobile

**Bối cảnh:** Người dùng tìm cửa hàng gần nhất. Khi mở app, SDK vị trí đã được kích hoạt trước khi hiển thị bất kỳ giải thích nào; một popup xuất hiện sau đó với nội dung “Cho phép truy cập để cải thiện trải nghiệm”.

**Yêu cầu:** Mô tả những sai lệch và thiết kế lại thời điểm hiển thị thông báo, lựa chọn và dòng dữ liệu.

**Gợi ý:** Nêu mục đích tìm điểm gần nhất, chỉ yêu cầu vị trí khi bật chức năng, cân nhắc vị trí gần đúng/thành phố, không gửi dữ liệu trước khi đáp ứng điều kiện, giải thích liệu có chạy nền hay không, cập nhật lớp chi tiết và kiểm thử network.

### Bài tập 3 — Notice không khớp nhà cung cấp

**Bối cảnh:** Trang quyền riêng tư nói “Chúng tôi không chia sẻ dữ liệu với bên thứ ba”, nhưng hệ thống dùng email provider, công cụ hỗ trợ khách hàng và SDK phân tích.

**Yêu cầu:** Liệt kê bước kiểm kê luồng, phân loại vai trò/bên nhận, quyết định cập nhật notice và các điều kiện cần đánh giá ngoài việc sửa văn bản.

**Gợi ý:** Kiểm tra dữ liệu nào đi tới mỗi bên, mục đích, căn cứ, hợp đồng, địa điểm xử lý, hạn lưu, quyền và lựa chọn; dừng hoặc điều chỉnh luồng không phù hợp. Không chỉ sửa câu thành “chúng tôi có thể chia sẻ bất kỳ dữ liệu nào”.

### Bài tập 4 — Thiết kế cấu trúc lớp chi tiết

**Bối cảnh:** Ứng dụng giáo dục lưu tài khoản học sinh, tiến độ học, log bảo mật và dữ liệu học tập. Một số người dùng là trẻ em.

**Yêu cầu:** Đề xuất nhóm mục nội dung chi tiết, các điểm cần nhấn mạnh ở lớp đầu và cách kiểm thử khả năng hiểu/tiếp cận.

**Gợi ý:** Mục đích từng nhóm dữ liệu; ai xem tiến độ; có chia sẻ giáo viên/phụ huynh/đối tác hay không; thời hạn; quyền và người đại diện khi áp dụng; ngôn ngữ rõ và kiểm thử với nhóm người tiếp nhận phù hợp.

### Bài tập 5 — Quản lý phiên bản

**Bối cảnh:** Sản phẩm thêm nhà cung cấp gửi SMS và chức năng nhắc lịch tùy chọn, trong khi app cũ và website đang hiển thị hai phiên bản thông báo khác nhau.

**Yêu cầu:** Lập một kế hoạch phát hành cập nhật lớp đầu, lớp chi tiết và prompt; chỉ rõ ai phê duyệt, cách đồng bộ locale và điều kiện bật tính năng.

**Gợi ý:** Mô tả mục đích SMS, trường phone, bên nhận, lưu giữ/quyền; xác minh cơ sở xử lý; chọn version/effectiveAt; thử web/mobile; không bật luồng mới khi thông tin và điều kiện xử lý còn thiếu.

### Bài tập 6 — Thu dữ liệu gián tiếp

**Bối cảnh:** Công ty nhận danh sách liên hệ từ đối tác để cung cấp một dịch vụ, không có form người dùng của chính mình.

**Yêu cầu:** Xác định việc phải kiểm tra trước khi chọn kênh thông báo nhiều lớp, nội dung quan trọng nào cần giải thích và trường hợp nào cần tham vấn pháp lý.

**Gợi ý:** Kiểm tra nguồn, vai trò, căn cứ, nghĩa vụ/thời điểm thông báo theo luật; cách người bị ảnh hưởng tiếp cận bản tóm tắt và chi tiết; các ngoại lệ không được tự giả định; kiểm tra phạm vi chia sẻ, giữ/xóa và quyền.

## 22. Checklist trước khi công bố một layered notice

- [ ] Mỗi thông báo được liên kết với **hoạt động xử lý và mục đích** có thật, không chỉ một nhãn chung.
- [ ] Lớp đầu xuất hiện tại thời điểm/điểm thu phù hợp, có tên tổ chức, mục đích và thông tin quan trọng theo bối cảnh.
- [ ] Nội dung bất ngờ hoặc tác động cao không bị giấu sâu hoặc mô tả bằng từ mơ hồ.
- [ ] Lớp chi tiết đầy đủ theo nghĩa vụ áp dụng: dữ liệu, căn cứ, bên nhận, thời hạn, quyền và liên hệ.
- [ ] Liên kết lớp đầu → lớp chi tiết hoạt động và dẫn đúng ngữ cảnh/section.
- [ ] Notice và cơ chế đồng ý/lựa chọn được **tách biệt**, không xem lượt xem notice là đồng ý.
- [ ] Tính năng tùy chọn có giải thích riêng, chỉ thu dữ liệu/khởi động SDK khi đáp ứng điều kiện.
- [ ] Thông báo đúng ngữ cảnh xuất hiện **trước** xử lý mới đáng chú ý, không phải sau khi dữ liệu đã được gửi.
- [ ] Nội dung dễ đọc trên mobile, dùng bàn phím/screen reader và có phương án cho người không truy cập internet khi cần.
- [ ] Các bản dịch nhất quán về mục đích, bên nhận, hạn lưu và quyền; không fallback âm thầm sang bản cũ sai.
- [ ] Thông báo cho dữ liệu thu gián tiếp được đánh giá về kênh, thời điểm và ngoại lệ theo pháp luật áp dụng.
- [ ] Có owner, trạng thái phê duyệt, phiên bản hiệu lực, lịch sử xuất bản và cơ chế rollback phù hợp.
- [ ] Privacy notice được đối soát với data inventory, API, DB, queue, SDK, analytics, đối tác và retention policy.
- [ ] Khi thêm field/mục đích/bên nhận/thời hạn, có bước review notice và các điều kiện xử lý **trước khi phát hành**.
- [ ] Link thực hiện quyền truy cập/sửa/xóa hoặc liên hệ riêng tư hoạt động thực tế.
- [ ] Bằng chứng hiển thị chỉ lưu mức cần thiết; không biến sự kiện đọc notice thành theo dõi hành vi thừa.
- [ ] Có kiểm thử nội dung, accessibility, usability, link, phiên bản, locale và luồng dữ liệu thực tế.
- [ ] Với xử lý rủi ro cao, PIA/DPIA hoặc đánh giá tương ứng được xem xét theo nghĩa vụ và bối cảnh.

## 23. Những điều cần ghi nhớ

1. **Layered notice là phương pháp trình bày minh bạch, không phải một căn cứ xử lý.** Nó giúp người dùng nắm điều cốt lõi ngay lúc cần và có thể tìm thông tin đầy đủ.
2. **Lớp đầu phải ngắn nhưng trung thực**, chỉ ra mục đích và điều quan trọng; lớp chi tiết phải đủ thông tin, có tổ chức và dễ truy cập.
3. **Just-in-time notice hỗ trợ giải thích ở thời điểm thích hợp**, đặc biệt khi mở tính năng thu dữ liệu mới; nó không thể hợp thức hóa xử lý đã xảy ra trước đó.
4. **Đã được thông báo không đồng nghĩa đã đồng ý.** Consent, căn cứ xử lý, giới hạn mục đích, quyền và việc thực thi lựa chọn vẫn phải được quản lý riêng.
5. **Thông báo phải khớp hệ thống thực**, gồm nhà cung cấp, SDK, log, analytics, retention, archive và quyền của chủ thể. Nội dung thay đổi theo sản phẩm, phải có owner, phiên bản và kiểm thử.
6. **Quyền riêng tư là trách nhiệm xuyên vòng đời:** không chỉ giải thích dữ liệu được thu để làm gì mà còn giải thích chia sẻ với ai, giữ đến khi nào và người có dữ liệu thực hiện quyền ra sao.

> **Câu hỏi thiết kế quan trọng nhất:** “Ở thời điểm người dùng cung cấp hoặc cho phép sử dụng dữ liệu này, họ có nhìn thấy lời giải thích **ngắn, chính xác và đủ quan trọng** về việc gì sắp xảy ra—và có thể mở ngay phần chi tiết, quyền và lựa chọn liên quan mà không cần tự tìm kiếm không?”
