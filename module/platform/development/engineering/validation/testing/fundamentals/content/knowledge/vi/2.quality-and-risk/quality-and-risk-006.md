# Liên hệ vùng rủi ro với mục tiêu và phạm vi kiểm thử

## 1. Tại sao phải xuất phát từ vùng rủi ro?

Một nhóm chuẩn bị phát hành phiên bản mới của hệ thống bán hàng trực tuyến. Họ có ba tuần để kiểm thử. Danh sách tính năng gồm đăng nhập, tìm kiếm sản phẩm, giỏ hàng, mã khuyến mãi, thanh toán, kho, thông báo và quản trị đơn hàng. Nếu chia đều thời gian cho mọi màn hình, nhóm có thể kiểm tra rất kỹ giao diện giỏ hàng nhưng lại bỏ sót tình huống cổng thanh toán gửi thông báo thành công hai lần, khiến hệ thống xử lý một giao dịch nhiều lần.

Kiểm thử dựa trên rủi ro (risk-based testing) giải quyết bài toán phân bổ nỗ lực này: **đầu tiên xác định điều gì có thể sai và hậu quả của nó, sau đó chọn mục tiêu, phạm vi, kỹ thuật và mức độ kiểm thử tương xứng**.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng từ error, defect, failure đến verification, validation, các cấp độ/loại kiểm thử, thiết kế test case và đánh giá độ bao phủ theo rủi ro. Bài học này nối các kiến thức đó thành một chuỗi quyết định thực tiễn: **vùng rủi ro → mục tiêu kiểm thử → phạm vi kiểm thử → bằng chứng → rủi ro còn lại**.

Sau bài học, người học có thể:

- Phân biệt **vùng rủi ro**, **mục tiêu kiểm thử**, **phạm vi kiểm thử** và **test case**.
- Phân tích khu vực dễ xảy ra failure từ luồng nghiệp vụ, dữ liệu, trạng thái, tích hợp, bảo mật và điều kiện vận hành.
- Chuyển một phát biểu rủi ro thành mục tiêu kiểm thử có thể quan sát và tiêu chí đánh giá rõ ràng.
- Lựa chọn những phần phải kiểm tra, phần chưa kiểm tra và giới hạn của kết quả, dựa trên mức độ ưu tiên và tài nguyên hiện có.
- Tạo bảng truy vết từ rủi ro đến ca kiểm thử, kết quả và quyết định chấp nhận rủi ro còn lại.

### Bốn khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi chính | Ví dụ về hệ thống bán hàng |
| --- | --- | --- |
| **Vùng rủi ro (risk area)** | Ở đâu/cơ chế nào có thể xảy ra vấn đề đáng lo? | Xử lý thông báo thanh toán lặp, chậm hoặc sai thứ tự. |
| **Mục tiêu kiểm thử (test objective)** | Cần thu thập bằng chứng về điều gì để đánh giá rủi ro? | Xác minh cùng một giao dịch không khiến hệ thống ghi nhận thanh toán thành công hai lần. |
| **Phạm vi kiểm thử (test scope)** | Những thành phần, tình huống, môi trường, loại và cấp độ kiểm thử nào sẽ được thực hiện? | API nhận callback, xử lý sự kiện, DB đơn hàng, thử callback lặp và song song trên môi trường tích hợp. |
| **Ca kiểm thử (test case)** | Cụ thể chuẩn bị gì, thực hiện gì và kết quả mong đợi là gì? | Gửi cùng callback thành công hai lần; kiểm tra một kết quả thanh toán, một lần cập nhật trạng thái đơn. |

Một tên chức năng như “thanh toán” còn quá rộng để dùng trực tiếp làm mục tiêu. Một câu như “kiểm thử chức năng thanh toán” cũng chưa chỉ ra điều gì cần chứng minh, tình huống nào được xem xét, hay làm sao kết luận đạt.

## 2. Hiểu đúng về rủi ro và “vùng” rủi ro

**Rủi ro** là khả năng một sự kiện hoặc tình huống không mong muốn xảy ra, kèm hậu quả có thể gây ra cho mục tiêu của sản phẩm hoặc dự án. Trong kiểm thử phần mềm, một rủi ro sản phẩm thường được mô tả bằng:

> Trong điều kiện **[ngữ cảnh/tác nhân kích hoạt]**, **[hành vi sai có thể xuất hiện]**, dẫn đến **[hậu quả đối với người dùng hoặc doanh nghiệp]**.

Ví dụ: “Khi hai khách hàng cùng đặt món hàng cuối kho gần như đồng thời, tồn kho có thể bị trừ hai lần và nhận đơn quá số hàng thực có, khiến người bán phải hủy đơn và hoàn tiền.”

**Vùng rủi ro** là nơi tập trung những tình huống như vậy. Nó có thể là một tính năng, một bước trong hành trình người dùng, một quy tắc nghiệp vụ, một ranh giới giữa dịch vụ, một nhóm dữ liệu hoặc một điều kiện vận hành. Một vùng có thể chứa **nhiều rủi ro khác nhau**; một rủi ro có thể trải qua **nhiều thành phần và nhiều cấp độ kiểm thử**.

### 2.1. Phân biệt rủi ro sản phẩm và rủi ro dự án

| Loại rủi ro | Ví dụ | Hệ quả với kế hoạch kiểm thử |
| --- | --- | --- |
| **Rủi ro sản phẩm** | Người dùng xem được đơn hàng của tài khoản khác. | Cần kiểm tra phân quyền ở API và luồng giao diện, gồm yêu cầu vượt quyền. |
| **Rủi ro sản phẩm** | Hai lần retry gây trừ tiền/ghi nhận đơn trùng. | Cần kiểm tra tính idempotent, khả năng chịu lỗi và trạng thái dữ liệu. |
| **Rủi ro dự án** | Môi trường tích hợp thanh toán chưa sẵn sàng. | Có thể hoãn phần E2E, dùng stub cho một số phép thử và ghi rõ giới hạn bằng chứng. |
| **Rủi ro dự án** | Thiếu thiết bị Android cần hỗ trợ. | Phải điều chỉnh lịch, thiết bị, phạm vi tương thích hoặc xin chấp nhận rủi ro chưa kiểm tra. |

Rủi ro dự án có thể **làm giảm khả năng kiểm chứng** rủi ro sản phẩm. Chẳng hạn, không có môi trường thử cổng thanh toán thật sẽ tạo ra lỗ hổng bằng chứng cho luồng callback. Việc giả lập callback có ích, nhưng không thể thay thế hoàn toàn bằng chứng tích hợp với đối tác.

### 2.2. Những chiều dùng để nhận diện vùng rủi ro

| Góc nhìn | Câu hỏi gợi ý | Vùng ví dụ |
| --- | --- | --- |
| **Hành trình và giá trị nghiệp vụ** | Failure nào làm người dùng mất tiền, mất dữ liệu hoặc không hoàn tất nhiệm vụ? | Đặt hàng, thanh toán, hoàn tiền. |
| **Vai trò và quyền truy cập** | Ai được đọc, sửa, phê duyệt dữ liệu nào? | API lấy chi tiết đơn, trang quản trị. |
| **Dữ liệu và quy tắc nghiệp vụ** | Biên, dữ liệu sai, trạng thái không hợp lệ, thao tác lặp ở đâu? | Tính giá, tính khuyến mãi, kiểm tra tồn kho. |
| **Trạng thái và thời gian** | Timeout, retry, sự kiện muộn/sai thứ tự làm gì? | Đơn đã hủy nhưng callback thanh toán đến sau. |
| **Tích hợp và phụ thuộc** | Điều gì xảy ra khi dịch vụ ngoài chậm, lỗi hoặc gửi dữ liệu khác dự kiến? | Cổng thanh toán, kho, email/SMS. |
| **Chất lượng phi chức năng** | Có rủi ro hiệu năng, bảo mật, độ tin cậy, tương thích, khả năng sử dụng? | Độ trễ checkout, rò dữ liệu qua log. |
| **Thay đổi và lịch sử lỗi** | Khu vực nào vừa sửa lớn, phức tạp hoặc thường có sự cố? | Bộ máy tính giá được tái cấu trúc. |
| **Môi trường và vận hành** | Khác biệt cấu hình, tải, mạng, phân vùng hệ thống có tác động gì? | Phục hồi kết nối, hàng đợi sự kiện, DB. |

Đừng giới hạn vùng rủi ro vào một màn hình. Ví dụ, “tạo đúng một đơn hàng” phụ thuộc vào cả giao diện, API, bộ xử lý thanh toán, cơ sở dữ liệu và cơ chế retry.

### 2.3. Một defect không tự động chỉ ra toàn bộ rủi ro

Trong kiến thức kiểm thử nền tảng, **error** là sai sót của con người, **defect** là khiếm khuyết trong sản phẩm, còn **failure** là hành vi sai thực tế khi điều kiện kích hoạt xuất hiện.

Rủi ro có thể được nhận diện **trước khi biết chắc defect nào tồn tại**. Người kiểm thử dự đoán các failure đáng lo, rồi tìm bằng chứng bằng verification (phù hợp đặc tả) và validation (phù hợp nhu cầu thực). Không cần chờ có bug report mới được đưa một khu vực vào kế hoạch kiểm thử.

## 3. Chuỗi liên kết từ rủi ro đến phạm vi và kết quả

~~~mermaid
flowchart TD
    A["Mục tiêu nghiệp vụ / yêu cầu / ngữ cảnh sử dụng"] --> B["Nhận diện vùng và kịch bản rủi ro"]
    B --> C["Ưu tiên theo hậu quả và khả năng xảy ra"]
    C --> D["Viết mục tiêu kiểm thử có thể quan sát"]
    D --> E["Xác định phạm vi, loại, cấp độ, môi trường và dữ liệu"]
    E --> F["Thiết kế và thực thi ca kiểm thử"]
    F --> G["Bằng chứng: đạt, không đạt, chưa chạy, chưa rõ"]
    G --> H["Đánh giá độ bao phủ và rủi ro còn lại"]
    H --> I["Sửa lỗi / kiểm tra thêm / giảm thiểu / chấp nhận có thẩm quyền"]
    I -->|Thay đổi sản phẩm hoặc thông tin| B
~~~

Sơ đồ là **vòng lặp**: kết quả kiểm thử có thể làm thay đổi hiểu biết về rủi ro, dẫn đến sửa phạm vi hoặc mục tiêu. Mục tiêu nghiệp vụ là điểm xuất phát quan trọng, vì hậu quả của cùng một lỗi có thể khác nhau tùy sản phẩm.

### Ví dụ chuyển đổi từng bước

**Tình huống:** Cổng thanh toán có thể gửi lại webhook khi chưa nhận được phản hồi thành công từ hệ thống.

1. **Vùng rủi ro:** Tích hợp thanh toán bất đồng bộ, xử lý webhook và trạng thái đơn hàng.
2. **Rủi ro cụ thể:** Hai thông báo tương ứng với cùng một giao dịch có thể tạo hai lần ghi nhận thanh toán hoặc hai lần xử lý hậu quả sau thanh toán.
3. **Mục tiêu kiểm thử:** Xác minh hệ thống xử lý lặp một sự kiện thành công theo quy tắc nghiệp vụ, không ghi nhận thanh toán trùng và không phát sinh tác dụng phụ trùng.
4. **Phạm vi:** Xử lý sự kiện ở API và consumer, ràng buộc lưu trữ, hai thông báo liên tiếp, hai thông báo gần như đồng thời, thử lại sau timeout, quan sát trạng thái đơn và các sự kiện phát sinh. Kiểm thử ở cấp độ integration và system.
5. **Ca kiểm thử:** Với đơn mới và một giao dịch hợp lệ, gửi cùng mã sự kiện thành công hai lần, kiểm tra số bản ghi và trạng thái cuối.
6. **Bằng chứng:** Request ID, mã sự kiện đã ẩn thông tin nhạy cảm, log xử lý, truy vấn DB và kết quả assertion.
7. **Rủi ro còn lại:** Có thể chưa kiểm tra trường hợp sự kiện bị đảo thứ tự trong điều kiện tải cao hoặc đối tác thực tế có chính sách retry khác môi trường giả lập.

Điểm then chốt: **mục tiêu nói điều cần biết; phạm vi nói chỗ sẽ tìm bằng chứng; ca kiểm thử nói cách tìm bằng chứng**. Ba phần phải liên kết, nhưng không thể thay thế nhau.

## 4. Xác định rủi ro nào cần ưu tiên

Nguồn nhận diện nên kết hợp yêu cầu, kiến trúc, luồng dữ liệu, thay đổi mã, log/sự cố trước đây, khiếu nại người dùng, nhận định của lập trình viên, vận hành, bảo mật và người phụ trách sản phẩm. Sau khi có danh sách, nhóm cần ưu tiên. Có thể dùng cách định tính gồm:

- **Khả năng xảy ra (likelihood):** điều kiện kích hoạt phổ biến hay hiếm, chức năng mới hay ổn định, tích hợp phức tạp hay đơn giản, lỗi có từng xảy ra không.
- **Mức độ ảnh hưởng (impact):** tài chính, mất dữ liệu, quyền riêng tư, gián đoạn dịch vụ, pháp lý, uy tín hoặc trải nghiệm người dùng.
- **Mức độ chưa chắc chắn (uncertainty):** thông tin về hành vi, oracle, tích hợp, dữ liệu và độ đại diện của môi trường còn thiếu đến đâu.
- **Khả năng phát hiện/kiểm soát trước khi gây thiệt hại:** có giám sát, chặn tự động hoặc khôi phục kịp thời không.

### 4.1. Ví dụ ma trận ước lượng tương đối

Nhóm có thể thống nhất thang từ 1 đến 5 cho **khả năng xảy ra (L)** và **ảnh hưởng (I)**:

| Mức | Khả năng xảy ra L | Ảnh hưởng I |
| --- | --- | --- |
| 1 | Rất khó xảy ra trong bối cảnh hiện xét | Sai lệch nhỏ, dễ khôi phục, ít người chịu ảnh hưởng |
| 2 | Ít gặp | Gây bất tiện, có cách xử lý đơn giản |
| 3 | Có thể xảy ra | Ảnh hưởng đáng kể một luồng hoặc một nhóm người dùng |
| 4 | Có nhiều yếu tố thúc đẩy | Gián đoạn nghiệp vụ lớn, thiệt hại hoặc tổn thất dữ liệu đáng kể |
| 5 | Rất có khả năng xảy ra với điều kiện hiện tại | Hậu quả nghiêm trọng về tiền, an toàn, riêng tư hoặc nghĩa vụ quan trọng |

Điểm **L × I** có thể giúp sắp xếp thảo luận, nhưng đây là phép nhân hai mức đánh giá chủ quan, **không phải xác suất thiệt hại thực**. Không nên mặc định một rủi ro điểm 12 luôn nghiêm trọng hơn điểm 10; dữ liệu, trách nhiệm và hậu quả cụ thể vẫn quyết định ưu tiên.

Ví dụ minh họa cho một lần phát hành:

| ID | Rủi ro | L | I | Điểm minh họa | Hướng xử lý ban đầu |
| --- | --- | ---: | ---: | ---: | --- |
| R-01 | Ghi nhận thanh toán trùng khi webhook lặp | 3 | 5 | 15 | Kiểm tra sớm ở integration và system, bao gồm tương tranh |
| R-02 | Khách xem được đơn của khách khác | 2 | 5 | 10 | Kiểm tra quyền truy cập ở API dù chưa từng gặp lỗi |
| R-03 | Hai đơn cùng chiếm một sản phẩm cuối kho | 4 | 4 | 16 | Kiểm tra cạnh tranh ghi dữ liệu và ràng buộc nhất quán |
| R-04 | Mã khuyến mãi tính sai ở ranh giới thời gian | 3 | 3 | 9 | Kiểm tra biên, múi giờ và nhiều tổ hợp điều kiện |
| R-05 | Checkout vượt ngưỡng độ trễ khi tải cao | 3 | 4 | 12 | Kiểm thử hiệu năng với tải và môi trường định nghĩa rõ |
| R-06 | Nút phụ có khoảng cách hiển thị lệch nhẹ | 3 | 1 | 3 | Kiểm tra nhanh nếu còn thời gian hoặc trong vòng tương thích |

Các điểm trên chỉ là **giả định học tập**, không phải dữ liệu của hệ thống thật. R-02 vẫn có thể là hạng mục bắt buộc dù điểm thấp hơn R-03, vì một vấn đề tiết lộ dữ liệu cá nhân có hậu quả lớn và có thể chịu ràng buộc riêng. Khi ước lượng còn bất đồng, hãy ghi mức tin cậy/điều chưa biết, người đánh giá và ngày rà soát.

### 4.2. Ưu tiên cao không đồng nghĩa chỉ làm nhiều test case

Với R-01, thêm 50 ca giao diện giống nhau ít giá trị hơn việc thử những cơ chế có thể gây ghi trùng: retry, timeout, callback song song, xử lý thông điệp lệch thứ tự và cập nhật DB trong lúc lỗi. **Mức ưu tiên phải thay đổi loại bằng chứng và chiều sâu cần thu thập**, không chỉ số ca.

Một khu vực ít khả năng xảy ra nhưng hậu quả cực cao có thể vẫn cần kiểm thử bắt buộc, biện pháp phòng vệ trong thiết kế và cơ chế giám sát vận hành. Một rủi ro không thể kiểm tra trực tiếp cũng không thể biến mất khỏi bảng chỉ vì thiếu công cụ.

## 5. Tình huống xuyên suốt: phiên bản checkout cho website và Android

Giả sử một nhóm chuẩn bị phát hành tính năng đặt hàng trên **web và Android**. Hệ thống gồm frontend, API đặt hàng, dịch vụ tồn kho, dịch vụ áp mã ưu đãi, cổng thanh toán bên thứ ba và cơ sở dữ liệu. Yêu cầu dùng trong bài là **giả định để luyện tập**:

1. Mỗi giao dịch thanh toán thành công chỉ được ghi nhận một lần cho một đơn; retry cùng sự kiện không tạo tác dụng phụ trùng.
2. Hai đơn cùng cạnh tranh một sản phẩm cuối kho không thể đồng thời được xác nhận khi chỉ có một sản phẩm khả dụng.
3. Chỉ người sở hữu đơn hoặc người có quyền được cấp phù hợp mới đọc được thông tin đơn hàng.
4. Mã ưu đãi chỉ áp dụng khi đủ điều kiện sản phẩm/người dùng/thời gian; thời điểm bắt đầu, kết thúc và múi giờ được quy định trong đặc tả.
5. Trong môi trường hiệu năng định nghĩa sẵn, 95% lời gọi API xác nhận đơn cần hoàn thành không quá **2 giây** khi tải **300 yêu cầu đồng thời**, với phân bố dữ liệu thử đã thống nhất.
6. Phiên bản này chỉ công bố hỗ trợ trình duyệt web và Android trong danh sách đã chốt; tích hợp iOS dự kiến ở đợt sau.

Nếu sản phẩm thật thiếu một trong các điều kiện trên, cần xác nhận với chủ sản phẩm/kiến trúc sư trước khi xác định oracle và tiêu chí chấp nhận. “Đúng” luôn phụ thuộc vào hợp đồng sản phẩm.

### 5.1. Từ vùng rủi ro sang mục tiêu kiểm thử cụ thể

| ID | Vùng và kịch bản rủi ro | Mục tiêu kiểm thử có thể quan sát | Phạm vi kiểm thử chính |
| --- | --- | --- | --- |
| R-01 | Callback thanh toán bị gửi lại hoặc xử lý đồng thời | Xác minh một giao dịch thành công không bị ghi nhận hay kích hoạt xử lý hậu thanh toán hai lần | Consumer/API callback, DB, hàng đợi/sự kiện, retry, integration và system test |
| R-02 | Tài khoản A truy cập đơn của B qua ID hoặc API | Xác minh mọi request đọc/sửa đơn từ tài khoản không đủ quyền đều bị từ chối, không lộ dữ liệu đơn | API phân quyền, thay đổi ID, token hết hạn, vai trò thường/quản trị; security test |
| R-03 | Hai đơn cạnh tranh sản phẩm cuối kho | Xác minh chỉ số lượng đơn phù hợp tồn kho được xác nhận, trạng thái dữ liệu vẫn nhất quán | Dịch vụ kho, transaction, API đặt hàng, yêu cầu song song và rollback |
| R-04 | Mã ưu đãi được áp dụng sai điều kiện | Xác minh quy tắc áp dụng và loại trừ mã tại các ngưỡng, trạng thái và tổ hợp nghiệp vụ | Quy tắc tính giá, thời gian, múi giờ, tài khoản, giỏ hàng, unit/integration test |
| R-05 | Tải cao làm timeout checkout | Đo độ trễ và tỷ lệ lỗi theo tải đã định, phát hiện điểm nghẽn và hành vi suy giảm | API xác nhận đơn, hệ thống phụ thuộc gần thực, 300 yêu cầu đồng thời, test hiệu năng |
| R-06 | Giao diện nút phụ lệch trên một kích thước màn hình | Xác nhận bố cục không che nội dung hoặc ngăn hoàn tất luồng chính trên thiết bị được hỗ trợ | Kiểm tra trực quan/khả năng sử dụng trên tập kích thước ưu tiên |

Không phải mọi mục tiêu đều có dạng “hệ thống phải luôn pass”. R-05 là mục tiêu **đo** một thuộc tính phi chức năng trong điều kiện xác định. Nếu chỉ ghi “test hiệu năng”, nhóm không biết ngưỡng, dữ liệu, tỷ lệ tải hay kết quả nào cần báo cáo.

### 5.2. Một mục tiêu phải đủ rõ để chọn được test và kết luận

So sánh ba cách viết:

| Mức diễn đạt | Câu viết | Vấn đề hoặc điểm mạnh |
| --- | --- | --- |
| Mơ hồ | “Kiểm thử thanh toán.” | Chỉ nêu tên tính năng, không nêu rủi ro và oracle. |
| Có hướng nhưng chưa đủ | “Kiểm tra không thanh toán trùng.” | Chưa rõ trùng theo mã nào, tác dụng phụ nào và trong điều kiện nào. |
| Có thể thực thi | “Với cùng mã giao dịch và sự kiện thành công, khi hệ thống nhận hai callback liên tiếp hoặc đồng thời, kiểm tra chỉ có một bản ghi xử lý thành công và các tác dụng phụ nghiệp vụ chỉ thực hiện một lần.” | Nêu điều kiện kích hoạt, trạng thái cần quan sát và tiêu chí đánh giá. |

Mục tiêu cuối không mặc nhiên chứng minh mọi cơ chế thanh toán đều an toàn. Nó cung cấp bằng chứng cho **hai hình thức xử lý lặp được nêu**.

### 5.3. Phân biệt loại kiểm thử và cấp độ kiểm thử trong mỗi vùng

Một rủi ro thường đòi hỏi nhiều góc kiểm tra:

| Rủi ro | Cấp độ kiểm thử | Loại kiểm thử | Ví dụ bằng chứng |
| --- | --- | --- | --- |
| R-01: callback trùng | Unit → integration → system | Chức năng, độ tin cậy, phục hồi lỗi | Quy tắc idempotency, DB không trùng, trạng thái sau retry |
| R-02: vượt quyền đọc đơn | Integration → system | Bảo mật, chức năng | API trả từ chối phù hợp, không để lộ body dữ liệu |
| R-03: vượt tồn kho | Unit → integration → system | Chức năng, nhất quán dữ liệu, tương tranh | Chỉ một yêu cầu thành công khi còn một sản phẩm |
| R-04: tính ưu đãi | Unit → integration | Chức năng, dữ liệu biên | Các quyết định đúng/sai tại ngưỡng và múi giờ |
| R-05: độ trễ | System | Hiệu năng, độ tin cậy | p95 và tỷ lệ lỗi trong mô hình tải đã thống nhất |
| R-06: bố cục | System, acceptance | Khả năng sử dụng, tương thích | Ảnh/biên bản đánh giá trên thiết bị mục tiêu |

Kiểm thử unit thường rẻ, nhanh, dễ cô lập điều kiện. Kiểm thử tích hợp và end-to-end cho thêm bằng chứng về phối hợp giữa các thành phần nhưng cần môi trường và dữ liệu phức tạp hơn. Chọn cấp độ có khả năng **làm lộ failure quan trọng của rủi ro**, thay vì cố làm mọi thứ qua một bộ UI end-to-end.

## 6. Biến các mục tiêu thành phạm vi kiểm thử minh bạch

Phạm vi kiểm thử không chỉ là “danh sách tính năng”. Một tuyên bố phạm vi tốt cần nêu các chiều sau:

| Chiều phạm vi | Phải làm rõ gì? | Ví dụ trong phiên bản checkout |
| --- | --- | --- |
| **Chức năng / quy tắc** | Những hành vi nghiệp vụ nào thuộc phạm vi? | Đặt hàng, cập nhật tồn kho, áp mã, xử lý callback. |
| **Vai trò / quyền** | Những nhóm người dùng nào và ma trận quyền nào? | Khách đã đăng nhập, chủ đơn, quản trị được phân quyền. |
| **Dữ liệu / giá trị biên** | Loại dữ liệu, cực trị, quy tắc làm tròn, dữ liệu lỗi? | Một sản phẩm cuối kho, mã vừa hết hạn, mã đã dùng. |
| **Trạng thái / chuỗi hành động** | Timeout, retry, thứ tự, đồng thời, rollback, phục hồi? | Callback đến muộn, retry sau lỗi mạng, hai đặt hàng song song. |
| **Thành phần / tích hợp** | Dịch vụ và ranh giới nào được dùng thật hay giả lập? | API, DB, kho thật ở staging, cổng thanh toán sandbox. |
| **Môi trường / nền tảng** | Build, cấu hình, phiên bản, thiết bị, kết nối, tải? | Build ứng viên, web và Android hỗ trợ, môi trường test hiệu năng. |
| **Cấp độ / loại kiểm thử** | Unit, integration, system, acceptance; functional, security, performance...? | Integration cho race condition, system cho hành trình đặt hàng. |
| **Giới hạn / ngoài phạm vi** | Nội dung bị loại trừ, lý do, người chấp nhận và thời điểm xem lại? | App iOS chưa hỗ trợ; kiểm chứng đối tác trên môi trường thực chờ riêng. |

Một mục tiêu rủi ro cao có thể được kiểm tra trong phạm vi hẹp nhưng rất sâu: giả lập chính xác hai callback đồng thời và quan sát DB. Ngược lại, một yêu cầu tương thích có thể cần phạm vi rộng về thiết bị nhưng kiểm tra một tập hành trình trọng tâm.

### 6.1. Viết bảng in-scope / out-of-scope / deferred theo rủi ro

| Vùng | Trong phạm vi phiên bản này | Ngoài phạm vi hoặc chưa thực hiện | Hệ quả và hành động |
| --- | --- | --- | --- |
| R-01 thanh toán | Callback trùng, timeout, xử lý song song, đối chiếu DB trong sandbox | Không kiểm chứng toàn bộ hành vi mạng của nhà cung cấp ở production | Cần xem hướng dẫn retry của đối tác, giám sát giao dịch thật và kế hoạch xử lý sai lệch |
| R-02 phân quyền | Người dùng thường thay ID đơn; token sai/hết hạn; vai trò quản trị được định nghĩa | Không tuyên bố đã hoàn tất kiểm thử xâm nhập toàn hệ thống | Chuyển rủi ro bảo mật chuyên sâu vào đợt đánh giá đã được phân công |
| R-03 tồn kho | Cạnh tranh mặt hàng cuối, rollback, cập nhật trạng thái đơn | Chưa mô phỏng mọi sự cố DB/phân vùng mạng kéo dài | Ghi nhận hạn chế và xem xét kiểm thử chịu lỗi sau khi có hạ tầng |
| R-04 mã ưu đãi | Quy tắc và biên hiệu lực của loại mã đang phát hành | Các chương trình mã chưa kích hoạt | Xác nhận chương trình mới cần test bổ sung trước khi bật |
| R-05 hiệu năng | Kịch bản 300 yêu cầu đồng thời với bộ dữ liệu và tài nguyên chuẩn | Không suy rộng sang 1.000 yêu cầu đồng thời hoặc ngày sự kiện lớn | Tài liệu hóa khả năng chịu tải đã đo; lập kế hoạch capacity riêng |
| R-06 giao diện | Các kích thước thuộc thiết bị hỗ trợ đã chốt | iOS và trình duyệt ngoài danh sách hỗ trợ | Phải nói rõ phạm vi hỗ trợ trong tiêu chí phát hành |

Ba trạng thái cần phân biệt:

- **In scope:** nhóm có kế hoạch thực thi và đánh giá bằng chứng trong vòng hiện tại.
- **Out of scope:** xác định là không thuộc cam kết kiểm thử của vòng này, có lý do và người chịu trách nhiệm.
- **Deferred / blocked:** có giá trị hoặc đã dự kiến kiểm tra nhưng chưa thực thi vì phụ thuộc, thời gian, môi trường hoặc quyết định; phải tiếp tục theo dõi.

Không nên ghi “không có rủi ro” cho hạng mục out of scope. Loại trừ khỏi kiểm thử là quyết định về **hoạt động kiểm thử**, không làm mất rủi ro sản phẩm.

### 6.2. Ví dụ một phạm vi dễ hiểu nhưng chưa đủ

“Kiểm tra thanh toán trên staging” còn thiếu:

1. Thanh toán bằng phương thức nào, giao dịch ở trạng thái nào?
2. Tích hợp thật với môi trường sandbox đối tác hay dùng mock?
3. Có kiểm tra retry, timeout, đảo thứ tự sự kiện và thao tác đồng thời?
4. Xem kết quả trên UI hay cả DB, hàng đợi, hóa đơn và log?
5. Có giới hạn nào về tải, dữ liệu, quyền, cấu hình và phiên bản?

Một câu phạm vi hoàn thiện hơn:

> “Trên build X tại staging, kiểm tra luồng xác nhận đơn thanh toán qua sandbox của nhà cung cấp P, bao gồm callback thành công lặp theo thứ tự và gần như đồng thời, retry sau mất phản hồi, cập nhật trạng thái đơn và tính duy nhất của bản ghi ghi nhận thanh toán; quan sát API, DB, event log đã ẩn dữ liệu nhạy cảm. Không suy rộng kết quả sang đường truyền production hay các phương thức thanh toán chưa tích hợp.”

## 7. Thiết kế test case để bao phủ đúng rủi ro

Khi vùng và mục tiêu đã rõ, chọn kỹ thuật kiểm thử tương ứng với cơ chế failure, rồi ghi test case có tiền điều kiện và oracle xác định.

| ID ca | Rủi ro liên kết | Điều kiện và hành động chính | Expected result / điểm quan sát | Kỹ thuật |
| --- | --- | --- | --- | --- |
| T-01 | R-01 | Gửi hai callback thành công có cùng mã giao dịch, cách nhau một khoảng ngắn | Trạng thái đơn đúng, chỉ một lần ghi nhận thành công và một chuỗi tác dụng phụ đúng | Chuyển trạng thái, lặp sự kiện |
| T-02 | R-01 | Hai callback giống nhau đến song song | Kết quả nghiệp vụ vẫn không bị ghi trùng | Tương tranh, kiểm thử tích hợp |
| T-03 | R-01 | DB đã cập nhật nhưng phản hồi callback bị mất; đối tác retry | Không xử lý lại hậu quả đã hoàn tất | Mô phỏng lỗi, phục hồi |
| T-04 | R-02 | Người dùng A gọi API chi tiết đơn của B bằng ID hợp lệ | Từ chối theo hợp đồng API, body không chứa dữ liệu riêng của B | Phân vùng quyền, kiểm thử bảo mật |
| T-05 | R-02 | Người dùng A thử sửa địa chỉ giao hàng trên đơn của B | Không sửa DB, trả kết quả từ chối phù hợp | Bảng quyết định phân quyền |
| T-06 | R-03 | Chỉ còn một sản phẩm, gửi hai yêu cầu đặt hàng hợp lệ gần như đồng thời | Số đơn xác nhận không vượt số lượng khả dụng, dữ liệu kho nhất quán | Tương tranh, bất biến dữ liệu |
| T-07 | R-04 | Mã còn hiệu lực ngay trước thời điểm hết hạn theo múi giờ đặc tả | Quyết định áp mã và số tiền đúng theo quy tắc | Giá trị biên thời gian |
| T-08 | R-04 | Mã tại đúng mốc hết hạn theo quy tắc đã xác nhận | Không áp mã nếu thời điểm đó bị loại trừ theo đặc tả | Giá trị biên, oracle |
| T-09 | R-05 | Chạy mô hình 300 yêu cầu đồng thời trong thời lượng mẫu đã chốt | Ghi p95, throughput, tỷ lệ lỗi; đánh giá ngưỡng 2 giây cùng tiêu chí tỷ lệ lỗi nếu đã định | Kiểm thử hiệu năng |
| T-10 | R-06 | Hoàn thành luồng đặt hàng trên các cỡ màn hình được ưu tiên | Không có nội dung/nút quan trọng bị che hoặc không thao tác được | Tương thích, khả năng sử dụng |

Ví dụ trên chưa phải toàn bộ bộ test. Khi lập kế hoạch thật, mỗi ca cần cả mã phiên bản, dữ liệu thử, cách cô lập trạng thái, bước thực thi, thông tin môi trường và cách thu thập bằng chứng.

### 7.1. Kỹ thuật nào giải quyết nhóm rủi ro nào?

| Tình huống rủi ro | Kỹ thuật thường có ích | Giới hạn cần nhớ |
| --- | --- | --- |
| Sai ở ngưỡng tuổi, ngày, tiền, số lượng | Phân vùng tương đương, giá trị biên | Không chứng minh đúng cho mọi giá trị trong phân vùng |
| Nhiều điều kiện quyết định quyền/khuyến mãi | Bảng quyết định, tổ hợp điều kiện | Bảng thiếu luật sẽ dẫn đến thiếu ca |
| Luồng đơn hàng có nhiều trạng thái | Chuyển trạng thái, kiểm tra chuỗi hành động | Mô hình trạng thái có thể thiếu sự kiện bất ngờ |
| Kết hợp thiết bị, mạng, loại người dùng, mã | Pairwise hoặc kết hợp có trọng số rủi ro | Lỗi đòi hỏi ba yếu tố trở lên có thể không bị kích hoạt |
| Retry, xử lý đồng thời, mất phản hồi | Fault injection, concurrency test, kiểm tra idempotency | Không thể đảm bảo đã kích hoạt mọi cách lập lịch thực thi |
| Hiệu năng và suy giảm khi tải tăng | Load/stress/soak test có mô hình rõ | Chỉ có hiệu lực cho môi trường, tải và khoảng thời gian đo |
| Lỗ hổng khám phá ngoài kịch bản định trước | Exploratory testing, đánh giá bảo mật có chủ đích | Phụ thuộc kinh nghiệm, cần ghi lại mục tiêu và bằng chứng |

### 7.2. Test oracle phải nhìn vào hậu quả của rủi ro

Nếu R-03 là “bán vượt tồn kho”, việc kiểm tra hai phản hồi HTTP 200/409 **chưa đủ**. Có thể API báo một yêu cầu thất bại nhưng DB vẫn trừ tồn kho hai lần. Điểm quan sát cần bám theo hậu quả: số lượng đơn xác nhận, tồn kho sau giao dịch, trạng thái của đơn thất bại và dữ liệu được hoàn nguyên nếu có rollback.

Một oracle tốt thường kết hợp **kết quả bên ngoài** (phản hồi API/UI) với **tác dụng phụ bên trong** (DB, sự kiện, log và trạng thái hệ thống). Tuy nhiên, không nên ghép test với chi tiết triển khai không cần thiết đến mức mọi lần tái cấu trúc nội bộ đều làm test hỏng. Chọn đúng mức quan sát theo mục tiêu kiểm thử.

### 7.3. Ví dụ mẫu test case theo rủi ro

~~~text
ID: T-06
Risk ID: R-03 — hai đơn cùng chiếm sản phẩm cuối kho
Objective: Không xác nhận vượt số lượng tồn kho khả dụng
Level/type: Integration; functional + concurrency
Precondition:
  - Build và cấu hình DB đã được ghi nhận
  - Sản phẩm SKU-01 có số lượng khả dụng = 1
  - Hai tài khoản có quyền đặt hàng và đủ điều kiện
Data: Hai yêu cầu hợp lệ, cùng SKU-01, mỗi yêu cầu số lượng 1
Steps:
  1. Đồng bộ thời điểm gửi hai yêu cầu tạo đơn gần như cùng lúc
  2. Ghi nhận phản hồi, mã yêu cầu và thời điểm xử lý
  3. Truy vấn số đơn đã xác nhận và trạng thái tồn kho
Expected:
  - Số lượng đã xác nhận không vượt quá 1
  - Dữ liệu kho và trạng thái đơn nhất quán theo hợp đồng nghiệp vụ
  - Không phát sinh bản ghi giữ hàng/giảm tồn kho sai còn tồn đọng
Evidence: Kết quả API, request ID, snapshot/truy vấn DB đã khử định danh
Cleanup: Hoàn nguyên dữ liệu thử
~~~

Nếu chưa có quy tắc rõ về đặt giữ chỗ hoặc hoàn nguyên, cần bổ sung yêu cầu thay vì tùy ý đặt kết quả mong đợi. Oracle sai có thể làm test pass dù hành vi nghiệp vụ sai, hoặc fail khi hệ thống thực hiện đúng thiết kế.

## 8. Dữ liệu và môi trường là một phần của phạm vi

Đôi khi nhóm đã chọn đúng rủi ro nhưng môi trường không kích hoạt được nó. Ví dụ: chạy T-02 tuần tự, không tạo được callback song song; dùng DB in-memory không có ràng buộc giao dịch như DB production; hoặc giả lập thanh toán luôn phản hồi tức thì. Khi đó, **test case có tên đúng nhưng bằng chứng chưa chứng minh mục tiêu**.

Một kế hoạch phù hợp cần làm rõ:

1. **Phiên bản:** mã build, cấu hình và thay đổi so với lần kiểm thử trước.
2. **Dữ liệu:** tài khoản, phân quyền, số lượng kho, trạng thái đơn, mã giao dịch giả, ngày hiệu lực; dữ liệu độc lập và có thể đặt lại.
3. **Tích hợp:** hệ thống thật, sandbox, stub hay mock ở từng ranh giới; sự khác biệt với production.
4. **Điều kiện kích hoạt:** mạng chậm, timeout, retry, callback lặp, nhiều phiên đồng thời, đồng hồ điều khiển được.
5. **Quan sát:** response, DB, hàng đợi, audit log, sự kiện, kết quả tính tiền, chỉ số thời gian.
6. **An toàn dữ liệu:** tài khoản test, dữ liệu tổng hợp/đã khử định danh, log không chứa bí mật.
7. **Tái hiện và dọn dẹp:** seed/reset, cô lập test, kiểm soát random/time và cách phát hiện test flaky.

Nếu không thể dựng điều kiện cần thiết, đánh dấu **BLOCKED/NOT RUN** cho bằng chứng đó và ghi rủi ro còn lại. Không chuyển thành PASS chỉ vì unit test của một thành phần gần đó đã đạt.

## 9. Đo mức bao phủ rủi ro thế nào cho trung thực?

Độ bao phủ rủi ro (risk coverage) không đồng nhất với code coverage hoặc phần trăm test pass. Nó trả lời: **những rủi ro quan trọng nào đã có mục tiêu rõ, có ca kiểm thử phù hợp, đã thực thi và có bằng chứng đáng tin?**

### 9.1. Bảng truy vết có thể dùng trong dự án

| Risk ID | Mục tiêu liên kết | Test ID | Trạng thái thực thi minh họa | Bằng chứng và khoảng trống |
| --- | --- | --- | --- | --- |
| R-01 | Không ghi trùng khi callback retry/đồng thời | T-01, T-02, T-03 | T-01 PASS; T-02 FAIL; T-03 NOT RUN | Đã phát hiện lỗi xử lý đồng thời; thiếu bằng chứng trường hợp mất phản hồi |
| R-02 | Không vượt quyền đọc/sửa đơn | T-04, T-05 | PASS, PASS | Đã kiểm tra hai cách vượt quyền; chưa suy ra mọi lỗ hổng |
| R-03 | Không xác nhận vượt tồn kho | T-06 | PASS | Đã thử cạnh tranh một sản phẩm cuối trong môi trường tích hợp |
| R-04 | Áp mã đúng ở biên thời gian | T-07, T-08 | PASS, PASS | Cần xác minh thêm phân loại mã ở nhiều múi giờ nếu có |
| R-05 | Đo p95 theo tải quy định | T-09 | BLOCKED | Chưa có môi trường hiệu năng đại diện; vẫn còn rủi ro |
| R-06 | Giao diện sử dụng được trên thiết bị hỗ trợ | T-10 | PASS | Chỉ áp dụng cho những thiết bị đã thử |

Trong ví dụ này:

- **6/6 rủi ro có ít nhất một mục tiêu và ca kiểm thử được liên kết**: đó là coverage **thiết kế trên danh sách rủi ro đã biết**, không phải chứng minh rủi ro đã được giải quyết.
- **4/6 rủi ro có mọi ca liên kết đã thực thi và đạt** (R-02, R-03, R-04, R-06); R-01 còn ca fail và chưa chạy, R-05 bị chặn. Con số chỉ có nghĩa khi quy tắc “mọi ca liên kết đạt” đã được xác định.
- Các rủi ro không có trong bảng, các biến thể chưa nghĩ đến và thiếu sót của oracle **không nằm trong mẫu số**. Vì vậy tỷ lệ bao phủ cao không có nghĩa toàn bộ hệ thống an toàn.

Một test có thể liên kết nhiều rủi ro và một rủi ro thường cần nhiều test. Không nên cộng số lượng test rồi coi như số lượng rủi ro đã xử lý. Với rủi ro cao, nên chỉ rõ **độ sâu đã thực thi**: kiểm tra điều kiện bình thường, giá trị biên, lỗi kết nối, tương tranh, tải, v.v.

### 9.2. Các trạng thái cần báo cáo riêng

| Trạng thái | Ý nghĩa khi đối chiếu mục tiêu |
| --- | --- |
| PASS | Trường hợp được thực thi đúng điều kiện và oracle hiện tại; kết quả đạt |
| FAIL | Đã quan sát sai lệch so với expected result; cần phân tích nguyên nhân |
| NOT RUN | Chưa thực thi dù đã thiết kế |
| BLOCKED | Chưa thể thực thi vì phụ thuộc, môi trường, dữ liệu hoặc hạ tầng |
| INCONCLUSIVE | Đã thử nhưng chưa thể kết luận do bằng chứng hoặc oracle không đủ |

Không nên tính NOT RUN, BLOCKED, INCONCLUSIVE là PASS. Nếu báo cáo pass rate, cần ghi mẫu số rõ ràng, ví dụ “7 PASS / 8 ca đã cho kết luận PASS hoặc FAIL”, và báo cáo riêng hai ca chưa chạy. Có thể còn ca không kết luận; không được giấu chúng bằng một phần trăm tổng hợp.

### 9.3. Bằng chứng sau kiểm thử thay đổi đánh giá rủi ro ra sao?

Khi T-02 FAIL, nhóm đã có **bằng chứng một failure**, có thể mở bug, điều tra nguyên nhân, sửa và chạy lại các ca liên quan. Khi T-02 PASS, nhóm **tăng mức tin cậy** rằng hệ thống xử lý đúng điều kiện vừa thử, nhưng chưa bảo đảm mọi lịch thực thi đồng thời đều đúng. Khi T-09 BLOCKED, mức chưa chắc chắn về hiệu năng vẫn cao.

**Kiểm thử tự nó không luôn làm giảm khả năng failure trong sản phẩm.** Phát hiện rồi sửa defect, thay đổi kiến trúc, bổ sung kiểm soát hoặc giảm phạm vi phát hành mới có thể giảm rủi ro. Những lần chạy test đạt chủ yếu giảm *sự không chắc chắn* trong phạm vi bằng chứng đã có.

## 10. Xử lý rủi ro còn lại và ra quyết định phát hành

Một vòng kiểm thử có giới hạn về nhân lực, thời gian và môi trường. Trước khi phát hành, nhóm nên xem cả **rủi ro trước kiểm soát**, **những kiểm soát đã áp dụng** và **rủi ro còn lại (residual risk)**.

| Kết quả thực tế | Hành động khả thi | Ví dụ |
| --- | --- | --- |
| Phát hiện failure nghiêm trọng | Sửa defect, kiểm chứng lại, hồi quy quanh vùng thay đổi | R-01 sinh hai bản ghi khi callback đồng thời |
| Rủi ro cao nhưng chưa thể thử | Loại bỏ trở ngại môi trường, lên lịch kiểm tra chuyên sâu hoặc dời phát hành vùng liên quan | R-05 chưa có môi trường tải |
| Chưa thể giải quyết hoàn toàn | Thêm phòng vệ và giám sát, giới hạn tính năng/lưu lượng, chuẩn bị rollback | Giới hạn đơn hàng đồng thời khi chưa có phương án kho hoàn chỉnh |
| Chấp nhận rủi ro còn lại | Người có thẩm quyền ghi rõ phạm vi, hậu quả, lý do và điều kiện theo dõi | Bố cục phụ lệch nhẹ trên thiết bị ít dùng, không chặn thao tác |

Quyết định cần có người chịu trách nhiệm và bằng chứng. QA hoặc tester cung cấp thông tin và đánh giá; quyết định phát hành thường phải được thống nhất với chủ sản phẩm, kỹ thuật và các bên chịu rủi ro theo cơ chế của tổ chức. Không nên để trạng thái “PASS” của một tập test biến thành quyết định phát hành tự động nếu còn lỗi quan trọng hoặc khoảng trống lớn.

### Mẫu báo cáo kết thúc dựa trên rủi ro

~~~text
Phiên bản: Checkout build X, môi trường staging và test tích hợp
Phạm vi: Web + Android; đặt hàng, kho, thanh toán, quyền truy cập,
         mã ưu đãi và API xác nhận đơn

R-01 Thanh toán: T-01 PASS, T-02 FAIL, T-03 NOT RUN
  - Failure: callback đồng thời tạo xử lý nghiệp vụ trùng
  - Rủi ro còn lại: CAO; cần sửa và chạy lại trước quyết định phát hành
R-02 Phân quyền: T-04 và T-05 PASS
  - Chưa thay thế đánh giá bảo mật chuyên sâu
R-03 Tồn kho: T-06 PASS
  - Đã kiểm tra cạnh tranh sản phẩm cuối trên môi trường tích hợp
R-04 Mã ưu đãi: T-07 và T-08 PASS
  - Chưa kiểm tra mọi chương trình mã của tương lai
R-05 Hiệu năng: T-09 BLOCKED
  - Chưa có bằng chứng đáp ứng p95 ở 300 yêu cầu đồng thời
R-06 Giao diện: T-10 PASS trong danh sách thiết bị hỗ trợ

Quyết định cần có:
  - Sửa và kiểm chứng lại lỗi R-01
  - Xử lý phụ thuộc hiệu năng R-05 hoặc có quyết định chấp nhận rủi ro
  - Ghi nhận phạm vi chưa kiểm tra và các biện pháp vận hành sau phát hành
~~~

Nên đọc báo cáo theo từng **risk ID**, không chỉ một tổng số lỗi. Một defect thuộc R-01 có thể quan trọng hơn hàng chục vấn đề hình thức; ngược lại, “không có lỗi” ở R-05 khi chưa chạy test không phải tín hiệu chất lượng.

## 11. Duy trì liên kết rủi ro – mục tiêu – phạm vi khi hệ thống thay đổi

Rủi ro không đứng yên. Thay đổi về luồng nghiệp vụ, mã nguồn, dịch vụ ngoài, lưu lượng, dữ liệu hoặc nhóm người dùng có thể làm khu vực từng ít rủi ro trở thành ưu tiên cao. Vì thế bảng truy vết cần được xem lại tại các mốc:

1. **Khi nhận yêu cầu:** xác định hậu quả nghiệp vụ, trách nhiệm dữ liệu, người dùng và tình huống cực đoan.
2. **Khi thiết kế hệ thống:** rà ranh giới dịch vụ, trạng thái, phụ thuộc và giả định tích hợp.
3. **Khi có thay đổi lớn hoặc defect:** cập nhật risk ID, mục tiêu, test liên quan và phạm vi regression.
4. **Trước phát hành:** xem kết quả thực thi, điều chưa kiểm tra, lỗi mở, điều kiện giám sát và quyết định của người chịu trách nhiệm.
5. **Sau sự cố hoặc phản hồi người dùng:** thêm tình huống thực tế vào bản đồ rủi ro và các ca kiểm thử phù hợp.

Ví dụ: nếu nhóm thay từ callback thanh toán tuần tự sang xử lý qua hàng đợi nhiều consumer, R-01 cần được đánh giá lại. Những test vẫn pass ở cấu hình cũ chưa đủ bằng chứng cho race condition trong kiến trúc mới.

### Phân công trách nhiệm để tránh “rủi ro vô chủ”

| Vai trò | Đóng góp phù hợp |
| --- | --- |
| Chủ sản phẩm / đại diện nghiệp vụ | Xác định hậu quả thực tế, ưu tiên giá trị và tiêu chí chấp nhận |
| Lập trình viên / kiến trúc sư | Chỉ ra đường đi dữ liệu, phụ thuộc, giả định, điểm yếu kỹ thuật và kiểm soát hiện có |
| Tester / QA | Biến rủi ro thành mục tiêu, phạm vi, test case, oracle và báo cáo bằng chứng |
| Vận hành / bảo mật / dữ liệu (khi liên quan) | Làm rõ giới hạn môi trường, giám sát, dữ liệu nhạy cảm, năng lực chịu tải |
| Người quyết định phát hành | Xem rủi ro còn lại, chọn sửa, hoãn, giảm phạm vi hoặc chấp nhận theo thẩm quyền |

Trách nhiệm có thể gộp trong đội nhỏ, nhưng mỗi rủi ro quan trọng vẫn cần **người theo dõi và quyết định cụ thể**.

## 12. Các sai lầm thường gặp

| Nhầm lẫn | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| “Rủi ro = tên tính năng.” | “Thanh toán” quá rộng, không biết thử tình huống nào. | Nêu điều kiện kích hoạt, failure và hậu quả: callback lặp có thể ghi nhận trùng. |
| “Mục tiêu = chạy đủ 100 test.” | Đo số lượng thay vì giá trị bằng chứng. | Nêu hành vi/thuộc tính muốn đánh giá, điều kiện và oracle. |
| “Trong phạm vi” nghĩa là đã kiểm tra đủ. | Che giấu test chưa chạy hoặc chỉ kiểm tra đường đi thuận lợi. | Tách thiết kế, thực thi, kết quả và biến thể chưa xét. |
| “Out of scope” nghĩa là không có rủi ro. | Rủi ro bị loại khỏi báo cáo, không có người chấp nhận. | Ghi hậu quả, lý do loại trừ, người chịu trách nhiệm và khi xem lại. |
| “Risk score là xác suất thật.” | Quyết định theo điểm số giả chính xác. | Dùng điểm để thảo luận; kiểm tra tác động, sự không chắc chắn và điều kiện cụ thể. |
| “Không phát hiện lỗi nghĩa là rủi ro đã hết.” | Kết luận vượt bằng chứng. | Báo cáo phạm vi, oracle, môi trường và khoảng trống. |
| “Một UI E2E test bao được toàn bộ rủi ro.” | Bỏ lỡ race, quyền API, dữ liệu, tải và sự cố hạ tầng. | Chọn cấp độ và loại kiểm thử theo cơ chế failure. |
| “Test pass trên mock chứng minh tích hợp thật đúng.” | Bỏ sót thay đổi hợp đồng, retry và hành vi đối tác. | Phân biệt bằng chứng mock, sandbox và tích hợp thực tế. |

## 13. Thực hành: tự xây kế hoạch theo vùng rủi ro

### Bài tập 1 — Hệ thống đặt lịch khám

Một ứng dụng đặt lịch cho phép người dùng chọn bác sĩ, giờ khám, thanh toán phí giữ chỗ và hủy lịch. Chỉ còn **một lịch trống** lúc 9:00. Hai bệnh nhân có thể cùng chọn giờ đó. Hệ thống còn gửi thông báo khi hủy lịch.

Hãy hoàn thiện bốn mục:

1. Nêu hai vùng rủi ro và phát biểu rõ **điều kiện → failure có thể có → hậu quả**.
2. Với mỗi rủi ro, viết một **mục tiêu kiểm thử có thể quan sát**.
3. Chọn phạm vi gồm ít nhất một cấp độ kiểm thử, loại kiểm thử, dữ liệu và môi trường.
4. Ghi một điều **chưa thể kết luận** ngay cả khi các ca đề xuất đều PASS.

**Gợi ý lời giải:**

| Vùng rủi ro | Mục tiêu | Phạm vi khả thi | Giới hạn bằng chứng |
| --- | --- | --- | --- |
| Hai người đồng thời đặt một khung giờ cuối | Chỉ một người được xác nhận trong lúc một suất còn trống; DB không có đặt chỗ trùng | Integration test đặt lịch và DB; hai request đồng thời, một suất ban đầu, quan sát trạng thái cuối | Chưa chứng minh mọi mức tải, mọi cách lập lịch hoặc mọi đường mạng |
| Hủy lịch khi thông báo đã xếp hàng | Không gửi thông báo xác nhận cũ gây hiểu nhầm sau khi trạng thái hủy đã có hiệu lực, theo quy tắc đã thống nhất | System/integration test chuyển trạng thái và hàng đợi, thử sự kiện đến muộn | Cần xác nhận chính sách gửi thông báo và kiểm chứng với nhà cung cấp thực |

### Bài tập 2 — Điền bảng truy vết

Cho các thông tin sau:

- R-11: nguy cơ lộ dữ liệu cá nhân do API trả thông tin của người khác.
- O-11: người dùng thường không được đọc dữ liệu ngoài quyền.
- T-11: thử lấy hồ sơ của người dùng khác với token hợp lệ.
- T-11 đang PASS nhưng nhóm mới kiểm tra trên một vai trò và chưa kiểm tra token hết hạn.

Hãy cho biết nên ghi R-11 là **đã giải quyết hoàn toàn** hay **đã có bằng chứng một phần**, rồi đề xuất hai bước bổ sung.

**Gợi ý:** R-11 mới có bằng chứng một phần; nên kiểm tra thêm ma trận vai trò/phân quyền, token sai hoặc hết hạn và các hành động sửa/xóa nếu thuộc quyền truy cập cần bảo vệ. Đồng thời cần kiểm tra body/error response không làm lộ dữ liệu riêng.

### Bài tập 3 — Quyết định trong điều kiện giới hạn

Nhóm chỉ còn một ngày kiểm thử. Hai mục chưa thực hiện:

- A: thử lại luồng thanh toán sau timeout, có nguy cơ ghi nhận tiền hai lần.
- B: kiểm tra khoảng cách icon phụ trên 12 cỡ màn hình.

Hãy chọn mục ưu tiên theo đánh giá tác động/khả năng xảy ra, ghi giả định và đề xuất cách xử lý mục còn lại.

**Gợi ý:** Nếu không có bằng chứng đặc biệt khác, A thường có hậu quả cao hơn và nên ưu tiên thử tình huống timeout/retry, trạng thái DB và kết quả giao dịch. Với B, có thể chọn một tập màn hình đại diện, kiểm tra nhanh theo thời gian còn lại, hoặc ghi phạm vi chưa thực hiện và người chấp nhận. Tuy nhiên, nếu icon phụ là nút khẩn cấp hoặc cản trở chức năng thiết yếu, mức ảnh hưởng cần được đánh giá lại.

## 14. Checklist áp dụng vào dự án

Trước khi kết luận “đã kiểm thử đủ cho vòng phát hành này”, hãy trả lời:

- [ ] Mỗi vùng ưu tiên có phát biểu rủi ro theo **điều kiện, hành vi sai và hậu quả**.
- [ ] Các rủi ro được xem xét từ yêu cầu, thay đổi, sự cố cũ, kiến trúc và người dùng.
- [ ] Ưu tiên có lý do rõ về ảnh hưởng, khả năng xảy ra và thông tin chưa chắc chắn.
- [ ] Mỗi rủi ro quan trọng có **mục tiêu kiểm thử cụ thể**, oracle và điểm quan sát phù hợp.
- [ ] Phạm vi ghi rõ thành phần, vai trò, dữ liệu, trạng thái, cấp độ, loại kiểm thử và môi trường.
- [ ] Có test case cho **đường đi bình thường, biên, lỗi và tương tác** đúng với từng cơ chế rủi ro.
- [ ] Bảng truy vết liên kết risk ID → objective → test case → trạng thái/bằng chứng.
- [ ] PASS, FAIL, NOT RUN, BLOCKED và INCONCLUSIVE được phân biệt.
- [ ] Các hạng mục ngoài phạm vi hoặc chưa thực hiện vẫn có lý do, hậu quả và người chịu trách nhiệm.
- [ ] Báo cáo cuối nêu **rủi ro còn lại** và quyết định sửa, giảm thiểu, hoãn hoặc chấp nhận có thẩm quyền.

## 15. Ghi nhớ

**Vùng rủi ro cho biết điều gì đáng lo; mục tiêu kiểm thử biến nỗi lo thành câu hỏi có thể kiểm chứng; phạm vi kiểm thử xác định sẽ tìm bằng chứng ở đâu và trong những điều kiện nào.** Test case và kết quả thực thi hoàn thành chuỗi truy vết, còn đánh giá rủi ro còn lại giúp người có trách nhiệm đưa ra quyết định.

Một kế hoạch kiểm thử hữu ích không hứa kiểm tra mọi thứ. Nó giải thích **vì sao chọn những tình huống này, điều gì đã được chứng minh trong phạm vi đã thử và điều quan trọng nào vẫn chưa biết**. Đó là nền tảng để thiết kế test case, phối hợp kiểm thử thủ công/tự động và đánh giá chất lượng theo rủi ro một cách trung thực.
