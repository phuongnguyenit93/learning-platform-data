# Chênh lệch làm tròn được phân bổ vào kỳ nào

## 1. Bản chất nghiệp vụ

Lịch trả nợ được tạo từ số tiền gốc, lãi suất, kỳ hạn, phương thức trả gốc, quy ước tính lãi và các khoản phí. Phép tính thường cho kết quả có phần thập phân, trong khi số tiền khách hàng thanh toán và ngân hàng hạch toán phải tuân theo đơn vị tiền tệ và quy tắc làm tròn của sản phẩm.

Khi làm tròn từng kỳ, tổng các kỳ có thể khác tổng số tiền tính theo độ chính xác đầy đủ. Chênh lệch thường nhỏ, nhưng nếu không có quy tắc phân bổ rõ ràng, khoản vay có thể:

- Còn dư gốc một vài đơn vị tiền sau kỳ cuối dù khách đã trả đủ các kỳ trên lịch.
- Có kỳ cuối cao hơn hoặc thấp hơn lịch dự kiến.
- Thu thiếu/thừa lãi do làm tròn từng ngày, từng kỳ hoặc toàn bộ kỳ.
- Phân bổ sai tiền khách nộp giữa gốc, lãi và phí.
- Hiển thị một tổng nghĩa vụ nhưng cộng các dòng chi tiết lại ra số khác.
- Tất toán không được dù khách đã trả số tiền theo lịch, hoặc tất toán sớm hơn thực tế do làm tròn quá mức.

Nghiệp vụ phải xác định trước **đại lượng nào được làm tròn, làm tròn ở thời điểm nào, phần chênh lệch thuộc thành phần nào và được phân bổ vào kỳ nào**. Không có một quy tắc duy nhất áp dụng cho mọi sản phẩm. Khoản vay trả gốc đều, trả góp đều, trả gốc cuối kỳ, khoản vay có lãi thả nổi và khoản vay nhiều đồng tiền có thể có cách xử lý khác nhau.

Nguyên tắc kiểm soát quan trọng:

- Giữ độ chính xác đủ cao khi tính toán trung gian.
- Làm tròn theo đơn vị tiền và quy tắc được công bố trong hợp đồng/chính sách.
- Phân biệt chênh lệch của gốc, lãi, phí, thuế và tổng kỳ trả.
- Bảo đảm tổng gốc phải thu bằng dư nợ gốc cần hoàn trả.
- Không để làm tròn tạo ra khoản thu thêm ngoài nghĩa vụ hợp đồng.
- Lưu được cách tính để khách hàng, vận hành và kiểm toán tái lập kết quả.

Nội dung tập trung vào phân bổ chênh lệch làm tròn trong lịch trả nợ ngân hàng. Đơn vị tiền nhỏ nhất, cách làm tròn, thứ tự phân bổ thanh toán, thời điểm tính lãi và cách điều chỉnh kỳ cuối phải theo hợp đồng, sản phẩm và chính sách ngân hàng. Các số liệu trong bài là giả định minh họa.

## 2. Phân biệt độ chính xác tính toán và đơn vị tiền thanh toán

### 2.1. Độ chính xác tính toán

Trong quá trình lập lịch, hệ thống có thể tạo ra số tiền gốc, lãi hoặc phí có nhiều chữ số thập phân. Đây là kết quả tính toán trung gian. Không nên cắt bỏ phần lẻ quá sớm vì sai số nhỏ ở mỗi kỳ có thể cộng dồn.

Ví dụ, chia đều 100.000.000 VND gốc cho 3 kỳ:

~~~text
Gốc chính xác mỗi kỳ
= 100.000.000 / 3
= 33.333.333,333333... VND
~~~

Đây là giá trị tính toán; không thể yêu cầu khách hàng chuyển đúng một phần ba đồng ở mỗi kỳ nếu đơn vị thu là VND nguyên đồng.

### 2.2. Đơn vị tiền thanh toán

Số tiền đến hạn phải được biểu diễn theo đơn vị tiền mà ngân hàng có thể thu/ghi sổ:

- VND: thông thường quản lý theo đồng nguyên, nhưng quy tắc sản phẩm có thể quy định cách làm tròn/đơn vị thu cụ thể.
- USD: thường có đơn vị nhỏ nhất là cent.
- JPY: thông thường không có đơn vị lẻ nhỏ hơn yen trong thanh toán thông dụng.
- Đồng tiền khác: theo quy tắc số chữ số thập phân của đồng tiền và hệ thống thanh toán liên quan.

Không lấy số chữ số hiển thị trên màn hình làm căn cứ duy nhất. Phải xác định đơn vị làm tròn cho từng loại tiền và loại giao dịch.

### 2.3. Ba lớp số tiền cần giữ

| Lớp số tiền | Mục đích | Ví dụ |
|---|---|---|
| Giá trị tính toán đầy đủ | Tính lịch, lãi và phần dư chính xác | 33.333.333,333333 VND |
| Giá trị đến hạn đã làm tròn | Số khách phải trả theo kỳ | 33.333.333 VND |
| Giá trị đã thu/hạch toán | Số tiền thực tế đã nhận và phân bổ | 33.333.333 VND |

Ba giá trị có liên hệ nhưng không được ghi đè lẫn nhau. Khi điều chỉnh, phải biết chênh lệch phát sinh ở bước tính lịch, bước tạo nghĩa vụ đến hạn hay bước thu/hạch toán.

## 3. Những thành phần có thể phát sinh chênh lệch làm tròn

### 3.1. Gốc

Gốc có thể bị chia lẻ khi:

- Chia đều dư nợ thành nhiều kỳ.
- Tính gốc theo tỷ lệ phần trăm.
- Chuyển đổi lịch trả từ một phương thức sang phương thức khác.
- Điều chỉnh lịch sau trả trước hạn.
- Chia khoản vay thành nhiều lần giải ngân hoặc nhiều phần tài trợ.

Tổng gốc theo lịch phải khớp dư nợ gốc cần hoàn trả. Phần chênh lệch gốc thường được xử lý bằng một kỳ cân bằng, thường là kỳ cuối nếu sản phẩm quy định.

### 3.2. Lãi

Lãi phát sinh từ dư nợ, lãi suất và số ngày. Kết quả có thể có phần lẻ do:

- Chia theo cơ sở ngày Actual/365, Actual/360, Actual/Actual hoặc 30/360.
- Tính theo dư nợ thay đổi từng ngày.
- Lãi suất có nhiều chữ số thập phân.
- Lãi suất thay đổi giữa kỳ.
- Tính lãi theo từng ngày rồi cộng, hoặc cộng số dư tính lãi trước khi làm tròn.

Không được tự điều chỉnh gốc để bù chênh lệch lãi nếu hợp đồng yêu cầu lãi được tính riêng.

### 3.3. Phí và thuế

Phí có thể được tính theo tỷ lệ, số ngày, số lần giao dịch hoặc mức cố định. Thuế có thể được tính trên phí theo quy định. Phải làm tròn riêng theo quy tắc của từng khoản và giữ rõ số tiền trước thuế, thuế, tổng phí.

Không gộp phí vào lãi chỉ để tránh xuất hiện chênh lệch nhỏ. Không cộng dồn phần lẻ thuế vào gốc nếu không có căn cứ.

### 3.4. Tổng số tiền kỳ trả

Một kỳ trả có thể gồm:

~~~text
Tổng kỳ trả
= Gốc đến hạn
  + Lãi đến hạn
  + Phí đến hạn
  + Thuế/khoản thu khác (nếu có)
  - Khoản giảm trừ/đã trả trước
~~~

Nếu từng thành phần được làm tròn riêng, tổng kỳ phải bằng tổng các thành phần hiển thị/đến hạn. Nếu ngân hàng làm tròn tổng kỳ trước rồi phân bổ thành phần, phải có quy tắc xác định phần chênh lệch thuộc gốc, lãi hay khoản khác.

## 4. Quy tắc làm tròn cần xác định

### 4.1. Làm tròn gần nhất

Giá trị được làm tròn đến đơn vị nhỏ nhất theo quy tắc. Ví dụ làm tròn đến VND nguyên:

- 10.234,20 thành 10.234.
- 10.234,70 thành 10.235.

Trường hợp đúng giữa hai đơn vị, ví dụ 10.234,50, phải quy định dùng half-up, half-even hay phương pháp khác.

### 4.2. Làm tròn lên/làm tròn xuống

Một số loại phí hoặc nghĩa vụ có thể dùng quy tắc làm tròn lên/xuống theo hợp đồng và quy định. Không tự áp dụng làm tròn lên cho toàn bộ gốc/lãi vì có thể tạo khoản thu cao hơn kết quả tính chính xác.

### 4.3. Half-up và half-even

- **Half-up:** phần lẻ đúng một nửa hoặc lớn hơn được làm tròn lên theo quy tắc thông thường.
- **Half-even:** trường hợp đúng một nửa được làm tròn về số chẵn gần nhất, nhằm giảm sai lệch cộng dồn trong một số phép tính.

Hệ thống phải dùng cùng quy tắc giữa lập lịch, thu nợ, tất toán và báo cáo. Nếu hai hệ thống dùng phương pháp khác nhau, cùng một khoản lãi có thể lệch một đơn vị tiền.

### 4.4. Không cắt phần lẻ sớm

Không nên:

- Làm tròn lãi suất xuống hai chữ số trước khi tính.
- Làm tròn lãi từng ngày nếu hợp đồng quy định tính theo tổng kỳ.
- Làm tròn số gốc trung gian rồi tiếp tục dùng số đã làm tròn cho mọi phép tính nếu chưa có quy tắc.
- Làm tròn tỷ giá và số tiền quy đổi ở nhiều bước gây sai số kép.

Nên giữ độ chính xác tính toán đến mức được hệ thống/chính sách cho phép và chỉ làm tròn tại điểm xác định: ghi nhận lãi dồn tích, lập số tiền đến hạn, hạch toán hoặc thanh toán.

### 4.5. Quy tắc đối với số âm

Khi điều chỉnh hoặc hoàn tiền, chênh lệch có thể âm. Phải xác định cách làm tròn số âm nhất quán; không lấy trị tuyệt đối rồi làm tròn lên khiến khoản hoàn bị giảm bất lợi cho khách hàng.

## 5. Chênh lệch phát sinh ở đâu?

Phải xác định rõ cấp làm tròn:

1. **Theo ngày:** làm tròn lãi từng ngày trước khi cộng.
2. **Theo đoạn:** cộng lãi trong một khoảng có cùng dư nợ/lãi suất rồi làm tròn.
3. **Theo kỳ:** cộng lãi đủ kỳ rồi làm tròn một lần.
4. **Theo khoản vay:** cộng các kỳ hoặc thành phần rồi mới làm tròn tổng.
5. **Theo giao dịch thu:** làm tròn số tiền thực nhận và phân bổ vào nghĩa vụ.

Mỗi cấp có thể tạo kết quả khác nhau. Chính sách phải nêu điểm làm tròn cho từng thành phần và từng nghiệp vụ.

### 5.1. Ví dụ làm tròn lãi theo ngày và theo kỳ

Giả định dư nợ 1.000.000 VND, lãi suất 9%/năm, Actual/365, duy trì dư nợ trong 3 ngày:

~~~text
Lãi chính xác mỗi ngày
= 1.000.000 x 9% / 365
≈ 246,575342 VND

Lãi chính xác 3 ngày
= 246,575342 x 3
≈ 739,726027 VND
~~~

Nếu làm tròn mỗi ngày đến VND nguyên theo half-up:

~~~text
247 x 3 = 741 VND
~~~

Nếu cộng đủ 3 ngày rồi mới làm tròn:

~~~text
739,726027 -> 740 VND
~~~

Hai cách lệch 1 VND. Bên nào đúng phụ thuộc quy tắc tính lãi và hạch toán của sản phẩm. Không được chọn cách cho kết quả cao hơn chỉ vì thuận tiện.

### 5.2. Lãi dồn tích và lãi đến hạn

Hệ thống có thể dồn tích lãi hằng ngày với độ chính xác nội bộ, nhưng chỉ lập nghĩa vụ thu lãi khi đến kỳ. Nếu lãi dồn tích đã làm tròn mỗi ngày để hạch toán, cần có tài khoản/logic điều chỉnh chênh lệch để số lãi đến hạn khớp phương pháp tính lãi trong hợp đồng.

Không cộng lãi đã dồn tích với lãi tính lại toàn kỳ nếu hai số cùng phản ánh một nghĩa vụ; phải xác định phần đã ghi nhận và phần còn phải ghi nhận.

## 6. Phân bổ chênh lệch gốc trong lịch trả đều gốc

### 6.1. Nguyên tắc

Với phương thức trả gốc đều, gốc chính xác mỗi kỳ bằng dư nợ gốc ban đầu chia số kỳ. Nếu kết quả không chia hết theo đơn vị tiền, lịch có thể:

- Làm tròn các kỳ đầu theo quy tắc.
- Tính gốc kỳ cuối bằng dư nợ còn lại để tổng gốc khớp chính xác.

Kỳ cuối thường là kỳ cân bằng vì tại thời điểm đó đã biết toàn bộ gốc còn lại. Tuy nhiên, hợp đồng/sản phẩm có thể quy định cách phân bổ khác; phải thể hiện rõ trước khi khách ký.

### 6.2. Ví dụ: 100 triệu đồng, 3 kỳ

Giả định khoản vay 100.000.000 VND, trả gốc đều trong 3 tháng, đơn vị thu là VND nguyên:

~~~text
Gốc chính xác mỗi kỳ
= 100.000.000 / 3
= 33.333.333,333333... VND
~~~

Lịch làm tròn:

| Kỳ | Gốc tính chính xác | Gốc đến hạn | Dư nợ sau trả |
|---|---:|---:|---:|
| 1 | 33.333.333,333... | 33.333.333 | 66.666.667 |
| 2 | 33.333.333,333... | 33.333.333 | 33.333.334 |
| 3 | 33.333.333,333... | 33.333.334 | 0 |
| **Tổng** | **100.000.000** | **100.000.000** | |

Kỳ cuối được cộng thêm 1 VND để tất toán đúng gốc. Đây là điều chỉnh phần gốc, không phải thu thêm lãi.

### 6.3. Nếu làm tròn mỗi kỳ lên

Nếu cả ba kỳ đều làm tròn lên 33.333.334 VND, tổng gốc sẽ thành 100.000.002 VND, vượt gốc vay 2 VND. Không được thu tổng số này. Phải áp dụng quy tắc cân bằng để tổng gốc bằng đúng 100 triệu đồng.

### 6.4. Nếu kỳ cuối không đủ để cân bằng

Nếu lịch có kỳ cuối bị giới hạn bởi ngày đáo hạn, khoản trả cuối kỳ hoặc thỏa thuận thanh toán, hệ thống vẫn phải xác định được số gốc còn lại. Nếu phần dư lớn hơn sai số làm tròn dự kiến, cần chuyển kiểm tra vì có thể lịch đã bị sai số tiền, sai số kỳ hoặc bỏ sót giao dịch.

## 7. Phân bổ chênh lệch gốc trong lịch trả góp đều

### 7.1. Khoản trả định kỳ cố định

Với phương thức trả góp đều (annuity), số tiền kỳ trả được tính theo dư nợ, lãi suất và số kỳ. Phần trả mỗi kỳ gồm lãi trên dư nợ đầu kỳ và gốc được phân bổ từ khoản trả đó.

~~~text
Khoản trả đều lý thuyết
= P x r / (1 - (1 + r)^(-n))
~~~

Trong đó:

- P: dư nợ gốc tại thời điểm lập lịch.
- r: lãi suất mỗi kỳ theo quy ước sản phẩm.
- n: số kỳ trả.

Kết quả thường có phần lẻ. Nếu làm tròn khoản trả đều mỗi kỳ, tổng các khoản trả có thể lệch một vài đơn vị so với tổng gốc và lãi chính xác.

### 7.2. Cách cân bằng

Một cách quản lý phổ biến về mặt nghiệp vụ:

1. Tính khoản trả lý thuyết với độ chính xác đầy đủ.
2. Làm tròn khoản trả định kỳ theo đơn vị tiền.
3. Tính lãi từng kỳ trên dư nợ thực tế theo hợp đồng.
4. Xác định gốc kỳ đó bằng khoản trả đến hạn trừ lãi và các thành phần được phân bổ trước theo hợp đồng.
5. Tính dư nợ còn lại sau mỗi kỳ.
6. Tại kỳ cuối, xác định số gốc còn lại và điều chỉnh số tiền kỳ cuối để khoản vay về đúng 0, trong giới hạn chính sách.

Không mặc định kỳ cuối luôn bằng các kỳ trước. Kỳ cuối có thể cao hoặc thấp hơn một vài đơn vị tiền do chênh lệch làm tròn.

### 7.3. Không đưa chênh lệch vào lãi

Nếu khoản trả định kỳ được làm tròn, phần gốc có thể được xác định như số dư còn lại sau khi trừ lãi chính xác. Không được thay đổi lãi phải thu chỉ để giữ khoản trả bằng nhau nếu hợp đồng không quy định lãi là khoản cân bằng.

### 7.4. Khi kỳ cuối chênh lệch lớn

Nếu kỳ cuối khác đáng kể so với khoản trả chuẩn, phải kiểm tra:

- Lãi suất/kỳ tính lãi có đổi không.
- Có trả trước hạn hoặc trả thiếu không.
- Có giải ngân bổ sung không.
- Có thay đổi ngày giá trị không.
- Có phí hoặc khoản quá hạn được đưa vào lịch không.
- Có sai sót làm tròn ở nhiều kỳ trước không.

Không gắn nhãn mọi khoản chênh lệch kỳ cuối là “làm tròn” nếu nguyên nhân thực tế là biến động dư nợ hoặc lãi suất.

## 8. Phân bổ chênh lệch lãi vào kỳ nào?

### 8.1. Lãi được tính theo từng kỳ

Thông thường, lãi đến hạn của mỗi kỳ được tính từ dư nợ thực tế, lãi suất và số ngày của chính kỳ đó. Phần lẻ được làm tròn tại điểm thu/ghi nhận theo quy tắc đã định. Chênh lệch do làm tròn lãi của kỳ này không tự động chuyển sang kỳ sau nếu kỳ này đã được xác lập nghĩa vụ.

Nếu chính sách cho phép điều chỉnh lãi lẻ vào kỳ cuối, phải nêu rõ cách tính và giới hạn. Không chuyển một khoản lãi thiếu của kỳ trước sang kỳ sau mà không có căn cứ hợp đồng.

### 8.2. Lãi tính theo ngày rồi cộng

Nếu hệ thống dồn tích lãi từng ngày:

- Giữ số lẻ ở độ chính xác nội bộ.
- Cộng lãi trong kỳ.
- Làm tròn số tiền lãi đến hạn theo quy tắc.
- Đối chiếu lãi dồn tích đã hạch toán với lãi đến hạn.
- Ghi nhận chênh lệch kỹ thuật nếu có.

Nếu quy tắc kế toán yêu cầu ghi nhận dồn tích từng ngày ở đơn vị tiền nhỏ nhất, cần cơ chế điều chỉnh để không làm tăng/giảm nghĩa vụ khách ngoài hợp đồng.

### 8.3. Kỳ cuối là kỳ cân bằng gốc, không phải nơi tùy ý dồn lãi

Kỳ cuối thường dùng để cân bằng phần gốc còn lại sau các kỳ trước. Lãi kỳ cuối vẫn phải tính theo dư nợ và số ngày thực tế của kỳ cuối. Không cộng mọi phần lẻ lãi của các kỳ trước vào lãi kỳ cuối nếu điều đó làm sai số lãi theo hợp đồng.

### 8.4. Khoản trả trước hạn

Khi khách trả trước hạn, ngân hàng tính lãi đến ngày hiệu lực thanh toán theo hợp đồng. Lịch mới được tạo từ dư nợ còn lại. Chênh lệch làm tròn của lịch cũ không được giữ nguyên máy móc nếu khoản vay đã được tái lập; cần đối chiếu số đã thu và nghĩa vụ thực tế đến ngày điều chỉnh.

## 9. Phân bổ chênh lệch giữa gốc, lãi và phí

### 9.1. Tách thành phần

Một kỳ có thể gồm:

| Thành phần | Cơ sở tính | Cách xử lý chênh lệch |
|---|---|---|
| Gốc | Phương thức trả gốc và dư nợ còn lại | Cân bằng tổng gốc, thường điều chỉnh kỳ cuối theo chính sách |
| Lãi | Dư nợ tính lãi, lãi suất, số ngày | Làm tròn theo kỳ/điểm thu quy định; không tự cộng vào gốc |
| Phí | Biểu phí và sự kiện phát sinh | Làm tròn theo quy tắc của từng phí |
| Thuế | Cơ sở tính thuế và quy định thuế | Tính/làm tròn theo quy định áp dụng |
| Tổng kỳ | Tổng các thành phần đến hạn | Phải khớp các dòng chi tiết sau khi áp dụng quy tắc tổng |

### 9.2. Quy tắc phân bổ tiền khách thực trả

Khi khách nộp tiền, ngân hàng phân bổ theo thứ tự trong hợp đồng/chính sách, ví dụ phí đến hạn, lãi đến hạn, gốc đến hạn hoặc thứ tự khác được thỏa thuận. Không được tự thay đổi thứ tự để hấp thụ chênh lệch làm tròn.

Nếu khách trả đúng tổng số tiền hiển thị nhưng do các thành phần được tính/làm tròn khác nhau mà còn thiếu 1 VND ở một thành phần, hệ thống cần áp dụng quy tắc đã công bố: ghi nhận khoản phải thu còn lại, điều chỉnh thành phần được phép hoặc xử lý sai lệch kỹ thuật trong ngưỡng. Không tự đánh dấu tất toán nếu vẫn còn nghĩa vụ theo hợp đồng.

### 9.3. Tiền trả thừa

Nếu khách trả cao hơn số đến hạn do làm tròn:

- Xác định phần thừa là trả gốc trước hạn, tiền chờ phân bổ hay khoản phải trả khách hàng.
- Kiểm tra khách có yêu cầu trả trước hạn hay không.
- Áp dụng phí trả trước hạn nếu hợp đồng quy định và khách đã được thông báo.
- Không tự ghi nhận phần thừa là phí/lãi.
- Thông báo cách xử lý và số dư sau phân bổ.

### 9.4. Tiền trả thiếu

Nếu khách trả thiếu một vài đơn vị tiền:

- Kiểm tra nguyên nhân từ làm tròn hiển thị hay số tiền thực nhận.
- Xác định thiếu ở gốc, lãi hay phí.
- Áp dụng thứ tự phân bổ và quy tắc thu nợ.
- Xác định có phát sinh quá hạn hay không theo hợp đồng và chính sách.
- Không tự miễn phần thiếu chỉ vì số tiền nhỏ, trừ khi có quy định ngưỡng xử lý.

## 10. Lịch trả nợ có kỳ đầu/cuối không tròn tháng

### 10.1. Kỳ đầu lẻ ngày

Nếu giải ngân giữa tháng và kỳ trả đầu tiên đến vào ngày cố định, kỳ đầu có thể dài/ngắn hơn kỳ chuẩn. Lãi kỳ đầu phải tính theo số ngày thực tế hoặc quy tắc đã thỏa thuận; không lấy lãi trung bình tháng rồi phân bổ phần lẻ vào gốc.

### 10.2. Kỳ cuối lẻ ngày

Kỳ cuối có thể ngắn hơn một tháng do ngày đáo hạn, ngày nghỉ hoặc điều chỉnh lịch. Lãi kỳ cuối phải dựa trên số ngày thực tế/định nghĩa kỳ. Chênh lệch gốc do làm tròn được cân bằng riêng.

### 10.3. Ngày nghỉ và ngày làm việc

Nếu ngày đến hạn rơi vào ngày nghỉ, hợp đồng có thể quy định chuyển ngày thanh toán sang ngày làm việc tiếp theo/trước đó. Việc chuyển ngày có thể làm thay đổi số ngày tính lãi và tổng lãi kỳ. Phải phân biệt:

- Ngày lịch theo hợp đồng.
- Ngày đến hạn điều chỉnh do ngày nghỉ.
- Ngày khách thực thanh toán.
- Ngày giá trị của khoản thanh toán.

Không coi chênh lệch lãi do kéo dài kỳ vì ngày nghỉ là sai số làm tròn.

## 11. Thay đổi lịch trả nợ và cách xử lý chênh lệch cũ

### 11.1. Trả trước hạn một phần

Khi khách trả trước một phần gốc:

- Xác định ngày giá trị và số tiền gốc được phân bổ.
- Tính lại dư nợ còn lại.
- Lập lịch mới theo phương thức được duyệt.
- Xác định số tiền đã thu ở các kỳ trước và phần lẻ đã phân bổ.
- Không mang chênh lệch chưa phát sinh của lịch cũ sang lịch mới.

### 11.2. Cơ cấu/gia hạn khoản vay

Khi thay đổi kỳ hạn, lịch gốc/lãi hoặc lãi suất:

- Chốt số dư gốc tại ngày hiệu lực.
- Chốt lãi/phí đến ngày đó.
- Xử lý khoản quá hạn và tiền đã thu.
- Tính lịch mới từ số dư và điều kiện mới.
- Ghi nhận chênh lệch giữa lịch cũ và lịch mới thành khoản điều chỉnh riêng nếu có căn cứ.

Không dùng làm tròn để che khoản lãi/phí được miễn, giảm hoặc cơ cấu.

### 11.3. Thay đổi lãi suất

Nếu lãi suất thay đổi, tính lại lãi theo các đoạn ngày và lãi suất tương ứng. Phần chênh lệch không phải lúc nào cũng là sai số làm tròn; cần tách biến động lãi suất khỏi phần làm tròn.

### 11.4. Tất toán trước hạn

Khi tất toán, ngân hàng xác định:

- Dư nợ gốc còn lại chính xác.
- Lãi đến ngày giá trị tất toán.
- Phí trả trước hạn (nếu có).
- Phí/chi phí khác còn phải thu.
- Tiền đã nhận và các khoản đang chờ.
- Chênh lệch làm tròn đã được phân bổ ở các kỳ trước.

Không yêu cầu khách trả thêm phần gốc lẻ đã được làm tròn vượt tổng gốc ban đầu. Không xóa số dư lãi/phí hợp lệ chỉ vì dư nợ gốc đã về 0.

## 12. Ví dụ tổng hợp: lịch gốc đều và lãi theo dư nợ

### 12.1. Dữ kiện

Khoản vay giả định:

| Thuộc tính | Giá trị |
|---|---:|
| Gốc ban đầu | 100.000.000 VND |
| Số kỳ | 3 tháng |
| Phương thức | Gốc đều |
| Lãi suất | 9%/năm |
| Lãi mỗi tháng | 9% / 12 = 0,75% |
| Đơn vị thanh toán | VND nguyên |
| Quy tắc làm tròn | Half-up đến VND nguyên |
| Phí | Không có |

Giả định mỗi kỳ đúng một tháng, không có ngày lẻ, không trả trước hạn và lãi tính trên dư nợ đầu kỳ.

### 12.2. Gốc đến hạn

Gốc chính xác mỗi kỳ là 33.333.333,333... VND. Áp dụng cân bằng ở kỳ cuối:

- Kỳ 1: 33.333.333 VND.
- Kỳ 2: 33.333.333 VND.
- Kỳ 3: 33.333.334 VND.

Tổng gốc đúng bằng 100.000.000 VND.

### 12.3. Lãi đến hạn

| Kỳ | Dư nợ đầu kỳ | Lãi chính xác (0,75%) | Lãi làm tròn |
|---|---:|---:|---:|
| 1 | 100.000.000 | 750.000,000 | 750.000 |
| 2 | 66.666.667 | 500.000,0025 | 500.000 |
| 3 | 33.333.334 | 250.000,005 | 250.000 |
| **Tổng** | | **1.500.000,0075** | **1.500.000** |

### 12.4. Lịch trả

| Kỳ | Gốc | Lãi | Tổng kỳ trả | Dư nợ sau trả |
|---|---:|---:|---:|---:|
| 1 | 33.333.333 | 750.000 | 34.083.333 | 66.666.667 |
| 2 | 33.333.333 | 500.000 | 33.833.333 | 33.333.334 |
| 3 | 33.333.334 | 250.000 | 33.583.334 | 0 |
| **Tổng** | **100.000.000** | **1.500.000** | **101.500.000** | |

Chênh lệch gốc 1 VND được phân bổ vào kỳ 3. Không đưa 1 VND đó vào lãi. Tổng gốc sau ba kỳ bằng đúng gốc ban đầu.

## 13. Ví dụ tổng hợp: làm tròn khoản trả đều

### 13.1. Dữ kiện

Giả định:

- Gốc ban đầu 120.000.000 VND.
- 12 kỳ trả hằng tháng.
- Lãi suất 12%/năm, tương ứng 1%/tháng.
- Phương thức trả góp đều.
- Thanh toán bằng VND nguyên.

Khoản trả lý thuyết:

~~~text
A = P x r / (1 - (1 + r)^(-n))

P = 120.000.000
r = 0,01
n = 12
~~~

Hệ thống tính A với độ chính xác đầy đủ, sau đó làm tròn số tiền kỳ theo quy tắc. Mỗi kỳ:

~~~text
Lãi kỳ = Dư nợ đầu kỳ x 1%
Gốc kỳ = Khoản trả đến hạn - Lãi kỳ
Dư nợ cuối kỳ = Dư nợ đầu kỳ - Gốc kỳ
~~~

Khoản trả lý thuyết:

~~~text
A = 120.000.000 x 0,01 / (1 - 1,01^(-12))
≈ 10.661.854,6414 VND
~~~

Làm tròn khoản trả chuẩn thành 10.661.855 VND. Giả định lãi từng kỳ được làm tròn đến VND nguyên theo half-up, 11 kỳ đầu dùng khoản trả chuẩn; kỳ 12 thu phần gốc còn lại và lãi kỳ cuối:

| Kỳ | Dư nợ đầu kỳ | Lãi đến hạn | Gốc đến hạn | Tổng kỳ trả | Dư nợ sau trả |
|---|---:|---:|---:|---:|---:|
| 1 | 120.000.000 | 1.200.000 | 9.461.855 | 10.661.855 | 110.538.145 |
| 2 | 110.538.145 | 1.105.381 | 9.556.474 | 10.661.855 | 100.981.671 |
| 3 | 100.981.671 | 1.009.817 | 9.652.038 | 10.661.855 | 91.329.633 |
| 4 | 91.329.633 | 913.296 | 9.748.559 | 10.661.855 | 81.581.074 |
| 5 | 81.581.074 | 815.811 | 9.846.044 | 10.661.855 | 71.735.030 |
| 6 | 71.735.030 | 717.350 | 9.944.505 | 10.661.855 | 61.790.525 |
| 7 | 61.790.525 | 617.905 | 10.043.950 | 10.661.855 | 51.746.575 |
| 8 | 51.746.575 | 517.466 | 10.144.389 | 10.661.855 | 41.602.186 |
| 9 | 41.602.186 | 416.022 | 10.245.833 | 10.661.855 | 31.356.353 |
| 10 | 31.356.353 | 313.564 | 10.348.291 | 10.661.855 | 21.008.062 |
| 11 | 21.008.062 | 210.081 | 10.451.774 | 10.661.855 | 10.556.288 |
| 12 | 10.556.288 | 105.563 | 10.556.288 | 10.661.851 | 0 |
| **Tổng** | | **7.942.256** | **120.000.000** | **127.942.256** | |

Kỳ cuối thấp hơn khoản trả chuẩn 4 VND vì dư nợ gốc còn lại và lãi kỳ cuối đã được tính riêng. Bảng là ví dụ theo giả định lãi 1% mỗi kỳ và làm tròn từng kỳ; cách làm tròn khác hoặc tính lãi theo ngày thực tế có thể cho kết quả khác.

### 13.2. Quy tắc kiểm tra

- Tổng gốc của 12 kỳ phải bằng đúng 120.000.000 VND.
- Lãi từng kỳ phải được tính trên dư nợ đầu kỳ thực tế.
- Tổng kỳ phải bằng gốc + lãi + phí/thuế (nếu có).
- Kỳ cuối được điều chỉnh để dư nợ gốc về 0.
- Nếu kỳ cuối chênh đáng kể so với khoản trả chuẩn, phải kiểm tra dữ liệu và lịch sử thay đổi, không tự coi là làm tròn.

## 14. Quy tắc phân bổ chênh lệch vào kỳ nào?

Không nên dùng một câu trả lời “luôn vào kỳ cuối” cho mọi khoản vay. Cần chọn quy tắc theo loại thành phần và sản phẩm:

| Thành phần/chênh lệch | Kỳ xử lý phù hợp | Điều kiện |
|---|---|---|
| Gốc chia không hết | Kỳ cuối hoặc kỳ cân bằng được chỉ định | Tổng gốc phải bằng dư nợ cần hoàn trả |
| Khoản trả đều bị làm tròn | Điều chỉnh kỳ cuối | Lãi từng kỳ vẫn tính đúng trên dư nợ |
| Lãi kỳ có phần lẻ | Chính kỳ đó tại điểm thu/ghi nhận | Theo quy tắc tính lãi và làm tròn |
| Sai lệch do làm tròn lãi từng ngày | Kỳ/đợt điều chỉnh được quy định | Không làm tăng nghĩa vụ ngoài hợp đồng |
| Phí theo sự kiện | Kỳ phát sinh phí hoặc thời điểm thu phí | Theo biểu phí/hợp đồng |
| Thuế trên phí | Cùng hóa đơn/kỳ của khoản phí | Theo quy tắc thuế |
| Tiền khách trả thừa | Phân bổ theo chỉ thị và quy tắc thu nợ | Không tự biến thành phí |
| Tiền khách trả thiếu | Ghi nhận phần còn thiếu theo thành phần | Áp dụng quy tắc quá hạn và miễn/giảm nếu có |
| Chênh lệch khi tái lập lịch | Tại ngày hiệu lực lịch mới, theo quyết định | Tách số đã thu và nghĩa vụ còn lại |

### 14.1. Nguyên tắc ưu tiên

1. Xác định chính xác nghĩa vụ gốc, lãi, phí và thuế.
2. Áp dụng quy tắc làm tròn cho từng thành phần.
3. Cân bằng tổng gốc bằng dư nợ gốc cần hoàn trả.
4. Cân bằng tổng kỳ theo tổng các thành phần đến hạn.
5. Đưa phần chênh lệch còn lại vào đúng thành phần và kỳ đã được quy định.
6. Nếu chênh lệch vượt ngưỡng làm tròn cho phép, chuyển kiểm tra thay vì tự phân bổ.

### 14.2. Kỳ đầu hay kỳ cuối?

Phân bổ vào kỳ đầu có thể làm khách trả thêm/ít ngay từ đầu và làm thay đổi số dư gốc tính lãi cho toàn bộ các kỳ sau. Phân bổ vào kỳ cuối thường dễ kiểm tra tổng gốc còn lại, nhưng không phù hợp nếu hợp đồng quy định kỳ đầu là kỳ cân bằng hoặc lịch có khoản trả cuối kỳ cố định.

Vì vậy, quyết định kỳ phân bổ phải được nêu trong chính sách sản phẩm và lịch trả nợ trước khi khách hàng chấp nhận.

### 14.3. Phân bổ theo tỷ trọng

Một số sản phẩm có thể phân bổ chênh lệch theo tỷ trọng giữa các kỳ hoặc giữa các thành phần. Nếu áp dụng, phải xác định công thức, thứ tự, đơn vị làm tròn và cách xử lý phần dư cuối cùng. Không chia phần lẻ tùy ý cho các kỳ vì khó tái lập.

## 15. Điều chỉnh khi trả trước hạn hoặc thay đổi số kỳ

### 15.1. Trả trước hạn một phần

Giả sử khách trả thêm 10 triệu đồng gốc giữa kỳ:

- Ghi nhận tiền thực nhận và ngày giá trị.
- Xác định khoản trả được phân bổ vào gốc.
- Tính dư nợ mới.
- Lập lịch mới theo phương thức được phê duyệt: giữ số tiền kỳ và rút ngắn kỳ hạn, hoặc giữ kỳ hạn và giảm số tiền kỳ.
- Tính lại lãi tương lai từ dư nợ mới.
- Xử lý phần lẻ của lịch cũ và lịch mới riêng.

Không cộng phần chênh lệch làm tròn của lịch cũ vào khoản trả trước hạn nếu nó đã được phản ánh trong số gốc thực tế.

### 15.2. Giữ số tiền kỳ, rút ngắn kỳ hạn

Khi giữ số tiền kỳ gần như cố định, số kỳ cuối có thể ngắn hơn hoặc kỳ cuối có khoản trả nhỏ hơn. Kỳ cuối phải được tính theo dư nợ còn lại và lãi thực tế.

### 15.3. Giữ kỳ hạn, giảm số tiền kỳ

Khi giữ ngày đáo hạn, ngân hàng tính lại khoản trả từng kỳ trên dư nợ mới. Khoản trả có thể có phần lẻ khác; tiếp tục áp dụng cùng quy tắc làm tròn và cân bằng kỳ cuối.

### 15.4. Cơ cấu khoản vay

Nếu cơ cấu làm thay đổi kỳ hạn/lãi suất, lập lịch mới từ dư nợ và điều kiện có hiệu lực. Không mang chênh lệch làm tròn chưa xác định của lịch cũ sang lịch mới. Phần đã thu và đã hạch toán phải được đối chiếu trước.

## 16. Tác động đến số dư, hạn mức và bút toán

### 16.1. Lập lịch không tự tạo bút toán thu tiền

Lập lịch trả nợ tạo nghĩa vụ đến hạn theo từng kỳ. Nó không tự ghi Nợ tài khoản khách hàng và không tự giảm dư nợ. Dư nợ gốc chỉ giảm khi khoản thanh toán được nhận và phân bổ/hạch toán vào gốc theo quy tắc.

### 16.2. Bút toán thu gốc

Ví dụ thu 33.333.333 VND gốc:

~~~text
Nợ  Tiền gửi thanh toán/tiền thanh toán khách hàng  33.333.333
Có  Cho vay khách hàng - dư nợ gốc                  33.333.333
~~~

### 16.3. Bút toán thu lãi

~~~text
Nợ  Tiền gửi thanh toán/tiền thanh toán khách hàng
Có  Lãi cho vay phải thu/thu nhập lãi
~~~

Tài khoản cụ thể phụ thuộc sơ đồ kế toán. Nếu khách nộp một khoản gộp, hệ thống phải tách theo thứ tự phân bổ, không ghi toàn bộ vào gốc.

### 16.4. Bút toán điều chỉnh chênh lệch

Nếu gốc kỳ cuối được điều chỉnh thêm 1 VND để cân bằng:

- Số gốc đến hạn kỳ cuối tăng 1 VND.
- Dư nợ gốc sau kỳ cuối về 0.
- Tổng gốc thu bằng gốc ban đầu.
- Không phát sinh bút toán tăng dư nợ mới chỉ vì lập lại lịch.

Nếu chênh lệch lãi do làm tròn, điều chỉnh ở tài khoản lãi phải thu/thu nhập lãi hoặc khoản phải trả/hoàn khách hàng theo chính sách; không ghi vào gốc nếu không có căn cứ.

### 16.5. Hạn mức quay vòng

Với hạn mức quay vòng, khoản gốc được thu có thể khôi phục hạn mức theo điều khoản. Phần chênh lệch lãi không làm tăng/giảm hạn mức gốc. Với khoản vay không quay vòng, trả gốc không tạo quyền rút lại.

## 17. Tiền khách trả không khớp số đến hạn do làm tròn

### 17.1. Khách trả đúng số tổng kỳ

Nếu khách trả đúng tổng kỳ trên thông báo, hệ thống phải phân bổ vào các thành phần theo quy tắc. Tổng số tiền phân bổ phải bằng số thực nhận. Nếu có chênh lệch một đơn vị do tổng dòng và tổng chi tiết không khớp, phải có logic xử lý được phê duyệt, không để phát sinh số dư âm hoặc khoản thu hai lần.

### 17.2. Khách trả thiếu một đơn vị

Nếu số đến hạn là 34.083.333 VND nhưng khách trả 34.083.332 VND:

- Xác định phần thiếu 1 VND thuộc gốc/lãi/phí theo thứ tự phân bổ.
- Cập nhật số còn phải thu.
- Xác định trạng thái quá hạn theo điều khoản và ngưỡng chính sách.
- Không tự bỏ qua khoản thiếu nếu không có quy định miễn/ghi giảm.

### 17.3. Khách trả thừa một đơn vị

Nếu khách trả 34.083.334 VND:

- Xác định 1 VND thừa được phân bổ vào gốc, khoản trả trước hay tiền chờ phân bổ.
- Cập nhật dư nợ gốc nếu khoản thừa được chấp nhận trả gốc.
- Không ghi nhận 1 VND thành phí.
- Nếu cần hoàn tiền, ghi nhận khoản phải trả khách hàng và thực hiện theo quy trình.

### 17.4. Khách trả theo số tiền trên lịch cũ

Nếu lịch đã được điều chỉnh sau khi phát hành thông báo, cần xác định khách đã nhận phiên bản nào. Không thu thêm hoặc hoàn tiền chỉ dựa trên lịch mới mà không đối chiếu thời điểm thông báo, ngày hiệu lực và giao dịch khách đã thực hiện.

## 18. Ngoại lệ nghiệp vụ

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Gốc chia không hết cho số kỳ | Tổng gốc lệch dư nợ ban đầu | Cân bằng phần gốc ở kỳ được quy định, thường là kỳ cuối |
| Làm tròn mọi kỳ lên | Thu vượt tổng gốc | Kiểm tra tổng và điều chỉnh kỳ cân bằng |
| Làm tròn mọi kỳ xuống | Còn dư gốc khi đến hạn cuối | Tính gốc kỳ cuối từ dư nợ còn lại |
| Lãi làm tròn từng ngày | Sai lệch cộng dồn so với tính cuối kỳ | Dùng đúng điểm làm tròn trong hợp đồng/chính sách |
| Kỳ đầu lẻ ngày | Lãi kỳ đầu không bằng kỳ chuẩn | Tính theo ngày thực tế/quy ước, không dồn tùy tiện vào gốc |
| Ngày đến hạn rơi vào ngày nghỉ | Số ngày tính lãi thay đổi | Áp dụng quy tắc ngày làm việc và ngày giá trị |
| Lãi suất đổi giữa kỳ | Nhầm chênh lệch lãi suất với làm tròn | Chia kỳ theo ngày hiệu lực lãi suất |
| Trả trước hạn | Lịch cũ không còn phù hợp | Chốt số dư và tạo lịch mới từ ngày hiệu lực |
| Tái cơ cấu | Chênh lệch lịch cũ bị mang sang lịch mới | Đối chiếu phần đã thu và lập lịch mới riêng |
| Thu thiếu một đơn vị | Số dư còn lại hoặc trạng thái quá hạn sai | Phân bổ theo thành phần và quy tắc miễn/thu |
| Thu thừa một đơn vị | Ghi nhận thừa gốc/phí | Phân loại trả trước, tiền chờ hoặc hoàn |
| Kỳ cuối âm | Lịch đã thu vượt nghĩa vụ | Dừng tất toán tự động và đối soát lịch |
| Kỳ cuối lớn bất thường | Sai dữ liệu hoặc sai công thức | Điều tra trước khi phát hành thông báo |
| Sai đơn vị tiền | Làm tròn sai số chữ số thập phân | Dùng cấu hình đơn vị tiền đúng |
| Hai hệ thống khác phương pháp | Lịch và số thu không khớp | Chuẩn hóa quy tắc và phiên bản làm tròn |
| Lập lịch lại nhiều lần | Chênh lệch cũ bị cộng lặp | Quản lý phiên bản, chỉ một lịch hiệu lực |
| Retry cùng yêu cầu thu nợ | Thu tiền hoặc giảm gốc hai lần | Tra cứu mã gốc, trả trạng thái đã xử lý |
| Hai kỳ trả độc lập cùng số tiền | Nhầm là giao dịch trùng | Dựa trên mã kỳ/mã nghĩa vụ và mã thanh toán riêng |
| Thanh toán đang clearing | Giảm gốc trước khi tiền về | Chờ xác nhận và áp dụng ngày giá trị |
| Hạch toán thu một phần | Phân bổ toàn bộ số tiền vào gốc | Phân bổ theo thứ tự gốc/lãi/phí |

## 19. Retry cùng kỳ trả và hai kỳ trả độc lập

### 19.1. Một khoản thanh toán bị gửi lại

Khách hàng thanh toán kỳ 1 với mã PAY-001. Ngân hàng đã ghi nhận khoản tiền và phân bổ vào gốc/lãi, nhưng kênh trả kết quả bị timeout. Kênh gửi lại cùng mã PAY-001 và cùng số tiền.

Đây là retry:

- Tra cứu PAY-001 và mã nghĩa vụ kỳ 1.
- Trả trạng thái giao dịch gốc.
- Không thu tiền lần hai.
- Không giảm gốc/lãi lần hai.
- Không đánh dấu kỳ 1 đã thanh toán hai lần.
- Không tự động chuyển khoản thừa sang kỳ 2.

### 19.2. Hai kỳ trả độc lập có cùng số tiền

Khách hàng có kỳ 1 và kỳ 2 cùng số tiền 10.000.000 VND. Hai khoản có mã nghĩa vụ/kỳ và mã thanh toán riêng. Đây là hai khoản thanh toán độc lập:

- Mỗi khoản được đối chiếu với đúng kỳ.
- Mỗi khoản được phân bổ gốc/lãi/phí theo lịch tương ứng.
- Cả hai có thể cùng làm giảm dư nợ theo phần gốc của từng kỳ.
- Không gộp thành một giao dịch chỉ vì số tiền bằng nhau.

### 19.3. Cùng mã nhưng khác số tiền

Nếu PAY-001 được gửi lại với số tiền khác số tiền gốc, hệ thống phải phát hiện xung đột dữ liệu. Không sửa nội dung giao dịch đã nhận; yêu cầu khách tạo lệnh mới hoặc chuyển kiểm tra theo quy trình.

### 19.4. Lập lại lịch trả nợ

Nếu cùng một yêu cầu tạo lịch trả nợ bị gửi lại do timeout:

- Tra cứu mã yêu cầu lập lịch.
- Nếu lịch đã được tạo, trả lại đúng phiên bản lịch gốc.
- Không tạo thêm một bộ nghĩa vụ đến hạn.
- Không cộng phần chênh lệch làm tròn lần thứ hai.

Nếu khách được duyệt thay đổi lịch, đó là một phiên bản lịch mới có mã, ngày hiệu lực và phê duyệt riêng.

## 20. Giao dịch chưa rõ kết quả và xử lý timeout

### 20.1. Timeout khi lập lịch

Nếu hệ thống đã tạo lịch nhưng phản hồi bị timeout:

- Tra cứu mã yêu cầu lập lịch.
- Kiểm tra số kỳ, tổng gốc, tổng lãi, phiên bản và trạng thái phát hành.
- Nếu lịch đã tồn tại, trả kết quả cũ.
- Nếu chưa tồn tại, chỉ tạo lại theo cùng mã và cơ chế kiểm soát.
- Không tạo hai bộ nghĩa vụ cho cùng một khoản vay.

### 20.2. Timeout khi thu nợ

Nếu khách gửi thanh toán nhưng chưa có kết quả:

- Tra cứu mã thanh toán và mã kỳ trả.
- Kiểm tra tài khoản nguồn đã bị ghi Nợ chưa.
- Kiểm tra clearing/settlement và bút toán thu nợ.
- Không gửi lại lệnh thu với mã mới khi chưa biết lệnh gốc đã thành công hay chưa.
- Chỉ phân bổ và giảm dư nợ khi tiền được xác nhận theo quy tắc.

### 20.3. Chênh lệch đang chờ đối soát

Nếu hệ thống thu nợ nhận số tiền khác số đến hạn một đơn vị do làm tròn:

- Giữ lại số tiền thực nhận.
- Xác định chênh lệch theo gốc/lãi/phí.
- Áp dụng quy tắc xử lý sai lệch đã được phê duyệt.
- Không tự sửa số tiền thực nhận hoặc ghi thêm bút toán cân bằng không có căn cứ.

## 21. Tải cao, độ trễ và tính đúng của lịch trả nợ

Khi ngân hàng tạo lịch hàng loạt, chạy thu nợ tự động hoặc xử lý nhiều khoản thanh toán cùng lúc, chênh lệch làm tròn có thể bị nhân lên trên số lượng lớn khoản vay. Cần theo dõi cả hiệu năng và tính đúng của tổng gốc/lãi.

### 21.1. Chỉ số độ trễ

Theo dõi:

- Thời gian tính lịch ban đầu.
- Thời gian tính lại sau thay đổi gốc/lãi suất.
- Thời gian tạo và phát hành thông báo kỳ trả.
- Thời gian phân bổ khoản thanh toán.
- Thời gian cập nhật dư nợ và trạng thái kỳ.
- Thời gian đối soát chênh lệch làm tròn.
- Thời gian xử lý retry và giao dịch chưa rõ kết quả.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ lịch phải tính lại, số lượng kỳ có chênh lệch vượt ngưỡng và tuổi hàng đợi đối soát theo sản phẩm/kênh/chi nhánh. SLA cụ thể do ngân hàng xác định; ví dụ minh họa p95 tính lịch một khoản vay đơn giản dưới 2 giây và p95 cập nhật trạng thái thu nợ sau hạch toán dưới 5 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

### 21.2. Kiểm tra tổng gốc khi chạy hàng loạt

Với mỗi khoản vay:

~~~text
Tổng gốc các kỳ còn phải trả
+ Tổng gốc đã thu
= Gốc cần hoàn trả theo dư nợ/khế ước
~~~

Đối chiếu theo số dư và các sự kiện hiệu lực. Không chỉ cộng các dòng lịch hiển thị nếu lịch có phiên bản cũ, kỳ đã thanh toán hoặc điều chỉnh.

### 21.3. Không lập lịch trùng

Một yêu cầu tạo lịch có mã duy nhất. Nếu hai tiến trình cùng xử lý một khoản vay:

- Một lịch hiệu lực được tạo cho cùng phiên bản điều kiện.
- Tiến trình còn lại phải đọc lại lịch đã tạo.
- Không tạo thêm nghĩa vụ đến hạn.
- Không cộng thêm chênh lệch làm tròn vào kỳ cuối lần thứ hai.

### 21.4. Nhiều khoản thanh toán đồng thời

Nếu hai kênh cùng gửi khoản thanh toán cho một kỳ:

- Retry cùng mã phải trả trạng thái gốc.
- Hai mã khác nhau phải được kiểm tra là hai chỉ thị thanh toán độc lập hay một chỉ thị bị gửi trùng.
- Tổng tiền thực nhận không được phân bổ vượt số nghĩa vụ còn phải thu.
- Tiền thừa phải được phân loại, không tự ghi thành phí hoặc lãi.

### 21.5. Nhất quán giữa các hệ thống

Core loan, hệ thống lập lịch, thu nợ, tài khoản thanh toán và sổ kế toán phải dùng cùng phiên bản lịch và quy tắc làm tròn. Nếu lịch mới đã phát hành nhưng hệ thống thu nợ còn dùng lịch cũ, phải ngăn thu sai và đưa khoản vay vào trạng thái đồng bộ/chờ xử lý.

## 22. Đối soát cuối ngày

Đối soát theo khoản vay, phiên bản lịch, kỳ trả và mã thanh toán:

- Gốc ban đầu và tổng gốc theo lịch.
- Gốc đã thu và gốc còn lại.
- Lãi tính chính xác và lãi đến hạn đã làm tròn.
- Phí/thuế và quy tắc làm tròn riêng.
- Tổng kỳ trả và tổng các dòng thành phần.
- Chênh lệch gốc/lãi/phí được phân bổ.
- Kỳ cuối và dư nợ sau kỳ cuối.
- Số tiền thực nhận, số tiền đã phân bổ và tiền thừa/thiếu.
- Mã giao dịch thanh toán, mã bút toán và trạng thái clearing.
- Phiên bản lịch cũ/mới và phê duyệt thay đổi.
- Lãi dồn tích, lãi phải thu và trạng thái quá hạn.

Các ngoại lệ cần theo dõi:

- Tổng gốc theo lịch khác dư nợ gốc cần hoàn trả.
- Kỳ cuối còn dư gốc sau khi lịch đã kết thúc.
- Kỳ cuối âm hoặc khoản trả vượt nghĩa vụ.
- Tổng kỳ không bằng tổng các thành phần hiển thị.
- Lãi dồn tích khác lãi đến hạn ngoài ngưỡng cho phép.
- Hai phiên bản lịch cùng được dùng để thu.
- Một mã thanh toán được phân bổ nhiều lần.
- Hai kỳ độc lập bị gộp do cùng số tiền.
- Tiền đang clearing nhưng đã giảm dư nợ.
- Chênh lệch làm tròn bị cộng lặp sau khi lập lại lịch.

Mỗi ngoại lệ cần có mã khoản vay, mã kỳ, phiên bản lịch, số tiền, đồng tiền, nguyên nhân, người xử lý và thời hạn. Không sửa thủ công kỳ cuối để làm dư nợ về 0 khi chưa xác định nguồn sai lệch.

## 23. Mẫu bảng kiểm soát chênh lệch làm tròn

| Trường | Nội dung |
|---|---|
| Loan ID | Mã khoản vay |
| Schedule Version | Phiên bản lịch trả nợ |
| Installment No. | Số kỳ |
| Due Date | Ngày đến hạn |
| Currency | Đồng tiền |
| Principal Exact | Gốc tính toán đầy đủ |
| Principal Due | Gốc đến hạn sau làm tròn |
| Interest Exact | Lãi tính toán đầy đủ |
| Interest Due | Lãi đến hạn sau làm tròn |
| Fee/Tax Exact | Phí/thuế tính toán đầy đủ |
| Fee/Tax Due | Phí/thuế đến hạn sau làm tròn |
| Installment Total | Tổng kỳ trả |
| Rounding Rule | Quy tắc làm tròn và đơn vị tiền |
| Rounding Difference | Chênh lệch theo thành phần |
| Allocation Period | Kỳ được phân bổ chênh lệch |
| Principal Outstanding | Dư nợ sau kỳ |
| Actual Paid | Số tiền thực nhận |
| Allocated Amount | Số tiền đã phân bổ |
| Unallocated/Shortfall | Tiền thừa hoặc thiếu |
| Status | Chưa đến hạn, đến hạn, đã thu, chờ, điều chỉnh |
| Reference | Mã giao dịch, bút toán và phê duyệt |

Mẫu kiểm soát cần giữ giá trị tính toán đầy đủ và giá trị đến hạn đã làm tròn. Nếu chỉ lưu giá trị đã làm tròn, ngân hàng khó tái lập nguyên nhân chênh lệch hoặc tính lại khi thay đổi lịch.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc làm tròn và phân bổ chênh lệch trong lịch trả nợ. Đơn vị tiền, quy tắc làm tròn, phương thức trả gốc và điểm phân bổ phải theo hợp đồng/sản phẩm.

### 24.1. Độ chính xác và quy tắc làm tròn

1. **Đơn vị tiền:** Số chữ số thập phân/đơn vị thu được cấu hình đúng theo đồng tiền.
2. **Độ chính xác trung gian:** Giá trị tính toán đầy đủ được giữ đến điểm làm tròn quy định.
3. **Phương pháp:** Half-up, half-even, lên/xuống hoặc phương pháp khác được xác định.
4. **Số âm:** Quy tắc làm tròn khi điều chỉnh/hoàn tiền nhất quán.
5. **Điểm làm tròn:** Theo ngày, đoạn, kỳ, khoản vay hay giao dịch thu được xác định riêng.
6. **Lãi suất:** Không làm tròn lãi suất quá sớm làm sai kết quả.
7. **Ngày tính lãi:** Cơ sở ngày và quy ước ngày đầu/cuối được giữ đúng.
8. **Đơn vị hiển thị:** Màn hình, thông báo và số tiền hạch toán không mâu thuẫn.

### 24.2. Gốc và lãi

9. **Tổng gốc:** Tổng gốc các kỳ bằng đúng dư nợ gốc cần hoàn trả.
10. **Gốc kỳ cuối:** Phần dư do chia lẻ được cân bằng đúng kỳ theo chính sách.
11. **Không thu vượt gốc:** Làm tròn nhiều kỳ không làm tổng gốc vượt dư nợ ban đầu.
12. **Không dư gốc giả:** Kỳ cuối không để lại vài đơn vị tiền do sai số đã biết.
13. **Lãi theo dư nợ:** Lãi từng kỳ tính trên số dư gốc có hiệu lực.
14. **Lãi theo kỳ:** Lãi đến hạn được làm tròn theo quy tắc, không tự chuyển chênh lệch sang kỳ khác.
15. **Lãi dồn tích:** Phần lẻ dồn tích và lãi đến hạn được đối chiếu.
16. **Lãi suất thay đổi:** Chia kỳ theo ngày hiệu lực lãi suất và tính đúng từng đoạn.

### 24.3. Tổng kỳ và phân bổ

17. **Tổng thành phần:** Tổng kỳ bằng tổng gốc, lãi, phí, thuế và điều chỉnh.
18. **Thứ tự phân bổ:** Tiền thực nhận được phân bổ theo hợp đồng/chính sách.
19. **Không nhập nhằng:** Chênh lệch gốc không bị ghi vào lãi/phí và ngược lại.
20. **Phí/thuế:** Mỗi loại có quy tắc tính và làm tròn riêng.
21. **Tiền thiếu:** Phần thiếu được ghi nhận theo đúng thành phần và trạng thái.
22. **Tiền thừa:** Phần thừa được phân loại trả gốc trước hạn/tiền chờ/hoàn khách theo quy tắc.
23. **Kỳ cuối:** Kỳ cuối được tính từ dư nợ còn lại và lãi kỳ cuối thực tế.
24. **Sai lệch lớn:** Chênh lệch vượt ngưỡng làm tròn chuyển kiểm tra, không tự cân bằng.

### 24.4. Thay đổi lịch và bút toán

25. **Trả trước hạn:** Lịch mới bắt đầu từ dư nợ và ngày giá trị hợp lệ.
26. **Tái cơ cấu:** Chênh lệch lịch cũ và lịch mới được đối chiếu riêng.
27. **Tất toán:** Số gốc, lãi, phí và khoản chờ được tính đúng tại ngày tất toán.
28. **Lập lịch:** Tạo lịch không tự ghi nhận thu tiền hoặc giảm dư nợ.
29. **Thu gốc:** Bút toán gốc giảm đúng số tiền thực nhận được phân bổ.
30. **Thu lãi:** Lãi được ghi nhận riêng theo sơ đồ kế toán.
31. **Hạn mức:** Hạn mức quay vòng chỉ được khôi phục theo điều khoản; phần lẻ lãi không thay đổi hạn mức gốc.

### 24.5. Retry, tải cao và đối soát

32. **Retry cùng lịch:** Gửi lại cùng yêu cầu không tạo thêm phiên bản/nghĩa vụ đến hạn.
33. **Retry thanh toán:** Cùng mã thanh toán không phân bổ tiền hai lần.
34. **Hai kỳ độc lập:** Hai kỳ cùng số tiền nhưng mã nghĩa vụ riêng được xử lý riêng.
35. **Timeout:** Giao dịch chưa rõ kết quả được tra cứu trước khi tạo lệnh mới.
36. **Độ trễ:** Có p50, p95, p99 cho lập lịch, tính lại, thu nợ và đồng bộ.
37. **Tính nhất quán:** Core loan, lịch trả, thu nợ, tài khoản và sổ kế toán dùng cùng phiên bản.
38. **Đối soát:** Tổng gốc, lãi, phí, tiền thực nhận và dư nợ sau kỳ cuối khớp.
39. **Ngoại lệ:** Kỳ cuối âm, dư gốc, chênh lệch lớn và lịch trùng được cảnh báo.
40. **Dấu vết:** Quy tắc, phiên bản, giá trị trước/sau, kỳ phân bổ, người phê duyệt và mã giao dịch được lưu.

## 25. Nguyên tắc vận hành xuyên suốt

Chênh lệch làm tròn phải được xử lý theo đúng thành phần đã tạo ra nó. Gốc chia không hết cần được cân bằng để tổng gốc bằng dư nợ phải hoàn trả; lãi phải được tính từ dư nợ, lãi suất và số ngày theo hợp đồng; phí và thuế được tính riêng. Kỳ cuối thường là nơi cân bằng phần gốc còn lại hoặc khoản trả đều đã làm tròn, nhưng không phải nơi tùy ý dồn mọi phần lẻ lãi/phí của các kỳ trước.

Hệ thống cần giữ độ chính xác tính toán, giá trị đến hạn đã làm tròn và số tiền thực nhận/hạch toán. Quy tắc làm tròn phải xác định phương pháp, đơn vị tiền, điểm làm tròn và kỳ phân bổ. Nếu khách trả thiếu/thừa, khoản tiền phải được phân loại và phân bổ theo hợp đồng; không tự biến chênh lệch thành phí hoặc miễn nghĩa vụ.

Khi trả trước hạn, thay đổi lãi suất hoặc cơ cấu khoản vay, phải chốt số dư và ngày giá trị, lập phiên bản lịch mới, đối chiếu phần đã thu và tránh cộng lặp chênh lệch của lịch cũ. Retry cùng mã không tạo thêm nghĩa vụ hay bút toán; hai kỳ trả độc lập được xử lý riêng dù số tiền giống nhau. Trong tải cao, các hệ thống phải dùng cùng phiên bản lịch và quy tắc làm tròn; đối soát cuối ngày phải chứng minh tổng gốc, lãi, phí, tiền thực nhận và dư nợ sau kỳ cuối khớp nhau.
