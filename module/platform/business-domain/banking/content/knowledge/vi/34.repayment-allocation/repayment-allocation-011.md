# Thực hành đối chiếu tiền đã thu với nghĩa vụ còn lại từng kỳ

## 1. Mục tiêu nghiệp vụ

Đối chiếu tiền đã thu với nghĩa vụ còn lại từng kỳ là việc xác định mỗi khoản tiền ngân hàng thực sự nhận được đã được phân bổ vào khoản vay, kỳ trả và thành phần nghĩa vụ nào; sau phân bổ, khách hàng còn nợ bao nhiêu gốc, lãi, phí và khoản quá hạn.

Một giao dịch thu nợ có thể liên quan đến nhiều thành phần:

- Gốc đến hạn của một hoặc nhiều kỳ.
- Lãi trong hạn đến ngày thu.
- Lãi quá hạn hoặc khoản lãi chậm trả theo hợp đồng/quy định áp dụng.
- Phí đến hạn.
- Thuế hoặc khoản thu khác nếu có căn cứ.
- Gốc trả trước hạn.
- Tiền thừa chưa có chỉ thị phân bổ.

Số tiền ngân hàng nhận được không mặc nhiên bằng số gốc giảm. Ví dụ khách nộp 1.000.000 đồng nhưng theo thứ tự phân bổ của hợp đồng, 100.000 đồng dùng trả phí và lãi, 900.000 đồng mới được phân bổ vào gốc. Dư nợ gốc chỉ giảm 900.000 đồng.

Ngược lại, số tiền đến hạn trên lịch trả nợ không phải bằng chứng rằng ngân hàng đã thu được tiền. Chỉ ghi nhận khoản thanh toán khi tiền có hiệu lực theo quy tắc của sản phẩm và giao dịch được xác nhận; lệnh chuyển tiền đang chờ hoặc bị timeout không tự làm giảm dư nợ.

Kết quả đối chiếu cần trả lời được:

1. Nghĩa vụ nào đã đến hạn tại ngày giá trị thu tiền?
2. Tiền thực nhận là bao nhiêu, bằng đồng tiền nào và thuộc khách hàng/khoản vay nào?
3. Thứ tự phân bổ nào được áp dụng và căn cứ ở đâu?
4. Bao nhiêu tiền được phân bổ vào gốc, lãi, phí và từng kỳ?
5. Nghĩa vụ nào đã trả đủ, trả một phần, còn thiếu hoặc quá hạn?
6. Có tiền thừa chưa phân bổ, tiền đang chờ hoặc giao dịch đã bị hoàn/trả lại không?
7. Dư nợ gốc, lãi phải thu, phí phải thu, hạn mức và lịch kỳ sau thay đổi thế nào?

Nội dung tập trung vào nghiệp vụ thu nợ và phân bổ tiền theo kỳ. Thứ tự ưu tiên giữa phí, lãi, gốc và các khoản quá hạn phải theo hợp đồng, quy định áp dụng và chính sách sản phẩm. Các thứ tự trong ví dụ chỉ là giả định để thực hành, không phải thứ tự chung cho mọi ngân hàng.

## 2. Phân biệt nghĩa vụ, khoản thu và phân bổ

Ba lớp dữ liệu phải được quản lý riêng:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Nghĩa vụ đến hạn | Số tiền khách phải trả theo hợp đồng/lịch tại một ngày | Kỳ 1 gồm 1 triệu gốc, 100 nghìn lãi, 20 nghìn phí |
| Tiền đã thu | Số tiền ngân hàng đã nhận có hiệu lực | Khách chuyển 1,2 triệu, tiền đã quyết toán |
| Phân bổ thu nợ | Phần tiền đã được ghi nhận thanh toán cho từng nghĩa vụ | 1 triệu gốc, 100 nghìn lãi, 20 nghìn phí, 80 nghìn còn dư |

Không đồng nhất:

- **Lệnh thanh toán:** chỉ thị khách hàng gửi tiền.
- **Tiền đã nhận:** tiền đã đến/được xác nhận theo quy tắc thanh toán.
- **Tiền chờ phân bổ:** tiền đã nhận nhưng chưa xác định hoặc chưa được phép gán vào nghĩa vụ.
- **Tiền đã phân bổ:** số tiền được ghi nhận giảm đúng khoản phải thu.
- **Tiền hoàn/trả lại:** khoản tiền ngân hàng trả lại hoặc giao dịch thanh toán bị đảo.

Một khoản thu có thể được nhận thành công nhưng chưa phân bổ vì thiếu mã khoản vay, sai thông tin người trả, chưa xác định thứ tự ưu tiên hoặc đang chờ xác minh. Trong thời gian đó, tiền phải được theo dõi riêng, không tự giảm gốc hoặc xóa quá hạn.

## 3. Cấu trúc nghĩa vụ theo từng kỳ

### 3.1. Thành phần nghĩa vụ

Mỗi kỳ trả nợ nên tách ít nhất:

- Gốc đến hạn.
- Lãi trong hạn đến hạn.
- Lãi quá hạn (nếu có).
- Lãi chậm trả đối với khoản lãi (nếu hợp đồng/quy định áp dụng).
- Phí đến hạn.
- Thuế/khoản thu khác có căn cứ.
- Điều chỉnh tăng/giảm đã được duyệt.

Không gộp tất cả thành một trường “số tiền phải trả” nếu cần phân bổ một khoản thanh toán một phần. Khi chỉ có tổng kỳ, ngân hàng không xác định được phần gốc đã giảm và phần lãi/phí còn phải thu.

### 3.2. Kỳ đến hạn, kỳ quá hạn và kỳ tương lai

Phân biệt:

- **Chưa đến hạn:** nghĩa vụ sẽ đến hạn trong tương lai.
- **Đến hạn:** nghĩa vụ đến ngày phải trả, chưa được thanh toán đủ.
- **Quá hạn:** nghĩa vụ đến hạn nhưng chưa được thanh toán theo định nghĩa áp dụng.
- **Đã trả một phần:** một hoặc nhiều thành phần đã được thanh toán, phần còn lại vẫn phải theo dõi.
- **Đã trả đủ:** toàn bộ nghĩa vụ của kỳ đã được phân bổ/điều chỉnh hợp lệ.
- **Được miễn/giảm/điều chỉnh:** nghĩa vụ thay đổi theo phê duyệt và căn cứ hợp lệ.

Một kỳ đã trả đủ phí và lãi nhưng còn thiếu gốc vẫn chưa phải kỳ trả đủ. Một kỳ đã trả đủ gốc nhưng còn lãi chưa thanh toán cũng chưa thể coi là hoàn tất toàn bộ nghĩa vụ.

### 3.3. Nghĩa vụ tại ngày giá trị thu tiền

Trước khi phân bổ, cần dựng trạng thái nghĩa vụ tại ngày giá trị:

- Lịch trả nợ có hiệu lực tại ngày đó.
- Các lần giải ngân và trả gốc đã được ghi nhận.
- Lãi phát sinh đến ngày giá trị theo hợp đồng.
- Phí đã phát sinh và đến hạn.
- Các khoản đã thu trước đó.
- Các khoản miễn/giảm hoặc điều chỉnh đã phê duyệt.
- Nghĩa vụ quá hạn và thứ tự xử lý.

Không dùng lịch cũ nếu khoản vay đã được cơ cấu hoặc thay đổi lịch có hiệu lực trước ngày thu.

## 4. Quy tắc xác định thứ tự phân bổ

### 4.1. Thứ tự phải có căn cứ

Thứ tự phân bổ có thể được quy định trong hợp đồng, điều khoản sản phẩm, quy định pháp luật hoặc chính sách thu nợ được phê duyệt. Ngân hàng cần xác định rõ:

- Thu vào khoản vay nào khi khách có nhiều khoản vay.
- Thu vào kỳ nào khi nhiều kỳ cùng đến hạn.
- Ưu tiên nghĩa vụ quá hạn hay nghĩa vụ kỳ hiện tại.
- Ưu tiên phí, lãi, gốc theo thứ tự nào.
- Xử lý lãi quá hạn, lãi chậm trả và phí phát sinh thế nào.
- Tiền thừa có được tự động trả trước gốc hay phải chờ chỉ thị.
- Tiền thiếu được phân bổ theo thứ tự nào.

Không tự đặt thứ tự “phí trước, lãi sau, gốc cuối” cho mọi sản phẩm. Thứ tự phải được cấu hình theo từng loại khoản vay và được giải thích cho khách hàng.

### 4.2. Hai tầng phân bổ

Nên tách hai quyết định:

1. **Chọn nghĩa vụ/kỳ:** khoản tiền được dùng trả khoản vay nào, kỳ nào trước.
2. **Chọn thành phần trong kỳ:** trong kỳ đó, tiền trả phí, lãi quá hạn, lãi trong hạn hay gốc theo thứ tự nào.

Ví dụ hợp đồng quy định trả các kỳ quá hạn cũ trước kỳ hiện tại; trong mỗi kỳ, phí đến hạn, lãi quá hạn, lãi trong hạn rồi mới đến gốc. Đây là hai tầng quy tắc riêng. Nếu chỉ lưu “thu kỳ 1” mà không ghi thành phần, việc tính lại dư nợ và lãi sẽ thiếu căn cứ.

### 4.3. Thứ tự kỳ

Một số sản phẩm áp dụng nguyên tắc kỳ quá hạn lâu nhất trước; sản phẩm khác có thể phân bổ theo chỉ định hợp lệ của khách hoặc theo điều khoản cụ thể. Cần xác định:

- Có thu kỳ cũ nhất trước không?
- Có thu hết nghĩa vụ một kỳ rồi mới chuyển kỳ tiếp theo không?
- Có phân bổ theo tỷ lệ giữa các kỳ không?
- Có được bỏ qua kỳ quá hạn để trả kỳ hiện tại không?
- Nếu khách chỉ định một kỳ nhưng hợp đồng quy định ưu tiên khác thì xử lý ra sao?

Hệ thống phải áp dụng cùng quy tắc cho quầy, chuyển khoản, trích nợ tự động và kênh số.

### 4.4. Thứ tự thành phần

Trong một kỳ, hợp đồng có thể quy định:

- Phí và chi phí đến hạn.
- Lãi chậm trả/lãi quá hạn.
- Lãi trong hạn.
- Gốc quá hạn.
- Gốc đến hạn.

Thứ tự minh họa trên không phải chuẩn phổ quát. Nếu hợp đồng quy định gốc trước lãi hoặc có cách phân bổ khác, hệ thống phải làm theo đúng điều khoản.

### 4.5. Thay đổi thứ tự phân bổ

Không thay đổi thứ tự chỉ để làm một kỳ hiển thị “đã trả đủ” hoặc để giảm số dư quá hạn. Thay đổi phải có căn cứ, phê duyệt và ngày hiệu lực. Nếu áp dụng hồi tố, phải tính lại lãi, phí, trạng thái quá hạn và thông báo cho khách.

## 5. Quy trình đối chiếu từ tiền nhận đến nghĩa vụ còn lại

1. Nhận diện người trả, khách hàng, khoản vay và mã thanh toán.
2. Xác nhận tiền đã đến và có ngày giá trị hợp lệ.
3. Kiểm tra đồng tiền, số tiền thực nhận và phí bị khấu trừ.
4. Dựng danh sách nghĩa vụ đến hạn/quá hạn tại ngày giá trị.
5. Đọc quy tắc phân bổ áp dụng cho khoản vay và chỉ thị thanh toán hợp lệ.
6. Xếp thứ tự kỳ và thứ tự thành phần.
7. Phân bổ tiền theo từng thành phần, không vượt số phải thu.
8. Ghi nhận phần còn lại chưa phân bổ nếu tiền thừa hoặc chưa rõ.
9. Cập nhật dư nợ gốc, lãi phải thu, phí và trạng thái từng kỳ.
10. Cập nhật hạn mức quay vòng nếu điều khoản cho phép.
11. Lập biên nhận/sao kê thể hiện tiền nhận và cách phân bổ.
12. Đối soát với tài khoản, sổ kế toán, core loan và hệ thống thanh toán.

Nếu tiền chưa được xác nhận, dừng trước bước phân bổ. Không dùng lệnh thanh toán đang chờ làm căn cứ giảm dư nợ.

## 6. Ví dụ thực hành: phân bổ một khoản thu vào hai kỳ

### 6.1. Dữ kiện giả định

Một khách hàng có khoản vay VND với hai kỳ đang đến hạn/quá hạn. Hợp đồng trong ví dụ quy định:

1. Phân bổ kỳ quá hạn cũ nhất trước.
2. Trong từng kỳ, thu phí đến hạn, lãi quá hạn, lãi trong hạn rồi mới thu gốc.
3. Không tự động dùng tiền thừa trả trước gốc của kỳ tương lai nếu khách chưa có chỉ thị và ngân hàng chưa phê duyệt.

Nghĩa vụ tại ngày giá trị thu tiền:

| Kỳ | Trạng thái | Phí | Lãi quá hạn | Lãi trong hạn | Gốc đến hạn | Tổng nghĩa vụ |
|---|---|---:|---:|---:|---:|---:|
| Kỳ 1 | Quá hạn | 20.000 | 10.000 | 100.000 | 1.000.000 | 1.130.000 |
| Kỳ 2 | Đến hạn | 10.000 | 0 | 80.000 | 900.000 | 990.000 |
| **Tổng** | | **30.000** | **10.000** | **180.000** | **1.900.000** | **2.120.000** |

Khách chuyển 1.200.000 VND. Tiền đã được xác nhận, không bị trả lại và không có phí bị khấu trừ khỏi số tiền nhận.

### 6.2. Yêu cầu tự giải

1. Kỳ nào được phân bổ trước?
2. Kỳ 1 được thanh toán bao nhiêu cho từng thành phần?
3. Sau khi thanh toán kỳ 1, còn bao nhiêu tiền để phân bổ?
4. Tiền còn lại được phân bổ vào kỳ 2 theo thứ tự nào?
5. Sau giao dịch, kỳ nào đã trả đủ, kỳ nào trả một phần?
6. Dư nợ gốc giảm bao nhiêu?
7. Tổng nghĩa vụ còn lại sau phân bổ là bao nhiêu?

### 6.3. Đáp án tự đối chiếu

Kỳ 1 là kỳ quá hạn cũ nhất và có tổng nghĩa vụ 1.130.000 VND. Phân bổ lần lượt:

| Kỳ 1 | Nghĩa vụ | Phân bổ | Còn lại |
|---|---:|---:|---:|
| Phí | 20.000 | 20.000 | 0 |
| Lãi quá hạn | 10.000 | 10.000 | 0 |
| Lãi trong hạn | 100.000 | 100.000 | 0 |
| Gốc | 1.000.000 | 1.000.000 | 0 |
| **Tổng** | **1.130.000** | **1.130.000** | **0** |

Tiền còn lại:

~~~text
1.200.000 - 1.130.000 = 70.000 VND
~~~

Kỳ 2 được phân bổ tiếp:

| Kỳ 2 | Nghĩa vụ | Phân bổ | Còn lại |
|---|---:|---:|---:|
| Phí | 10.000 | 10.000 | 0 |
| Lãi quá hạn | 0 | 0 | 0 |
| Lãi trong hạn | 80.000 | 60.000 | 20.000 |
| Gốc | 900.000 | 0 | 900.000 |
| **Tổng** | **990.000** | **70.000** | **920.000** |

Kết quả:

- Kỳ 1 đã trả đủ.
- Kỳ 2 đã trả phí và một phần lãi; còn 20.000 VND lãi trong hạn và 900.000 VND gốc đến hạn.
- Gốc giảm 1.000.000 VND.
- Tổng nghĩa vụ còn lại: 920.000 VND.
- Tiền chưa phân bổ: 0 VND.

Kiểm tra tổng:

~~~text
Nghĩa vụ ban đầu       2.120.000
Tiền đã phân bổ       -1.200.000
Nghĩa vụ còn lại         920.000
~~~

## 7. Ví dụ thực hành: khoản thu không đủ trả hết kỳ

### 7.1. Dữ kiện giả định

Kỳ 1 có:

| Thành phần | Nghĩa vụ |
|---|---:|
| Phí đến hạn | 20.000 |
| Lãi quá hạn | 10.000 |
| Lãi trong hạn | 100.000 |
| Gốc đến hạn | 1.000.000 |
| **Tổng** | **1.130.000** |

Khách chỉ nộp 150.000 VND. Hợp đồng giả định vẫn quy định phí, lãi quá hạn, lãi trong hạn rồi mới đến gốc.

### 7.2. Phân bổ

| Thành phần | Nghĩa vụ | Phân bổ | Còn lại |
|---|---:|---:|---:|
| Phí | 20.000 | 20.000 | 0 |
| Lãi quá hạn | 10.000 | 10.000 | 0 |
| Lãi trong hạn | 100.000 | 100.000 | 0 |
| Gốc | 1.000.000 | 20.000 | 980.000 |
| **Tổng** | **1.130.000** | **150.000** | **980.000** |

Kết quả là kỳ vẫn chưa trả đủ vì còn 980.000 VND gốc đến hạn. Dư nợ gốc giảm 20.000 VND nếu khoản thu gốc được ghi nhận. Không được đánh dấu kỳ đã tất toán chỉ vì phí và lãi đã được trả đủ.

### 7.3. Trạng thái sau thu một phần

Hồ sơ kỳ cần thể hiện:

- Tổng nghĩa vụ ban đầu: 1.130.000 VND.
- Tiền đã phân bổ: 150.000 VND.
- Phần còn phải thu: 980.000 VND.
- Gốc đã giảm: 20.000 VND.
- Lãi/phí còn phải thu: 0 VND tại thời điểm phân bổ, giả định không phát sinh thêm.
- Trạng thái: đã trả một phần, còn gốc quá hạn.

Lãi tiếp tục phát sinh trên dư nợ theo hợp đồng và quy tắc quá hạn áp dụng. Không đóng kỳ chỉ vì một lần thu đã được ghi nhận thành công.

## 8. Ví dụ thực hành: tiền thu lớn hơn nghĩa vụ đến hạn

### 8.1. Dữ kiện

Tổng nghĩa vụ đến hạn/quá hạn của các kỳ được phép thu là 2.120.000 VND như ví dụ ở mục 6. Khách chuyển 2.200.000 VND. Không có chỉ thị trả trước hạn, và hợp đồng giả định không cho tự động phân bổ tiền thừa vào gốc tương lai.

### 8.2. Phân bổ

Ngân hàng phân bổ 2.120.000 VND để thanh toán đủ hai kỳ. Phần còn lại:

~~~text
Tiền thừa
= 2.200.000 - 2.120.000
= 80.000 VND
~~~

80.000 VND phải được ghi nhận là tiền thừa/chờ phân bổ hoặc khoản phải trả khách hàng theo chính sách. Không tự ghi giảm gốc của kỳ tương lai, không tự thu phí trả trước hạn và không tự coi là lãi.

### 8.3. Nếu khách yêu cầu trả trước gốc

Nếu khách có chỉ thị hợp lệ dùng 80.000 VND trả trước gốc:

- Xác định khoản vay có cho phép trả trước một phần không.
- Xác định ngày giá trị và số gốc được trả.
- Tính phí trả trước hạn nếu hợp đồng quy định.
- Kiểm tra thẩm quyền/phê duyệt và điều kiện tối thiểu.
- Ghi nhận giảm gốc khi tiền được phân bổ hợp lệ.
- Lập lịch mới hoặc cập nhật dư nợ theo phương án đã duyệt.

Chỉ sau khi hoàn tất các điều kiện đó, 80.000 VND mới được phân bổ vào gốc tương lai. Nếu chưa đủ điều kiện, giữ khoản tiền ở trạng thái chưa phân bổ hoặc hoàn trả theo chỉ thị hợp lệ.

## 9. Đối chiếu theo từng kỳ và toàn khoản vay

### 9.1. Công thức theo thành phần

Với mỗi thành phần của một kỳ:

~~~text
Số còn phải thu cuối kỳ
= Số phải thu đầu kỳ
  + Phát sinh tăng hợp lệ
  - Tiền đã phân bổ
  - Miễn/giảm/điều chỉnh giảm đã duyệt
~~~

Áp dụng riêng cho gốc, lãi trong hạn, lãi quá hạn, phí và khoản thu khác. Không dùng tổng kỳ để che một thành phần bị âm hoặc chưa được phân bổ.

### 9.2. Công thức gốc

~~~text
Dư nợ gốc cuối kỳ
= Dư nợ gốc đầu kỳ
  + Giải ngân hợp lệ
  - Tiền thu được phân bổ vào gốc
  - Khoản đảo/điều chỉnh giảm gốc hợp lệ
~~~

Miễn lãi hoặc thu phí không làm giảm gốc. Chỉ phần được phân bổ vào gốc hoặc bút toán điều chỉnh gốc hợp lệ mới làm giảm dư nợ gốc.

### 9.3. Công thức tổng nghĩa vụ

~~~text
Tổng nghĩa vụ còn lại
= Tổng nghĩa vụ đã phát sinh hợp lệ
  - Tổng tiền đã phân bổ
  - Tổng miễn/giảm/điều chỉnh đã duyệt
~~~

Tiền đã nhận nhưng chưa phân bổ phải được theo dõi riêng. Nếu khoản tiền đang ở trạng thái chờ, không trừ vào nghĩa vụ đã thu cho đến khi có căn cứ ghi nhận.

### 9.4. Đối chiếu toàn khoản vay

Tổng số dư còn lại của các kỳ và các thành phần phải khớp với:

- Dư nợ gốc trong core loan.
- Lãi/phí phải thu theo sổ phụ khoản vay.
- Các khoản quá hạn.
- Khoản tiền chưa phân bổ.
- Các khoản miễn/giảm hoặc điều chỉnh đang có hiệu lực.

Nếu số dư gốc core loan khác tổng gốc còn lại theo lịch, phải kiểm tra lịch đã tái lập, khoản trả trước hạn, khoản đảo hoặc giao dịch chưa phân bổ. Không tự sửa lịch để khớp số dư mà chưa tìm nguyên nhân.

## 10. Trạng thái tiền thu và trạng thái nghĩa vụ

### 10.1. Trạng thái khoản thu

| Trạng thái | Ý nghĩa | Có được phân bổ giảm nghĩa vụ? |
|---|---|---|
| Khởi tạo | Khách vừa lập lệnh | Không |
| Đã gửi | Lệnh đã rời kênh khởi tạo | Không |
| Đang xử lý | Ngân hàng/thanh toán đang xử lý | Chưa |
| Timeout/chưa rõ | Chưa nhận được kết quả cuối | Chưa |
| Đã nhận tiền | Tiền có hiệu lực tại ngân hàng | Có thể, sau khi xác định khoản vay và quy tắc |
| Chờ phân bổ | Đã nhận nhưng chưa gán nghĩa vụ | Chưa giảm thành phần cụ thể |
| Đã phân bổ một phần | Một phần đã được gán, phần còn lại đang chờ | Chỉ phần đã phân bổ |
| Đã phân bổ đủ | Toàn bộ tiền đã được gán vào nghĩa vụ | Có, theo từng thành phần |
| Tiền thừa | Số nhận lớn hơn nghĩa vụ được phép thu | Phần thừa chưa tự giảm gốc tương lai |
| Bị từ chối | Lệnh không được thực hiện | Không |
| Đã trả lại/hoàn | Tiền đã quay về người trả hoặc giao dịch bị đảo | Đảo phân bổ nếu trước đó đã ghi nhận |

### 10.2. Trạng thái nghĩa vụ kỳ

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa đến hạn | Nghĩa vụ chưa đến ngày phải trả |
| Đến hạn | Nghĩa vụ đã đến hạn, chưa phân bổ đủ |
| Quá hạn | Còn nghĩa vụ quá hạn theo quy tắc áp dụng |
| Trả một phần | Đã phân bổ một phần, vẫn còn số phải thu |
| Trả đủ | Tất cả thành phần của kỳ đã được thanh toán/điều chỉnh hợp lệ |
| Miễn/giảm một phần | Một phần nghĩa vụ được miễn/giảm theo phê duyệt |
| Đã điều chỉnh | Nghĩa vụ thay đổi do lịch mới hoặc bút toán điều chỉnh |
| Đóng kỳ | Kỳ không còn nghĩa vụ, đã đối soát và được đóng theo quy trình |

Không chuyển kỳ sang “trả đủ” chỉ vì khoản thu đã nhận. Phải kiểm tra số tiền đã phân bổ đủ từng thành phần.

## 11. Xử lý tiền thiếu, tiền thừa và tiền chưa rõ khoản vay

### 11.1. Tiền thiếu

Khi tiền nhận thấp hơn nghĩa vụ:

- Phân bổ theo thứ tự đã xác định.
- Ghi số còn phải thu cho từng thành phần.
- Cập nhật trạng thái trả một phần/quá hạn.
- Tính lãi tiếp theo trên dư nợ và cơ sở áp dụng.
- Không tự miễn phần thiếu vì số tiền nhỏ nếu không có quy định.

### 11.2. Tiền thừa

Khi tiền nhận lớn hơn nghĩa vụ được phép thu:

- Xác định khoản vay/kỳ đã được thanh toán đủ.
- Giữ phần dư ở trạng thái chưa phân bổ hoặc phải trả khách hàng.
- Kiểm tra chỉ thị trả trước hạn.
- Nếu trả trước, kiểm tra phí, ngày giá trị, điều kiện hợp đồng và phê duyệt.
- Nếu hoàn, thực hiện hoàn tiền và lưu tham chiếu.

Không tự dùng tiền thừa trả khoản vay khác của cùng khách hàng nếu không có quyền/ủy quyền và căn cứ.

### 11.3. Không xác định được khoản vay

Nếu ngân hàng nhận tiền nhưng thiếu mã khoản vay hoặc thông tin người trả không khớp:

- Ghi nhận tiền vào tài khoản chờ phân bổ/treo phù hợp.
- Tra cứu thông tin khách hàng, hợp đồng và nội dung chuyển tiền.
- Yêu cầu bổ sung bằng chứng nếu cần.
- Không tự chọn khoản vay có số tiền gần nhất.
- Khi xác định được nghĩa vụ, phân bổ theo ngày giá trị và quy tắc đã duyệt.

### 11.4. Tiền bị hoàn hoặc giao dịch đảo

Nếu khoản thu đã phân bổ nhưng sau đó giao dịch bị trả lại:

- Xác định đúng mã khoản thu gốc.
- Đảo đúng từng phần đã phân bổ.
- Khôi phục nghĩa vụ gốc/lãi/phí tương ứng theo ngày hiệu lực và quy tắc.
- Tính lại trạng thái quá hạn/lãi phát sinh nếu cần.
- Không tạo một khoản thu mới âm hoặc xóa lịch sử khoản thu cũ.

## 12. Phân bổ cho nhiều khoản vay của cùng một khách hàng

Một khách hàng có thể có nhiều hợp đồng vay, nhiều hạn mức hoặc nhiều đồng tiền. Nếu một khoản tiền không chỉ định khoản vay:

- Dùng quy tắc trong hợp đồng/ủy quyền/điều khoản thu nợ.
- Xác định khoản vay được ưu tiên theo căn cứ hợp lệ.
- Không tự chuyển tiền giữa các khoản vay chỉ vì cùng CIF.
- Lưu rõ khoản thu được gán vào hợp đồng nào.

Nếu khách chỉ định một khoản vay, cần kiểm tra chỉ định có phù hợp thỏa thuận và quy định áp dụng không. Nếu khoản vay đang quá hạn hoặc có nghĩa vụ ưu tiên khác, xử lý theo điều khoản và quy trình, không tự ý bỏ qua.

### 12.1. Hai khoản vay có cùng số tiền đến hạn

Không dùng số tiền làm khóa nhận diện. Mỗi khoản vay cần mã hợp đồng, mã kỳ và mã nghĩa vụ riêng. Một khoản thanh toán 10 triệu đồng không được phân bổ vào hai khoản vay cùng lúc chỉ vì cả hai cùng có kỳ đến hạn 10 triệu.

### 12.2. Khoản vay đồng tiền khác nhau

Nếu tiền nhận và nghĩa vụ khác đồng tiền:

- Xác định hợp đồng có cho phép thanh toán khác đồng tiền không.
- Dùng tỷ giá, nguồn, thời điểm và loại tỷ giá được quy định.
- Tách số tiền ngoại tệ thực nhận, số tiền quy đổi và chênh lệch tỷ giá.
- Phân bổ theo giá trị được xác nhận, không dùng tỷ giá tham khảo.
- Đối chiếu phí chuyển đổi và phí ngân hàng đại lý.

Không tự quy đổi theo tỷ giá hiện tại để lấp thiếu nghĩa vụ nếu hợp đồng quy định tỷ giá khác.

## 13. Tác động đến dư nợ, số dư tài khoản và hạn mức

### 13.1. Dư nợ gốc

Chỉ phần tiền được phân bổ vào gốc mới làm giảm dư nợ gốc. Tiền dùng trả phí/lãi không làm giảm gốc.

### 13.2. Lãi phải thu

Phần tiền được phân bổ vào lãi làm giảm lãi phải thu. Nếu tiền chỉ nhận nhưng chưa phân bổ, lãi phải thu chưa tự giảm. Nếu ngày giá trị thay đổi, có thể phải tính lại lãi trước khi xác định nghĩa vụ.

### 13.3. Số dư tài khoản thanh toán

Nếu thu nợ bằng trích Nợ tài khoản khách hàng:

- Số dư tài khoản giảm theo số tiền thực trích.
- Số tiền được phân bổ vào từng thành phần nghĩa vụ.
- Nếu có tiền thừa, phần thừa phải được giữ lại/hoàn theo quy tắc.

Nếu khách chuyển từ ngân hàng khác, số dư tài khoản tại ngân hàng cho vay có thể không thay đổi; khoản tiền vào clearing/tiền thanh toán mới là căn cứ nhận.

### 13.4. Hạn mức quay vòng

Nếu khoản vay/hạn mức quay vòng, phần gốc được trả có thể khôi phục hạn mức theo hợp đồng và trạng thái hạn mức. Phần tiền trả lãi/phí không khôi phục hạn mức gốc.

Nếu khoản vay không quay vòng, trả gốc không tự tạo quyền rút lại. Phải kiểm tra thời hạn rút vốn, điều kiện vi phạm và trạng thái phê duyệt.

### 13.5. Tài sản bảo đảm

Thu một kỳ hoặc giảm dư nợ không tự động giải chấp tài sản. Tài sản có thể bảo đảm toàn bộ nghĩa vụ còn lại, lãi, phí và các khoản liên quan. Chỉ thay đổi trạng thái tài sản theo quyết định giải chấp/thay thế riêng.

## 14. Bút toán thu nợ và phân bổ

Bút toán cụ thể phụ thuộc sơ đồ tài khoản của ngân hàng. Các ví dụ sau chỉ mô tả nguyên tắc ghi nhận.

### 14.1. Thu từ tài khoản thanh toán tại cùng ngân hàng

Giả sử khách trả 1.200.000 VND, trong đó 1.000.000 gốc, 160.000 lãi và 40.000 phí theo kết quả phân bổ:

~~~text
Nợ  Tiền gửi thanh toán khách hàng       1.200.000
Có  Cho vay khách hàng - dư nợ gốc       1.000.000
Có  Lãi cho vay phải thu/thu nhập lãi      160.000
Có  Phí phải thu/thu nhập phí               40.000
~~~

Phân bổ phải khớp số tiền thực trích. Nếu số tiền nhận còn dư, phần dư không được tự ghi vào gốc hoặc phí.

### 14.2. Thu từ ngân hàng khác

Khi tiền đến qua clearing:

~~~text
Nợ  Tiền thanh toán/clearing nhận tiền
Có  Tài khoản chờ phân bổ hoặc các khoản phải thu theo kết quả phân bổ
~~~

Sau khi xác định khách hàng/khoản vay và phân bổ, ghi giảm gốc/lãi/phí theo từng thành phần. Cấu trúc bút toán thực tế có thể khác theo quy trình thanh toán và kế toán.

### 14.3. Tiền nhận nhưng chưa xác định khoản vay

~~~text
Nợ  Tiền thanh toán/clearing nhận tiền
Có  Tiền nhận chờ xác minh/chờ phân bổ
~~~

Khi đã xác định được nghĩa vụ, chuyển từ khoản chờ sang các tài khoản gốc, lãi và phí phù hợp. Không ghi giảm khoản vay khi chưa xác định được nghĩa vụ.

### 14.4. Đảo khoản thu bị trả lại

Nếu khoản thu trước đó đã được phân bổ nhưng tiền bị trả lại, tạo bút toán đảo liên kết với bút toán gốc:

~~~text
Nợ  Cho vay khách hàng - dư nợ gốc (phần đã giảm)
Nợ  Lãi/phí đã ghi giảm hoặc tài khoản điều chỉnh tương ứng
Có  Tiền thanh toán/clearing phải hoàn trả
~~~

Tài khoản cụ thể tùy thời điểm tiền bị trả lại và cách ghi nhận ban đầu. Không xóa bút toán thu gốc; phải lưu cả bút toán thu và bút toán đảo.

## 15. Thông báo và sao kê sau phân bổ

Thông báo cho khách nên thể hiện:

- Số tiền ngân hàng nhận.
- Ngày giá trị và mã giao dịch.
- Khoản vay/hợp đồng được thanh toán.
- Kỳ được phân bổ.
- Số tiền vào gốc, lãi, phí và thành phần khác.
- Số còn phải thu từng kỳ.
- Tiền thừa/chờ phân bổ hoặc khoản bị trả lại.
- Dư nợ gốc sau thu.
- Trạng thái quá hạn sau phân bổ.
- Phí/lãi phát sinh tiếp theo nếu có.

Không chỉ gửi thông báo “đã thanh toán thành công” nếu kỳ vẫn còn nghĩa vụ. Cần nói rõ khách đã trả một phần và còn thiếu thành phần nào.

## 16. Các ngoại lệ thường gặp

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Tiền đến nhưng thiếu mã khoản vay | Gán nhầm nghĩa vụ | Đưa vào chờ phân bổ và xác minh |
| Khách có nhiều khoản vay | Thu nhầm hợp đồng | Dùng chỉ thị/quy tắc ưu tiên và mã khoản vay |
| Tiền thu thấp hơn nghĩa vụ | Đánh dấu kỳ đã trả đủ sai | Phân bổ theo thứ tự, giữ số còn phải thu |
| Tiền thu cao hơn nghĩa vụ | Tự giảm gốc tương lai không có chỉ thị | Theo dõi tiền thừa hoặc xử lý trả trước theo phê duyệt |
| Lãi quá hạn và lãi trong hạn cùng tồn tại | Phân bổ sai thành phần | Áp dụng thứ tự đã thỏa thuận |
| Phí phát sinh sau ngày lập lịch | Nghĩa vụ không phản ánh đúng | Xác minh căn cứ và ngày hiệu lực phí |
| Khoản trả trước hạn | Lịch cũ không còn phù hợp | Xác định ngày giá trị, phí và lập lịch mới |
| Giao dịch đang clearing | Giảm dư nợ trước khi tiền về | Giữ trạng thái chờ, tra cứu mã thanh toán |
| Tiền bị trả lại | Dư nợ đã giảm nhưng tiền không còn | Đảo đúng phần phân bổ và tính lại quá hạn |
| Chuyển khoản sai tên người trả | Không xác định đúng khách | Xác minh người trả, nội dung và chứng từ |
| Một khoản thu được gửi lại | Thu/giảm nợ hai lần | Tra cứu mã giao dịch gốc, trả trạng thái gốc |
| Hai khoản thu độc lập cùng số tiền | Nhầm giao dịch trùng | Đối chiếu mã, chỉ thị và dòng tiền riêng |
| Hai kênh thu đồng thời | Tổng phân bổ vượt nghĩa vụ | Kiểm tra số còn phải thu tại thời điểm ghi nhận |
| Miễn/giảm được duyệt sau khi thu | Hoàn/điều chỉnh sai thành phần | Tạo điều chỉnh riêng, không sửa lịch sử |
| Thay đổi lịch có hiệu lực | Dùng lịch cũ để phân bổ | Dùng đúng phiên bản lịch tại ngày giá trị |
| Khoản vay ngoại tệ | Sai tỷ giá quy đổi | Dùng tỷ giá theo hợp đồng và lưu nguồn |
| Số tiền lẻ do làm tròn | Còn dư nhỏ hoặc thu vượt | Áp dụng quy tắc làm tròn và kỳ cân bằng |

## 17. Phân biệt retry cùng khoản thu và hai khoản thu hợp lệ

### 17.1. Retry cùng một lệnh

Khách gửi 1.200.000 VND với mã PAY-001. Ngân hàng đã nhận tiền và phân bổ vào kỳ 1, nhưng phản hồi trên kênh số bị timeout. Khách hoặc kênh gửi lại cùng mã PAY-001.

Đây là cùng một khoản thu:

- Tra cứu mã PAY-001 và trạng thái gốc.
- Trả lại kết quả đã nhận/đã phân bổ.
- Không trích tiền khách lần hai.
- Không ghi giảm gốc, lãi, phí lần hai.
- Không tạo thêm một bản ghi thanh toán cho cùng nghĩa vụ.
- Nếu giao dịch gốc đang chờ, tiếp tục tra cứu chính giao dịch đó.

### 17.2. Hai khoản thu độc lập cùng số tiền

Khách có hai khoản tiền riêng:

- PAY-001: 1.200.000 VND, thanh toán kỳ 1.
- PAY-002: 1.200.000 VND, thanh toán một khoản nghĩa vụ khác theo chỉ thị hợp lệ.

Nếu có hai chỉ thị và hai dòng tiền thực tế độc lập, đây là hai khoản thu hợp lệ. Mỗi khoản phải có mã riêng và được phân bổ theo nghĩa vụ tương ứng. Không gộp hai khoản chỉ vì cùng số tiền hoặc cùng khách hàng.

### 17.3. Hai mã khác nhau nhưng chỉ có một dòng tiền

Nếu hệ thống ghi nhận hai mã thanh toán nhưng sao kê chỉ có một dòng tiền thực tế, phải tra soát trước khi coi là hai khoản thu. Có thể một lệnh bị gửi lại nhưng kênh tạo mã mới. Không giảm nghĩa vụ hai lần chỉ dựa trên hai mã.

### 17.4. Một dòng tiền trả nhiều kỳ

Một khoản thu duy nhất có thể được phân bổ cho nhiều kỳ nếu hợp đồng/quy tắc cho phép. Đây vẫn là một giao dịch thu, nhưng có nhiều dòng phân bổ con. Tổng các dòng phân bổ không được vượt số tiền nhận và mỗi dòng phải liên kết với kỳ/thành phần cụ thể.

### 17.5. Bảng phân biệt

| Tiêu chí | Retry cùng khoản thu | Hai khoản thu độc lập |
|---|---|---|
| Chỉ thị | Một lần trả | Hai lần trả riêng |
| Mã yêu cầu | Cùng mã hoặc được nhận diện là cùng chỉ thị | Hai mã riêng |
| Dòng tiền | Một lần tiền thực nhận | Hai dòng tiền độc lập |
| Phân bổ | Một bộ phân bổ | Hai bộ phân bổ |
| Dư nợ | Giảm một lần theo phần gốc | Giảm theo tổng phần gốc của cả hai khoản |
| Phí | Không thu lặp cho cùng sự kiện | Tính theo từng sự kiện nếu biểu phí quy định |
| Xử lý | Trả trạng thái giao dịch gốc | Đối chiếu và phân bổ từng giao dịch |

## 18. Giao dịch chưa rõ kết quả

### 18.1. Timeout sau khi khách gửi tiền

Timeout không chứng minh tiền đã đến hoặc chưa đến. Ngân hàng cần tra cứu:

1. Mã yêu cầu thu nợ.
2. Trạng thái ghi Nợ tài khoản nguồn (nếu trích nợ).
3. Mã giao dịch thanh toán/clearing.
4. Số tiền thực nhận và ngày giá trị.
5. Bút toán tiền vào.
6. Bút toán phân bổ gốc/lãi/phí.
7. Trạng thái nghĩa vụ từng kỳ.

Không tạo lệnh thu mới với mã khác khi chưa biết lệnh gốc đã thành công hay chưa.

### 18.2. Tiền đã nhận nhưng phân bổ chưa xong

Nếu tiền đã vào ngân hàng nhưng chưa xác định được khoản vay:

- Ghi nhận vào tài khoản chờ phân bổ.
- Lưu số tiền, đồng tiền, ngày giá trị, người trả và tham chiếu.
- Tìm thông tin hợp đồng/khoản vay.
- Không giảm dư nợ hoặc xóa trạng thái quá hạn cho đến khi phân bổ hợp lệ.
- Khi xác định xong, tạo các dòng phân bổ có liên kết đến giao dịch nhận tiền.

### 18.3. Giao dịch bị trả lại sau khi phân bổ

Nếu ngân hàng nhận thông báo trả lại sau khi đã phân bổ:

- Đánh dấu khoản thu gốc bị trả/đảo.
- Đảo các dòng phân bổ tương ứng.
- Khôi phục nghĩa vụ theo thành phần và ngày hiệu lực phù hợp.
- Tính lại lãi và trạng thái quá hạn nếu cần.
- Thông báo khách hàng về số còn phải trả.

Không giữ trạng thái kỳ “đã trả đủ” khi tiền đã bị trả lại.

### 18.4. Hàng đợi chưa rõ

Mỗi khoản chờ cần có mã giao dịch, khách hàng, khoản vay, số tiền, đồng tiền, thời điểm nhận lệnh, ngày giá trị dự kiến, trạng thái thanh toán, trạng thái phân bổ, người phụ trách, thời hạn xử lý và lịch sử tra soát.

## 19. Tải cao, độ trễ và tính đúng của phân bổ

Khi nhiều kênh thu nợ, quầy, trích nợ tự động và chuyển khoản cùng hoạt động, cùng một khoản vay có thể nhận nhiều khoản tiền trong thời gian ngắn. Hệ thống phải bảo đảm không phân bổ vượt nghĩa vụ, không giảm dư nợ hai lần và không để trạng thái kỳ hiển thị sai.

### 19.1. Chỉ số cần theo dõi

Theo dõi:

- Thời gian xác nhận tiền nhận.
- Thời gian xác định khách hàng/khoản vay.
- Thời gian dựng nghĩa vụ tại ngày giá trị.
- Thời gian tính thứ tự phân bổ.
- Thời gian ghi nhận các dòng phân bổ.
- Thời gian cập nhật dư nợ và trạng thái kỳ.
- Thời gian tạo biên nhận/sao kê.
- Thời gian xử lý khoản tiền chờ phân bổ.
- Thời gian xử lý khoản thu bị trả lại.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ retry, tỷ lệ tiền chờ, tỷ lệ phân bổ sai phải điều chỉnh và tuổi hàng đợi theo kênh, chi nhánh, sản phẩm và đồng tiền. SLA cụ thể theo ngân hàng; ví dụ minh họa p95 phân bổ một khoản thu đơn giản dưới 2 giây và p95 cập nhật trạng thái kỳ sau ghi sổ dưới 5 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

### 19.2. Hai khoản thu đồng thời vào một kỳ

Giả sử kỳ còn phải thu 1.000.000 VND. Hai kênh đồng thời nhận hai khoản thu độc lập, mỗi khoản 700.000 VND:

- Khoản thứ nhất được phân bổ 700.000 VND.
- Phần nghĩa vụ còn lại là 300.000 VND.
- Khoản thứ hai chỉ có thể phân bổ 300.000 VND vào nghĩa vụ đó; 400.000 VND còn lại phải xử lý theo chỉ thị/quy tắc tiền thừa.

Nếu hai khoản thu cùng là retry của một lệnh, chỉ một dòng tiền thực nhận và một hiệu ứng phân bổ được ghi nhận. Không dùng số dư nghĩa vụ cũ mà cả hai tiến trình cùng đọc để mỗi bên phân bổ 700.000 VND.

### 19.3. Phân bổ một khoản thu cho nhiều kỳ

Nếu một khoản thu lớn được phân bổ cho nhiều kỳ:

- Xếp kỳ theo quy tắc ưu tiên.
- Sau mỗi dòng phân bổ, tính lại số còn phải thu.
- Chỉ chuyển sang kỳ tiếp theo khi số tiền còn lại và quy tắc cho phép.
- Tổng dòng phân bổ không vượt tiền nhận.
- Phần dư được ghi nhận rõ là tiền thừa/chờ phân bổ.

### 19.4. Nhất quán giữa các hệ thống

Core loan, tài khoản thanh toán, clearing, hệ thống thu nợ, kế toán và sao kê phải dùng cùng mã giao dịch và cùng kết quả phân bổ đã xác nhận. Nếu tiền đã nhận nhưng hệ thống khoản vay chưa cập nhật, trạng thái phải thể hiện chờ đồng bộ; không phát hành biên nhận “đã tất toán” khi dư nợ chưa được xác nhận.

### 19.5. Kiểm soát giới hạn

Các bất biến cần giữ:

- Tổng phân bổ của một khoản thu không vượt số tiền thực nhận có hiệu lực.
- Tổng phân bổ vào một thành phần không vượt nghĩa vụ còn lại của thành phần đó, trừ khi có chỉ thị trả trước/điều chỉnh hợp lệ.
- Một mã giao dịch không tạo hai hiệu ứng tài chính.
- Hai khoản thu độc lập không bị gộp chỉ vì cùng số tiền.
- Dư nợ gốc sau thu bằng dư nợ trước thu trừ phần gốc thực sự được phân bổ.
- Tổng nghĩa vụ còn lại không âm do làm tròn hoặc phân bổ lặp.

## 20. Đối soát cuối ngày

Đối soát cần nối dòng tiền thực nhận với từng dòng phân bổ và nghĩa vụ còn lại.

### 20.1. Đối soát khoản thu

- Mã giao dịch và mã tham chiếu ngân hàng.
- Khách hàng/người trả và tài khoản nguồn.
- Số tiền, đồng tiền và ngày giá trị.
- Số tiền thực nhận sau phí/khấu trừ.
- Trạng thái clearing/settlement.
- Giao dịch bị từ chối, trả lại hoặc đảo.
- Số tiền đã phân bổ và số tiền chờ phân bổ.

### 20.2. Đối soát phân bổ

- Mã khoản vay/hợp đồng.
- Mã kỳ và phiên bản lịch.
- Nghĩa vụ đầu kỳ theo gốc/lãi/phí.
- Thứ tự phân bổ được áp dụng.
- Số tiền phân bổ cho từng thành phần.
- Số còn phải thu cuối kỳ.
- Trạng thái kỳ: chưa đến hạn, đến hạn, quá hạn, trả một phần, trả đủ.
- Tiền thừa hoặc chưa xác định.

### 20.3. Đối soát số dư

- Dư nợ gốc trước và sau thu.
- Lãi phải thu trước và sau thu.
- Phí phải thu trước và sau thu.
- Tổng nghĩa vụ còn lại theo lịch.
- Tiền chưa phân bổ.
- Khoản thu bị trả lại/chờ đảo.
- Hạn mức quay vòng được khôi phục (nếu có).

### 20.4. Đối soát kế toán

- Tổng Nợ tài khoản tiền/clearing.
- Tổng Có giảm gốc.
- Tổng Có thu lãi.
- Tổng Có thu phí/thuế.
- Số dư tài khoản chờ phân bổ.
- Các bút toán đảo/điều chỉnh.

Tổng dòng tiền nhận phải khớp tổng phân bổ cộng tiền còn chờ phân bổ và các khoản xử lý khác có chứng từ. Nếu có tiền hoàn/trả lại, phải phản ánh thành dòng riêng và đối chiếu với giao dịch gốc.

### 20.5. Danh sách ngoại lệ

Đưa vào hàng đợi:

- Tiền đã nhận nhưng chưa gán khoản vay.
- Tiền đã phân bổ nhưng không có dòng tiền tương ứng.
- Tổng phân bổ vượt tiền thực nhận.
- Tổng phân bổ vào thành phần vượt nghĩa vụ còn lại.
- Dư nợ gốc core loan khác tổng gốc còn lại theo lịch.
- Kỳ đã trả đủ nhưng vẫn còn số phải thu.
- Kỳ trả một phần nhưng bị đánh dấu tất toán.
- Tiền bị trả lại nhưng nghĩa vụ chưa được khôi phục.
- Hai mã khác nhau nhưng chỉ có một dòng tiền.
- Retry cùng mã tạo hai bộ phân bổ.
- Hai khoản thu độc lập bị gộp vào một mã.
- Tiền thừa tự động trả gốc tương lai không có chỉ thị.
- Hạn mức quay vòng khôi phục sai số tiền.

Mỗi ngoại lệ cần có mã khoản thu, mã khoản vay/kỳ, số tiền, đồng tiền, nguyên nhân, người phụ trách, thời hạn và bút toán xử lý. Không sửa thủ công số dư kỳ để làm báo cáo khớp mà chưa xác định nguyên nhân.

## 21. Bài tập tự đối chiếu

### 21.1. Dữ kiện

Một khách hàng có ba kỳ:

| Kỳ | Trạng thái | Phí | Lãi quá hạn | Lãi trong hạn | Gốc | Tổng |
|---|---|---:|---:|---:|---:|---:|
| Kỳ A | Quá hạn cũ nhất | 15.000 | 5.000 | 60.000 | 500.000 | 580.000 |
| Kỳ B | Quá hạn | 10.000 | 0 | 40.000 | 400.000 | 450.000 |
| Kỳ C | Đến hạn | 5.000 | 0 | 30.000 | 300.000 | 335.000 |
| **Tổng** | | **30.000** | **5.000** | **130.000** | **1.200.000** | **1.365.000** |

Giả định hợp đồng quy định:

- Kỳ quá hạn cũ nhất trước.
- Trong mỗi kỳ: phí, lãi quá hạn, lãi trong hạn, gốc.
- Không tự động trả trước gốc của kỳ tương lai.

Khách có một khoản tiền thực nhận 1.000.000 VND, ngày giá trị hợp lệ, không bị khấu trừ phí chuyển tiền.

### 21.2. Yêu cầu

1. Phân bổ 1.000.000 VND theo thứ tự.
2. Xác định từng thành phần còn lại của kỳ A, B và C.
3. Tính phần gốc thực sự được giảm.
4. Xác định tổng nghĩa vụ còn lại.
5. Nêu trạng thái sau thu của từng kỳ.
6. Nếu khách gửi lại cùng mã thanh toán sau timeout, hệ thống cần trả kết quả nào?

### 21.3. Đáp án tự kiểm tra

Kỳ A được thanh toán đủ 580.000 VND. Tiền còn lại:

~~~text
1.000.000 - 580.000 = 420.000 VND
~~~

Kỳ B nhận 420.000 VND:

| Kỳ B | Nghĩa vụ | Phân bổ | Còn lại |
|---|---:|---:|---:|
| Phí | 10.000 | 10.000 | 0 |
| Lãi quá hạn | 0 | 0 | 0 |
| Lãi trong hạn | 40.000 | 40.000 | 0 |
| Gốc | 400.000 | 370.000 | 30.000 |
| **Tổng** | **450.000** | **420.000** | **30.000** |

Kỳ C chưa được phân bổ. Kết quả:

- Kỳ A: trả đủ.
- Kỳ B: trả một phần, còn 30.000 VND gốc.
- Kỳ C: còn nguyên 335.000 VND.
- Gốc giảm: 500.000 + 370.000 = 870.000 VND.
- Nghĩa vụ còn lại: 30.000 + 335.000 = 365.000 VND.
- Tiền chưa phân bổ: 0 VND.

Kiểm tra:

~~~text
1.365.000 - 1.000.000 = 365.000 VND
~~~

Nếu cùng mã thanh toán được gửi lại, hệ thống trả trạng thái gốc và không phân bổ thêm 1.000.000 VND. Nếu có một khoản thu độc lập khác cùng số tiền, phải xác minh dòng tiền và mã giao dịch riêng trước khi phân bổ.

## 22. Mẫu bảng đối chiếu tiền thu với nghĩa vụ

| Trường | Nội dung |
|---|---|
| Customer ID | Mã khách hàng |
| Loan ID / Contract ID | Mã khoản vay/hợp đồng |
| Payment ID | Mã khoản thu gốc |
| Payment Reference | Tham chiếu ngân hàng/thanh toán |
| Receipt Date | Ngày ngân hàng nhận tiền |
| Value Date | Ngày giá trị |
| Currency | Đồng tiền |
| Gross Amount | Số tiền lệnh |
| Net Received | Số tiền thực nhận |
| Schedule Version | Phiên bản lịch có hiệu lực |
| Installment ID | Mã kỳ trả |
| Component | Gốc, lãi trong hạn, lãi quá hạn, phí, thuế |
| Opening Due | Nghĩa vụ trước phân bổ |
| Allocated Amount | Số tiền phân bổ |
| Remaining Due | Nghĩa vụ còn lại |
| Unapplied Amount | Tiền chưa phân bổ |
| Allocation Rule | Căn cứ/thứ tự phân bổ |
| Posting Reference | Mã bút toán |
| Status | Chờ, phân bổ một phần, đủ, trả lại |
| Approval/Instruction | Chỉ thị và phê duyệt nếu cần |

Mỗi khoản thu có thể có nhiều dòng phân bổ. Tổng các dòng phân bổ và tiền còn chờ phải đối chiếu được với số tiền thực nhận; không lưu duy nhất một trường “đã trả” ở cấp khoản vay.

## 23. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc đối chiếu tiền đã thu với nghĩa vụ còn lại từng kỳ. Thứ tự phân bổ thực tế phải theo hợp đồng, quy định và chính sách sản phẩm.

### 23.1. Nhận diện và dựng nghĩa vụ

1. **Đúng khách hàng:** Khoản thu liên kết đúng CIF/người trả theo bằng chứng.
2. **Đúng khoản vay:** Khoản thu được gán đúng hợp đồng và mã khoản vay.
3. **Đúng kỳ:** Mỗi dòng phân bổ gắn với đúng kỳ và phiên bản lịch.
4. **Đúng ngày giá trị:** Nghĩa vụ được dựng tại ngày giá trị hợp lệ.
5. **Đủ thành phần:** Gốc, lãi trong hạn, lãi quá hạn, phí và khoản khác được tách riêng.
6. **Đúng trạng thái:** Phân biệt chưa đến hạn, đến hạn, quá hạn, trả một phần và trả đủ.
7. **Lịch mới:** Dùng lịch có hiệu lực sau cơ cấu/điều chỉnh, không dùng phiên bản cũ.
8. **Không tính trùng:** Nghĩa vụ đã thu/điều chỉnh không bị cộng lại.

### 23.2. Thứ tự và số tiền phân bổ

9. **Có căn cứ:** Thứ tự phân bổ theo hợp đồng/quy định/chính sách được xác định.
10. **Hai tầng:** Quy tắc chọn kỳ và chọn thành phần được tách riêng.
11. **Kỳ ưu tiên:** Kỳ quá hạn/kỳ được chỉ định được chọn theo đúng quy tắc.
12. **Thành phần ưu tiên:** Phí/lãi/gốc được phân bổ theo thứ tự áp dụng.
13. **Tiền thiếu:** Phần thiếu được giữ ở đúng thành phần, không đánh dấu kỳ đã trả đủ.
14. **Tiền thừa:** Phần thừa được giữ/hoàn hoặc trả trước theo chỉ thị và phê duyệt.
15. **Không vượt nghĩa vụ:** Phân bổ vào thành phần không vượt số còn phải thu nếu chưa có chỉ thị trả trước/điều chỉnh.
16. **Tổng phân bổ:** Tổng các dòng phân bổ không vượt tiền thực nhận có hiệu lực.

### 23.3. Số dư, bút toán và trạng thái

17. **Giảm gốc:** Dư nợ gốc chỉ giảm bằng phần tiền thực sự phân bổ vào gốc.
18. **Giảm lãi:** Lãi phải thu chỉ giảm bằng phần được phân bổ vào lãi.
19. **Giảm phí:** Phí phải thu được giảm riêng, không gộp vào gốc.
20. **Số dư tài khoản:** Trích Nợ/nhận tiền phản ánh đúng số tiền thực tế.
21. **Tiền chờ:** Tiền đã nhận nhưng chưa xác định khoản vay được theo dõi riêng.
22. **Khoản trả lại:** Giao dịch bị trả lại đảo đúng các dòng phân bổ đã phát sinh.
23. **Trạng thái kỳ:** Kỳ chỉ được đóng khi mọi thành phần đã thanh toán/điều chỉnh hợp lệ.
24. **Hạn mức:** Hạn mức quay vòng chỉ khôi phục theo phần gốc và điều kiện hợp đồng.
25. **Tài sản bảo đảm:** Thu nợ không tự động giải chấp tài sản.

### 23.4. Retry, nhiều giao dịch và giao dịch chưa rõ

26. **Retry cùng mã:** Gửi lại cùng khoản thu không tạo thêm dòng tiền hoặc phân bổ.
27. **Hai khoản thu độc lập:** Hai dòng tiền riêng cùng số tiền được xử lý riêng theo mã và chỉ thị.
28. **Hai mã một dòng tiền:** Phát hiện và tra soát trước khi giảm nghĩa vụ lần hai.
29. **Một khoản thu nhiều kỳ:** Các dòng phân bổ con cộng lại không vượt tiền nhận.
30. **Timeout:** Không coi timeout là thành công/thất bại; tra cứu giao dịch gốc.
31. **Clearing:** Không giảm dư nợ trước khi tiền có hiệu lực theo quy tắc.
32. **Ngoại tệ:** Tỷ giá và số tiền quy đổi theo hợp đồng, lưu nguồn/thời điểm.

### 23.5. Tải cao, đối soát và dấu vết

33. **Đồng thời:** Nhiều kênh không phân bổ vượt nghĩa vụ còn lại.
34. **Cập nhật số dư:** Mỗi khoản thu cập nhật dư nợ và nghĩa vụ trên cùng trạng thái mới nhất.
35. **Độ trễ:** Có p50, p95, p99 cho nhận tiền, phân bổ, cập nhật và xử lý chờ.
36. **Nhất quán:** Core loan, thanh toán, kế toán và sao kê dùng cùng mã/kết quả phân bổ.
37. **Đối soát tiền:** Tiền thực nhận khớp tổng phân bổ cộng tiền chờ và khoản xử lý riêng.
38. **Đối soát nghĩa vụ:** Nghĩa vụ đầu kỳ, phát sinh, phân bổ, miễn/giảm và số còn lại khớp.
39. **Thông báo:** Khách được thông báo số tiền nhận, kỳ/thành phần đã trả và số còn thiếu/thừa.
40. **Dấu vết:** Mã giao dịch, quy tắc, ngày giá trị, người thực hiện, phê duyệt, bút toán và lịch sử điều chỉnh được lưu.

## 24. Nguyên tắc vận hành xuyên suốt

Đối chiếu thu nợ phải bắt đầu từ tiền đã nhận có hiệu lực và nghĩa vụ có hiệu lực tại ngày giá trị. Mỗi khoản thu được liên kết với đúng khách hàng, hợp đồng, kỳ và thành phần. Thứ tự chọn kỳ và thứ tự phân bổ trong kỳ phải theo hợp đồng/quy định/chính sách; không có thứ tự mặc định dùng chung cho mọi sản phẩm.

Sau phân bổ, gốc, lãi, phí, thuế, tiền thừa và tiền chờ phải được theo dõi riêng. Chỉ phần tiền được phân bổ vào gốc mới làm giảm dư nợ gốc; phần trả lãi/phí không làm giảm gốc. Kỳ chỉ được đánh dấu trả đủ khi tất cả thành phần đã được thanh toán hoặc điều chỉnh hợp lệ. Tiền thừa không tự động trả trước gốc tương lai nếu chưa có chỉ thị và phê duyệt.

Retry cùng mã phải trả trạng thái của khoản thu gốc và không tạo hiệu ứng tài chính lần hai. Hai khoản thu độc lập cùng số tiền phải được xác minh bằng mã và dòng tiền riêng. Khi timeout, clearing hoặc tiền chưa xác định khoản vay, giữ trạng thái chờ và tra cứu trước khi phân bổ. Trong tải cao, mọi kênh phải kiểm tra nghĩa vụ còn lại mới nhất để không phân bổ vượt; đối soát cuối ngày phải chứng minh tiền thực nhận, các dòng phân bổ, dư nợ, lãi/phí và trạng thái từng kỳ khớp nhau.
