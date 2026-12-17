# Phân tích giữ chân, giới thiệu tự nhiên và mức sẵn sàng trả tiền

> **Trọng tâm bài học:** Phân tích ba tín hiệu giữ chân, giới thiệu tự nhiên và trả tiền để chọn phân khúc và bước kiểm chứng tiếp theo cho MVP. **Nguyên tắc cốt lõi:** Mọi kết luận phải giữ rõ hành vi giá trị, mẫu số, cửa sổ quan sát và nguồn dữ liệu; không ghép các mẫu độc lập hoặc dùng một chỉ số đẹp để tuyên bố đã đạt PMF.

## Mục tiêu học tập

- Phân biệt giữ chân theo đăng ký, theo kích hoạt và theo cửa sổ tuổi tài khoản.
- Tính tỷ lệ giữ chân, đóng góp kích hoạt từ giới thiệu và tiền thu sau hoàn tiền với mẫu số nhất quán.
- Phát hiện dữ liệu chưa đủ tuổi quan sát, gán nguồn trùng lặp và chi phí hỗ trợ bị bỏ sót.
- Phân biệt ý định giới thiệu, cam kết mua và hành vi nhận giá trị hoặc gia hạn đã xảy ra.
- Thiết kế một ghi nhớ quyết định có phạm vi bằng chứng, tiêu chí kiểm chứng và nhánh xử lý ngoại lệ.

Một MVP có nhiều người đăng ký vẫn có thể chưa giải quyết được vấn đề đủ quan trọng. Để quyết định nên hoàn thiện sản phẩm, thu hẹp phân khúc hay mở rộng phân phối, người quản lý sản phẩm cần theo dõi ba loại bằng chứng khác nhau:

- **Giữ chân:** người dùng có quay lại để nhận giá trị khi nhu cầu xuất hiện lần nữa không?
- **Giới thiệu tự nhiên:** người đã trải nghiệm có chủ động đưa người phù hợp khác đến không, khi không được trả thưởng cho hành vi đó?
- **Sẵn sàng trả tiền:** người có nhu cầu và quyền quyết định có chấp nhận đánh đổi tiền cho một đề nghị cụ thể không?

Ba tín hiệu hỗ trợ nhau nhưng không thay thế cho nhau. Ứng dụng miễn phí có thể giữ chân tốt mà chưa có cách kiếm tiền phù hợp. Dịch vụ có thể nhận được khoản thanh toán đầu tiên nhờ đội bán hàng nhưng không được dùng lại. Sản phẩm phục vụ công việc riêng tư có thể tạo giá trị lớn nhưng ít được giới thiệu công khai.

Trong bài này, **độ phù hợp sản phẩm với thị trường**, hay product-market fit (PMF), được xem là giả thuyết cần tích lũy bằng chứng theo một phân khúc, một nhu cầu và một mô hình kinh doanh xác định. Không có một tỷ lệ giữ chân hoặc một mức doanh thu duy nhất đủ để tuyên bố mọi sản phẩm đã đạt PMF.

## 1. Xác định câu hỏi trước khi mở bảng số liệu

### 1.1. Gắn chỉ số với công việc người dùng muốn hoàn thành

Giả sử MVP **Lịch Gọn** giúp chủ các đội dịch vụ nhỏ lập lịch công việc và xác nhận với khách. Một tài khoản tạo ra giá trị khi hoàn thành chuỗi hành vi:

> Tạo một lịch hẹn có khách thật → gửi thông tin → nhận xác nhận hợp lệ.

Đăng nhập, mở trang chủ hoặc bật thông báo không chứng minh chuỗi công việc này đã diễn ra. Có thể đo chúng để chẩn đoán trải nghiệm, nhưng không dùng riêng chúng làm định nghĩa giữ chân giá trị.

Trước khi đo, viết một câu hỏi quyết định có đủ phạm vi:

> Với chủ đội dịch vụ có công việc lặp hằng tuần, việc xác nhận lịch qua Lịch Gọn có đủ hữu ích để họ tiếp tục sử dụng, giới thiệu cho đồng nghiệp và trả phí hằng tháng không?

Câu hỏi trên giúp tránh gộp chủ đội dịch vụ định kỳ với người chỉ cần lập lịch cho một sự kiện duy nhất. Hai nhóm có nhịp nhu cầu khác nhau nên việc so sánh trực tiếp có thể gây hiểu lầm.

### 1.2. Chốt đơn vị phân tích và hợp đồng đo lường

| Thành phần | Điều phải thống nhất | Ví dụ áp dụng |
|---|---|---|
| Đơn vị | Người, tài khoản, hộ gia đình hay tổ chức? | Một tài khoản đại diện một đội dịch vụ |
| Tập đầu vào | Những ai được đưa vào mẫu? | Tài khoản thật, không phải nội bộ hoặc tài khoản thử tự động |
| Kích hoạt | Khi nào bắt đầu nhận giá trị? | Lịch hẹn đầu tiên được khách xác nhận |
| Hành vi quay lại | Thế nào là tiếp tục nhận giá trị? | Có thêm ít nhất một lịch hẹn được xác nhận trong cửa sổ đo |
| Nhịp đo | Theo ngày, tuần, tháng hay chu kỳ nhu cầu? | Tuần, vì nhóm mục tiêu có công việc hằng tuần |
| Điều kiện đủ quan sát | Tài khoản đã trải qua hết cửa sổ cần đo chưa? | Chỉ tính W8 khi đã quan sát đến hết ngày 62 kể từ kích hoạt |
| Phân khúc | Đặc điểm nào có thể giải thích khác biệt? | Dịch vụ định kỳ, công việc phát sinh, kênh thu hút |

Không thay định nghĩa giữa các nhóm rồi ghép vào cùng biểu đồ. Nếu phải đổi sự kiện hoặc cách nhận diện tài khoản, ghi phiên bản định nghĩa và thời điểm áp dụng.

## 2. Đọc giữ chân bằng nhóm cùng thời điểm

### 2.1. Cohort và điểm bắt đầu

**Cohort** là nhóm có chung điều kiện bắt đầu, chẳng hạn cùng tuần đăng ký hoặc cùng tuần kích hoạt. Hai cách này trả lời hai câu hỏi khác nhau:

- Cohort theo **đăng ký** phản ánh cả quá trình đi đến giá trị đầu tiên lẫn việc tiếp tục sử dụng.
- Cohort theo **kích hoạt** tập trung vào những người đã trải nghiệm giá trị. Nó hữu ích để nghiên cứu sử dụng lặp lại, nhưng bỏ qua người không kích hoạt được.

Vì vậy, khi báo cáo giữ chân sau kích hoạt, luôn đặt cạnh tỷ lệ kích hoạt. Một cải tiến chỉ phục vụ nhóm dễ thành công có thể làm giữ chân sau kích hoạt tăng trong khi số người thực sự nhận được giá trị giảm.

```text
Tỷ lệ kích hoạt
= Số tài khoản đạt sự kiện kích hoạt
  / Số tài khoản đăng ký hợp lệ đã có đủ thời gian kích hoạt

Giữ chân tại cửa sổ k
= Số tài khoản của cohort có hành vi giá trị trong cửa sổ k
  / Số tài khoản ban đầu của cohort đã đủ thời gian quan sát cửa sổ k
```

Mẫu số của giữ chân theo cohort không phải số người còn hoạt động ở tuần trước. Nếu chia cho tuần trước, chỉ số sẽ chuyển thành xác suất tiếp tục hoạt động giữa hai kỳ, không còn cùng ý nghĩa với đường giữ chân tính từ ban đầu.

### 2.2. Phân biệt các cách định nghĩa quay lại

Giả sử ngày kích hoạt là ngày 0:

- **Giữ chân đúng ngày:** có hành vi vào ngày thứ 7. Cách này nhạy với lệch lịch của người dùng.
- **Giữ chân theo cửa sổ:** có hành vi ít nhất một lần trong ngày 7–13. Đây là định nghĩa W1 dùng trong bài.
- **Giữ chân từ mốc trở đi:** có hành vi vào hoặc sau một mốc, đến ngày chốt dữ liệu. Người dùng vắng ở tuần đó nhưng quay lại muộn vẫn có thể được tính. Cách này cần ghi rõ chân trời quan sát; cohort cũ có nhiều cơ hội quay lại hơn cohort mới nếu không được chuẩn hóa.

Trong bài, W4 là ngày 28–34 và W8 là ngày 56–62 kể từ kích hoạt của từng tài khoản. Đây là các cửa sổ theo tuổi tài khoản, không phải tuần lịch của cả công ty.

Đường giữ chân theo cửa sổ có thể tăng ở một kỳ sau nếu người dùng quay lại sau khi bỏ qua kỳ trước. Không ép nó giảm dần bằng cách loại vĩnh viễn mọi người từng vắng mặt.

### 2.3. Ví dụ cohort của Lịch Gọn

**Toàn bộ số liệu trong bài là dữ liệu giả lập để học, không phải chuẩn ngành hoặc kết quả kinh doanh thực tế.** Ba cohort dưới đây đều đã có đủ thời gian để quan sát hết W8.

| Cohort | Đăng ký hợp lệ | Kích hoạt | Có giá trị ở W1 | Có giá trị ở W4 | Có giá trị ở W8 |
|---|---:|---:|---:|---:|---:|
| A | 160 | 100 | 60 | 40 | 34 |
| B | 180 | 120 | 78 | 54 | 45 |
| C | 150 | 100 | 72 | 55 | 49 |
| Tổng | 490 | 320 | 210 | 149 | 128 |

Với cohort C:

- Kích hoạt: `100 / 150 = 66,7%`.
- Giữ chân W1 sau kích hoạt: `72 / 100 = 72%`.
- Giữ chân W4 sau kích hoạt: `55 / 100 = 55%`.
- Giữ chân W8 sau kích hoạt: `49 / 100 = 49%`.
- Tỷ lệ từ đăng ký đến có giá trị ở W8: `49 / 150 = 32,7%`.

Gộp ba cohort, giữ chân W8 sau kích hoạt là `128 / 320 = 40%`. Không lấy trung bình đơn giản ba phần trăm nếu kích thước cohort khác nhau. Cách gộp theo số đếm giữ đúng trọng số của từng tài khoản.

Cohort C có kết quả tốt hơn A, nhưng chưa thể kết luận phiên bản mới gây ra sự cải thiện. Có thể nhóm C đến từ một kênh phù hợp hơn, được hỗ trợ nhiều hơn hoặc gặp mùa nhu cầu cao hơn. Muốn đánh giá một thay đổi cụ thể, cần thiết kế so sánh có kiểm soát phù hợp và giữ nhất quán định nghĩa đo.

### 2.4. Đừng biến dữ liệu chưa đến hạn thành thất bại

Nếu một cohort mới chỉ đi qua ba tuần thì W4 chưa có dữ liệu, không phải bằng 0. Trên bảng cohort, hiển thị “chưa đủ thời gian” thay vì điền số 0.

Ngay cả khi chỉ một phần cohort đã đủ tuổi quan sát, cần ghi cả số đủ điều kiện lẫn tổng cohort. Nhóm vào sớm có thể khác nhóm vào muộn, nên tỷ lệ tạm tính chưa đại diện đầy đủ cho cả cohort.

Tương tự, người dùng không có sự kiện do mất dữ liệu, lỗi đồng bộ hoặc thay mã tài khoản không tự động đồng nghĩa với rời bỏ. Kiểm tra chất lượng đo trước khi đưa ra quyết định sản phẩm.

### 2.5. Phân khúc để tìm nơi giá trị tập trung

Trong 320 tài khoản đã kích hoạt, giả sử có phân loại nhu cầu từ trước khi xem kết quả:

| Nhu cầu chính | Tài khoản kích hoạt | Có giá trị ở W8 | Giữ chân W8 |
|---|---:|---:|---:|
| Đội dịch vụ định kỳ | 180 | 99 | 55,0% |
| Công việc phát sinh, ít lặp lại | 140 | 29 | 20,7% |
| Tổng | 320 | 128 | 40,0% |

Nhóm định kỳ đáng được nghiên cứu sâu hơn vì có tín hiệu sử dụng lặp lại rõ hơn trong ví dụ này. Tuy nhiên, nhóm phát sinh có thể vẫn hài lòng nếu họ không có nhu cầu mới trong tám tuần. Với nhóm đó, cần đo quay lại ở lần phát sinh nhu cầu tiếp theo, hoặc chọn mô hình giao dịch thay cho thuê bao.

Không tìm hàng chục lát cắt nhỏ rồi chỉ công bố lát cắt đẹp nhất. Nêu giả thuyết phân khúc, kích thước mẫu và lý do nghiệp vụ; dùng dữ liệu mới để kiểm tra lại phát hiện.

## 3. Chẩn đoán giữ chân để ưu tiên sản phẩm

### 3.1. Nhìn hình dạng và thời gian, không chỉ một điểm

- **Mất nhiều người trước giá trị đầu tiên:** kiểm tra sai đối tượng thu hút, lời hứa tiếp thị hoặc các bước thiết lập ban đầu.
- **Kích hoạt tốt nhưng giảm nhanh sau đó:** giá trị có thể chỉ xuất hiện một lần, độ tin cậy chưa đủ hoặc công việc lặp lại vẫn được làm ở công cụ cũ.
- **Một nhóm duy trì hoạt động qua nhiều chu kỳ:** tìm công việc, điều kiện và cách sử dụng chung của nhóm đó. Đây là tín hiệu để kiểm chứng, chưa phải bằng chứng đủ về toàn thị trường.
- **Hoạt động theo mùa:** dùng nhiều chu kỳ tương ứng để so sánh, không kết luận từ một giai đoạn ngắn thuận lợi.

Một đường có vẻ đi ngang ở W4–W8 chưa chứng minh giữ chân dài hạn. Khoảng quan sát có thể quá ngắn; cũng cần biết người dùng duy trì vì giá trị, hợp đồng còn hiệu lực hay chi phí chuyển đổi.

### 3.2. Kết hợp dữ liệu hành vi và phỏng vấn

Chọn người từ ít nhất ba nhóm: tiếp tục dùng, đã kích hoạt rồi ngừng, và chưa đạt kích hoạt. Với mỗi người, hỏi về một lần thực hiện công việc gần đây:

- Khi nhu cầu xuất hiện, họ đã làm theo trình tự nào?
- Lịch Gọn thay thế bước nào, còn bước nào phải làm bên ngoài?
- Lần gần nhất họ chọn cách khác là khi nào và vì sao?
- Hậu quả cụ thể khi lịch bị sai hoặc khách không xác nhận là gì?

Tránh chỉ hỏi “Bạn có thích tính năng này không?”. Câu trả lời tích cực không giải thích được hành vi lặp lại. Sau phỏng vấn, ghi giả thuyết có thể kiểm tra, chẳng hạn “khách không mở được đường dẫn xác nhận nên đội quay về gọi điện”, rồi xác minh bằng dữ liệu hoặc thử nghiệm nhỏ.

Với sản phẩm phục vụ công việc, tăng số lần mở ứng dụng không phải lúc nào cũng tốt. Nếu một cải tiến giúp hoàn thành cùng công việc bằng ít thao tác hơn, thời gian dùng có thể giảm mà giá trị tăng. Ưu tiên kết quả công việc, đi kèm chỉ số chất lượng như lỗi xác nhận hoặc lịch trùng.

## 4. Đo giới thiệu tự nhiên bằng chuỗi hành vi thực tế

### 4.1. Tách mong muốn giới thiệu khỏi giới thiệu đã xảy ra

Câu trả lời khảo sát “sẽ giới thiệu” phản ánh thái độ. Một lượt bấm chia sẻ phản ánh ý định hành động. Một người mới phù hợp đến, kích hoạt và tiếp tục dùng mới cho thấy chuỗi tạo giá trị đã đi xa hơn.

Cũng cần tách ba nguồn:

1. **Giới thiệu không có thưởng:** người dùng chủ động giới thiệu vì thấy có ích, không nhận quà hoặc quyền lợi đổi lấy việc giới thiệu.
2. **Giới thiệu có khuyến khích:** được giảm giá, nhận điểm, hoa hồng hoặc lợi ích khác.
3. **Lời mời để hoàn thành công việc:** mời đồng nghiệp hoặc khách vào cùng quy trình. Nó có thể là cơ chế phân phối hữu ích, nhưng không tự động chứng minh người mời đang bảo chứng sản phẩm cho khách hàng mới.

Với Lịch Gọn, khách được mời xác nhận lịch không mặc nhiên trở thành một đội dịch vụ mới. Nếu tính mọi khách xác nhận thành khách hàng được giới thiệu, số liệu sẽ phóng đại sự lan truyền.

### 4.2. Thiết kế phễu giới thiệu

```mermaid
flowchart TD
    A["Tài khoản gốc đủ điều kiện"] --> B["Giới thiệu thực tế không có thưởng"]
    B --> C["Khử trùng lặp và kiểm tra nguồn người mới"]
    C -->|"Hợp lệ và nguồn duy nhất"| D["Người mới đăng ký"]
    C -->|"Không xác định được nguồn"| X["Báo cáo riêng phần không xác định"]
    D --> E["Tài khoản mới đạt kích hoạt"]
    E --> F["Kiểm tra đã hết cửa sổ W4"]
    F -->|"Đã đủ"| G["Đo tiếp tục nhận giá trị ở W4"]
    F -->|"Chưa đủ"| H["Đánh dấu chưa đến hạn và theo dõi tiếp"]
```

Hợp đồng đo cần quy định:

- Khoảng thời gian người giới thiệu được quan sát.
- Cách khử trùng lặp người nhận và loại tài khoản giả, tự giới thiệu hoặc tài khoản đã tồn tại.
- Cách gán một người nhận cho một nguồn nếu họ tiếp xúc nhiều nguồn. Chọn quy tắc nhất quán, không gán toàn bộ cho tất cả nguồn.
- Cách phân biệt giới thiệu không thưởng, chiến dịch trả thưởng và lưu lượng không xác định.
- Độ trễ từ giới thiệu đến kích hoạt và đến kỳ giữ chân.

Thẻ nguồn, đường dẫn giới thiệu hoặc câu hỏi nguồn biết đến sản phẩm đều có giới hạn. Tin nhắn riêng, trao đổi trực tiếp và chuyển thiết bị có thể làm mất dấu. Báo cáo phần quan sát được cùng phần không xác định, thay vì khẳng định biết toàn bộ truyền miệng.

### 4.3. Ví dụ tính toán có mẫu số rõ ràng

Với 320 tài khoản kích hoạt ở trên, theo dõi hành vi giới thiệu trong 28 ngày đầu của từng tài khoản. Chỉ tính người mới đến và kích hoạt trong chính khoảng đó. Mọi người được giới thiệu đã đủ thời gian quan sát W4 của họ. Không có phần thưởng giới thiệu trong ví dụ.

| Bước | Số lượng |
|---|---:|
| Tài khoản gốc đủ quan sát | 320 |
| Tài khoản gốc thực sự giới thiệu, có ít nhất một người mới hợp lệ đến | 45 |
| Người mới hợp lệ đến từ giới thiệu, đã khử trùng lặp và gán nguồn duy nhất | 90 |
| Người mới đăng ký | 54 |
| Tài khoản mới kích hoạt | 36 |
| Trong 36 tài khoản đó, có giá trị ở W4 | 18 |

Các chỉ số trả lời những câu hỏi khác nhau:

```text
Tỷ lệ người giới thiệu quan sát được = 45 / 320 = 14,1%

Số người mới đến trung bình trên một người giới thiệu = 90 / 45 = 2

Chuyển đổi từ người mới đến thành kích hoạt = 36 / 90 = 40%

Số tài khoản mới kích hoạt qua giới thiệu trên mỗi tài khoản gốc
= 36 / 320 = 0,1125

Giữ chân W4 của tài khoản được giới thiệu = 18 / 36 = 50%
```

Có thể phân rã đóng góp kích hoạt của giới thiệu thành:

```text
(45 / 320) × (90 / 45) × (36 / 90) = 0,1125
```

Đây là mức đóng góp quan sát được trong cửa sổ và quy tắc trên, không phải lời bảo đảm rằng mỗi thế hệ người dùng tiếp theo sẽ tăng theo cùng hệ số. Muốn hiểu một vòng tăng trưởng, còn cần thời gian hoàn thành vòng, hành vi của các thế hệ sau và mức độ trùng lặp mạng lưới.

Giới thiệu có thể rất có giá trị dù không đủ làm sản phẩm tự tăng trưởng hoàn toàn. Ngược lại, nhiều lượt đến từ chia sẻ nhưng ít người nhận được giá trị là dấu hiệu cần sửa mức độ phù hợp hoặc lời hứa của lời giới thiệu, không chỉ tăng nút chia sẻ.

Tỷ lệ giữ chân W4 50% của 36 tài khoản được giới thiệu là tín hiệu cần theo dõi. Không kết luận nó tốt hơn kênh khác chỉ từ chênh lệch nhỏ: mẫu còn ít, đặc điểm người được giới thiệu có thể khác và họ không được phân kênh ngẫu nhiên.

## 5. Đo mức sẵn sàng trả tiền bằng cam kết có chi phí

### 5.1. Phân biệt người dùng, người mua và người trả tiền

Trong sản phẩm cá nhân, ba vai trò này có thể trùng nhau. Với doanh nghiệp, nhân viên dùng, quản lý duyệt và bộ phận tài chính trả tiền có thể là ba người khác nhau. Một người dùng yêu thích MVP nhưng không có quyền mua không đủ để xác nhận khả năng bán hàng.

Mức sẵn sàng trả tiền luôn gắn với một **đề nghị**:

- Người mua thuộc phân khúc nào và đang giải quyết việc gì?
- Phạm vi giá trị, số người dùng hoặc giới hạn sử dụng là gì?
- Giá, chu kỳ thanh toán, thuế, phí và điều kiện hủy ra sao?
- Phải tự thiết lập hay có hỗ trợ, thời gian nhận giá trị bao lâu?
- Đang so với giải pháp thay thế nào, kể cả làm thủ công hoặc không làm gì?

Không viết “khách hàng sẵn sàng trả 149.000 đồng” nếu họ chỉ chấp nhận một gói được hỗ trợ thủ công đặc biệt mà sản phẩm dự kiến không cung cấp.

### 5.2. Xếp bằng chứng theo mức cam kết

| Bằng chứng | Học được điều gì | Điều chưa chứng minh |
|---|---|---|
| Nói có vấn đề và thích giải pháp | Ngôn ngữ nhu cầu, giá trị họ mong chờ | Có ưu tiên ngân sách cho giải pháp hay không |
| Nêu chi phí của cách làm hiện tại | Mức đau và giải pháp thay thế | Sẽ mua sản phẩm của mình ở giá cụ thể |
| Yêu cầu báo giá hoặc gặp người có quyền duyệt | Có bước tiến trong quy trình mua | Ngân sách đã được phê duyệt hoặc doanh thu đã có |
| Ký ý định mua hoặc đồng ý thử nghiệm | Có một mức cam kết theo điều khoản | Tiền đã được thu; nghĩa vụ tùy văn bản cụ thể |
| Đặt cọc hoặc trả tiền thử nghiệm | Chấp nhận đánh đổi tiền ở phạm vi đó | Sẽ tiếp tục mua, dùng lâu dài hoặc chấp nhận giá đại trà |
| Gia hạn và tiếp tục sử dụng có giá trị | Giá trị lặp lại gắn với hành vi trả tiền | Mô hình đã có lợi nhuận hoặc có thể mở rộng mọi phân khúc |

Các mức không tạo thành một thang điểm máy móc. Một khoản đặt cọc có thể hoàn lại ngay và một hợp đồng trả phí được tùy chỉnh sâu có ý nghĩa khác nhau. Luôn ghi điều kiện kèm theo.

### 5.3. Phỏng vấn để tìm mức đánh đổi

Thay vì chỉ hỏi “Bạn có trả tiền không?”, có thể hỏi:

- “Tháng gần nhất đội xử lý việc này bằng cách nào, tốn những nguồn lực nào?”
- “Lần gần nhất mua công cụ cho đội, ai quyết định và điều gì làm việc mua bị chậm?”
- “Nếu không dùng giải pháp này, anh/chị sẽ chọn cách nào?”
- “Với gói và mức giá đang mô tả, bước tiếp theo để mua thực sự là gì?”

Ưu tiên hành vi đã xảy ra và quy trình có thể kiểm chứng. Không tự quy đổi toàn bộ thời gian tiết kiệm thành số tiền khách chắc chắn chịu trả. Người mua còn có ngân sách, chi phí chuyển đổi, rủi ro và các ưu tiên khác.

### 5.4. Thử nghiệm giá cần giữ nguyên những gì khác

Một thử nghiệm giá có thể phân ngẫu nhiên các tài khoản tương đương vào hai mức giá của cùng một gói, nếu cách làm phù hợp với cam kết đang có với khách hàng. Chọn đơn vị phân nhóm ổn định, chẳng hạn tài khoản doanh nghiệp, để các thành viên của một đội không nhìn thấy hai mức giá khác nhau.

Trước khi chạy, xác định:

- Tập đủ điều kiện nhận đề nghị, cách phân nhóm và thời gian theo dõi.
- Cùng tính năng, hỗ trợ, lời chào hàng và điều khoản ngoài yếu tố đang thử.
- Mẫu số là ai: người thực sự được hiển thị đề nghị hay toàn bộ tập đã được phân nhóm. Báo cáo cả mức tiếp xúc nếu hai tập khác nhau; không đổi mẫu số sau khi thấy kết quả.
- Kết quả chính như doanh thu thuần trên tài khoản đủ điều kiện; chỉ số bảo vệ như hoàn tiền, khiếu nại, lỗi thanh toán và ngừng sử dụng.
- Cách xử lý mã giảm giá, thuế, thanh toán thất bại, hoàn tiền, gia hạn và thời gian trễ.
- Thời điểm đọc kết quả, thay vì dừng ngay khi xuất hiện chênh lệch có lợi.

Thử nghiệm phải minh bạch về sản phẩm đang bán, giá và điều kiện thu tiền. Không thu thông tin thẻ cho một quy trình thanh toán giả hoặc hứa khả năng cung cấp chưa có. Với thử nghiệm đặt trước hoặc trang kiểm tra nhu cầu, nói rõ trạng thái, cách hoàn tiền nếu có, và chỉ thu dữ liệu cần thiết.

## 6. Đọc một thử nghiệm giá mà không chọn nhầm chỉ số

Giả sử một mẫu độc lập gồm 160 chủ đội dịch vụ định kỳ có quyền quyết định mua được chia ngẫu nhiên thành hai nhóm, mỗi nhóm 80 tài khoản. Tất cả đều được hiển thị một đề nghị. Hai nhóm nhận cùng gói thuê bao hằng tháng, không giảm giá; chỉ khác giá được hiển thị và thu thực tế.

Số tiền dưới đây được trình bày trên cùng cơ sở không gồm thuế. Các giao dịch và hoàn tiền của kỳ đầu đã đối soát; mọi người mua đã qua hạn gia hạn đầu tiên và cửa sổ hoàn tiền liên quan. Các khoản gia hạn thành công trong bảng không bị hoàn lại tính đến thời điểm chốt. Mẫu này không phải chính 320 tài khoản ở bảng giữ chân, nên không ghép chúng như hồ sơ của cùng người dùng.

| Chỉ tiêu | Giá 99.000 đồng/tháng | Giá 149.000 đồng/tháng |
|---|---:|---:|
| Tài khoản được hiển thị đề nghị | 80 | 80 |
| Thanh toán kỳ đầu thành công | 20 | 14 |
| Hoàn tiền toàn bộ kỳ đầu | 2 | 1 |
| Khách trả tiền kỳ đầu còn lại sau hoàn tiền | 18 | 13 |
| Gia hạn thành công ở kỳ tiếp theo | 14 | 10 |

Tính kết quả kỳ đầu:

| Chỉ số | Giá 99.000 đồng | Giá 149.000 đồng |
|---|---:|---:|
| Chuyển đổi thanh toán thành công | 20/80 = 25,0% | 14/80 = 17,5% |
| Chuyển đổi còn lại sau hoàn tiền | 18/80 = 22,5% | 13/80 = 16,25% |
| Tiền thu kỳ đầu sau hoàn tiền, chưa trừ chi phí | 18 × 99.000 = 1.782.000 đồng | 13 × 149.000 = 1.937.000 đồng |
| Tiền thu kỳ đầu sau hoàn tiền trên một tài khoản được hiển thị | 22.275 đồng | 24.212,5 đồng |
| Gia hạn trong số khách kỳ đầu không hoàn tiền | 14/18 = 77,8% | 10/13 = 76,9% |

Nếu chỉ nhìn tỷ lệ mua, nhóm giá 99.000 đồng có vẻ thắng. Nếu nhìn tiền thu sau hoàn tiền trên mỗi tài khoản nhận đề nghị, nhóm giá 149.000 đồng có kết quả điểm cao hơn khoảng 8,7% ở kỳ đầu:

```text
(24.212,5 − 22.275) / 22.275 ≈ 8,7%
```

Tuy nhiên, chỉ có 20 và 14 giao dịch ban đầu. Kết quả điểm chưa đủ để khẳng định giá cao hơn tốt hơn một cách đáng tin cậy. Cần xem độ bất định, thời gian gia hạn tiếp theo, khác biệt hỗ trợ và chi phí phục vụ. Chênh lệch nhỏ trong số người mua hoặc hoàn tiền có thể làm kết luận đổi chiều.

Tiền thu sau hoàn tiền cũng chưa phải lợi nhuận. Khi đánh giá khả năng kinh doanh, còn cần trừ chi phí xử lý thanh toán, hạ tầng, hỗ trợ, cung cấp dịch vụ và các chi phí liên quan theo mô hình. Ghi rõ đang đo dòng tiền thực thu hay doanh thu được ghi nhận theo kỳ; không trộn hai khái niệm trong cùng phép so sánh.

Nếu đo gia hạn trên toàn bộ người đã thanh toán kỳ đầu, các tỷ lệ là `14/20 = 70%` và `10/14 = 71,4%`. Cách đó trả lời câu hỏi khác với gia hạn trên người mua không hoàn tiền. Cả hai đều có thể hữu ích, nhưng phải công bố mẫu số và giữ nhất quán.

Với sản phẩm B2B có hợp đồng dài hạn, chữ ký hoặc thu tiền trước có thể đến trước việc sử dụng thực tế nhiều tháng. Theo dõi riêng nhận giá trị, tình trạng hợp đồng và thời điểm có thể gia hạn; không coi hợp đồng chưa đến hạn là khách đã chọn gia hạn.

## 7. Tổng hợp ba tín hiệu thành quyết định có thể bảo vệ

### 7.1. Dùng ma trận chẩn đoán, không cộng thành điểm PMF

| Mẫu tín hiệu quan sát | Giả thuyết cần kiểm tra | Hành động có ích tiếp theo |
|---|---|---|
| Giữ chân tốt, ít giới thiệu, ít trả tiền | Giá trị có thật nhưng khó truyền đạt, người dùng không phải người mua hoặc mô hình thu phí chưa phù hợp | Nghiên cứu quy trình mua và đề nghị giá; tìm cơ hội giới thiệu đúng ngữ cảnh |
| Giới thiệu nhiều, giữ chân thấp | Lời hứa hấp dẫn nhưng trải nghiệm không duy trì giá trị; có thể thu hút sai đối tượng | So sánh kỳ vọng với kết quả công việc và theo dõi cohort theo nguồn |
| Trả tiền lần đầu tốt, ít dùng lại | Bán hàng hiệu quả hơn khả năng giao giá trị, hoặc nhu cầu chỉ xuất hiện một lần | Đo kết quả sau mua, hoàn tiền, nhu cầu lặp lại và gia hạn |
| Giữ chân và trả tiền tốt trong một nhóm nhỏ | Có thể tồn tại phân khúc phù hợp hẹp | Kiểm chứng lại trên khách mới cùng phân khúc, với hỗ trợ có thể duy trì |
| Cả ba tín hiệu đều yếu | Vấn đề, phân khúc hoặc giải pháp có thể chưa phù hợp; cũng có thể đo sai | Kiểm tra dữ liệu rồi quay lại giả thuyết vấn đề trước khi mở rộng tiếp thị |

“Cao” hay “thấp” chỉ có nghĩa trong bối cảnh: tần suất nhu cầu, biên lợi nhuận, cách thu hút, thời gian quan sát và mục tiêu kinh doanh. Một phần mềm chuyên môn ít được giới thiệu công khai vẫn có thể phù hợp. Một công cụ giải quyết việc một lần có thể cần đo mua lại ở nhu cầu tiếp theo thay vì hoạt động hằng tuần.

Không cộng ba tỷ lệ thành một điểm tổng rồi đặt một ngưỡng tùy ý để tuyên bố PMF. Cách đó che mất nguyên nhân: tăng chia sẻ không bù được việc khách trả tiền không nhận được giá trị.

### 7.2. Viết kết luận đúng giới hạn bằng chứng

Với Lịch Gọn, một kết luận phù hợp là:

> Trong dữ liệu giả lập đã đủ quan sát, nhóm đội dịch vụ định kỳ có giữ chân W8 là 55%, cao hơn nhóm công việc phát sinh là 20,7%. Giới thiệu không thưởng đã tạo ra 36 tài khoản kích hoạt từ 320 tài khoản gốc trong cửa sổ đã định, nhưng chưa biết mức đóng góp theo từng phân khúc. Một mẫu thử giá riêng cho thấy có giao dịch thực ở hai mức giá; chưa đủ cơ sở chọn giá thắng hoặc khẳng định khả năng sinh lời. Ưu tiên kiểm chứng lại nhóm định kỳ, nối dữ liệu sử dụng với mua và gia hạn trong cùng nhóm, trước khi mở rộng thu hút.

Kết luận này tách rõ điều đã thấy, điều chưa biết và hành động tiếp theo. Nó không gắn các phép đo của những mẫu độc lập thành một câu chuyện người dùng liền mạch chưa được chứng minh.

### 7.3. Chuyển phát hiện thành ưu tiên và lộ trình

Một chuỗi hành động có thể là:

1. **Củng cố đo lường:** kiểm tra mã tài khoản, sự kiện xác nhận lịch, thời gian quan sát, nguồn giới thiệu và trạng thái thanh toán.
2. **Kiểm chứng nhóm định kỳ:** thu hút thêm một cohort cùng tiêu chí, theo dõi qua các chu kỳ nhu cầu tiếp theo; ghi mức hỗ trợ thủ công mà đội sản phẩm phải cung cấp.
3. **Giải quyết một điểm nghẽn giá trị:** nếu bằng chứng chỉ ra khách không xác nhận vì quy trình khó hiểu, ưu tiên sửa bước đó thay vì thêm nhiều tính năng mới.
4. **Nối ba tín hiệu ở cùng đơn vị:** trong phạm vi có cơ sở xử lý dữ liệu phù hợp, liên kết tài khoản sử dụng, nguồn giới thiệu và trạng thái trả tiền bằng mã nội bộ cần thiết. Không thu thêm nội dung công việc nhạy cảm chỉ để làm biểu đồ.
5. **Mở rộng có giới hạn:** chỉ tăng phạm vi phân phối khi cohort mới vẫn giữ được kết quả công việc và chi phí phục vụ không tăng ngoài dự kiến.

Đặt tiêu chí quyết định trước mỗi đợt kiểm chứng. Ví dụ, một nhóm có thể đề xuất giữ chân W8 tối thiểu 50% trong phân khúc định kỳ và một mức tiền thu trên tài khoản đủ trang trải chi phí biến đổi của chính họ. Đây là tiêu chí quản trị nội bộ phải có cơ sở từ mô hình kinh doanh, không phải chuẩn PMF chung. Đồng thời quy định kết quả nào khiến nhóm tiếp tục thu hẹp phân khúc, thay đổi đề nghị hoặc dừng mở rộng.

## 8. Sản phẩm mẫu: hồ sơ quyết định cho Lịch Gọn

### 8.1. Bối cảnh và đầu vào

PM cần quyết định có mở rộng thu hút cho toàn thị trường hay không. Dùng đúng các bộ dữ liệu giả lập đã trình bày: 320 tài khoản kích hoạt có đủ W8; trong đó nhóm định kỳ có 99/180 tài khoản nhận giá trị ở W8 và nhóm phát sinh có 29/140. Trên 320 tài khoản gốc, giới thiệu không thưởng tạo ra 36 tài khoản kích hoạt trong 28 ngày; 18/36 nhận giá trị ở W4. Thử giá dùng mẫu **độc lập** 80 tài khoản mỗi nhóm, với tiền thu kỳ đầu sau hoàn tiền lần lượt là 1.782.000 và 1.937.000 đồng. Chưa có chi phí phục vụ hoặc phân tách giới thiệu theo nhu cầu.

### 8.2. Đầu ra hoàn chỉnh: ghi nhớ quyết định và quy tắc nghiệm thu

**Quyết định:** Chưa mở rộng thu hút đại trà và chưa chọn mức giá thắng. Ưu tiên kiểm chứng lại nhu cầu của đội dịch vụ định kỳ bằng một cohort mới; không loại nhóm phát sinh chỉ vì họ ít có nhu cầu hằng tuần.

| Trường trong hồ sơ | Nội dung đã điền |
|---|---|
| Giả thuyết ưu tiên | Xác nhận lịch hẹn tạo giá trị lặp lại cho đội có công việc định kỳ; cần xác minh giá trị này gắn với mua và gia hạn |
| Bằng chứng giữ chân | W8 nhóm định kỳ 99/180 = 55%; nhóm phát sinh 29/140 ≈ 20,7%, cùng định nghĩa cửa sổ |
| Bằng chứng phân phối | 36/320 = 0,1125 tài khoản kích hoạt qua giới thiệu trên tài khoản gốc; 18/36 = 50% giữ chân W4 của người được giới thiệu; chưa biết riêng nhóm định kỳ |
| Bằng chứng thương mại | Giá 149.000 có tiền thu sau hoàn tiền trên tài khoản nhận đề nghị là 24.212,5 đồng so với 22.275 đồng ở giá 99.000; mẫu nhỏ, chưa có kết luận đáng tin cậy về giá thắng |
| Điều không được suy diễn | Không gán giao dịch trong mẫu thử giá cho 320 tài khoản sử dụng; không coi tiền thu là lợi nhuận hoặc 55% là chuẩn PMF |
| Việc tiếp theo | Tuyển cohort mới có công việc định kỳ theo tiêu chí xác định trước; đo từ đăng ký đến kích hoạt, W4, W8, nguồn giới thiệu, mua, hoàn tiền và gia hạn trên mã tài khoản nhất quán; ghi thời gian hỗ trợ |
| Trách nhiệm và điểm đọc | PM chốt giả thuyết và tiêu chí trước khi tuyển; người phụ trách dữ liệu đối soát định nghĩa, tuổi cohort và giao dịch; chỉ đọc W8 khi cửa sổ đã hoàn tất, gia hạn được đọc ở hạn tương ứng |
| Quy tắc ra quyết định | Ngưỡng W8 ≥ 50% chỉ là mục tiêu nội bộ giả định của ví dụ. Nếu đạt, dữ liệu sạch và đóng góp sau chi phí biến đổi dương, chỉ cho phép một đợt mở rộng nhỏ để kiểm chứng tiếp; nếu chưa có chi phí hoặc chưa đủ quan sát, chưa qua cổng thương mại; nếu giữ chân thấp, phỏng vấn người rời bỏ để sửa giả thuyết trước khi tăng thu hút |

Các điều kiện dưới đây là bộ nghiệm thu cho báo cáo, không phải các phép thử tự động chứng minh PMF:

| Given — Điều kiện đã có | When — Khi xử lý | Then — Kết quả bắt buộc |
|---|---|---|
| Tài khoản kích hoạt ngày 0, dữ liệu sự kiện đầy đủ | Tính W8 | Chỉ tính tài khoản đã hết ngày 62; tử số có ít nhất một lịch hẹn thật được xác nhận trong ngày 56–62 |
| Có tài khoản chưa hết W8 | Chốt báo cáo tạm thời | Ghi số đã đủ quan sát trên tổng cohort; phần chưa đến hạn để riêng, không ghi bằng 0 |
| Một người mới có nhiều mã giới thiệu hoặc không rõ nguồn | Gán nguồn | Khử trùng lặp và áp dụng một quy tắc đã chốt; phần không rõ nguồn không được cộng toàn bộ vào giới thiệu tự nhiên |
| Thanh toán kỳ đầu có giao dịch thử lại và hoàn tiền | Tính tiền thu và số người mua | Đối soát giao dịch thành công theo tài khoản; trừ tiền hoàn theo cùng kỳ, không đếm thử lại thành khách mới |
| Chi phí hỗ trợ chưa có hoặc nhật ký sự kiện bị gián đoạn | Xét mở rộng | Đánh dấu chưa đủ bằng chứng, khắc phục và đọc lại; không diễn giải dữ liệu thiếu thành khách rời bỏ hoặc lợi nhuận dương |

Luồng đầu-cuối là: chốt câu hỏi → kiểm tra dữ liệu → tính riêng ba tín hiệu → viết quyết định có giới hạn → chạy cohort kiểm chứng → áp dụng cổng quyết định. Hồ sơ trên đủ để một người khác kiểm tra được vì sao PM chưa đề xuất mở rộng ngay.

### 8.3. Ba lựa chọn thiết kế và nhánh ngoại lệ

1. **Giữ các mẫu tách biệt:** mỗi kết quả kèm tập đầu vào và mẫu số để tránh dựng một hành trình sử dụng–mua hàng không tồn tại. Chỉ nối ba tín hiệu khi thật sự có mã tài khoản và phạm vi sử dụng dữ liệu phù hợp.
2. **Không cộng thành điểm PMF:** giữ chân, giới thiệu và tiền thu trả lời ba câu hỏi khác nhau. Trình bày ba cột bằng chứng giúp phát hiện giá trị có lặp lại nhưng người mua chưa chấp nhận gói bán, thay vì để một tỷ lệ cao che điểm yếu khác.
3. **Mở rộng có thể kiểm soát:** đạt mục tiêu giữ chân nội bộ chỉ mở cổng cho một đợt kiểm chứng nhỏ, còn chi phí và gia hạn vẫn phải được theo dõi. Cách này hạn chế đốt ngân sách khi kết quả đang phụ thuộc vào hỗ trợ thủ công.

**Ngoại lệ 1 — chưa đủ tuổi:** nếu chỉ một phần cohort mới đã đủ W8, công bố kết quả tạm thời cùng số đủ quan sát và hoãn kết luận toàn cohort; không tự hạ mẫu số mà giấu tổng số đã tuyển. **Ngoại lệ 2 — nhu cầu ít lặp:** với nhóm phát sinh, bổ sung câu hỏi về lần có nhu cầu tiếp theo và đánh giá mô hình tính phí theo giao dịch; W8 thấp không tự động có nghĩa giải pháp không tạo giá trị.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy tăng trưởng người hoạt động tổng làm bằng chứng giữ chân | Thu hút mới có thể che việc từng cohort cũ giảm nhanh; đội tiếp tục mua lưu lượng thay vì sửa giá trị | Đọc bảng cohort cùng phân tách người mới, tiếp tục dùng và quay lại sau gián đoạn; so sánh cùng tuổi tài khoản |
| Chọn mẫu số có lợi: chỉ chia cho người mở ứng dụng hoặc bấm thanh toán | Loại những người không hành động làm tỷ lệ đẹp hơn nhưng không trả lời câu hỏi ban đầu | Lưu định nghĩa trước khi chạy; giữ chân chia cho cohort đủ tuổi, chuyển đổi đề nghị chia cho tập đủ điều kiện đã chọn; công bố mức tiếp xúc |
| Coi lượt mở sau thông báo là giá trị bền vững | Nhắc nhở có thể kéo người quay lại mà không hoàn thành việc; người dùng còn có thể khó chịu | Đo lịch hẹn thật được xác nhận, phản hồi và sử dụng khi giảm nhắc nhở; giữ thông báo nếu thực sự hỗ trợ kết quả công việc |
| Coi mọi giới thiệu không có quà là miễn phí và tự phát | Vẫn có chi phí thiết kế, vận hành, hỗ trợ; việc nhân viên nhờ từng khách là một mức can thiệp đáng kể | Ghi chi phí và mức can thiệp; tách giới thiệu không thưởng, chiến dịch trả thưởng và lời mời để hoàn thành việc |
| Đếm thử lại thanh toán thành nhiều khách, bỏ qua hoàn tiền | Trộn cấp giao dịch với tài khoản làm tăng số khách và tiền thu giả tạo; một người hoàn tiền rồi mua lại không phải hai khách mới | Khử trùng lặp tài khoản, đối soát giao dịch thành công, trừ hoàn tiền cùng cơ sở thời gian; báo cả chuyển đổi ban đầu và sau hoàn tiền |
| Dùng lời khen của nhóm tình nguyện hoặc người quen để đại diện cả thị trường | Nhóm sớm có động lực và mức hỗ trợ khác người mua thông thường, gây sai lệch chọn mẫu | Công bố cách tuyển và phân khúc; kiểm chứng ở người mới ngoài mạng lưới thân quen, không chỉ báo lát cắt đẹp nhất |
| Bỏ qua số giờ nhân viên làm hộ từng khách | Giữ chân tốt có thể do dịch vụ thủ công không thể duy trì; mở rộng làm chi phí tăng nhanh | Ghi giờ hỗ trợ và chi phí theo tài khoản, tách giá trị do sản phẩm với dịch vụ bổ sung; kiểm chứng lại khi giảm hỗ trợ có kiểm soát |

## Bài thực hành

Các tình huống dưới đây độc lập. Không cộng số liệu giữa các tình huống. Thứ tự đi từ tính phễu cơ bản đến xử lý dữ liệu chưa đến hạn, đối soát trả tiền và tổng hợp quyết định; với mỗi phép tính, ghi cả tử số, mẫu số và kết luận trong phạm vi quan sát.

### Bài 1: Phễu giới thiệu

Trong 28 ngày đầu, 200 tài khoản đủ quan sát có 30 tài khoản giới thiệu không có thưởng. Có 75 người mới hợp lệ đến, đã khử trùng lặp và gán nguồn duy nhất; 24 người kích hoạt. Cả 24 người đã đủ quan sát W4 và có 9 người tiếp tục nhận giá trị ở W4.

1. Tính tỷ lệ người giới thiệu, người mới đến trên mỗi người giới thiệu và chuyển đổi đến kích hoạt.
2. Tính số tài khoản mới kích hoạt trên mỗi tài khoản gốc.
3. Tính giữ chân W4 của nhóm được giới thiệu.
4. Có thể kết luận giới thiệu tạo ra tăng trưởng tự duy trì không? Vì sao?

### Bài 2: Cohort chưa trưởng thành

Một cohort có 80 tài khoản đã kích hoạt. Đến ngày chốt, 50 tài khoản đã đi hết cửa sổ W4; 25 trong số đó có hành vi giá trị ở W4. Ba mươi tài khoản còn lại chưa đủ tuổi quan sát.

1. Tính giữ chân W4 trên phần đã đủ quan sát.
2. Có thể báo `25/80` là giữ chân W4 của toàn cohort không?
3. Cần ghi chú điều gì khi so với một cohort cũ đã hoàn tất W4?

### Bài 3: Trả tiền và gia hạn

Một đề nghị 129.000 đồng/tháng được hiển thị cho 100 tài khoản đủ điều kiện. Có 18 tài khoản thanh toán kỳ đầu thành công; 3 tài khoản hoàn tiền toàn bộ. Trong 15 tài khoản không hoàn tiền, có 9 tài khoản gia hạn thành công. Tất cả đã đủ thời gian quan sát, giá và tiền thu không gồm thuế; chưa trừ chi phí.

1. Tính chuyển đổi thanh toán và chuyển đổi sau hoàn tiền.
2. Tính tiền thu kỳ đầu sau hoàn tiền trên mỗi tài khoản được hiển thị đề nghị.
3. Tính gia hạn trên nhóm không hoàn tiền và trên toàn bộ người thanh toán kỳ đầu.
4. Cần thêm bằng chứng gì trước khi tuyên bố mô hình có thể mở rộng?

### Bài 4: Viết một ghi nhớ quyết định

Dữ kiện riêng cho bài này: Lịch Gọn có 99/180 tài khoản đội dịch vụ định kỳ nhận giá trị ở W8; nhóm công việc phát sinh là 29/140. Giới thiệu không thưởng tạo ra 36 tài khoản kích hoạt từ 320 tài khoản gốc nhưng chưa phân tách theo nhu cầu. Mẫu thử giá độc lập cho tiền thu sau hoàn tiền trên tài khoản nhận đề nghị là 22.275 đồng ở giá 99.000 và 24.212,5 đồng ở giá 149.000; chưa có chi phí phục vụ. Viết một ghi nhớ tối đa 180 từ, có đủ:

- Phân khúc nên ưu tiên nghiên cứu.
- Hai dữ kiện định lượng và mẫu số của chúng.
- Một giới hạn của bằng chứng.
- Một thử nghiệm tiếp theo, kèm kết quả quan sát cần dùng để quyết định.

Không dùng câu “đã đạt PMF” nếu chưa chỉ rõ phạm vi và bằng chứng bổ sung cần có.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Đáp án bài 1

Từng mẫu số phải tương ứng với một bước phễu, không thay người gốc bằng người đã bấm chia sẻ để làm đẹp kết quả:

- Tỷ lệ người giới thiệu: `30/200 = 15%`.
- Người mới đến trên một người giới thiệu: `75/30 = 2,5`.
- Chuyển đổi đến kích hoạt: `24/75 = 32%`.
- Kích hoạt qua giới thiệu trên một tài khoản gốc: `24/200 = 0,12`, cũng bằng `15% × 2,5 × 32%`.
- Giữ chân W4 của nhóm được giới thiệu: `9/24 = 37,5%`.
- Chưa thể kết luận tự duy trì. Chỉ mới biết đóng góp trong một cửa sổ; chưa biết thời gian vòng, hành vi giới thiệu của thế hệ tiếp theo, mức trùng lặp mạng lưới và giữ chân dài hơn.

### Đáp án bài 2

- Giữ chân W4 tạm tính trên phần đủ quan sát là `25/50 = 50%`.
- `25/80 = 31,25%` không phải ước lượng hoàn chỉnh của giữ chân W4 toàn cohort vì 30 tài khoản chưa có cơ hội đi hết cửa sổ.
- Ghi rõ `50/80 tài khoản đã đủ quan sát`, thời điểm chốt và định nghĩa W4. Khi so với cohort cũ, lưu ý tài khoản vào sớm có thể khác tài khoản vào muộn; chờ cohort hoàn tất hoặc so sánh các cửa sổ trưởng thành tương đương.

### Đáp án bài 3

Chuyển đổi dùng toàn bộ tài khoản nhận đề nghị; tỷ lệ gia hạn được trình bày theo hai câu hỏi khác nhau:

- Chuyển đổi thanh toán: `18/100 = 18%`.
- Chuyển đổi sau hoàn tiền: `15/100 = 15%`.
- Tiền thu kỳ đầu sau hoàn tiền: `15 × 129.000 = 1.935.000 đồng`.
- Tiền thu kỳ đầu sau hoàn tiền trên mỗi tài khoản được hiển thị: `1.935.000/100 = 19.350 đồng`.
- Gia hạn trong nhóm không hoàn tiền: `9/15 = 60%`.
- Gia hạn trên toàn bộ người thanh toán kỳ đầu: `9/18 = 50%`.
- Cần biết sử dụng và kết quả công việc sau mua, gia hạn qua nhiều kỳ, chi phí thu hút và phục vụ, tính đại diện của mẫu, mức hỗ trợ thủ công và kết quả ở các cohort mới. Một kỳ thu tiền không đủ chứng minh khả năng mở rộng có lợi nhuận.

### Đáp án bài 4

Một câu trả lời tốt ưu tiên nhóm dịch vụ định kỳ nhưng không bỏ qua giới hạn quan sát. Nó có thể dùng `99/180 = 55%` giữ chân W8 và `36/320 = 0,1125` kích hoạt qua giới thiệu trên tài khoản gốc; đồng thời nói rõ chỉ số thứ hai chưa có phân tách theo phân khúc. Thử nghiệm tiếp theo nên nối giữ chân, giới thiệu và trả tiền ở cùng một cohort mới, thay vì ghép các mẫu độc lập thành kết luận chung.

**Ghi nhớ mẫu:** “Ưu tiên kiểm chứng đội dịch vụ định kỳ: 99/180 tài khoản nhận giá trị ở W8, tương đương 55%, so với 29/140 ở nhóm phát sinh. Giới thiệu không thưởng tạo ra 36/320 tài khoản kích hoạt trên tài khoản gốc, nhưng chưa biết đóng góp riêng nhóm định kỳ. Thử giá là mẫu độc lập, chưa có chi phí nên chưa chọn giá thắng hoặc mở rộng đại trà. Tuyển cohort mới cùng tiêu chí, đo kích hoạt, W8, giới thiệu, mua và gia hạn trên cùng tài khoản; ghi giờ hỗ trợ và tiền hoàn. Chốt trước mục tiêu W8 nội bộ 50% và cổng đóng góp sau chi phí biến đổi dương. Khi đủ quan sát, nếu đạt các cổng và không có lỗi dữ liệu, thử mở rộng nhỏ; nếu chưa đạt, tìm nguyên nhân và kiểm chứng lại.”

Ghi nhớ đạt yêu cầu vì có ưu tiên, dữ kiện kèm mẫu số, giới hạn và điều kiện quyết định. Ngưỡng 50% là giả định quản trị của bài, không phải chuẩn PMF; chưa đến hạn hoặc thiếu chi phí vẫn phải hoãn cổng tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ chân sau kích hoạt tăng nhưng tổng số người nhận được giá trị vẫn có thể giảm?
2. Người dùng vắng ở W4 rồi có lịch hẹn được xác nhận ở W8 có được tính ở W8 không, nếu dùng giữ chân theo cửa sổ? Điều gì khác nếu yêu cầu dùng liên tục?
3. Vì sao lời mời khách xác nhận lịch không mặc nhiên là giới thiệu tự nhiên cho một khách hàng mới?
4. Một quản lý ký ý định mua nhưng chưa trả tiền và chưa sử dụng chứng minh được điều gì? Vì sao không nên ghi nhận như gia hạn?
5. Hai mức giá có cùng gói nhưng khác mức hỗ trợ thiết lập. Có thể quy chênh lệch mua hàng cho giá không? Vì sao?
6. Nếu lượt mở ứng dụng giảm sau khi tự động hóa việc xác nhận nhưng số lịch được xác nhận giữ ổn định, có nên kết luận giá trị giảm không?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Nhóm đã kích hoạt chỉ là một phần người đăng ký. Nếu ít người đi đến giá trị đầu tiên hơn, tỷ lệ tốt lên trong nhóm còn lại có thể đi kèm ít người thành công hơn; phải đọc cùng tỷ lệ kích hoạt và số đếm.
2. Có, nếu tài khoản đủ tuổi và có hành vi giá trị trong ngày 56–62. Giữ chân theo cửa sổ không loại vĩnh viễn người đã vắng một kỳ; yêu cầu liên tục là chỉ số khác và sẽ loại trường hợp vắng W4.
3. Khách xác nhận chỉ hoàn thành vai trò trong quy trình của đội dịch vụ, chưa chứng minh họ là một đội mới phù hợp và được giới thiệu vì giá trị. Cần theo dõi người mới hợp lệ, kích hoạt và nguồn không thưởng thay vì cộng mọi lời mời.
4. Nó cho thấy một mức tiến triển trong quy trình mua theo điều khoản của văn bản, chưa chứng minh thu tiền hay nhận giá trị. Gia hạn cần có kỳ mua trước và cơ hội quyết định tiếp tục khi đến hạn, không phải một ý định trước sử dụng.
5. Không thể quy riêng cho giá, vì hỗ trợ là yếu tố khác có thể làm thay đổi khả năng kích hoạt và mua. Giữ cùng hỗ trợ hoặc thiết kế thử nghiệm tách hai yếu tố, đồng thời ghi chi phí phục vụ.
6. Chưa nên: ít thao tác hơn có thể là kết quả tốt của tự động hóa. Đối chiếu kết quả lịch hẹn thật, độ chính xác, phản hồi và giữ chân qua chu kỳ nhu cầu thay vì coi mọi lượt mở là giá trị.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi quyết định ghi rõ phân khúc, nhu cầu, mô hình thu phí và phạm vi mở rộng đang xét.
- [ ] Đơn vị tài khoản, sự kiện kích hoạt và hành vi giá trị được định nghĩa; loại tài khoản nội bộ và thử tự động.
- [ ] W1, W4, W8 có mốc ngày rõ ràng theo tuổi tài khoản; mỗi kết quả kèm số đủ quan sát trên tổng cohort.
- [ ] Dữ liệu chưa đến hạn để riêng, lỗi thu thập được đánh dấu và không tự quy thành người rời bỏ.
- [ ] Bảng giữ chân ghi cả tỷ lệ kích hoạt, tử số và mẫu số; gộp cohort bằng số đếm thay vì trung bình không trọng số.
- [ ] Giới thiệu không thưởng được tách khỏi khuyến khích và lời mời công việc; người nhận được khử trùng lặp và gán nguồn duy nhất.
- [ ] Phễu giới thiệu có cửa sổ cho người gốc và người mới; phần không xác định nguồn được báo riêng.
- [ ] Báo cáo mua hàng nêu giá, gói, thuế, mức hỗ trợ, mẫu số và thời hạn quan sát; tiền hoàn và thử lại đã đối soát.
- [ ] Gia hạn chỉ tính tài khoản đã có cơ hội đến hạn; tiền thu không bị gọi là lợi nhuận khi chưa trừ chi phí liên quan.
- [ ] Ba tín hiệu chỉ được nối theo tài khoản nếu thật sự cùng tập dữ liệu; mẫu độc lập luôn được ghi nhãn riêng.
- [ ] Quyết định tách điều đã thấy, điều chưa biết và bước kiểm chứng; ngưỡng nội bộ có nhãn giả định, không bị coi là chuẩn PMF.
- [ ] Đã ghi chi phí hỗ trợ, nhánh nhu cầu ít lặp, người chịu trách nhiệm và điều kiện tiếp tục hoặc dừng mở rộng; chỉ thu dữ liệu cần thiết.

## Kết luận

Giữ chân cho biết giá trị có được lặp lại; giới thiệu tự nhiên cho biết người dùng có đưa giá trị đó đến người phù hợp khác; trả tiền cho biết có sự đánh đổi kinh tế ở một đề nghị cụ thể. Người quản lý sản phẩm cần giữ rõ mẫu số, cửa sổ thời gian, phân khúc và mức độ cam kết của từng bằng chứng. Từ đó mới có thể ưu tiên đúng điểm nghẽn, chọn thử nghiệm tiếp theo và mở rộng sản phẩm theo những gì dữ liệu thực sự hỗ trợ.

## Tài liệu tham khảo

1. [Amplitude — Build a retention analysis](https://amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-build). Tra cứu cách chọn sự kiện bắt đầu, sự kiện quay lại và phân khúc trong phân tích giữ chân.
2. [Mixpanel — Retention](https://docs.mixpanel.com/docs/reports/retention). Tra cứu giữ chân theo cửa sổ, tiêu chí “On” so với “On or After”, và cách nhận diện ô dữ liệu chưa hoàn tất.
3. [Stripe Billing — Analytics](https://docs.stripe.com/billing/subscriptions/analytics). Tra cứu định nghĩa chỉ số thuê bao, người đăng ký đang hoạt động, báo cáo giữ chân và cấu hình chỉ số; dùng để tránh trộn trạng thái thuê bao với giá trị sử dụng hoặc tiền thu thực tế.
