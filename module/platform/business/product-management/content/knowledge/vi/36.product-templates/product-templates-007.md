# Lưu quyết định sau phát hành kèm dự kiến ban đầu, kết quả thực tế và ngày xem xét lại

> **Trọng tâm bài học:** lưu chuỗi dự kiến ban đầu, bằng chứng quan sát, quyết định và lần xem xét tiếp theo để người khác có thể kiểm tra lại lập luận. **Nguyên tắc cốt lõi:** không sửa ngược dự báo, không lấy lợi ích để bỏ qua ngưỡng bảo vệ và không ghi một đề xuất thành hành động đã hoàn thành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại đúng dự báo, mục tiêu, ngưỡng bảo vệ và kết quả quan sát trong một hồ sơ quyết định.
- Thiết kế hồ sơ có phiên bản, trạng thái, căn cứ lựa chọn và bằng chứng thực thi riêng biệt.
- Kiểm tra mẫu số, phân nhóm và ý nghĩa chỉ số trước khi diễn giải tác động sau phát hành.
- Tính chênh lệch hai tỷ lệ cùng khoảng tin cậy xấp xỉ và áp dụng quy tắc dừng đã định trước.
- Lập mốc xem xét lại có chủ sở hữu đề xuất, bằng chứng cần có và phương án khi chưa đủ bằng chứng.
- Tách kế hoạch UAT mô phỏng khỏi kết quả chạy thực tế và khỏi quyết định mở rộng sản phẩm.

Một quyết định sau phát hành cần trả lời được cả ba câu hỏi: **trước đây nhóm kỳ vọng gì, bằng chứng hiện tại cho thấy gì và khi nào nhóm sẽ xem lại lựa chọn này?** Nếu chỉ ghi “tính năng tốt, tiếp tục triển khai”, người đến sau không biết tốt theo chỉ số nào, có đánh đổi gì, hay điều kiện nào khiến quyết định hết hiệu lực.

Trong quản lý sản phẩm, hồ sơ này nối vấn đề người dùng với giả thuyết, ưu tiên, lộ trình, kế hoạch ra mắt và việc điều chỉnh hướng phát triển dựa trên số liệu. Nó giúp nhóm thay đổi quyết định có căn cứ mà không sửa lại lịch sử để làm cho dự báo cũ trông luôn đúng.

Bài học cung cấp một mẫu nhật ký quyết định sau phát hành, cách điền và ví dụ với tình huống `quyet-dinh-ra-mat`: có nên mở rộng giao diện nhận thưởng Q01 của Hành Trình Sao. Những quyết định, phân công và lịch xem xét trong ví dụ đều là **bản nháp học tập**, không phải phê duyệt hay hành động đã thực hiện.

## 1. Hồ sơ quyết định phải giữ được điều gì?

### 1.1. Tách dự kiến, quan sát và lựa chọn

Ba lớp thông tin thường bị trộn vào nhau:

| Lớp | Nội dung cần lưu | Ví dụ đúng | Cách viết dễ gây hiểu lầm |
|---|---|---|---|
| Dự kiến ban đầu | Giả thuyết, mục tiêu, ngưỡng và cách đo được xác lập trước khi xem kết quả | “Cải thiện tối thiểu có giá trị là 2 điểm phần trăm” | “Nhóm đã dự báo tăng đúng 5 điểm” khi không có dự báo đó |
| Kết quả thực tế | Số liệu quan sát cùng nguồn, phạm vi và hạn chế | “Đợt B: 3.750/5.000 tài khoản nhóm mới thấy xác nhận trong 60 giây” | “75% người chơi đã được cấp thưởng đúng” |
| Quyết định | Lựa chọn, lý do, đánh đổi, người có quyền chốt và trạng thái thực thi | “Đề xuất dừng mở rộng vì phiên bị văng vượt ngưỡng” | “Đã quay lui” khi mới viết khuyến nghị |

“Nhìn thấy xác nhận”, “đã hoàn thành nhiệm vụ” và “đã ghi sổ thưởng” là các sự kiện khác nhau. Mẫu quyết định phải giữ nguyên ý nghĩa chỉ số thay vì đổi tên chỉ số thành kết quả kinh doanh thuận lợi hơn.

### 1.2. Lưu lịch sử để quyết định có thể được xem xét lại

Hồ sơ nên có mã ổn định và phiên bản. Khi có thông tin mới, thêm một phiên bản hoặc một mục cập nhật, liên kết với bản trước; không xóa giả thuyết cũ hoặc thay ngưỡng cũ bằng ngưỡng vừa đủ để kết quả mới đạt yêu cầu.

Cách giữ lịch sử, chủ sở hữu thay đổi và bản bị thay thế được tham khảo từ [AWS: Best practices for using architectural decision records](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/best-practices.html). Bài này vận dụng nguyên tắc lưu vết của hồ sơ quyết định kiến trúc vào quyết định sản phẩm, không coi mẫu đó là một chuẩn bắt buộc cho mọi nhóm sản phẩm.

Phân biệt ít nhất các trạng thái sau:

- **Bản nháp:** đang tổng hợp; chưa có quyết định được xác nhận.
- **Đã chốt:** người có thẩm quyền đã chọn phương án; cần ghi bằng chứng chốt.
- **Đang thực hiện:** có công việc triển khai nhưng chưa xác minh xong kết quả.
- **Đã xác minh thực hiện:** có bằng chứng hành động và kiểm tra sau hành động.
- **Được thay thế hoặc đóng:** có quyết định mới, hoặc đã đạt điều kiện kết thúc theo dõi.

Một bản khuyến nghị có thể có kết luận rõ ràng nhưng vẫn mang trạng thái “bản nháp”. Sự rõ ràng của lập luận không thay thế cho bằng chứng phê duyệt hoặc thực thi.

### 1.3. Ngày xem lại là một cam kết có chủ sở hữu

“Xem lại sau” không đủ để điều phối. Một mục xem xét lại sử dụng được cần có:

1. Người chịu trách nhiệm đưa hồ sơ trở lại cuộc họp hoặc luồng quyết định.
2. Ngày đến hạn cụ thể sau khi được thống nhất, hoặc **mốc đề xuất đang chờ đặt ngày**.
3. Bằng chứng phải có trước lần xem lại.
4. Tín hiệu buộc phải xem sớm hơn lịch.
5. Lựa chọn mặc định nếu đến hạn mà bằng chứng vẫn thiếu.

Không có ngày lịch trong dữ liệu thì không tự điền một ngày như thể nhóm đã hẹn. Có thể ghi: “Đề xuất xem lại tại mốc bản sửa đã qua kiểm tra, trước khi mở lại thử nghiệm; ngày lịch và người chủ trì cần được đặt”. Đây là một mốc đề xuất, chưa phải cuộc hẹn đã xác nhận. Khi nhóm chốt ngày, cập nhật ngày thực tế cùng nguồn xác nhận.

## 2. Mẫu hồ sơ có thể tái sử dụng

Dùng phần tóm tắt để người đọc hiểu quyết định nhanh; dẫn tới phụ lục bằng chứng nếu phân tích dài. Các trường chưa có dữ liệu phải được ghi rõ, không lấp bằng suy đoán.

```text
HỒ SƠ QUYẾT ĐỊNH SAU PHÁT HÀNH

Mã quyết định / phiên bản:
Sản phẩm / tính năng / phạm vi phát hành:
Trạng thái hồ sơ: Bản nháp | Đã chốt | Đang thực hiện |
                  Đã xác minh thực hiện | Được thay thế/đóng
Người soạn:
Người có quyền chốt: [cần xác nhận]
Thời điểm lập / cập nhật: [điền thời điểm thực, chưa có thì ghi thiếu]
Nguồn quyết định trước và nguồn bằng chứng:

A. VẤN ĐỀ VÀ DỰ KIẾN BAN ĐẦU
- Vấn đề người dùng; bằng chứng gốc:
- Giả thuyết thay đổi hành vi/kết quả:
- Đường cơ sở trước phát hành, nếu có; nguồn và khoảng đo:
- Dự báo, mục tiêu và mức thay đổi tối thiểu có giá trị:
  [tách ba khái niệm; không có dự báo thì ghi chưa có]
- Đơn vị phân nhóm / đơn vị phân tích / mẫu số:
- Chỉ số chính, thời điểm bắt đầu đo và cửa sổ quan sát:
- Chỉ số bảo vệ và ngưỡng dừng:
- Phạm vi bắt buộc / có thể hoãn / ngoài phạm vi:
- Điều kiện đọc kết quả; giới hạn đã biết:

B. KẾT QUẢ THỰC TẾ
- Đợt thử / tập dữ liệu / thời gian theo dõi theo kế hoạch:
- Kiểm tra phân nhóm, tiếp xúc và độ đầy đủ nhật ký:
- Tử số / mẫu số / tỷ lệ từng nhóm:
- Chênh lệch, đơn vị và khoảng bất định:
- Chỉ số bảo vệ; sự cố; trạng thái đối soát:
- Điều người dùng thấy / điều hệ thống ghi nhận:
- Chênh lệch so với dự kiến; điều chưa biết:

C. LỰA CHỌN VÀ LÝ DO
- Các phương án đã cân nhắc:
- Phương án được đề xuất hoặc đã chốt:
- Lý do, lợi ích, rủi ro và đánh đổi:
- Phạm vi bị ảnh hưởng; phần giữ nguyên:
- Mức chắc chắn; điều không được suy ra từ dữ liệu:
- Người chốt / bằng chứng chốt: [chưa có thì ghi chưa có]

D. THỰC HIỆN VÀ XEM XÉT LẠI
- Công việc tiếp theo / đầu ra / vai trò phụ trách đề xuất:
- Trạng thái từng công việc và bằng chứng khi hoàn tất:
- Ngày xem xét lại: [ngày đã chốt, hoặc cần đặt]
- Mốc tương đối đề xuất và căn cứ:
- Người chịu trách nhiệm tổ chức xem lại: [cần xác nhận]
- Điều kiện xem sớm / điều kiện được thử lại hoặc mở rộng:
- Nếu đến hạn chưa đủ bằng chứng thì:
- Liên kết phiên bản quyết định tiếp theo:
```

### Cách giữ mẫu đủ gọn mà không mất căn cứ

Không cần viết cả lịch sử dự án vào một ô. Mỗi số liệu quan trọng cần có tử số, mẫu số, đơn vị, đợt thử và nơi đối chiếu. Mỗi quyết định cần một câu “chọn gì, vì sao” trước phần giải thích.

Một bảng phụ có thể lưu sự kiện vận hành theo thứ tự: đề xuất, phê duyệt, bắt đầu hành động, hoàn tất và xác minh. Trường “bằng chứng” của bước chưa diễn ra để trống có nhãn “chưa có”; không dùng dấu tích chỉ để thể hiện mong muốn hoàn thành.

## 3. Điền phần dự kiến mà không viết lại quá khứ

### 3.1. Phân biệt dự báo, mục tiêu và ngưỡng

- **Dự báo** là mức nhóm tin sẽ xảy ra, kèm căn cứ và bất định.
- **Mục tiêu** là kết quả nhóm muốn đạt.
- **Mức cải thiện tối thiểu có giá trị** là mức thay đổi đủ đáng để cân nhắc chi phí và rủi ro.
- **Ngưỡng bảo vệ** giới hạn tác động không được chấp nhận dù chỉ số chính tốt lên.

Trong tình huống Q01, dữ liệu cho biết mức cải thiện tối thiểu có giá trị là **2 điểm phần trăm**, cùng ngưỡng dừng khi tỷ lệ phiên bị văng **vượt 1%** hoặc phát hiện cấp trùng. Đây là quy ước của bài tập. Không có căn cứ để tự ghi “dự báo ban đầu là 75%” hay “mục tiêu đã được lãnh đạo duyệt”.

Tỷ lệ 70% của nhóm cũ ở đợt B là đối chứng đồng thời trong đợt B, không phải số đo trước phát hành đã được cung cấp. Nếu thiếu đường cơ sở trước phát hành, ghi rõ “chưa có trong dữ liệu tình huống”.

### 3.2. Đóng băng hợp đồng đo lường

Trước khi so kết quả, lưu ngắn gọn định nghĩa sau:

| Thành phần | Định nghĩa trong tình huống |
|---|---|
| Đơn vị chia nhóm | Tài khoản; thiết kế chia đều 50/50 |
| Đơn vị phân tích chính | Tài khoản, tối đa một lần thành công mỗi tài khoản |
| Điều kiện mẫu số | Mọi tài khoản đã phân nhóm, không chỉ tài khoản có bản ghi hiển thị |
| Chỉ số chính | Tỷ lệ tài khoản nhìn thấy xác nhận nhận thưởng trong 60 giây kể từ lúc đủ điều kiện |
| Điểm bắt đầu đo | Lúc đủ điều kiện; không đặt lại đồng hồ khi người chơi nhấn lại hoặc mở lại ứng dụng |
| Chỉ số bảo vệ | Tỷ lệ phiên bị văng và việc phát hiện cấp trùng |
| Đặc điểm phiên | Mỗi tài khoản chỉ có một phiên đủ điều kiện trong thiết kế này |

Nhiệm vụ Q01 đã hoàn thành trước khi người chơi chờ xác nhận. Không lấy thời điểm hoàn thành nhiệm vụ, thời điểm ghi sổ và thời điểm nhìn thấy xác nhận làm một mốc duy nhất. Cũng không suy ra thời gian ghi sổ từ thời gian giao diện hiển thị.

Việc một tài khoản không có bản ghi hiển thị không cho phép loại tài khoản đó khỏi mẫu số. Đổi mẫu số sau khi biết kết quả có thể chỉ giữ lại những người đi qua một bước chịu ảnh hưởng của giao diện mới, lỗi hoặc sự cố. Khi ấy kết luận không còn đại diện cho toàn bộ tài khoản đã được phân nhóm.

### 3.3. Tách bằng chứng người dùng và bằng chứng hệ thống

Bằng chứng ban đầu gồm:

- **PV01, phỏng vấn giả lập:** người chơi thấy nút còn sáng nên tưởng chưa nhận được.
- **PV02, phỏng vấn giả lập:** người chơi muốn xem số vàng đã cộng trước khi rời màn hình.
- **GD01, sổ giao dịch thử:** hai yêu cầu của P01 cùng trỏ đến quyền Q01, chỉ có một bút toán cộng 100 vàng.

PV01 và PV02 cho biết nhận thức, nhu cầu của người chơi trong tình huống phỏng vấn giả lập. GD01 cho biết một trường hợp ghi sổ thử. Không nguồn nào tự chứng minh toàn bộ hệ thống đã an toàn trên mọi tài khoản.

Để hồ sơ sau phát hành có thể truy ngược, nên lưu một đặc tả nối bằng chứng như sau. Đây là **đề xuất thiết kế nhật ký**, không phải xác nhận rằng các trường đã tồn tại:

| Trường đề xuất | Mục đích |
|---|---|
| Mã tài khoản được bảo vệ phù hợp, mùa M01 và quyền Q01 | Xác định đúng quyền nhận, tránh nhầm một người bấm nhiều lần thành nhiều quyền |
| Mã đợt thử và nhóm được gán | Kiểm tra phân nhóm và tách A khỏi B |
| Mã lần nhấn hoặc mã yêu cầu | Phân biệt các lần tương tác và yêu cầu kiểm tra lại |
| Mã liên kết xử lý | Nối yêu cầu giao diện với kết quả xử lý tương ứng |
| Mã bút toán, trạng thái và lượng vàng | Đối chiếu việc cộng thưởng bằng bằng chứng từ sổ giao dịch |
| Thời điểm đủ điều kiện, hiển thị xác nhận, lỗi hoặc văng | Tính cửa sổ 60 giây và kiểm tra đường đi của sự kiện |

Một quyền nhận có thể liên quan tới nhiều lần nhấn và nhiều yêu cầu nhưng chỉ được có một lần cấp thưởng hợp lệ trong mùa. Mã lần nhấn không được thay cho khóa quyền nhận. Nhật ký giao diện lặp không được tính thành nhiều tài khoản thành công. Chỉ thu thập trường cần thiết, phân quyền truy cập và tránh đưa dữ liệu định danh không cần thiết vào bản tóm tắt quyết định.

## 4. Từ bằng chứng tới quyết định sau phát hành

### 4.1. Kiểm tra chất lượng dữ liệu trước khi đọc hiệu quả

Đi theo chuỗi: **được phân nhóm → đi qua luồng → có sự kiện hiển thị → xác nhận đúng hạn → đối chiếu an toàn**. Với từng bước, hỏi số lượng mất ở đâu, có khác nhau giữa hai nhóm không và lỗi đo lường có thể giải thích khác biệt không.

1. Xác minh tập đủ điều kiện, quy tắc loại trừ đã định trước và tính duy nhất của tài khoản.
2. Đối chiếu tỷ lệ chia nhóm thực tế với thiết kế; tìm tài khoản đổi nhóm hoặc vào cả hai nhóm.
3. Kiểm tra phiên bản ứng dụng, điều kiện tiếp xúc và sự kiện bị thiếu/lặp theo nhóm.
4. Giữ mẫu số mọi tài khoản đã phân nhóm cho chỉ số chính; trình bày độ thiếu nhật ký riêng.
5. Kiểm tra thứ tự thời gian, cách xác định mốc đủ điều kiện và cách khử sự kiện hiển thị lặp.
6. Đối chiếu yêu cầu nhận lại với quyền nhận và sổ thưởng; xem chỉ số bảo vệ trước khi đề xuất mở rộng.

Một chênh lệch phân nhóm không tự cho biết lỗi cụ thể nằm ở đâu. Nó là lý do phải điều tra thay vì gán ngay tác động cho giao diện. Ghi điều đã quan sát và những giả thuyết cần kiểm tra ở hai trường khác nhau.

Việc kiểm tra sai lệch từ phân nhóm, thực thi tới xử lý nhật ký phù hợp với cách chẩn đoán trong [Microsoft Research: Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/). Không phải mọi chênh lệch nhỏ đều là lỗi; cần xét cả cỡ mẫu và thiết kế. Riêng A đã được dữ liệu tình huống xác định là bất thường ngay tại bước phân nhóm.

### 4.2. Đọc hiệu quả cùng mức bất định và ngưỡng bảo vệ

Nếu dữ liệu đủ điều kiện diễn giải, so sánh tỷ lệ bằng điểm phần trăm, không chỉ ghi “tăng 5%”. Ví dụ từ 70% lên 75% là tăng **5 điểm phần trăm**, tương ứng tăng tương đối khoảng 7,14% so với 70%. Hai cách nói có mẫu số khác nhau.

Khoảng tin cậy giúp diễn đạt mức bất định của ước lượng trong mô hình và thiết kế đang dùng. Nó không chữa được phân nhóm sai, thiếu nhật ký có hệ thống hay tiêu chí thay đổi sau khi xem dữ liệu. Nó cũng không thay thế ngưỡng an toàn.

Một lựa chọn tốt thường phải đồng thời thỏa ba lớp:

- Dữ liệu đủ tin cậy để hỗ trợ kết luận.
- Lợi ích có giá trị thực tiễn so với tiêu chí định trước.
- Các điều kiện an toàn và vận hành không bị vi phạm.

Nếu một ngưỡng dừng bị vượt, cần ghi rõ phương án bảo vệ người dùng và điều kiện xem lại, thay vì dùng lợi ích trung bình để che rủi ro đó.

Sơ đồ sau là **luồng xử lý hồ sơ đề xuất**, không ghi nhận việc quay lui hay thử lại đã diễn ra:

```mermaid
flowchart TD
    A["Lưu dự kiến và hợp đồng đo lường"] --> B["Kiểm tra phân nhóm và nhật ký từng đợt"]
    B --> C{"Dữ liệu đủ điều kiện diễn giải?"}
    C -->|Không, như A| D["Lưu hồ sơ điều tra riêng; chưa kết luận tác động"]
    C -->|Có| E["Đọc lợi ích cùng ngưỡng bảo vệ"]
    E --> F{"Vi phạm ngưỡng dừng?"}
    F -->|Có, như B| G["Đề xuất dừng mở rộng và quay về giao diện ổn định"]
    F -->|Không| H["Cân nhắc lợi ích, rủi ro và phương án"]
    D --> I["Ghi căn cứ, trạng thái và mốc xem lại cần xác nhận"]
    G --> I
    H --> I
    I --> J["Khi có bằng chứng mới: lập bản cập nhật; không sửa lịch sử"]
```

### 4.3. Tách thay đổi sản phẩm khỏi tiến độ dự án

DA01 cho biết đối tác giao muộn **10 ngày làm việc**. Hoạt ảnh ăn mừng và bộ lọc lịch sử có thể hoãn. Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

Vì vậy, phạm vi bàn giao có thể được đề xuất thu gọn ở phần trang trí hoặc tiện ích phụ, nhưng không được tự bỏ các thành phần bắt buộc để giữ một ngày ra mắt chưa được cung cấp. Tiến độ chậm không làm thay đổi ngưỡng văng phiên hay biến một khuyến nghị thành phê duyệt phát hành.

## 5. Sản phẩm mẫu: hai hồ sơ quyết định độc lập cho A và B

Phần này dùng dữ liệu học tập của `quyet-dinh-ra-mat`. Mã hồ sơ dưới đây là nhãn đề xuất để minh họa cách lưu, không phải mã quyết định đã được dự án ban hành. Không gộp A và B vì B dùng tập tài khoản khác và diễn ra sau khi sửa cơ chế phân nhóm, xác minh lại nhật ký.

### 5.1. Hồ sơ A: dừng diễn giải vì lệch phân nhóm

| Trường | Nội dung ghi nhận |
|---|---|
| Mã minh họa | Q01-A-data-review |
| Trạng thái | Bản nháp hồ sơ học tập |
| Dự kiến ban đầu | Chia đều 50/50 theo tài khoản |
| Kết quả thực tế | 6.000 tài khoản nhóm cũ, 4.000 nhóm mới, tức 60/40 ngay tại phân nhóm |
| Diễn biến đã có trong đề | Đợt A kết thúc khi phát hiện bất thường |
| Kết luận có thể ghi | Phân nhóm lệch thiết kế, cần điều tra trước khi diễn giải tác động |
| Điều không được ghi | “Giao diện mới gây cải thiện ở A” như một kết luận nhân quả đáng tin cậy |
| Việc tiếp theo đề xuất | Kiểm tra quy tắc chia nhóm, điều kiện ghi nhận và đường đi nhật ký; lưu bằng chứng sửa trước một đợt mới |
| Ngày xem lại | Cần đặt; đề xuất xem lại sau khi có kết quả kiểm tra phân nhóm và nhật ký, trước khi đọc hiệu quả của đợt mới |
| Chốt/thực thi | Chưa có thông tin phê duyệt hoặc bằng chứng thao tác thực tế trong hồ sơ này |

Đề cho biết B được triển khai sau khi sửa cơ chế phân nhóm và xác minh lại nhật ký. Thông tin này giải thích vì sao B là một đợt đánh giá riêng. Nó không làm cho dữ liệu A tự trở thành hợp lệ hoặc cho phép cộng chung A với B.

### 5.2. Hồ sơ B: lợi ích chính đạt nhưng vi phạm ngưỡng bảo vệ

**Tóm tắt đề xuất:** dừng mở rộng giao diện mới và quay về giao diện ổn định trong khi xác minh nguyên nhân phiên bị văng. Đây là khuyến nghị từ dữ liệu, chưa phải xác nhận đã thực hiện quay lui.

#### A. Vấn đề và dự kiến ban đầu

| Trường | Nội dung |
|---|---|
| Vấn đề | Người chơi có thể hiểu nhầm rằng chưa nhận thưởng khi máy chủ đã cấp 100 vàng cho Q01 nhưng phản hồi bị mất |
| Giả thuyết | Hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả giúp nhiều tài khoản thấy xác nhận trong 60 giây hơn |
| Dự báo định lượng trước phát hành | Chưa được cung cấp; không điền ngược bằng kết quả B |
| Đường cơ sở trước phát hành | Chưa được cung cấp; nhóm cũ B là đối chứng đồng thời |
| Mức cải thiện tối thiểu có giá trị | 2 điểm phần trăm |
| Ngưỡng dừng | Tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng |
| Phạm vi bắt buộc | Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư |
| Phần có thể hoãn theo DA01 | Hoạt ảnh ăn mừng và bộ lọc lịch sử |
| Lịch dự án | Đối tác giao muộn 10 ngày làm việc; chưa có ngày ra mắt hay ngày xem lại đã chốt |

#### B. Kết quả thực tế

Đợt B dùng hai nhóm, mỗi nhóm 5.000 tài khoản, mỗi tài khoản có một phiên đủ điều kiện. Đợt B đã đủ thời gian theo dõi theo kế hoạch của đề bài.

| Số đo ở đợt B | Nhóm cũ | Nhóm mới |
|---|---:|---:|
| Tài khoản được phân nhóm | 5.000 | 5.000 |
| Có bản ghi hiển thị | 4.950 | 4.940 |
| Xác nhận trong 60 giây | 3.500 | 3.750 |
| Tỷ lệ chính, trên toàn bộ tài khoản được phân nhóm | 70% | 75% |
| Thiếu bản ghi hiển thị | 50, tức 1% | 60, tức 1,2% |
| Phiên bị văng | 30 | 70 |
| Tỷ lệ phiên bị văng | 0,6% | 1,4% |

Không dùng 4.950 và 4.940 làm mẫu số thay thế cho 5.000. Nếu chỉ lấy người có bản ghi hiển thị, tỷ lệ lần lượt khoảng 70,71% và 75,91%; đó là tỷ lệ có điều kiện trên tập đã có nhật ký hiển thị, không phải chỉ số chính đã định nghĩa. Sự khác biệt về mất nhật ký cũng là việc cần kiểm tra, không phải cơ hội chọn mẫu số đẹp hơn.

**Tính chênh lệch chính:**

```text
p_mới = 3.750 / 5.000 = 0,75
p_cũ  = 3.500 / 5.000 = 0,70
Chênh lệch = 0,75 - 0,70 = 0,05 = 5 điểm phần trăm

SE xấp xỉ = căn bậc hai của:
  [0,75 × (1 - 0,75) / 5.000] + [0,70 × (1 - 0,70) / 5.000]
          ≈ 0,00892

Khoảng tin cậy 95% xấp xỉ:
  0,05 ± 1,96 × 0,00892
  ≈ [0,0325; 0,0675]
  ≈ [3,25; 6,75] điểm phần trăm
```

Đây là xấp xỉ cho chênh lệch hai tỷ lệ độc lập. Cách tính dựa trên hai nhóm độc lập theo tài khoản; không coi các lần nhấn lặp là quan sát độc lập. Theo dữ liệu B, toàn bộ khoảng xấp xỉ nằm trên mức cải thiện tối thiểu 2 điểm phần trăm. Điều đó hỗ trợ lợi ích về **khả năng nhìn thấy xác nhận đúng hạn**, không chứng minh giao diện mới làm tăng số quyền nhận hoặc số vàng được cấp đúng.

Công thức trên là khoảng Wald, được mô tả tại [NIST Dataplot: Difference of Proportions Confidence Interval](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm). Đây không phải công thức chính xác cho mọi cỡ mẫu; với mẫu nhỏ hoặc tỷ lệ sát 0 hay 1, cần xem phương pháp phù hợp hơn. Trong bài, hai nhóm lớn và số thành công/thất bại đều nhiều nên dùng xấp xỉ để đối chiếu với kết quả tình huống.

**Kiểm tra bảo vệ:**

```text
Nhóm cũ: 30 / 5.000 = 0,6% phiên bị văng
Nhóm mới: 70 / 5.000 = 1,4% phiên bị văng
Chênh lệch: +0,8 điểm phần trăm
Nhóm mới vượt ngưỡng dừng 1% của bài tập.
```

Hai đợt đều không phát hiện cấp trùng. Cách ghi chính xác là “không phát hiện trong phạm vi theo dõi được cung cấp”, không phải “chắc chắn không thể cấp trùng”. Không có dữ liệu chẩn đoán đủ để khẳng định giao diện hoặc một thành phần kỹ thuật cụ thể là nguyên nhân gây văng.

#### C. Lựa chọn và đánh đổi

| Phương án | Đánh giá trong bản nháp |
|---|---|
| Mở rộng ngay giao diện mới | Không đề xuất: ngưỡng văng phiên đã bị vượt dù chỉ số chính tăng |
| Giữ nguyên đợt B để chờ chỉ số đẹp hơn | Không đề xuất: B đã đủ thời gian theo dõi, việc chờ không xóa vi phạm ngưỡng dừng |
| Dừng mở rộng, quay về giao diện ổn định, xác minh nguyên nhân và chuẩn bị thử lại | Phương án đề xuất theo quy tắc bài tập |

Quay về giao diện ổn định ở đây nói về trải nghiệm nhận thưởng; không có nghĩa xóa bút toán, cấp lại 100 vàng hoặc đặt lại quyền Q01. Cần bảo toàn nguyên tắc một tài khoản chỉ nhận Q01 một lần trong mùa và khả năng đối soát khi xử lý các yêu cầu đang chờ.

Phạm vi có thể bàn giao cho nhóm dự án là hồ sơ quyết định bản nháp, kết quả phân tích B, danh sách phần có thể hoãn, yêu cầu kiểm tra bản sửa và bộ tiêu chí nghiệm thu. Không ghi “đã bàn giao tính năng sẵn sàng ra mắt” khi chưa có bằng chứng nghiệm thu và quyết định phát hành.

#### D. Thực hiện và ngày xem lại

Tất cả vai trò dưới đây là đề xuất phân công, cần nhóm xác nhận. Bảng không ghi nhận bất kỳ công việc nào đã hoàn thành ngoài những dữ kiện đề bài nêu.

| Việc tiếp theo | Vai trò phụ trách đề xuất | Bằng chứng cần có | Trạng thái trong hồ sơ |
|---|---|---|---|
| Chốt khuyến nghị dừng mở rộng/quay về giao diện ổn định | Người có quyền quyết định phát hành, cùng PM | Quyết định được ghi nhận, phạm vi và người chốt | Chờ chốt |
| Lập và thực hiện phương án quay lui an toàn | Nhóm kỹ thuật và vận hành | Cấu hình/phiên bản áp dụng, kiểm tra luồng chờ và số dư sau thay đổi | Đề xuất, chưa xác minh thực hiện |
| Điều tra văng phiên và kiểm tra bản sửa | Nhóm kỹ thuật | Bằng chứng tái hiện, bản sửa và kết quả kiểm tra | Cần thực hiện |
| Kiểm tra bốn luồng nhận thưởng, liên kết sự kiện và sổ thưởng | QA phối hợp kỹ thuật | Kết quả kiểm tra có nguồn truy vết | Cần thực hiện |
| Chuẩn bị thiết kế thử nghiệm mới | PM, phân tích dữ liệu và kỹ thuật | Quy tắc phân nhóm, đo lường, ngưỡng và kế hoạch theo dõi đã thống nhất | Chưa mở lại thử nghiệm |

**Ngày xem xét lại:** chưa có ngày lịch; cần đặt cùng người chịu trách nhiệm. **Mốc đề xuất:** sau khi có bằng chứng bản sửa và bộ kiểm tra luồng nhận lại/sổ thưởng, trước khi mở lại thử nghiệm. Nếu tới mốc xem xét mà bằng chứng chưa đủ, đề xuất tiếp tục dùng giao diện ổn định và không mở rộng giao diện mới.

**Điều kiện xem sớm:** có báo cáo mới về cấp trùng, sai số dư, không lấy lại được kết quả hoặc dấu hiệu mất khả năng quan sát sự cố. Đây là các tín hiệu đề xuất cho hồ sơ theo dõi, không phải sự cố đã xảy ra trong dữ liệu.

**Điều kiện đề xuất để mở lại:** xác minh được bản sửa; kiểm tra thành công các luồng nhận thưởng và nhận lại; đối soát sổ thưởng; kiểm tra tính nhất quán phân nhóm và nhật ký; thống nhất lại kế hoạch theo dõi cùng quy tắc dừng trước khi chạy. Đợt thử mới phải được lưu riêng. Chỉ cân nhắc mở rộng khi kết quả đợt mới đáp ứng cả lợi ích tối thiểu và các ngưỡng bảo vệ, không mở rộng chỉ vì đã đến ngày xem lại.

### 5.3. Bản nháp gửi nhóm dự án

> **Bản nháp, chưa gửi và chưa được phê duyệt.**
>
> Chào nhóm, đề xuất dừng mở rộng giao diện nhận thưởng mới và quay về giao diện ổn định trong khi xác minh nguyên nhân phiên bị văng. Ở đợt B, tỷ lệ tài khoản thấy xác nhận trong 60 giây tăng từ 70% lên 75%, chênh 5 điểm phần trăm, khoảng tin cậy 95% xấp xỉ 3,25 đến 6,75 điểm. Tuy nhiên, tỷ lệ phiên bị văng của nhóm mới là 1,4%, vượt ngưỡng dừng 1%. Hai đợt không phát hiện cấp trùng trong dữ liệu được cung cấp.
>
> Đợt A lệch phân nhóm 60/40 so với thiết kế 50/50 nên không dùng để kết luận tác động và không gộp với B. Theo DA01, hoạt ảnh ăn mừng và bộ lọc lịch sử có thể hoãn; kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư vẫn là phạm vi bắt buộc trước ra mắt.
>
> Phạm vi đề xuất bàn giao hiện tại gồm hồ sơ phân tích, phạm vi thu gọn và bộ tiêu chí kiểm tra bản sửa. Đề xuất chỉ xem xét mở lại thử nghiệm sau khi xác minh bản sửa, luồng nhận lại và sổ thưởng. Mốc xem lại đề xuất là sau các kiểm tra này, trước thử nghiệm mới; ngày lịch, người chủ trì và người chốt cần được xác nhận. Chưa có bằng chứng quay lui hoặc phê duyệt phát hành trong hồ sơ này.

### 5.4. Vì sao hồ sơ được thiết kế như vậy?

1. **Tách hồ sơ A và B theo chất lượng bằng chứng.** A cần điều tra phân nhóm; B hỗ trợ đọc lợi ích nhưng vi phạm bảo vệ. Hai nguyên nhân dẫn tới hai hành động tiếp nối khác nhau, dù cùng không cho phép mở rộng ngay.
2. **Đặt lợi ích cạnh ngưỡng bảo vệ.** Cặp 70%/75% và 0,6%/1,4% khiến người chốt nhìn thấy đánh đổi, thay vì chỉ đọc câu “tăng 5 điểm phần trăm”.
3. **Tách trạng thái lập luận khỏi thực thi.** Khuyến nghị có căn cứ vẫn là bản nháp; chỉ nâng trạng thái khi có bằng chứng chốt, thao tác và xác minh tương ứng. Nhờ vậy người nhận không tưởng rủi ro đã được xử lý.
4. **Gắn mốc xem lại với bằng chứng.** Mốc bản sửa, luồng nhận lại và sổ thưởng giúp cuộc xem lại có nội dung quyết định. Ngày lịch và vai trò chưa xác nhận phải giữ nhãn đó, không được lấp cho đủ ô.

**Nhánh ngoại lệ:** nếu tới mốc đề xuất mà chỉ có video giao diện, chưa có đối soát sổ thưởng hoặc kết quả kiểm tra bản sửa, hồ sơ vẫn thiếu điều kiện để đề xuất mở lại thử nghiệm. Ghi rõ từng bằng chứng còn thiếu, đề xuất tiếp tục giao diện ổn định và đặt lại mốc cùng người chịu trách nhiệm cần xác nhận; không tự ghi “UAT đạt” hay “đã mở lại”. Ngay cả khi sau này có bằng chứng đủ để thử lại, việc mở rộng vẫn cần kết quả của đợt mới đáp ứng cả lợi ích và bảo vệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi kết quả B vào ô dự báo ban đầu | Xóa dấu vết học hỏi và tạo cảm giác dự báo luôn đúng | Giữ ô dự báo là chưa có; lưu kết quả ở phần quan sát |
| Gộp A và B để tăng cỡ mẫu | Trộn đợt phân nhóm bất thường với đợt đã sửa và tập tài khoản khác | Lưu hai mã đợt, hai hồ sơ, chỉ dẫn chiếu quan hệ |
| Chỉ dùng người có bản ghi hiển thị | Thay đổi mẫu số bằng một bước sau phân nhóm có thể chịu ảnh hưởng của sản phẩm | Dùng mọi tài khoản được phân nhóm; báo độ thiếu nhật ký riêng |
| Chỉ nhấn mạnh khoảng tin cậy của chỉ số chính | Che mất vi phạm ngưỡng bảo vệ | Đặt kết quả lợi ích và bảo vệ cạnh nhau trước kết luận |
| Viết “không có cấp trùng” như bảo đảm tuyệt đối | Vượt quá phạm vi quan sát được cung cấp | Ghi “không phát hiện cấp trùng” và phạm vi theo dõi |
| Đồng nhất lần nhấn với quyền nhận | Có thể đếm thừa tương tác và diễn giải sai việc cấp thưởng | Dùng mã tương tác riêng, nối về cùng quyền tài khoản/mùa/Q01 |
| Ghi “đã rollback” khi mới đề xuất | Người đọc tưởng rủi ro đã được xử lý | Tách đề xuất, phê duyệt, thực hiện và xác minh |
| Ghi “xem lại khi rảnh” | Không ai biết lúc nào phải quay lại quyết định | Có chủ sở hữu, ngày cần đặt hoặc ngày đã chốt, điều kiện và phương án mặc định |
| Dùng UAT dự kiến làm bằng chứng phát hành | Biến kế hoạch thành kết quả, bỏ qua đo lường sau triển khai | Giữ cột kỳ vọng riêng với cột quan sát và nguồn chứng minh |
| Tự hạ ngưỡng bảo vệ sau khi xem kết quả | Làm mất ý nghĩa của điều kiện dừng định trước | Giữ ngưỡng cũ trong hồ sơ; thay đổi cho tương lai phải có quyết định mới và căn cứ |

## Bài thực hành

Các bài dùng dữ liệu học tập đã cung cấp; mỗi bài có đầu ra riêng, không phụ thuộc việc hoàn thành bài trước. Không gửi bản nháp ra ngoài hoặc chạy UAT thật.

### Bài 1. Phân loại ô thông tin và trạng thái

**Đầu vào:** hồ sơ Q01 có năm ghi chú: (a) mức cải thiện tối thiểu 2 điểm phần trăm; (b) B đạt 3.750/5.000 ở nhóm mới; (c) dự báo định lượng trước phát hành chưa được cung cấp; (d) đề xuất quay về giao diện ổn định; (e) người có quyền chốt chưa được xác nhận. Chưa có bằng chứng chốt hoặc thực thi.

**Đầu ra:** lập bảng năm hàng với cột “dự kiến / quan sát / đề xuất / thông tin thiếu”, vị trí lưu trong mẫu và cách viết không vượt chứng cứ. Kết luận trạng thái hồ sơ hiện tại, nêu bằng chứng phải bổ sung trước khi gọi là “đã xác minh thực hiện”.

### Bài 2. Lập thẻ điều tra A

**Đầu vào:** A thiết kế 50/50, thực tế cũ 6.000 và mới 4.000 tài khoản; có bản ghi hiển thị tương ứng 5.900 và 3.900. Đợt A đã kết thúc khi phát hiện bất thường; chưa có dữ liệu từng tài khoản hoặc chẩn đoán nguyên nhân.

**Đầu ra:** một thẻ điều tra gồm tỷ lệ phân nhóm, tỷ lệ thiếu bản ghi từng nhóm, ít nhất ba phép kiểm tra tiếp nối với bằng chứng cần thu và một câu giới hạn kết luận. Không ước lượng tác động nhân quả ở A, không cộng B vào mẫu.

### Bài 3. Sửa bản tóm tắt quyết định B

**Đầu vào:** dùng số liệu B ở mục 5.2. Một người viết: “B tăng 5%, mẫu số 4.950 và 4.940; không có cấp trùng nên có thể mở rộng. Đã quay lui và nhóm đã hẹn ngày xem lại.” Không có bằng chứng thực thi, lịch hẹn hay phê duyệt bổ sung.

**Đầu ra:** thay bằng bản tóm tắt 120–180 từ kèm phép tính tỷ lệ, chênh lệch, khoảng tin cậy 95% xấp xỉ và tỷ lệ văng. Ghi rõ khuyến nghị dùng giao diện nào, phạm vi DA01 có thể hoãn và điều kiện xem lại. Đừng chọn lại mẫu số hay chờ thêm B để xóa vi phạm bảo vệ.

### Bài 4. Project: ghi nhận UAT mô phỏng mà không biến thành kết quả thật

Bạn đóng vai PM của dự án Hành Trình Sao. Dùng hồ sơ B để chuẩn bị một mục tiếp nối cho quyết định sau phát hành, nhưng **chỉ thiết kế UAT mô phỏng**, chưa thực hiện kiểm tra. UAT là kiểm thử chấp nhận theo góc nhìn người dùng. Kết quả UAT giúp kiểm tra luồng đáp ứng yêu cầu; nó không thay cho thử nghiệm ngẫu nhiên về tác động sản phẩm hoặc chỉ số văng phiên khi mở rộng.

Dữ kiện cần giữ: máy chủ đã cấp 100 vàng cho quyền Q01 nhưng có thể mất phản hồi; một tài khoản chỉ nhận Q01 một lần trong mùa M01. Người chơi cần biết trạng thái và lấy lại kết quả. Hoạt ảnh ăn mừng và bộ lọc lịch sử có thể hoãn; ba thành phần bắt buộc nêu ở DA01 phải có trước ra mắt.

Hãy nộp ba đầu ra:

1. Một hồ sơ quyết định bản nháp, dẫn chiếu A là vấn đề chất lượng phân nhóm và B là vi phạm ngưỡng bảo vệ; không gộp dữ liệu.
2. Kế hoạch UAT mô phỏng có bốn trường hợp bên dưới. Tách kỳ vọng khỏi quan sát, tách bằng chứng giao diện khỏi bằng chứng ghi sổ.
3. Mục “ngày xem lại” chưa có ngày lịch nhưng có mốc đề xuất, vai trò chủ trì cần xác nhận, bằng chứng cần mang tới và lựa chọn nếu chưa đủ bằng chứng.

Không tự viết kết quả “đạt”, mã bút toán thực, người phê duyệt hoặc ngày đã hẹn. Nếu tự bổ sung một giả định phục vụ thiết kế kiểm tra, ghi rõ đó là giả định cần xác nhận.

| Ca UAT mô phỏng | Điều kiện/tác vụ dự kiến | Kỳ vọng phía người chơi | Bằng chứng hệ thống cần kiểm tra | Kết quả thực tế |
|---|---|---|---|---|
| Thành công | Tài khoản thử đủ quyền Q01, yêu cầu được xử lý và phản hồi tới giao diện | Thấy xác nhận và thông tin số vàng đã cộng phù hợp | Quyền nhận đúng tài khoản/mùa, một lần cấp 100 vàng, thông tin số dư đối chiếu được | Chưa chạy |
| Mất phản hồi | Tạo tình huống phản hồi bị mất sau khi máy chủ đã ghi thưởng | Thấy trạng thái đang kiểm tra; có thể lấy lại kết quả thay vì hiểu rằng phải nhận một phần thưởng mới | Kết quả lấy lại trỏ cùng quyền và bút toán, không cấp thêm | Chưa chạy |
| Nhấn lại | Có nhiều lần nhấn hoặc yêu cầu cho cùng quyền Q01 | Trạng thái nhất quán, không tạo kỳ vọng nhận nhiều lần | Mã lần nhấn khác nhau nhưng cùng quyền; chỉ một lần cấp thưởng hợp lệ | Chưa chạy |
| Mở lại ứng dụng | Rời và mở lại ứng dụng khi cần khôi phục kết quả | Có thể lấy lại trạng thái/kết quả đúng, không buộc nhận lại một quyền mới | Đối soát được quyền, bút toán và số dư; không cộng lần hai | Chưa chạy |

Mỗi ca cần bổ sung người thực hiện, môi trường/bản sửa được thử và nơi lưu bằng chứng khi thực sự chạy. Nếu đo lại chỉ số 60 giây, phải giữ mốc đủ điều kiện ban đầu; thao tác mở lại ứng dụng không tạo một cửa sổ 60 giây mới cho cùng quan sát.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

### Đáp án Bài 1

| Ghi chú | Phân loại | Vị trí và cách ghi |
|---|---|---|
| a | Dự kiến: tiêu chí giá trị | Phần A: mức cải thiện tối thiểu 2 điểm phần trăm; không đổi tên thành dự báo |
| b | Quan sát | Phần B: 3.750/5.000 = 75%, nhóm mới đợt B, xác nhận trong 60 giây |
| c | Thông tin thiếu | Phần A: chưa có dự báo định lượng trước phát hành; không điền 75% ngược vào đây |
| d | Đề xuất | Phần C: khuyến nghị quay về giao diện ổn định, chưa xác minh thực hiện |
| e | Thông tin thiếu | Trường người chốt: cần xác nhận; không tự đặt một người phê duyệt |

Hồ sơ là **bản nháp**, vì dữ liệu và lập luận không thay cho việc chốt. Muốn ghi “đã xác minh thực hiện”, cần bằng chứng người có thẩm quyền chốt, phạm vi/phiên bản thực sự áp dụng và kiểm tra sau hành động, bao gồm luồng chờ và đối soát số dư. Chỉ một thông báo “sẽ làm” không đủ.

### Đáp án Bài 2

- Phân nhóm: tổng 10.000; nhóm cũ 60%, mới 40%, lệch so với 50/50 ngay trước bước hiển thị.
- Thiếu bản ghi: cũ `(6.000 − 5.900)/6.000 ≈ 1,67%`; mới `(4.000 − 3.900)/4.000 = 2,5%`. Mỗi nhóm cùng thiếu 100 bản ghi nhưng tỷ lệ khác nhau vì mẫu số khác nhau.
- Kiểm tra quy tắc gán nhóm và phiên bản cấu hình, đối chiếu bằng bản cấu hình cùng dấu thời gian và bản ghi phân nhóm khi có; chưa kết luận đã tìm thấy lỗi cấu hình.
- Kiểm tra tính duy nhất và ổn định nhóm theo tài khoản, bằng bảng đối chiếu mã tài khoản được bảo vệ phù hợp, đợt và nhóm; tìm tài khoản đổi nhóm hoặc xuất hiện hai nhóm.
- Kiểm tra đường đi nhật ký từ phân nhóm tới hiển thị, bằng đối chiếu sự kiện thiếu/lặp theo nhóm, phiên bản ứng dụng và mã liên kết; không chỉ giữ những người có đủ sự kiện.

Câu kết phù hợp: “A chưa đủ điều kiện diễn giải tác động giao diện; cần điều tra sai lệch phân nhóm và nhật ký, lưu hồ sơ riêng, không gộp với B”. Các phép kiểm tra là đề xuất cần thực hiện, không phải kết quả chẩn đoán đã có.

### Đáp án Bài 3

Phép tính đối chiếu:

| Đại lượng | Kết quả |
|---|---|
| Tỷ lệ chính cũ / mới | 3.500/5.000 = 70%; 3.750/5.000 = 75% |
| Chênh lệch mới trừ cũ | 5 điểm phần trăm; không phải tăng tương đối 5% |
| SE và khoảng 95% Wald | SE ≈ 0,00892; 0,05 ± 1,96 × SE, tức khoảng 3,25–6,75 điểm phần trăm |
| Phiên bị văng cũ / mới | 30/5.000 = 0,6%; 70/5.000 = 1,4% |

Bản tóm tắt gợi ý:

> Đề xuất dừng mở rộng giao diện mới và quay về giao diện ổn định. Đợt B có tỷ lệ thấy xác nhận trong 60 giây tăng từ 70% lên 75%, chênh 5 điểm phần trăm; khoảng tin cậy 95% xấp xỉ 3,25–6,75 điểm. Mẫu số là toàn bộ 5.000 tài khoản mỗi nhóm. Tuy nhiên, tỷ lệ phiên bị văng tăng từ 0,6% lên 1,4%, vượt ngưỡng dừng 1%. Không phát hiện cấp trùng trong dữ liệu được cung cấp, không phải bảo đảm tuyệt đối. Theo DA01, có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử; giữ kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư. Chưa có bằng chứng quay lui hoặc phê duyệt. Ngày xem lại cần đặt, người chủ trì cần xác nhận; đề xuất xem lại sau khi kiểm tra bản sửa, luồng nhận lại và sổ thưởng, trước thử nghiệm mới. Nếu thiếu bằng chứng, tiếp tục giao diện ổn định.

Không dùng mẫu số có nhật ký hiển thị vì đó là một tập sau phân nhóm. Không chờ B kéo dài để thay đổi kết luận vì B đã đủ thời gian theo dõi và vi phạm ngưỡng đã được xác định.

### Đáp án Bài 4

**Đầu ra 1, hồ sơ quyết định:** giữ nhãn bản nháp; dẫn A về hồ sơ điều tra 60/40, dẫn B về lợi ích +5 điểm phần trăm nhưng văng 1,4% vượt 1%. Khuyến nghị dừng mở rộng/quay về giao diện ổn định; chưa có người chốt hoặc bằng chứng thực thi. Dự báo ban đầu vẫn là chưa được cung cấp. Phạm vi bắt buộc là kiểm tra quyền, trạng thái và đối soát; phần có thể hoãn giữ đúng DA01. Không đánh dấu tính năng đã sẵn sàng phát hành.

**Đầu ra 2, bộ tiêu chí chấp nhận đề xuất:** bảng này mô tả kết quả *mong đợi*, không phải một lần chạy UAT đã hoàn tất.

| Ca | Given–When–Then phía người dùng | Kiểm chứng ghi sổ phải đi kèm | Quan sát / bằng chứng đã thu |
|---|---|---|---|
| Thành công | Given tài khoản thử đủ quyền Q01 mùa M01; When xử lý nhận và phản hồi tới giao diện; Then thấy xác nhận cộng 100 vàng phù hợp | Quyền đúng tài khoản/mùa/Q01, một lần cấp, số dư đối chiếu được | Chưa chạy / chưa có |
| Mất phản hồi | Given đã ghi thưởng nhưng phản hồi bị mất; When người chơi lấy lại kết quả; Then thấy trạng thái kiểm tra rồi kết quả của quyền cũ | Nối về cùng quyền và bút toán, không cấp thêm 100 vàng | Chưa chạy / chưa có |
| Nhấn lại | Given cùng một quyền; When có nhiều lần nhấn; Then trạng thái nhất quán, không hứa nhiều phần thưởng | Mỗi lần nhấn có thể có mã khác nhau nhưng cùng quyền và chỉ một lần cấp hợp lệ | Chưa chạy / chưa có |
| Mở lại ứng dụng | Given cần khôi phục kết quả; When rời rồi mở lại; Then lấy lại được kết quả đúng mà không nhận một quyền mới | Đối chiếu cùng quyền, bút toán và số dư; không cộng lần hai | Chưa chạy / chưa có |

Đề xuất nối mã sự kiện giao diện/lần nhấn → mã liên kết xử lý → quyền theo tài khoản, M01, Q01 → bút toán và số dư. Các trường này là thiết kế cần xác nhận, không phải dữ liệu nhật ký đã tồn tại. Video hoặc sự kiện hiển thị chứng minh điều người chơi thấy; bằng chứng ghi sổ chứng minh cấp thưởng. Không suy bút toán chỉ từ video. Ghi môi trường/bản sửa, người thực hiện và nơi lưu bằng chứng là “cần xác nhận/chưa có” tới khi thực sự chuẩn bị và chạy; giữ mốc đủ điều kiện ban đầu nếu đo lại 60 giây.

**Đầu ra 3, xem lại:** “Cần đặt ngày và xác nhận người chủ trì; đề xuất PM điều phối xem lại khi có kết quả kiểm tra bản sửa, bốn luồng nhận thưởng và đối soát sổ thưởng, trước khi mở lại thử nghiệm. Nếu chưa đủ bằng chứng, tiếp tục giao diện ổn định và giữ trạng thái chưa mở rộng.” Đây là phân công và mốc đề xuất, chưa phải cuộc hẹn đã chốt.

**Tự đối chiếu Project:**

Một bài làm tốt phải chỉ ra được:

- A không hỗ trợ diễn giải hiệu quả đáng tin cậy khi phân nhóm lệch thiết kế; cần hồ sơ điều tra riêng.
- B có mức tăng chính 5 điểm phần trăm nhưng nhóm mới bị văng 1,4%, vượt 1%; khuyến nghị là dừng mở rộng, quay về giao diện ổn định và xác minh nguyên nhân.
- Kết quả B không chứng minh số vàng được cấp đúng trên mọi tài khoản; dữ liệu hiển thị và sổ thưởng cần bằng chứng khác nhau.
- Cả bốn ca UAT đều có kỳ vọng rõ, nhưng kết quả vẫn là “chưa chạy”. Kế hoạch kiểm tra không được dùng làm bằng chứng đã sửa xong.
- Việc mở lại thử nghiệm và mở rộng sản phẩm là hai quyết định khác nhau. Qua UAT mô phỏng về mặt thiết kế không tự cho phép bước nào trong hai bước đó.
- Ngày xem lại chưa được cung cấp nên phải là “cần đặt” cùng mốc tương đối đề xuất. Không ghi một ngày giả hoặc một người duyệt giả để hồ sơ trông hoàn chỉnh.

Một câu xem lại phù hợp là: “Cần đặt ngày và xác nhận người chủ trì; đề xuất xem lại khi có kết quả kiểm tra bản sửa, bốn luồng nhận thưởng và đối soát sổ thưởng, trước khi mở lại thử nghiệm. Nếu chưa đủ bằng chứng, tiếp tục giao diện ổn định và giữ trạng thái chưa mở rộng”.

</details>

## Câu hỏi tự kiểm tra

1. Hồ sơ quyết định khác ghi chú phát hành liệt kê tính năng ở điểm nào?
2. Mức cải thiện tối thiểu có giá trị khác dự báo ban đầu ra sao? Có thể suy dự báo từ nhóm đối chứng không?
3. Vì sao “không phát hiện cấp trùng” không đồng nghĩa “không thể cấp trùng”?
4. Khoảng tin cậy rất hẹp có khắc phục được sai lệch phân nhóm không? Vì sao?
5. Trong một đợt tương lai giả định, tỷ lệ văng đúng 1% và chưa phát hiện cấp trùng. Quy tắc “vượt 1%” có tự buộc dừng không, và có tự cho phép mở rộng không?
6. Nếu sau này cả bốn ca UAT chạy đạt, tại sao vẫn không thể dùng riêng UAT để tuyên bố giao diện mới tạo tác động sản phẩm an toàn khi mở rộng?

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Ghi chú phát hành chủ yếu nói thay đổi gì. Hồ sơ quyết định giữ kỳ vọng trước đó, quan sát cùng giới hạn, phương án/đánh đổi, trạng thái chốt và lần xem lại, nhờ đó người đến sau đánh giá lại được lý do chọn phương án.
2. Mức tối thiểu là tiêu chí cân nhắc giá trị; dự báo là ước lượng điều nhóm tin sẽ xảy ra trước khi xem kết quả. Nhóm đối chứng B là quan sát đồng thời, không cung cấp một dự báo lịch sử bị thiếu.
3. Việc không phát hiện phụ thuộc phạm vi theo dõi và chất lượng quan sát. Muốn đánh giá một trường hợp cấp thưởng phải đối chiếu quyền, bút toán và số dư; không biến việc chưa thấy sự cố thành bảo đảm trên mọi tài khoản.
4. Không. Khoảng tin cậy mô tả bất định trong mô hình/thủ tục ước lượng, không loại bỏ sai lệch hệ thống do phân nhóm hoặc chọn mẫu. Một ước lượng sai lệch vẫn có thể rất chính xác về mặt số học; cần điều tra chất lượng dữ liệu trước.
5. Đúng 1% chưa vượt 1%, nên riêng điều kiện đó không bị kích hoạt. Nhưng không vi phạm một ngưỡng không đồng nghĩa đủ điều kiện mở rộng: còn phải kiểm tra dữ liệu, lợi ích tối thiểu, các bảo vệ khác và thẩm quyền chốt. Đây chỉ là tình huống biên giả định, không sửa số 1,4% của B.
6. UAT kiểm tra các luồng được chọn có đáp ứng yêu cầu trong môi trường được thử. Nó không ước lượng tác động trên tập tài khoản ngẫu nhiên hoặc tỷ lệ văng khi mở rộng; vẫn cần bằng chứng bản sửa, đối soát và thử nghiệm mới theo kế hoạch, lưu riêng khỏi A/B cũ.

</details>

## Checklist nghiệm thu

- [ ] Ghi vấn đề người dùng và gắn đúng PV01/PV02 là phỏng vấn giả lập, GD01 là sổ giao dịch thử.
- [ ] Tách dự báo, mục tiêu và ngưỡng; đánh dấu dự báo/đường cơ sở trước phát hành là chưa có nếu nguồn chưa cung cấp.
- [ ] Ghi tài khoản là đơn vị phân nhóm/phân tích, mẫu số toàn bộ tài khoản đã phân nhóm, mốc đủ điều kiện và cửa sổ 60 giây.
- [ ] Lưu A/B bằng hai hồ sơ độc lập; A có cảnh báo 60/40, B có tử số, mẫu số, tỷ lệ và khoảng xấp xỉ tái tính được.
- [ ] Đặt lợi ích +5 điểm phần trăm của B cạnh tỷ lệ văng 1,4% vượt 1%; không khẳng định nguyên nhân văng chưa được xác minh.
- [ ] Ghi “không phát hiện cấp trùng” trong phạm vi dữ liệu; có thiết kế nối lần nhấn với quyền và sổ thưởng, không đồng nhất chúng.
- [ ] Phân biệt bản nháp, đã chốt và đã xác minh thực hiện; từng trạng thái sau có nguồn bằng chứng hoặc giữ nhãn chưa có.
- [ ] Giữ đủ ba thành phần bắt buộc của DA01 và chỉ đánh dấu hoạt ảnh/bộ lọc là có thể hoãn; không tự gắn ngày ra mắt.
- [ ] Có mục xem lại nêu ngày cần đặt hoặc ngày đã xác nhận, vai trò chủ trì, mốc đề xuất, bằng chứng, tín hiệu xem sớm và phương án khi thiếu.
- [ ] Kế hoạch Project có đủ bốn ca UAT, kỳ vọng riêng với quan sát; các ca chưa thực hiện đều ghi “chưa chạy”.
- [ ] Có mã/phiên bản và dấu vết cập nhật; không ghi đè dự báo, ngưỡng hoặc xóa hồ sơ bị thay thế.
- [ ] Bản chia sẻ chỉ chứa thông tin cần thiết, đã phân quyền bằng chứng và không đưa định danh tài khoản thật không cần thiết vào bản tóm tắt.

## Tổng kết

Giá trị của mẫu không nằm ở số ô được điền kín. Nó nằm ở việc giữ được chuỗi **dự kiến ban đầu → quan sát có giới hạn → lựa chọn có căn cứ → lần xem xét tiếp theo**, đồng thời cho người đọc biết chính xác điều gì đã xảy ra và điều gì mới chỉ đang được đề xuất.

## Tài liệu tham khảo

1. [AWS Prescriptive Guidance: FAQ about architectural decision records](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/faq.html)  
   Tra cứu cấu trúc bối cảnh, quyết định, hệ quả, trạng thái và lịch sử thay đổi. Bài vận dụng vào hồ sơ quyết định sản phẩm, không coi ADR là mẫu bắt buộc của quản lý sản phẩm.
2. [AWS Prescriptive Guidance: Best practices for using architectural decision records](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/best-practices.html)  
   Tra cứu chủ sở hữu, lưu bản bị thay thế và tổ chức xem lại; hỗ trợ giữ lịch sử thay vì sửa lại dự kiến ban đầu.
3. [Microsoft Research: Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/)  
   Tra cứu sai lệch phân nhóm, nguồn sai lệch qua các bước và lý do phải kiểm tra dữ liệu trước khi quyết định triển khai.
4. [NIST Dataplot: Difference of Proportions Confidence Interval](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm)  
   Tra cứu công thức Wald cho chênh lệch hai tỷ lệ, giới hạn của xấp xỉ và các phương pháp thay thế khi lưu mức bất định trong hồ sơ.
