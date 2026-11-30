# Phân biệt cookie cần thiết và không cần thiết

Một website có thể cần lưu trạng thái đăng nhập, nội dung giỏ hàng hoặc lựa chọn về quyền riêng tư để hoạt động đúng. Cùng lúc, website có thể muốn đo hành vi người dùng, thử nghiệm giao diện, cá nhân hóa quảng cáo và theo dõi chuyển đổi. Những mục đích này **không có cùng mức độ cần thiết**, dù chúng đều có thể sử dụng cookie hoặc công nghệ tương đương.

Trong chủ đề **Cookie, tracking và analytics** của module **SECURITY_DATA_PROTECTION_PRIVACY**, việc phân loại đúng là một bước quan trọng của **Privacy by Design**: xác định rõ mục đích, giảm thu thập, minh bạch với người dùng, kiểm soát chia sẻ cho bên thứ ba, thiết lập thời hạn lưu và tôn trọng lựa chọn của chủ thể dữ liệu. Câu hỏi trung tâm không phải “cookie này có hữu ích cho doanh nghiệp không?”, mà là **“có thực sự cần công nghệ hoặc hoạt động này để cung cấp chức năng mà người dùng đã yêu cầu không?”**

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa cookie/công nghệ lưu trữ **cần thiết cho dịch vụ** và cookie/công nghệ **không cần thiết**.
- Phân loại theo **mục đích và hành vi xử lý thực tế**, thay vì theo tên nhà cung cấp, thời hạn tồn tại hoặc first-party/third-party.
- Nhận diện các trường hợp ranh giới như chống gian lận, ghi nhớ tùy chọn, theo dõi lỗi, analytics và dịch vụ nhúng.
- Thiết kế việc hỏi, lưu, áp dụng và rút lại lựa chọn quyền riêng tư cho những hoạt động cần sự đồng ý theo quy định áp dụng.
- Kiểm thử để xác nhận công cụ tracking không chạy trước khi được phép và đã ngừng khi người dùng thay đổi lựa chọn.

## 1. Trước tiên, cookie và tracking là gì?

**Cookie** là dữ liệu nhỏ mà trình duyệt lưu và có thể gửi kèm yêu cầu đến một miền phù hợp. Cookie có thể giúp duy trì phiên làm việc, nhớ tùy chọn hoặc gắn nhiều lượt truy cập với cùng một định danh. Nhưng tracking không chỉ tồn tại dưới dạng cookie.

| Công nghệ hoặc cơ chế | Ví dụ sử dụng | Điều cần lưu ý |
| --- | --- | --- |
| HTTP cookie | Phiên đăng nhập, trạng thái giỏ hàng, mã nhận diện quảng cáo | Có thể đặt từ phía server hoặc JavaScript; thuộc tính như Secure, HttpOnly, SameSite ảnh hưởng tới bảo vệ kỹ thuật chứ không tự quyết định tính cần thiết |
| Local storage / IndexedDB | Ghi nhớ lựa chọn, lưu mã nhận diện hoặc trạng thái ứng dụng | Không phải cookie nhưng vẫn có thể lưu định danh và hỗ trợ theo dõi |
| SDK trong ứng dụng di động | Analytics, đo tương tác, báo lỗi, quảng cáo | Có thể truy cập định danh thiết bị hoặc gửi sự kiện về nhà cung cấp |
| Pixel / beacon | Báo rằng một trang được mở hoặc một chuyển đổi đã xảy ra | Có thể phát sinh yêu cầu tới bên thứ ba dù không đặt cookie |
| Fingerprinting | Kết hợp thông tin thiết bị, trình duyệt, font, IP hoặc đặc điểm môi trường | Có thể nhận diện/lặp lại nhận diện mà không cần cookie truyền thống |
| Server-side tracking | Server chuyển sự kiện và định danh tới dịch vụ analytics/quảng cáo | Không được tự coi là cần thiết chỉ vì trình duyệt không trực tiếp tải script |

**Điểm mấu chốt:** việc không đặt cookie không đồng nghĩa không xử lý dữ liệu cá nhân, không theo dõi hoặc không cần xem xét cơ sở pháp lý. Ngược lại, không phải mọi cookie đều phục vụ tracking. Phân loại phải xét **mục đích, dữ liệu được xử lý, bên nhận và cách hệ thống thực sự vận hành**.

## 2. “Cần thiết” phải được hiểu từ góc độ dịch vụ người dùng yêu cầu

Trong nhiều khung quy định về quyền riêng tư và truy cập/lưu trữ thông tin trên thiết bị, có ngoại lệ cho hoạt động **thực sự cần thiết** để truyền thông tin hoặc cung cấp một dịch vụ mà người dùng chủ động yêu cầu. Phạm vi và điều kiện áp dụng cụ thể khác nhau theo khu vực pháp lý. Vì vậy, bảng phân loại trong bài là **mô hình đánh giá kỹ thuật và sản phẩm**, không phải kết luận pháp lý tự động cho mọi quốc gia.

Một hoạt động thường có cơ sở được xem là cần thiết khi:

1. Gắn trực tiếp với một chức năng người dùng đang yêu cầu, như đăng nhập, thanh toán hoặc lưu hàng trong giỏ.
2. Nếu thiếu hoạt động đó, chức năng được yêu cầu sẽ **không thể thực hiện đúng hoặc an toàn ở mức hợp lý**.
3. Chỉ thu thập và lưu lượng dữ liệu **tối thiểu đủ cho chức năng**; không lồng ghép mục đích thứ hai.
4. Không duy trì định danh hoặc thời hạn lưu lâu hơn mức cần cho mục đích đó.
5. Có thể giải thích cụ thể **vì sao hoạt động cần thiết**, thay vì chỉ ghi “cải thiện trải nghiệm”.

Một hoạt động thường thuộc nhóm **không cần thiết** nếu mục đích chính là phân tích hành vi để tối ưu kinh doanh, quảng cáo, đo chuyển đổi, tạo hồ sơ người dùng, gợi ý nội dung dựa trên theo dõi hoặc theo dõi xuyên website. Các hoạt động này có thể mang lại giá trị lớn nhưng **giá trị kinh doanh không đủ để biến chúng thành thiết yếu cho dịch vụ được yêu cầu**.

### Phân biệt ba câu hỏi dễ bị trộn lẫn

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Có ích không? | Hoạt động tạo lợi ích cho sản phẩm hoặc tổ chức | Analytics giúp biết trang nào ít người dùng |
| Có cần cho chức năng người dùng yêu cầu không? | Chức năng có phụ thuộc thật sự vào hoạt động đó không? | Cookie phiên giúp người dùng duy trì đăng nhập |
| Có được phép thực hiện theo quy định không? | Có căn cứ, thông báo, lựa chọn và kiểm soát phù hợp không? | Hoạt động analytics có thể cần đồng ý trước khi triển khai trong bối cảnh nhất định |

**Không đồng nhất “không cần thiết” với “bị cấm”.** Hoạt động không cần thiết vẫn có thể được sử dụng khi đáp ứng yêu cầu pháp lý và quyền lựa chọn phù hợp. Tương tự, gọi một hoạt động là “cần thiết” không miễn trừ các nghĩa vụ bảo mật, tối thiểu hóa, minh bạch và thời hạn lưu dữ liệu.

## 3. Bảng phân loại các mục đích thường gặp

Các ví dụ dưới đây là **định hướng phân tích**, cần kiểm tra thiết kế và phạm vi sử dụng thực tế trước khi kết luận.

| Mục đích | Phân loại thường gặp | Lý do và điều kiện cần xem xét |
| --- | --- | --- |
| Duy trì phiên đăng nhập | **Cần thiết** cho chức năng đăng nhập | Chỉ duy trì phiên xác thực; không dùng cùng định danh để quảng cáo hoặc phân tích chéo |
| Giữ sản phẩm trong giỏ hàng | **Cần thiết** cho chức năng giỏ hàng | Lưu giỏ ở mức và thời hạn hợp lý; không kèm tracking hành vi ngoài giỏ |
| Phân phối lưu lượng hoặc duy trì phiên qua máy chủ | **Có thể cần thiết** | Dùng để cung cấp dịch vụ ổn định, không gắn mục đích profiling |
| Lưu lựa chọn từ chối/đồng ý tracking | **Thường cần thiết** để ghi nhận lựa chọn quyền riêng tư | Chỉ lưu trạng thái và thông tin tối thiểu; không biến thành định danh để quảng cáo |
| Phòng chống tấn công, gian lận trong giao dịch | **Có thể cần thiết** | Phải chứng minh phạm vi an ninh thực sự cần, tránh dùng danh nghĩa bảo mật để theo dõi chung |
| Nhớ ngôn ngữ do người dùng chọn | **Có thể cần thiết** cho tùy chọn đã yêu cầu | Chỉ nhớ ngôn ngữ, thời hạn hợp lý; nếu chỉ phục vụ cá nhân hóa tự suy đoán, cần đánh giá lại |
| Analytics về lượt truy cập, đường đi và thời gian ở lại | **Thường không cần thiết** | Dùng để đo lường/điều chỉnh sản phẩm; một số chế độ đo lường giới hạn có thể có ngoại lệ riêng tùy quy định |
| Theo dõi hiệu năng chi tiết ở cấp cá nhân | **Thường không cần thiết** nếu phục vụ phân tích trải nghiệm | Cần tách log chẩn đoán tối thiểu cho vận hành khỏi profiling hành vi |
| A/B testing và tối ưu chuyển đổi | **Thường không cần thiết** | Phục vụ thử nghiệm và tối ưu kinh doanh, trừ khi có đánh giá cụ thể về chức năng |
| Cá nhân hóa nội dung dựa trên lịch sử hành vi | **Thường không cần thiết** | Theo dõi và tạo hồ sơ ngoài thao tác trực tiếp hiện tại |
| Quảng cáo theo hành vi, retargeting | **Không cần thiết** cho dịch vụ chính | Nhận diện, phân khúc hoặc chia sẻ để quảng cáo |
| Pixel đo chuyển đổi, liên kết dữ liệu với mạng quảng cáo | **Không cần thiết** cho dịch vụ chính | Có thể gửi định danh, IP, URL và sự kiện cho đối tác |
| Nút chia sẻ mạng xã hội tải SDK theo dõi ngay khi mở trang | **Không cần thiết** ở trạng thái mặc định | Người dùng chưa yêu cầu sử dụng chức năng chia sẻ |
| Trình phát video hoặc bản đồ nhúng bên ngoài | **Tùy cách tích hợp và thao tác yêu cầu** | Có thể chỉ tải sau khi người dùng chọn xem; cần phân biệt tải nội dung với tracking bổ sung |
| Chat hỗ trợ do người dùng chủ động mở | **Có thể cần thiết** cho phiên chat | Chỉ thông tin đủ để vận hành chat; tracking tiếp thị tích hợp trong SDK vẫn cần phân loại riêng |

Các nhãn “có thể” và “thường” có chủ ý: **một tên chức năng không chứng minh mục đích thực**. Ví dụ, cookie tên security_id vẫn có thể dùng để phân nhóm quảng cáo, còn cookie tên preferences chỉ có thể lưu ngôn ngữ đã chọn. Cần đọc cấu hình, tài liệu xử lý và hành vi phát sinh trên hệ thống.

## 4. Những thuộc tính KHÔNG tự quyết định tính cần thiết

### First-party hay third-party

**First-party** cho biết miền/phạm vi gắn với website đang truy cập; **third-party** cho biết có thực thể hoặc miền khác tham gia theo bối cảnh kỹ thuật. Đây không phải nhãn về mục đích:

- Cookie first-party dùng để đo chuyển đổi quảng cáo **vẫn có thể không cần thiết**.
- Cookie từ dịch vụ bên ngoài hỗ trợ chức năng thanh toán được người dùng chủ động yêu cầu **có thể phục vụ chức năng cần thiết**, nhưng vẫn phải đánh giá dữ liệu gửi đi và những mục đích độc lập của nhà cung cấp.

### Session hay persistent

**Session cookie** thường mất khi phiên trình duyệt kết thúc; **persistent cookie** có thời hạn tồn tại xác định. Một session cookie dùng cho quảng cáo vẫn là hoạt động quảng cáo. Một cookie ghi nhớ lựa chọn riêng tư tồn tại qua nhiều phiên có thể hợp lý nếu thời hạn được giới hạn phù hợp.

### Không có thông tin định danh trực tiếp

Một mã ngẫu nhiên ổn định vẫn có thể liên kết nhiều lượt truy cập của cùng một người. IP, thông số thiết bị, sự kiện và thời gian cũng có thể góp phần nhận dạng. **Bỏ họ tên/email khỏi payload không tự biến tracking thành cần thiết hay ẩn danh.**

### Tự lưu trong máy chủ thay vì gửi cho đối tác

Analytics first-party, server-side tagging hay giải pháp tự lưu trữ vẫn phải được đánh giá theo mục đích và dữ liệu thực tế. Cùng một hành vi phân tích không trở thành cần thiết chỉ vì đổi nhà cung cấp hoặc địa điểm xử lý.

### Được gọi là “performance”, “functional” hoặc “legitimate”

Danh mục do nền tảng quản lý consent hoặc nhà cung cấp đặt tên chỉ là cách tổ chức thông tin. **Quyết định phải dựa trên bản chất xử lý và điều kiện pháp lý áp dụng**, không dựa vào nhãn hiển thị trong bảng điều khiển.

## 5. Quy trình ra quyết định cho một cookie hoặc SDK

Khi một nhóm sản phẩm đề nghị thêm công cụ theo dõi, hãy lập bản ghi cho **từng mục đích** của công cụ đó, rồi lần lượt đánh giá:

1. **Mô tả mục đích cụ thể:** “duy trì phiên mua hàng” rõ hơn “cải thiện trải nghiệm”.
2. **Xác định hành vi:** công cụ đặt cookie, đọc local storage, thu IP, tạo ID, gửi sự kiện, truy cập thiết bị hay chuyển dữ liệu cho bên thứ ba?
3. **Xác định chức năng người dùng yêu cầu:** chức năng nào không thể vận hành đúng nếu bỏ hành vi đó?
4. **Kiểm tra cách ít xâm phạm hơn:** dùng trạng thái trong phiên, thống kê tổng hợp, không lưu ID, hoặc chỉ tải sau tương tác có đáp ứng được không?
5. **Phân tích mọi mục đích phụ:** bảo mật và quảng cáo cùng sử dụng một ID thì phải tách riêng; không “kế thừa” trạng thái cần thiết từ một mục đích khác.
6. **Xác định căn cứ và cơ chế lựa chọn theo khu vực áp dụng:** không mặc định mọi nơi đều áp dụng một loại đồng ý hay ngoại lệ giống nhau.
7. **Ghi nhận quyết định và kiểm thử:** xác nhận hành vi thật sự đúng mô tả, giới hạn thời gian lưu, người nhận và khả năng rút lựa chọn.

~~~mermaid
flowchart TD
    A[Cookie hoặc công nghệ được đề xuất] --> B[Liệt kê mục đích và dữ liệu xử lý]
    B --> C{Có mục đích độc lập khác không?}
    C -- Có --> D[Tách từng mục đích để đánh giá]
    C -- Không --> E{Cần cho chức năng người dùng yêu cầu?}
    D --> E
    E -- Có --> F[Chứng minh sự cần thiết và tối thiểu hóa]
    E -- Không --> G[Đánh giá cơ chế lựa chọn hoặc căn cứ phù hợp]
    F --> H[Kiểm tra ngoại lệ và yêu cầu pháp lý áp dụng]
    G --> H
    H --> I[Ghi cấu hình, thời hạn, bên nhận và thử hành vi thực tế]
~~~

**Nguyên tắc bảo thủ:** nếu chưa có đủ bằng chứng rằng một hoạt động thuộc ngoại lệ cần thiết, đừng bật nó mặc định bằng cách tự gắn nhãn “essential”. Yêu cầu chủ sở hữu nêu rõ mục đích và cùng bộ phận phụ trách quyền riêng tư xác định cách triển khai phù hợp.

## 6. Ví dụ xuyên suốt: website bán hàng

Một cửa hàng trực tuyến có đăng nhập, giỏ hàng, thanh toán, hỗ trợ chat, dashboard nội bộ và quảng cáo. Sau khi rà soát, đội phát triển ghi:

| Thành phần | Hành vi dự kiến | Phân loại ban đầu | Cách triển khai |
| --- | --- | --- | --- |
| Session ID | Nhận biết phiên đăng nhập của khách | Cần thiết | Chỉ dùng cho phiên, bảo vệ thuộc tính cookie, không dùng lại cho quảng cáo |
| Cart token | Giữ giỏ hàng trong quá trình mua | Cần thiết | Chỉ gắn thông tin giỏ và thời hạn hợp lý |
| Cookie lựa chọn quyền riêng tư | Nhớ khách đã từ chối analytics/ads | Thường cần thiết | Lưu lựa chọn tối thiểu, không gắn ID theo dõi |
| Analytics SDK | Thu page view và hành trình để tối ưu trang bán | Không cần thiết cho mua hàng | Không khởi tạo trước khi đủ điều kiện được phép |
| Pixel quảng cáo | Gửi lượt xem sản phẩm và chuyển đổi tới nền tảng quảng cáo | Không cần thiết cho mua hàng | Chỉ kích hoạt khi đáp ứng yêu cầu riêng cho mục đích quảng cáo |
| Công cụ chống gian lận thanh toán | Phát hiện giao dịch bất thường trong bước thanh toán | Có thể cần thiết | Giới hạn dữ liệu/mục đích và đánh giá từng SDK/nhà cung cấp |
| Chat hỗ trợ | Khách nhấn mở phiên chat | Có thể cần thiết cho phiên chat | Chỉ tải khi khách yêu cầu; tách các thành phần marketing nếu có |

**Tình huống A – chưa đưa ra lựa chọn:** khách mở trang sản phẩm. Website vẫn có thể hiển thị sản phẩm, cho thêm vào giỏ và vận hành bảo mật cần thiết. Analytics SDK và pixel quảng cáo chưa được tải nếu chúng đòi hỏi đồng ý trước trong bối cảnh áp dụng.

**Tình huống B – khách từ chối analytics nhưng chấp nhận quảng cáo:** nếu cơ chế đồng ý được thiết kế theo từng mục đích và pháp luật cho phép lựa chọn này, chỉ công cụ quảng cáo tương ứng có thể khởi tạo; không được ngầm bật analytics vì một nhà cung cấp dùng chung thư viện.

**Tình huống C – khách rút lựa chọn:** ứng dụng phải ngừng các xử lý tùy chọn trong phạm vi có thể kiểm soát, xử lý ID/cookie và lệnh gửi còn tồn đọng theo thiết kế, đồng thời cập nhật lựa chọn đã lưu. Các tác động đến dữ liệu đã chuyển cho đối tác và nghĩa vụ xử lý tiếp theo cần được quản lý theo thỏa thuận và quy định áp dụng.

### Khi một công cụ có nhiều mục đích

Giả sử SDK fraud-check vừa phục vụ xác minh rủi ro thanh toán vừa gửi sự kiện cho mạng quảng cáo. **Không được coi toàn bộ SDK là cần thiết** chỉ vì chức năng chống gian lận được đánh giá cần thiết. Cần phân tách cấu hình, dữ liệu và mục đích xử lý. Nếu không thể tắt phần quảng cáo mà vẫn giữ tính năng an ninh, đội kỹ thuật và pháp chế/quyền riêng tư cần đánh giá lựa chọn nhà cung cấp hoặc kiến trúc khác.

## 7. Consent và quyền lựa chọn: phải điều khiển được hành vi thực tế

Trong bối cảnh yêu cầu đồng ý trước đối với công nghệ không cần thiết, **banner hoặc giao diện cài đặt chỉ là một phần**. Việc triển khai phải bảo đảm công cụ tùy chọn chưa được kích hoạt trước khi có lựa chọn hợp lệ, và lựa chọn được áp dụng cho mọi đường xử lý liên quan.

Một trải nghiệm được thiết kế tốt thường có:

- **Giải thích rõ mục đích:** cookie/công nghệ dùng để làm gì, nhóm dữ liệu nào được xử lý, các bên nhận chính, thời hạn và nơi xem chi tiết.
- **Lựa chọn có ý nghĩa:** có khả năng từ chối, chấp nhận hoặc tùy chỉnh các mục đích độc lập khi cần; không đánh lừa bằng nút hoặc câu chữ.
- **Trạng thái mặc định đúng quy định:** hoạt động cần sự đồng ý trước sẽ không chạy khi người dùng chưa đồng ý, im lặng hoặc đóng hộp thoại.
- **Không gộp mục đích không liên quan:** analytics không tự động được cho phép chỉ vì người dùng đồng ý marketing, hoặc ngược lại.
- **Rút lựa chọn dễ tiếp cận:** có đường mở lại cài đặt, thực thi việc ngừng xử lý trong phạm vi kiểm soát và quản lý dữ liệu đã thu thập theo yêu cầu áp dụng.
- **Ghi nhận có kiểm soát:** lưu mức độ và phiên bản lựa chọn, thời điểm nếu cần chứng minh, nhưng không dùng hồ sơ lựa chọn làm công cụ tracking mới.

**Lưu ý pháp lý:** một số quy định cho phép các dạng đo lường khán giả rất giới hạn trong những điều kiện nhất định, còn các quy định khác có yêu cầu khác. Vì vậy không tuyên bố “mọi analytics luôn cần consent” hoặc “analytics first-party luôn miễn consent”. Cần đánh giá đúng khu vực, cấu hình, mục đích và nghĩa vụ về dữ liệu cá nhân.

### Tình huống kỹ thuật minh họa

Ví dụ dưới đây là **mã giả dạng JavaScript** để minh họa nguyên tắc khởi tạo theo mục đích; các hàm kết nối với SDK phải được hiện thực trong hệ thống thật.

~~~javascript
// Mục đích chưa được người dùng đồng ý sẽ mặc định không kích hoạt.
const saved = readPrivacyPreference(); // null nếu chưa có lựa chọn hợp lệ
startNecessarySessionAndCart();

if (saved?.analytics === true) {
  startAnalyticsAfterPermission();
}
if (saved?.marketing === true) {
  startMarketingAfterPermission();
}

async function onPrivacyChoiceChanged(next) {
  // Ngừng xử lý tùy chọn trước khi lưu trạng thái mới.
  if (next.analytics !== true) {
    await stopAnalyticsAndClearControlledIdentifiers();
  }
  if (next.marketing !== true) {
    await stopMarketingAndClearControlledIdentifiers();
  }

  savePrivacyPreference({
    analytics: next.analytics === true,
    marketing: next.marketing === true
  });

  if (next.analytics === true) {
    await startAnalyticsAfterPermission();
  }
  if (next.marketing === true) {
    await startMarketingAfterPermission();
  }
}
~~~

Trong hệ thống thật cần xử lý thêm:

1. **Không có script tự chạy ở HTML, Tag Manager hoặc SDK tải sẵn** trước khi điều kiện được kiểm tra.
2. **Tránh khởi tạo lặp** khi người dùng lưu cài đặt nhiều lần hoặc chuyển trang trong ứng dụng một trang (SPA).
3. **Chặn yêu cầu đang chạy hoặc hàng đợi sự kiện** khi rút đồng ý; một lệnh stop giả lập không bảo đảm nhà cung cấp đã ngừng gửi.
4. **Dọn định danh thuộc quyền quản lý được phép** và thực hiện cơ chế opt-out/revocation mà từng nhà cung cấp hỗ trợ. Xóa một cookie phía mình không thể tự xóa mọi dữ liệu đã gửi cho đối tác.
5. **Quản lý thời hạn và phiên bản lựa chọn:** khi mục đích hoặc đối tác thay đổi đáng kể, cần đánh giá lại tính hợp lệ của lựa chọn cũ.
6. **Bảo vệ dữ liệu lưu trên trình duyệt:** thông tin trong local storage không dùng làm chứng thực hay kiểm soát truy cập; lựa chọn người dùng cần được kiểm tra và đồng bộ đúng thiết kế.

Mã giả cho thấy **điểm kích hoạt và điểm ngừng**, không phải một giải pháp consent hoàn chỉnh hoặc chứng nhận tuân thủ.

## 8. Kiểm thử để xác minh phân loại và lựa chọn

Không nên chỉ tin cấu hình trên giao diện quản lý cookie. Hãy dùng trình duyệt hoặc công cụ kiểm thử trong phạm vi được phép để kiểm tra **cookie, storage, yêu cầu mạng và sự kiện thực sự** trước/sau mỗi trạng thái.

| Mã test | Trạng thái người dùng | Hành vi kỳ vọng |
| --- | --- | --- |
| C-01 | Lần đầu mở trang, chưa chọn | Chức năng cần thiết hoạt động; hoạt động tùy chọn cần đồng ý không chạy |
| C-02 | Đóng banner mà chưa chọn | Không xem là đã đồng ý; tracking bị yêu cầu chặn vẫn chưa chạy |
| C-03 | Chọn từ chối tất cả mục đích tùy chọn | Không nạp SDK hoặc gửi sự kiện thuộc các mục đích bị từ chối; giỏ hàng/đăng nhập vẫn hoạt động |
| C-04 | Chỉ đồng ý analytics | Chỉ hoạt động analytics được phép chạy; quảng cáo không tự bật |
| C-05 | Chỉ đồng ý marketing | Hoạt động quảng cáo theo lựa chọn; analytics không tự bật |
| C-06 | Chấp nhận rồi rút analytics | Ngừng ghi nhận/sending analytics trong phạm vi kiểm soát; xử lý identifier và hàng đợi theo thiết kế |
| C-07 | Tải lại trang, mở tab mới, điều hướng SPA | Quyết định phù hợp được áp dụng nhất quán, không kích hoạt tùy chọn sớm |
| C-08 | Công cụ được nạp qua Tag Manager, iframe hoặc plugin | Không tạo đường vòng vượt qua chính sách lựa chọn |
| C-09 | Người dùng thay đổi ngôn ngữ hoặc dùng chat hỗ trợ | Chỉ lưu/tải dữ liệu cần cho chức năng đã yêu cầu; SDK không kèm tracking phụ |
| C-10 | Có thay đổi về mục đích, đối tác hoặc phiên bản consent | Hệ thống áp dụng cơ chế thông báo và lấy lại lựa chọn khi cần |

### Hướng dẫn kiểm tra bằng trình duyệt

1. Mở một phiên kiểm thử sạch (không có cookie và storage tồn dư) với tài khoản giả lập.
2. Quan sát yêu cầu mạng **trước khi nhấn bất kỳ lựa chọn nào**. Xác định endpoint analytics, pixel, iframe, SDK, tag manager và request server-side nếu có khả năng truy xuất log đúng quyền.
3. Kiểm tra cookie, local storage, IndexedDB và định danh đã phát sinh. Không kết luận “không tracking” chỉ vì danh sách cookie trống.
4. Thử **từ chối tất cả**, tải lại, điều hướng nhiều trang, thao tác đăng nhập/giỏ hàng và xác minh chức năng cơ bản vẫn hoạt động.
5. Chấp nhận từng mục đích một, rồi so sánh yêu cầu mạng và storage để phát hiện công cụ chạy sai mục đích.
6. Rút lại lựa chọn, quan sát việc ngừng phát sự kiện, xử lý cookie/ID, tác vụ đang chạy, và xác minh sau khi tải lại trang.
7. Ghi kết quả ở mức tối thiểu: môi trường, phiên bản ứng dụng, tên công cụ, mục đích, trạng thái lựa chọn, endpoint/định danh thử và hiện tượng; không đưa dữ liệu cá nhân thật vào log kiểm thử.

**Đặc biệt kiểm tra bên thứ ba:** một SDK có thể tải script từ một miền và gửi sự kiện sang nhiều miền khác. Đánh giá đầy đủ chuỗi nhận dữ liệu, không chỉ miền đặt cookie hoặc nguồn script ban đầu.

## 9. Các tình huống ranh giới cần thảo luận

### 9.1. Bảo mật và chống gian lận

Một cookie giúp bảo vệ phiên đăng nhập khỏi giả mạo có thể thật sự cần thiết. Nhưng việc dùng cùng dấu nhận diện để phân tích sở thích hoặc quảng cáo không tự trở thành cần thiết. Với fingerprinting phục vụ chống gian lận, phải đánh giá mức thu thập, đối tượng áp dụng, thời hạn, độ chính xác, phạm vi bên nhận và ngoại lệ pháp lý; không đánh đồng mọi fingerprinting với an ninh.

### 9.2. Analytics không dùng quảng cáo

Ngay cả khi không quảng cáo và tự vận hành công cụ, analytics vẫn có thể dùng định danh để nối trang, thiết bị và lượt truy cập. Cần xem mục đích, mức chi tiết, thời hạn và khả năng miễn trừ nếu pháp luật cho phép. Nếu chỉ cần theo dõi số lượng truy cập tổng thể, cân nhắc phương án giảm dữ liệu: không dùng định danh ổn định, báo cáo tổng hợp và thời hạn ngắn, sau khi kiểm tra hệ quả pháp lý của cấu hình thực tế.

### 9.3. Tùy chọn người dùng

Người dùng bấm chọn “Tiếng Việt” và muốn website nhớ ngôn ngữ: cơ chế lưu tùy chọn có thể cần thiết để đáp ứng yêu cầu đó. Ngược lại, công cụ tự suy đoán cá tính, sở thích bằng lịch sử duyệt rồi tùy biến trang là hoạt động khác, cần được đánh giá riêng.

### 9.4. Dịch vụ nhúng

Một video hoặc bản đồ có thể tải tài nguyên từ nền tảng ngoài. Có thể thiết kế **placeholder** và chỉ nạp khi người dùng chủ động yêu cầu xem, kèm giải thích về xử lý dữ liệu bổ sung. Tuy nhiên, thao tác bấm xem không mặc nhiên là đồng ý hợp lệ cho mọi cookie quảng cáo, theo dõi chéo hoặc mục đích độc lập của nhà cung cấp.

### 9.5. Công cụ chẩn đoán lỗi

Log kỹ thuật ở mức tối thiểu để phát hiện lỗi hoặc vận hành an toàn có thể khác với công cụ ghi toàn bộ phiên, con trỏ, nhập liệu và hành vi. Session replay có thể vô tình thu được thông tin nhập vào biểu mẫu. Hãy phân loại riêng việc giám sát vận hành cần thiết và việc phân tích tương tác chi tiết, đồng thời lọc dữ liệu nhạy cảm tại nguồn.

### 9.6. Không thể xóa mọi dấu vết khi rút lựa chọn

Rút một lựa chọn có thể ngừng xử lý trong tương lai; việc xóa dữ liệu đã thu trước đó phụ thuộc loại dữ liệu, cơ sở xử lý, yêu cầu pháp luật và khả năng của từng bên nhận. Hệ thống cần có trách nhiệm và quy trình cụ thể, không hứa “một nút bấm xóa sạch dữ liệu ở mọi đối tác” nếu không thể thực hiện.

## 10. Quản trị danh mục cookie, tracking và analytics

Một bản kiểm kê hữu ích nên cập nhật theo **mục đích**, không chỉ theo tên cookie. Mẫu tối thiểu:

| Trường trong danh mục | Nội dung cần ghi |
| --- | --- |
| Công cụ và bên cung cấp | Tên SDK, miền, nhà cung cấp, đội sở hữu nội bộ |
| Mục đích cụ thể | Duy trì phiên, nhớ ngôn ngữ, đo lưu lượng, tiếp thị… |
| Dữ liệu và công nghệ | ID, IP, sự kiện, cookie, local storage, pixel, SDK, server-side |
| Phân loại và lý do | Cần thiết, không cần thiết hoặc chờ đánh giá; căn cứ lập luận |
| Điều kiện kích hoạt | Trang, thao tác, mục đích được đồng ý, vai trò hoặc khu vực |
| Bên nhận và chia sẻ | Hệ thống nội bộ, đối tác, luồng chuyển tiếp dữ liệu |
| Thời hạn và vị trí lưu | Thời gian tồn tại cookie, log, báo cáo, bản sao và cơ chế xóa |
| Kiểm tra và phê duyệt | Người chịu trách nhiệm, test trạng thái lựa chọn, ngày rà soát |

Thực hiện rà soát khi có tag mới, SDK cập nhật, đối tác thêm mục đích, thay đổi hợp đồng xử lý hoặc chuyển tracking từ client sang server. Kiểm tra cả hệ thống đã được triển khai thực tế vì thư viện bên thứ ba có thể thay đổi hành vi theo phiên bản.

Việc phân loại còn phải gắn với **minh bạch và quyền của chủ thể dữ liệu**: cung cấp thông tin dễ hiểu, tiếp nhận yêu cầu hợp lệ, giới hạn mục đích, xử lý lựa chọn và các nghĩa vụ về dữ liệu cá nhân theo phạm vi áp dụng. Một cookie được xem là cần thiết cũng không được lưu vô hạn hoặc dùng lại cho mục đích chưa thông báo.

## 11. Bài tập áp dụng: phân loại 6 hoạt động

Giả sử nhóm phát triển đề xuất sáu thay đổi cho một ứng dụng đặt lịch khám. Hãy phân loại “cần thiết / không cần thiết / cần thêm thông tin”, nêu **mục đích**, **phương án ít thu thập hơn** và **cách kiểm thử**:

1. Lưu mã phiên để bệnh nhân hoàn thành việc đặt lịch qua nhiều bước.
2. Đặt cookie nhớ ngôn ngữ sau khi bệnh nhân chọn tiếng Việt.
3. Gửi tên bệnh nhân, thời gian đặt lịch và danh mục khám cho mạng quảng cáo để đo chuyển đổi.
4. Thu thời gian phản hồi của API dưới dạng thống kê tổng hợp, không định danh người dùng, để phát hiện sự cố vận hành.
5. Gắn mã theo dõi ổn định để nối mọi trang bệnh nhân xem nhằm tối ưu phễu đăng ký.
6. Tải SDK chống gian lận khi bệnh nhân thanh toán; SDK đồng thời có tính năng gợi ý tiếp thị.

**Gợi ý đáp án:**

- **(1) Thường cần thiết:** duy trì luồng đặt lịch mà bệnh nhân yêu cầu; giới hạn phiên, bảo vệ ID và không dùng lại cho analytics.
- **(2) Có thể cần thiết:** nhớ tùy chọn chủ động; lưu đúng ngôn ngữ đã chọn với thời hạn phù hợp.
- **(3) Không cần thiết và có rủi ro rất cao:** dữ liệu liên quan dịch vụ y tế không cần gửi cho mạng quảng cáo để đặt lịch; cần xem xét ngừng luồng dữ liệu này và các nghĩa vụ xử lý nghiêm ngặt.
- **(4) Cần thêm thông tin:** việc đo hiệu năng tổng hợp có thể là vận hành kỹ thuật; phải xác minh có truy cập/lưu trên thiết bị, có ID/log cá nhân hay chuyển dữ liệu sang nơi khác không.
- **(5) Thường không cần thiết:** tối ưu phễu không phải chức năng bệnh nhân trực tiếp yêu cầu; nếu dùng phải đáp ứng điều kiện phù hợp và không thu thập vượt mục đích.
- **(6) Cần tách mục đích:** phần chống gian lận có thể cần thiết; phần gợi ý tiếp thị phải được đánh giá và kiểm soát riêng. Không bật toàn bộ SDK dưới nhãn “bảo mật”.

## 12. Danh sách kiểm tra trước khi phát hành

- [ ] Mỗi cookie, SDK, pixel, local storage và hoạt động server-side được ghi theo **mục đích thực tế**.
- [ ] Mọi nhãn “cần thiết” đều có lời giải thích gắn với chức năng người dùng yêu cầu và mức thu thập tối thiểu.
- [ ] Công cụ nhiều mục đích đã được tách xử lý; không dùng ngoại lệ cần thiết để bao phủ analytics/marketing.
- [ ] Các yêu cầu về đồng ý, thông báo, căn cứ xử lý và ngoại lệ đã được đánh giá theo khu vực áp dụng.
- [ ] Các công nghệ cần đồng ý trước không chạy khi chưa có lựa chọn hợp lệ hoặc khi bị từ chối.
- [ ] Người dùng có thể thay đổi lựa chọn; trạng thái từ chối/đồng ý được áp dụng nhất quán và có giới hạn thời gian.
- [ ] Đã kiểm tra cookie, storage, network, SDK, iframe, Tag Manager và đường server-side trên bản triển khai thực.
- [ ] Có giải pháp cho việc dừng tracking, dọn định danh thuộc quyền kiểm soát và quản lý yêu cầu với bên nhận.
- [ ] Thời hạn lưu, người nhận, quyền truy cập, xử lý yêu cầu riêng tư và trách nhiệm quản trị được ghi rõ.
- [ ] Những thay đổi mục đích, công nghệ hoặc nhà cung cấp phải kích hoạt rà soát lại danh mục và kiểm thử.

**Ghi nhớ:** “cần thiết” là một kết luận **theo mục đích, chức năng và bối cảnh**, không phải thuộc tính cố định của cookie hay SDK. Phân loại đúng giúp website giữ được những chức năng thiết yếu mà người dùng yêu cầu, đồng thời bảo đảm các hoạt động phân tích và theo dõi bổ sung được minh bạch, kiểm soát và triển khai phù hợp với quyền riêng tư.
