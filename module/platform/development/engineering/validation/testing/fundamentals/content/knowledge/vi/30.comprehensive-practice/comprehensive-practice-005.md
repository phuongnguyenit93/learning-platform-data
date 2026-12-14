# Xác định kết quả đúng bằng căn cứ độc lập với cách cài đặt

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích test oracle là gì và vì sao một test cần căn cứ độc lập để xác định expected result.
2. Chọn nguồn oracle phù hợp từ đặc tả, ví dụ đã được phê duyệt, mô hình toán học, bất biến, reference implementation hoặc quan hệ biến đổi.
3. Phân biệt expected result có căn cứ với kết quả được sao chép từ chính implementation đang kiểm tra.
4. Thiết kế metamorphic testing và differential testing khi không có expected output đơn giản cho mọi đầu vào.
5. Nhận diện oracle bias, common-mode failure, golden data lỗi thời và assertion quá rộng.
6. Kết hợp nhiều oracle để kiểm tra cả giá trị đầu ra, quan hệ dữ liệu và hành vi quan sát được.
7. Tính expected result cho một giao dịch mẫu, giải thích từng bước và chuyển phép tính thành assertion có thể tái lập.

## 1. Vì sao xác định expected result là một vấn đề riêng?

Một test thường có ba thành phần:

- **Input và điều kiện ban đầu:** dữ liệu, trạng thái và cấu hình được chuẩn bị.
- **Action:** hành động hoặc chức năng cần kiểm tra.
- **Actual result:** điều hệ thống thực sự trả về hoặc thay đổi.

Để kết luận PASS hay FAIL, người kiểm thử còn cần biết **expected result** — kết quả đúng theo yêu cầu hoặc quy tắc có thẩm quyền. Nguồn giúp xác định kết quả đúng được gọi là **test oracle**.

Ví dụ, một hàm tính tổng đơn hàng trả về 493.000 đồng. Con số này chỉ có ý nghĩa khi ta có căn cứ độc lập để biết rằng với các mặt hàng, giảm giá và phí giao hàng đã cho, tổng đúng phải là 493.000 đồng. Nếu người viết test chỉ chạy hàm rồi sao chép kết quả 493.000 vào assertion mà không kiểm tra quy tắc, test có thể đang xác nhận lại chính lỗi của implementation.

Một test có thể chạy ổn định, có nhiều assertion và coverage cao nhưng vẫn không đáng tin nếu expected result sai. Đây là lý do test design phải xem oracle là một phần thiết kế, không phải giá trị điền vào sau cùng.

## 2. Test oracle là gì?

**Test oracle** là nguồn hoặc phương pháp dùng để xác định liệu kết quả quan sát được có đúng hay không. Oracle có thể cung cấp một giá trị cụ thể, một tập giá trị hợp lệ, một điều kiện, một bất biến hoặc một quan hệ giữa nhiều lần chạy.

Ví dụ về oracle:

- Đặc tả nghiệp vụ quy định tài khoản bị khóa không thể đăng nhập.
- Bảng giá đã được phê duyệt xác định phí theo khu vực và loại dịch vụ.
- Công thức toán học xác định tổng tiền phải trả.
- Bất biến yêu cầu số dư sau chuyển tiền phải bảo toàn tổng số tiền giữa hai tài khoản.
- Reference implementation độc lập tính kết quả theo một mô hình đã xác minh.
- Metamorphic relation yêu cầu sắp xếp lại thứ tự mặt hàng không làm thay đổi tổng tiền.
- Một hệ thống tham chiếu độc lập cung cấp kết quả để đối chiếu trong điều kiện tương đương.

Oracle không nhất thiết phải trả lời bằng một số duy nhất. Với tìm kiếm, có thể oracle là điều kiện mọi kết quả đều phù hợp bộ lọc. Với thuật toán tối ưu, oracle có thể là giới hạn chất lượng hoặc tính chất mà mọi nghiệm hợp lệ phải thỏa mãn.

### 2.1. Đặc điểm của oracle đáng tin cậy

Một oracle tốt nên có:

1. **Nguồn gốc rõ ràng:** biết quy tắc đến từ requirement, hợp đồng, tiêu chuẩn, dữ liệu chuẩn hay mô hình nào.
2. **Tính độc lập phù hợp:** không lấy kết quả từ chính code đang kiểm tra làm đáp án.
3. **Tính xác định:** người khác có thể áp dụng và hiểu cùng một cách.
4. **Tính phù hợp với phạm vi:** oracle áp dụng đúng phiên bản, locale, thời điểm và điều kiện test.
5. **Khả năng kiểm chứng:** có thể review, tính lại hoặc đối chiếu.
6. **Độ chính xác đủ dùng:** xác định rõ đơn vị, độ chính xác, rounding và tolerance.
7. **Khả năng bảo trì:** khi quy tắc thay đổi, oracle có chủ sở hữu và được cập nhật có kiểm soát.

### 2.2. Độc lập không có nghĩa phải đến từ một hệ thống khác

Một oracle có thể nằm trong cùng repository hoặc test suite, miễn là cách xác định expected không phụ thuộc vào logic đang được kiểm tra theo cùng một cách dễ mắc lỗi.

Ví dụ:

- Implementation tính phí bằng nhiều nhánh xử lý phức tạp.
- Oracle của test dùng bảng phí được chủ sở hữu nghiệp vụ phê duyệt và một phép tra cứu đơn giản.

Hai phần có thể nằm trong cùng dự án nhưng có nguồn quy tắc và cách tính độc lập. Ngược lại, hai module khác nhau vẫn có thể cùng sai nếu chúng sao chép cùng một công thức lỗi.

## 3. Dùng đặc tả làm oracle

Đặc tả, requirement, acceptance criteria, API contract, chính sách nghiệp vụ hoặc tiêu chuẩn là nguồn oracle quan trọng khi chúng đủ rõ và được phê duyệt.

### 3.1. Chuyển câu chữ thành tiêu chí kiểm tra

Giả sử yêu cầu quy định:

> Một đơn được áp dụng giảm giá 10% khi tổng tiền hàng trước phí giao hàng đạt ít nhất 500.000 đồng. Phí giao hàng không được giảm. Không tính thuế trong phạm vi này.

Từ yêu cầu có thể rút ra:

- Subtotal là tổng số lượng nhân đơn giá của từng mặt hàng.
- Điều kiện giảm giá là subtotal lớn hơn hoặc bằng 500.000 đồng.
- Discount bằng 10% subtotal khi điều kiện đúng; ngược lại bằng 0.
- Shipping fee được cộng sau giảm giá và không tham gia vào subtotal.
- Total payable bằng subtotal trừ discount cộng shipping fee.

Đặc tả đã trở thành các quy tắc có thể tính và kiểm tra.

### 3.2. Làm rõ phần chưa được quy định

Đặc tả có thể chưa nói rõ:

- Ngưỡng 500.000 đồng có bao gồm đúng 500.000 hay không?
- Giảm giá được làm tròn tới đơn vị tiền nào?
- Nếu kết quả có phần lẻ thì dùng half-up, half-even hay quy tắc khác?
- Có giới hạn số tiền giảm tối đa không?
- Mặt hàng đã giảm giá có được tham gia không?
- Coupon có được cộng với chương trình thành viên không?

Không tự đoán expected result cho các trường hợp chưa được quy định. Hãy ghi câu hỏi cần làm rõ và yêu cầu chủ sở hữu nghiệp vụ xác nhận. Nếu vẫn phải test trong khi chờ, đánh dấu giả định và giới hạn kết luận.

### 3.3. Kiểm tra phiên bản và hiệu lực của đặc tả

Một oracle đúng ở phiên bản trước có thể sai sau khi chính sách đổi. Ghi nhận:

- ID hoặc phiên bản requirement.
- Ngày hiệu lực.
- Đối tượng và phạm vi áp dụng.
- Locale, currency hoặc timezone liên quan.
- Người phê duyệt nếu quy trình yêu cầu.

Không dùng tài liệu nháp, comment cũ hoặc nội dung trao đổi chưa được chấp thuận làm oracle chính thức mà không ghi rõ trạng thái.

## 4. Dùng ví dụ và bộ dữ liệu chuẩn làm oracle

Ví dụ đã được nghiệp vụ xác nhận có thể làm oracle rất hữu ích, đặc biệt với phép tính, định dạng, chuyển đổi và API response.

### 4.1. Golden examples

Một golden example là cặp input/output được xác nhận là đúng. Ví dụ:

| Input | Expected output |
| --- | --- |
| Subtotal 400.000, shipping 25.000 | Total 425.000 |
| Subtotal 500.000, shipping 25.000 | Total 475.000 |
| Subtotal 520.000, shipping 25.000 | Total 493.000 |

Bảng này chỉ hợp lệ nếu quy tắc giảm giá 10% từ ngưỡng 500.000 đồng đã được xác nhận và không có thuế hay điều chỉnh khác.

### 4.2. Khi nào golden data hữu ích?

- API có response chuẩn đã được review.
- File export có cấu trúc và nội dung tham chiếu.
- Báo cáo có tập dữ liệu mẫu và tổng số liệu đã đối soát.
- Bộ chuyển đổi định dạng có các cặp input/output đã xác nhận.
- Migration có snapshot nguồn và kết quả đích được phê duyệt.

### 4.3. Rủi ro của golden data

Golden file có thể chứa lỗi hoặc trở nên lỗi thời. Không nên tự động cập nhật expected snapshot chỉ vì actual thay đổi. Trước khi chấp nhận thay đổi, cần hỏi:

- Requirement có thay đổi không?
- Hành vi mới có được phê duyệt không?
- Snapshot có bao gồm dữ liệu biến thiên như timestamp, ID hoặc thứ tự không?
- Có trường nào cần chuẩn hóa hoặc bỏ qua theo hợp đồng không?
- Ai review và phê duyệt bản expected mới?

Golden data là oracle khi có nguồn gốc và quy trình kiểm soát; nó không phải chân lý chỉ vì đã được lưu trong repository.

## 5. Dùng mô hình toán học làm oracle

Với các phép tính hoặc thuật toán có quy tắc rõ, mô hình toán học thường cung cấp oracle độc lập và có thể tính lại.

### 5.1. Tách công thức khỏi cách cài đặt

Ví dụ tổng tiền đơn giản:

\[
\text{Subtotal} = \sum_{i=1}^{n} q_i \times p_i
\]

\[
\text{Discount} =
\begin{cases}
0.10 \times \text{Subtotal}, & \text{nếu Subtotal} \geq 500{,}000\\
0, & \text{nếu Subtotal} < 500{,}000
\end{cases}
\]

\[
\text{Total Payable} = \text{Subtotal} - \text{Discount} + \text{Shipping}
\]

Đây là mô hình theo đặc tả. Implementation có thể dùng object, service, database hoặc pipeline phức tạp; oracle chỉ cần biểu diễn quy tắc độc lập.

### 5.2. Chú ý đơn vị và độ chính xác

Với tiền tệ:

- Chọn đơn vị rõ ràng, chẳng hạn đồng nguyên hoặc đơn vị nhỏ nhất được hỗ trợ.
- Tránh dùng binary floating point cho phép tính tiền nếu có thể phát sinh sai số biểu diễn.
- Dùng Decimal hoặc số nguyên theo đơn vị tiền phù hợp.
- Xác định rounding ở đúng bước được quy định.
- Không tự làm tròn từng dòng nếu quy tắc yêu cầu cộng chính xác rồi mới làm tròn tổng.

Với thời gian:

- Phân biệt timestamp UTC và giờ địa phương.
- Nêu rõ inclusive/exclusive ở biên.
- Chọn clock phù hợp cho thời gian lịch hoặc khoảng thời gian.

Với số đo:

- Ghi đơn vị.
- Xác định tolerance.
- Phân biệt sai số đo, sai số làm tròn và sai số thuật toán.

### 5.3. Mô hình đơn giản có thể tốt hơn bản sao implementation

Một hàm tham chiếu không cần giống cấu trúc production. Nếu production dùng truy vấn SQL và nhiều lớp service, oracle có thể dùng một phép tính trực tiếp trên tập dữ liệu nhỏ. Mục tiêu là biểu diễn cùng quy tắc bằng cách độc lập, dễ review và ít khả năng chia sẻ cùng lỗi.

## 6. Dùng bất biến làm oracle

**Invariant (bất biến)** là một thuộc tính phải luôn đúng trong mọi trạng thái hoặc sau một nhóm thao tác hợp lệ. Bất biến đặc biệt hữu ích khi không dễ biết chính xác mọi output, nhưng vẫn biết điều gì không được phép sai.

### 6.1. Bất biến về số dư

Khi chuyển tiền giữa hai tài khoản trong cùng hệ thống, nếu không có phí hoặc thay đổi bên ngoài:

\[
\text{Balance}_A^{before} + \text{Balance}_B^{before}
=
\text{Balance}_A^{after} + \text{Balance}_B^{after}
\]

Ngoài ra:

- Số dư người gửi giảm đúng số tiền chuyển.
- Số dư người nhận tăng đúng số tiền chuyển.
- Giao dịch được ghi nhận đúng một lần.
- Không tài khoản nào bị thay đổi ngoài phạm vi giao dịch.

Các bất biến này có thể phát hiện lỗi ngay cả khi không biết trước toàn bộ trạng thái nội bộ.

### 6.2. Bất biến về dữ liệu

- Mỗi dòng đơn hàng phải tham chiếu tới một đơn tồn tại.
- Mã giao dịch duy nhất không được tạo hai bản ghi thanh toán.
- Tổng số lượng trong kho không được âm nếu nghiệp vụ cấm tồn kho âm.
- Mỗi bản ghi con phải thuộc đúng chủ sở hữu hoặc tenant.
- Số bản ghi sau phép biến đổi phải tuân theo quy tắc lọc và tổng hợp đã xác định.

### 6.3. Bất biến về thuật toán

- Sắp xếp không làm thay đổi tập phần tử.
- Hàm chuẩn hóa chạy hai lần cho cùng kết quả nếu yêu cầu idempotent.
- Tổng phần phân bổ phải bằng tổng nguồn.
- Nén rồi giải nén phải khôi phục nội dung trong phạm vi thuật toán lossless.
- Mọi kết quả tìm kiếm phải thỏa bộ lọc và thứ tự đã quy định.

### 6.4. Bất biến cần có phạm vi

Không phải thuộc tính nghe có vẻ hợp lý nào cũng là invariant. Ví dụ, “tổng số dư luôn giữ nguyên” không đúng nếu hệ thống có phí, lãi, thuế hoặc giao dịch ngoài. Phải mô tả điều kiện áp dụng và các ngoại lệ.

## 7. Dùng reference implementation độc lập

**Reference implementation** là một cách triển khai tham chiếu được dùng để tính hoặc xác định kết quả mong đợi. Nó hữu ích khi thuật toán phức tạp hoặc có nhiều đầu vào.

Ví dụ:

- Production dùng thuật toán tối ưu hiệu năng.
- Reference implementation dùng cách vét cạn cho tập đầu vào nhỏ để tìm nghiệm tối ưu và đối chiếu.
- Production dùng truy vấn phân tán.
- Reference model dùng phép tính tuần tự trên tập dữ liệu nhỏ đã biết.

### 7.1. Điều kiện để reference implementation đáng tin

- Được xây dựng từ cùng đặc tả đã phê duyệt.
- Có cách triển khai độc lập đáng kể so với production.
- Có review hoặc kiểm chứng riêng.
- Có bộ ví dụ đã xác nhận.
- Giới hạn phạm vi và kích thước dữ liệu rõ.
- Có phiên bản và chủ sở hữu.

### 7.2. Tránh hai implementation cùng chia sẻ một defect

Nếu hai implementation cùng sao chép một công thức hoặc cùng dùng một thư viện có lỗi, chúng có thể trả cùng kết quả sai. Sự đồng thuận không tự chứng minh đúng.

Muốn tăng tính độc lập:

- Dùng thuật toán khác nhau khi có thể.
- Tạo expected từ nguồn đặc tả hoặc ví dụ được phê duyệt.
- Review riêng các quy tắc biên.
- Dùng invariant hoặc metamorphic relation bổ sung.
- Chọn dữ liệu có khả năng phân biệt hai cách triển khai.

Reference implementation là một nguồn bằng chứng, không phải oracle tuyệt đối.

## 8. Metamorphic testing — kiểm tra quan hệ giữa nhiều lần chạy

Với một số bài toán, khó biết output chính xác cho mọi input. Tuy nhiên, có thể biết kết quả phải thay đổi hoặc giữ nguyên thế nào khi input được biến đổi theo một quy tắc.

**Metamorphic relation** là quan hệ đã biết giữa một hoặc nhiều input và output tương ứng. Metamorphic testing kiểm tra quan hệ đó thay vì yêu cầu một expected output riêng cho từng trường hợp.

### 8.1. Ví dụ sắp xếp

Với một danh sách đầu vào:

- Sắp xếp tăng dần phải tạo ra danh sách không giảm.
- Tập phần tử trước và sau phải giống nhau.
- Sắp xếp danh sách đã sắp xếp lần nữa phải cho cùng kết quả.

Không cần hard-code toàn bộ danh sách output cho mọi input; các quan hệ này vẫn kiểm tra được nhiều lỗi.

### 8.2. Ví dụ phép tính tỷ lệ

Nếu một hàm tính phí tỷ lệ tuyến tính theo số lượng trong cùng một khoảng không có ngưỡng hoặc phí cố định, nhân số lượng lên hai lần phải nhân phần phí biến đổi lên hai lần.

Điều kiện “trong cùng một khoảng” rất quan trọng. Nếu có phí cố định hoặc mức chiết khấu theo ngưỡng, quan hệ tuyến tính có thể không còn đúng.

### 8.3. Ví dụ tổng đơn hàng

Với cùng mặt hàng, đơn giá, chính sách giảm giá và phí giao hàng:

- Hoán đổi thứ tự các dòng hàng không được làm thay đổi subtotal hoặc total.
- Thêm một dòng có số lượng bằng 0 không được làm thay đổi tổng nếu quy tắc cho phép dòng đó tồn tại; nếu quantity=0 bị từ chối thì expected là validation error.
- Khi tăng số lượng một mặt hàng thêm 1, subtotal tăng đúng đơn giá của mặt hàng đó.

Nếu thay đổi làm vượt ngưỡng giảm giá, total payable có thể thay đổi theo quy tắc discount. Không được áp dụng một quan hệ đơn giản mà bỏ qua điều kiện nghiệp vụ.

### 8.4. Ví dụ chuyển đổi dữ liệu

- Encode rồi decode theo cùng định dạng lossless phải khôi phục dữ liệu gốc.
- Chuẩn hóa chuỗi hai lần phải cho cùng kết quả như một lần nếu phép chuẩn hóa idempotent.
- Chuyển đổi timezone từ UTC sang timezone khác rồi quay lại UTC phải giữ cùng một instant.
- Lọc một tập dữ liệu với điều kiện chặt hơn không được tạo thêm bản ghi so với điều kiện rộng hơn.

### 8.5. Giới hạn của metamorphic testing

Metamorphic relation cũng là một giả định cần được xác minh. Nếu relation sai hoặc thiếu điều kiện, test có thể báo lỗi giả hoặc bỏ sót lỗi. Hãy lấy relation từ đặc tả, toán học hoặc thuộc tính đã được xác nhận; ghi rõ miền áp dụng và ngoại lệ.

## 9. Differential testing — đối chiếu nhiều cách thực thi

**Differential testing** so sánh kết quả của hai hoặc nhiều implementation, phiên bản, môi trường hoặc hệ thống tham chiếu trên cùng input để tìm khác biệt.

Ví dụ:

- So sánh parser mới với parser cũ trên cùng bộ dữ liệu.
- So sánh hai implementation của thuật toán trên các input được sinh.
- So sánh kết quả báo cáo từ hệ thống nguồn với data warehouse sau transformation.
- So sánh cùng API trên hai build khi không có thay đổi hợp đồng.

### 9.1. Quy trình cơ bản

1. Chọn input và điều kiện giống nhau.
2. Chạy qua các implementation hoặc hệ thống cần so sánh.
3. Chuẩn hóa phần biến thiên được phép, như ID sinh tự động hoặc thứ tự không cam kết.
4. So sánh các trường và thuộc tính thuộc hợp đồng.
5. Điều tra khác biệt theo test basis.
6. Lưu input, version, output và bằng chứng.

### 9.2. Khác biệt không tự động có nghĩa một bên sai

Hai hệ thống có thể có phiên bản chính sách khác nhau, rounding khác nhau hoặc phạm vi hỗ trợ khác nhau. Trước khi kết luận, xác nhận:

- Cùng requirement và version không?
- Cùng dữ liệu, timezone, locale và cấu hình không?
- Trường nào được phép khác?
- Có khác biệt về precision hoặc thứ tự không?
- Hệ thống nào là nguồn tham chiếu có thẩm quyền?

Differential testing phát hiện bất đồng. Để biết bên nào đúng, vẫn cần oracle hoặc quy tắc phân xử độc lập.

### 9.3. Kết hợp differential và metamorphic testing

Có thể chạy nhiều implementation trên một input, sau đó áp dụng các metamorphic relation cho kết quả. Cách kết hợp này giúp phát hiện:

- Một implementation khác với phần còn lại.
- Tất cả implementation vi phạm một invariant chung.
- Kết quả thay đổi sai khi input được biến đổi.

Sự đồng thuận giữa các implementation làm tăng bằng chứng nhưng không loại trừ common-mode failure.

## 10. Oracle bias và các nguồn sai lệch

Oracle cũng có thể sai. **Oracle bias** xảy ra khi cách xác định expected result mang định kiến, giả định sai hoặc bị ảnh hưởng bởi chính implementation, khiến test xác nhận điều không đúng.

### 10.1. Sao chép implementation làm expected

Nếu test gọi cùng helper tính expected bằng cùng thuật toán với production, hai bên có thể cùng mắc lỗi.

**Cải thiện:** lấy quy tắc từ đặc tả đã xác nhận, tính bằng mô hình đơn giản độc lập hoặc dùng ví dụ chuẩn đã review.

### 10.2. Anchoring — bám vào kết quả đầu tiên

Người viết test chạy implementation lần đầu, thấy output và coi đó là đáp án. Các test sau tiếp tục mã hóa output đó dù chưa xác minh.

**Cải thiện:** xác định expected trước khi chạy hoặc yêu cầu người khác review expected độc lập.

### 10.3. Confirmation bias — chỉ tìm bằng chứng ủng hộ

Người viết chỉ chọn dữ liệu khiến implementation hoạt động đúng và bỏ qua giá trị biên hoặc trường hợp trái với giả định.

**Cải thiện:** chủ động chọn dữ liệu phản ví dụ, boundary values, negative cases và tổ hợp rủi ro.

### 10.4. Common-mode failure

Hai oracle tưởng như độc lập có thể cùng sai vì dùng chung:

- Một tài liệu đặc tả sai.
- Một thư viện có defect.
- Một bảng dữ liệu cũ.
- Một công thức sao chép.
- Một cách diễn giải mơ hồ.

**Cải thiện:** kết hợp nguồn độc lập về bản chất, review quy tắc và kiểm tra bằng invariant hoặc ví dụ khác.

### 10.5. Golden master lỗi thời

Snapshot cũ được giữ làm expected sau khi yêu cầu thay đổi. Test vẫn PASS nhưng đang bảo vệ hành vi đã lỗi thời.

**Cải thiện:** gắn version, owner và ngày hiệu lực cho golden data; chỉ cập nhật sau khi thay đổi được xác nhận.

### 10.6. Tolerance quá rộng

Nếu assertion cho phép sai lệch quá lớn, test có thể PASS dù kết quả không đạt yêu cầu.

**Cải thiện:** lấy tolerance từ đặc tả, độ chính xác đo hoặc giới hạn kỹ thuật đã phê duyệt. Ghi đơn vị và cách tính.

### 10.7. Tolerance quá chặt

So sánh số thực bằng equality tuyệt đối có thể làm test thất bại do sai số biểu diễn hợp lệ.

**Cải thiện:** dùng Decimal cho tiền, hoặc tolerance phù hợp cho phép đo và thuật toán số. Không tự nới tolerance chỉ để test xanh.

## 11. Chọn oracle theo loại bài toán

| Loại bài toán | Oracle phù hợp | Bằng chứng bổ sung |
| --- | --- | --- |
| Quy tắc nghiệp vụ rõ | Requirement, acceptance criteria, decision table | Người phê duyệt, version, ví dụ biên |
| Phép tính xác định | Công thức toán học và bộ ví dụ đã tính độc lập | Đơn vị, rounding, precision |
| Dữ liệu và giao dịch | Invariant, reconciliation, reference data | Count, aggregate, khóa và quan hệ |
| Thuật toán phức tạp | Reference implementation, mathematical property | Đầu vào nhỏ đã xác minh, invariant |
| Không biết output chính xác | Metamorphic relation | Miền áp dụng và điều kiện biến đổi |
| Nhiều implementation | Differential testing | Chuẩn hóa output và nguồn phân xử |
| UI hoặc nội dung | Design specification, accessibility criteria, approved examples | Manual review và bằng chứng hiển thị |
| Performance | SLO, threshold và workload model | Metric, percentile, error rate và môi trường |

Một test có thể dùng nhiều oracle. Ví dụ test chuyển tiền có thể kiểm tra response theo API contract, số dư theo mô hình toán học, tổng tiền theo invariant và log theo audit requirement.

## 12. Quy trình xây dựng oracle độc lập

### Bước 1 — Xác định hành vi cần kiểm tra

Viết rõ input, trạng thái ban đầu, action và phạm vi kết quả. Tránh thiết kế oracle cho một mục tiêu chưa xác định.

### Bước 2 — Xác định nguồn đúng

Tìm requirement, hợp đồng, quy tắc nghiệp vụ, tiêu chuẩn hoặc mô hình đã được phê duyệt. Ghi rõ phiên bản và owner.

### Bước 3 — Chọn cách biểu diễn expected

Chọn một hoặc nhiều cách:

- Giá trị cụ thể.
- Tập giá trị hợp lệ hoặc miền chấp nhận.
- Công thức hoặc mô hình.
- Bất biến.
- Reference implementation.
- Metamorphic relation.
- Differential comparison.

### Bước 4 — Kiểm tra tính độc lập

Hỏi:

- Expected có được tính từ actual không?
- Oracle có sao chép code production không?
- Hai nguồn có cùng phụ thuộc hoặc cùng giả định không?
- Có người khác review quy tắc không?

### Bước 5 — Kiểm tra trường hợp biên và phản ví dụ

Chọn dữ liệu bình thường, biên, không hợp lệ và tình huống dễ phân biệt các cách hiểu khác nhau.

### Bước 6 — Xác định precision và tolerance

Ghi đơn vị, rounding, timezone, thứ tự hoặc phần biến thiên được phép. Không để các quy tắc này ẩn trong code.

### Bước 7 — Viết assertion và lưu bằng chứng

Assertion phải chỉ rõ expected và actual. Với kết quả phức tạp, lưu intermediate values hoặc trace để người khác tính lại.

### Bước 8 — Review và bảo trì oracle

Khi requirement đổi, cập nhật oracle có kiểm soát. Không tự động chấp nhận snapshot mới chỉ vì test đang đỏ.

## 13. Ví dụ code: expected độc lập với implementation

Giả sử test kiểm tra hàm tạo tổng đơn hàng. Quy tắc đã được xác nhận:

- Subtotal là tổng quantity nhân unit price.
- Nếu subtotal từ 500.000 đồng trở lên, giảm 10% subtotal.
- Phí giao hàng được cộng sau giảm giá và không được giảm.
- Không tính thuế trong test này.

Test có thể dùng expected cố định đã được tính và review độc lập:

~~~python
from decimal import Decimal

def test_order_total_for_approved_example():
    # Arrange
    items = [
        {"sku": "A", "quantity": 3, "unit_price": Decimal("120000")},
        {"sku": "B", "quantity": 2, "unit_price": Decimal("80000")},
    ]
    shipping_fee = Decimal("25000")
    expected_subtotal = Decimal("520000")
    expected_discount = Decimal("52000")
    expected_total = Decimal("493000")

    # Act
    result = checkout(items, shipping_fee)

    # Assert
    assert result.subtotal == expected_subtotal
    assert result.discount == expected_discount
    assert result.total_payable == expected_total
~~~

Các giá trị expected không được lấy bằng cách gọi lại hàm checkout. Chúng được tính từ quy tắc đã phê duyệt và có thể được một người khác tính lại bằng bảng tính hoặc phép tính tay.

Một reference model có thể được dùng bổ sung cho nhiều dữ liệu, nhưng không nên sao chép nguyên cấu trúc code production. Với ví dụ nhỏ, các expected literal được review thường dễ kiểm tra và ít có nguy cơ chia sẻ cùng lỗi hơn.

## 14. Bài toán tính toán có lời giải: kiểm tra tổng tiền đơn hàng

Đây là một bài thực hành tính expected result trước khi chạy implementation.

### 14.1. Quy tắc được xác nhận

1. Mỗi dòng hàng có quantity và unit price.
2. Subtotal bằng tổng quantity nhân unit price của từng dòng.
3. Nếu subtotal lớn hơn hoặc bằng 500.000 đồng, giảm 10% trên subtotal.
4. Nếu subtotal nhỏ hơn 500.000 đồng, discount bằng 0.
5. Shipping fee là 25.000 đồng và không được giảm.
6. Không tính thuế hoặc phụ phí khác.
7. Các giá trị trong ví dụ là số nguyên đồng nên không cần rounding.

### 14.2. Dữ liệu đầu vào

| Mặt hàng | Số lượng | Đơn giá | Thành tiền |
| --- | ---: | ---: | ---: |
| A | 3 | 120.000 | 360.000 |
| B | 2 | 80.000 | 160.000 |
| **Subtotal** | **5** |  | **520.000** |

### 14.3. Tính expected từng bước

**Bước 1 — Tính subtotal**

\[
3 \times 120{,}000 = 360{,}000
\]

\[
2 \times 80{,}000 = 160{,}000
\]

\[
\text{Subtotal} = 360{,}000 + 160{,}000 = 520{,}000
\]

**Bước 2 — Kiểm tra điều kiện giảm giá**

520.000 lớn hơn hoặc bằng 500.000, nên áp dụng mức giảm 10%.

\[
\text{Discount} = 520{,}000 \times 10\% = 52{,}000
\]

**Bước 3 — Tính số tiền sau giảm**

\[
520{,}000 - 52{,}000 = 468{,}000
\]

**Bước 4 — Cộng phí giao hàng**

\[
\text{Total Payable} = 468{,}000 + 25{,}000 = 493{,}000
\]

**Expected result đã được tính độc lập: 493.000 đồng**

Subtotal 520.000 − Discount 52.000 + Shipping 25.000.

### 14.4. Kiểm tra chéo bằng một cách diễn đạt khác

Có thể tính lại theo nhóm:

- Tổng tiền hàng A và B: 520.000 đồng.
- Số tiền còn lại sau giảm: 90% của 520.000 = 468.000 đồng.
- Cộng phí giao hàng 25.000 = 493.000 đồng.

Hai cách tính cho cùng kết quả. Đây là kiểm tra chéo đơn giản giúp phát hiện lỗi số học khi chuẩn bị expected.

### 14.5. Các bất biến cần kiểm tra thêm

- Subtotal bằng tổng thành tiền từng dòng.
- Tổng số lượng là 5.
- Discount không vượt subtotal.
- Discount đúng bằng 10% subtotal khi đạt ngưỡng.
- Shipping fee không bị giảm.
- Total payable bằng subtotal trừ discount cộng shipping.

Nếu implementation trả 468.000 đồng, có thể đã bỏ phí giao hàng. Nếu trả 515.000 đồng, có thể đã cộng phí nhưng không giảm giá. Nếu trả 488.000 đồng, cần kiểm tra xem implementation có giảm luôn phí giao hàng hay không. Oracle cho phép xác định chính xác sai khác thay vì chỉ báo “tổng tiền sai”.

## 15. Dùng metamorphic relation cho bài toán tổng đơn hàng

Ngoài expected 493.000 đồng, có thể kiểm tra các quan hệ:

1. Hoán đổi thứ tự hai dòng hàng A và B không làm thay đổi subtotal hoặc total payable.
2. Nếu giữ nguyên mọi điều kiện và thêm một đơn vị của mặt hàng A, subtotal tăng 120.000 đồng.
3. Nếu subtotal vẫn ở cùng phía của ngưỡng giảm giá và không có thay đổi khác, discount tuân theo tỷ lệ đã quy định.
4. Phí giao hàng giữ nguyên khi chỉ thay đổi thứ tự các dòng hàng.

Lưu ý: nếu thêm số lượng khiến subtotal vượt ngưỡng 500.000, discount có thể bắt đầu áp dụng. Quan hệ giữa subtotal và total phải tính đến thay đổi đó. Không được giả định total luôn tăng đúng bằng đơn giá khi chính sách giảm giá có thể đổi.

## 16. Differential testing và đối chiếu dữ liệu giao dịch

Trong hệ thống thật, có thể đối chiếu:

- Kết quả checkout với phép tính độc lập trong test.
- Order service với payment ledger.
- Transaction source với báo cáo tổng hợp.
- Phiên bản tính giá mới với reference model đã xác minh.

Ví dụ, mỗi đơn đã thanh toán cần có một payment reference duy nhất. Khi đối chiếu order store và payment ledger:

1. Chọn cùng khoảng thời gian, currency và trạng thái giao dịch.
2. Chuẩn hóa timezone và quy tắc hạch toán.
3. So sánh số lượng giao dịch, tổng tiền và khóa tham chiếu.
4. Tìm bản ghi thiếu, trùng hoặc khác giá trị.
5. Điều tra chênh lệch bằng transaction ID và trace.

Không kết luận một hệ thống sai chỉ vì hai báo cáo khác nhau nếu chúng dùng thời điểm chốt, trạng thái hoặc quy tắc ghi nhận khác nhau. Trước tiên phải đồng nhất phạm vi và định nghĩa dữ liệu.

## 17. Những sai lầm thường gặp khi xác định oracle

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Lấy actual làm expected | Test xác nhận lại chính kết quả đang kiểm tra | Xác định expected trước từ nguồn độc lập. |
| Sao chép thuật toán production vào helper | Hai bên có thể cùng mắc một defect | Dùng đặc tả, công thức đơn giản hoặc implementation khác. |
| Chấp nhận snapshot mới tự động | Hành vi sai được ghi thành chuẩn | Review thay đổi và xác nhận requirement. |
| Dùng đặc tả mơ hồ | Test cho expected tùy ý | Làm rõ với owner trước khi kết luận. |
| Bỏ qua đơn vị và rounding | Kết quả sai hoặc flaky | Ghi currency, precision và rounding rule. |
| Dùng tolerance quá rộng | Lỗi thật bị bỏ qua | Lấy tolerance từ tiêu chí được phê duyệt. |
| Dùng tolerance quá chặt | Test báo lỗi do sai số hợp lệ | Chọn Decimal hoặc tolerance phù hợp. |
| Coi nhiều implementation đồng ý là chân lý | Common-mode failure không bị phát hiện | Bổ sung oracle độc lập và invariant. |
| Dùng metamorphic relation thiếu điều kiện | Báo lỗi giả hoặc kết luận sai | Ghi miền áp dụng và ngoại lệ. |
| Không version hóa golden data | Expected lỗi thời | Gắn version, owner và ngày hiệu lực. |
| Chỉ kiểm tra một output | Bỏ sót quan hệ dữ liệu hoặc side effect | Kết hợp giá trị, invariant và quan sát phụ. |

## 18. Checklist review test oracle

### Nguồn expected

- [ ] Expected result có nguồn gốc rõ ràng.
- [ ] Requirement hoặc quy tắc đã được xác nhận và đúng phiên bản.
- [ ] Các trường hợp chưa được quy định đã được làm rõ hoặc ghi giả định.
- [ ] Golden data có owner và lịch sử cập nhật.

### Tính độc lập

- [ ] Expected không được lấy trực tiếp từ actual result.
- [ ] Oracle không sao chép nguyên logic production.
- [ ] Reference implementation có cách triển khai độc lập và được review.
- [ ] Có xem xét common-mode failure và bias.

### Độ chính xác

- [ ] Đơn vị, precision và rounding rõ ràng.
- [ ] Timezone, thứ tự và trường biến thiên được xác định.
- [ ] Tolerance có căn cứ.
- [ ] Có dữ liệu biên và phản ví dụ phù hợp.

### Bằng chứng và bảo trì

- [ ] Assertion diễn đạt rõ expected và actual.
- [ ] Invariant hoặc metamorphic relation có điều kiện áp dụng rõ.
- [ ] Differential comparison dùng cùng phạm vi và cấu hình.
- [ ] Oracle có thể được review, tính lại và cập nhật có kiểm soát.

## 19. Bài tập áp dụng

### Bài tập 1 — Tính expected độc lập

Một đơn có:

- 4 sản phẩm A, đơn giá 75.000 đồng.
- 1 sản phẩm B, đơn giá 180.000 đồng.
- Giảm giá 5% nếu subtotal từ 400.000 đồng trở lên.
- Phí giao hàng 20.000 đồng, không giảm.
- Không tính thuế.

Hãy tính subtotal, discount và total payable trước khi chạy code.

**Gợi ý tự đối chiếu:**

\[
4 \times 75{,}000 + 1 \times 180{,}000 = 480{,}000
\]

Subtotal đạt ngưỡng. Discount = 480.000 × 5% = 24.000 đồng. Total payable = 480.000 − 24.000 + 20.000 = **476.000 đồng**.

### Bài tập 2 — Tìm oracle bị phụ thuộc implementation

Test gọi calculate_total(input) để lấy actual, rồi gọi một helper khác nhưng helper này sao chép nguyên các nhánh điều kiện và công thức của calculate_total để tạo expected. Vì sao cách làm chưa độc lập?

**Gợi ý tự đối chiếu:** Hai phần có thể cùng chứa một lỗi hoặc hiểu sai quy tắc. Hãy dùng requirement đã xác nhận, bộ ví dụ được tính độc lập, invariant hoặc một reference model có cấu trúc khác.

### Bài tập 3 — Xây dựng invariant

Một thao tác chuyển 200.000 đồng từ tài khoản A sang B, không có phí. Nêu ít nhất bốn thuộc tính phải đúng sau thao tác.

**Gợi ý tự đối chiếu:** A giảm đúng 200.000; B tăng đúng 200.000; tổng số dư A+B không đổi; giao dịch được ghi đúng một lần; tài khoản khác không bị thay đổi; trạng thái giao dịch phù hợp.

### Bài tập 4 — Viết metamorphic relation

Một chức năng sắp xếp danh sách số theo thứ tự tăng dần. Hãy nêu ba quan hệ có thể kiểm tra mà không cần hard-code output cho mọi input.

**Gợi ý tự đối chiếu:** Output không giảm; multiset phần tử giữ nguyên; sắp xếp output lần nữa không đổi; đảo input rồi sắp xếp vẫn cho cùng kết quả khi quy tắc xử lý phần tử bằng nhau không làm thay đổi nội dung.

### Bài tập 5 — Phân tích differential mismatch

Hai hệ thống báo cáo tổng doanh thu khác nhau 2%. Hãy liệt kê điều cần xác minh trước khi kết luận một hệ thống có defect.

**Gợi ý tự đối chiếu:** Cùng khoảng thời gian và timezone; cùng currency; cùng trạng thái đơn được tính; refund/chargeback; thời điểm chốt dữ liệu; phí và thuế; quy tắc rounding; độ trễ pipeline; dữ liệu trùng hoặc thiếu. Sau khi chuẩn hóa phạm vi mới so sánh với nguồn oracle có thẩm quyền.

## Ghi nhớ để áp dụng

Một test đáng tin cậy cần expected result có căn cứ độc lập với implementation đang kiểm tra. Hãy ưu tiên đặc tả đã xác nhận, ví dụ chuẩn, mô hình toán học và invariant. Khi không biết output chính xác cho mọi input, có thể dùng reference implementation, metamorphic relation hoặc differential checks, nhưng phải hiểu giới hạn và nguy cơ common-mode failure.

Trước khi chấp nhận một oracle, hãy hỏi nó đến từ đâu, có cùng giả định với production không, có đúng phiên bản và điều kiện không, và người khác có thể kiểm chứng lại không. Với phép tính, hãy tự tính expected, ghi đơn vị và rounding; với dữ liệu, hãy kiểm tra invariant và đối soát; với thuật toán, hãy kiểm tra quan hệ và so sánh cách triển khai độc lập. Expected result tốt biến một lần chạy test thành bằng chứng có thể giải thích, review và hành động.
