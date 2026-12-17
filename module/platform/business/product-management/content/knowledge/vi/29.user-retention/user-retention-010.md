# Đo mở rộng tài khoản, gia hạn và net revenue retention cho sản phẩm phù hợp

> **Trọng tâm bài học:** Đo mở rộng, gia hạn và NRR bằng đúng đơn vị tài khoản, tập đầu kỳ và tập đến hạn, rồi dùng kết quả để đặt giả thuyết sản phẩm. **Nguyên tắc cốt lõi:** Khóa mẫu số trước khi tính, đối soát các thành phần doanh thu và luôn đọc NRR cùng GRR, giữ lại tài khoản và bằng chứng giá trị sử dụng.

## Mục tiêu học tập

- Phân biệt tài khoản, người dùng và hợp đồng để chọn đúng đơn vị đo cho mô hình sản phẩm.
- Thiết lập tập đầu kỳ, tập đến hạn, cơ sở MRR và quy tắc dữ liệu đến muộn trong hợp đồng đo lường.
- Tính và đối soát NRR, GRR, giữ lại tài khoản và các tỷ lệ gia hạn trên dữ liệu cụ thể.
- Xử lý trường hợp chờ gia hạn, tài khoản mới, tái kích hoạt và mẫu số bằng 0 mà không làm sai tỷ lệ.
- Thiết kế giả thuyết và phép kiểm chứng sản phẩm từ phân rã doanh thu, có chỉ số bảo vệ và giới hạn kết luận nhân quả.

Một sản phẩm có thể tăng doanh thu nhờ bán cho khách mới trong khi các tài khoản cũ liên tục thu hẹp hoặc rời đi. Ngược lại, vài khách hàng lớn mua thêm có thể che khuất việc nhiều tài khoản nhỏ không còn nhận được giá trị. Người quản lý sản phẩm cần nhìn đồng thời việc khách hàng tiếp tục sử dụng, quyết định gia hạn và thay đổi doanh thu trong cùng một tập tài khoản.

Bài học này trình bày cách chọn và đo mở rộng tài khoản, gia hạn và net revenue retention (NRR) cho sản phẩm có quan hệ thương mại lặp lại. Mục đích là biến số liệu thành quyết định về vấn đề người dùng, định vị, ưu tiên tính năng và lộ trình, thay vì chỉ tìm một tỷ lệ doanh thu đẹp. Các số liệu tình huống dưới đây hoàn toàn giả định, dùng để học cách tính và diễn giải.

## 1. Chọn đúng đối tượng và mô hình sản phẩm

### Tài khoản, người dùng và hợp đồng không phải một đơn vị

Trong phần mềm quản lý công việc bán cho doanh nghiệp, một công ty có thể trả tiền cho ba không gian làm việc, hai hợp đồng và 120 người dùng. Nếu xem mỗi không gian làm việc là một khách hàng, việc công ty chuyển nhóm từ nơi này sang nơi khác có thể bị ghi nhầm thành một lần mất khách và một lần có khách mới.

Trước khi đo, thống nhất:

- **Tài khoản thương mại:** đơn vị khách hàng dùng để quyết định giữ chân và mở rộng. Có thể là doanh nghiệp mẹ hoặc pháp nhân mua hàng, tùy quan hệ kinh doanh thực tế.
- **Người dùng:** cá nhân sử dụng sản phẩm trong tài khoản. Người dùng rời đi chưa chắc làm tài khoản chấm dứt hợp đồng.
- **Hợp đồng hoặc thuê bao:** thỏa thuận về gói, thời hạn và thanh toán. Một tài khoản có thể có nhiều hợp đồng với ngày gia hạn khác nhau.
- **Doanh thu định kỳ chuẩn hóa:** giá trị định kỳ đưa về cùng đơn vị thời gian và chính sách đo. MRR là giá trị định kỳ theo tháng; ARR là giá trị quy đổi theo năm theo quy ước đã công bố.

Nếu đo ở cấp hợp đồng, phải ghi rõ đó là tỷ lệ gia hạn hợp đồng. Không gọi tỷ lệ này là gia hạn tài khoản khi một tài khoản có thể gia hạn một hợp đồng nhưng hủy hợp đồng khác.

### Khi bộ chỉ số này phù hợp

| Mô hình | Mức độ phù hợp | Cách dùng và giới hạn |
|---|---|---|
| Phần mềm doanh nghiệp thu phí theo ghế, gói hoặc tiện ích bổ sung | Phù hợp | Tài khoản có thể giữ nguyên, tăng hoặc giảm quy mô mua trong thời gian dài |
| Thuê bao cá nhân theo tháng hoặc năm | Phù hợp nếu có cơ hội mở rộng thực sự | Gia hạn và duy trì trả phí thường dễ diễn giải hơn mở rộng nếu chỉ có một gói cố định |
| Dịch vụ tính phí theo mức sử dụng | Có thể dùng với định nghĩa chặt | Phải phân biệt cam kết tối thiểu với mức sử dụng thực tế; mùa vụ có thể làm số đo biến động mạnh |
| Sàn giao dịch thu phí trên giao dịch | Chỉ dùng biến thể được đặt tên rõ | Có thể đo doanh thu từ cùng nhóm người bán, nhưng không tự coi tổng giá trị giao dịch là doanh thu định kỳ |
| Sản phẩm mua một lần, quảng cáo hoặc ứng dụng miễn phí | Thường không phù hợp với NRR thuê bao | Ưu tiên mua lại, hoạt động lặp lại, giữ chân theo hành vi hoặc doanh thu theo cohort phù hợp |

Không ép mọi sản phẩm phải có NRR. Nếu sản phẩm không có dòng giá trị thương mại lặp lại đủ so sánh, một tỷ lệ mang nhãn NRR có thể làm người đọc hiểu sai. Hãy chọn chỉ số theo mô hình tạo giá trị và cách thu tiền.

## 2. Ba câu hỏi cần đo riêng

### Mở rộng tài khoản: khách hàng hiện có mua thêm gì?

**Expansion** là phần tăng giá trị định kỳ của một tài khoản đã thuộc tập khách hàng đầu kỳ. Nguồn tăng có thể gồm:

- Thêm ghế trả phí cho bộ phận mới.
- Nâng cấp gói vì cần phân quyền, cộng tác hoặc khả năng tích hợp.
- Mua tiện ích bổ sung.
- Tăng mức sử dụng tính phí theo chính sách của sản phẩm.
- Tăng đơn giá hoặc kết thúc ưu đãi.

Hai nguồn cuối cần được tách để diễn giải. Tăng doanh thu do sử dụng sâu hơn có ý nghĩa khác tăng doanh thu chỉ vì thay đổi giá. Chúng có thể cùng xuất hiện trong NRR, nhưng không cùng chứng minh sản phẩm đã giải quyết vấn đề người dùng tốt hơn.

### Gia hạn: đến hạn thì khách hàng có tiếp tục cam kết không?

**Renewal** là việc tiếp tục hợp đồng hoặc thuê bao ở thời điểm đến hạn theo chính sách đo đã thống nhất. Một khách hàng gia hạn nhưng giảm từ 100 xuống 60 ghế vẫn là gia hạn về mặt số tài khoản, đồng thời là thu hẹp về doanh thu.

Với hợp đồng tự gia hạn, việc hệ thống phát sinh hóa đơn chưa đủ để kết luận thanh toán thành công hay khách hàng còn hài lòng. Cần phân biệt hợp đồng đã gia hạn, quyền sử dụng còn hiệu lực, khoản phải thu và tiền đã thu.

### NRR: cùng một tập khách hàng còn tạo ra bao nhiêu giá trị định kỳ?

**Net revenue retention**, hay tỷ lệ giữ lại doanh thu thuần, so sánh giá trị định kỳ cuối kỳ với đầu kỳ của **cùng các tài khoản có doanh thu định kỳ dương tại đầu kỳ**. Chỉ số bao gồm tác động của mở rộng, thu hẹp và mất khách trong tập đó, không bao gồm tài khoản mới ngoài tập đầu kỳ.

NRR giúp trả lời: “Nếu không tính khách mới, tập khách hàng này đã lớn lên hay nhỏ đi về giá trị định kỳ?” Nó không trả lời đầy đủ “bao nhiêu người còn dùng sản phẩm?”, “khách hàng có hài lòng không?” hay “kinh doanh có lợi nhuận không?”.

## 3. Lập hợp đồng đo lường trước khi viết dashboard

Một công thức đúng vẫn cho kết luận sai nếu đầu vào không cùng phạm vi. PM cần thống nhất với dữ liệu, tài chính và bộ phận phụ trách khách hàng một bản mô tả đo lường ngắn.

### Các quyết định bắt buộc

| Thành phần | Quyết định phải ghi rõ |
|---|---|
| Đơn vị khách hàng | Tài khoản mẹ, pháp nhân hay không gian làm việc; cách xử lý tách và gộp |
| Tập đầu kỳ | Tài khoản có giá trị định kỳ dương tại thời điểm bắt đầu; loại thử nghiệm miễn phí |
| Kỳ đo | Thời điểm đầu, cuối và múi giờ; ví dụ cuối tháng này so với cuối tháng trước |
| Cơ sở doanh thu | Giá trị thuê bao đang hiệu lực, giá trị cam kết hay doanh thu sử dụng; không trộn các cơ sở |
| Đơn vị tiền và thời gian | MRR hoặc ARR; một đồng tiền báo cáo; quy tắc quy đổi |
| Thành phần được tính | Phí thuê bao, ghế, tiện ích; cách xử lý giảm giá định kỳ và tín dụng |
| Thành phần không được tính | Phí triển khai một lần, thuế thu hộ và các khoản ngoài định nghĩa định kỳ |
| Hiệu lực thay đổi | Ngày hợp đồng hoặc gói mới bắt đầu, không mặc nhiên lấy ngày người bán nhập CRM |
| Mất khách | Khi nào giá trị định kỳ trở về 0; phân biệt yêu cầu hủy với ngày hủy có hiệu lực |
| Gia hạn | Đơn vị gia hạn, ngày đến hạn, cửa sổ theo dõi, gia hạn một phần và trạng thái chờ |
| Dữ liệu đến muộn | Khi nào khóa kỳ, khi nào tính lại và cách ghi chú thay đổi số đã công bố |

Ví dụ, hợp đồng 120 triệu đồng cho 12 tháng được chuẩn hóa thành MRR 10 triệu đồng khi đang có hiệu lực, nếu đây là quy ước đã chọn. Thu 120 triệu ngay đầu năm không làm MRR tháng thu tiền thành 120 triệu rồi các tháng sau thành 0. Tương tự, khách còn hợp đồng nhưng thanh toán trễ không tự động trở thành churn trong thước đo giá trị hợp đồng; tình trạng nợ cần một trường và cảnh báo riêng.

Nếu có ngoại tệ, có thể cung cấp thêm NRR ở tỷ giá cố định, dùng cùng tỷ giá tham chiếu cho cả hai thời điểm. Không để biến động tỷ giá bị diễn giải thành mở rộng sản phẩm. Với doanh thu theo mức sử dụng, ghi rõ đang dùng doanh thu sử dụng của kỳ, bình quân một cửa sổ hay giá trị cam kết; không đổi cách tính chỉ vì tháng hiện tại bất lợi.

Các tỷ lệ tháng, quý và 12 tháng phải được gắn nhãn khác nhau. NRR một tháng không thể tự nhân lên thành NRR một năm. Tính chỉ số 12 tháng từ tập đầu kỳ của chính cửa sổ 12 tháng đó; không nhân các tỷ lệ tháng có tập khách hàng đầu kỳ khác nhau.

### Luồng xây dựng và kiểm chứng báo cáo

```mermaid
flowchart TD
    A["Chốt đơn vị tài khoản và cơ sở MRR"] --> B["Khóa tập đầu kỳ và tập đến hạn riêng"]
    B --> C["Tổng hợp hợp đồng và nối hai ảnh chụp"]
    C --> D{"Dữ liệu đủ và đối soát khớp?"}
    D -->|Không| E["Gắn cảnh báo và sửa nguồn dữ liệu"]
    E --> C
    D -->|Có| F["Tính NRR, GRR và giữ lại tài khoản"]
    D -->|Có| G["Tính gia hạn và hiển thị trạng thái chờ"]
    F --> H["Phân tích phân khúc và bằng chứng sử dụng"]
    G --> H
    H --> I["Kiểm chứng giả thuyết và theo dõi chỉ số bảo vệ"]
```

Hai nhánh tính toán dùng chung dữ liệu hợp đồng nhưng không chung mẫu số. Nhánh sửa dữ liệu quay lại bước tổng hợp, không tự loại tài khoản thiếu dữ liệu khỏi cohort để báo cáo sớm.

## 4. Tính NRR và các chỉ số đối trọng

### Định nghĩa theo hai ảnh chụp

Gọi:

- `B`: tập tài khoản có doanh thu định kỳ dương ở đầu kỳ.
- `r0(i)`: giá trị định kỳ đầu kỳ của tài khoản `i` thuộc `B`.
- `r1(i)`: giá trị định kỳ cuối kỳ của chính tài khoản đó, bằng 0 nếu đã mất khách theo định nghĩa.
- `R0`: tổng `r0(i)` của `B`.
- `R1`: tổng `r1(i)` của `B`.

Khi `R0 > 0`:

```text
NRR = R1 / R0 × 100%

Expansion   = Σ max(r1(i) - r0(i), 0)
Contraction = Σ (r0(i) - r1(i)) với 0 < r1(i) < r0(i)
Churn       = Σ r0(i) với r1(i) = 0

R1 = R0 + Expansion - Contraction - Churn
NRR = (R0 + Expansion - Contraction - Churn) / R0 × 100%
```

Đây là cách phân rã **thay đổi ròng giữa hai ảnh chụp**, mỗi tài khoản thuộc một nhóm thay đổi. Nếu một tài khoản nâng gói rồi hạ gói trong kỳ, ảnh chụp chỉ phản ánh kết quả cuối cùng. Muốn nghiên cứu hành trình trong kỳ phải xem thêm nhật ký sự kiện, không cộng toàn bộ sự kiện vào bảng phân rã ảnh chụp rồi kỳ vọng luôn đối soát được.

Tài khoản thuộc `B` có thể hủy rồi quay lại trước cuối kỳ. Giá trị cuối kỳ của nó vẫn nằm trong NRR theo cách đo ảnh chụp này. Một tài khoản đã rời đi từ trước đầu kỳ, có `r0 = 0`, rồi quay lại trong kỳ thì không thuộc `B`; hãy báo cáo tái kích hoạt ngoài cohort riêng, không đưa vào tử số mà thiếu ở mẫu số.

Nếu `R0 = 0`, ghi “không áp dụng” hoặc “không xác định”, không gán NRR bằng 0% hay 100%.

### Hai chỉ số giúp tránh đọc lệch NRR

**Gross revenue retention (GRR)** loại phần mở rộng để cho biết bao nhiêu doanh thu đầu kỳ được giữ lại:

```text
GRR = (R0 - Contraction - Churn) / R0 × 100%
    = Σ min(r0(i), r1(i)) / R0 × 100%
```

Với định nghĩa trên và các giá trị không âm, GRR không vượt 100%. NRR có thể vượt 100% khi mở rộng lớn hơn thu hẹp cộng mất khách.

**Tỷ lệ giữ lại tài khoản trả phí giữa hai thời điểm** cho biết số tài khoản trong tập đầu kỳ còn giá trị định kỳ dương cuối kỳ:

```text
Giữ lại tài khoản = Số tài khoản thuộc B có r1(i) > 0 / Số tài khoản thuộc B × 100%
```

Chỉ số này cũng thường được gọi là logo retention. Nó không phải tỷ lệ gia hạn: mẫu số gồm toàn bộ tài khoản đầu kỳ, kể cả các tài khoản chưa đến hạn gia hạn trong kỳ.

### Ví dụ xuyên suốt: phần mềm quản lý công việc cho doanh nghiệp

Xét tám tài khoản trả phí tại đầu tháng. Đơn vị tất cả các giá trị dưới đây là **triệu đồng MRR**. Bảng ghi giá trị có hiệu lực ở đầu và cuối tháng, không ghi tiền thu trong tháng. Không có ngoại tệ, khoản một lần hay tài khoản bị gộp/tách.

| Tài khoản | MRR đầu kỳ | MRR cuối kỳ | Diễn biến ròng | Có kỳ gia hạn đến hạn trong tháng? |
|---|---:|---:|---|---|
| A | 40 | 52 | Mua thêm ghế và gia hạn | Có, đã gia hạn |
| B | 30 | 30 | Giữ nguyên và gia hạn | Có, đã gia hạn |
| C | 20 | 14 | Gia hạn với ít ghế hơn | Có, đã gia hạn |
| D | 10 | 0 | Không gia hạn, hợp đồng đã hết hiệu lực | Có, không gia hạn |
| E | 25 | 25 | Giữ nguyên | Không |
| F | 15 | 21 | Mua thêm tiện ích | Không |
| G | 10 | 0 | Chấm dứt sớm, đã có hiệu lực | Không |
| H | 50 | 50 | Giữ nguyên | Không |
| **Tổng tập đầu kỳ** | **200** | **192** | | |

Trong ví dụ này, mọi lần gia hạn đều là toàn bộ hợp đồng duy nhất của tài khoản. Kết quả gia hạn A, B, C, D đã được xác định, không có trường hợp chờ xử lý.

Phân rã thay đổi:

- Mở rộng: A tăng 12 và F tăng 6, tổng **18**.
- Thu hẹp: C giảm **6**.
- Mất khách: D và G mất 10 mỗi tài khoản, tổng **20**.
- Kiểm tra: `200 + 18 - 6 - 20 = 192`.

Do đó:

```text
NRR = 192 / 200 = 96%
GRR = (200 - 6 - 20) / 200 = 87%
Giữ lại tài khoản = 6 / 8 = 75%
Tỷ lệ mở rộng trên doanh thu đầu kỳ = 18 / 200 = 9%
```

Nếu cùng tháng có tài khoản mới I với MRR 40, tổng MRR cuối tháng của doanh nghiệp là `192 + 40 = 232`, tăng 16% so với 200. Nhưng NRR vẫn là 96%, không phải 116%. Kết luận đúng là việc mua mới đã bù được phần suy giảm của tập đầu kỳ; chưa thể kết luận giữ chân tốt hơn.

Chênh lệch giữa NRR 96% và GRR 87% là **9 điểm phần trăm**, đúng bằng phần mở rộng chia cho doanh thu đầu kỳ. Không gọi chênh lệch này là “tăng 9%” khi đang nói về khoảng cách giữa hai tỷ lệ.

## 5. Đo gia hạn bằng đúng tập đến hạn

### Tỷ lệ gia hạn theo số tài khoản

Với ví dụ trên:

```text
Số tài khoản đến hạn gia hạn = 4, gồm A, B, C, D
Số tài khoản đã gia hạn = 3, gồm A, B, C
Tỷ lệ gia hạn tài khoản = 3 / 4 = 75%
```

Tài khoản G không đến hạn nhưng chấm dứt sớm. G ảnh hưởng NRR và giữ lại tài khoản, nhưng không thuộc mẫu số tỷ lệ gia hạn đến hạn trong tháng. Tài khoản H vẫn trả phí nhưng chưa đến hạn, nên không được tính là một lần gia hạn thành công của tháng này.

Nếu một tài khoản có nhiều hợp đồng, có thể cần hai báo cáo: tỷ lệ gia hạn theo hợp đồng và kết quả gia hạn ở cấp tài khoản. Quy tắc gia hạn một phần phải được viết trước khi đếm.

### Tỷ lệ gia hạn theo giá trị

Số tài khoản không phản ánh quy mô hợp đồng. Với tập đến hạn A, B, C, D, giá trị trước gia hạn quy đổi theo tháng là `40 + 30 + 20 + 10 = 100`.

Có thể công bố hai thước đo được đặt tên rõ:

1. **Giá trị gia hạn giữ lại, không tính mở rộng:** chặn giá trị sau gia hạn của từng tài khoản ở mức trước gia hạn. Tử số là `40 + 30 + 14 + 0 = 84`; tỷ lệ là **84%**.
2. **Giá trị sau gia hạn, có tính mở rộng:** tử số là `52 + 30 + 14 + 0 = 96`; tỷ lệ là **96%**.

Cả hai dùng cùng tập đến hạn, cùng đơn vị giá trị và cùng thời điểm hợp đồng mới có hiệu lực. Không gọi chung cả hai là “revenue renewal rate” mà không giải thích. Tỷ lệ thứ hai trùng NRR 96% trong bảng là ngẫu nhiên: NRR dùng cả tám tài khoản, còn phép đo gia hạn chỉ dùng bốn tài khoản đến hạn.

Không so trực tiếp tổng giá trị hợp đồng ba năm mới ký với tổng giá trị hợp đồng một năm cũ. Chuẩn hóa cùng cơ sở, chẳng hạn giá trị định kỳ theo tháng hoặc năm. Nếu có lộ trình tăng giá qua các năm, phải ghi rõ lấy giá trị tại thời điểm nào; không tùy chọn năm có doanh thu cao nhất.

### Xử lý gia hạn sớm, chờ và tự động

- **Gia hạn sớm:** giữ tài khoản trong nhóm kỳ đến hạn ban đầu để tránh làm đẹp tháng chốt sớm rồi làm xấu tháng đến hạn. Có thể báo cáo thêm ngày ký để quản trị công việc, nhưng không thay thế nhóm đo kết quả.
- **Gia hạn muộn:** ghi trạng thái chờ, theo dõi đến hết cửa sổ đã chọn và cập nhật kết quả có lưu dấu phiên bản.
- **Thanh toán thất bại:** tách trạng thái thu tiền khỏi trạng thái hợp đồng, theo dõi khả năng mất khách do vấn đề thanh toán theo quy tắc quyền sử dụng thực tế.
- **Tự gia hạn:** đo cả số hợp đồng tiếp tục và các tín hiệu giá trị, hủy sớm, hoàn tiền hoặc khiếu nại; tính tự động không phải bằng chứng về sự hài lòng.

Ví dụ, có 100 hợp đồng đến hạn, 70 gia hạn, 20 không gia hạn và 10 chưa có kết quả. Không báo `70 / 90 = 77,8%` như tỷ lệ của toàn bộ nhóm mà không nêu việc loại 10 hợp đồng. Hãy hiển thị 70 thành công, 20 thất bại, 10 đang chờ; tỷ lệ đã xác nhận thành công trên toàn nhóm là 70%, còn kết quả cuối có thể nằm từ 70% đến 80% nếu mỗi trường hợp chờ chỉ có hai kết quả cuối.

Nếu dùng cửa sổ chờ 30 ngày, ghi rõ thời điểm chốt và chỉ so các nhóm đã có đủ 30 ngày theo dõi. Quy ước chờ để đo kết quả không tự kéo dài hiệu lực hợp đồng hay trì hoãn ghi nhận mất khách trong nguồn dữ liệu vận hành.

## 6. Đo mở rộng mà không nhầm với tăng giá hoặc ép mua

NRR cho biết kết quả tổng hợp. Để hiểu cơ chế, cần thêm các chỉ số mở rộng có mẫu số và ý nghĩa rõ.

| Chỉ số | Cách tính hoặc quan sát | Câu hỏi hỗ trợ |
|---|---|---|
| Tỷ lệ tài khoản mở rộng | Số tài khoản thuộc tập đầu kỳ có MRR cuối kỳ lớn hơn đầu kỳ / số tài khoản đầu kỳ | Mở rộng có phổ biến hay chỉ tập trung ở vài tài khoản? |
| Tỷ lệ doanh thu mở rộng | MRR mở rộng của tập đầu kỳ / MRR đầu kỳ | Mở rộng đóng góp bao nhiêu so với nền doanh thu? |
| Mở rộng theo nguồn | Ghế, mức sử dụng, gói, tiện ích, giá và giảm giá | Khách mua thêm giá trị nào, phần nào chỉ do chính sách thương mại? |
| Thời gian đến mở rộng đầu tiên | Từ khi trả phí đến lần mở rộng có hiệu lực | Sau khi đạt giá trị nào khách bắt đầu mở rộng? |
| Sử dụng phần đã mua thêm | Tỷ lệ ghế mới hoạt động hoặc tiện ích mới tạo được kết quả | Mở rộng có đi cùng giá trị được sử dụng không? |
| Độ bền mở rộng | Phần mở rộng còn được giữ sau một cửa sổ theo dõi xác định | Mua thêm có tồn tại hay bị giảm lại ngay? |

Trong ví dụ, A và F mở rộng nên tỷ lệ tài khoản mở rộng trên tập đầu kỳ là `2 / 8 = 25%`. Nếu tính trên sáu tài khoản còn trả phí cuối kỳ thì là `2 / 6 ≈ 33,3%`. Hai tỷ lệ có mẫu số khác nhau; phải giữ nhãn và không đổi mẫu số giữa các kỳ.

Để đo thời gian đến mở rộng đầu tiên, nhiều tài khoản chưa mở rộng vẫn là quan sát hợp lệ. Không chỉ lấy trung bình thời gian của các tài khoản đã mở rộng rồi kết luận cho toàn bộ khách hàng. Có thể bắt đầu bằng tỷ lệ mở rộng trong 90 ngày của các cohort đã có đủ 90 ngày theo dõi, rồi dùng phân tích thời gian đến sự kiện nếu cần sâu hơn.

Khi đồng thời đổi giá và số ghế, phần tăng cần được phân bổ theo một quy tắc nhất quán. Ví dụ, tính ảnh hưởng số lượng ở đơn giá cũ trước, rồi tính ảnh hưởng giá trên số lượng mới. Ghi thứ tự đó để tổng các phần đối soát được. Không vừa tính toàn bộ chênh lệch cho “tăng giá” vừa tính lại toàn bộ cho “thêm ghế”.

Một chiến dịch ép nâng gói có thể cải thiện MRR ngắn hạn nhưng tăng hủy và khiếu nại ở lần gia hạn kế tiếp. Khi đánh giá mở rộng, đặt thêm chỉ số bảo vệ như mức sử dụng sau mua, hoàn tiền, thu hẹp, tỷ lệ gia hạn và lý do hủy. Không dùng việc gây khó hủy hoặc thu tiền ngoài kỳ vọng của khách hàng để đạt chỉ tiêu giữ chân.

## 7. Đọc kết quả theo phân khúc và chuyển thành giả thuyết sản phẩm

### Không lấy một ngưỡng NRR làm chuẩn chung

NRR chịu ảnh hưởng của giá, độ trưởng thành, chu kỳ hợp đồng và khả năng mở rộng của mô hình. Một sản phẩm một gói cố định có trần mở rộng khác phần mềm doanh nghiệp bán thêm nhiều bộ phận. Vì vậy, NRR trên 100% không tự chứng minh sản phẩm khỏe, và NRR dưới 100% không tự xác định nguyên nhân cần sửa.

So sánh hữu ích trước hết là cùng định nghĩa, cùng cửa sổ, cùng loại khách hàng và có xét mùa vụ. Dashboard phải cho thấy cả quy mô mẫu lẫn số tuyệt đối. Một tài khoản lớn thay đổi có thể làm tỷ lệ của nhóm nhỏ dao động mạnh.

### Các lát cắt ưu tiên

- **Phân khúc và quy mô lúc đầu kỳ:** doanh nghiệp nhỏ, vừa, lớn; tránh dùng quy mô sau mở rộng để phân nhóm rồi kết luận nhóm lớn vốn giữ chân tốt hơn.
- **Cohort bắt đầu trả phí:** giúp phân biệt khách mới chưa đạt giá trị với khách lâu năm đã ổn định.
- **Gói và phương thức thu phí:** theo ghế, theo mức sử dụng hoặc gói cố định.
- **Kênh thu hút và lời hứa định vị ban đầu:** kiểm tra liệu có bán cho nhóm nhu cầu không phù hợp.
- **Mức đạt giá trị trong sản phẩm:** hoàn tất quy trình cốt lõi, triển khai cho bộ phận thứ hai, tích hợp vào công việc thật.

Nếu NRR toàn bộ tăng, vẫn xem NRR từng phân khúc: tỷ trọng doanh thu có thể dịch chuyển sang nhóm vốn có khả năng mở rộng cao hơn mà không nhóm nào cải thiện. Không lấy trung bình đơn giản các tỷ lệ NRR của nhóm; NRR toàn bộ được tính từ tổng giá trị cuối kỳ chia tổng giá trị đầu kỳ, tương đương bình quân có trọng số theo doanh thu đầu kỳ.

### Từ mẫu số liệu đến hành động

| Tín hiệu | Giả thuyết cần kiểm chứng | Công việc sản phẩm có thể ưu tiên sau kiểm chứng |
|---|---|---|
| NRR tốt nhưng GRR và giữ lại tài khoản giảm | Một vài khách lớn mở rộng đang che churn ở nhóm nhỏ | Phân tích phân khúc rời đi, sửa bước đạt giá trị đầu tiên hoặc điều chỉnh định vị |
| Gia hạn tài khoản tốt nhưng giá trị gia hạn giảm | Khách còn nhu cầu nhưng số ghế/gói đang vượt giá trị nhận được | Kiểm tra ghế ít dùng, giá trị từng vai trò, quy mô triển khai và thiết kế gói |
| Mở rộng tăng do tăng giá, sử dụng không tăng | Doanh thu tăng chưa đi cùng giá trị sản phẩm | Theo dõi phản ứng và lần gia hạn kế tiếp trước khi mở rộng thay đổi giá |
| Sử dụng cốt lõi ổn nhưng gia hạn giảm | Có thể có rào cản ngân sách, mua sắm, hỗ trợ hoặc người bảo trợ rời công ty | Phỏng vấn theo lý do, cải thiện minh chứng giá trị và hành trình quản trị tài khoản |
| Gia hạn doanh nghiệp tốt, khó mở rộng sang bộ phận khác | Giá trị ở nhóm đầu tiên chưa chuyển được sang nhóm kế tiếp | Kiểm chứng nhu cầu cộng tác, phân quyền, quản trị và triển khai nhiều nhóm |

Các hàng trên là giả thuyết, không phải kết luận nhân quả. Khách dùng tích hợp nhiều hơn có thể có NRR cao vì họ lớn hơn hoặc đã gắn bó hơn, chứ chưa chắc vì tính năng tích hợp tạo ra giữ chân.

Ví dụ, PM có thể đặt giả thuyết: “Tài khoản đã hoàn tất quy trình cốt lõi ở nhóm đầu tiên nhưng chưa mời nhóm thứ hai bị cản bởi thiết lập quyền truy cập.” Trước khi đưa một bộ tính năng phân quyền lớn vào lộ trình, hãy:

1. Xác nhận trong dữ liệu rằng có đủ tài khoản đúng tình huống, không chỉ vài khách lớn đặc biệt.
2. Trao đổi với người quản trị và người dùng để hiểu bước bị kẹt và cách họ đang xử lý.
3. Thử một thay đổi hẹp giúp cấu hình nhóm thứ hai, với nhóm so sánh phù hợp nếu có thể.
4. Theo dõi việc nhóm thứ hai đạt giá trị, mức sử dụng sau mua thêm và doanh thu mở rộng có hiệu lực.
5. Chờ đủ cửa sổ để xem mở rộng có được giữ và gia hạn không xấu đi.

Nếu thử nghiệm ở cấp tài khoản, phân nhóm và phân tích ở cấp tài khoản để tránh coi hàng trăm người dùng trong một doanh nghiệp là hàng trăm quan sát độc lập. NRR và gia hạn thường phản hồi chậm; dùng tín hiệu hành vi sớm để học nhanh, nhưng không tuyên bố đã tăng NRR chỉ vì số lời mời đồng đội tăng.

## 8. Tổ chức dữ liệu và nhịp ra quyết định

### Bộ dữ liệu tối thiểu

Một bảng ảnh chụp tài khoản có thể chứa:

```text
account_id                  mã tài khoản thương mại ổn định
snapshot_at                 thời điểm ảnh chụp và múi giờ
recurring_value             giá trị định kỳ theo cơ sở đã chọn
currency                    tiền tệ gốc
reporting_recurring_value   giá trị đã chuẩn hóa để tính tỷ lệ
plan_at_snapshot            gói đang có hiệu lực
segment_at_period_start     phân khúc khóa tại đầu kỳ
```

Bảng hợp đồng hoặc sự kiện đi kèm cần mã hợp đồng, ngày bắt đầu/kết thúc hiệu lực, ngày đến hạn gia hạn ban đầu, giá trị trước/sau gia hạn, ngày xác nhận và trạng thái chờ/thành công/thất bại. Nếu có nhiều hợp đồng cho một tài khoản, tổng hợp về cấp tài khoản trước khi tính NRR để không đếm lặp.

Sự kiện mua thêm ghi trong hệ thống bán hàng không thay thế ảnh chụp giá trị đã có hiệu lực. Nhật ký hành vi sản phẩm dùng để giải thích trải nghiệm; hệ thống hợp đồng và thanh toán dùng để xác nhận thay đổi thương mại. Cần nối bằng mã ổn định, không nối tùy tiện theo tên doanh nghiệp hoặc email cá nhân.

### Kiểm tra trước khi công bố

- Tập đầu kỳ được giữ cố định trong suốt phép tính; tài khoản mới không lọt vào tử số NRR.
- Mỗi tài khoản chỉ xuất hiện một lần sau khi tổng hợp, không bị nhân dòng bởi phép nối nhiều hợp đồng với nhiều người dùng.
- Các tài khoản hết hiệu lực vẫn có mặt với giá trị cuối kỳ bằng 0; không bị mất khỏi bảng vì chỉ đọc danh sách tài khoản đang hoạt động.
- `R1 = R0 + mở rộng - thu hẹp - mất khách` đối soát được theo quy tắc ảnh chụp.
- Tổng MRR cuối kỳ toàn doanh nghiệp đối soát được với tập đầu kỳ còn lại, khách mới và tái kích hoạt ngoài tập đầu kỳ; chênh lệch tỷ giá hoặc phân loại phải được giải thích riêng.
- Phí một lần, giảm giá, thay đổi kỳ thanh toán và ngoại tệ tuân theo cùng chính sách.
- Số tài khoản đến hạn bằng tổng thành công, thất bại và đang chờ trong báo cáo gia hạn tại thời điểm chốt.
- Các nhóm được so sánh có đủ thời gian theo dõi tương đương.

Đây là kiểm tra tính đúng của phép đo, không phải lý do chỉ báo cáo các tài khoản có dữ liệu đẹp. Thiếu dữ liệu phải thành cảnh báo chất lượng và có người chịu trách nhiệm xử lý.

### Một nhịp vận hành thực tế

**Hằng tuần:** xem các tài khoản sắp đến hạn, dấu hiệu giảm sử dụng, thay đổi người quản trị, ghế chưa dùng và các vấn đề hỗ trợ chưa giải quyết. Không đợi hết kỳ mới tìm hiểu một tài khoản lớn đã rời đi.

**Hằng tháng:** chốt tập đầu kỳ, đối soát doanh thu, phân rã NRR/GRR, xem kết quả gia hạn đủ thời gian theo dõi và phân tích các thay đổi đáng kể theo phân khúc.

**Theo chu kỳ lộ trình:** tổng hợp các lý do mất khách và cơ hội mở rộng đã được kiểm chứng. So sánh chi phí làm tính năng với số tài khoản bị ảnh hưởng, giá trị có thể giữ lại hoặc mở rộng và mức tin cậy của bằng chứng. Theo dõi kết quả sau khi phát hành, không dùng doanh thu của mọi tài khoản có tiếp xúc tính năng để tự nhận toàn bộ công lao.

PM chịu trách nhiệm liên kết số liệu với vấn đề và ưu tiên sản phẩm. Nhóm dữ liệu chịu trách nhiệm logic và chất lượng phép tính; tài chính xác nhận cơ sở giá trị; nhóm phụ trách khách hàng bổ sung bối cảnh gia hạn. Cần có một người sở hữu định nghĩa cuối cùng và lịch sử thay đổi để tránh mỗi nhóm báo một NRR khác nhau.

## 9. Sản phẩm mẫu: bản chốt giữ chân để quyết định ưu tiên

### Bối cảnh và đầu vào

PM phần mềm quản lý công việc phải quyết định có đưa tính năng hỗ trợ triển khai nhóm thứ hai vào lộ trình hay tập trung sửa nguyên nhân giảm ghế. Dùng nguyên bảng A–H ở mục 4, tài khoản mới I có MRR 40 và kết quả gia hạn A–D ở mục 5. Trong bản mẫu này, kỳ đo là tháng 01/2026; hai ảnh chụp tại 00:00 ngày 01/01 và 01/02 theo Asia/Ho_Chi_Minh, đơn vị triệu đồng MRR hiệu lực, không có tỷ giá hay phí một lần. Mỗi tài khoản có một hợp đồng; mọi thay đổi trong bảng đã có hiệu lực ở ảnh chụp cuối kỳ. Chưa có bằng chứng hành vi hoặc phỏng vấn để xác nhận nguyên nhân.

### Đầu ra hoàn chỉnh: bản chốt và quy tắc nghiệm thu

| Thành phần bản chốt | Giá trị và cách đọc |
|---|---|
| Phạm vi NRR | A–H; đầu kỳ 200, cuối kỳ cùng tập 192; loại I khỏi cả tử số lẫn mẫu số |
| Cầu nối MRR cùng tập | Mở rộng 18, thu hẹp 6, mất khách 20; `200 + 18 - 6 - 20 = 192` |
| Bộ chỉ số giữ lại | NRR 96%; GRR 87%; giữ lại tài khoản 6/8 = 75% |
| Mở rộng | A và F mở rộng; 2/8 = 25% tài khoản đầu kỳ, 18/200 = 9% doanh thu đầu kỳ |
| Phạm vi gia hạn | A–D đến hạn; 3 thành công, 1 thất bại, 0 chờ; tỷ lệ tài khoản 75% |
| Giá trị gia hạn | Nền trước gia hạn 100; giữ lại không tính mở rộng 84/100 = 84%; có mở rộng 96/100 = 96% |
| Tăng trưởng toàn doanh nghiệp | MRR cuối kỳ 232, tăng 16%; khách mới 40 bù phần giảm 8 của tập cũ |
| Chất lượng dữ liệu | Đủ 8 tài khoản đầu kỳ, 4 tài khoản đến hạn; cầu nối khớp; không có trạng thái chờ |
| Kết luận được phép | Tập đầu kỳ giảm 4% giá trị MRR; chưa có kỳ so sánh tương đương để kết luận xu hướng giữ chân đã tốt hơn hay xấu đi |
| Quyết định ưu tiên hiện tại | Chưa chốt xây tính năng lớn. Kiểm chứng rào cản mở rộng và lý do C giảm ghế trước khi so sánh giá trị, chi phí và độ tin cậy của hai hướng |

Quy tắc nghiệm thu cho nhóm xây báo cáo:

| Given: đầu vào | When: thao tác | Then: kết quả phải có |
|---|---|---|
| Hai ảnh chụp A–H đầy đủ và I là tài khoản mới | Chốt kỳ tháng 01 | NRR 96%, GRR 87%; mẫu số giữ lại là 8 và mẫu số gia hạn là 4 |
| I có MRR 80 thay vì 40, mọi tài khoản cũ không đổi | Tính lại toàn bộ báo cáo | NRR vẫn 96%; tổng MRR cuối kỳ 272, không dùng 272/200 để gọi là NRR |
| Bản ghi cuối kỳ của G bị thiếu, chưa xác nhận giá trị hiệu lực | Kiểm tra chất lượng trước tính | Đánh dấu báo cáo chưa đủ dữ liệu; không tự thay thiếu bằng 0 hoặc bỏ G. Chỉ điền 0 khi xác nhận chấm dứt có hiệu lực |
| A ký gia hạn sớm vào tháng 12 nhưng đến hạn tháng 01 | Phân nhóm kết quả gia hạn | A vẫn nằm trong nhóm đến hạn tháng 01; ngày ký được lưu riêng |
| Một phân khúc không có tài khoản có MRR dương đầu kỳ | Tính NRR phân khúc | Hiển thị không áp dụng, kèm mẫu số 0; không gán 100% và không đưa tỷ lệ giả vào bình quân |

### Vì sao chọn thiết kế này và bước kiểm chứng tiếp theo

1. **Tách hai mẫu số:** G mất khách sớm nên phải ảnh hưởng NRR nhưng không làm tăng số tài khoản đến hạn. Nhờ vậy PM không quy mọi churn thành thất bại gia hạn.
2. **Đặt ba chỉ số giữ lại cạnh nhau:** NRR 96% đứng riêng có thể làm mờ hai tài khoản đã rời đi; GRR 87% và tỷ lệ tài khoản 75% cho biết mức tổn thất trước khi được mở rộng bù đắp.
3. **Tách tăng trưởng và giữ chân:** Dòng khách mới I giải thích tổng MRR tăng 16% mà không làm đổi kết luận về tập cũ. Cùng một báo cáo phục vụ được đối soát tăng trưởng và ưu tiên giữ chân mà không trộn hai câu hỏi.
4. **Không suy nguyên nhân từ chênh lệch tiền:** Cần hỏi “A và F mở rộng sau kết quả sử dụng nào, các tài khoản tương tự bị cản ở đâu?” và “C giảm ghế vì ít giá trị, thay đổi nhân sự hay ngân sách?”. Thu thêm lịch sử ghế, sử dụng theo vai trò, lịch sử gói và bằng chứng khách hàng trước khi chọn giải pháp.

Nếu kiểm chứng được rào cản quyền truy cập, bước kế tiếp là thử hỗ trợ cấu hình nhóm thứ hai ở cấp tài khoản, đo nhóm thứ hai hoàn tất công việc cốt lõi, rồi theo dõi phần mua thêm còn được sử dụng và giữ lại. Theo dõi khiếu nại, thu hẹp và gia hạn như chỉ số bảo vệ; chưa nhận công lao tăng NRR khi mới tăng số lời mời.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi `232/200 = 116%` là NRR | Tử số lẫn khách mới nên che phần giảm giá trị tập cũ | Sai: dùng tổng MRR cuối kỳ. Đúng: khóa A–H, lấy `192/200 = 96%`; báo tăng trưởng tổng ở dòng riêng |
| Tính gia hạn `3/8` hoặc cộng H vào thành công | Nhầm toàn bộ tập đầu kỳ với tập đến hạn | Lấy A–D làm mẫu số; H chưa đến hạn, G mất sớm không thuộc tập đến hạn; kết quả đúng `3/4 = 75%` |
| Thay hàng cuối kỳ bị thiếu bằng 0 | Không phân biệt dữ liệu vắng với mất khách đã xác nhận, khiến churn bị thổi phồng | Nối từ tập đầu kỳ, kiểm tra bản ghi hiệu lực; thiếu dữ liệu thì cảnh báo và sửa nguồn, chỉ dùng 0 với trường hợp churn đã xác nhận |
| Loại trạng thái chờ rồi công bố tỷ lệ như đã chốt | Chỉ giữ ca có kết quả tạo tỷ lệ đẹp giả và làm các nhóm không cùng tuổi | Hiển thị thành công/thất bại/chờ trên toàn tập đến hạn; chốt sau cửa sổ đã quy định và lưu phiên bản tính lại |
| Kết luận tăng ghế chỉ từ NRR tăng sau đổi giá | Giá và sử dụng cùng làm tăng MRR nhưng có ý nghĩa sản phẩm khác nhau | Phân rã giá, ghế, gói theo thứ tự cố định; đối chiếu mức sử dụng phần mua thêm và kết quả gia hạn sau đó |
| Cộng doanh thu sau khi nối hợp đồng với từng người dùng | Nối nhiều-nhiều làm mỗi hợp đồng lặp theo số người dùng | Tổng hợp hợp đồng về `account_id` và thời điểm trước; kiểm tra mỗi tài khoản có đúng một hàng rồi mới tính tỷ lệ |
| Lấy trung bình NRR hai nhóm hoặc nhân 12 tỷ lệ tháng | Bỏ trọng số MRR đầu kỳ hoặc thay đổi cohort giữa các tháng | Cộng giá trị đầu/cuối cùng tập rồi chia; tỷ lệ 12 tháng dùng cohort đầu kỳ của chính 12 tháng đó |

## Bài thực hành

Các bài dưới đây độc lập, dữ liệu giả định; mỗi bài dùng đơn vị triệu đồng MRR, không có thuế, tỷ giá hay phí một lần trừ khi đề nêu khác. Trình bày cả công thức và một câu diễn giải, không chỉ ghi tỷ lệ.

### Bài 1. Tách tăng trưởng và giữ chân

Ba tài khoản đầu kỳ: P có MRR `50 → 65`, Q `30 → 24`, R `20 → 0`. Tài khoản mới S có MRR cuối kỳ 25. Tất cả thay đổi đã có hiệu lực. P và R đến hạn trong kỳ; P gia hạn, R không gia hạn; Q chưa đến hạn. Yêu cầu: xác định hai tập đo, tính mở rộng/thu hẹp/churn, NRR, GRR, giữ lại tài khoản, gia hạn theo tài khoản và tổng MRR cuối kỳ. Viết lại kết luận “doanh thu tăng nên giữ chân đã cải thiện” trong tối đa ba câu, biết chưa có kỳ so sánh.

### Bài 2. Gia hạn chưa đủ cửa sổ

Một nhóm 40 hợp đồng đến hạn, mỗi hợp đồng thuộc một tài khoản: 28 gia hạn, 7 không gia hạn, 5 chờ. Quy ước theo dõi kết quả tới 30 ngày sau hạn; nhóm hiện tại mới được theo dõi 10 ngày. Nhóm tháng trước có tỷ lệ chốt sau 30 ngày là 75%. Yêu cầu: viết một dòng trạng thái gồm ba số đếm, tỷ lệ đã xác nhận trên toàn nhóm, khoảng kết quả cuối có thể có nếu mỗi ca chờ chỉ thành công hoặc thất bại. Nêu có được kết luận cải thiện so với tháng trước và thời điểm được so sánh kết quả chốt.

### Bài 3. Mẫu số 0 và tài khoản tái kích hoạt

Đầu kỳ không có tài khoản MRR dương. Cuối kỳ có U, khách mới MRR 12, và V, khách đã rời trước đầu kỳ nay quay lại MRR 8. Đội kinh doanh đề xuất NRR 100% vì đã có doanh thu. Yêu cầu: chốt giá trị hiển thị NRR, GRR và giữ lại tài khoản; phân loại riêng U/V và tổng MRR cuối kỳ; nêu hai kiểm tra để không đưa V vào sai cohort. Không tự tạo doanh thu đầu kỳ để chia.

### Bài 4. Phân rã ghế và giá

Một tài khoản trả 1 triệu đồng/ghế/tháng cho 10 ghế đầu kỳ; cuối kỳ có 12 ghế với giá 1,1 triệu đồng/ghế/tháng. Chính sách phân rã: thay số ghế ở giá cũ trước, sau đó thay giá trên số ghế mới. Không có thay đổi khác. Yêu cầu: tính tổng mở rộng, phần do ghế, phần do giá và NRR của tài khoản. Nêu vì sao chưa thể nói giá trị sử dụng tăng cùng tỷ lệ, cùng hai phép đo bổ sung giúp kiểm chứng.

### Bài 5. Thiết kế phép kiểm chứng và bản chốt

Một sản phẩm có 60 tài khoản trưởng thành, mỗi tài khoản MRR đầu kỳ 10 và đã hoàn tất quy trình cốt lõi ở nhóm đầu tiên. Có 24 tài khoản chưa triển khai được nhóm thứ hai, 36 tài khoản đã triển khai; chưa có MRR cuối kỳ. Năm trong 24 quản trị viên đã được phỏng vấn và đều nêu khó cấu hình quyền; chưa có bằng chứng đại diện cho 19 tài khoản còn lại. Tất cả có kỳ gia hạn tiếp theo trong quý kế tiếp. Yêu cầu: soạn giả thuyết, bước kiểm chứng trước khi xây tính năng lớn và thiết kế thử nghiệm hẹp có nhóm so sánh ở cấp tài khoản. Bản chốt cần ghi tập đo, chỉ số hành vi chính, kết quả doanh thu theo dõi sau, hai chỉ số bảo vệ, cửa sổ theo dõi và điều chưa được phép kết luận. Không suy ra NRR từ dữ liệu chưa có.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Tập giữ lại P/Q/R, tập đến hạn P/R. Đầu kỳ 100, cuối kỳ cùng tập 89; mở rộng 15, thu hẹp 6, churn 20; cầu nối `100 + 15 - 6 - 20 = 89`. NRR 89%, GRR 74%, giữ lại tài khoản `2/3 ≈ 66,7%`, gia hạn `1/2 = 50%`. Tổng cuối kỳ `89 + 25 = 114`. Có thể viết: “Tổng MRR tăng 14% nhờ khách mới. Tập đầu kỳ giảm 11% MRR, NRR 89% và GRR 74%. Chưa có kỳ so sánh tương đương để nói giữ chân cải thiện.” Phải loại S khỏi NRR vì S không góp vào mẫu số.

**Bài 2.** Ghi “28 thành công, 7 thất bại, 5 chờ; đã xác nhận thành công `28/40 = 70%`; kết quả cuối từ 70% đến `33/40 = 82,5%`”. `28/35 = 80%` chỉ là tỷ lệ trong số đã rõ kết quả, không đại diện kết quả chốt toàn nhóm. Chưa kết luận cải thiện so với 75% của nhóm trước; chờ từng hợp đồng đủ 30 ngày theo dõi rồi chốt cả nhóm theo cùng quy tắc. Theo dõi chờ không tự gia hạn quyền sử dụng của hợp đồng.

**Bài 3.** Cả ba tỷ lệ đều không áp dụng vì doanh thu và số tài khoản trong tập đầu kỳ đều bằng 0. U là mua mới 12; V là tái kích hoạt ngoài cohort 8; tổng MRR cuối kỳ 20. Kiểm tra ảnh chụp đúng mốc đầu kỳ xác nhận V có MRR 0 và tra mã tài khoản ổn định/lịch sử hiệu lực để không coi V là khách hoàn toàn mới hoặc đổi ID rồi lọt vào cohort. Không có tập nền để nói giữ được 100%.

**Bài 4.** MRR `10 × 1 = 10` tăng lên `12 × 1,1 = 13,2`; mở rộng 3,2, NRR 132%. Ảnh hưởng ghế `(12 - 10) × 1 = 2`; ảnh hưởng giá `12 × (1,1 - 1) = 1,2`; tổng `2 + 1,2 = 3,2`. Không tính phần giá chỉ trên 10 ghế vì sẽ lệch quy tắc đã chọn. Hai phép đo phù hợp: số ghế mới thực sự hoàn tất công việc cốt lõi trong 30 ngày và phần MRR mở rộng còn giữ sau 90 ngày, kèm theo dõi gia hạn. Tiền mua thêm không tự chứng minh khách đã dùng hoặc nhận thêm 32% giá trị.

**Bài 5.** Một phương án: giả thuyết cấu hình quyền đang cản nhóm thứ hai đạt giá trị ở một phần 24 tài khoản. Trước hết kiểm tra nhật ký bước thiết lập và lấy thêm bằng chứng ở các tài khoản chưa được phỏng vấn; không dùng 5 người làm bằng chứng cho toàn bộ 24. Khi đủ bằng chứng, thử hướng dẫn cấu hình hẹp, phân ngẫu nhiên khoảng 12 tài khoản can thiệp và 12 đối chứng trong 24 tài khoản phù hợp; kiểm tra cân bằng mức sử dụng và thời điểm gia hạn, không coi 36 tài khoản đã triển khai là nhóm đối chứng nhân quả có sẵn.

Khóa cohort thử nghiệm 24 tài khoản với MRR đầu kỳ 240; phân tích theo nhánh được phân ban đầu, kể cả tài khoản không sử dụng hỗ trợ. Chỉ số chính là tỷ lệ tài khoản có nhóm thứ hai hoàn tất quy trình cốt lõi trong 30 ngày; kết quả sau là mở rộng hiệu lực, NRR/GRR sau 90 ngày và gia hạn sau cửa sổ 30 ngày kể từ từng ngày đến hạn. Dùng khiếu nại phân quyền/sự cố truy cập và thu hẹp hoặc không gia hạn làm chỉ số bảo vệ. Đối soát thêm toàn bộ 60 tài khoản nếu lập báo cáo sản phẩm, không trộn với 24 tài khoản của thử nghiệm. Chưa có cuối kỳ nên chưa tính được NRR; mẫu thử nhỏ nên báo độ bất định và không kết luận tính năng tăng NRR chỉ từ lời mời hoặc tương quan ban đầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một công ty có nhiều người dùng và hợp đồng cần một mã tài khoản thương mại ổn định?
2. NRR 110% có loại trừ khả năng GRR và giữ lại tài khoản cùng giảm không? Tại sao?
3. Một hợp đồng chưa đến hạn nhưng vẫn trả phí được xử lý khác nhau thế nào trong NRR và gia hạn?
4. Tài khoản thuộc cohort hủy rồi quay lại trước cuối kỳ khác tài khoản đã rời từ trước đầu kỳ như thế nào trong phép đo ảnh chụp?
5. Vì sao NRR tháng không thể nhân 12 hoặc nhân liên tiếp các tháng để thay cho NRR 12 tháng?
6. Nhóm dùng tích hợp có NRR cao hơn có đủ để ưu tiên xây thêm tích hợp không? Cần kiểm chứng điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã ổn định cho phép tổng hợp đúng đơn vị thương mại và nối các thời điểm. Nếu dùng người dùng/hợp đồng thay tài khoản, chuyển chỗ làm việc hoặc một hợp đồng hết hạn có thể bị đếm nhầm thành mất cả khách hàng, còn phép nối nhiều dòng có thể nhân doanh thu.
2. Không. Mở rộng của một số tài khoản lớn có thể bù phần mất và thu hẹp ở các tài khoản khác; NRR không phản ánh riêng quy mô tổn thất trước bù đắp hay số khách còn lại.
3. Nếu có MRR dương đầu kỳ thì nằm trong tập NRR và đóng góp giá trị cuối kỳ tương ứng. Nếu không đến hạn trong kỳ thì không thuộc mẫu số gia hạn; tiếp tục trả phí không phải một lần gia hạn đến hạn thành công.
4. Tài khoản thuộc cohort có giá trị cuối kỳ được tính vào cùng tập dù đã hủy rồi quay lại trong kỳ; nhật ký sự kiện giải thích đoạn gián đoạn. Tài khoản có MRR 0 từ trước đầu kỳ không thuộc cohort và phải được báo tái kích hoạt ngoài cohort riêng.
5. Nhân 12 một tỷ lệ không phải phép cộng dồn doanh thu. Nhân liên tiếp các tỷ lệ tháng cũng thường sai vì mỗi tháng nhận thêm/loại tài khoản làm đổi tập nền; NRR 12 tháng phải giữ cohort và hai ảnh chụp của đúng cửa sổ đó.
6. Chưa đủ, vì quy mô, độ trưởng thành và nhu cầu có thể cùng ảnh hưởng cả dùng tích hợp lẫn NRR. Cần xác định rào cản người dùng, phân tích các nhóm tương đương và thử một thay đổi hẹp có thiết kế kiểm chứng phù hợp trước khi nhận kết luận nhân quả.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ tài khoản thương mại và cách tổng hợp nhiều hợp đồng, mỗi tài khoản chỉ còn một dòng tại mỗi ảnh chụp.
- [ ] Tập NRR gồm đúng tài khoản MRR dương đầu kỳ, không lẫn khách mới hay tái kích hoạt ngoài cohort.
- [ ] Đã ghi mốc đầu/cuối, múi giờ, đơn vị tiền, cơ sở MRR và chính sách giảm giá/ngoại tệ nhất quán.
- [ ] Tài khoản churn được giữ trong tập với giá trị cuối kỳ 0 đã xác nhận; bản ghi thiếu có cảnh báo riêng.
- [ ] Cầu nối `R0 + mở rộng - thu hẹp - mất khách = R1` khớp và đối soát được tổng MRR toàn doanh nghiệp.
- [ ] Báo NRR cùng GRR và giữ lại tài khoản, kèm số tuyệt đối và quy mô mẫu; mẫu số 0 hiển thị không áp dụng.
- [ ] Tập gia hạn được khóa theo hạn ban đầu; tổng thành công, thất bại, chờ bằng số đến hạn.
- [ ] Các nhóm gia hạn được so ở cùng cửa sổ theo dõi; dữ liệu đến muộn có phiên bản và thời điểm chốt.
- [ ] Phần mở rộng do ghế, gói, sử dụng và giá có nhãn, quy tắc phân bổ không đếm hai lần.
- [ ] Các giả thuyết sản phẩm phân biệt tương quan với nhân quả, có bằng chứng cần thu và chỉ số bảo vệ sau mua/gia hạn.

## Tổng kết

Sau bài này, người học cần xây được một mô tả đo lường có đơn vị tài khoản, cohort, cửa sổ, cơ sở doanh thu và quy tắc gia hạn rõ ràng; tính đúng NRR cùng GRR và tỷ lệ theo tài khoản; giải thích được ảnh hưởng của khách mới, tăng giá và thu hẹp; rồi đề xuất một giả thuyết sản phẩm có thể kiểm chứng.

Giá trị của bộ chỉ số nằm ở việc chỉ ra **khách hàng nào đang tiếp tục nhận giá trị, mở rộng vì điều gì và vì sao những khách hàng khác không tiếp tục**. Đặt các câu hỏi đó trước mục tiêu tăng một tỷ lệ đơn lẻ sẽ giúp lộ trình sản phẩm phục vụ tăng trưởng bền hơn.

## Tài liệu tham khảo

- [Stripe Docs: Billing Analytics](https://docs.stripe.com/billing/subscriptions/analytics): Tra định nghĩa MRR chuẩn hóa theo tháng, các thành phần biến động MRR, cấu hình giảm giá và khác biệt múi giờ báo cáo.
- [ChartMogul Help Center: Net MRR Retention](https://help.chartmogul.com/article/143-chart-net-mrr-retention): Tra thành phần NRR và lựa chọn xử lý tái kích hoạt; dùng để đối chiếu chính sách của công cụ với cohort cố định của bài, không mặc nhiên coi hai cách đo luôn giống nhau.
- [Gainsight: Customer Success Metrics](https://www.gainsight.com/glossary/entry/customer-success-metrics/): Tra mẫu số khách đủ điều kiện gia hạn và phân biệt tác động tăng bán/tăng giá với mất doanh thu. Các ngưỡng trong nguồn là ngữ cảnh nhà cung cấp, không dùng làm chuẩn chung cho mọi sản phẩm.
