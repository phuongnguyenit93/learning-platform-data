# Xác định đối tượng, phạm vi, thời gian và đơn vị quan sát

Trong **Data Analytics**, câu hỏi “Tỷ lệ chuyển đổi có tăng không?” chưa đủ rõ để bắt đầu phân tích. Tỷ lệ của **ai**, đối với **hành động nào**, trong **khoảng thời gian nào**, và mỗi quan sát đại diện cho **một người, một phiên truy cập hay một giao dịch**? Hai nhà phân tích có thể dùng cùng một nguồn dữ liệu, tính ra hai kết quả khác nhau và cả hai đều đúng theo định nghĩa riêng của mình.

Để chuyển câu hỏi kinh doanh thành kế hoạch phân tích có thể thực hiện bằng Python hoặc R, cần chốt bốn thành phần ngay từ đầu:

1. **Đối tượng:** Tập người, giao dịch, sản phẩm hoặc thực thể mà kết luận muốn áp dụng.
2. **Phạm vi:** Ranh giới sản phẩm, thị trường, kênh, điều kiện đưa vào và loại ra.
3. **Thời gian:** Thời điểm bắt đầu, thời điểm kết thúc, thời gian theo dõi kết quả và độ trễ dữ liệu.
4. **Đơn vị quan sát:** Một bản ghi hoặc một phép đo đại diện cho điều gì; đơn vị phân tích và đơn vị tính chỉ số là gì.

Đây là nền móng cho khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Nếu xác định sai ngay từ bước này, một mô hình tinh vi cũng không cứu được kết luận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **tổng thể mục tiêu**, **tập đủ điều kiện**, **mẫu dữ liệu hiện có** và **nhóm được quan sát**.
- Viết rõ điều kiện bao gồm/loại trừ, bối cảnh nghiệp vụ và giới hạn suy rộng của kết quả.
- Phân biệt **thời điểm phát sinh**, **kỳ tuyển chọn**, **cửa sổ theo dõi** và **mốc chốt dữ liệu**.
- Chọn đúng đơn vị quan sát cho tỷ lệ, giá trị trung bình, thử nghiệm và dự báo; phòng tránh đếm trùng và sai mẫu số.
- Soạn một bản đặc tả phân tích ngắn có thể giao cho đồng nghiệp triển khai, kiểm tra và tái lập.

## 1. Khởi đầu từ quyết định, không phải bảng dữ liệu

Giả sử bộ phận sản phẩm hỏi:

> “Người dùng mới có đặt chỗ trong tuần đầu sau khi đăng ký không?”

Câu hỏi này còn nhiều điểm mở:

- **Người dùng mới** nghĩa là người vừa tạo tài khoản, người có phiên đầu tiên hay người lần đầu sử dụng dịch vụ?
- **Đặt chỗ** là bấm nút đặt, tạo yêu cầu, được xác nhận hay hoàn tất thanh toán?
- **Trong tuần đầu** là bảy ngày lịch, bảy lần 24 giờ kể từ lúc đăng ký hay một tuần thứ Hai–Chủ nhật?
- Mỗi người được tính **một lần** hay mỗi đơn đặt chỗ là một lần?
- Câu trả lời dùng để **mô tả hiện trạng**, **so sánh các nhóm**, **đánh giá tính năng** hay **dự báo**?

Một cách viết có thể kiểm tra được là:

> “Trong nhóm tài khoản khách hàng lần đầu đăng ký hợp lệ tại TP. Hồ Chí Minh từ 00:00 ngày 01/09/2026 đến trước 00:00 ngày 15/09/2026 (giờ Việt Nam), bao nhiêu phần trăm tài khoản có ít nhất một đơn đặt chỗ được xác nhận trong 7 × 24 giờ sau thời điểm đăng ký?”

Đây là một **câu hỏi mô tả theo nhóm đăng ký (cohort)**. Nó quy định tập xét, kết quả, khoảng theo dõi và cấp độ đo lường. Nó **chưa** hỏi một thay đổi sản phẩm có *gây ra* khác biệt hay không; kết luận nhân quả đòi hỏi thiết kế bổ sung.

Mỗi định nghĩa phải phục vụ một quyết định thật. Chẳng hạn, nếu nhóm sản phẩm muốn cải thiện bước hoàn tất đặt chỗ, “đơn được xác nhận” phù hợp hơn “đã bấm nút đặt”. Nếu nhóm vận hành quan tâm hiệu suất phục vụ, có thể cần một chỉ số khác như “đơn hoàn tất dịch vụ”. Không nên dùng một tên chỉ số cho nhiều sự kiện khác nghĩa.

## 2. Xác định đối tượng: kết luận nói về ai hoặc điều gì?

### 2.1. Phân biệt tổng thể mục tiêu với dữ liệu đang có

**Tổng thể mục tiêu** (*target population*) là tập mà doanh nghiệp muốn áp dụng kết luận. **Tập đủ điều kiện** (*eligible population*) là các thành viên đáp ứng quy tắc chọn đã thống nhất. **Dữ liệu sẵn có** là phần hệ thống thực sự ghi nhận được; nó có thể nhỏ hơn hoặc khác với tổng thể vì thiếu log, sai định danh hoặc giới hạn quyền truy cập.

Ví dụ:

| Khái niệm | Ví dụ với câu hỏi đặt chỗ | Vấn đề cần kiểm tra |
| --- | --- | --- |
| Tổng thể mục tiêu | Người đăng ký mới mà sản phẩm có thể phục vụ tại TP. Hồ Chí Minh. | Kết luận có áp dụng cho địa bàn, sản phẩm, kênh nào? |
| Tập đủ điều kiện | Tài khoản khách thật, đăng ký lần đầu trong kỳ, thỏa điều kiện địa bàn. | Có loại tài khoản thử nghiệm, nhân viên và bot theo quy tắc thống nhất không? |
| Khung dữ liệu | Danh sách đăng ký và sự kiện đặt chỗ trích từ hệ thống. | Có thiếu người không đăng nhập lại, mất sự kiện hay trùng tài khoản không? |
| Mẫu phân tích | Các tài khoản đủ điều kiện, có dữ liệu cần thiết và đã được theo dõi đủ bảy ngày. | Việc loại quan sát có khiến mẫu thiên lệch không? |

**Không được chọn đối tượng dựa trên chính kết quả đang đo.** Ví dụ, nếu muốn tính tỷ lệ người đăng ký mới có đặt chỗ, không thể chỉ lấy danh sách người **đã phát sinh đơn**. Cách làm đó loại hết trường hợp thất bại và tạo ra tỷ lệ chuyển đổi 100% một cách giả tạo.

Tương tự, nếu tài khoản không đặt chỗ thường ít mở ứng dụng và vì thế thiếu log phiên, phân tích chỉ trên người *có phiên truy cập trở lại* sẽ trả lời một câu hỏi hẹp hơn. Khi buộc phải giới hạn dữ liệu, cần nêu đúng phạm vi kết luận thay vì suy rộng cho toàn bộ người đăng ký.

### 2.2. Tiêu chí lựa chọn phải xác định được trước kết quả

Với câu hỏi trên, một tập quy tắc khả thi là:

- **Bao gồm:** tài khoản khách hàng có đăng ký lần đầu trong kỳ; địa bàn đủ điều kiện được xác định từ thông tin tại thời điểm đăng ký; có mã định danh hợp lệ.
- **Loại trừ:** tài khoản nội bộ/kiểm thử, bot đã được nhận diện theo quy tắc nhất quán, sự kiện đăng ký trùng của cùng một tài khoản.
- **Không loại trừ vì không có đơn:** những người không phát sinh đặt chỗ phải ở lại mẫu số.
- **Theo dõi kết quả:** người đăng ký phải có đủ cơ hội được quan sát trọn cửa sổ bảy ngày, trừ khi sử dụng phương pháp phù hợp để xử lý theo dõi chưa đầy đủ.

Cần ghi lại **ngày hiệu lực** của quy tắc và cách xử lý giá trị thiếu. Ví dụ, nếu không biết địa bàn của một tài khoản, không được tự suy ra tài khoản đó ở TP. Hồ Chí Minh. Có thể tách thành nhóm “không xác định”, đánh giá mức độ thiếu, rồi quyết định cách xử lý theo mục tiêu nghiệp vụ.

### 2.3. Tránh ba lỗi chọn đối tượng thường gặp

**Thiên lệch chọn mẫu:** dữ liệu chỉ chứa khách có tương tác mạnh nhưng kết luận lại nói về tất cả người đăng ký.

**Thiên lệch sống sót:** chỉ khảo sát tài khoản còn hoạt động cuối kỳ và bỏ qua người rời bỏ sớm; hành vi của nhóm còn lại có thể khác.

**Thay đổi định nghĩa theo thời gian:** hệ thống thay cách nhận biết tài khoản mới hoặc hợp nhất tài khoản, khiến quy mô “khách mới” thay đổi dù hành vi thực tế chưa chắc đổi.

Các lỗi này không được khắc phục bằng cách tăng số lượng biểu đồ. Cần kiểm tra lại định nghĩa đối tượng, cách thu thập và khả năng đại diện của dữ liệu.

## 3. Xác định phạm vi: điều gì nằm trong và ngoài bài toán?

**Phạm vi** là ranh giới để người khác tái lập chính xác cùng một phép phân tích. Nó khác với đối tượng: “khách đăng ký mới” mô tả **ai**, còn “sản phẩm đặt chỗ, địa bàn TP. Hồ Chí Minh, kênh và trạng thái giao dịch nào” mô tả **bối cảnh và hoạt động nào được xét**.

Một bản đặc tả phạm vi nên trả lời:

| Chiều phạm vi | Câu cần chốt | Ví dụ định nghĩa |
| --- | --- | --- |
| Sản phẩm/quy trình | Sự kiện nào đánh dấu thành công? | Có ít nhất một đơn đặt chỗ ở trạng thái *confirmed*. |
| Thị trường/địa bàn | Khu vực dựa trên thuộc tính nào? | Địa bàn của khách tại thời điểm đăng ký; không tự dùng vị trí hiện tại khi dữ liệu lịch sử thiếu. |
| Kênh/thiết bị | Tính tất cả kênh hay chỉ ứng dụng? | Gồm các kênh có cùng quy tắc ghi nhận; nếu một kênh thiếu log thì nêu rõ giới hạn. |
| Đối tượng đủ điều kiện | Có loại trường hợp giả hoặc bất hợp lệ? | Loại tài khoản nội bộ/bot trước khi tính mẫu số. |
| Trạng thái nghiệp vụ | Đơn tạo, xác nhận, hủy, hoàn tất khác nhau ra sao? | Chỉ sự kiện xác nhận hợp lệ được tính; không tính trạng thái *failed* hoặc *canceled*. |
| Thước đo | Tính người, đơn, lượt hay giá trị tiền? | Tỷ lệ người có ít nhất một đơn xác nhận, không phải số đơn trên số người. |
| Điều không bao phủ | Trường hợp nào chưa có dữ liệu đáng tin? | Giao dịch ngoài hệ thống không có khóa liên kết không được tự động quy về người dùng. |

**Phạm vi hẹp** có thể giúp kết quả rõ ràng hơn nhưng hạn chế khả năng khái quát; **phạm vi rộng** cho bức tranh chung nhưng dễ trộn các cơ chế khác nhau. Phân khúc theo kênh hoặc khu vực có thể giúp thấy sự khác biệt, song cần thống nhất cách phân nhóm trước khi so sánh và báo cáo quy mô từng nhóm.

Với nghiên cứu nguyên nhân, đặc biệt cẩn thận khi một điều kiện lọc xảy ra **sau** tác động cần đánh giá. Ví dụ, trong A/B test, chỉ giữ người đã mở trang thanh toán có thể tạo ra sai lệch nếu giao diện đang thử nghiệm ảnh hưởng xác suất mở trang. Phạm vi phân tích cần phù hợp với quần thể ngẫu nhiên hóa và câu hỏi tác động ban đầu.

## 4. Xác định thời gian: có ít nhất bốn mốc khác nhau

Thời gian trong Data Analytics không chỉ là điều kiện “WHERE date BETWEEN ...”. Một câu hỏi về hành vi sau đăng ký phải chỉ rõ **đồng hồ bắt đầu từ sự kiện nào** và **dữ liệu đã được ghi nhận đủ lâu chưa**.

### 4.1. Kỳ tuyển chọn (cohort entry window)

Đây là khoảng lấy thành viên vào tập phân tích. Với ví dụ, kỳ đăng ký là:

> **[01/09/2026 00:00, 15/09/2026 00:00)**, múi giờ **Asia/Ho_Chi_Minh**.

Ký hiệu **[bắt đầu, kết thúc)** nghĩa là gồm mốc đầu và loại mốc cuối. Cách biểu diễn này tránh nhầm lẫn giữa “đến hết ngày 14/09” với “đến 00:00 ngày 14/09”, đồng thời giúp nối các kỳ không bị đếm trùng tại ranh giới.

### 4.2. Mốc bắt đầu theo dõi của từng đối tượng

Mỗi người có mốc riêng là **thời điểm đăng ký đầu tiên**. Nếu A đăng ký ngày 10/09 lúc 09:00 và B đăng ký ngày 14/09 lúc 22:00 thì cửa sổ theo dõi của họ bắt đầu vào hai thời điểm khác nhau.

Điều này khác với việc lọc tất cả đơn phát sinh từ ngày 01/09 đến 14/09: cách lọc theo lịch cố định có thể bỏ qua đơn hợp lệ xảy ra sau ngày 14/09 nhưng vẫn nằm trong bảy ngày đầu của B.

### 4.3. Cửa sổ quan sát kết quả

Trong ví dụ, một người được tính là chuyển đổi nếu có **ít nhất một sự kiện xác nhận đơn** xảy ra trong:

> **[thời điểm đăng ký, thời điểm đăng ký + 7 × 24 giờ)**.

Sự kiện xảy ra **đúng bằng** thời điểm đăng ký cộng bảy ngày nằm **ngoài** cửa sổ này. Nếu doanh nghiệp muốn tính “đến hết ngày lịch thứ bảy” thì đó là **định nghĩa khác**, cần mô tả và triển khai riêng. Không dùng hai cách hiểu lẫn nhau.

Cũng cần thống nhất dùng **thời điểm đặt**, **thời điểm xác nhận** hay **thời điểm hoàn thành**. Một đơn được tạo trong bảy ngày nhưng xác nhận ở ngày thứ tám không thỏa chỉ số đang chọn nếu điều kiện là xác nhận trong bảy ngày.

### 4.4. Mốc trích xuất/chốt dữ liệu và độ trễ

Giả sử lấy dữ liệu tại **22/09/2026 00:00 giờ Việt Nam**. Người đăng ký cuối kỳ lúc **14/09/2026 23:59** đã có đủ bảy ngày quan sát trước mốc này. Vì vậy toàn bộ cohort từ 01/09 đến hết 14/09 có thể có cửa sổ theo dõi trọn vẹn **nếu log đã đồng bộ đầy đủ**.

Điểm quan trọng: **cửa sổ thời gian đã kết thúc** chưa chắc đồng nghĩa **dữ liệu đã đầy đủ**. Sự kiện thanh toán có thể về muộn, hệ thống xử lý bất đồng bộ hoặc phát sinh điều chỉnh trạng thái. Cần công bố độ trễ cập nhật, mốc khóa dữ liệu và quy tắc xử lý dữ liệu đến muộn.

Không nên so sánh cohort mới chỉ có hai ngày theo dõi với cohort đã có đủ bảy ngày, rồi kết luận tỷ lệ chuyển đổi giảm. Có thể chờ đủ thời gian, dùng cùng một độ dài theo dõi cho tất cả, hoặc dùng phương pháp thời gian-đến-sự-kiện có xử lý **kiểm duyệt phải** (*right censoring*) phù hợp.

### 4.5. Thời gian sự kiện và múi giờ

Phân biệt:

- **Event time:** thời điểm hành động thực sự xảy ra.
- **Ingestion/processing time:** thời điểm dữ liệu được đưa vào hệ thống hoặc xử lý.
- **Snapshot time:** thời điểm chụp trạng thái dữ liệu.

Nếu dùng nhầm ingestion time thay cho event time, một xác nhận hợp lệ xảy ra trước hạn nhưng ghi nhận chậm có thể bị loại oan. Dữ liệu có thể lưu UTC nhưng phân tích theo múi giờ doanh nghiệp: phải chuyển đổi có chủ ý trước khi chốt ranh giới kỳ. Không bỏ thông tin múi giờ rồi xử lý các chuỗi thời gian như nhau.

Đối với phân tích thử nghiệm, cần xác định thêm **thời điểm được phân bổ**, **thời điểm thực sự tiếp xúc tính năng** và **thời gian đo kết quả**. Đối với dự báo, phải tách kỳ dữ liệu dùng huấn luyện, kỳ kiểm tra và chân trời dự báo; không dùng thông tin chỉ xuất hiện sau thời điểm dự báo.

## 5. Đơn vị quan sát: mỗi hàng có ý nghĩa gì?

**Đơn vị quan sát** (*observation unit*) là thực thể hoặc sự kiện mà một bản ghi đo lường đại diện. **Độ hạt** (*grain*) của dữ liệu mô tả cấp chi tiết ấy. **Đơn vị phân tích** là cấp được dùng khi tính chỉ số hoặc ước lượng tác động; không nhất thiết trùng với cấp lưu dữ liệu gốc.

| Bảng dữ liệu | Một hàng biểu diễn | Câu hỏi phù hợp |
| --- | --- | --- |
| Tài khoản | Một tài khoản khách hàng | Bao nhiêu tài khoản mới có ít nhất một đơn xác nhận? |
| Phiên truy cập | Một phiên của một tài khoản | Bao nhiêu phần trăm phiên dẫn tới đặt chỗ? |
| Đơn đặt chỗ | Một đơn hàng | Giá trị trung bình mỗi đơn xác nhận là bao nhiêu? |
| Sự kiện trạng thái đơn | Một lần thay đổi trạng thái của một đơn | Một đơn đi qua những bước nào, mất bao lâu để được xác nhận? |
| Ngày × thị trường | Một ngày trong một thị trường | Cần dự báo bao nhiêu đơn mỗi ngày tại thị trường đó? |

Trong bài toán đang xét:

- **Đơn vị đối tượng:** tài khoản khách hàng đăng ký lần đầu đủ điều kiện.
- **Đơn vị dữ liệu gốc về kết quả:** sự kiện/trạng thái xác nhận của đơn đặt chỗ.
- **Đơn vị phân tích:** **một tài khoản**, được gắn nhãn 1 nếu có ít nhất một đơn thỏa điều kiện trong bảy ngày, ngược lại là 0.
- **Mẫu số:** số **tài khoản đủ điều kiện đã được theo dõi đầy đủ**, không phải số đơn hay số phiên.

Do một tài khoản có thể tạo nhiều đơn, **nối bảng tài khoản với bảng đơn bằng phép JOIN thông thường sẽ tạo nhiều hàng cho cùng tài khoản**. Nếu lấy số hàng sau JOIN làm mẫu số, kết quả bị lệch. Cần quy sự kiện về cấp tài khoản trước khi tổng hợp.

Định nghĩa chỉ số:

\[
\text{Tỷ lệ chuyển đổi 7 ngày}
= \frac{\text{Số tài khoản đủ điều kiện có ≥ 1 xác nhận trong 7 ngày}}{\text{Tổng số tài khoản đủ điều kiện có đủ 7 ngày quan sát}}
\times 100\%.
\]

Một tài khoản xác nhận hai đơn vẫn đóng góp **1** vào tử số. Tài khoản không có đơn phải đóng góp **0** vào tử số và **1** vào mẫu số. Với đơn vị phiên truy cập, câu hỏi và mẫu số sẽ khác: một người có thể có nhiều phiên nên hai tỷ lệ không thể so sánh trực tiếp.

### 5.1. Đơn vị phân tích ảnh hưởng cả kiểm định thống kê

Nếu một người tạo nhiều đơn, các đơn của người ấy có thể **phụ thuộc nhau**. Khi thử nghiệm ngẫu nhiên theo **người dùng**, việc coi mỗi đơn là một quan sát độc lập có thể làm sai số chuẩn quá nhỏ và tạo độ chắc chắn giả. Cần phân tích theo đơn vị phân bổ hoặc áp dụng mô hình/phương pháp ước lượng xử lý cụm quan sát phù hợp.

Tương tự, dự báo số đơn **theo ngày** cần bảng tổng hợp ở cấp ngày; dự báo tổng đơn **theo tuần × khu vực** cần cấp tuần và khu vực. Cần chọn độ hạt theo quyết định vận hành và tránh đưa nhiều hàng cho cùng ngày vào mô hình như các ngày độc lập.

### 5.2. Kiểm tra khóa và quan hệ giữa các bảng

Trước khi JOIN, cần nêu:

- Khóa tài khoản có ổn định không? Có nhiều tài khoản của một người thật không?
- Bảng đăng ký có đúng **một dòng cho một tài khoản** sau làm sạch không?
- Một đơn có nhiều sự kiện xác nhận do hệ thống gửi lại không?
- Khóa giữa tài khoản và đơn là quan hệ **một–nhiều** hay tồn tại trường hợp đơn chia sẻ nhiều tài khoản?
- Việc JOIN có làm mất người **không có đơn** vì dùng *inner join* không?

Để tính tỷ lệ theo tài khoản, cách an toàn là xác định **tập người đủ điều kiện từ bảng tài khoản**, lọc sự kiện hợp lệ, đánh dấu từng người có/không, rồi mới tổng hợp. Người không có sự kiện vẫn nằm trong mẫu số.

## 6. Tình huống thực hành xuyên suốt

**Dữ liệu dưới đây hoàn toàn giả định, dùng để học tập**, không phản ánh dữ liệu thật của một doanh nghiệp. Giả sử các tài khoản được liệt kê đều là tài khoản khách thật, đăng ký lần đầu tại địa bàn phân tích, không phải tài khoản thử nghiệm/bot. Tất cả thời điểm đều theo **Asia/Ho_Chi_Minh**; dữ liệu đã được chốt sau khi các sự kiện hợp lệ được đồng bộ.

**Câu hỏi:** Trong cohort đăng ký từ 01/09 đến trước 15/09/2026, tỷ lệ tài khoản có ít nhất một đơn **được xác nhận trong 7 × 24 giờ** từ thời điểm đăng ký là bao nhiêu? Mốc chốt dữ liệu là **22/09/2026 00:00**.

### 6.1. Dữ liệu đầu vào

**Bảng tài khoản** — một hàng cho một tài khoản:

| user_id | Thời điểm đăng ký |
| --- | --- |
| U01 | 10/09/2026 09:00 |
| U02 | 10/09/2026 12:00 |
| U03 | 11/09/2026 20:00 |
| U04 | 12/09/2026 08:00 |
| U05 | 13/09/2026 21:00 |
| U06 | 14/09/2026 11:00 |
| U07 | 14/09/2026 15:00 |
| U08 | 14/09/2026 22:00 |

**Bảng sự kiện đơn** — một hàng cho một sự kiện đặt chỗ trong dữ liệu minh họa:

| booking_id | user_id | Thời điểm sự kiện | Trạng thái |
| --- | --- | --- | --- |
| B01 | U01 | 10/09/2026 10:00 | confirmed |
| B02 | U01 | 12/09/2026 10:00 | confirmed |
| B03 | U02 | 18/09/2026 11:00 | confirmed |
| B04 | U03 | 17/09/2026 19:59 | confirmed |
| B05 | U04 | 13/09/2026 11:00 | canceled |
| B06 | U05 | 20/09/2026 21:00 | confirmed |
| B07 | U06 | 15/09/2026 10:30 | confirmed |
| B08 | U07 | 20/09/2026 08:00 | failed |
| B09 | U08 | 21/09/2026 21:59 | confirmed |

**Quy tắc giả định của dữ liệu:** trạng thái *confirmed* ở đây là sự kiện xác nhận hợp lệ tại **thời điểm sự kiện**. *Failed* và *canceled* không được tính. Nếu doanh nghiệp muốn đo đơn “vẫn còn hiệu lực tại ngày chốt”, phải dùng quy tắc trạng thái cuối cùng khác và đặt một câu hỏi mới.

### 6.2. Phân loại từng tài khoản

| Tài khoản | Chuyển đổi 7 ngày? | Lý do |
| --- | --- | --- |
| U01 | **Có** | Hai đơn xác nhận trong hạn, nhưng người dùng chỉ được đếm một lần. |
| U02 | Không | Đơn xác nhận hơn bảy ngày sau đăng ký. |
| U03 | **Có** | Xác nhận trước hạn bảy ngày đúng một phút. |
| U04 | Không | Chỉ có sự kiện *canceled*. |
| U05 | Không | Xác nhận **đúng bằng** mốc đăng ký + bảy ngày nên bị loại bởi quy ước [bắt đầu, kết thúc). |
| U06 | **Có** | Đơn xác nhận nằm trong cửa sổ. |
| U07 | Không | Chỉ có sự kiện *failed*. |
| U08 | **Có** | Xác nhận trước hạn bảy ngày đúng một phút. |

Kết quả: **4/8 tài khoản = 50%**. Nếu nhầm đơn vị và đếm **năm sự kiện xác nhận nằm trong hạn** thay cho **bốn tài khoản có chuyển đổi**, ta sẽ báo cáo sai tỷ lệ 5/8 = 62,5%. Nếu chỉ dùng bảng đơn, người không có đơn cũng có thể biến mất khỏi mẫu số.

### 6.3. Triển khai minh họa bằng Python

Đoạn mã dùng **pandas** để kiểm tra độ hạt tài khoản, chuẩn hóa thời điểm, giữ đủ thời gian theo dõi, lọc sự kiện và quy về cấp tài khoản. Các chuỗi thời gian đầu vào được quy ước là **giờ địa phương Việt Nam**.

~~~python
import pandas as pd

timezone = "Asia/Ho_Chi_Minh"

users = pd.DataFrame(
    [
        ("U01", "2026-09-10 09:00"),
        ("U02", "2026-09-10 12:00"),
        ("U03", "2026-09-11 20:00"),
        ("U04", "2026-09-12 08:00"),
        ("U05", "2026-09-13 21:00"),
        ("U06", "2026-09-14 11:00"),
        ("U07", "2026-09-14 15:00"),
        ("U08", "2026-09-14 22:00"),
    ],
    columns=["user_id", "signed_up_at"],
)

events = pd.DataFrame(
    [
        ("B01", "U01", "2026-09-10 10:00", "confirmed"),
        ("B02", "U01", "2026-09-12 10:00", "confirmed"),
        ("B03", "U02", "2026-09-18 11:00", "confirmed"),
        ("B04", "U03", "2026-09-17 19:59", "confirmed"),
        ("B05", "U04", "2026-09-13 11:00", "canceled"),
        ("B06", "U05", "2026-09-20 21:00", "confirmed"),
        ("B07", "U06", "2026-09-15 10:30", "confirmed"),
        ("B08", "U07", "2026-09-20 08:00", "failed"),
        ("B09", "U08", "2026-09-21 21:59", "confirmed"),
    ],
    columns=["booking_id", "user_id", "event_at", "status"],
)

# Các chuỗi thời gian đang biểu diễn giờ địa phương, chưa có múi giờ.
users["signed_up_at"] = pd.to_datetime(users["signed_up_at"]).dt.tz_localize(
    timezone
)
events["event_at"] = pd.to_datetime(events["event_at"]).dt.tz_localize(
    timezone
)

start = pd.Timestamp("2026-09-01 00:00", tz=timezone)
end = pd.Timestamp("2026-09-15 00:00", tz=timezone)
cutoff = pd.Timestamp("2026-09-22 00:00", tz=timezone)
followup = pd.Timedelta(days=7)

# Bảng tài khoản phải có một hàng cho mỗi user_id.
assert users["user_id"].notna().all()
assert users["user_id"].is_unique
assert events["booking_id"].is_unique

cohort = users.loc[
    (users["signed_up_at"] >= start) & (users["signed_up_at"] < end)
].copy()
cohort["followup_end"] = cohort["signed_up_at"] + followup

# Chỉ dùng các tài khoản đã quan sát đủ bảy ngày tại mốc chốt.
cohort = cohort.loc[cohort["followup_end"] <= cutoff].copy()

# Một tài khoản có thể có nhiều sự kiện: many_to_one.
joined = events.loc[events["status"].eq("confirmed")].merge(
    cohort[["user_id", "signed_up_at", "followup_end"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)

within_window = joined.loc[
    (joined["event_at"] >= joined["signed_up_at"])
    & (joined["event_at"] < joined["followup_end"])
    & (joined["event_at"] < cutoff)
]

converted_user_ids = set(within_window["user_id"].unique())
cohort["converted_7d"] = cohort["user_id"].isin(converted_user_ids)

n_eligible = len(cohort)                       # 8 tài khoản
n_converted = int(cohort["converted_7d"].sum())  # 4 tài khoản
conversion_rate = n_converted / n_eligible if n_eligible else float("nan")

print(f"{n_converted}/{n_eligible} = {conversion_rate:.1%}")  # 4/8 = 50.0%
~~~

Mã minh họa tính đúng bài toán **trên bộ dữ liệu giả định**. Với dữ liệu thực tế, phải bổ sung kiểm tra tài khoản nội bộ, địa bàn đủ điều kiện, chất lượng định danh, cập nhật trạng thái, thời điểm ghi sự kiện và log trễ. Nếu các thời điểm nguồn vốn đã có UTC hoặc độ lệch múi giờ, cần **chuyển múi giờ** đúng cách thay vì áp dụng \`tz_localize\` lần nữa.

### 6.4. Bốn thay đổi nhỏ có thể làm câu trả lời khác hẳn

1. **Đổi đối tượng** sang “khách có ít nhất một phiên truy cập trong tuần sau đăng ký”: mẫu số giảm và người chưa quay lại biến mất; đây là câu hỏi khác.
2. **Đổi phạm vi** sang “đơn được tạo thành công” thay vì “được xác nhận”: trạng thái và tử số phải tính lại.
3. **Đổi thời gian** từ 7 × 24 giờ sang “bao gồm cả thời điểm đúng hạn”: U05 được tính, kết quả trở thành **5/8 = 62,5%** trong ví dụ, nếu chỉ thay quy ước ranh giới cuối.
4. **Đổi đơn vị** từ “tài khoản có đơn” sang “tổng số đơn được xác nhận trong hạn”: câu trả lời là **5 đơn**, không phải **4 người** hay **50%**.

Điều quan trọng là mỗi kết quả chỉ có ý nghĩa khi đi kèm **định nghĩa chính xác**.

## 7. Bốn yếu tố quyết định phương pháp phân tích

Các bước phân tích sau phụ thuộc trực tiếp vào việc xác định bốn yếu tố:

| Hoạt động Data Analytics | Điểm cần chốt trước |
| --- | --- |
| **Khám phá dữ liệu** | Dữ liệu đại diện cho thực thể nào; bảng nguồn có bị trùng hàng hoặc thiếu nhóm không; phạm vi và kỳ thống kê có đồng nhất không? |
| **Kiểm định giả thuyết** | Tổng thể muốn suy luận và đơn vị nào được coi độc lập; lấy mẫu và thời điểm đo có tạo sai lệch không? |
| **Phân tích A/B test** | Ai đủ điều kiện để phân bổ, đơn vị ngẫu nhiên hóa là người/thiết bị/cửa hàng, khi nào bắt đầu đo và theo dõi bao lâu? |
| **Phân khúc** | Đặc điểm nhóm được xác định tại thời điểm nào; nhóm có loại trừ nhau; có nhóm nhỏ hoặc thiếu định danh không? |
| **Dự báo** | Dự báo đơn/người/doanh thu theo ngày, tuần hay thị trường; thời điểm dự báo và chân trời dự báo là gì? |

Ví dụ, muốn dự đoán khả năng một người đặt chỗ trong bảy ngày đầu thì đặc trưng đầu vào của mô hình phải là thông tin **đã biết tại thời điểm cần dự đoán**. Sử dụng số lần đăng nhập vào ngày thứ sáu để “dự đoán tại thời điểm đăng ký” là **rò rỉ thông tin tương lai**. Cùng một lỗi thời gian có thể khiến mô hình trông rất tốt khi kiểm tra nhưng không dùng được trong vận hành.

## 8. Mẫu đặc tả phân tích trước khi viết truy vấn hoặc mã

Có thể dùng **hợp đồng định nghĩa phân tích** (*analysis specification*) ngắn sau. Mỗi dòng phải đủ cụ thể để hai người triển khai độc lập có thể cho cùng kết quả trên cùng dữ liệu.

| Trường cần chốt | Nội dung minh họa |
| --- | --- |
| **Quyết định cần hỗ trợ** | Đánh giá tỷ lệ chuyển đổi bước đầu của khách đăng ký mới để xác định có cần điều tra hành trình đặt chỗ. |
| **Câu hỏi đo lường** | Trong cohort đăng ký, tỷ lệ tài khoản có ≥ 1 xác nhận trong 7 × 24 giờ là bao nhiêu? |
| **Đối tượng mục tiêu** | Tài khoản khách hàng mới, đủ điều kiện tại TP. Hồ Chí Minh. |
| **Bao gồm/loại trừ** | Đăng ký đầu tiên trong kỳ; loại tài khoản kiểm thử/bot theo danh sách xác định trước; giữ người không có đơn trong mẫu số. |
| **Phạm vi sự kiện** | Sự kiện *confirmed* hợp lệ của hệ thống đặt chỗ; không tính *failed*, *canceled*. |
| **Đơn vị phân tích và khóa** | Một tài khoản duy nhất, khóa \`user_id\`; nhiều sự kiện được gộp thành nhãn 0/1. |
| **Công thức** | Số tài khoản có ≥ 1 sự kiện xác nhận đúng cửa sổ / số tài khoản đủ điều kiện theo dõi trọn cửa sổ. |
| **Kỳ tuyển chọn** | [01/09/2026 00:00, 15/09/2026 00:00), Asia/Ho_Chi_Minh. |
| **Mốc bắt đầu và theo dõi** | Thời điểm đăng ký đầu tiên; [đăng ký, đăng ký + 7 × 24 giờ). |
| **Mốc chốt và độ trễ** | 22/09/2026 00:00; xác nhận pipeline đã đồng bộ đủ sự kiện trong cửa sổ. |
| **Nguồn dữ liệu** | Bảng tài khoản và log xác nhận đơn có khóa liên kết, kèm kiểm tra chất lượng. |
| **Giới hạn suy luận** | Kết quả mô tả cohort trong phạm vi dữ liệu; chưa chứng minh nguyên nhân hoặc suy rộng cho thị trường khác. |
| **Bước tiếp theo** | Kiểm tra chất lượng dữ liệu, phân nhóm có cơ sở nghiệp vụ, theo dõi so sánh qua kỳ với cùng định nghĩa. |

Tài liệu cần lưu cùng mã truy vấn, thời điểm trích xuất và phiên bản định nghĩa khi đưa vào quy trình thực tế. Nếu chỉ số đổi định nghĩa, nên ghi mốc thay đổi và kiểm tra lại chuỗi lịch sử trước khi so sánh.

## 9. Câu hỏi tự kiểm tra và bài tập vận dụng

### Câu hỏi

1. “Tỷ lệ khách mua hàng” và “tỷ lệ phiên truy cập có mua hàng” có cùng mẫu số không? Đơn vị phân tích trong từng trường hợp là gì?
2. Vì sao không được lấy những người **có đơn** làm tập đầu vào khi tính tỷ lệ chuyển đổi của **người đăng ký**?
3. Trong ví dụ, một người đăng ký lúc 14/09/2026 22:00 và được xác nhận lúc 21/09/2026 22:00 có được tính không? Vì sao?
4. Mốc trích xuất là 18/09/2026 00:00, nhưng cohort vẫn gồm đăng ký đến hết 14/09. Vấn đề gì xảy ra nếu chỉ loại người chưa có đơn rồi tính tỷ lệ?
5. Một A/B test ngẫu nhiên theo người dùng, nhưng báo cáo coi mỗi đơn là quan sát độc lập. Cần đặt câu hỏi gì trước khi chấp nhận kết luận thống kê?

### Bài tập tình huống

Một đội vận hành hỏi: **“Số yêu cầu hỗ trợ có tăng sau lần cập nhật ứng dụng không?”** Hãy viết bản đặc tả tối thiểu cho câu hỏi này bằng cách trả lời:

- **Đối tượng:** khách hàng, yêu cầu hỗ trợ hay giao dịch là tập muốn nghiên cứu?
- **Phạm vi:** loại yêu cầu, kênh hỗ trợ, phiên bản ứng dụng, khu vực và trường hợp loại trừ nào?
- **Thời gian:** khoảng trước/sau, múi giờ, thời điểm phát hành theo từng nhóm và độ trễ ghi nhận?
- **Đơn vị quan sát:** số yêu cầu theo ngày, số yêu cầu trên 1.000 người dùng hoạt động hay tỷ lệ người có ít nhất một yêu cầu?
- **Diễn giải:** cần dữ liệu bổ sung gì để tránh quy toàn bộ biến động cho bản cập nhật?

Không có đáp án duy nhất khi chưa biết quyết định cụ thể. Điều cần chứng minh là bạn **chọn một phép đo phù hợp, giải thích định nghĩa của nó và nêu giới hạn**.

### Gợi ý tự đối chiếu

1. **Không.** Nếu đo theo người, mẫu số là số người đủ điều kiện; nếu đo theo phiên, mẫu số là số phiên đủ điều kiện. Một người có thể có nhiều phiên.
2. Vì đó là **lọc theo kết quả**, loại mọi người không chuyển đổi và làm sai mẫu số.
3. **Không.** Thời điểm xác nhận bằng đúng mốc kết thúc \`đăng ký + 7 ngày\`, bị loại theo quy ước khoảng nửa kín.
4. Nhiều tài khoản chưa có đủ bảy ngày theo dõi. Nếu loại người chưa có đơn sẽ phát sinh thiên lệch chọn mẫu; ngay cả giữ họ và gắn nhãn 0 cũng có thể đánh giá thấp chuyển đổi vì chưa đủ thời gian.
5. Hỏi đơn vị ngẫu nhiên hóa, số đơn mỗi người, mức phụ thuộc giữa các đơn và cách tính sai số chuẩn/ước lượng; cân nhắc phân tích theo người hoặc xử lý tương quan trong cụm.

Với bài tập tình huống, một phương án hợp lý là đo **số yêu cầu hỗ trợ trên 1.000 người dùng hoạt động mỗi ngày** ở một phiên bản ứng dụng và kênh xác định, so sánh các kỳ tương đồng, theo dõi độ trễ log và phân khúc theo thời điểm phát hành thực tế. Đây là **so sánh mô tả**; nếu cần kết luận cập nhật gây ra thay đổi, phải cân nhắc thiết kế thử nghiệm hoặc phương pháp nhân quả phù hợp, đồng thời kiểm tra biến động số người dùng, sự cố hệ thống và thay đổi quy trình hỗ trợ.

## Ghi nhớ

Một câu hỏi kinh doanh chỉ trở thành bài toán Data Analytics rõ ràng khi người khác có thể trả lời chính xác **“ai/điều gì được xét, ở đâu và trong điều kiện nào, vào lúc nào, mỗi phép đếm ứng với một đơn vị gì”**. Hãy chốt bốn yếu tố trước khi dùng Python hoặc R; kiểm tra chúng lần nữa trước khi kiểm định, phân khúc, dự báo hay kiến nghị hành động. Phép tính đúng trên tập dữ liệu sai phạm vi vẫn có thể dẫn doanh nghiệp đến quyết định sai.
