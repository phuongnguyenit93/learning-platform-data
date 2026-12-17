# Phân biệt báo giá tư vấn với phí được thẩm định chấp thuận

> Một con số phí có thể đúng với giả định tư vấn nhưng chưa phải mức phí doanh nghiệp bảo hiểm đã chấp thuận cho hồ sơ cụ thể. Khi phân tích nghiệp vụ, cần nối được báo giá, hồ sơ yêu cầu bảo hiểm, quyết định thẩm định, sự chấp thuận của bên mua và hợp đồng phát hành bằng các phiên bản có thể kiểm chứng.
>
> Bài học tập trung vào việc xác định nguồn gốc và phạm vi sử dụng của từng con số phí, không hướng dẫn lựa chọn sản phẩm cho một cá nhân. Toàn bộ sản phẩm, nhân vật, mức phí, ngày tháng, điều kiện và mã trong các tình huống dưới đây đều là dữ liệu giả lập phục vụ học tập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phí dự kiến trên báo giá tư vấn, phí được thẩm định chấp thuận và phí ghi nhận trên hợp đồng đã phát hành.
2. Chỉ ra những giả định khiến mức phí sau thẩm định khác báo giá ban đầu mà không kết luận vội rằng hệ thống tính sai.
3. Mô hình hóa quyết định thẩm định, điều kiện kèm theo, hạn chấp thuận và việc khách hàng chấp thuận đúng phiên bản.
4. Đối chiếu chênh lệch theo quyền lợi, hệ số tăng phí, định kỳ đóng và trạng thái số tiền đã nhận.
5. Đặt quy tắc ngăn báo giá cũ, quyết định hết hạn hoặc yêu cầu trùng làm phát hành sai hợp đồng.
6. Truy vết từ hợp đồng phát hành đến phiên bản điều khoản có hiệu lực tại ngày xảy ra sự kiện bảo hiểm.

## 1. Vì sao BA bảo hiểm phải phân biệt hai con số phí?

Trong luồng bán hàng, tư vấn viên thường cần một con số nhanh để trình bày phương án. Hệ thống báo giá sử dụng các dữ liệu đã biết tại thời điểm đó, chẳng hạn tuổi tính phí theo quy tắc sản phẩm, số tiền bảo hiểm, quyền lợi bổ sung và nhóm rủi ro giả định. Hồ sơ đầy đủ có thể chưa được thu thập hoặc chưa được thẩm định.

Trong luồng thẩm định, doanh nghiệp bảo hiểm đánh giá hồ sơ cụ thể theo thẩm quyền và quy tắc áp dụng. Kết quả có thể giữ nguyên phương án, tăng phí một quyền lợi, sửa phạm vi bảo hiểm, yêu cầu thêm thông tin, hoãn hoặc từ chối. Một hệ thống chỉ có trường `premium` sẽ dễ đánh đồng nhiều kết quả có ý nghĩa khác nhau.

NAIC mô tả thẩm định là quá trình doanh nghiệp bảo hiểm xem xét rủi ro và xác định mức phí phù hợp; dữ liệu hồ sơ được dùng để phân loại rủi ro. Đây là cơ sở khái niệm, không phải bảng quy tắc tính phí áp dụng cho mọi sản phẩm hoặc thị trường. [NAIC: Accelerated Underwriting](https://content.naic.org/insurance-topics/accelerated-underwriting).

Những lỗi nghiệp vụ thường xuất hiện tại điểm giao giữa các hệ thống:

- CRM vẫn hiển thị mức tư vấn cũ, trong khi hệ thống thẩm định đã có điều kiện mới.
- Cổng thanh toán đã nhận tiền, nhưng khách hàng chưa chấp thuận phương án tăng phí.
- Hệ thống phát hành dùng đúng tổng tiền nhưng sai quyền lợi, mức khấu trừ hoặc loại trừ.
- Dịch vụ sinh minh họa tạo lại tài liệu bằng biểu phí hiện tại, làm mất bằng chứng tư vấn trước đó.
- Bộ phận giải quyết quyền lợi lấy bảng minh họa thay vì hợp đồng và sửa đổi áp dụng.

BA cần làm rõ **con số nào, của tài liệu nào, phiên bản nào, được ai chấp thuận và dùng cho hành động gì**. Chỉ so sánh hai tổng tiền là chưa đủ.

## 2. Bốn đối tượng cần tách biệt

| Đối tượng | Câu hỏi chính | Dữ liệu tiêu biểu | Không được tự suy ra |
|---|---|---|---|
| Báo giá tư vấn | Với các giả định đang nhập, phương án dự kiến có mức phí bao nhiêu? | Mã báo giá, phiên bản, biểu phí, đầu vào, giả định rủi ro, hạn sử dụng | Hồ sơ đã được bảo hiểm chấp thuận |
| Bảng minh họa | Quyền lợi và các giá trị được trình bày theo những giả định nào? | Phiên bản sản phẩm, quyền lợi, thời hạn, phần bảo đảm và không bảo đảm nếu có | Mọi giá trị tương lai đều được bảo đảm |
| Quyết định thẩm định | Doanh nghiệp chấp thuận hồ sơ cụ thể theo điều kiện nào? | Mã quyết định, phiên bản hồ sơ, mức phí, điều kiện, thẩm quyền, hạn chấp thuận | Hợp đồng đã có hiệu lực |
| Hợp đồng đã phát hành | Các bên đã giao kết và doanh nghiệp đã phát hành những nội dung nào? | Số hợp đồng, tài liệu hợp đồng, ngày hiệu lực, quyền lợi, phí, sửa đổi | Mọi quyền lợi trong phương án tư vấn ban đầu còn nguyên |

Trong bài này, **phí được thẩm định chấp thuận** là mức phí hoặc lịch phí nằm trong quyết định thẩm định còn hợp lệ cho một phiên bản hồ sơ xác định. Với sản phẩm khác, cách gọi hoặc công cụ nghiệp vụ có thể khác; BA phải thống nhất thuật ngữ với đơn vị sở hữu quy trình.

Từ “chấp thuận” phải có chủ thể rõ ràng:

- Doanh nghiệp bảo hiểm **chấp thuận rủi ro** thông qua thẩm định.
- Bên mua bảo hiểm **chấp thuận phương án và điều kiện** được đề nghị.
- Hệ thống phát hành **kiểm tra đủ điều kiện để phát hành** theo quy trình đã được phê duyệt.

Ba hành vi này không thay thế lẫn nhau. Trường hợp có bảo hiểm tạm thời, chấp thuận tự động hoặc giao kết tức thời phải được mô hình hóa thành quy tắc riêng, không suy ra từ một biên nhận tiền hay từ nhãn “đã duyệt”.

### 2.1 Bên mua, người được bảo hiểm và người thụ hưởng

Một hồ sơ giả lập có ba người:

| Vai trò | Người trong ví dụ | Ý nghĩa cần giữ trong dữ liệu |
|---|---|---|
| Bên mua bảo hiểm | An | Chủ thể giao kết, thực hiện quyền và nghĩa vụ theo hợp đồng |
| Người được bảo hiểm | Bình | Người có tính mạng hoặc sức khỏe gắn với rủi ro trong phương án |
| Người thụ hưởng | Chi | Người được chỉ định nhận quyền lợi phù hợp với hợp đồng và loại sự kiện |
| Người nộp tiền | An | Vai trò tài chính; trùng người với bên mua trong ca này nhưng vẫn là vai trò riêng |

Thông tin của Bình có thể liên quan đến kết quả thẩm định. Việc Chi là người thụ hưởng không làm Chi trở thành người được bảo hiểm hoặc người có thẩm quyền chấp thuận mọi thay đổi. Trong sản phẩm thực tế, ai phải ký hoặc đồng ý với nội dung nào cần được xác định theo quy định và tài liệu áp dụng, không hard-code rằng một người luôn ký thay tất cả.

## 3. Báo giá dự kiến phụ thuộc vào giả định nào?

Một báo giá có thể lưu:

- Sản phẩm và phiên bản cấu hình sản phẩm.
- Biểu phí và quy tắc tính tuổi đã sử dụng.
- Người được bảo hiểm và bộ dữ liệu đầu vào tại thời điểm tính.
- Số tiền bảo hiểm, thời hạn bảo hiểm, thời hạn đóng phí.
- Quyền lợi chính, quyền lợi bổ sung và người được bảo hiểm tương ứng.
- Nhóm rủi ro giả định hoặc điều kiện tính phí tiêu chuẩn.
- Định kỳ đóng phí, đơn vị tiền tệ và quy tắc làm tròn.
- Thuế, khoản thu khác hoặc ưu đãi nếu sản phẩm thực tế có áp dụng.
- Thời điểm tính, hạn dùng của báo giá và các thay đổi buộc phải tính lại.

Một khoản trong danh sách chỉ được dùng khi sản phẩm cho phép và nguồn quy tắc đã được phê duyệt. Không tự thêm phụ phí, thuế hoặc chiết khấu để làm công thức có vẻ đầy đủ.

**Hạn sử dụng báo giá không phải lời hứa giữ nguyên kết quả thẩm định.** Trong mô hình giả lập của bài, hạn này chỉ cho biết khoảng thời gian báo giá có thể được dùng để lập hồ sơ với các giả định đã ghi. Hạn chấp thuận quyết định thẩm định là một mốc khác.

Nếu biểu phí thay đổi giữa lúc báo giá và lúc phát hành, cần xác định rõ quy tắc chuyển tiếp: giữ giá khi đáp ứng điều kiện nào, tính lại ở mốc nào và ai phê duyệt ngoại lệ. BA không được mặc định dùng “biểu phí mới nhất” hoặc “biểu phí lúc tư vấn” cho mọi hồ sơ.

## 4. Thẩm định có thể tạo những kết quả nào?

Bảng dưới là bộ mã trạng thái thiết kế cho bài tập, không phải bộ mã bắt buộc của ngành.

| Kết quả | Có mức phí có thể dùng để phát hành ngay không? | Việc cần làm tiếp |
|---|---|---|
| `PENDING_INFORMATION` | Chưa | Thu thập và xác minh thông tin còn thiếu |
| `APPROVED_STANDARD` | Có thể có, nếu đủ các điều kiện còn lại | Đối chiếu phương án, chấp thuận và điều kiện phát hành |
| `APPROVED_WITH_TERMS` | Có phương án đã được duyệt kèm điều kiện | Trình bày chênh lệch, nhận chấp thuận đúng phiên bản, hoàn tất điều kiện |
| `POSTPONED` | Không | Lưu lý do, mốc hoặc điều kiện xem xét lại theo quy trình |
| `DECLINED` | Không | Kết thúc hoặc xử lý hướng khác được phép; không biến thành phí bằng 0 |
| `SUPERSEDED` | Không còn là quyết định hiện hành | Truy vết quyết định thay thế và vô hiệu hóa khả năng phát hành từ bản cũ |
| `EXPIRED` | Không theo luồng thông thường | Đánh giá lại hoặc xin quyết định mới theo quy tắc được duyệt |

“Tăng phí” và “thêm loại trừ” không nhất thiết cùng xuất hiện. Một quyết định giữ nguyên tổng phí vẫn có thể thay đổi phạm vi bảo hiểm, vì vậy điều kiện `approvedPremium == quotedPremium` không đủ để bỏ bước so sánh và xác nhận.

### 4.1 Phân biệt quyết định dứt khoát với yêu cầu thông tin

Thông báo “cần bổ sung tài liệu” chưa phải quyết định chấp thuận rủi ro. Dịch vụ trả về một con số tính thử trong lúc chờ thông tin cũng không nên được gắn nhãn phí đã duyệt.

Hồ sơ bổ sung phải có nguồn, người nộp, thời điểm nhận, kết quả xác minh và mối liên hệ với đúng hồ sơ. Khi tài liệu được xác minh làm thay đổi dữ kiện trọng yếu, quy trình phải xác định có cần tạo phiên bản hồ sơ và quyết định mới hay không. Việc chỉ tải lên một file trùng không được tự làm mới quyết định hay kéo dài hạn chấp thuận.

## 5. Luồng từ tư vấn đến phát hành

```mermaid
flowchart TD
    A[Nhập phương án và giả định tư vấn] --> B[Tạo báo giá có phiên bản]
    B --> C[Lập và xác nhận hồ sơ yêu cầu bảo hiểm]
    C --> D[Thẩm định đúng phiên bản hồ sơ]
    D --> E{Kết quả thẩm định}
    E -->|Thiếu thông tin| F[Xác minh hồ sơ bổ sung]
    F --> D
    E -->|Hoãn hoặc từ chối| G[Thông báo và xử lý kết thúc phù hợp]
    E -->|Chấp thuận| H[Đối chiếu phí và điều kiện được duyệt]
    H --> I[Trình bày phương án và ghi nhận chấp thuận]
    I --> J{Đủ điều kiện phát hành?}
    J -->|Chưa| K[Giữ hồ sơ chờ và nêu điều kiện còn thiếu]
    K --> J
    J -->|Có| L[Phát hành từ ảnh chụp dữ liệu đã khóa]
    L --> M[Đối chiếu hợp đồng và bàn giao quản lý]
```

Đây là luồng học tập. Thứ tự nộp tiền, chấp thuận và các bước kiểm tra thực tế có thể khác; cần xác định bằng quy trình sản phẩm. Dù thứ tự khác, việc nhận tiền và việc chấp thuận rủi ro vẫn cần các bằng chứng độc lập.

Tại cổng phát hành của ca giả lập, kiểm tra đồng thời:

1. Quyết định thẩm định chưa hết hạn, chưa bị thay thế và có thẩm quyền hợp lệ.
2. Phiên bản hồ sơ khớp phiên bản đã được thẩm định.
3. Bên mua đã chấp thuận đúng tập điều kiện cần chấp thuận.
4. Các đồng ý khác theo quy tắc sản phẩm đã có đủ.
5. Tình trạng tài chính đáp ứng điều kiện phát hành của phương án đó.
6. Không còn thông tin trọng yếu mới đang chờ xử lý.
7. Lệnh phát hành chưa được thực hiện thành công cho cùng yêu cầu.

Mức phí đúng không bù được việc thiếu một điều kiện khác trong danh sách.

## 6. Ví dụ hoàn chỉnh: từ báo giá 12 triệu đến hợp đồng 14,4 triệu đồng mỗi năm

### 6.1 Dữ kiện và giới hạn của tình huống

Sản phẩm giả lập `BV-LEARN-01` gồm quyền lợi chính bảo vệ sinh mạng và một quyền lợi bổ sung hoàn trả chi phí điều trị. Đây là cấu trúc học tập, không mô tả sản phẩm đang bán.

- Bên mua: An; người được bảo hiểm: Bình; người thụ hưởng được chỉ định cho quyền lợi chính: Chi.
- Tiền tệ: VND; không có thuế, phí hành chính, chiết khấu hoặc khoản thu khác trong phép tính.
- Phí chính tiêu chuẩn: 9.600.000 đồng/năm cho số tiền bảo hiểm 1.000.000.000 đồng.
- Phí quyền lợi bổ sung: 2.400.000 đồng/năm, hạn mức năm 100.000.000 đồng, khấu trừ 2.000.000 đồng cho mỗi sự kiện độc lập theo định nghĩa giả lập.
- Báo giá ban đầu giả định Bình thuộc nhóm rủi ro tiêu chuẩn.
- Quyết định sau thẩm định áp dụng tăng phí 25% **chỉ trên phí chính tiêu chuẩn**, giữ nguyên phí quyền lợi bổ sung, thêm điều kiện loại trừ giả lập `E-01` cho quyền lợi bổ sung.
- `E-01` chỉ là mã học tập; nội dung phạm vi và lý do không được suy từ mã. Trong một hệ thống thực, văn bản đầy đủ đã được phê duyệt phải đi cùng mã.
- Trong ca này, doanh nghiệp cần bên mua chấp thuận phương án sửa đổi, hoàn tất điều kiện phát hành và đóng đủ phí kỳ đầu. Không có bảo hiểm tạm thời được giả định.

### 6.2 Các phiên bản theo dòng thời gian

| Ngày giả lập | Sự kiện | Định danh | Điều cần lưu |
|---|---|---|---|
| 01/06/2030 | Tạo báo giá tư vấn | `Q-009`, v1 | Tổng phí dự kiến 12.000.000/năm, nhóm rủi ro tiêu chuẩn |
| 02/06/2030 | Lập hồ sơ | `APP-009`, v1 | Tham chiếu `Q-009/v1`, các khai báo đã nộp |
| 04/06/2030 | Nhận tài liệu bổ sung đã xác minh | `APP-009`, v2 | Những dữ kiện thay đổi và bằng chứng xác minh |
| 05/06/2030 | Chấp thuận kèm điều kiện | `UW-009`, v1 | Dựa trên `APP-009/v2`, tổng 14.400.000/năm, điều kiện `E-01` |
| 06/06/2030 | Gửi bộ tài liệu sửa đổi | `OFFER-009`, v1 | Phí, quyền lợi, điều kiện và hạn chấp thuận cùng một bộ |
| 07/06/2030 | An chấp thuận phương án năm | `ACC-009` | Tham chiếu `OFFER-009/v1` và dấu vết xác nhận |
| 08/06/2030 | Đủ tiền kỳ đầu và điều kiện | `PAY-009` | Tiền đã phân bổ đúng yêu cầu, không chỉ tiền đang xử lý |
| 09/06/2030 | Phát hành | `POL-009`, V1 | Hiệu lực theo điều kiện giả lập từ 09/06/2030, nội dung khớp bộ đã chấp thuận |

Trong ca này, quyết định `UW-009/v1` cho phép chấp thuận đến hết ngày 20/06/2030 theo múi giờ cấu hình của hệ thống. Đây là hạn giả lập để kiểm thử, không phải thời hạn pháp luật hoặc chuẩn chung.

### 6.3 Đối chiếu phí theo từng cấu phần

| Cấu phần | Báo giá `Q-009/v1` | Quyết định `UW-009/v1` | Chênh lệch |
|---|---:|---:|---:|
| Phí chính tiêu chuẩn | 9.600.000 | 9.600.000 | 0 |
| Phần tăng phí trên quyền lợi chính | 0 | 2.400.000 | +2.400.000 |
| Phí quyền lợi bổ sung | 2.400.000 | 2.400.000 | 0 |
| **Tổng phí năm** | **12.000.000** | **14.400.000** | **+2.400.000** |

```text
Phần tăng phí = 9.600.000 × 25% = 2.400.000 đồng/năm
Phí chính sau thẩm định = 9.600.000 + 2.400.000 = 12.000.000 đồng/năm
Tổng phí năm được duyệt = 12.000.000 + 2.400.000 = 14.400.000 đồng/năm
Tỷ lệ tăng của tổng phí = 2.400.000 / 12.000.000 = 20%
```

**25% là tỷ lệ tăng áp dụng cho phí chính; 20% là tỷ lệ tăng của tổng phí.** Nếu màn hình chỉ ghi “tăng phí 25%” cạnh tổng tiền mà không nêu cơ sở tính, khách hàng và bộ phận vận hành có thể hiểu khác nhau.

Việc thêm `E-01` không làm giảm phí trong giả định của ca này. Không suy ra rằng mọi loại trừ đều không ảnh hưởng phí hoặc phải được bù bằng giảm phí. BA cần biết quy tắc cụ thể và đối chiếu cả giá lẫn phạm vi.

### 6.4 Phân tích quyết định thiết kế thứ nhất: giữ hai con số, không ghi đè

Lưu báo giá 12.000.000 như tài liệu tư vấn tại thời điểm tạo, và lưu 14.400.000 trong quyết định thẩm định. Màn hình so sánh hiển thị quan hệ giữa hai bản.

Nếu ghi đè 12.000.000 thành 14.400.000, hệ thống không còn chứng minh được người mua đã xem gì trước đó. Dữ liệu phân tích “chênh lệch do thẩm định” cũng sai vì lịch sử đã bị sửa thành như không từng có thay đổi.

Khi phát hiện lỗi tính toán trên báo giá đã phát ra, cần tạo bản điều chỉnh có lý do và quan hệ thay thế, không lặng lẽ sửa file cũ. Quy trình sửa sai phải phân biệt lỗi kỹ thuật với thay đổi dữ kiện rủi ro.

### 6.5 Phân tích quyết định thiết kế thứ hai: chấp thuận một bộ điều kiện

`ACC-009` cần tham chiếu bộ tài liệu chứa đồng thời:

- Phí 14.400.000 đồng/năm và định kỳ năm.
- Quyền lợi chính 1.000.000.000 đồng.
- Quyền lợi bổ sung có hạn mức, mức khấu trừ và văn bản `E-01` áp dụng.
- Phiên bản hồ sơ và quyết định tương ứng.
- Hạn và các điều kiện còn phải hoàn tất.

Một nút “Đồng ý” chỉ ghi `applicationId` không đủ để xác định khách hàng đã đồng ý bản nào nếu có hai bộ tài liệu được gửi. Cũng không được dùng lần chấp thuận báo giá 12.000.000 để đại diện cho bộ điều kiện mới.

### 6.6 Phân tích quyết định thiết kế thứ ba: tiền đã nhận là một sổ trạng thái khác

Giả sử An đã nộp trước 12.000.000 đồng. Tại thời điểm quyết định 14.400.000 xuất hiện:

```text
Phí kỳ đầu theo phương án năm được duyệt = 14.400.000
Tiền đã nhận và đủ điều kiện phân bổ cho APP-009 = 12.000.000
Số cần bổ sung cho phương án này = 2.400.000 đồng
```

Hệ thống không được đổi nhãn 12.000.000 thành “đã đóng đủ”, tự chọn mức bảo hiểm thấp hơn hoặc tự gỡ quyền lợi bổ sung để khớp tiền. Mỗi phương án khác là thay đổi cần xử lý theo thẩm quyền, có thể cần tính lại, thẩm định lại và chấp thuận lại.

Nếu An không chấp thuận, xử lý tiền theo quy tắc hoàn, giữ hoặc điều chuyển được phép của quy trình thực tế. Không mặc định rằng một trạng thái từ chối phương án tự động đồng nghĩa tiền đã hoàn thành công.

### 6.7 Nhánh độc lập: chuyển từ đóng năm sang đóng tháng

Nhánh này là phương án thay thế để học, **không cộng tiền của nhánh tháng vào nhánh năm**. Giả sử sản phẩm cho phép đóng tháng và áp dụng hệ số định kỳ 1,04 trên tổng phí năm đã được duyệt, làm tròn đến đồng cho mỗi kỳ.

```text
Phí một tháng = 14.400.000 × 1,04 / 12 = 1.248.000 đồng
Tổng 12 kỳ tháng = 1.248.000 × 12 = 14.976.000 đồng
Chênh lệch với đóng năm = 576.000 đồng
```

Không so sánh 1.248.000 đồng/tháng với 12.000.000 đồng/năm rồi kết luận phí sau thẩm định rẻ hơn. Phải chuẩn hóa cùng thời gian, cùng quyền lợi và cùng bộ điều kiện.

Trong sản phẩm giả lập, đổi định kỳ không đổi phân loại rủi ro nhưng phải tạo bộ chào điều kiện mới và nhận chấp thuận mới. Sản phẩm thực tế có thể có cách áp dụng hệ số, quy tắc làm tròn, kỳ đầu và điều kiện thay đổi khác; cần đặc tả riêng, không tái sử dụng công thức ví dụ như quy tắc ngành.

### 6.8 Sản phẩm bàn giao: quyết định phát hành có thể đối chiếu

Kết thúc nhánh đóng năm, bộ đặc tả không chỉ ghi “phí sau thẩm định là 14,4 triệu”. Đầu ra bàn giao cho vận hành và kiểm thử gồm bản đối chiếu cấu phần ở trên, bộ quy tắc kiểm tra dưới đây và bản ghi phát hành kỳ vọng:

| Thành phần đầu ra | Giá trị kỳ vọng của nhánh thành công | Bằng chứng cần đối chiếu |
|---|---|---|
| Nguồn tư vấn | `Q-009/v1`, 12.000.000 VND/năm | Bản báo giá và giả định đã lưu, không bị ghi đè |
| Dữ kiện được duyệt | `APP-009/v2` | Bộ hồ sơ có tài liệu bổ sung đã xác minh |
| Quyết định sử dụng | `UW-009/v1`, `APPROVED_WITH_TERMS` | Thẩm quyền, phạm vi điều kiện và trạng thái hợp lệ |
| Phương án được chấp thuận | `OFFER-009/v1`, bằng chứng `ACC-009` | An chấp thuận ngày 07/06/2030; đủ các đồng ý khác nếu quy trình yêu cầu |
| Nghĩa vụ phí kỳ đầu | 14.400.000 VND, định kỳ năm | 9.600.000 phí chính chuẩn + 2.400.000 tăng phí + 2.400.000 phí bổ sung |
| Tài chính đủ điều kiện | 14.400.000 VND phân bổ cho `APP-009` | Khoản đã nhận 12.000.000 và bổ sung 2.400.000 đã đối chiếu thành công, không cộng tiền nhánh tháng |
| Nội dung được khóa | Quyền lợi chính 1.000.000.000; quyền lợi bổ sung hạn mức 100.000.000/năm, khấu trừ 2.000.000/sự kiện và văn bản `E-01` | Bộ tài liệu đã chấp thuận, không chỉ tổng tiền |
| Kết quả | Một hợp đồng `POL-009/V1`, phát hành và hiệu lực giả lập ngày 09/06/2030 | Tham chiếu ảnh chụp dữ liệu đã khóa, dấu vết kiểm tra và kết quả chống trùng |

Bảng quyết định sau là sản phẩm quy tắc của ca này. Chỉ dòng cuối cho phép phát hành mới; các điều kiện chặn được trả cùng mã lý do để vận hành biết phải xử lý gì, không tự “sửa cho khớp”. Nếu nhiều điều kiện cùng không đạt, ghi nhận đầy đủ các lỗi có thể xác định; không coi bảng là thứ tự ưu tiên nghiệp vụ bắt buộc.

| Tình trạng tại lần kiểm tra | Kết quả | Hành động/bằng chứng còn thiếu |
|---|---|---|
| Quyết định bị thay thế, không đúng thẩm quyền hoặc không còn được phép sử dụng | `HOLD_DECISION` | Lấy quyết định hợp lệ; giữ lịch sử bản cũ |
| Dữ kiện trọng yếu hiện hành khác bản được duyệt, chưa có kết luận đánh giá tác động | `HOLD_APPLICATION` | Xác minh, đánh giá tác động và xác nhận theo thẩm quyền |
| Chưa có chấp thuận đúng bộ điều kiện hoặc chấp thuận ngoài hạn được phép | `HOLD_ACCEPTANCE` | Trình bản hợp lệ hoặc đưa vào luồng đánh giá lại; không tự sửa thời điểm |
| Mới nhận 12.000.000, khoản 2.400.000 đang xử lý hoặc chưa phân bổ đúng hồ sơ | `HOLD_FUNDS` | Đối chiếu đủ 14.400.000 hợp lệ cho đúng hồ sơ |
| Cùng yêu cầu đã phát hành `POL-009` | `RETURN_EXISTING` | Trả hợp đồng đã có; không phát hành hay thu phí lần nữa |
| Đúng phiên bản, đủ điều kiện/chấp thuận/tài chính, chưa phát hành và ảnh chụp dữ liệu không thay đổi | `ISSUE_ONCE` | Tạo một hợp đồng, lưu bản đối chiếu và dấu vết chuyển trạng thái |

Kiểm tra cuối và ghi nhận phát hành phải nhất quán: nếu quyết định bị thay thế hoặc khoản tiền bị đảo sau bước kiểm tra nhưng trước khi ghi nhận, không được dùng kết quả kiểm tra cũ để tiếp tục. BA cần đặc tả hành vi chặn/kiểm tra lại, dù chưa lựa chọn công nghệ xử lý.

**Biên về thời hạn:** `acceptBy` là hạn nhận chấp thuận, không tự đồng nghĩa hạn phát hành. Ca thành công đã chấp thuận ngày 07/06 và phát hành ngày 09/06, đều trước hạn 20/06. Với ca chấp thuận đúng hạn nhưng phát hành sau đó, cần quy tắc riêng về thời gian còn được dùng quyết định, điều kiện phải tái xác nhận và thời hạn phát hành nếu có. Không được tự bác một chấp thuận đúng hạn chỉ vì ngày phát hành muộn, cũng không được phát hành vô hạn từ chấp thuận cũ.

## 7. Dữ liệu tối thiểu để không nhầm nguồn phí

Tách các cấu trúc nghiệp vụ thay vì duy trì một “phí hiện tại” dùng cho tất cả màn hình.

| Nhóm dữ liệu | Thuộc tính nên có trong mô hình học tập | Mục đích |
|---|---|---|
| Báo giá | `quoteId`, `quoteVersion`, `inputSnapshot`, `tariffVersion`, `assumptions`, `quotedAt`, `validUntil` | Tái hiện phương án đã trình bày |
| Hồ sơ | `applicationId`, `applicationVersion`, `sourceQuoteRef`, các vai trò người tham gia | Khóa dữ kiện đầu vào của thẩm định |
| Quyết định | `decisionId`, `decisionVersion`, `applicationVersion`, `outcome`, `approvedPremium`, `terms`, `acceptBy`, `authorityRef` | Biết ai duyệt điều gì và còn dùng được không |
| Bộ chào điều kiện | `offerId`, `offerVersion`, danh mục tài liệu, nội dung phí và điều kiện | Đơn vị tham chiếu của chấp thuận |
| Chấp thuận | `acceptedOfferRef`, `actorRole`, `acceptedAt`, `evidenceRef` | Chứng minh chấp thuận đúng chủ thể, đúng bản |
| Thanh toán | Giao dịch, số tiền, trạng thái, phân bổ, hoàn/đảo giao dịch | Phân biệt tiền nhận được với phí phải thu |
| Phát hành | `policyId`, `issuedSnapshotRef`, `contractVersion`, `effectiveFrom` | Không sinh hợp đồng từ dữ liệu đang trôi |

Ví dụ trao đổi nội bộ dưới đây chỉ mô tả dữ liệu nghiệp vụ, không phải chuẩn API hoặc chỉ dẫn triển khai bắt buộc:

```json
{
  "applicationRef": "APP-009/v2",
  "decisionRef": "UW-009/v1",
  "outcome": "APPROVED_WITH_TERMS",
  "currency": "VND",
  "paymentMode": "ANNUAL",
  "premiumPerPeriod": 14400000,
  "premiumPeriod": "YEAR",
  "mainStandardPremium": 9600000,
  "mainExtraPremium": 2400000,
  "riderPremium": 2400000,
  "termsRef": "TERMS-009/v1",
  "offerRef": "OFFER-009/v1",
  "acceptByLocalDate": "2030-06-20",
  "acceptanceRequired": true,
  "coverageInForce": false
}
```

`coverageInForce: false` là trạng thái tại lúc lập bộ chào trong ví dụ, không phải suy luận rằng mọi trường hợp chấp thuận thẩm định đều chưa có bảo hiểm. Không đưa dữ liệu sức khỏe chi tiết vào mọi sự kiện, màn hình tư vấn hoặc log chỉ vì nó đã có trong hồ sơ. Màn hình cần mức phí và điều kiện được phép công bố; quyền truy cập lý do thẩm định chi tiết được kiểm soát riêng.

### 7.1 Bốn dấu thời gian không được trộn

1. `quotedAt`: lúc tạo báo giá.
2. `decidedAt`: lúc ghi nhận quyết định thẩm định.
3. `acceptedAt`: lúc bên có thẩm quyền chấp thuận bộ điều kiện.
4. `effectiveFrom`: lúc hợp đồng hoặc sửa đổi bắt đầu có hiệu lực theo điều kiện áp dụng.

Thời điểm cập nhật cơ sở dữ liệu không được thay thế các mốc nghiệp vụ trên. Nếu một quyết định được nhập muộn, cần giữ thời điểm nghiệp vụ và thời điểm ghi nhận để kiểm tra, không tự hồi tố hiệu lực hợp đồng.

## 8. Quy tắc nghiệp vụ và tiêu chí kiểm thử

Các quy tắc sau áp dụng cho mô hình giả lập, cần được chủ sở hữu sản phẩm xác nhận trước khi đưa vào hệ thống thật.

| Mã | Quy tắc | Hành vi mong đợi |
|---|---|---|
| BR-01 | Báo giá chưa thẩm định phải có nhãn dự kiến và giả định chính | Không hiển thị như phí hợp đồng đã chốt |
| BR-02 | Quyết định phải gắn đúng phiên bản hồ sơ | Bản duyệt `APP-009/v2` không tự áp dụng cho v3 |
| BR-03 | Thay đổi phí hoặc điều kiện cần được so sánh | Tổng tiền bằng nhau vẫn phải phát hiện khác loại trừ/quyền lợi |
| BR-04 | Chấp thuận tham chiếu đúng bộ chào điều kiện | Chấp thuận `OFFER/v1` không hợp thức hóa `OFFER/v2` |
| BR-05 | Không phát hành bằng quyết định hết hạn/bị thay thế | Trả điều kiện chặn và luồng xử lý tiếp theo |
| BR-06 | Tiền đủ tính trên khoản đã đủ điều kiện phân bổ cho đúng hồ sơ | Tiền đang chờ hoặc đã hoàn không được tính hai lần |
| BR-07 | Mọi thay đổi định kỳ phải kiểm tra lại lịch phí | Không chia phí năm đơn giản nếu sản phẩm có hệ số khác |
| BR-08 | Lệnh phát hành trùng không tạo hợp đồng thứ hai | Trả kết quả đã có hoặc trạng thái đang xử lý |
| BR-09 | Hồ sơ bổ sung được xác minh và đánh giá tác động | Không duyệt lại chỉ vì tải trùng cùng một file |
| BR-10 | Hợp đồng phát hành khớp bản đã khóa | Sai khác phải vào luồng đối chiếu, không âm thầm ghi đè |

### 8.1 Một số tiêu chí Given–When–Then

**AC-01: Báo giá chưa được thẩm định**

- Given `Q-009/v1` có tổng phí 12.000.000 và chưa có quyết định thẩm định.
- When tư vấn viên mở màn hình hoặc xuất tài liệu.
- Then số tiền được ghi là phí dự kiến, có định kỳ và giả định; không gắn nhãn “được thẩm định chấp thuận” hoặc “đang được bảo hiểm”.

**AC-02: Tổng phí tăng và điều kiện thay đổi**

- Given `UW-009/v1` có tổng phí 14.400.000 và thêm `E-01` so với báo giá.
- When tạo bộ chào điều kiện cho An.
- Then bộ tài liệu hiển thị cả chênh lệch 2.400.000 và nội dung điều kiện thay đổi, không chỉ yêu cầu đóng thêm tiền.

**AC-03: Có tiền nhưng chưa có chấp thuận đúng bản**

- Given đã có 14.400.000 đủ điều kiện phân bổ, nhưng An mới chấp thuận báo giá ban đầu.
- When yêu cầu phát hành được gửi.
- Then hệ thống chặn vì thiếu chấp thuận `OFFER-009/v1`, không dùng trạng thái đã nhận tiền để bỏ qua điều kiện.

**AC-04: Nhận kết quả thẩm định cũ sau bản mới**

- Given `UW-009/v2` đã thay thế v1 và đang là quyết định được phép sử dụng.
- When thông điệp kết quả v1 được gửi lại do cơ chế thử lại.
- Then hệ thống lưu dấu vết xử lý nhưng không đưa v1 thành quyết định hiện hành, không ghi đè mức phí của v2.

**AC-05: Quyết định hết hạn**

- Given hạn chấp thuận là hết ngày 20/06/2030 trong cấu hình ca học tập và chưa ghi nhận chấp thuận hợp lệ.
- When An chấp thuận ngày 21/06/2030.
- Then không tự mở lại hạn; chuyển xử lý theo quy tắc đánh giá lại hoặc quyết định mới. Phép kiểm tra phải dùng cùng múi giờ đã công bố.

**AC-06: Yêu cầu phát hành được gửi hai lần**

- Given một yêu cầu đã phát hành thành công `POL-009` từ ảnh chụp dữ liệu đã khóa.
- When cùng yêu cầu được gửi lại với cùng định danh chống trùng.
- Then không tạo thêm hợp đồng và không thu lại phí kỳ đầu; trả kết quả có thể đối chiếu với `POL-009`.

**AC-07: Phí bằng nhau nhưng bộ điều kiện khác nhau**

- Given `OFFER/v2` thay thế v1, giữ nguyên tổng phí nhưng thay đổi văn bản loại trừ; chỉ có chấp thuận v1.
- When kiểm tra điều kiện phát hành v2.
- Then trả `HOLD_ACCEPTANCE`, hiển thị phần điều kiện thay đổi và yêu cầu chấp thuận đúng bản; phép so sánh tổng tiền bằng nhau không làm bỏ qua kiểm tra này.

**AC-08: Khoản bổ sung vẫn đang xử lý**

- Given đã phân bổ thành công 12.000.000, giao dịch bổ sung 2.400.000 còn `PENDING`, nghĩa vụ kỳ đầu là 14.400.000 VND.
- When kiểm tra tài chính trước phát hành.
- Then chỉ tính 12.000.000 đủ điều kiện, trả `HOLD_FUNDS` và thiếu 2.400.000; không cộng khoản chờ như khoản đã phân bổ.

**AC-09: Tài liệu trùng và thông tin mới là hai nhánh khác nhau**

- Given hồ sơ v2 đã được duyệt; tài liệu gửi lại được xác minh là bản trùng, không thêm dữ kiện.
- When ghi nhận bổ sung.
- Then lưu quan hệ trùng, không tự gia hạn hay tạo quyết định mới. Nếu xác minh có dữ kiện trọng yếu mới thì chuyển đánh giá tác động, chưa cho dùng quyết định v2 để phát hành trên dữ kiện đã đổi.

**AC-10: Hoàn tất nhánh thành công**

- Given bộ dữ kiện của nhánh đóng năm trong sản phẩm bàn giao đã được kiểm chứng, đủ chấp thuận, 14.400.000 đã phân bổ, quyết định hợp lệ và chưa có hợp đồng cho yêu cầu này.
- When kiểm tra cuối xác nhận ảnh chụp dữ liệu không thay đổi và thực hiện phát hành ngày 09/06/2030.
- Then ghi một `POL-009/V1` với phí 14.400.000 VND/năm cùng đúng quyền lợi, khấu trừ, hạn mức và văn bản `E-01`; lưu tham chiếu chuỗi bằng chứng và đối chiếu kết quả trước bàn giao quản lý.

## 9. Điểm nối với hợp đồng và giải quyết quyền lợi

Phí đã được thẩm định chấp thuận không tự chứng minh mọi yêu cầu quyền lợi đều được chi trả. Cần kiểm tra đúng hợp đồng, người được bảo hiểm, sự kiện, hiệu lực, điều kiện, loại trừ, khấu trừ và hạn mức áp dụng.

### 9.1 Chọn phiên bản theo ngày sự kiện

Tiếp tục `POL-009`, giả sử có sửa đổi đã được chấp thuận và phát hành riêng:

| Phiên bản | Hiệu lực giả lập | Hạn mức năm của quyền lợi bổ sung | Khấu trừ mỗi sự kiện |
|---|---|---:|---:|
| V1 | Từ 09/06/2030 đến trước 01/08/2030 | 100.000.000 | 2.000.000 |
| V2 | Từ 01/08/2030 | 120.000.000 | 3.000.000 |

Một sự kiện ngày 15/07/2030 được nộp hồ sơ ngày 10/08/2030 phải được tra theo V1 trong giả định này, không theo V2 chỉ vì V2 là bản mới nhất tại ngày tiếp nhận. Bảng trên không tự định nghĩa cách chuyển hạn mức khi sửa đổi giữa năm; vấn đề đó phải có quy tắc riêng. Các phép tính tiếp theo dùng nhánh V1 độc lập, chưa có sửa đổi giữa kỳ.

### 9.2 Hồ sơ trùng và nhiều yêu cầu cùng dùng một hạn mức

Giả sử trên nhánh V1 độc lập:

- Các khoản đủ điều kiện trước khấu trừ của sự kiện A là 60.000.000 đồng.
- Các khoản đủ điều kiện trước khấu trừ của sự kiện B là 55.000.000 đồng.
- A và B là hai sự kiện độc lập đã được xác minh, cùng sử dụng một hạn mức năm 100.000.000 đồng của cùng người được bảo hiểm và quyền lợi.
- Chưa có khoản chi hoặc khoản giữ chỗ nào khác; cơ chế cấp hạn mức trong ví dụ giả định A được chốt trước B.

```text
A sau khấu trừ = 60.000.000 - 2.000.000 = 58.000.000
Hạn mức còn lại sau khi cấp cho A = 100.000.000 - 58.000.000 = 42.000.000
B sau khấu trừ = 55.000.000 - 2.000.000 = 53.000.000
B được cấp trong hạn mức còn lại = min(53.000.000, 42.000.000) = 42.000.000
Tổng đã cấp cho A và B = 100.000.000 đồng
```

Thứ tự A trước B chỉ là giả định bài tập, không phải nguyên tắc ưu tiên chung. Khi hai hồ sơ đồng thời xét cùng hạn mức, hệ thống cần kiểm tra và giữ/cấp hạn mức một cách nhất quán; không để cả hai cùng thấy còn đủ 100.000.000 rồi chấp thuận tổng 111.000.000.

Một bộ hồ sơ A được gửi lại nguyên trạng là yêu cầu trùng, không phải sự kiện mới. Tài liệu bổ sung có chi phí mới phải được xác minh, gắn đúng sự kiện và đánh giá phần tăng thêm; không tạo lại khấu trừ hoặc trả lại khoản đã giải quyết. Khoản đang giữ chỗ khi chuyển thành khoản đã chi phải giải phóng hoặc chuyển trạng thái tương ứng, không bị trừ hạn mức cả ở “giữ chỗ” lẫn “đã chi”.

Những kiểm soát này cho thấy vì sao hợp đồng phát hành cần giữ nguyên quyền lợi, hạn mức và điều kiện đã chấp thuận. Một con số phí đúng mà đi kèm phiên bản quyền lợi sai vẫn có thể dẫn đến quyết định chi trả sai.

## 10. Hiển thị và trao đổi với người dùng nghiệp vụ

### 10.1 Thông tin nên xuất hiện cùng số tiền

**Ở bước tư vấn:**

> Phí dự kiến: 12.000.000 đồng/năm, theo báo giá Q-009 phiên bản 1 và các giả định đã liệt kê. Hồ sơ chưa có kết quả thẩm định; mức phí và điều kiện có thể thay đổi sau khi đánh giá hồ sơ.

**Ở bước trình điều kiện sau thẩm định:**

> Phương án được thẩm định chấp thuận: 14.400.000 đồng/năm, theo UW-009 phiên bản 1. So với báo giá, phí tăng 2.400.000 đồng/năm và quyền lợi bổ sung có điều kiện E-01 theo văn bản đính kèm. Cần chấp thuận đúng bộ tài liệu và hoàn tất các điều kiện phát hành được nêu.

**Ở bước chờ đủ điều kiện:**

> Đã nhận và phân bổ: 12.000.000 đồng. Còn thiếu 2.400.000 đồng theo phương án đóng năm đã chọn. Hồ sơ chưa đủ điều kiện phát hành.

Các mẫu này chỉ minh họa cách ghi rõ trạng thái. Kênh giao tiếp, văn bản được duyệt và thông tin được phép tiết lộ phải theo quy trình của doanh nghiệp.

### 10.2 Bảng minh họa cần phản ánh bản sửa đổi

Nếu sản phẩm có minh họa và nội dung được duyệt khác phương án trước đó, cần xác định có phải sinh lại, ký lại hoặc bàn giao bản sửa đổi theo quy tắc áp dụng. Không giữ bảng cũ chỉ vì chênh lệch phí được giải thích qua điện thoại.

NAIC trình bày việc tách yếu tố bảo đảm và không bảo đảm trong minh họa, đồng thời mô tả minh họa sửa đổi khi phương án thay đổi trước phát hành. Đây là nguồn tham khảo về kiểm soát tài liệu trong bối cảnh Hoa Kỳ; không tự áp dụng các yêu cầu đó như quy định Việt Nam. [NAIC: Life Insurance Illustrations](https://content.naic.org/insurance-topics/life-insurance-illustrations).

Một khoản phí đã được chấp thuận cho kỳ hoặc lịch xác định không làm mọi khoản đóng hoặc giá trị minh họa tương lai trở thành bảo đảm. Phải đọc đúng loại sản phẩm, lịch phí, quyền thay đổi và phần bảo đảm trong tài liệu hợp đồng.

## 11. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa trong phân tích nghiệp vụ |
|---|---|---|
| Dùng một trường `premium` cho mọi giai đoạn | Không biết số tiền là dự kiến, được duyệt hay đã phát hành | Tách nguồn, định kỳ, phiên bản và trạng thái; quy định nơi được sử dụng |
| Thấy tổng phí bằng nhau thì bỏ qua đối chiếu | Không phát hiện loại trừ hoặc quyền lợi đã đổi | So sánh cả cấu phần phí, phạm vi, hạn mức, khấu trừ và điều kiện |
| Áp tỷ lệ tăng phí chính lên tổng phí | Tính sai 15.000.000 thay vì 14.400.000 trong ca này | Ghi cơ sở tính của từng hệ số và kiểm thử công thức cấu phần |
| Dùng bằng chứng nộp tiền làm chấp thuận phương án | Phát hành khi bên mua chưa đồng ý điều kiện mới | Tách giao dịch tài chính khỏi chấp thuận có tham chiếu bộ tài liệu |
| Dùng quyết định đã bị thay thế vì nó đến hệ thống muộn | Quay lại mức phí hoặc điều kiện cũ | Kiểm tra phiên bản và quan hệ thay thế, không chọn bản theo thứ tự nhận |
| Tự chia phí năm cho 12 | Sai phí tháng nếu có hệ số định kỳ | Lấy quy tắc định kỳ đã được phê duyệt và kiểm tra tổng các kỳ |
| Coi tải tài liệu bổ sung là thông tin đã xác minh | Thẩm định trên tài liệu trùng, sai hoặc chưa kiểm chứng | Tách nhận tài liệu, xác minh và đánh giá tác động đến hồ sơ |
| Lấy báo giá hoặc hợp đồng mới nhất để xét sự kiện cũ | Áp sai phạm vi, khấu trừ hoặc hạn mức | Truy phiên bản có hiệu lực tại ngày xảy ra sự kiện và điều kiện sửa đổi |
| Cấp hạn mức riêng cho từng hồ sơ mà bỏ qua dùng chung | Chấp thuận tổng vượt hạn mức hoặc giữ chỗ hai lần | Xác định khóa hạn mức, trạng thái cấp/chi và xử lý đồng thời nhất quán |

## 12. Bài thực hành

Các bài dùng dữ kiện giả lập và là các nhánh độc lập, không cộng tiền, hạn mức hoặc khoản đã nộp giữa các bài. Thực hiện theo thứ tự từ tính toán cơ bản đến kiểm soát phiên bản, xử lý đồng thời và tổng hợp bằng chứng.

### Bài 1. Tính đúng cơ sở tăng phí

Một báo giá có phí chính 8.000.000 đồng/năm và phí bổ sung 2.000.000 đồng/năm. Quyết định tăng 30% chỉ trên phí chính, không thay đổi phí bổ sung. Tính tổng phí được duyệt, mức chênh và tỷ lệ tăng của tổng phí. Nêu một nhãn hiển thị tránh hiểu lầm.

### Bài 2. Kiểm tra định kỳ đóng phí

Một phương án được duyệt có phí 14.400.000 VND/năm. Sản phẩm giả lập cho phép đóng tháng theo công thức: phí tháng = phí năm × 1,04 / 12, làm tròn đến đồng; không có khoản thu khác. Màn hình đang hiển thị 1.200.000 VND/tháng do chia thẳng phí năm cho 12. Đầu ra cần có: phí tháng đúng, khoản thiếu mỗi tháng và sau 12 kỳ, cùng hành động cần thực hiện trước phát hành. Vì sao chỉ đổi nhãn thành “ước tính” chưa giải quyết được lỗi?

### Bài 3. Đủ tiền nhưng sai bản chấp thuận

Bên mua đã nộp đủ 14.400.000 đồng và có chấp thuận `OFFER-009/v1`. Sau đó xuất hiện `OFFER-009/v2`, giữ nguyên tổng phí nhưng thêm một điều kiện loại trừ, và v1 đã bị thay thế. Có được phát hành v2 không? Cần dữ liệu hoặc hành động nào trước khi xét tiếp?

### Bài 4. Hồ sơ bổ sung và phiên bản quyết định

`UW-020/v1` duyệt `APP-020/v2`. Một tài liệu mới làm hồ sơ chuyển thành `APP-020/v3`, hiện chưa có kết luận đánh giá tác động. Hệ thống phát hành chỉ kiểm tra có bất kỳ quyết định chấp thuận nào. Chỉ ra lỗi và viết một tiêu chí Given–When–Then để ngăn lỗi.

### Bài 5. Hai yêu cầu cùng hạn mức

Hai sự kiện độc lập A và B cùng người được bảo hiểm, cùng quyền lợi và cùng kỳ hạn mức năm 100.000.000 VND. Chi phí hợp lệ trước khấu trừ của A là 60.000.000 và B là 55.000.000; khấu trừ 2.000.000/sự kiện. Chưa có khoản chi hay giữ chỗ khác. Cả hai tiến trình cùng đọc hạn mức còn 100.000.000, rồi A chấp thuận 58.000.000 và B chấp thuận 53.000.000. Tính mức vượt; nêu kết quả phân bổ nếu quy tắc giả lập chọn A trước B. Viết hai yêu cầu kiểm soát: một cho xử lý đồng thời, một cho chuyển giữ chỗ thành đã chi, không cần chọn công nghệ.

### Bài 6. Chọn tài liệu để giải quyết quyền lợi

Một sự kiện xảy ra ngày 15/07/2030, hồ sơ nhận ngày 10/08/2030. Hợp đồng V1 có hiệu lực từ 09/06 đến trước 01/08/2030, hạn mức năm 100.000.000 VND và khấu trừ 2.000.000/sự kiện. Sửa đổi V2 có hiệu lực từ 01/08/2030, hạn mức 120.000.000 và khấu trừ 3.000.000. Bảng minh họa ban đầu không phải hợp đồng; ca này yêu cầu chọn phiên bản theo ngày sự kiện, không có quy tắc hồi tố. Chưa cung cấp chi phí, phạm vi sự kiện, khoản đã chi hay giữ chỗ. Đầu ra: một bản ghi đối chiếu gồm ngày chọn phiên bản, nguồn tài liệu, hạn mức, khấu trừ và danh sách dữ kiện còn thiếu trước khi tính chi trả. Có thể cam kết số tiền thực trả chưa?

## 13. Đáp án gợi ý bài tập

<details>
<summary>Bài 1: phí cấu phần và tỷ lệ tổng</summary>

Phần tăng phí chính là 8.000.000 × 30% = 2.400.000 đồng. Tổng phí được duyệt là 8.000.000 + 2.400.000 + 2.000.000 = 12.400.000 đồng/năm. Tổng báo giá là 10.000.000 đồng/năm; chênh lệch 2.400.000 đồng tương đương 24% tổng phí ban đầu.

Nhãn có thể ghi: “Tăng 30% trên phí chính tiêu chuẩn; tổng phí năm tăng 24% so với báo giá”. Không ghi 30% như tỷ lệ áp dụng lên toàn bộ tổng tiền.

</details>

<details>
<summary>Bài 2: hệ số định kỳ và điều kiện phát hành</summary>

Phí tháng đúng trong giả định là 1.248.000 đồng; màn hình đang thiếu 48.000 đồng/tháng. Sau 12 kỳ, chênh lệch là 576.000 đồng. Gắn nhãn ước tính không sửa được công thức, lịch phải thu hoặc sự chấp thuận sai số tiền. Cần sửa nguồn tính và tài liệu liên quan, kiểm tra lại phương án được chấp thuận và điều kiện tài chính trước phát hành.

</details>

<details>
<summary>Bài 3: tiền đủ không thay thế chấp thuận đúng phiên bản</summary>

Chưa được phát hành v2 trong mô hình này. Phải kiểm tra v2 là bản còn hợp lệ, trình bày rõ điều kiện mới và thu thập chấp thuận cần thiết cho đúng `OFFER-009/v2`, cùng các điều kiện phát hành khác. Khoản tiền đủ vẫn cần giữ trạng thái và phân bổ đúng; không được dùng nó để suy ra sự đồng ý với loại trừ mới.

</details>

<details>
<summary>Bài 4: không áp quyết định của phiên bản hồ sơ cũ một cách ngầm định</summary>

Lỗi là chỉ kiểm tra sự tồn tại của một quyết định mà bỏ qua phiên bản dữ kiện được duyệt. Cần hoàn tất xác minh tài liệu và đánh giá tác động theo quy trình; có thể cần quyết định mới hoặc xác nhận hợp lệ theo thẩm quyền, không mặc định mọi file mới đều buộc thẩm định lại toàn bộ.

Given hồ sơ hiện hành `APP-020/v3` và quyết định chỉ tham chiếu v2, When yêu cầu phát hành được kiểm tra, Then chặn với lý do phiên bản chưa được xác nhận phù hợp và chuyển xử lý đánh giá tác động; không tự đổi tham chiếu của quyết định cũ sang v3.

</details>

<details>
<summary>Bài 5: hạn mức dùng chung cần được cấp nhất quán</summary>

Tổng chấp thuận sai là 111.000.000 đồng, vượt 11.000.000 so với hạn mức năm 100.000.000. Cần một cơ chế kiểm tra và giữ/cấp hạn mức nhất quán cho cùng hợp đồng, người được bảo hiểm, quyền lợi và kỳ hạn mức theo cấu hình sản phẩm. Quy tắc ưu tiên hồ sơ phải được xác định; nếu áp giả định A trước B thì B tối đa 42.000.000. Việc chuyển khoản giữ chỗ thành đã chi không được trừ hai lần.

</details>

<details>
<summary>Bài 6: đúng phiên bản nhưng chưa đủ để cam kết chi trả</summary>

Theo giả định, dùng V1 vì ngày sự kiện 15/07/2030 nằm trước ngày hiệu lực V2. Tra hạn mức năm 100.000.000 và khấu trừ mỗi sự kiện 2.000.000 của V1, cùng toàn bộ điều kiện liên quan. Không dùng bảng minh họa ban đầu thay hợp đồng.

Chưa đủ dữ kiện để xác định số tiền thực trả: cần xác minh sự kiện và chi phí, phạm vi/loại trừ, tình trạng hiệu lực, các khoản đã chi/giữ chỗ, yêu cầu trùng và quy tắc hạn mức cụ thể. Ngày tiếp nhận muộn hơn không tự chuyển sự kiện sang V2.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một báo giá ghi rõ số tiền và có chữ ký tư vấn viên có tự trở thành quyết định thẩm định không?
2. Quyết định chấp thuận giữ nguyên phí nhưng giảm một quyền lợi có cần được đối chiếu không? Vì sao?
3. Cần phân biệt những chủ thể chấp thuận nào giữa thẩm định, khách hàng và phát hành?
4. Vì sao không chọn quyết định hiện hành chỉ bằng thời điểm hệ thống nhận thông điệp?
5. Một giao dịch thanh toán thành công có chứng minh hợp đồng đang có hiệu lực không?
6. Phí đã được duyệt có làm mọi giá trị trong minh họa trở thành bảo đảm không?
7. Hồ sơ bổ sung của một sự kiện đã giải quyết có được mặc định là một sự kiện mới và khấu trừ lần nữa không?

## 15. Gợi ý tự đối chiếu

<details>
<summary>Câu 1: chữ ký và thẩm quyền có ý nghĩa riêng</summary>

Không tự động. Cần xác định mục đích tài liệu, thẩm quyền người ký, dữ kiện đã đánh giá và quy trình sản phẩm. Trong mô hình bài, báo giá tư vấn không thay quyết định thẩm định. Nếu một sản phẩm có báo giá ràng buộc hoặc chấp thuận tự động theo thẩm quyền, phải mô tả riêng thay vì suy từ hình thức chữ ký.

</details>

<details>
<summary>Câu 2: phạm vi quan trọng cùng với giá</summary>

Có. Một mức phí bằng nhau có thể đi cùng số tiền bảo hiểm, hạn mức, khấu trừ, loại trừ hoặc thời hạn khác. Phải đối chiếu và xử lý chấp thuận theo quy tắc thay đổi của sản phẩm, không chỉ kiểm tra tổng tiền.

</details>

<details>
<summary>Câu 3: phân biệt hành vi chấp thuận</summary>

Doanh nghiệp chấp thuận rủi ro trong thẩm định; bên mua và các bên cần thiết chấp thuận phương án, điều kiện đúng phiên bản; bộ phận hoặc hệ thống phát hành xác nhận các điều kiện để phát hành. Vai trò bên mua, người được bảo hiểm và người thụ hưởng không được nhập làm một.

</details>

<details>
<summary>Câu 4: thứ tự nhận có thể khác thứ tự nghiệp vụ</summary>

Thông điệp có thể bị gửi lại, đến muộn hoặc đến không đúng thứ tự. Cần dùng định danh quyết định, phiên bản hồ sơ, quan hệ thay thế và trạng thái hợp lệ, giữ dấu vết lịch sử. Một bản cũ nhận sau không được tự ghi đè bản mới.

</details>

<details>
<summary>Câu 5: giao dịch và hiệu lực là hai kiểm tra khác nhau</summary>

Không. Cần kiểm tra quyết định, chấp thuận, điều kiện phát hành và thời điểm hiệu lực theo hợp đồng hoặc bảo hiểm tạm thời nếu có. Giao dịch còn phải được đối chiếu đúng hồ sơ, đúng trạng thái và phân bổ hợp lệ; không lấy “đã trả tiền” làm trạng thái bảo hiểm chung.

</details>

<details>
<summary>Câu 6: không chuyển giả định thành cam kết</summary>

Không. Cần phân biệt mức phí/lịch phí được chấp thuận với các yếu tố không bảo đảm trong minh họa và điều khoản cho phép thay đổi. Nguồn hướng dẫn người mua của NAIC do Utah Insurance Department công bố cũng nhấn mạnh việc nhận biết phần không bảo đảm trong minh họa. [Life Insurance Buyer's Guide](https://insurance.utah.gov/consumers/life-annuity/life-buyers-guide/).

</details>

<details>
<summary>Câu 7: nhận bổ sung không đồng nghĩa sự kiện mới</summary>

Không. Cần xác minh tài liệu và chi phí mới, kiểm tra hồ sơ trùng, quan hệ với sự kiện cũ và phần đã giải quyết. Áp dụng khấu trừ theo định nghĩa sự kiện và quy tắc hợp đồng, quản lý hạn mức dùng chung và chỉ đánh giá phần tăng thêm hợp lệ.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Đã đặt tên riêng cho phí báo giá, phí được duyệt và phí hợp đồng phát hành.
- [ ] Mỗi số tiền có đơn vị tiền tệ, định kỳ và nguồn phiên bản rõ ràng.
- [ ] Đã nêu giả định rủi ro trên báo giá và điều kiện buộc tính lại.
- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng và người nộp tiền.
- [ ] Quyết định thẩm định tham chiếu đúng phiên bản hồ sơ và thẩm quyền.
- [ ] Đối chiếu được cả phí lẫn quyền lợi, loại trừ, khấu trừ và hạn mức.
- [ ] Tỷ lệ tăng phí nêu rõ cơ sở tính, phạm vi quyền lợi và cách làm tròn.
- [ ] Đổi định kỳ tạo lịch phí phù hợp, không chỉ đổi nhãn đơn vị thời gian.
- [ ] Chấp thuận có bằng chứng, chủ thể và tham chiếu đúng bộ điều kiện.
- [ ] Hạn báo giá, hạn chấp thuận và ngày hiệu lực là các mốc riêng.
- [ ] Nhận tiền, phân bổ, hoàn, đảo giao dịch và thiếu phí có trạng thái tách bạch.
- [ ] Quyết định cũ, thông điệp muộn và yêu cầu phát hành trùng có cách xử lý.
- [ ] Hồ sơ bổ sung có xác minh và đánh giá tác động, không tự gia hạn quyết định.
- [ ] Hợp đồng phát hành được đối chiếu với bộ dữ liệu và tài liệu đã khóa.
- [ ] Đã có quy tắc tra phiên bản hợp đồng theo ngày sự kiện, không theo ngày nhận hồ sơ.
- [ ] Nhiều hồ sơ cùng hạn mức, khoản giữ chỗ và yêu cầu trùng không gây chi trả hoặc trừ hạn mức hai lần.

## Kết luận

Trong phân tích nghiệp vụ bảo hiểm, phí báo giá trả lời câu hỏi về phương án tư vấn theo giả định, còn phí được thẩm định chấp thuận thuộc một quyết định cho hồ sơ cụ thể. Muốn phát hành đúng, cần kiểm soát đồng thời phiên bản dữ kiện, điều kiện bảo hiểm, chấp thuận, tài chính và hiệu lực; không dùng một số tiền hoặc một nhãn “đã duyệt” thay thế cả chuỗi bằng chứng đó.

## 17. Tài liệu tham khảo chính thức

Các nguồn dưới đây dùng để đối chiếu khái niệm thẩm định, minh họa và thông tin người mua. Chúng thuộc bối cảnh Hoa Kỳ, không thay thế pháp luật áp dụng, quy tắc sản phẩm hoặc tài liệu đã được phê duyệt tại doanh nghiệp. Các mã, công thức, tỷ lệ và cổng phát hành trong bài là thiết kế giả lập, không lấy từ biểu phí của những nguồn này.

1. [NAIC — Accelerated Underwriting](https://content.naic.org/insurance-topics/accelerated-underwriting): khái niệm thẩm định, dữ liệu hồ sơ và việc đánh giá rủi ro để xác định mức phí.
2. [NAIC — Life Insurance Illustrations](https://content.naic.org/insurance-topics/life-insurance-illustrations): phân biệt yếu tố bảo đảm/không bảo đảm và bối cảnh quản lý minh họa sửa đổi.
3. [Utah Insurance Department — Life Insurance Buyer's Guide, do NAIC biên soạn](https://insurance.utah.gov/consumers/life-annuity/life-buyers-guide/): vai trò của hợp đồng, minh họa và việc so sánh không chỉ dựa trên một con số phí.
