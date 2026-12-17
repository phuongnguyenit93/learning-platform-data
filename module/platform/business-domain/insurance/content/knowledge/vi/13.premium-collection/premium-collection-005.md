# Ghi nhận thanh toán thiếu, thanh toán thừa và thu nhiều kỳ

> **Trọng tâm nghiệp vụ:** Tiền đã được nhận không đồng nghĩa với một kỳ phí đã được hoàn tất, và hoàn tất kỳ phí không tự động chứng minh mọi quyền lợi bảo hiểm đang có hiệu lực. Khi số tiền nhận khác số phải thu, BA bảo hiểm phải chỉ ra tiền thuộc giao dịch nào, được dùng cho nghĩa vụ nào, phần nào còn thiếu hoặc còn thừa, ai có quyền chỉ định cách xử lý và bằng chứng nào cho phép chuyển trạng thái.
>
> Bài học tập trung vào thu phí bảo hiểm, không ôn lại kỹ thuật BA cơ bản. Mọi sản phẩm, mã hợp đồng, số tiền, thời điểm và quy tắc phân bổ trong tình huống dưới đây đều là dữ liệu giả lập phục vụ học tập, không đại diện cho điều khoản của doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số tiền khách chỉ thị thanh toán, tiền được kênh thu xác nhận, tiền đủ điều kiện ghi nhận, tiền phân bổ vào kỳ phí và số tiền đã đối soát.
2. Mô hình hóa khoản thu, nghĩa vụ phí theo kỳ và chi tiết phân bổ để một khoản thu có thể phục vụ nhiều kỳ, một kỳ có thể được thanh toán bởi nhiều khoản thu.
3. Xử lý thanh toán thiếu mà không ghi sai kỳ đã hoàn thành hoặc tự ý suy diễn tình trạng hiệu lực của hợp đồng.
4. Tách thanh toán thừa khỏi phí đóng thêm, tiền chờ phân bổ và tiền được phép hoàn; ngăn một đồng tiền bị sử dụng hai lần.
5. Phân bổ khoản thu nhiều kỳ theo chỉ định hợp lệ, phiên bản lịch phí và thứ tự ưu tiên được phê duyệt cho từng sản phẩm.
6. Thiết kế tình huống kiểm thử cho giao dịch trùng, đảo thu, thay đổi phí, hoàn tiền đồng thời và truy vấn quyền lợi có ngày sự kiện trong quá khứ.
7. Lập bảng kiểm soát số dư cùng dấu vết giải thích được kết quả cho bên mua bảo hiểm, bộ phận thu phí và bộ phận giải quyết quyền lợi.

## 1. Vì sao phép so sánh “đã thu / phải thu” chưa đủ?

Một hợp đồng có kỳ phí 2.400.000 đồng nhận được hai khoản chuyển tiền: 1.900.000 đồng hôm nay và 500.000 đồng ngày mai. Có hai giao dịch nhận tiền nhưng chỉ một nghĩa vụ phí được hoàn tất. Ngược lại, khoản chuyển 7.500.000 đồng có thể đóng đủ ba kỳ với mức phí khác nhau, chứ không phải ba lần mức phí hiện tại.

Ba câu hỏi thường bị trộn lẫn:

| Câu hỏi | Đối tượng cần kiểm tra | Kết quả có thể có |
|---|---|---|
| Tiền đã thực sự được nhận chưa? | Giao dịch kênh thu, chứng từ và xác nhận | Chờ xác nhận, đã xác nhận, bị đảo |
| Nghĩa vụ phí nào đã được thanh toán? | Kỳ phí và chi tiết phân bổ còn hiệu lực | Chưa phân bổ, đóng một phần, đóng đủ |
| Hợp đồng hoặc quyền lợi có hiệu lực tại một ngày không? | Phiên bản hợp đồng, điều khoản sản phẩm và lịch sử hiệu lực | Cần dịch vụ quản lý hiệu lực xác định |

Nếu chỉ có một trường `paidAmount` ở hợp đồng, hệ thống khó trả lời vì sao người mua đã chuyển 7.700.000 đồng nhưng chỉ 7.500.000 đồng được ghi vào ba kỳ phí. Nếu chỉ có trường `paid=true`, việc đảo một khoản thu sau đó có thể xóa mất thông tin rằng hợp đồng từng được ghi nhận hoàn tất kỳ phí dựa trên bằng chứng nào.

Bài toán đúng là quản lý **nguồn tiền, nghĩa vụ phí và quyết định phân bổ**, sau đó cung cấp sự kiện đáng tin cậy cho các nghiệp vụ liên quan. Bài toán không phải là chia số tiền nhận cho mức phí gần nhất rồi cộng số kỳ vào ngày đến hạn.

### 1.1. Phạm vi sản phẩm phải được nêu rõ

Trong bài, mô hình chính là hợp đồng thu phí theo các kỳ đã xác định. Một sản phẩm nhân thọ có cơ chế đóng phí linh hoạt, sản phẩm sức khỏe có thời hạn một năm và hợp đồng tài sản đóng phí thành nhiều đợt có thể xử lý thiếu phí khác nhau. Không dùng chung một quy tắc “cứ nhận một phần là tiếp tục bảo hiểm” cho mọi loại hợp đồng.

Điều 37 Luật Kinh doanh bảo hiểm quy định riêng việc đóng phí nhân thọ; trong trường hợp được điều luật mô tả, thời gian gia hạn là 60 ngày. Đây không phải căn cứ để cấu hình một mốc gia hạn giống nhau cho mọi nghiệp vụ bảo hiểm. Đối chiếu sản phẩm và pháp luật áp dụng trước khi đặc tả cơ chế xử lý thiếu phí. [Luật Kinh doanh bảo hiểm, bản hợp nhất công bố trên Công báo năm 2026](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf).

## 2. Các chủ thể và quyền chỉ định tiền

### 2.1. Không đồng nhất người nộp với người sở hữu quyền hợp đồng

| Vai trò | Ý nghĩa trong bài toán thu phí | Điều không được tự suy ra |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể giao kết hợp đồng, có nghĩa vụ đóng phí và quyền yêu cầu theo hợp đồng | Mọi khoản chuyển từ bên mua đều được phép phân bổ vào bất kỳ hợp đồng nào |
| Người được bảo hiểm | Chủ thể có đối tượng, sức khỏe hoặc tính mạng được bảo hiểm | Luôn có quyền yêu cầu hoàn khoản thu về tài khoản bất kỳ |
| Người thụ hưởng | Chủ thể được chỉ định nhận tiền bảo hiểm theo thỏa thuận | Đương nhiên được nhận lại tiền đóng thừa |
| Người nộp tiền | Cá nhân hoặc tổ chức thực hiện giao dịch thanh toán | Đương nhiên trở thành bên mua hoặc người thụ hưởng |
| Chủ phương tiện thanh toán | Chủ tài khoản, thẻ hoặc ví được sử dụng | Mọi yêu cầu của họ đều thay thế chỉ định hợp lệ của bên mua |
| Doanh nghiệp bảo hiểm / đơn vị thu hộ | Nhận, xác nhận, đối soát hoặc xử lý tiền theo trách nhiệm được giao | Chứng từ đối tác phát hành tự thay thế kết luận về hiệu lực bảo hiểm |

Ví dụ giả lập: chị Mai là bên mua, anh Bình là người được bảo hiểm, con của hai người là người thụ hưởng, còn doanh nghiệp của chị Mai chuyển phí hộ theo thỏa thuận. Hệ thống phải lưu bốn vai trò riêng. Tên doanh nghiệp trên sao kê không được dùng để tự đổi bên mua hay người nhận hoàn tiền.

Khái niệm pháp lý về bên mua, người được bảo hiểm, người thụ hưởng và phí bảo hiểm được phân biệt tại Điều 4 Luật Kinh doanh bảo hiểm. Trong thiết kế dữ liệu, nên giữ vai trò theo quan hệ và thời gian hiệu lực, thay vì gán tất cả vào một trường “khách hàng”. [Luật Kinh doanh bảo hiểm, Điều 4](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf).

### 2.2. Chỉ định phân bổ và chỉ định hoàn tiền là hai quyết định khác nhau

Chỉ định đóng ba kỳ kế tiếp không mặc nhiên cho phép chuyển phần dư thành phí đóng thêm. Tương tự, việc chấp thuận giữ phần dư chờ kỳ sau không phải là chấp thuận hoàn cho một người khác.

BA cần làm rõ cho từng sản phẩm và kênh thu:

- Chủ thể nào được chỉ định hợp đồng đích, kỳ phí đích và mục đích thu?
- Người nộp hộ phải đáp ứng điều kiện, bằng chứng ủy quyền nào?
- Kênh thu có hỗ trợ chọn kỳ cụ thể hay chỉ truyền số hợp đồng?
- Khi chỉ định mâu thuẫn với khoản nợ cũ, hệ thống từ chối, chờ làm rõ hay áp dụng ưu tiên đã thỏa thuận?
- Phần dư được giữ theo hợp đồng, theo bên mua hay theo từng nguồn thu?
- Khi hoàn tiền, người nhận, phương tiện nhận và chứng từ cần thiết được xác định theo căn cứ nào?

Điều khoản AIA phân biệt người thanh toán với bên mua và đặt điều kiện cho người nộp thay. Đây là ví dụ riêng, không phải quy tắc chung. [Điều khoản AIA, phần II](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

## 3. Mô hình nghiệp vụ: tách khoản thu khỏi kỳ phí

### 3.1. Những đối tượng tối thiểu

| Đối tượng | Dữ liệu nghiệp vụ cốt lõi | Vai trò kiểm soát |
|---|---|---|
| Hợp đồng và phiên bản | Mã hợp đồng, sản phẩm, thời gian hiệu lực, định kỳ phí, phiên bản điều khoản | Xác định quy tắc áp dụng; không lấy trạng thái hiện tại thay lịch sử |
| Nghĩa vụ phí | Mã kỳ, khoảng kỳ, ngày đến hạn, loại phí, tiền tệ, số phải thu, phiên bản lịch phí | Đơn vị ghi nhận thiếu / đủ |
| Khoản thu | Mã nội bộ, mã đối tác, kênh, người nộp, mục đích, số tiền, các thời điểm xác nhận | Nguồn tiền độc lập với việc đã phân bổ hay chưa |
| Chỉ định thanh toán | Chủ thể chỉ định, phạm vi kỳ, ngày nhận, bằng chứng, giới hạn | Ngăn phân bổ ngoài ý chí hoặc ngoài sản phẩm |
| Chi tiết phân bổ | Mã khoản thu, mã nghĩa vụ, số tiền, trạng thái, quy tắc và phiên bản | Liên kết nhiều nguồn tiền với nhiều kỳ |
| Số dư chưa phân bổ | Nguồn thu, số tiền khả dụng, số tiền đang giữ, nguyên nhân | Quản lý phần chưa dùng, không tự gọi là phí đóng thêm |
| Yêu cầu hoàn | Nguồn tiền, số tiền, người yêu cầu, đích hoàn, bằng chứng, phê duyệt | Giữ chỗ và hoàn đúng số tiền được phép |
| Điều chỉnh / đảo | Giao dịch gốc, số tiền, lý do, bằng chứng, người duyệt | Sửa sai bằng lịch sử bổ sung, không xóa giao dịch gốc |
| Hồ sơ xử lý ngoại lệ | Loại ngoại lệ, nội dung cần bổ sung, người xử lý, hạn theo quy trình | Không mất dấu khoản thu chưa thể quyết định |

Một nghĩa vụ phí có thể gồm sản phẩm chính và các quyền lợi bổ sung. Có sản phẩm yêu cầu đủ cả gói mới hoàn tất kỳ; có sản phẩm cho phép tách nghĩa vụ. Vì vậy, cần xác định đơn vị phân bổ ở cấp hợp đồng, sản phẩm hay cấu phần phí, không tự chia tỷ lệ khi tài liệu sản phẩm chưa cho phép.

### 3.2. Quan hệ nhiều - nhiều là bắt buộc về mặt nghiệp vụ

Giả sử kỳ K1 phải thu 2.400.000 đồng:

- Khoản thu T1 đóng 1.900.000 đồng vào K1.
- Khoản thu T2 đóng tiếp 500.000 đồng vào K1 và 2.400.000 đồng vào K2.
- Không thể gắn duy nhất một `receiptId` vào K1 hoặc duy nhất một `installmentId` vào T2.

```mermaid
flowchart TD
    A[Nhận thông tin giao dịch] --> B[Nhận diện mã đối tác và nguồn tiền]
    B --> C{Đã có giao dịch này?}
    C -- Có cùng dữ liệu --> D[Trả kết quả cũ không cộng tiền]
    C -- Dữ liệu xung đột --> E[Giữ ngoại lệ để tra soát]
    C -- Chưa có --> F[Kiểm chứng trạng thái tiền]
    F --> G{Đủ bằng chứng nhận tiền?}
    G -- Chưa --> H[Chờ xác nhận không phân bổ]
    G -- Có --> I[Nhận diện hợp đồng và mục đích]
    I --> J{Chỉ định hợp lệ?}
    J -- Không rõ --> K[Tiền chờ làm rõ và bổ sung hồ sơ]
    J -- Có --> L[Nạp phiên bản lịch phí phù hợp]
    L --> M[Lập phương án phân bổ]
    M --> N{Phương án còn hợp lệ khi ghi?}
    N -- Không --> O[Tính lại hoặc chờ xử lý]
    N -- Có --> P[Ghi phân bổ và số dư trong một quyết định]
    P --> Q[Cập nhật thiếu đủ từng nghĩa vụ]
    Q --> R[Thông báo kết quả có điều kiện]
    R --> S[Đối soát kênh thu và sổ chi tiết]
    S --> T{Có đảo hoặc chênh lệch?}
    T -- Có --> U[Tạo điều chỉnh có liên kết giao dịch gốc]
    T -- Không --> V[Kết thúc xử lý khoản thu]
```

Sơ đồ không có nhánh “nhận tiền là gia hạn bảo hiểm”. Khi kỳ phí thay đổi trạng thái, hệ thống phát thông tin cho nghiệp vụ hiệu lực; nghiệp vụ đó áp dụng điều khoản và thời điểm tương ứng để ra kết quả riêng.

### 3.3. Các mốc thời gian không được ghi đè nhau

| Mốc thời gian | Câu hỏi nó trả lời | Lưu ý |
|---|---|---|
| Khách khởi tạo thanh toán | Khách bắt đầu thao tác lúc nào? | Không chứng minh tiền đã đến |
| Kênh xác nhận thành công | Đối tác báo trạng thái lúc nào? | Có thể cần đối chiếu phạm vi xác nhận |
| Tiền được ghi có theo chứng từ | Tiền ghi nhận tại đơn vị nhận lúc nào? | Phân biệt thời điểm hệ thống nhận bản tin |
| Ngày nghiệp vụ nhận phí được chấp nhận | Quy tắc sản phẩm / kênh xác định ngày nào? | Phải có căn cứ, không tự lùi ngày |
| Ghi sổ phân bổ | Quyết định dùng tiền cho nghĩa vụ được ghi lúc nào? | Có thể khác ngày nghiệp vụ |
| Đối soát | Dữ liệu kênh và sổ chi tiết được so khớp lúc nào? | Trễ đối soát không có nghĩa khách chưa thanh toán |
| Hiệu lực thay đổi hợp đồng | Biểu phí hoặc định kỳ mới áp dụng từ khi nào? | Không lấy ngày duyệt làm ngày hiệu lực nếu khác nhau |

Ví dụ: khách chuyển lúc 23:58, đơn vị thu hộ xác nhận qua ngày, hệ thống tiếp nhận sáng hôm sau. BA không chọn tùy tiện một mốc để tránh báo quá hạn. Quy tắc xác định ngày nghiệp vụ phải được người có thẩm quyền chấp thuận và giữ được bằng chứng nguồn.

## 4. Các bất biến về tiền và nghĩa vụ phí

### 4.1. Tính số còn phải đóng theo từng nghĩa vụ

Với một nghĩa vụ phí cố định tại phiên bản đang được xử lý:

```text
Phải thu ròng của kỳ
  = Phải thu theo lịch phí hợp lệ
    + Điều chỉnh tăng được duyệt
    - Điều chỉnh giảm được duyệt

Đã phân bổ ròng vào kỳ
  = Tổng phân bổ đã ghi nhận
    - Tổng đảo phân bổ đã ghi nhận hợp lệ

Còn phải đóng
  = max(0, Phải thu ròng của kỳ - Đã phân bổ ròng vào kỳ)
```

Không ghi khoản thanh toán thiếu thành điều chỉnh giảm phải thu. Khách mới đóng 1.900.000 / 2.400.000 đồng thì còn thiếu 500.000 đồng; nghĩa vụ không tự giảm xuống 1.900.000 đồng. Miễn hoặc giảm phí, nếu có, là quyết định nghiệp vụ khác với căn cứ và thẩm quyền riêng.

Mô hình nên ngăn tổng phân bổ có hiệu lực vượt số phải thu ròng của nghĩa vụ. Nếu điều chỉnh giảm phát sinh sau khi kỳ đã được đóng đủ, hệ thống phải tạo luồng giải phóng / tái phân loại tiền có kiểm soát thay vì âm thầm hiển thị kỳ âm nợ.

### 4.2. Bảo toàn nguồn tiền

Ở một thời điểm chốt, xét từng khoản thu và cùng một tiền tệ:

```text
Tiền nhận đã xác nhận, sau các đảo tiền nguồn hợp lệ
  = Tiền đang phân bổ có hiệu lực
    + Tiền chưa phân bổ khả dụng
    + Tiền đang giữ cho yêu cầu hoàn
    + Tiền đã hoàn thành công
```

Quy ước này giữ tiền đã hoàn thành công ở vế phải để giải thích đường đi của tiền nhận ban đầu; không được trừ khoản hoàn lần nữa ở vế trái. Nếu doanh nghiệp dùng công thức khác, phải đổi đồng bộ định nghĩa từng biến. Không trộn “số dư tiền đang giữ” với “tổng tiền đã nhận trong lịch sử”.

Đảo tiền nguồn là sự kiện làm giảm số tiền thực nhận của giao dịch gốc theo bằng chứng kênh. Hoàn tiền là giao dịch chi trả có chủ đích cho khoản đã nhận. Hai sự kiện không được gộp một nhãn khiến cùng một số tiền bị giảm hai lần.

Các bất biến kèm theo:

- Không phân bổ nhiều hơn số tiền khả dụng của chính nguồn đó.
- Không giữ chỗ hoàn nhiều hơn phần chưa bị dùng hoặc giữ bởi quyết định khác.
- Không phân bổ đồng thời phần tiền đang chờ hoàn.
- Không cộng tiền mới khi chỉ nhận lại bản tin cũ.
- Không cộng hai đồng tiền khác loại trước khi có quy trình quy đổi hợp lệ.
- Không lấy phí dịch vụ của kênh để tự ghi khách thiếu phí bảo hiểm.
- Không biến phần dư thành khoản đầu tư hoặc tăng quyền lợi nếu chưa có căn cứ sản phẩm và chỉ định.

### 4.3. Phân biệt tiền khách đóng và tiền đối tác chuyển ròng

Ví dụ độc lập: khách đóng 2.400.000 đồng, đối tác thu hộ chuyển 2.388.000 đồng sau khi khấu trừ 12.000 đồng phí dịch vụ theo thỏa thuận với doanh nghiệp. Nếu chứng từ và hợp đồng kênh xác nhận doanh nghiệp chịu khoản phí này, không được kết luận khách thiếu 12.000 đồng.

Đặc tả cần có ba số: số tiền thanh toán của khách, phí / điều chỉnh kênh và số đối tác quyết toán. Bộ phận tài chính xác định tài khoản kế toán theo chế độ áp dụng; bài học chỉ yêu cầu không lấy chênh lệch quyết toán làm thay đổi nghĩa vụ khách khi không có căn cứ.

## 5. Thanh toán thiếu: ghi nhận đúng phần tiền, giữ nguyên phần thiếu

### 5.1. Hai lớp trạng thái

Một khoản thu 1.900.000 đồng có thể đã được xác nhận đầy đủ, trong khi kỳ phí 2.400.000 đồng vẫn chưa hoàn tất. Không nên gọi khoản thu đó là “thất bại” chỉ vì số tiền không đủ kỳ phí.

| Lớp | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Khoản thu | Chờ xác nhận | Chưa đủ bằng chứng để dùng tiền |
| Khoản thu | Đã xác nhận | Đã đủ căn cứ ghi nguồn tiền theo quy trình |
| Khoản thu | Đã phân bổ một phần / toàn bộ | Phản ánh cách sử dụng nguồn tiền |
| Nghĩa vụ phí | Chưa được phân bổ | Chưa có tiền có hiệu lực vào nghĩa vụ |
| Nghĩa vụ phí | Đóng một phần | Có tiền nhưng còn phải đóng |
| Nghĩa vụ phí | Đóng đủ | Số phân bổ ròng đạt số phải thu ròng |
| Hiệu lực bảo hiểm | Theo nghiệp vụ hợp đồng | Không lấy trực tiếp một trạng thái thu phí thay thế |

Tên trạng thái cụ thể do hệ thống lựa chọn; điều quan trọng là không gộp các sự kiện khác bản chất. “Đã phân bổ toàn bộ khoản thu” vẫn có thể đi cùng “kỳ phí còn thiếu”.

### 5.2. Sản phẩm có cho nhận và ghép tiền từng phần không?

Có thể gặp hai cấu hình được phê duyệt:

1. **Cho ghi nhận từng phần vào nghĩa vụ:** phân bổ 1.900.000 đồng vào kỳ, hiển thị còn thiếu 500.000 đồng.
2. **Chưa cho hoàn tất phân bổ vào kỳ khi thiếu:** nhận 1.900.000 đồng ở số dư chờ hoàn thiện; kỳ vẫn còn phải đóng 2.400.000 đồng cho đến khi đủ điều kiện ghép và ghi nhận.

Hai mô hình đều phải giải thích được tiền đang ở đâu, có được hoàn hay không và khách cần đóng bổ sung bao nhiêu để hoàn tất. Mô hình thứ hai không được gửi thông báo “khách chưa nộp đồng nào” nếu thực tế đã nhận tiền chờ xử lý.

Trong toàn bộ tình huống chính của bài, **giả định sản phẩm cho phép phân bổ từng phần** và ghép nhiều khoản thu. Không áp dụng giả định đó cho sản phẩm thật khi chưa kiểm chứng.

### 5.3. Không dùng dung sai để che thiếu phí

Có hệ thống yêu cầu làm tròn hoặc chấp nhận một ngưỡng chênh lệch. BA phải chỉ rõ căn cứ, đối tượng áp dụng, tiền tệ, giới hạn và ai chịu chênh lệch. Không mặc định chênh 1 đồng cũng đủ kỳ; cũng không biến quy tắc kỹ thuật so sánh số thành quyết định miễn phí.

Ví dụ kiểm soát: kỳ phải thu 2.400.000 đồng, thực nhận 2.399.999 đồng, sản phẩm không có dung sai được phê duyệt. Kết quả còn thiếu 1 đồng. Nếu có quy tắc xử lý chênh nhỏ, phải ghi một bút toán / điều chỉnh nghiệp vụ riêng có căn cứ để phương trình tiền và nghĩa vụ vẫn giải thích được.

### 5.4. Thông báo thanh toán thiếu phải có khả năng hành động

Nội dung giả lập phù hợp:

> Đã ghi nhận khoản thu T1 là 1.900.000 đồng cho hợp đồng BH-M01. Số tiền được phân bổ vào kỳ đến hạn 01/04/2027 là 1.900.000 đồng; kỳ này còn phải đóng 500.000 đồng. Thông báo này xác nhận kết quả thu và phân bổ, không thay thế thông báo riêng về tình trạng hiệu lực hợp đồng.

Không gửi “đóng phí thành công, hợp đồng đã được gia hạn” nếu mới chứng minh được giao dịch thành công tại kênh. Trong luồng thực tế, câu chữ về thời hạn bổ sung và ảnh hưởng hiệu lực phải lấy từ kết quả đã xác định của sản phẩm, không dùng một mẫu cảnh báo chung.

## 6. Thanh toán thừa: quản lý phần dư theo nguồn và mục đích

### 6.1. “Thừa so với cái gì?”

Khoản nhận 2.600.000 đồng so với kỳ 2.400.000 đồng có thể có 200.000 đồng dư, nhưng chỉ khi cả 2.600.000 đồng là tiền bảo hiểm đủ điều kiện phân bổ và không còn nghĩa vụ khác trong chỉ định hợp lệ. Không lấy chênh lệch với một kỳ rồi gọi là thừa trong mọi trường hợp.

Cần phân biệt:

| Khái niệm | Ví dụ | Cách nhìn nghiệp vụ |
|---|---|---|
| Dư sau phân bổ | Đã đóng đủ kỳ, còn 200.000 đồng chưa dùng | Số dư chưa phân bổ của nguồn thu |
| Trả trước kỳ tương lai | Chỉ định hợp lệ đóng kỳ tới, sản phẩm cho phép | Tiền đã phân bổ vào nghĩa vụ tương lai, không còn là tiền tự do |
| Phí đóng thêm | Giao dịch đúng loại phí, đáp ứng điều kiện sản phẩm | Nghĩa vụ / mục đích riêng, không tự sinh từ phần dư |
| Tiền chưa rõ hợp đồng | Có sao kê nhưng sai mã hợp đồng | Tiền chờ xác minh, chưa đủ cơ sở so thừa thiếu |
| Tiền bị giữ do tranh chấp nguồn | Giao dịch có yêu cầu tra soát hợp lệ | Không mặc nhiên khả dụng để phân bổ hoặc hoàn |
| Tiền được hoàn | Có yêu cầu, bằng chứng và phê duyệt đúng quy trình | Chỉ hoàn phần còn đủ điều kiện, giữ dấu vết nguồn |

AIA phân biệt phí định kỳ, phí đóng thêm và hoàn tạm ứng. Vì vậy, thiết kế học tập này giữ riêng mục đích tiền thay vì tự chuyển đổi. [Điều khoản AIA](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

### 6.2. Cây quyết định cho phần dư

1. Kiểm tra phần dư thực sự còn khả dụng sau mọi phân bổ, giữ chỗ và đảo đã được ghi nhận.
2. Kiểm tra người yêu cầu có quyền chỉ định xử lý phần dư và có đủ bằng chứng theo kênh / sản phẩm.
3. Kiểm tra có được đóng trước kỳ tương lai và đã có lịch phí xác định hay chưa.
4. Nếu đủ điều kiện và có chỉ định: lập phương án mới rồi kiểm tra lại số dư trước khi ghi.
5. Nếu chưa có chỉ định hoặc chưa có nghĩa vụ hợp lệ: giữ tiền chưa phân bổ với lý do rõ ràng.
6. Nếu có yêu cầu hoàn: xác định số được hoàn, đích hoàn, hồ sơ và cơ chế phê duyệt.
7. Nếu nguồn tiền có vấn đề: chuyển ngoại lệ, không dùng đường hoàn tiền thông thường để bỏ qua kiểm soát.

Không tự động chọn “hoàn ngay” cho mọi phần dư, vì có thể đích hoàn chưa được xác minh hoặc khoản thu đã bị đối tác đảo. Cũng không tự động giữ vô thời hạn; quy trình cần có chủ sở hữu ngoại lệ và cơ chế liên hệ theo chính sách được duyệt.

### 6.3. Vòng đời hoàn phần dư

```text
Đề nghị hoàn
  -> Kiểm tra nguồn tiền và quyền yêu cầu
  -> Kiểm tra hồ sơ, đích hoàn và số khả dụng
  -> Giữ chỗ số tiền được xem xét
  -> Phê duyệt theo thẩm quyền
  -> Gửi lệnh hoàn
  -> Chờ kết quả
  -> Hoàn thành hoặc thất bại có thể xử lý tiếp
```

“Lệnh hoàn đã gửi” không phải “đã hoàn thành công”. Nếu ngân hàng báo thất bại, số tiền có thể vẫn được giữ để sửa thông tin và gửi lại hoặc được giải phóng theo quyết định; không cộng lại tiền khả dụng chỉ vì một lần gọi bị hết thời gian chờ.

Một mã yêu cầu hoàn không được tạo ra hai lệnh chi độc lập khi người dùng nhấn lại. Bổ sung chứng từ vào cùng yêu cầu cũng không làm tăng số tiền giữ chỗ. Nếu thay đổi số tiền yêu cầu, phải lưu phiên bản mới và kiểm tra lại chênh lệch giữ chỗ.

AIA quy định hoàn thanh toán thẻ quốc tế về thẻ đã dùng; không suy rộng sang nguồn khác. [Điều khoản AIA, mục hoàn trả](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

## 7. Thu nhiều kỳ: phân bổ theo lịch phí, không chia đều

### 7.1. Điều kiện trước khi lập phương án

Để dùng một khoản thu cho nhiều kỳ, cần có:

- Hợp đồng đích xác định được và không có xung đột sở hữu khoản thu.
- Mục đích thanh toán phù hợp; không lấy khoản hoàn tạm ứng để tự chuyển thành phí định kỳ.
- Chỉ định hợp lệ hoặc quy tắc ưu tiên đã được phê duyệt cho trường hợp không chỉ rõ kỳ.
- Lịch phí đủ chi tiết, bao gồm thay đổi có hiệu lực trong khoảng được đóng trước.
- Quy định có cho thu trước, số kỳ / khoảng thời gian tối đa và cách xử lý phần dư.
- Kết quả kiểm tra trạng thái hợp đồng; thu cho khôi phục hiệu lực có thể là luồng khác.
- Thống nhất tiền tệ, cách làm tròn và đơn vị nghĩa vụ phí.

Nếu kỳ tương lai chưa xác định được số phí, không tạo một kỳ giả có số tiền bằng kỳ hiện tại chỉ để tiêu hết tiền. Có thể nhận tiền chờ phân bổ nếu quy trình cho phép, nhưng phải thể hiện rõ chưa xác nhận hoàn tất kỳ tương lai.

### 7.2. Thứ tự ưu tiên là quy tắc sản phẩm, không phải quy luật tự nhiên

Các lựa chọn có thể bao gồm ưu tiên kỳ nợ cũ nhất, tuân theo kỳ khách chọn hoặc xử lý theo thứ tự nghĩa vụ của sản phẩm. Chỉ sử dụng lựa chọn đã được chủ nghiệp vụ chấp thuận. Trường hợp khách chỉ định kỳ mới nhưng sản phẩm yêu cầu xử lý kỳ nợ cũ trước phải được nhận diện là xung đột cần xử lý, không âm thầm đổi ý khách.

Quy tắc giả lập dùng trong tình huống chính:

```text
Sản phẩm học tập SP-KY:
- Cho phân bổ từng phần và ghép nhiều khoản thu.
- Chỉ phân bổ các kỳ trong phạm vi chỉ định đã được xác nhận.
- Trong phạm vi đó, kỳ đến hạn sớm hơn được xử lý trước.
- Cho đóng trước tối đa ba kỳ đã xác định được phí.
- Không tự chuyển tiền dư sang phí đóng thêm hoặc hợp đồng khác.
- Không có dung sai thiếu phí; tiền tệ là VND, đơn vị đồng.
- Phần dư chờ chỉ định; hoàn tiền đi qua luồng riêng.
```

Đây là cấu hình phục vụ giải bài, không phải tuyên bố rằng mọi sản phẩm cho phép đóng trước ba kỳ. Trong triển khai thật, phải lưu mã quy tắc và thời gian áp dụng để giải thích các quyết định trong quá khứ.

### 7.3. Thuật toán phân bổ ở mức nghiệp vụ

```text
1. Kiểm tra giao dịch nhận tiền không trùng và đủ điều kiện sử dụng.
2. Xác định hợp đồng, mục đích và chỉ định hợp lệ.
3. Lấy danh sách nghĩa vụ đủ điều kiện cùng phiên bản lịch phí.
4. Xếp nghĩa vụ theo thứ tự được chấp thuận.
5. Với từng nghĩa vụ:
   a. Tính số còn phải đóng tại thời điểm quyết định.
   b. Tính tiền khả dụng của khoản thu, loại tiền đang giữ.
   c. Chọn số phân bổ không vượt cả hai giới hạn.
   d. Ghi dự kiến và cập nhật số khả dụng dự kiến.
6. Xác định phần dư cùng nguyên nhân chưa sử dụng.
7. Kiểm tra lại phiên bản và số dư khi ghi chính thức.
8. Ghi các chi tiết phân bổ, số dư và sự kiện nghiệp vụ nhất quán.
```

Bước 7 quan trọng khi hai khoản thu đến đồng thời hoặc một yêu cầu hoàn được duyệt trong lúc lập phương án. Phương án từng hợp lệ vài giây trước có thể không còn hợp lệ tại lúc ghi. Cách bảo đảm nhất quán là vấn đề thiết kế giải pháp; yêu cầu nghiệp vụ phải nêu kết quả không được phân bổ vượt hoặc chiếm dụng hai lần.

## 8. Ví dụ hoàn chỉnh: hai khoản thu cho ba kỳ phí khác mức

### 8.1. Đầu vào và giả định

Hợp đồng giả lập BH-M01 thuộc sản phẩm học tập SP-KY, đơn vị VND. Chị Mai là bên mua, anh Bình là người được bảo hiểm; thông tin người thụ hưởng không dùng để quyết định người nhận hoàn. Không có nợ cũ, không có khoản thu khác, không có phí dịch vụ bị trừ vào tiền khách đóng.

Tại thời điểm xử lý, thay đổi quyền lợi V2 đã được chấp thuận, có hiệu lực từ 01/10/2027 và tạo mức phí mới cho các kỳ tương ứng. Bảng dưới là lịch phí được phép dùng trong tình huống, không phải suy đoán từ đề nghị thay đổi đang chờ duyệt.

| Nghĩa vụ | Ngày đến hạn | Số phải thu | Phiên bản lịch phí | Trong chỉ định ba kỳ? |
|---|---|---:|---|---|
| K1 | 01/04/2027 | 2.400.000 | V1 | Có |
| K2 | 01/07/2027 | 2.400.000 | V1 | Có |
| K3 | 01/10/2027 | 2.700.000 | V2 | Có |
| K4 | 01/01/2028 | 2.700.000 | V2 | Không |

Chị Mai đã xác nhận chỉ định đóng K1, K2 và K3. Hai khoản thu hợp lệ:

| Khoản thu | Ngày nghiệp vụ giả lập | Số tiền xác nhận | Trạng thái nguồn |
|---|---|---:|---|
| T1 | 28/03/2027 | 1.900.000 | Đủ điều kiện phân bổ |
| T2 | 29/03/2027 | 5.800.000 | Đủ điều kiện phân bổ |

Không tính lãi, không có đầu tư thêm và không có điều chỉnh thuế / phí trong tình huống. Tất cả mốc ngày chỉ nhằm minh họa diễn tiến nghiệp vụ.

### 8.2. Sau khoản thu T1: nhận đủ tiền giao dịch nhưng kỳ vẫn thiếu

| Chỉ tiêu | Kết quả |
|---|---:|
| Tiền T1 đã xác nhận | 1.900.000 |
| Phân bổ T1 vào K1 | 1.900.000 |
| K1 còn phải đóng | 500.000 |
| T1 chưa phân bổ | 0 |
| Tổng phân bổ K2 và K3 | 0 |

Khoản thu T1 đã được dùng toàn bộ; K1 mới đóng một phần. Không thể dùng cùng nhãn “hoàn tất” cho cả hai đối tượng mà không có tiền tố rõ ràng.

### 8.3. Sau khoản thu T2: bù kỳ thiếu rồi đóng hai kỳ tiếp theo

T2 được xử lý lần lượt:

1. Dùng 500.000 đồng bù phần K1 còn thiếu.
2. Dùng 2.400.000 đồng đóng đủ K2.
3. Dùng 2.700.000 đồng đóng đủ K3 theo V2.
4. Còn 200.000 đồng chưa phân bổ vì K4 ngoài chỉ định; không tự ghi một phần vào K4.

Bảng chi tiết phân bổ là kết quả nghiệp vụ cần lưu, không chỉ là phép tính tạm trên màn hình:

| Mã phân bổ | Nguồn | Nghĩa vụ | Số tiền | Căn cứ |
|---|---|---|---:|---|
| PB-01 | T1 | K1 | 1.900.000 | Chỉ định ba kỳ, thứ tự sớm trước |
| PB-02 | T2 | K1 | 500.000 | Hoàn thiện phần còn thiếu |
| PB-03 | T2 | K2 | 2.400.000 | Phí K2 theo V1 |
| PB-04 | T2 | K3 | 2.700.000 | Phí K3 theo V2 |
| Chưa phân bổ | T2 | Không gán kỳ | 200.000 | Ngoài phạm vi chỉ định |

Kiểm tra nguồn:

```text
T1: 1.900.000 = 1.900.000 phân bổ + 0 dư
T2: 5.800.000 = 500.000 + 2.400.000 + 2.700.000 + 200.000
Tổng: 7.700.000 = 7.500.000 phân bổ + 200.000 chưa phân bổ
```

Kiểm tra nghĩa vụ:

| Nghĩa vụ | Phải thu | Phân bổ ròng | Còn phải đóng | Kết quả thu phí |
|---|---:|---:|---:|---|
| K1 | 2.400.000 | 2.400.000 | 0 | Đóng đủ |
| K2 | 2.400.000 | 2.400.000 | 0 | Đóng đủ |
| K3 | 2.700.000 | 2.700.000 | 0 | Đóng đủ |
| K4 | 2.700.000 | 0 | 2.700.000 | Chưa được phân bổ |

Không báo K4 quá hạn tại tháng 3/2027 chỉ vì còn phải đóng. “Còn phải đóng” và “nợ quá hạn” là hai khái niệm khác nhau, cần xét thêm ngày đến hạn và quy tắc sản phẩm.

### 8.4. Bốn quyết định thiết kế và lý do

**Quyết định 1: lưu bốn dòng phân bổ, không chỉ lưu ba kỳ đã đóng.** Nhờ vậy có thể chứng minh K1 được tạo bởi hai nguồn và đảo đúng phần liên quan khi T2 có sự cố. Nếu chỉ lưu tổng theo kỳ, người xử lý không biết 500.000 đồng của K1 đến từ đâu.

**Quyết định 2: dùng mức 2.700.000 đồng của K3 theo V2 đã được duyệt.** Lấy 2.400.000 đồng của kỳ hiện tại cho cả ba kỳ sẽ để thiếu 300.000 đồng ở K3 nhưng hiển thị sai là hoàn tất. Giữ `scheduleVersion` trên quyết định cũng cho phép giải thích mức thu nhiều tháng sau.

**Quyết định 3: giữ 200.000 đồng ở nguồn T2, không tràn sang K4.** Chị Mai chỉ định ba kỳ; hạn mức thu trước của SP-KY cũng chỉ ba kỳ. Phần dư là trách nhiệm tiền cần xử lý tiếp, không phải cơ hội tự mở rộng chỉ định hoặc tự đầu tư.

**Quyết định 4: tách xác nhận thu phí khỏi xác nhận phạm vi bảo hiểm.** Đóng K3 trước không làm quyền lợi V2 có hiệu lực ngay trong tháng 3. Thời điểm hiệu lực thay đổi vẫn là 01/10/2027 theo giả định đã nêu.

### 8.5. Hoàn một phần tiền dư và chống sử dụng đồng thời

Ngày 30/03/2027, có yêu cầu hợp lệ hoàn 150.000 đồng từ phần dư T2; đích hoàn và hồ sơ được giả định đã đáp ứng quy trình của tình huống. Khi giữ chỗ:

| Thành phần T2 | Số tiền |
|---|---:|
| Đang phân bổ có hiệu lực | 5.600.000 |
| Chưa phân bổ khả dụng | 50.000 |
| Đang giữ cho yêu cầu hoàn | 150.000 |
| Đã hoàn thành công | 0 |
| Tổng giải thích T2 | 5.800.000 |

Một tác vụ khác muốn dùng 100.000 đồng từ phần dư phải bị từ chối hoặc yêu cầu tính lại vì chỉ còn 50.000 đồng khả dụng. Không được cho phân bổ rồi hy vọng lệnh hoàn sẽ thất bại.

Sau khi kết quả hoàn thành công được xác nhận:

```text
5.800.000 = 5.600.000 phân bổ + 50.000 khả dụng
            + 0 đang giữ + 150.000 đã hoàn
```

Nếu bản tin thành công đến hai lần, `đã hoàn` vẫn là 150.000 đồng, không phải 300.000 đồng. Nếu chỉ nhận thông báo “đã tiếp nhận lệnh”, giữ trạng thái đang xử lý và số tiền vẫn bị giữ.

### 8.6. Nhánh độc lập: T2 bị đảo trước khi có yêu cầu hoàn

Nhánh này bắt đầu lại từ trạng thái sau mục 8.3, không cộng dồn với khoản hoàn ở mục 8.5. Giả sử kênh xác nhận đảo toàn bộ T2 là 5.800.000 đồng và quy trình chấp nhận bằng chứng đảo.

Kết quả điều chỉnh:

- Tạo sự kiện đảo nguồn T2, giữ nguyên giao dịch gốc để tra cứu.
- Đảo PB-02 là 500.000, PB-03 là 2.400.000 và PB-04 là 2.700.000 đồng.
- Phần dư 200.000 đồng của T2 không còn khả dụng.
- PB-01 từ T1 vẫn có hiệu lực, không đảo theo T2.
- K1 trở lại còn phải đóng 500.000 đồng; K2 còn 2.400.000; K3 còn 2.700.000 đồng.
- Phát sự kiện thay đổi thu phí cho nghiệp vụ quản lý hiệu lực và các hồ sơ liên quan; không tự sửa kết luận quyền lợi đã ban hành.

Không được chỉ đặt tổng số tiền hợp đồng từ 7.700.000 xuống 1.900.000 đồng mà bỏ qua việc phục hồi từng nghĩa vụ. Bảng chi tiết là cơ sở cho thông báo bổ sung, đối soát và đánh giá tác động.

### 8.7. Sản phẩm đầu ra chốt ca chính

Bảng dưới là phiếu kết quả giả lập sau khi khoản hoàn ở mục 8.5 đã được xác nhận thành công; không áp dụng nhánh đảo độc lập ở mục 8.6 vào cùng phiếu. Các dòng PB-01 đến PB-04 ở mục 8.3 vẫn là chi tiết phân bổ có hiệu lực của phiếu này.

| Thành phần nghiệm thu | Giá trị đã xác định trong ca | Điều kiện đối chiếu |
|---|---|---|
| Hợp đồng và chỉ định | BH-M01; K1, K2, K3; sản phẩm SP-KY | Không có chỉ định cho K4 |
| Nguồn T1 | Nhận 1.900.000; phân bổ 1.900.000; dư 0 VND | PB-01 giải thích toàn bộ nguồn |
| Nguồn T2 | Nhận 5.800.000; phân bổ 5.600.000; khả dụng 50.000; giữ hoàn 0; đã hoàn 150.000 VND | Tổng bốn khoản sử dụng bằng tiền nhận; không trừ tiền hoàn lần nữa |
| Nghĩa vụ đã hoàn tất | K1: 2.400.000 theo V1; K2: 2.400.000 theo V1; K3: 2.700.000 theo V2; cả ba còn thiếu 0 VND | Truy từ từng nghĩa vụ về đúng PB-01 đến PB-04 |
| Nghĩa vụ ngoài chỉ định | K4 chưa phân bổ; còn phải đóng 2.700.000 VND, chưa đến hạn tại lúc chốt | Không báo quá hạn và không dùng 50.000 VND để tự đóng K4 |
| Hoàn và bản tin lặp | Hoàn thành công 150.000 VND đúng một lần; bản tin lặp không tăng tiền nhận hoặc tiền hoàn | Có kết quả kênh xác nhận và liên kết giao dịch gốc |
| Việc còn theo dõi | 50.000 VND của T2 chờ chỉ định tiếp theo | Giao người xử lý theo quy trình; chưa coi trách nhiệm phần dư đã kết thúc |

Kết luận nghiệm thu ca chính: thu và phân bổ đủ ba kỳ trong phạm vi đã chỉ định, hoàn một phần dư đúng một lần, còn nghĩa vụ theo dõi 50.000 VND chưa phân bổ. Phiếu không xác nhận hiệu lực bảo hiểm hoặc số tiền quyền lợi được chi trả; hai kết luận đó cần dữ liệu và thẩm quyền riêng. Bộ quy tắc ở mục 10 cùng AC1–AC7 ở mục 12 là phần đặc tả kiểm chứng đi kèm, không phải bằng chứng kiểm thử trên hệ thống thật.

## 9. Phiên bản hợp đồng, thay đổi phí và yêu cầu quyền lợi

### 9.1. Thay đổi sau khi đã đóng trước

Một khoản thu nhiều kỳ có thể gặp thay đổi định kỳ, bổ sung / chấm dứt quyền lợi, thay đổi mức phí hoặc hủy một yêu cầu thay đổi. BA cần phân biệt ba trường hợp:

| Trường hợp | Cách xử lý cần đặc tả |
|---|---|
| Chỉ có đề nghị, chưa được duyệt | Không sửa lịch phí chính thức như thể đã có hiệu lực |
| Đã duyệt, chưa đến ngày hiệu lực | Lưu phiên bản tương lai; dùng đúng kỳ chịu tác động theo quy tắc |
| Đã có hiệu lực và cần điều chỉnh nghĩa vụ đã phân bổ | Tạo điều chỉnh có căn cứ, tính phần thiếu / dư, không sửa mất lịch sử |

Nếu sau phân bổ, K3 giảm từ 2.700.000 xuống 2.500.000 đồng bởi quyết định hợp lệ, cần xử lý phần 200.000 đồng được giải phóng theo quy trình. Không để tổng phân bổ vào K3 vượt phải thu mới mà chỉ ẩn chênh lệch khỏi màn hình.

Nếu K3 tăng, phải tạo phần phải thu bổ sung hoặc phiên bản nghĩa vụ phù hợp. Có tiền chưa phân bổ không có nghĩa hệ thống được tự lấy bù nếu chỉ định và sản phẩm không cho phép. Phải xác định căn cứ dùng lại phần dư.

### 9.2. Liên hệ với sự kiện bảo hiểm trong quá khứ

Giả sử ở tình huống chính, sự kiện bảo hiểm xảy ra ngày 15/09/2027, hồ sơ nộp sau 01/10/2027. Bộ phận giải quyết quyền lợi phải dùng phiên bản hợp đồng có hiệu lực tại ngày sự kiện. Việc K3 đã được đóng trước theo V2 không làm phạm vi hoặc hạn mức V2 áp dụng cho sự kiện tháng 9.

Thu phí cung cấp bằng chứng về các khoản thu, kỳ phí và thay đổi lịch sử. Việc xác định phạm vi bảo hiểm, mức khấu trừ, giới hạn, hạn mức còn lại và số tiền có thể chi trả thuộc quy trình quyền lợi theo sản phẩm. Không suy ra số tiền chi trả bằng số tiền phí đã thu.

Khi có nhiều hồ sơ cùng sử dụng một hạn mức, hồ sơ bổ sung và yêu cầu trùng cần được liên kết đúng vụ việc trước khi tiêu dùng hạn mức. Sự kiện thu thêm 500.000 đồng hoặc đảo một khoản thu không được tự nhân đôi hồ sơ, tái cấp hạn mức hay tạo thêm một lần chi trả. Nếu phát sinh thông tin mới về hiệu lực tại ngày sự kiện, hệ thống chuyển tác động sang quy trình xem xét có thẩm quyền, có lịch sử và căn cứ rõ ràng.

## 10. Bảng quyết định và quy tắc nghiệp vụ mẫu

Bảng sau là đặc tả giả lập cho SP-KY. Mã quy tắc phục vụ truy vết, không phải mã pháp lý.

| Mã | Điều kiện | Quyết định | Dấu vết cần lưu |
|---|---|---|---|
| R01 | Chưa đủ bằng chứng xác nhận tiền | Không phân bổ | Nguồn chờ xác nhận, bằng chứng đang thiếu |
| R02 | Cùng mã giao dịch nguồn, cùng nội dung | Trả kết quả đã có, không cộng tiền | Mã lần nhận lại và giao dịch gốc |
| R03 | Cùng mã nhưng khác tiền / hợp đồng | Chặn xử lý tự động, tra soát | Dữ liệu xung đột, không ghi đè bản gốc |
| R04 | Đã nhận tiền nhưng chưa rõ hợp đồng / mục đích | Ghi nguồn chờ làm rõ nếu quy trình cho phép | Lý do, người phụ trách, hồ sơ bổ sung |
| R05 | Tiền khả dụng nhỏ hơn phần còn phải đóng | Phân bổ từng phần, giữ kỳ chưa đủ | Số thiếu và kỳ đích |
| R06 | Tiền vừa đủ nghĩa vụ trong chỉ định | Hoàn tất nghĩa vụ đó | Chi tiết nguồn - kỳ - phiên bản |
| R07 | Tiền lớn hơn nghĩa vụ, còn kỳ hợp lệ trong chỉ định | Xử lý tiếp theo ưu tiên được duyệt | Thứ tự và phạm vi đã dùng |
| R08 | Còn tiền nhưng hết phạm vi chỉ định | Để chưa phân bổ, không tràn kỳ | Số dư và lý do |
| R09 | Yêu cầu hoàn có đủ điều kiện và số khả dụng | Giữ chỗ, đi luồng phê duyệt | Nguồn thu, đích hoàn, bằng chứng |
| R10 | Yêu cầu hoàn trùng hoặc bổ sung chứng từ | Cập nhật cùng hồ sơ; không giữ tiền lần hai | Khóa nghiệp vụ và phiên bản yêu cầu |
| R11 | Phân bổ / hoàn đồng thời làm thay đổi số khả dụng | Kiểm tra lại trước khi ghi, không vượt số dư | Phiên bản bị xung đột và kết quả mới |
| R12 | Có bằng chứng đảo nguồn đã xác nhận | Tạo điều chỉnh và đảo phân bổ liên quan | Liên kết gốc - đảo và tác động nghĩa vụ |
| R13 | Lịch phí thay đổi trong khi lập phương án | Tính lại hoặc chuyển xử lý, không dùng bản cũ âm thầm | Phiên bản trước / sau |
| R14 | Cần xác định hiệu lực tại ngày sự kiện | Chuyển dữ liệu thu phí có lịch sử cho nghiệp vụ hợp đồng | Ngày sự kiện, thời điểm nhận phí, phiên bản |

Một quy tắc sản phẩm chưa được xác định phải trở thành điểm cần làm rõ, không được điền mặc định chỉ để bảng đủ dòng. Đặc biệt, thu phí đầu tiên, khôi phục hiệu lực và đóng phí định kỳ có thể có điều kiện khác nhau dù cùng nhận tiền vào một tài khoản thu.

## 11. Lỗi thường gặp và cách sửa

| Lỗi / tình huống | Hậu quả nghiệp vụ | Cách kiểm soát |
|---|---|---|
| Gọi giao dịch thành công là kỳ đã đủ | Khách hiểu sai phần thiếu | Tách trạng thái nguồn thu và nghĩa vụ |
| Chia tiền cho mức phí hiện tại | Sai số kỳ khi biểu phí thay đổi | Phân bổ lần lượt theo từng nghĩa vụ và phiên bản |
| Tự ghi phần dư là phí đóng thêm | Đổi mục đích tiền không có căn cứ | Kiểm tra sản phẩm, chỉ định và giới hạn riêng |
| Dùng tổng tiền bên mua để bù mọi hợp đồng | Dùng sai nguồn / hợp đồng | Kiểm soát phạm vi chỉ định và quyền yêu cầu |
| Nhận lại bản tin thành công rồi cộng tiền | Dư giả, hoàn hoặc phân bổ quá mức | Nhận diện giao dịch trùng theo khóa nguồn ổn định |
| Coi hai khoản cùng số tiền là trùng | Bỏ sót khoản khách thực đóng lần hai | Phân biệt trùng bản tin với hai giao dịch tiền thực |
| Dùng ảnh chụp chuyển khoản làm xác nhận cuối | Ghi thu chưa đủ chứng cứ | Kiểm chứng theo kênh và xử lý chờ xác nhận |
| Trừ phí đối tác vào tiền khách đã đóng | Tạo thiếu phí giả | Tách số tiền khách trả, phí kênh và quyết toán |
| Phân bổ phần tiền đang giữ hoàn | Cùng một tiền dùng hai lần | Kiểm tra khả dụng tại lúc ghi |
| Hết thời gian chờ lệnh hoàn rồi gửi lệnh mới | Hoàn trùng | Tra cứu kết quả cũ và giữ khóa nghiệp vụ |
| Đảo toàn bộ kỳ khi chỉ một nguồn bị đảo | Làm mất khoản thu hợp lệ khác | Đảo theo chi tiết phân bổ có nguồn |
| Xóa giao dịch sai để nhập lại | Mất khả năng giải thích lịch sử | Tạo điều chỉnh có liên kết và lý do |
| Đóng trước kỳ mới rồi nâng quyền lợi sớm | Áp dụng sai phiên bản tại ngày sự kiện | Tách lịch thu phí và lịch hiệu lực quyền lợi |
| Nhận hồ sơ bổ sung như một yêu cầu hoàn mới | Giữ hoặc chi tiền lặp | Liên kết hồ sơ, kiểm tra số đã giữ / đã hoàn |
| Nhắc khách quá hạn cho khoản đã nhận chờ đối soát | Khiếu nại, khách nộp lặp | Thông báo đúng trạng thái chờ và tra soát |

Các lỗi trên cần được đưa vào dữ liệu kiểm thử có thể tái lập. Không chỉ kiểm thử con đường khách trả đúng một kỳ trong một giao dịch.

## 12. Tiêu chí chấp nhận theo tình huống

Các tiêu chí dưới đây dùng cấu hình SP-KY đã nêu, không suy rộng thành quy tắc chung cho sản phẩm thật.

### AC1. Khoản thu thiếu vẫn được nhận và kỳ chưa đủ

```gherkin
Given K1 phải thu 2.400.000 VND và chưa có phân bổ
And sản phẩm cho phép phân bổ từng phần
When T1 được xác nhận với 1.900.000 VND và chỉ định K1 hợp lệ
Then phân bổ có hiệu lực từ T1 vào K1 là 1.900.000 VND
And K1 còn phải đóng 500.000 VND
And T1 không còn tiền khả dụng
And hệ thống không tự kết luận hợp đồng đã được gia hạn
```

### AC2. Ghép tiền và thu nhiều kỳ theo phiên bản

```gherkin
Given trạng thái sau AC1
And K2 phải thu 2.400.000 VND, K3 phải thu 2.700.000 VND
And chỉ định hợp lệ bao gồm K1, K2, K3, không gồm K4
When T2 được xác nhận với 5.800.000 VND
Then T2 phân bổ 500.000 VND vào K1
And T2 phân bổ 2.400.000 VND vào K2
And T2 phân bổ 2.700.000 VND vào K3
And 200.000 VND của T2 còn chưa phân bổ
And K4 không có phân bổ từ T2
```

### AC3. Bản tin trùng không phải một lần đóng phí mới

```gherkin
Given T2 đã được ghi nhận và phân bổ theo AC2
When cùng nguồn gửi lại cùng mã T2 với cùng nội dung
Then tổng tiền xác nhận của T2 vẫn là 5.800.000 VND
And không có dòng phân bổ nghiệp vụ mới
And kết quả đã xử lý được trả lại hoặc liên kết để tra cứu
```

### AC4. Giữ tiền hoàn ngăn phân bổ chồng

```gherkin
Given T2 còn dư 200.000 VND sau AC2
And đã giữ 150.000 VND cho một yêu cầu hoàn hợp lệ
When tác vụ khác yêu cầu dùng 100.000 VND từ phần dư T2
Then tác vụ không được ghi sử dụng 100.000 VND
And số khả dụng được kiểm tra là 50.000 VND
And tiền giữ cho hoàn không bị giảm bởi tác vụ phân bổ đó
```

### AC5. Đảo theo nguồn, không xóa khoản thu khác

```gherkin
Given trạng thái sau AC2 và chưa phát sinh hoàn tiền
When có bằng chứng hợp lệ đảo toàn bộ T2
Then các phân bổ từ T2 bị điều chỉnh đảo có liên kết
And phân bổ 1.900.000 VND từ T1 vào K1 vẫn có hiệu lực
And K1 còn thiếu 500.000 VND
And K2 còn phải đóng 2.400.000 VND, K3 còn phải đóng 2.700.000 VND
And phần dư T2 không còn khả dụng
```

### AC6. Hồ sơ bổ sung không làm tăng lần hoàn

```gherkin
Given yêu cầu hoàn HT-01 đã giữ 150.000 VND từ T2
When người xử lý gắn chứng từ bổ sung hợp lệ vào HT-01
Then tổng tiền giữ cho HT-01 vẫn là 150.000 VND
And không tạo một yêu cầu hoàn độc lập chỉ vì có tệp bổ sung
And lịch sử chứng từ và kết quả kiểm chứng được lưu trong HT-01
```

### AC7. Xung đột phiên bản lịch phí phải được phát hiện

```gherkin
Given phương án đang dùng lịch phí V1 cho một kỳ tương lai
And trước lúc ghi có phiên bản thay đổi đã được duyệt áp dụng cho kỳ đó
When hệ thống xác nhận phương án
Then không ghi âm thầm theo phiên bản cũ
And phải tính lại hoặc chuyển xử lý theo quy trình
And lưu căn cứ phiên bản được sử dụng trong quyết định cuối
```

## 13. Bằng chứng, thông báo và đối soát

### 13.1. Bộ bằng chứng tối thiểu để giải thích một kết quả

Với mỗi khoản thu, người kiểm tra cần lần theo được:

1. Bản ghi kênh gốc và mã giao dịch ổn định, cùng các lần nhận bản tin.
2. Số tiền, tiền tệ, người nộp và các thời điểm nghiệp vụ.
3. Hợp đồng đích, mục đích, chỉ định hợp lệ và bằng chứng liên quan.
4. Lịch phí cùng phiên bản đã dùng khi tính và khi ghi.
5. Chi tiết phân bổ đang hiệu lực, chi tiết đã đảo, phần dư và phần đang giữ.
6. Yêu cầu hoàn, chứng từ bổ sung, người phê duyệt và kết quả thực hiện.
7. Các sự kiện đã gửi cho nghiệp vụ hiệu lực, thông báo đã phát và kết quả đối soát.

Không cần đưa toàn bộ dữ liệu cá nhân lên mọi màn hình. Vai trò thu phí cần đủ dữ liệu định danh và mục đích; thông tin người thụ hưởng hoặc hồ sơ quyền lợi chỉ được truy cập theo phạm vi công việc phù hợp.

AIA hướng dẫn khách lưu chứng từ hoặc thông báo giao dịch và mô tả các bước xác nhận giữa đối tác thu hộ với doanh nghiệp. Đây là cơ sở tham khảo cho việc phân biệt chứng từ kênh và thông báo ghi nhận, không phải bằng chứng rằng mọi thông báo trên mọi kênh có cùng giá trị nghiệp vụ. [Các kênh đóng phí AIA](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

### 13.2. Ba góc nhìn cần khớp nhau

| Góc nhìn | Cần so khớp | Không được thay thế cho |
|---|---|---|
| Kênh thu | Mã giao dịch, số khách trả, trạng thái, đảo, quyết toán | Kết luận kỳ đã đủ |
| Sổ chi tiết thu / phân bổ | Nguồn tiền, dòng phân bổ, số dư, giữ hoàn, hoàn | Quyết định kế toán tổng hợp cuối cùng |
| Nghĩa vụ phí | Phải thu, điều chỉnh, đã phân bổ, còn thiếu | Kết luận chi trả bảo hiểm |

Đối soát theo nguồn phát hiện giao dịch thiếu / thừa giữa hai hệ thống. Đối soát theo nghĩa vụ phát hiện phân bổ sai kỳ hoặc sai phiên bản. Tổng tiền khớp chưa đủ: hai kỳ có thể bị hoán đổi phân bổ nhưng tổng vẫn đúng.

### 13.3. Thông báo kết quả nên tách nội dung

Tại điểm chốt sau phân bổ ở mục 8.3, trước khi giữ hoặc hoàn tiền ở mục 8.5, thông báo giả lập có thể nêu:

> Đã ghi nhận tổng 7.700.000 đồng từ T1 và T2 cho BH-M01. Đã phân bổ đủ K1: 2.400.000 đồng, K2: 2.400.000 đồng và K3: 2.700.000 đồng. Còn 200.000 đồng chưa phân bổ, đang chờ chỉ định xử lý theo quy trình. Việc đóng trước K3 không làm thay đổi ngày hiệu lực quyền lợi đã được chấp thuận.

Không dùng cụm “đã nhận đủ mọi phí” khi chỉ nhận đủ ba nghĩa vụ trong một chỉ định. Thông báo cần nêu phạm vi, số dư và việc cần làm tiếp; nếu gửi hướng dẫn hoàn hoặc chuyển mục đích, phải dựa trên lựa chọn thực sự được hỗ trợ.

Prudential công bố quy trình yêu cầu liên quan hợp đồng với thông tin đích thanh toán hoặc hợp đồng nhận chuyển đóng phí, cùng yêu cầu chứng từ theo trường hợp. Điều này minh họa rằng chuyển đóng phí và chi trả là các yêu cầu cần định danh đích rõ ràng, không chỉ là đổi một số dư trên màn hình. [Các yêu cầu liên quan đến hợp đồng Prudential](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/quy-trinh/cac-yeu-cau-lien-quan-den-hop-dong/).

## 14. Bài thực hành

Các bài độc lập, không cộng dồn số tiền hoặc trạng thái giữa các bài. Trừ khi đề nêu khác, dùng sản phẩm giả lập cho phân bổ từng phần, không dung sai, cùng tiền tệ VND và không có phí kênh.

### Bài 1. Phân biệt khoản thu đã dùng hết và kỳ phí đã đủ

Kỳ A phải thu 3.000.000 đồng. Khoản thu X là 1.200.000 đồng đã xác nhận và phân bổ toàn bộ vào A. Khách hỏi: “Tôi đã thanh toán thành công rồi, sao vẫn còn thiếu?”

Yêu cầu: tính số còn phải đóng; nêu riêng trạng thái nguồn X và nghĩa vụ A; viết một thông báo ngắn không suy diễn hiệu lực hợp đồng.

### Bài 2. Thu nhiều kỳ với mức phí thay đổi

Ba kỳ B1, B2, B3 lần lượt phải thu 1.500.000, 1.500.000 và 1.800.000 đồng. B1 đã có 400.000 đồng phân bổ hợp lệ từ một nguồn cũ. Khoản thu Y mới là 4.000.000 đồng, chỉ định hợp lệ cả ba kỳ theo thứ tự B1 trước, B3 sau.

Yêu cầu: lập các dòng phân bổ từ Y; tính số còn thiếu từng kỳ và tiền chưa phân bổ; kiểm tra tổng nguồn Y. Không dùng 4.000.000 chia 1.500.000 để suy số kỳ.

### Bài 3. Tiền dư đồng thời có yêu cầu hoàn và phân bổ

Khoản thu Z có 600.000 đồng chưa phân bổ. Yêu cầu hoàn H được chấp thuận giữ 450.000 đồng nhưng chưa gửi lệnh. Một yêu cầu phân bổ mới muốn dùng 200.000 đồng, đủ quyền chỉ định và có nghĩa vụ đích hợp lệ.

Yêu cầu: xác định số khả dụng; giải thích có được dùng 200.000 đồng hay không; mô tả kết quả nếu khách hủy H hợp lệ trước khi lệnh hoàn được gửi và việc giải phóng giữ chỗ đã hoàn tất. Không coi ý định hủy là đã giải phóng tiền.

### Bài 4. Giao dịch trùng khác với hai lần chuyển thật

Kênh gửi mã Q-101 hai lần, cùng hợp đồng, cùng 2.000.000 đồng. Sau đó kênh gửi mã Q-102 cũng 2.000.000 đồng; tra cứu xác nhận đây là giao dịch tiền khác, không phải bản sao Q-101. Nghĩa vụ hiện tại còn phải đóng 2.500.000 đồng; không có kỳ khác trong chỉ định.

Yêu cầu: tính tổng tiền thực nhận; phân bổ và số dư theo từng nguồn theo thứ tự Q-101 rồi Q-102; nêu cách xử lý nếu một lần nhận Q-101 lại mang số tiền 2.100.000 đồng. Không tự sửa giao dịch gốc để khớp bản tin sau.

### Bài 5. Đảo nguồn và truy vấn ngày sự kiện

Hợp đồng giả lập có C1 phải thu 2.000.000 đồng, C2 phải thu 2.600.000 đồng. R1 phân bổ 1.500.000 vào C1; R2 phân bổ 500.000 vào C1 và 2.600.000 vào C2. C2 gắn với V2 có hiệu lực 01/08/2027; trước đó là V1. Sau khi ghi thu đủ, R2 bị đảo toàn bộ có bằng chứng hợp lệ. Không có hoàn tiền.

Một hồ sơ quyền lợi có ngày sự kiện 20/07/2027, được bổ sung chứng từ sau 01/08/2027. Yêu cầu: lập số còn phải đóng sau đảo; xác định phiên bản cần dùng để đánh giá sự kiện; nêu thông tin thu phí cần chuyển cho bộ phận quyền lợi và hai điều không được tự kết luận từ dữ liệu này.

<details>
<summary>Gợi ý tự đối chiếu bài tập</summary>

**Bài 1.** A còn phải đóng 1.800.000 đồng. X đã xác nhận và phân bổ toàn bộ; A mới đóng một phần. Thông báo có thể viết: “Đã ghi nhận 1.200.000 đồng vào kỳ A có số phải thu 3.000.000 đồng; kỳ còn phải đóng 1.800.000 đồng.” Không thêm kết luận đã gia hạn hoặc mất hiệu lực.

**Bài 2.** Y vào B1 là 1.100.000 đồng, B2 là 1.500.000, B3 là 1.400.000. Tổng dùng Y là 4.000.000 đồng, không dư. B1 và B2 đủ; B3 còn thiếu 400.000 đồng. Phần 400.000 đồng của nguồn cũ chỉ tính vào B1, không tính là tiền nhận mới của Y.

**Bài 3.** Khả dụng là 150.000 đồng nên không được ghi phân bổ 200.000 đồng. Sau khi hủy H hợp lệ và giải phóng 450.000 đồng thành công, khả dụng trở lại 600.000 đồng nếu không có biến động khác. Lúc đó có thể xét lại yêu cầu 200.000 đồng, kiểm tra lại số dư và điều kiện tại thời điểm ghi; không lấy kết quả kiểm tra cũ làm chấp thuận tự động.

**Bài 4.** Tổng thực nhận 4.000.000 đồng. Q-101 đóng 2.000.000 vào nghĩa vụ, dư 0; Q-102 đóng 500.000, dư 1.500.000 đồng. Lần lặp Q-101 không làm phát sinh tiền. Nếu cùng mã Q-101 mang 2.100.000 đồng, đưa vào ngoại lệ xung đột, kiểm chứng với kênh và giữ bản gốc; không cộng chênh 100.000 đồng hoặc thay số cũ khi chưa có quyết định hợp lệ.

**Bài 5.** Đảo các phân bổ từ R2: C1 còn 1.500.000 đã đóng, thiếu 500.000; C2 không còn phân bổ, còn phải đóng 2.600.000 đồng. Sự kiện 20/07 phải được xem theo V1 có hiệu lực tại ngày đó, không theo V2 chỉ vì hồ sơ được bổ sung tháng 8. Cần gửi lịch sử thu, ngày nghiệp vụ, căn cứ đảo, các nghĩa vụ chịu tác động, lịch sử hiệu lực và phiên bản liên quan. Không tự kết luận từ dữ liệu thu phí rằng hồ sơ chắc chắn bị từ chối hoặc chắc chắn được trả một số tiền cụ thể; cũng không tự cấp lại hạn mức do có chứng từ bổ sung.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một khoản thu đã phân bổ hết vẫn có thể đi cùng kỳ phí chưa hoàn tất?
2. Khi nào 200.000 đồng dư được xem là phí đóng thêm? Cần tránh suy luận nào?
3. Vì sao thu nhiều kỳ phải dùng lịch phí theo kỳ thay vì mức phí hiện tại?
4. Hai giao dịch có cùng số tiền và cùng ngày có đủ căn cứ coi là trùng không?
5. Phần tiền đang giữ cho hoàn có được dùng để bù kỳ thiếu trong lúc chờ ngân hàng không?
6. Nếu đối tác chuyển ròng thấp hơn tiền khách thanh toán do phí kênh, có mặc nhiên ghi khách thiếu phí không?
7. Khi chỉ một nguồn bị đảo, vì sao phải đảo theo chi tiết phân bổ chứ không đảo toàn bộ kỳ?
8. Một kỳ tương lai đã đóng trước và có phiên bản quyền lợi mới có làm phiên bản đó áp dụng cho sự kiện trước ngày hiệu lực không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Nguồn tiền và nghĩa vụ là hai đối tượng. Toàn bộ khoản thu nhỏ hơn số phải thu vẫn được dùng hết nhưng kỳ còn thiếu.
2. Chỉ khi đáp ứng điều kiện sản phẩm, mục đích và chỉ định hợp lệ cùng giới hạn liên quan. Không tự đổi nhãn tiền dư thành phí đóng thêm.
3. Mức phí có thể khác theo thay đổi hợp đồng hoặc định kỳ. Dùng mức hiện tại có thể báo đủ sai kỳ tương lai và làm sai phần dư.
4. Không. Cần khóa nhận diện nguồn, mã giao dịch, nội dung và chứng cứ; hai lần chuyển thật có thể trùng số tiền và ngày.
5. Không được dùng phần đang giữ. Chỉ sử dụng sau khi giữ chỗ được giải phóng hợp lệ hoặc có quyết định thay thế được ghi nhận nhất quán.
6. Không. Phải kiểm tra thỏa thuận phí và chứng từ, tách tiền khách trả với phí kênh và số quyết toán; không tạo thiếu phí giả.
7. Một kỳ có thể chứa tiền của nhiều nguồn. Đảo toàn bộ kỳ có thể xóa cả nguồn còn hợp lệ, làm sai số còn phải đóng.
8. Không. Phiên bản áp dụng cho sự kiện được xác định theo ngày sự kiện và điều kiện hợp đồng; thu trước không tự kéo sớm ngày hiệu lực.

</details>

## 16. Checklist nghiệm thu

- [ ] Đã xác định phạm vi sản phẩm và phân biệt thu đầu tiên, định kỳ, đóng thêm, hoàn tạm ứng, khôi phục hiệu lực.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng, người nộp và chủ phương tiện thanh toán.
- [ ] Đã làm rõ quyền chỉ định kỳ đích, chuyển mục đích và yêu cầu hoàn.
- [ ] Đã có đơn vị nghĩa vụ phí và quy tắc phân chia sản phẩm chính / bổ sung.
- [ ] Đã phân biệt các mốc thời gian và căn cứ xác định ngày nghiệp vụ nhận phí.
- [ ] Đã quy định bằng chứng đủ để xác nhận nguồn tiền theo từng kênh.
- [ ] Đã mô tả khoản thu chờ rõ hợp đồng / mục đích, không làm thất lạc tiền đã nhận.
- [ ] Đã chọn rõ mô hình ghi nhận thanh toán từng phần và cách ghép nguồn.
- [ ] Đã xác định có hay không dung sai; không dùng làm tròn để tự miễn nghĩa vụ.
- [ ] Đã mô tả phạm vi thu trước, lịch phí tương lai và thứ tự phân bổ được phê duyệt.
- [ ] Đã lưu phiên bản lịch phí, điều khoản và chỉ định trên quyết định phân bổ.
- [ ] Đã có phương trình bảo toàn tiền theo nguồn và kiểm tra số còn phải đóng theo kỳ.
- [ ] Đã tách phần dư, tiền trả trước, phí đóng thêm, tiền giữ hoàn và tiền đã hoàn.
- [ ] Đã ngăn phân bổ / hoàn vượt số khả dụng khi các tác vụ chạy đồng thời.
- [ ] Đã kiểm thử bản tin trùng, nội dung xung đột và hai giao dịch tiền thật giống số tiền.
- [ ] Đã mô tả đảo nguồn, đảo phân bổ và điều chỉnh lịch phí không xóa lịch sử.
- [ ] Đã đối soát số khách trả, phí kênh, quyết toán và số đã phân bổ theo đúng bản chất.
- [ ] Đã tách thông báo thu phí khỏi kết luận hiệu lực và kết luận quyền lợi bảo hiểm.
- [ ] Đã chuyển được lịch sử cần thiết cho đánh giá theo ngày sự kiện, không cấp lại hoặc tiêu dùng trùng hạn mức.
- [ ] Đã có bộ tình huống thiếu, thừa, nhiều kỳ, hoàn đồng thời, đổi phiên bản và đảo sau phân bổ.

## 17. Kết luận

Ghi nhận thanh toán thiếu, thanh toán thừa và thu nhiều kỳ là bài toán xác định đúng quan hệ giữa nguồn tiền và nghĩa vụ phí. Một kết quả đáng tin phải trả lời được tiền đã được xác nhận bao nhiêu, dùng vào kỳ nào theo phiên bản nào, còn thiếu hoặc dư bao nhiêu, phần nào bị giữ và điều gì xảy ra khi có thay đổi hoặc đảo giao dịch.

Thiết kế tốt không tiêu hết tiền bằng mọi giá và không dùng trạng thái “đã thanh toán” thay cho mọi quyết định bảo hiểm. Nó giữ đúng chỉ định, đúng điều kiện sản phẩm, bảo toàn tiền và cung cấp lịch sử đủ rõ để các nghiệp vụ hiệu lực, quyền lợi và đối soát tiếp tục xử lý đúng phạm vi.

## 18. Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra ngày 17/12/2026. Nguồn pháp luật dùng để xác định khái niệm và ranh giới pháp lý; tài liệu doanh nghiệp dùng làm ví dụ cho sự khác nhau theo kênh và quy trình. Các bảng số liệu, mã quy tắc SP-KY, ví dụ, sơ đồ và tiêu chí chấp nhận trong bài là thiết kế học tập độc lập, không phải tài liệu vận hành của các doanh nghiệp được dẫn.

1. **Công báo Chính phủ, Luật Kinh doanh bảo hiểm, bản hợp nhất năm 2026.** Tham khảo Điều 4 về vai trò và phí bảo hiểm, Điều 37 về đóng phí nhân thọ. Khi áp dụng cho hợp đồng thật cần kiểm tra văn bản và điều khoản có hiệu lực liên quan. [Đọc bản Công báo](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf).
2. **AIA Việt Nam, Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến, phiên bản V2025.1, hiệu lực 11/09/2025.** Tham khảo việc phân biệt mục đích thanh toán, chủ thể và hoàn trả theo phương tiện thanh toán. Không dùng như điều khoản của SP-KY. [Đọc điều khoản](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).
3. **AIA Việt Nam, Các kênh và cách kiểm tra đóng phí bảo hiểm.** Tham khảo chuỗi truy vấn thông tin, giao dịch, chứng từ và xác nhận. Không suy rộng trạng thái một kênh thành trạng thái hiệu lực của mọi hợp đồng. [Đọc hướng dẫn](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).
4. **Prudential Việt Nam, Các yêu cầu liên quan đến hợp đồng.** Tham khảo yêu cầu định danh đích thanh toán / chuyển đóng phí và hồ sơ theo trường hợp. Các điều kiện thực tế cần được kiểm tra ở phiên bản quy trình áp dụng. [Đọc quy trình](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/quy-trinh/cac-yeu-cau-lien-quan-den-hop-dong/).
