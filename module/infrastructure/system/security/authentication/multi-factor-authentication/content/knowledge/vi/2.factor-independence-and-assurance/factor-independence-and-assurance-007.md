# Giới hạn thử sinh trắc học, chống giả mạo và phương án thay thế

Một người dùng mở khóa điện thoại bằng khuôn mặt, nhưng camera không nhận ra họ khi đeo khẩu trang. Người khác dùng vân tay để đăng nhập, nhưng cảm biến liên tục báo lỗi vì tay ướt. Trong khi đó, kẻ tấn công có thể thử dùng ảnh, mặt nạ, dấu vân tay nhân tạo hoặc luồng hình ảnh giả để đánh lừa hệ thống. Nếu cho phép thử vô hạn, khả năng lạm dụng tăng lên; nếu khóa tài khoản quá nhanh, người dùng hợp lệ lại không thể truy cập.

Đó là ba bài toán phải giải quyết **cùng nhau** khi triển khai sinh trắc học: **giới hạn số lần thử**, **chống giả mạo** và **phương án xác thực thay thế an toàn**. Mục tiêu không chỉ là “nhận đúng người” mà còn là duy trì mức bảo đảm xác thực trong điều kiện thực tế, khi cảm biến lỗi, người dùng mất khả năng sử dụng một phương thức hoặc kẻ tấn công cố đi vòng qua quy trình.

Bài học nằm trong chương **Tính độc lập và mức bảo đảm xác thực** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Nội dung áp dụng cho bảo mật nói chung, **không phụ thuộc ngôn ngữ lập trình, nền tảng hay nhà cung cấp**.

Sau bài học, bạn có thể:

- Giải thích tại sao đối sánh sinh trắc học có xác suất sai và tại sao phải giới hạn thử.
- Phân biệt lỗi nhận nhầm, lỗi từ chối người hợp lệ, chất lượng mẫu và phát hiện giả mạo.
- Xác định các lớp tấn công lên cảm biến, đường thu nhận tín hiệu, thiết bị và quy trình đăng ký.
- Xây dựng chính sách đếm lần thử, trì hoãn, khóa tạm thời, cảnh báo và mở khóa không gây tác dụng ngược.
- Chọn phương án thay thế khi sinh trắc học không sử dụng được, mà không vô tình hạ mức bảo vệ của tài khoản.
- Liên hệ sinh trắc học với tính độc lập của các yếu tố, passkey/WebAuthn và quyền riêng tư.
- Đọc các chỉ số đánh giá thử nghiệm và lập checklist vận hành, tiếp cận và phục hồi.

## 1. Sinh trắc học xác minh điều gì?

Sinh trắc học dùng đặc điểm thể chất hoặc hành vi để so sánh một mẫu thu nhận được với dữ liệu tham chiếu đã đăng ký. Các phương thức phổ biến gồm vân tay, khuôn mặt, mống mắt; nhận diện giọng nói hoặc đặc điểm hành vi có mô hình và độ tin cậy khác nhau.

Trong xác thực, thường có hai giai đoạn:

1. **Đăng ký (*enrollment*):** hệ thống thu nhận mẫu đủ chất lượng, thiết lập dữ liệu tham chiếu và ràng buộc nó với đúng người/tài khoản/trình xác thực.
2. **Xác minh (*verification*):** hệ thống thu mẫu mới và quyết định mẫu ấy có đủ gần với dữ liệu tham chiếu theo tiêu chí đã đặt hay không.

Một hình ảnh giống người dùng **không tự chứng minh người thật đang hiện diện**. Vì vậy thường cần thêm lớp phát hiện tấn công trình diện (*Presentation Attack Detection — PAD*), kiểm tra nguồn tín hiệu và chính sách xác thực.

```mermaid
flowchart TD
    A["Người dùng yêu cầu xác thực"] --> B["Thu mẫu từ cảm biến"]
    B --> C{"Chất lượng mẫu đủ?"}
    C -->|Không| Q["Hướng dẫn lấy lại mẫu hoặc đổi phương thức"]
    C -->|Có| D["Kiểm tra dấu hiệu giả mạo / PAD"]
    D -->|Nghi giả mạo| X["Từ chối, ghi nhận sự kiện rủi ro"]
    D -->|Đạt| E["Đối sánh với tham chiếu đã đăng ký"]
    E --> F{"Vượt ngưỡng chấp nhận?"}
    F -->|Không| R["Từ chối, áp dụng chính sách thử lại"]
    F -->|Có| G["Kết hợp các điều kiện xác thực khác"]
    G --> H["Chỉ tạo phiên khi chính sách toàn bộ đạt"]
```

Sơ đồ là mô hình khái niệm, **không khẳng định mọi thiết bị triển khai PAD và đối sánh theo đúng thứ tự này**. Một số trình xác thực kết hợp nhiều tín hiệu trong cùng bộ xử lý bảo mật; ứng dụng bên ngoài chỉ nhận kết quả xác thực được hệ điều hành hoặc trình xác thực cung cấp.

### Xác minh khác nhận dạng

| Hoạt động | Câu hỏi | Lưu ý |
| --- | --- | --- |
| **Xác minh 1:1** | “Mẫu hiện tại có khớp tham chiếu đã gắn với tài khoản/trình xác thực này không?” | Phù hợp nhiều luồng mở khóa, đăng nhập |
| **Nhận dạng 1:N** | “Mẫu này giống người nào trong tập tham chiếu?” | Tập ứng viên lớn có thể tạo rủi ro nhận nhầm và quyền riêng tư khác |
| **Phát hiện trình diện giả (PAD)** | “Tín hiệu có dấu hiệu một phương tiện giả mạo hoặc trình diện không hợp lệ không?” | Không thay thế đối sánh danh tính |
| **Xác minh danh tính ban đầu** | “Tài khoản này đã được đăng ký cho đúng người ngoài đời chưa?” | Khác với việc xác thực lại người đã đăng ký |

Một ảnh selfie khi mở tài khoản có thể nằm trong **xác minh danh tính ban đầu**, còn mở khóa ứng dụng bằng khuôn mặt là **xác thực**. Không nên áp dụng cùng kết luận bảo đảm cho hai quy trình khác mục đích.

## 2. Vì sao không thể cho thử sinh trắc học vô hạn?

Đối sánh sinh trắc học thường dựa trên điểm tương đồng và ngưỡng chấp nhận, thay vì so sánh hai chuỗi bí mật giống hệt nhau. Do nhiễu cảm biến, ánh sáng, tư thế, lão hóa hoặc các biến đổi khác, một người hợp lệ đôi khi bị từ chối. Ngược lại, cũng tồn tại khả năng mẫu không đúng người được chấp nhận.

Nếu một kẻ tấn công được phép gửi rất nhiều mẫu khác nhau mà không có hạn chế, họ có thêm cơ hội tìm được mẫu vượt ngưỡng, dò hành vi hệ thống hoặc khai thác điểm yếu của cảm biến/PAD. Nhưng một người hợp lệ cũng có thể cần thử lại vì tay ướt, camera bẩn hoặc điều kiện môi trường.

Vì thế chính sách tốt phải cân bằng:

- **Chống thử lặp có chủ đích:** giới hạn tốc độ, số lần và điều kiện tạo yêu cầu.
- **Tránh từ chối dịch vụ cho người hợp lệ:** phân biệt mẫu lỗi chất lượng, sai đối sánh và dấu hiệu tấn công.
- **Duy trì đường truy cập dự phòng:** cho phép xác thực thay thế có bảo đảm phù hợp.
- **Chống lách qua kênh khác:** không để đăng nhập qua phương thức dự phòng quá yếu hoặc đếm riêng từng thiết bị mà bỏ qua tấn công phân tán.

Giới hạn thử chỉ là một lớp phòng vệ. Nếu kẻ tấn công **thay thế được kết quả cảm biến** hoặc sửa phần mềm quyết định “đã xác minh”, một bộ đếm ở giao diện không phải hàng rào đủ mạnh.

## 3. Hiểu đúng các chỉ số nhận nhầm và từ chối nhầm

Các thuật ngữ gần nhau thường bị dùng lẫn, dẫn tới tuyên bố sai về độ an toàn.

| Chỉ số | Nó đo điều gì? | Hệ quả nếu cao |
| --- | --- | --- |
| **FMR — False Match Rate** | Tỷ lệ so sánh hai mẫu **không cùng nguồn** nhưng thuật toán đối sánh chấp nhận nhầm, theo điều kiện thử nghiệm | Nguy cơ nhận nhầm ở tầng thuật toán |
| **FNMR — False Non-Match Rate** | Tỷ lệ so sánh hai mẫu **cùng nguồn** nhưng thuật toán từ chối, theo điều kiện thử nghiệm | Người dùng hợp lệ có thể phải thử lại |
| **FAR — False Acceptance Rate** | Tỷ lệ các lần thử của đối tượng không hợp lệ được cả hệ thống xác thực chấp nhận theo giao thức đo xác định | Hệ thống có thể cho qua yêu cầu không đúng người |
| **FRR — False Rejection Rate** | Tỷ lệ các lần thử hợp lệ bị cả hệ thống từ chối theo giao thức đo xác định | Khóa nhầm hoặc tăng hỗ trợ người dùng |
| **FTA/FTX — Failure to Acquire/Extract** | Không thu được mẫu hoặc đặc trưng đủ dùng để so sánh | Người dùng phải đặt lại ngón tay, đổi ánh sáng hoặc phương thức |

**FMR/FNMR** thường nói tới tầng so sánh mẫu. **FAR/FRR** có thể nói tới kết quả xác thực *từ đầu đến cuối*, tùy cách tổ chức thử nghiệm. Tài liệu sản phẩm có thể dùng các tên khác nhau; trước khi so sánh số liệu, phải đọc rõ **định nghĩa phép đo, tập mẫu, điều kiện và số lần thử được tính**.

Ví dụ chỉ để minh họa cách đọc: nếu trong **10.000 lượt so sánh hợp lệ** có 100 lượt bị từ chối, tỷ lệ từ chối ở phép đo đó là 1%. Điều này **không** đồng nghĩa 1% người dùng vĩnh viễn không thể đăng nhập: một người có thể thử lại, và các điều kiện mẫu không giống nhau. Tương tự, FMR thấp trong phòng thí nghiệm **không** có nghĩa xác suất một vụ chiếm tài khoản bằng mặt nạ, ảnh hoặc tín hiệu giả cũng thấp đúng bằng con số ấy.

### Ngưỡng đối sánh có thể tạo đánh đổi

Đặt ngưỡng khắt khe hơn thường giúp hạn chế nhận nhầm nhưng có thể từ chối thêm người hợp lệ. Nới ngưỡng có thể cải thiện trải nghiệm trong một số điều kiện nhưng tăng rủi ro chấp nhận nhầm. Không có một ngưỡng phù hợp cho mọi thiết bị, mọi nhóm người và mọi mức rủi ro.

Các câu hỏi cần hỏi nhà cung cấp hoặc nhóm đánh giá:

1. Chỉ số được đo trên thuật toán hay trên thiết bị/quy trình hoàn chỉnh?
2. Mẫu có đại diện cho cảm biến, ánh sáng, độ tuổi và điều kiện vận hành thực tế không?
3. Có phân tích sai số theo nhóm người dùng để phát hiện ảnh hưởng không đồng đều không?
4. Có ghi số lần thử, retry và chính sách timeout trong giao thức đo không?
5. PAD, chất lượng mẫu và kênh khôi phục có nằm trong đánh giá không?

## 4. Chống giả mạo: PAD, liveness và bảo vệ luồng tín hiệu

Tấn công sinh trắc học không chỉ là “tìm một người trông giống”. Nó có thể nhắm vào **vật được đưa trước cảm biến**, **đường truyền dữ liệu cảm biến**, **bộ xử lý đối sánh** hoặc **quy trình đăng ký và recovery**.

### 4.1. Presentation attack — tấn công trình diện

Đây là trường hợp một đối tượng hoặc phương tiện được đưa trước cảm biến nhằm tạo ra một phản hồi không được phép. Ví dụ:

- Ảnh in, ảnh hiển thị trên màn hình hoặc video trước camera nhận diện mặt.
- Mặt nạ hoặc vật liệu mô phỏng cấu trúc khuôn mặt.
- Vật liệu tạo vân tay nhân tạo đưa vào đầu đọc vân tay.
- Bản ghi giọng nói phát lại qua loa trước hệ thống nhận diện tiếng nói.

Phương tiện dùng trong tấn công trình diện thường được gọi là **PAI — Presentation Attack Instrument**. Cách PAI hoạt động và tỷ lệ thành công phụ thuộc cảm biến, môi trường và cơ chế phòng vệ; không phải mọi ảnh hay mọi mặt nạ đều qua được hệ thống.

**PAD** cố gắng phân biệt trình diện hợp lệ với một số kiểu tấn công. Nó có thể dựa trên tín hiệu chiều sâu, hồng ngoại, đặc điểm vật lý, phản hồi thử thách, tính nhất quán theo thời gian hoặc nhiều đặc trưng khác. Chi tiết thay đổi theo công nghệ và thường không công khai.

### 4.2. “Liveness” không đồng nghĩa chống mọi dạng giả mạo

*Liveness detection* thường được hiểu là kiểm tra dấu hiệu của một chủ thể sống hoặc một sự trình diện thật. Một hệ thống có thể yêu cầu chớp mắt, xoay mặt hoặc phát âm cụm từ; một hệ khác dùng cảm biến chiều sâu hoặc tín hiệu vật lý mà không cần người dùng tương tác.

Nhưng **chớp mắt không phải bảo đảm chống deepfake**, và “có chứng nhận PAD” không có nghĩa mọi loại tấn công mới hoặc mọi đường đưa tín hiệu giả đều bị loại trừ. Hiệu quả phải xét từng lớp tấn công, năng lực kẻ tấn công và điều kiện đo.

### 4.3. Injection attack — đưa tín hiệu giả sau cảm biến

Kẻ tấn công có thể nhắm vào điểm sau khi tín hiệu đã được cảm biến thu nhận, ví dụ cố thay một luồng hình ảnh/âm thanh, can thiệp vào kênh truyền dữ liệu hoặc giả mạo kết quả xác minh. Đây là rủi ro **khác** với việc giơ ảnh trước camera.

Một phép kiểm chỉ phân tích nội dung hình ảnh chưa chắc biết ảnh đó đến từ **camera thật hay nguồn phát ảo**. Vì vậy ngoài PAD còn cần:

- Bảo vệ đường truyền từ cảm biến đến thành phần xác minh khi kiến trúc hỗ trợ.
- Cơ chế bảo đảm tính toàn vẹn của ứng dụng, trình xác thực và kết quả xác minh.
- Challenge/nonce mới, chống dùng lại phản hồi cũ và ràng buộc phiên theo giao thức.
- Kiểm tra danh tính thiết bị/trình xác thực nếu chính sách bảo đảm yêu cầu.
- Cập nhật và theo dõi các kiểu tấn công mà cơ chế phòng vệ đã được đánh giá.

**Không trộn hai khái niệm:** một chữ ký WebAuthn hợp lệ có thể chống giả mạo phản hồi đăng nhập hoặc phishing theo giao thức, nhưng **không tự chứng minh một cảm biến sinh trắc cụ thể chống được mọi ảnh, mặt nạ hoặc thao tác trên thiết bị**.

### 4.4. Deepfake và nhận diện giọng nói

Ảnh/video tổng hợp, giả lập khuôn mặt hoặc giọng nói tạo bởi AI làm tăng sự đa dạng của đầu vào giả mạo. Với hệ thống xác minh từ xa nhận **file ảnh, video hoặc âm thanh qua thiết bị không kiểm soát**, cần đặc biệt chú ý nguồn tín hiệu và tính toàn vẹn của phiên.

Không thể đánh đồng “phân tích được deepfake bằng mô hình AI” với “đã giải quyết xong xác thực”. Những phương thức chống giả mạo này cũng có sai số, bị thích nghi theo thời gian và có thể gây bất tiện cho người dùng hợp lệ.

## 5. Đánh giá PAD bằng chỉ số riêng

Tỷ lệ đối sánh đúng người không cho biết riêng khả năng phát hiện tấn công trình diện. Trong ngữ cảnh đánh giá PAD, có thể gặp:

| Chỉ số | Ý nghĩa trong giao thức PAD |
| --- | --- |
| **APCER — Attack Presentation Classification Error Rate** | Tỷ lệ trình diện tấn công bị bộ PAD phân loại nhầm là không phải tấn công, theo loại PAI và điều kiện thử nghiệm |
| **BPCER — Bona Fide Presentation Classification Error Rate** | Tỷ lệ trình diện thật bị bộ PAD phân loại nhầm là tấn công |
| **FMR/FNMR** | Chỉ số đối sánh sinh trắc, không thay thế chỉ số PAD |

Ví dụ một bộ PAD có thể chặn tốt ảnh in nhưng yếu hơn đối với loại mặt nạ khác, hoặc tỷ lệ từ chối người thật tăng khi ánh sáng kém. Do đó chỉ có một nhãn “liveness 99,9%” **không đủ cơ sở** để suy ra mức bảo vệ toàn diện.

Khi xem báo cáo PAD, cần biết:

1. Những **loại PAI** nào đã được thử, với số lượng và cách chuẩn bị ra sao.
2. Bộ kiểm tra có dùng chính cảm biến và phiên bản phần mềm được triển khai không.
3. Mẫu thật có bao gồm các điều kiện người dùng thực tế không.
4. APCER/BPCER được tính ở ngưỡng nào và báo cáo theo từng nhóm thử nghiệm ra sao.
5. Có thử **injection/bypass** sau cảm biến hay báo cáo chỉ đánh giá trình diện vật lý.
6. Có đánh giá lại sau khi cập nhật model, firmware, camera hoặc thay nhà cung cấp không.

Các tiêu chuẩn thuộc họ **ISO/IEC 30107** cung cấp thuật ngữ và khuôn khổ về phát hiện tấn công trình diện. Cần đối chiếu phiên bản và phạm vi chứng nhận cụ thể; tên tiêu chuẩn đơn lẻ không phải lời bảo đảm chống mọi kiểu tấn công.

## 6. Thiết kế giới hạn số lần thử

Giới hạn thử (*attempt limiting/rate limiting*) cần áp dụng tại thành phần có **quyền quyết định xác thực**, không chỉ ở nút “Thử lại” trên giao diện. Nếu người dùng có thể mở một trình duyệt khác, đổi API hoặc xóa dữ liệu ứng dụng để đặt lại bộ đếm, chính sách đó không đủ hiệu lực.

### 6.1. Xác định “một lần thử” trước khi đếm

Không phải mọi lần đặt ngón tay hoặc hướng camera đều là một yêu cầu xác thực hoàn chỉnh. Hãy phân biệt:

| Sự kiện | Ý nghĩa | Gợi ý xử lý |
| --- | --- | --- |
| Chất lượng mẫu kém, chưa có đối sánh | Cảm biến không lấy đủ dữ liệu | Hướng dẫn thao tác; có thể áp dụng chống lạm dụng nếu xảy ra liên tục |
| Đối sánh không đạt | Đã so sánh và từ chối | Tính vào bộ đếm thất bại theo chính sách |
| PAD phát hiện dấu hiệu tấn công | Có nghi vấn trình diện giả | Từ chối, đánh dấu rủi ro; có thể áp dụng chính sách chặt hơn |
| Hết thời gian/challenge lỗi | Phiên chưa hoàn thành | Hủy challenge; tránh cho dùng lại và xem xét bất thường |
| Xác minh thành công | Bằng chứng hợp lệ theo chính sách | Đặt lại/giảm bộ đếm theo quy định và hoàn tất những yếu tố còn thiếu |

Nếu hệ thống **miễn toàn bộ mẫu chất lượng thấp khỏi bộ đếm**, kẻ tấn công có thể khai thác cơ chế phân loại để gửi rất nhiều mẫu. Ngược lại, tính mọi lần camera không lấy nét là “đối sánh thất bại” dễ khiến người hợp lệ bị khóa. Nên có chính sách riêng cho chất lượng mẫu nhưng vẫn chống hành vi gửi yêu cầu bất thường.

### 6.2. Bộ đếm nên gắn với phạm vi nào?

Tùy mô hình xác thực, có thể cần kết hợp:

- **Bộ đếm tại trình xác thực/thiết bị:** kiểm soát số lần dùng cảm biến hoặc PIN ngay nơi khóa được bảo vệ.
- **Bộ đếm tại tài khoản:** chống thử lặp vào cùng tài khoản từ nhiều thiết bị/kênh.
- **Giới hạn theo phiên hoặc challenge:** không tái sử dụng một challenge cũ cho nhiều lần thử.
- **Giám sát theo tín hiệu rủi ro:** lưu lượng phân tán, thiết bị mới, thay đổi bất thường hoặc dấu hiệu tự động hóa.

Một bộ đếm tại máy chủ không luôn nhìn thấy mọi lần so khớp sinh trắc **cục bộ** trong trình xác thực. Ngược lại, một bộ đếm cục bộ không thay thế việc theo dõi nhiều yêu cầu đăng nhập tới cùng tài khoản từ các trình xác thực khác nhau. Thiết kế phải xác định **nơi nào biết sự kiện nào và nơi nào có quyền chặn**.

### 6.3. Chọn chính sách chặn: trì hoãn, khóa tạm và chuyển phương thức

Các phản ứng có thể gồm:

1. Hướng dẫn sửa lỗi lấy mẫu sau lần lỗi đầu tiên.
2. Tăng thời gian chờ hoặc hạn chế tần suất nếu liên tục đối sánh thất bại.
3. Tạm ngừng sử dụng **phương thức sinh trắc đang lỗi** trên thiết bị đó.
4. Yêu cầu một phương thức thay thế đủ mức bảo đảm, chẳng hạn PIN của thiết bị hoặc khóa bảo mật đã đăng ký.
5. Gắn cờ sự kiện rủi ro và yêu cầu xác minh bổ sung khi dấu hiệu tấn công tăng.

**Không có một con số “đúng cho mọi hệ thống” về số lần thử.** Ngưỡng cần được chọn theo loại trình xác thực, mức bảo đảm, đặc điểm sai số, khả năng chặn ở phần cứng và chính sách áp dụng. Nếu một tiêu chuẩn hoặc hệ điều hành yêu cầu ngưỡng cụ thể, hãy dùng chính yêu cầu của phiên bản/thiết bị đó.

Ví dụ **chỉ để diễn tập chính sách**, không phải ngưỡng chuẩn:

| Sự kiện trong một phiên lab | Phản ứng minh họa |
| --- | --- |
| Một đến hai lần mẫu không đạt chất lượng | Hiển thị hướng dẫn và cho lấy mẫu lại |
| Nhiều lần đối sánh không đạt liên tiếp | Tăng thời gian chờ ngắn, tiếp tục giám sát |
| Vượt ngưỡng thử đã cấu hình | Ngừng thử sinh trắc tạm thời, đề nghị dùng trình xác thực thay thế đã đăng ký |
| Có chỉ báo PAD/injection nghiêm trọng | Chặn luồng nghi vấn, tăng giám sát và yêu cầu quy trình xác thực phù hợp |

Bảng minh họa **cấu trúc quyết định**, cố ý không đưa một con số khóa cứng. Việc mở lại sinh trắc hoặc xóa bộ đếm phải tuân theo bảo vệ của trình xác thực và chính sách xác thực; không để một request từ client tự đặt lại mọi thất bại.

### 6.4. Khóa tài khoản và nguy cơ từ chối dịch vụ

Khóa toàn bộ tài khoản ngay sau vài lần thất bại có thể cho kẻ tấn công khả năng gây **denial of service**: họ cố tình nhập sai để người dùng thật không đăng nhập được. Một hệ thống có thể giảm rủi ro bằng cách khóa **phương thức rủi ro** trước, yêu cầu yếu tố thay thế đủ mạnh và cho phép kênh khôi phục có kiểm soát.

Nhưng không nên cho phép thử vô hạn chỉ để tránh DoS. Cần cân bằng khóa theo tài khoản, thiết bị, phương thức, ngữ cảnh và tín hiệu lạm dụng; có cảnh báo, hỗ trợ và khả năng phục hồi hợp lệ.

## 7. Giới hạn thử không thay thế bảo vệ cảm biến và kết quả

Ví dụ một ứng dụng tự xây giao diện quét mặt, lưu bộ đếm thất bại trong bộ nhớ của chính ứng dụng. Nếu quyết định “thành công” do phần mềm không đáng tin cậy tự gửi về máy chủ, kẻ tấn công có thể cố chỉnh sửa kết quả hoặc gọi thẳng endpoint đăng nhập.

Một thiết kế mạnh hơn cần xác định **chuỗi tin cậy**:

```mermaid
flowchart LR
    A["Cảm biến / phần cứng"] --> B["Xử lý mẫu + PAD"]
    B --> C["Quyết định user verification có bảo vệ"]
    C --> D["Trình xác thực sử dụng khóa riêng"]
    D --> E["Chữ ký gắn challenge và dịch vụ"]
    E --> F["Bên xác thực kiểm tra chữ ký, chính sách và phiên"]
```

Đây là sơ đồ cho **một kiểu thiết kế trình xác thực mật mã có xác minh người dùng**, không phải mô tả bắt buộc của mọi sản phẩm sinh trắc học. Điểm quan trọng là máy chủ dựa vào bằng chứng từ **thành phần đáng tin theo mô hình triển khai**, không tự tin tưởng một cờ `face_ok=true` do client có thể sửa.

Với WebAuthn/passkey, máy chủ có thể yêu cầu và kiểm tra **user verification (UV)** qua kết quả giao thức. Việc thiết bị dùng PIN, sinh trắc hay cơ chế cục bộ nào còn tùy trình xác thực. Một cờ UV hợp lệ không tiết lộ trực tiếp khuôn mặt/vân tay nào đã được dùng và không chứng minh mức PAD cụ thể của cảm biến.

### Độc lập yếu tố nằm ở đâu?

- **Sinh trắc riêng lẻ** là một loại yếu tố *inherence*, không tự biến thành MFA.
- **Mật khẩu + sinh trắc được xác minh độc lập** có thể tạo hai loại yếu tố (kiến thức + inherence), nếu hệ thống thực sự kiểm tra cả hai.
- **Thiết bị giữ khóa riêng + xác minh người dùng cục bộ** có thể là trình xác thực mật mã đa yếu tố nếu các điều kiện bảo vệ và xác minh được đáp ứng.
- **Vân tay chỉ mở trình quản lý mật khẩu** không tự chứng minh máy chủ đã xác minh hai yếu tố; có thể máy chủ vẫn chỉ nhận mật khẩu.

Để đánh giá mức bảo đảm, cần hỏi: **bằng chứng nào đến được bên xác thực, cơ chế nào bảo vệ nó và một sự cố đơn lẻ có thể làm mất những yếu tố nào?**

## 8. Phương án thay thế khi không thể dùng sinh trắc

Không nên ép người dùng **phải** dùng vân tay hoặc khuôn mặt để được truy cập một dịch vụ, nhất là khi có những trường hợp phương thức ấy không khả dụng hoặc không phù hợp.

Các nguyên nhân thực tế gồm:

- Tay ướt, bẩn, bị thương, mòn vân tay hoặc cảm biến không nhận.
- Khẩu trang, kính, ánh sáng kém, thay đổi ngoại hình hoặc camera hỏng.
- Người dùng không thể thực hiện động tác được hệ thống yêu cầu.
- Thiết bị mất, hết pin hoặc bị thay thế.
- Người dùng có lo ngại quyền riêng tư hoặc chính sách không cho thu mẫu sinh trắc.
- Một trình xác thực chưa hỗ trợ phương thức sinh trắc trong môi trường truy cập hiện tại.

**Phương án thay thế (*fallback*)** là cách xác thực hợp lệ khác được hệ thống chấp nhận khi sinh trắc không dùng được. **Khôi phục (*recovery*)** là quy trình thiết lập lại quyền truy cập khi không còn dùng được những trình xác thực đã đăng ký. Hai việc liên quan nhưng khác mức rủi ro.

### 8.1. Những lựa chọn dự phòng phổ biến

| Phương án | Ưu điểm | Điều kiện/rủi ro cần kiểm soát |
| --- | --- | --- |
| **PIN cục bộ của thiết bị** | Dễ dùng khi vân tay/khuôn mặt thất bại | Chỉ đủ mạnh khi gắn với trình xác thực/khóa được bảo vệ và có giới hạn thử; PIN đơn lẻ gửi tới dịch vụ không tự thay possession factor |
| **Khóa bảo mật dự phòng đã đăng ký** | Có thể cung cấp xác thực mật mã chống phishing | Cần chuẩn bị trước, bảo quản an toàn và chính sách thu hồi khi mất |
| **Passkey trên thiết bị khác đã đăng ký** | Tiếp tục đăng nhập khi thiết bị chính không khả dụng | Cần xác định quyền kiểm soát thiết bị, UV và rủi ro đồng bộ/khôi phục |
| **Ứng dụng TOTP đã đăng ký** | Phổ biến, không phụ thuộc cảm biến sinh trắc | Mã có thể bị phishing; cần giữ secret và thiết bị an toàn |
| **Mã khôi phục dùng một lần** | Hữu ích khi mất các phương thức thường dùng | Là đường dự phòng nhạy cảm; phải phát hành, lưu trữ, giới hạn và thu hồi cẩn thận |
| **Hỗ trợ khôi phục có kiểm chứng** | Giúp xử lý mất mọi thiết bị | Nguy cơ social engineering; cần quy trình chứng minh quyền sở hữu tài khoản, phê duyệt/audit phù hợp |

Không nên coi mọi fallback là **tương đương** về mức bảo đảm. Khi hệ thống bắt buộc xác thực chống phishing, fallback chỉ bằng câu hỏi bí mật hoặc email link có thể mở một đường đi vòng yếu hơn rất nhiều.

### 8.2. Fallback không được trở thành lối đi dễ hơn cho kẻ tấn công

Giả sử một hệ thống yêu cầu khuôn mặt trên thiết bị quản lý nhưng cho phép chọn “Không nhận diện được” rồi đăng nhập bằng ngày sinh và tên mẹ. Kẻ tấn công không cần qua cảm biến; họ chỉ dùng thông tin dễ tìm để bỏ qua phương thức mạnh.

Cơ chế thay thế nên được đánh giá theo các tiêu chí:

1. **Có quyền kiểm soát yếu tố thực sự?** Không chỉ biết dữ liệu cá nhân công khai.
2. **Được đăng ký an toàn từ trước hay đang được thêm mới?**
3. **Có giới hạn thử và chống phishing tương xứng với mức rủi ro không?**
4. **Một kẻ tấn công chiếm yếu tố chính có tự kích hoạt fallback không?**
5. **Quy trình đổi yếu tố và khôi phục có cảnh báo, thời gian chờ, kiểm tra độc lập và audit khi cần không?**

Một hệ thống có thể áp dụng **chính sách step-up** khác nhau tùy loại tác vụ. Ví dụ phương thức dự phòng rủi ro cao hơn chỉ được dùng để truy cập chức năng hạn chế hoặc thực hiện khôi phục có giám sát, thay vì cấp ngay toàn bộ quyền quản trị.

## 9. Đăng ký và thay đổi sinh trắc là điểm rủi ro cao

Nếu một hệ thống đối sánh rất chính xác nhưng cho phép người không đúng chủ tài khoản thêm mẫu vân tay hoặc khuôn mặt mới, độ chính xác ấy không còn giúp bảo vệ tài khoản.

### Đăng ký ban đầu

Cần xác minh rằng người đăng ký mẫu có quyền liên kết mẫu hoặc trình xác thực với tài khoản tương ứng. Cơ chế xác minh danh tính lúc mở tài khoản (*identity proofing*) khác với việc kiểm tra lại sinh trắc sau này. Với dữ liệu sinh trắc dùng cho đăng nhập, quy trình đăng ký nên được thiết kế để không chấp nhận mẫu được gửi qua một kênh không đáng tin mà thiếu kiểm tra cần thiết.

### Thêm hoặc thay trình xác thực

Khi đăng ký khuôn mặt mới, thêm vân tay, đổi thiết bị hoặc thêm passkey:

- Yêu cầu xác thực lại bằng phương thức có mức bảo đảm phù hợp.
- Kiểm tra phiên hiện tại, thiết bị và dấu hiệu rủi ro.
- Gửi thông báo thay đổi đến kênh đã đăng ký và có quy trình phản hồi nếu không phải chủ tài khoản.
- Giới hạn quyền thêm/xóa yếu tố, ghi audit và hỗ trợ thu hồi.
- Không cho phép người chỉ biết dữ liệu hồ sơ cơ bản tự ghi đè yếu tố hiện có.

Một số điện thoại mới hoặc địa chỉ email dự phòng **không tự động** là bằng chứng đủ tin cậy để cấp lại một trình xác thực mạnh.

## 10. Quyền riêng tư và an toàn dữ liệu sinh trắc

Mật khẩu lộ có thể đổi; đặc điểm sinh trắc không dễ thay thế theo cách tương tự. Vì vậy cần giới hạn thu thập, lưu trữ và chia sẻ mẫu.

### Một số nguyên tắc

1. **Thu thập tối thiểu:** chỉ yêu cầu phương thức và dữ liệu cần cho mục đích xác thực đã công bố.
2. **Ưu tiên xử lý cục bộ khi phù hợp:** giữ mẫu/tham chiếu trên thiết bị hoặc trình xác thực có bảo vệ, tránh chuyển dữ liệu thô về máy chủ nếu không cần thiết.
3. **Bảo vệ mẫu tham chiếu:** mã hóa, kiểm soát quyền truy cập, ngăn thay thế và giới hạn xuất dữ liệu; “biometric template” không đồng nghĩa dữ liệu vô hại.
4. **Tách mục đích:** không tự dùng dữ liệu đã thu để xác thực cho mục đích giám sát hoặc phân tích khác.
5. **Minh bạch vòng đời:** thông báo cách đăng ký, lưu, thay, thu hồi và xóa theo chính sách/quy định áp dụng.
6. **Không lưu dư thừa ảnh/giọng nói thô, file debug hoặc log chứa thông tin nhạy cảm** chỉ để tiện điều tra.
7. **Có lựa chọn phù hợp cho người không muốn hoặc không thể dùng sinh trắc**, khi chính sách dịch vụ cho phép.

Trong mô hình WebAuthn/passkey điển hình, vân tay hoặc khuôn mặt được xác minh **cục bộ**, bên xác thực từ xa nhận bằng chứng mật mã và dữ liệu giao thức cần thiết, không cần nhận ảnh vân tay/khuôn mặt. Nhưng cách lưu mẫu và chính sách riêng tư **phụ thuộc trình xác thực cụ thể**, không thể áp dụng kết luận này cho mọi dịch vụ “đăng nhập bằng nhận diện khuôn mặt”, nhất là dịch vụ tự thu selfie trên máy chủ.

## 11. Khả năng tiếp cận và sai số không đồng đều

Chính sách giới hạn thử có thể tạo ra gánh nặng không cân xứng nếu một nhóm người dùng có nhiều lần lấy mẫu thất bại hơn:

- Người có hạn chế vận động khó giữ tay hoặc khuôn mặt ở tư thế yêu cầu.
- Người có biến đổi khuôn mặt, tay bị thương hoặc bệnh lý ảnh hưởng chất lượng mẫu.
- Người dùng thiết bị cũ, camera kém hoặc điều kiện ánh sáng không ổn định.
- Người phải làm việc với găng tay, khẩu trang, trang phục bảo hộ.
- Những nhóm nhân khẩu học khác nhau có thể có mức sai số khác nhau tùy dữ liệu và thuật toán đã thử nghiệm.

Khi đặt ngưỡng chặt, **FRR/BPCER có thể tăng**, dẫn tới nhiều người hợp lệ bị từ chối hoặc buộc dùng helpdesk. Vì vậy hiệu quả chống tấn công cần được đo cùng khả năng tiếp cận và tỷ lệ dùng fallback.

Thiết kế tốt bao gồm:

- Hướng dẫn thu mẫu rõ ràng, không đổ lỗi cho người dùng.
- Phương thức thay thế đã được chuẩn bị từ đầu.
- Không buộc người dùng công khai tình trạng sức khỏe để xin bypass không an toàn.
- Có thể đo tỷ lệ lỗi theo thiết bị, điều kiện và nhóm người dùng theo cách tôn trọng quyền riêng tư.
- Kiểm tra định kỳ khi thay cảm biến, thuật toán, firmware hoặc chính sách.

**Khả năng tiếp cận không đối lập với bảo mật:** fallback có thể được thiết kế là một trình xác thực mạnh khác, thay vì một “cửa hậu” yếu.

## 12. Ma trận mối đe dọa và biện pháp phòng vệ

| Tình huống | Ranh giới bị tấn công | Kiểm soát chính | Giới hạn còn lại |
| --- | --- | --- | --- |
| Liên tục đưa mẫu khác nhau vào đầu đọc | Số lần thử đối sánh | Bộ đếm được bảo vệ, trì hoãn, khóa tạm và giám sát | Không chống được việc sửa thẳng kết quả xác minh |
| Giơ ảnh/video trước camera | Đầu vào vật lý | PAD/kiểm tra độ sống phù hợp | Không bảo đảm chống mọi PAI, nhất là mẫu chưa từng thử |
| Dùng vân tay nhân tạo | Cảm biến vân tay | PAD theo công nghệ cảm biến, bảo vệ phần cứng | Phụ thuộc vật liệu và thiết bị cụ thể |
| Phát lại giọng nói tổng hợp | Cảm biến/nguồn âm thanh | Chống phát lại, kiểm tra nguồn tín hiệu, thử thách phù hợp | Deepfake và tấn công thích nghi vẫn tồn tại |
| Thay luồng camera bằng dữ liệu giả | Đường dữ liệu sau cảm biến | Bảo đảm tính toàn vẹn thiết bị/tín hiệu và kết quả | PAD chỉ kiểm tra ảnh có thể bị vượt qua |
| Đánh cắp phiên sau khi xác thực | Session/token | Quản lý phiên, giới hạn thời gian, thu hồi/phát hiện | Đối sánh sinh trắc lúc đăng nhập không ngăn mọi sự cố phiên |
| Đăng ký yếu tố mới trái phép | Enrollment và lifecycle | Xác thực lại, phê duyệt/cảnh báo, audit | Khôi phục tài khoản yếu vẫn có thể bị lợi dụng |
| Kẻ tấn công cố khóa tài khoản người khác | Chính sách retry | Khóa phương thức phù hợp, step-up an toàn, chống DoS | Cần cân bằng usability và lạm dụng |
| Mất cảm biến hoặc người dùng không thể dùng sinh trắc | Availability | Fallback mạnh đã đăng ký, recovery có kiểm soát | Fallback yếu có thể làm giảm bảo đảm toàn hệ thống |

Sự kết hợp này quan trọng hơn một bộ lọc PAD đơn lẻ. Một sản phẩm có thể chống ảnh in tốt nhưng vẫn có quy trình đăng ký mẫu mới hoặc khôi phục tài khoản yếu.

## 13. Ví dụ chính sách vận hành tổng quát

Giả sử một tổ chức muốn dùng trình xác thực mật mã có xác minh người dùng cục bộ để bảo vệ tài khoản truy cập hệ thống nhạy cảm. Thay vì lập trình cụ thể, tổ chức định nghĩa **hợp đồng chính sách**:

| Thành phần | Quy tắc đề xuất |
| --- | --- |
| Xác minh thường lệ | Trình xác thực đã đăng ký, kiểm tra phản hồi mật mã và user verification theo chính sách |
| Sinh trắc lỗi do chất lượng | Hướng dẫn thử lại, theo dõi thất bại chất lượng và giới hạn lạm dụng |
| Đối sánh sinh trắc thất bại | Trình xác thực áp dụng giới hạn thử được bảo vệ; không tin bộ đếm của giao diện |
| Nghi ngờ PAD/injection | Từ chối challenge, tăng kiểm tra rủi ro, không tiết lộ ngưỡng phát hiện |
| Đạt ngưỡng thử | Ngừng sinh trắc theo chính sách trình xác thực; cho phương thức thay thế đủ bảo đảm |
| Fallback tại thiết bị | PIN/passcode cục bộ có cơ chế chống đoán và bảo vệ khóa, nếu được chính sách cho phép |
| Mất cả thiết bị | Quy trình recovery riêng, có bước chứng minh quyền sở hữu và audit |
| Quản trị đặc quyền | Không cho fallback yếu cấp quyền tương đương trình xác thực chống phishing nếu chưa có kiểm soát bù |
| Phiên đăng nhập | Giới hạn thời gian, bảo vệ token, xác thực lại khi thực hiện thao tác nhạy cảm |
| Đánh giá định kỳ | Đo sai số, PAD, tỷ lệ fallback, trợ giúp người dùng và sự cố mới |

Đây là **mẫu yêu cầu thiết kế**, không phải một tiêu chuẩn bắt buộc hoặc một giải pháp đã được đánh giá. Chính sách cụ thể cần căn cứ mức bảo đảm mục tiêu, mô hình đe dọa và các phiên bản tiêu chuẩn/thiết bị thực tế.

### Quy trình ra quyết định khi thử thất bại

```mermaid
flowchart TD
    A["Yêu cầu xác thực"] --> B{"Cảm biến cho mẫu có thể sử dụng?"}
    B -->|Không| C["Hướng dẫn lấy lại mẫu, giới hạn lạm dụng"]
    C --> D{"Vẫn không thể dùng?"}
    D -->|Có| F["Đề nghị yếu tố thay thế đã đăng ký"]
    D -->|Không| E["Tiếp tục theo giới hạn thử"]
    B -->|Có| G{"PAD và đối sánh đạt?"}
    G -->|Có| H["Kiểm tra toàn bộ điều kiện xác thực"]
    G -->|Không| I{"Đã chạm giới hạn hoặc dấu hiệu tấn công?"}
    I -->|Không| E
    I -->|Có| F
    E --> B
    F --> J{"Phương thức thay thế đạt mức bảo đảm yêu cầu?"}
    J -->|Có| H
    J -->|Không| K["Quy trình recovery có kiểm soát / từ chối"]
```

Vòng lặp trong sơ đồ chỉ biểu thị **thử lại trong giới hạn cho phép**, không phải cho phép thử vô hạn. Hệ thống thật phải áp dụng timeout, giới hạn kết nối và kiểm tra phía có quyền quyết định.

## 14. Kiểm thử trước khi đưa vào sử dụng

Cần kiểm tra **cả bảo mật lẫn khả dụng**, trên các điều kiện mà hệ thống thực sự sẽ gặp:

### Kiểm thử chức năng và giới hạn thử

- Mẫu hợp lệ được chấp nhận khi đáp ứng chính sách; mẫu không hợp lệ bị từ chối.
- Các lần không đạt chất lượng được phân loại và xử lý rõ ràng.
- Bộ đếm không bị xóa chỉ bằng đóng/mở ứng dụng, đổi giao diện hay tạo lại request.
- Khi đạt ngưỡng, hệ thống áp dụng đúng hình thức trì hoãn/khóa/chuyển phương thức.
- Không để quá nhiều phiên hoặc thiết bị song song làm vô hiệu giới hạn dự kiến.
- Các lỗi hệ thống (mất mạng, máy chủ timeout) không vô cớ bị xem như xác thực gian lận, nhưng cũng không cho phép dùng lại challenge cũ.

### Kiểm thử PAD và đường tín hiệu

- Thử các nhóm PAI đại diện theo chương trình kiểm thử được phép.
- Đánh giá sai số trên người thật trong các điều kiện ánh sáng, tư thế và thiết bị khác nhau.
- Thử tình huống tín hiệu bị giả mạo **theo kế hoạch kiểm thử an toàn**, không chỉ dựa vào ảnh trình diện.
- Ghi rõ mẫu tấn công nào đã kiểm thử và loại nào còn ngoài phạm vi.
- Kiểm tra hành vi sau cập nhật firmware, thuật toán và trình xác thực.

### Kiểm thử fallback/recovery

- Người dùng không thể dùng vân tay vẫn xác thực được bằng phương thức thay thế đã đăng ký.
- Kẻ tấn công không thể chỉ nhấn “Không dùng sinh trắc” để bỏ qua mức bảo đảm bắt buộc.
- Mã khôi phục được dùng một lần theo thiết kế và có thể thu hồi/cấp lại an toàn.
- Thay đổi thiết bị hoặc mẫu đăng ký yêu cầu xác thực lại và có log/cảnh báo phù hợp.
- Helpdesk không thể gỡ yếu tố chỉ bằng dữ liệu hồ sơ dễ tìm.
- Phương án thay thế sử dụng được với người có hạn chế thiết bị hoặc khả năng tiếp cận.

### Chỉ số nên theo dõi

| Nhóm | Ví dụ chỉ số | Cách diễn giải |
| --- | --- | --- |
| **Độ chính xác** | FMR, FNMR, tỷ lệ mẫu không đạt chất lượng | Luôn xem điều kiện đo và ngưỡng |
| **Chống giả mạo** | APCER/BPCER theo loại PAI đã thử | Không coi một con số tổng hợp là bảo đảm tuyệt đối |
| **Trải nghiệm** | Số retry, thời gian xác thực, tỷ lệ chọn fallback | Tìm nhóm bị ảnh hưởng hoặc thiết bị thường lỗi |
| **Bảo mật** | Số lần bị chặn, bất thường về tốc độ thử, yêu cầu thêm/yếu tố mới | Phân biệt tấn công với lỗi cảm biến hàng loạt |
| **Recovery** | Tỷ lệ yêu cầu recovery, thời gian xử lý, sự kiện gian lận | Đánh giá đường dự phòng có đang thành điểm yếu không |

Không cần thu thập hay lưu mẫu sinh trắc thô để thống kê mọi chỉ số. Có thể dùng số liệu tổng hợp đã được bảo vệ và chính sách retention phù hợp.

## 15. Ba tình huống điển hình

### Tình huống A: điện thoại nhận diện khuôn mặt thất bại nhiều lần

Một người dùng đeo khẩu trang và camera không nhận diện được. Thiết bị chuyển sang yêu cầu PIN/passcode cục bộ; khóa xác thực được bảo vệ trong phần cứng và chỉ được phép sử dụng khi đáp ứng chính sách thiết bị.

**Đánh giá:** phương án thay thế có thể hợp lý nếu PIN cũng bị giới hạn thử và gắn với trình xác thực đang giữ khóa, thay vì đơn thuần gửi một PIN ngắn không có cơ chế phòng vệ lên máy chủ. Không thể suy từ việc “đã nhập PIN thay Face ID” rằng toàn bộ quá trình mất ngay yếu tố sở hữu.

### Tình huống B: dịch vụ onboarding từ xa yêu cầu selfie

Người đăng ký tải lên video khuôn mặt để chứng minh danh tính lần đầu. Dịch vụ có PAD nhận diện một số dấu hiệu giả mạo nhưng không bảo đảm thiết bị gửi video là đáng tin.

**Đánh giá:** đây trước hết là bài toán **xác minh danh tính và bảo vệ kênh thu nhận**. PAD chỉ là một phần; cần xét nguồn video, dữ liệu tham chiếu, khả năng giả mạo tài liệu, quy trình xét duyệt và quyền riêng tư. Không thể gọi kết quả selfie là MFA chỉ vì người dùng cũng điền tên và số điện thoại.

### Tình huống C: nhân viên làm việc với găng tay phải mở khóa thiết bị

Đầu đọc vân tay thường lỗi vì yêu cầu an toàn lao động. Tổ chức buộc người dùng tháo găng tay nhiều lần; sau đó họ tìm cách dùng chung một tài khoản đã mở sẵn.

**Đánh giá:** chính sách sinh trắc thiếu phương án thay thế có thể gây **hành vi đi vòng nguy hiểm hơn**. Tổ chức nên cung cấp trình xác thực thay thế mạnh, phù hợp môi trường làm việc, cùng session timeout và quyền truy cập cần thiết. Không hạ bảo mật bằng cách chia sẻ PIN hoặc để mọi người dùng một phiên quản trị chung.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ xem độ chính xác khớp khuôn mặt | Bỏ qua giả mạo và injection | Đánh giá PAD, bảo vệ đường tín hiệu và lifecycle |
| Nhầm FMR với xác suất bị chiếm tài khoản | Đánh giá sai mối đe dọa | Đọc điều kiện đo, retry, PAD và giao thức tổng thể |
| Cho thử vô hạn để giảm phiền | Tăng khả năng dò, lạm dụng và khai thác | Giới hạn tại thành phần có quyền quyết định |
| Khóa toàn tài khoản quá dễ | Tạo cơ hội DoS với người hợp lệ | Khóa theo phạm vi phù hợp, có fallback an toàn |
| Đếm mọi lỗi lấy nét là một lần sai danh tính | Tăng FRR trong vận hành | Phân loại lỗi chất lượng và chống lạm dụng riêng |
| Tin có “liveness” là chống mọi deepfake | Bỏ sót PAI mới và injection | Đánh giá phạm vi PAD và nguồn tín hiệu |
| Để client gửi `biometric_ok` không được bảo vệ | Có thể bị giả mạo quyết định | Dùng kết quả trình xác thực đáng tin và giao thức thích hợp |
| Fallback bằng câu hỏi bí mật | Có thể đi vòng yếu tố mạnh | Chọn trình xác thực dự phòng đủ bảo đảm |
| Đổi thiết bị mà không xác thực lại | Cho phép chiếm enrollment/recovery | Bảo vệ thay đổi yếu tố và gửi cảnh báo |
| Bắt buộc sinh trắc không có thay thế | Khóa nhầm, loại trừ người dùng | Thiết kế phương thức tiếp cận khác an toàn |
| Lưu ảnh hoặc dữ liệu thô để debug | Tăng rủi ro rò rỉ dữ liệu nhạy cảm | Thu thập tối thiểu, giới hạn retention và quyền |
| Coi hoàn thành MFA là bảo vệ mọi phiên | Vẫn có thể bị chiếm session | Bảo vệ token, session và thao tác nhạy cảm |

## 17. Bài tập tình huống

**Câu 1.** Một bộ nhận diện mặt có FMR rất thấp. Có thể bỏ giới hạn thử và PAD không?

**Đáp án gợi ý:** Không. FMR là chỉ số so sánh trong điều kiện đo xác định; nó không chứng minh chống giả mạo, injection hay lạm dụng thử lặp. Cần đánh giá và kiểm soát riêng từng lớp.

**Câu 2.** Sau ba lần camera không lấy được mẫu do ánh sáng yếu, hệ thống khóa toàn bộ tài khoản một ngày. Vấn đề nằm ở đâu?

**Đáp án gợi ý:** Hệ thống có thể đang coi lỗi chất lượng là lỗi đối sánh hoặc tấn công mà không phân loại. Cần chống lạm dụng nhưng vẫn hỗ trợ lấy mẫu lại, chuyển phương thức và tránh khóa toàn tài khoản không cần thiết.

**Câu 3.** Một ứng dụng gọi API với `face_ok=true` sau khi tự kiểm tra khuôn mặt. Máy chủ tin giá trị đó và cấp quyền. Đã bảo vệ kết quả xác minh chưa?

**Đáp án gợi ý:** Chưa đủ nếu phía client có thể bị chỉnh sửa hoặc giả mạo request. Cần một chuỗi tin cậy và bằng chứng xác thực mà máy chủ có thể kiểm tra theo giao thức, không chỉ một cờ từ ứng dụng.

**Câu 4.** Một camera chống được ảnh in nhưng không thử với tín hiệu video bị thay sau cảm biến. Có thể tuyên bố chống mọi hình thức giả mạo không?

**Đáp án gợi ý:** Không. PAD trình diện và injection là các lớp khác nhau; phạm vi chứng minh chỉ gồm những kiểu PAI và điều kiện đã thử.

**Câu 5.** Người dùng không thể quét vân tay, nhưng có một khóa FIDO2 dự phòng đã đăng ký. Cho dùng khóa có nhất thiết làm giảm bảo đảm không?

**Đáp án gợi ý:** Không. Một trình xác thực thay thế đã đăng ký, có bảo đảm phù hợp hoặc cao hơn, có thể duy trì mức bảo vệ mà vẫn hỗ trợ khả năng tiếp cận.

**Câu 6.** Một tài khoản quản trị dùng passkey nhưng có thể gỡ hết các phương thức MFA bằng cách trả lời ngày sinh. Bảo vệ tổng thể có mạnh không?

**Đáp án gợi ý:** Đường recovery quá yếu có thể bỏ qua xác thực chính. Cần yêu cầu bằng chứng mạnh hơn, kiểm soát hỗ trợ, cảnh báo và audit.

**Câu 7.** Một thiết bị dùng PIN cục bộ thay vân tay để cho phép khóa mật mã ký challenge. PIN này có phải lúc nào cũng chỉ là đăng nhập một yếu tố?

**Đáp án gợi ý:** Không thể kết luận vậy. Nếu trình xác thực giữ khóa riêng và yêu cầu PIN có giới hạn thử để cho phép sử dụng khóa, luồng có thể kết hợp yếu tố sở hữu với kiến thức. Phải xét cơ chế và chính sách kiểm tra user verification.

**Câu 8.** Hệ thống PAD từ chối nhiều người thật có màu da, độ tuổi hoặc điều kiện thiết bị khác nhau. Chỉ nên tăng ngưỡng cho tất cả người dùng?

**Đáp án gợi ý:** Không nên đổi ngưỡng tùy tiện vì có thể tăng chấp nhận giả mạo. Cần kiểm tra BPCER/FNMR theo điều kiện phù hợp, dữ liệu thử nghiệm, phần cứng, thiết kế tiếp cận và fallback.

**Câu 9.** Hai điện thoại độc lập cho phép một người thử vào cùng tài khoản nhưng bộ đếm mỗi thiết bị đều thấp. Vì sao vẫn cần chính sách phía tài khoản?

**Đáp án gợi ý:** Giới hạn cục bộ có thể không phát hiện tấn công phân tán. Bên xác thực cần theo dõi các yêu cầu đến tài khoản, thiết bị và phiên theo dữ liệu nó nhìn thấy, đồng thời không gây khóa tài khoản dễ bị lạm dụng.

**Câu 10.** Một công ty lưu tất cả video selfie thô trong log để điều tra các lần PAD thất bại. Đâu là rủi ro?

**Đáp án gợi ý:** Thu thập dư thừa dữ liệu sinh trắc nhạy cảm và tạo điểm rò rỉ mới. Cần mục đích, quyền, thời hạn lưu, kiểm soát truy cập và dữ liệu tổng hợp tối thiểu; không mặc định log thô là phương án đúng.

## 18. Checklist đánh giá một hệ thống sinh trắc học

| Nhóm kiểm tra | Câu hỏi phải trả lời |
| --- | --- |
| **Mục đích** | Là xác minh 1:1, nhận dạng 1:N hay identity proofing? |
| **Bảo đảm yếu tố** | Sinh trắc có là yếu tố độc lập được xác minh, hay chỉ mở khóa một ứng dụng cục bộ? |
| **Độ chính xác** | FMR/FNMR/FAR/FRR được định nghĩa và đo thế nào? |
| **Chất lượng mẫu** | Có xử lý khác nhau giữa lỗi lấy mẫu và không khớp không? |
| **PAD** | Loại PAI đã thử, APCER/BPCER và giới hạn công bố ra sao? |
| **Bảo vệ tín hiệu** | Có chống replay, injection và thay thế kết quả sau cảm biến không? |
| **Giới hạn thử** | Ai sở hữu bộ đếm? Có bị reset bằng thao tác client không? |
| **Khóa và DoS** | Có thể bị người ngoài cố tình khóa tài khoản không? |
| **Fallback** | Có phương thức thay thế đã đăng ký và đủ mức bảo đảm không? |
| **Recovery** | Ai được thay yếu tố, phải chứng minh gì, có cảnh báo/audit không? |
| **Khả năng tiếp cận** | Người không dùng được sinh trắc có đường truy cập an toàn không? |
| **Riêng tư** | Mẫu tham chiếu và dữ liệu thô được giữ ở đâu, bao lâu, ai có quyền? |
| **Bảo vệ phiên** | Có kiểm soát token, đăng xuất/thu hồi và xác thực lại không? |
| **Vận hành** | Có thử nghiệm sau cập nhật, số liệu lỗi và quy trình xử lý sự cố không? |

## 19. Tổng kết

1. **Sinh trắc học là phép đối sánh có xác suất sai**, không phải mật khẩu bí mật có thể thay đổi dễ dàng. Cần hiểu FMR/FNMR và cả tỷ lệ lỗi trong vận hành.
2. **Giới hạn thử bảo vệ trước lạm dụng lặp lại**, nhưng phải được cưỡng chế tại thành phần đáng tin; không nên khóa nhầm toàn bộ tài khoản vì vài lần lấy mẫu kém chất lượng.
3. **PAD chống một số kiểu tấn công trình diện**; phải đánh giá riêng tấn công thay luồng tín hiệu, giả mạo kết quả và điểm yếu của thiết bị.
4. **“Liveness” hoặc một chỉ số rất đẹp không đồng nghĩa chống mọi deepfake, mặt nạ hay injection.** Luôn đọc điều kiện thử và những gì còn ngoài phạm vi.
5. **Fallback phải đủ mạnh và tiếp cận được.** PIN cục bộ có bảo vệ, khóa bảo mật dự phòng hoặc phương thức đã đăng ký có thể an toàn hơn một cửa hậu bằng câu hỏi bí mật.
6. **Enrollment và recovery thường quyết định mức bảo đảm thực tế.** Cách thêm, xóa hoặc thay yếu tố phải được bảo vệ không kém bước đăng nhập.
7. **Tính độc lập của yếu tố và chuỗi tin cậy quan trọng hơn số thao tác.** Sinh trắc cục bộ có thể là một phần của trình xác thực đa yếu tố mà không gửi mẫu cho máy chủ.
8. **Bảo mật và khả năng tiếp cận phải cùng được kiểm thử.** Một hệ thống liên tục từ chối người hợp lệ hoặc thu thập dữ liệu quá mức chưa phải là giải pháp xác thực tốt.

### Tài liệu tham khảo để học sâu

- [NIST Digital Identity Guidelines — SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): xác thực, giới hạn thử, trình xác thực nhiều yếu tố và yêu cầu về sinh trắc học theo phiên bản tiêu chuẩn.
- [ISO/IEC 30107 — Biometric presentation attack detection](https://www.iso.org/standard/67381.html): họ tiêu chuẩn về tấn công trình diện và đánh giá phát hiện tấn công; cần tra phiên bản chính xác trước khi dùng làm tiêu chí chứng nhận.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey và cách sử dụng trình xác thực mật mã.
- [W3C Web Authentication](https://www.w3.org/TR/webauthn-3/): challenge, ràng buộc origin/RP ID và user verification.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): cách triển khai MFA, lựa chọn phương thức và quản lý recovery.

Các thông số ngưỡng, cách đếm lần thử và yêu cầu chứng nhận phải được đối chiếu với **thiết bị, phiên bản chuẩn, chính sách tổ chức và mô hình rủi ro cụ thể**; bài học không khẳng định một cấu hình mẫu sẽ bảo đảm an toàn cho mọi hệ thống.
