# Tài khoản khách hàng và tài khoản kế toán trong cùng giao dịch

Một giao dịch ngân hàng thường làm thay đổi đồng thời hồ sơ tài khoản của khách hàng và sổ kế toán của ngân hàng. Ví dụ, khi khách hàng chuyển tiền cho một người nhận trong cùng ngân hàng, tài khoản nguồn bị ghi Nợ, tài khoản người nhận được ghi Có, còn sổ cái phải phản ánh đúng sự giảm và tăng nghĩa vụ tiền gửi. Khi ngân hàng giải ngân khoản vay vào tài khoản thanh toán của khách hàng, tài khoản tiền gửi tăng nhưng ngân hàng đồng thời ghi nhận một tài sản cho vay.

Để giải thích đúng giao dịch, phải phân biệt tài khoản chi tiết của khách hàng (sổ phụ/subledger), tài khoản kế toán tổng hợp (general ledger – GL), tài khoản kiểm soát (control account), tài khoản thanh toán/clearing và tài khoản chờ xử lý. Các tài khoản này có liên hệ với nhau nhưng không thay thế nhau. Một dòng lịch sử trên ứng dụng hoặc một dòng sao kê không phải là toàn bộ bút toán kế toán của ngân hàng.

Bài này tập trung vào quan hệ giữa tài khoản khách hàng và tài khoản kế toán trong cùng một nghiệp vụ: tài khoản nào tăng/giảm, bản chất tài sản hay nợ phải trả, bút toán Nợ/Có, thời điểm ghi sổ, số dư, và cách đối chiếu để bảo đảm giao dịch chỉ được ghi nhận một lần. Các tài khoản và số liệu minh họa; tài khoản kế toán cụ thể, chiều hạch toán chi tiết và thời điểm ghi nhận phải theo hệ thống tài khoản, sản phẩm và chính sách kế toán của ngân hàng.

## 1. Phân biệt tài khoản khách hàng, sổ phụ và sổ cái

Các khái niệm cần được dùng đúng:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Tài khoản khách hàng | Tài khoản nghiệp vụ gắn với khách hàng/sản phẩm, có số dư và lịch sử giao dịch | Tài khoản thanh toán, tài khoản tiết kiệm, tài khoản vay |
| Sổ phụ khách hàng (subledger) | Ghi chi tiết từng tài khoản, từng giao dịch và số dư của khách hàng | Tài khoản 0123-456789 ghi Nợ 5 triệu |
| Sổ cái (general ledger – GL) | Ghi nhận tổng hợp theo hệ thống tài khoản kế toán của ngân hàng | Tiền gửi khách hàng cá nhân VND, cho vay khách hàng VND |
| Tài khoản kiểm soát (control account) | Tài khoản GL tổng hợp có số dư được đối chiếu với tổng sổ phụ tương ứng | GL tiền gửi thanh toán cá nhân VND |
| Tài khoản nội bộ | Ghi nhận tiền, phải thu, phải trả, thu nhập, chi phí hoặc tài khoản trung gian của ngân hàng | Tiền mặt tại quỹ, nostro, clearing, phí phải thu |
| Tài khoản chờ xử lý (suspense) | Theo dõi khoản chưa xác định đúng đối tượng hoặc bản chất trong thời gian tra soát | Tiền nhận chưa xác định được tài khoản thụ hưởng |

Một tài khoản khách hàng không nhất thiết là tài khoản nợ phải trả. Tài khoản tiền gửi của khách hàng thường là nợ phải trả của ngân hàng; tài khoản khoản vay phản ánh dư nợ phải thu là tài sản của ngân hàng. Bản chất kế toán phụ thuộc sản phẩm và quan hệ pháp lý, không phụ thuộc tên hiển thị trên ứng dụng.

### Sổ phụ không phải một bản sao độc lập của sổ cái

Sổ phụ ghi chi tiết đến từng khách hàng/tài khoản. Sổ cái tổng hợp theo nhóm tài khoản, sản phẩm, đồng tiền, pháp nhân hoặc đơn vị quản lý. Tổng số dư các tài khoản chi tiết thuộc một tài khoản kiểm soát phải đối chiếu được với số dư GL tương ứng theo cùng phạm vi và thời điểm.

Một giao dịch có thể tạo hai dòng trên sổ phụ khách hàng nhưng chỉ làm thay đổi ròng bằng 0 trên một tài khoản kiểm soát GL nếu cả hai tài khoản khách hàng cùng ánh xạ vào tài khoản kiểm soát đó. Ngân hàng vẫn phải giữ được chi tiết hai dòng để xác định ai bị ghi Nợ và ai được ghi Có.

## 2. Bản chất Nợ/Có của tài khoản ngân hàng

Không thể giải thích “ghi Nợ là tiền vào” hoặc “ghi Có là tiền ra” cho mọi loại tài khoản. Chiều Nợ/Có phụ thuộc bản chất tài khoản kế toán.

| Nhóm tài khoản | Bản chất | Số dư thông thường | Tác động tăng |
|---|---|---|---|
| Tiền mặt, tiền gửi tại ngân hàng khác/nostro | Tài sản | Nợ | Ghi Nợ |
| Cho vay khách hàng | Tài sản/phải thu | Nợ | Ghi Nợ |
| Tiền gửi khách hàng | Nợ phải trả | Có | Ghi Có |
| Tiền nhận chờ phân bổ/phải trả | Nợ phải trả | Có | Ghi Có |
| Vốn chủ sở hữu | Vốn | Có | Ghi Có |
| Thu nhập phí/lãi | Thu nhập | Có | Ghi Có |
| Chi phí lãi tiền gửi | Chi phí | Nợ | Ghi Nợ |

Ví dụ, tài khoản tiền gửi khách hàng tăng khi ngân hàng nhận tiền gửi thì sổ phụ khách hàng thường hiển thị một khoản Có. Nhưng ở phía ngân hàng, đây là khoản nợ phải trả tăng và GL cũng ghi Có tài khoản tiền gửi khách hàng. Khi khách hàng rút tiền, nợ phải trả giảm nên ngân hàng ghi Nợ tài khoản tiền gửi khách hàng và ghi Có tiền mặt.

Khi xem sao kê, khách hàng có thể thấy số tiền vào được ghi Có và tiền ra được ghi Nợ. Khi xem GL, nhân viên kế toán phải hiểu chiều Nợ/Có theo bản chất tài khoản, không diễn giải theo góc nhìn chủ tài khoản.

## 3. Một giao dịch phải nối được sổ phụ với bút toán GL

Mỗi giao dịch cần có mã tham chiếu để nối các thành phần:

- Mã yêu cầu từ quầy, ứng dụng hoặc kênh giao dịch.
- Mã giao dịch nghiệp vụ/core banking.
- Mã giao dịch trên tài khoản khách hàng.
- Mã bút toán/journal ID.
- Mã tài khoản GL hoặc tài khoản kiểm soát.
- Mã lệnh thanh toán/clearing nếu có.
- Mã giao dịch đảo/hoàn nếu phát sinh.
- Mã lô ghi sổ (posting batch) nếu xử lý theo lô.

Các trường dữ liệu quan trọng:

| Trường | Mục đích |
|---|---|
| Transaction ID | Nhận diện một giao dịch nghiệp vụ |
| Journal ID | Nhận diện bộ bút toán kế toán |
| Account ID | Xác định tài khoản khách hàng hoặc tài khoản nội bộ |
| GL account code | Xác định tài khoản kế toán được ghi nhận |
| Debit/Credit | Xác định chiều bút toán |
| Amount/Currency | Số tiền và đồng tiền gốc |
| Posting date/business date | Ngày ghi sổ/ngày nghiệp vụ |
| Value date | Ngày giá trị theo quy tắc sản phẩm |
| Exchange rate | Tỷ giá và thời điểm áp dụng nếu có |
| Product/branch/entity | Phân loại sản phẩm, đơn vị và pháp nhân |
| Source channel | Kênh phát sinh |
| Reversal reference | Liên kết bút toán đảo/hoàn với giao dịch gốc |

Không dùng số tiền và thời điểm gần nhau làm khóa duy nhất. Hai giao dịch hợp lệ có thể cùng số tiền, cùng tài khoản và cùng người thụ hưởng. Phải dựa trên mã yêu cầu, mã giao dịch và chứng từ nguồn để xác định một giao dịch bị gửi lại hay hai giao dịch độc lập.

## 4. Luồng từ yêu cầu giao dịch đến ghi sổ

Một luồng tham khảo:

1. Tiếp nhận lệnh và xác thực quyền giao dịch.
2. Kiểm tra trạng thái tài khoản, hạn mức, số dư và điều kiện sản phẩm.
3. Tạo mã giao dịch và giữ chỗ nếu quy tắc yêu cầu.
4. Xác định các tài khoản khách hàng bị tác động.
5. Xác định tài khoản GL, tài khoản kiểm soát, clearing và phí liên quan.
6. Tạo bộ bút toán cân bằng.
7. Ghi nhận sổ phụ và GL theo cùng sự kiện kế toán.
8. Cập nhật số dư sổ cái, số dư khả dụng và trạng thái giao dịch.
9. Gửi/nhận thanh toán nếu giao dịch liên ngân hàng.
10. Đối chiếu sổ phụ, GL và tài khoản thanh toán.

Một giao dịch chỉ được coi là ghi sổ hoàn tất khi các phần bắt buộc của nghiệp vụ đã được ghi nhận nhất quán. Nếu sổ phụ đã giảm tiền khách hàng nhưng GL thiếu bút toán, hoặc GL đã ghi nhưng sổ phụ chưa cập nhật, đó là ngoại lệ cần xử lý; không thể coi là thành công chỉ vì một màn hình hiển thị đúng.

## 5. Giao dịch tiền gửi: nhận tiền mặt vào tài khoản khách hàng

Khách hàng nộp 10.000.000 VND tiền mặt vào tài khoản thanh toán.

Tác động nghiệp vụ:

- Số dư tài khoản tiền gửi khách hàng tăng 10.000.000 VND.
- Nghĩa vụ tiền gửi của ngân hàng tăng 10.000.000 VND.
- Tiền mặt tại quỹ của ngân hàng tăng 10.000.000 VND.
- Không phát sinh doanh thu chỉ vì nhận tiền gửi.

Bút toán minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền mặt tại quỹ | Nợ | 10.000.000 VND |
| Tiền gửi khách hàng – tài khoản thanh toán | Có | 10.000.000 VND |

Trên sổ phụ khách hàng, giao dịch được thể hiện là khoản ghi Có 10.000.000 VND. Trên GL, tài khoản tiền mặt tăng bên Nợ và tài khoản tiền gửi khách hàng tăng bên Có. Hai góc nhìn phải nối bằng cùng mã giao dịch.

### Nộp tiền qua tài khoản nhận hộ/điểm giao dịch

Nếu tiền được nhận qua đối tác hoặc điểm thu hộ, có thể phát sinh tài khoản tiền nhận chờ chuyển/clearing trước khi ghi tăng tài khoản khách hàng. Khi đó phải xác định thời điểm khách hàng được ghi Có, ngày giá trị và bên chịu rủi ro trong thời gian tiền đang chuyển. Không ghi Có khách hàng chỉ dựa trên biên nhận của đối tác nếu quy tắc yêu cầu xác nhận tiền thực nhận.

## 6. Giao dịch rút tiền mặt từ tài khoản khách hàng

Khách hàng rút 3.000.000 VND tại quầy.

Tác động:

- Số dư tiền gửi khách hàng giảm 3.000.000 VND.
- Nghĩa vụ tiền gửi của ngân hàng giảm.
- Tiền mặt tại quỹ giảm 3.000.000 VND.

Bút toán minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản thanh toán | Nợ | 3.000.000 VND |
| Tiền mặt tại quỹ | Có | 3.000.000 VND |

Nếu giao dịch có phí 5.000 VND thu từ tài khoản, ghi thêm:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản thanh toán | Nợ | 5.000 VND |
| Thu nhập phí/phải thu phí | Có | 5.000 VND |

Không cộng phí vào số tiền khách hàng nhận tiền mặt nếu phí được thu riêng; cũng không ghi giảm tiền mặt quỹ theo tổng 3.005.000 VND khi khách hàng thực nhận chỉ 3.000.000 VND.

## 7. Chuyển khoản giữa hai tài khoản cùng ngân hàng

Khách hàng A chuyển 5.000.000 VND từ tài khoản thanh toán A sang tài khoản thanh toán B tại cùng ngân hàng.

Tác động trên sổ phụ:

| Tài khoản khách hàng | Tác động | Số tiền |
|---|---|---:|
| A – tài khoản nguồn | Ghi Nợ, giảm tiền gửi | 5.000.000 VND |
| B – tài khoản thụ hưởng | Ghi Có, tăng tiền gửi | 5.000.000 VND |

Bút toán minh họa trên GL:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản A/nhóm kiểm soát nguồn | Nợ | 5.000.000 VND |
| Tiền gửi khách hàng – tài khoản B/nhóm kiểm soát nhận | Có | 5.000.000 VND |

Nếu A và B cùng thuộc một tài khoản kiểm soát GL, tổng biến động ròng của tài khoản kiểm soát có thể bằng 0. Dù vậy, sổ phụ vẫn phải ghi Nợ A và ghi Có B. Nếu hai tài khoản thuộc các nhóm sản phẩm hoặc tài khoản GL khác nhau, GL thể hiện giảm nghĩa vụ của nhóm nguồn và tăng nghĩa vụ của nhóm nhận.

### Phí chuyển khoản

Nếu phí là 3.000 VND và thu từ tài khoản A, phải có thêm bút toán ghi Nợ tiền gửi khách hàng 3.000 VND và ghi Có thu nhập/phải thu phí. Không làm giảm số tiền ghi Có cho B trừ khi điều khoản quy định phí được khấu trừ từ số tiền chuyển.

### Không tạo tiền mới hoặc làm mất tiền

Chuyển khoản nội bộ không làm tăng tổng nghĩa vụ tiền gửi của ngân hàng trước khi tính phí. Một tài khoản giảm 5 triệu, tài khoản khác tăng 5 triệu. Nếu tổng sổ phụ tăng 5 triệu mà không có nguồn tiền hoặc bút toán tương ứng, cần điều tra ghi Có trùng.

## 8. Chuyển tiền ra ngân hàng khác

Khách hàng A chuyển 8.000.000 VND đến tài khoản tại ngân hàng B. Trong mô hình minh họa, khi ngân hàng ghi Nợ tài khoản khách hàng và chờ quyết toán liên ngân hàng:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 8.000.000 VND |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 8.000.000 VND |

Khi thanh toán qua tài khoản tại ngân hàng khác/nostro:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 8.000.000 VND |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 8.000.000 VND |

Ở thời điểm đầu, nợ phải trả tiền gửi khách hàng giảm và nghĩa vụ thanh toán liên ngân hàng tăng. Khi quyết toán, nghĩa vụ clearing giảm và tài sản tiền gửi tại ngân hàng khác giảm.

Một số mô hình ghi Nợ trực tiếp tài khoản thanh toán tại ngân hàng khác khi quyết toán hoặc dùng tài khoản clearing khác. Phải chọn đúng mô hình của sản phẩm và không ghi cả hai cách cho cùng một giao dịch.

### Phí chuyển tiền liên ngân hàng

Phí phải được hạch toán riêng theo biểu phí. Nếu khách hàng chịu phí 3.000 VND ngoài số tiền chuyển, tài khoản khách hàng bị ghi Nợ tổng 8.003.000 VND, nhưng clearing chỉ phản ánh số tiền chuyển 8.000.000 VND. Nếu phí do người thụ hưởng chịu hoặc bị khấu trừ trên đường thanh toán, phải đối chiếu số tiền lệnh và số tiền thực nhận.

## 9. Tiền chuyển đến từ ngân hàng khác

Khi ngân hàng nhận được 12.000.000 VND chuyển đến cho khách hàng B, bút toán phụ thuộc thời điểm ngân hàng ghi Có tài khoản khách hàng.

Nếu ngân hàng ghi Có khách hàng khi nhận thông tin thanh toán hợp lệ và ghi nhận khoản phải thu clearing trước khi tiền quyết toán:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Phải thu thanh toán liên ngân hàng/clearing | Nợ | 12.000.000 VND |
| Tiền gửi khách hàng B | Có | 12.000.000 VND |

Khi nhận tiền quyết toán:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Nợ | 12.000.000 VND |
| Phải thu thanh toán liên ngân hàng/clearing | Có | 12.000.000 VND |

Nếu ngân hàng chỉ ghi Có khách hàng sau khi tiền đã quyết toán, bút toán có thể là Nợ nostro/Có tiền gửi khách hàng trực tiếp. Không ghi nhận cả khoản phải thu clearing và tiền nostro như hai nguồn tiền độc lập cho cùng khoản chuyển đến.

### Tiền đến chưa xác định được người nhận

Nếu tiền đã nhận nhưng thiếu thông tin tài khoản thụ hưởng, ghi nhận vào tài khoản chờ xử lý phù hợp và mở tra soát. Không tự ghi Có một tài khoản khách hàng dựa trên số tiền gần đúng hoặc tên gần giống. Khi xác định được người nhận, chuyển từ tài khoản chờ sang tài khoản khách hàng bằng bút toán liên kết.

## 10. Giải ngân khoản vay vào tài khoản tiền gửi khách hàng

Ngân hàng phê duyệt và giải ngân 100.000.000 VND vào tài khoản thanh toán của khách hàng.

Tác động:

- Tài sản cho vay/phải thu khách hàng tăng 100.000.000 VND.
- Nợ phải trả tiền gửi khách hàng tăng 100.000.000 VND.
- Tài khoản thanh toán của khách hàng được ghi Có 100.000.000 VND.

Bút toán minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Cho vay khách hàng – dư nợ gốc | Nợ | 100.000.000 VND |
| Tiền gửi khách hàng – tài khoản thanh toán | Có | 100.000.000 VND |

Không ghi nhận khoản vay chỉ trên tài khoản tiền gửi. Nếu tài khoản tiền gửi đã được ghi Có nhưng GL cho vay chưa tăng, hồ sơ giải ngân bị lệch. Nếu GL cho vay đã tăng nhưng tài khoản khách hàng chưa nhận tiền, phải xác định khoản tiền đang chờ giải ngân/clearing và trạng thái giải ngân thực tế.

### Giải ngân cho bên thụ hưởng bên ngoài

Nếu ngân hàng giải ngân trực tiếp cho nhà cung cấp, không ghi Có tài khoản tiền gửi khách hàng nếu khách hàng không nhận tiền vào tài khoản. Bút toán có thể ghi Nợ dư nợ cho vay và Có tài khoản thanh toán/clearing/nostro theo luồng chuyển tiền. Hồ sơ khoản vay vẫn ghi nhận giải ngân cho khách hàng theo hợp đồng, còn tài khoản tiền gửi không phát sinh nếu không có dòng tiền qua tài khoản đó.

## 11. Thu nợ gốc và lãi từ tài khoản tiền gửi

Khách hàng trả 20.000.000 VND gồm 18.000.000 VND gốc và 2.000.000 VND lãi đã được ghi nhận phải thu.

Tác động:

- Tiền gửi khách hàng giảm 20.000.000 VND.
- Dư nợ gốc cho vay giảm 18.000.000 VND.
- Lãi phải thu giảm 2.000.000 VND.

Bút toán minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 20.000.000 VND |
| Cho vay khách hàng – dư nợ gốc | Có | 18.000.000 VND |
| Lãi phải thu | Có | 2.000.000 VND |

Nếu lãi chưa được ghi nhận phải thu và chính sách cho phép ghi nhận khi thu, phần lãi có thể ghi Có thu nhập lãi thay vì Có lãi phải thu. Không vừa ghi Có lãi phải thu vừa ghi Có thu nhập lãi cho cùng một khoản lãi.

### Phân bổ khoản thu một phần

Nếu khách hàng chỉ trả 10.000.000 VND, phải phân bổ theo thứ tự thu nợ trong hợp đồng/chính sách. Ví dụ nếu ưu tiên phí, lãi rồi gốc thì không được tự ghi giảm gốc 10 triệu khi phần tiền phải dùng để thanh toán lãi/phí đến hạn. Sổ phụ khoản vay, tài khoản tiền gửi và GL phải cùng phản ánh kết quả phân bổ.

## 12. Hạch toán lãi tiền gửi và phí ngân hàng

### Trả lãi tiền gửi

Ngân hàng trả lãi 500.000 VND vào tài khoản thanh toán của khách hàng:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Chi phí lãi tiền gửi | Nợ | 500.000 VND |
| Tiền gửi khách hàng | Có | 500.000 VND |

Nếu lãi đã được trích trước vào tài khoản phải trả lãi, khi trả thực tế phải giảm khoản phải trả lãi thay vì ghi chi phí lãi lần thứ hai.

### Thu phí dịch vụ

Ngân hàng thu phí 50.000 VND từ tài khoản khách hàng:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 50.000 VND |
| Thu nhập phí dịch vụ | Có | 50.000 VND |

Nếu phí chưa thu và được ghi nhận phải thu, sử dụng tài khoản phải thu phí theo chính sách. Khi thu sau đó, ghi giảm phải thu và giảm tiền gửi khách hàng; không ghi nhận thu nhập phí lần hai.

Thuế gián thu hoặc khoản phải nộp liên quan đến phí phải được tách theo quy định, không gộp toàn bộ phí vào thu nhập nếu có nghĩa vụ nộp thuế.

## 13. Giữ chỗ, phong tỏa và số dư khả dụng không đồng nghĩa với ghi sổ

Khách hàng có thể thấy số dư khả dụng giảm trước khi số dư sổ cái thay đổi. Điều này thường xảy ra khi ngân hàng giữ chỗ tiền cho một giao dịch chờ xử lý hoặc phong tỏa theo yêu cầu hợp lệ.

| Chỉ tiêu | Ý nghĩa |
|---|---|
| Số dư sổ cái (ledger balance) | Số dư đã được ghi nhận bằng bút toán trên tài khoản |
| Số dư khả dụng (available balance) | Số tiền khách hàng có thể sử dụng sau khi trừ hold/phong tỏa và xét hạn mức |
| Hold | Khoản tiền được dành cho một giao dịch, chưa nhất thiết đã ghi Nợ |
| Phong tỏa | Hạn chế sử dụng tiền theo căn cứ và phạm vi xác định |
| Số dư theo ngày giá trị | Số dư được xác định theo ngày hiệu lực tài chính phục vụ tính lãi/đối soát |

Ví dụ số dư sổ cái 50.000.000 VND, hold chuyển tiền 8.000.000 VND:

| Giai đoạn | Số dư sổ cái | Hold | Số dư khả dụng |
|---|---:|---:|---:|
| Trước hold | 50.000.000 | 0 | 50.000.000 |
| Đã hold | 50.000.000 | 8.000.000 | 42.000.000 |
| Ghi Nợ thành công và giải phóng hold | 42.000.000 | 0 | 42.000.000 |
| Giao dịch thất bại, chưa ghi Nợ và giải phóng hold | 50.000.000 | 0 | 50.000.000 |

Không ghi Nợ tài khoản khách hàng chỉ vì đã tạo hold nếu cơ chế hold không phải bút toán. Khi chuyển từ hold sang ghi sổ, phải giải phóng hold đúng một lần. Nếu giữ hold sau khi ghi Nợ, số dư khả dụng bị giảm hai lần.

## 14. Ngày hạch toán, ngày giá trị và lãi phát sinh

Ngày hạch toán và ngày giá trị có thể khác nhau:

- Ngày tạo yêu cầu: thời điểm khách hàng khởi tạo giao dịch.
- Ngày hạch toán (posting date): ngày bút toán được ghi vào sổ.
- Ngày nghiệp vụ (business date): ngày xử lý kế toán theo lịch ngân hàng.
- Ngày giá trị (value date): ngày có hiệu lực tính lãi hoặc hiệu lực tài chính theo quy tắc sản phẩm.
- Ngày quyết toán (settlement date): ngày dòng tiền được quyết toán giữa các bên.

Ví dụ khách hàng nộp tiền sau giờ cut-off. Giao dịch được tiếp nhận ngày 30/06 nhưng hạch toán/ngày giá trị có thể là 01/07 theo quy tắc sản phẩm. Số dư sổ cái trên báo cáo cuối ngày 30/06 và số dư tính lãi phải phản ánh đúng từng mốc; không sửa ngày để làm khớp báo cáo.

Nếu ngân hàng điều chỉnh ngày giá trị do lỗi xử lý, phải có căn cứ, phê duyệt, mã điều chỉnh và bút toán/điều chỉnh lãi liên quan. Không chỉ thay ngày trên lịch sử giao dịch mà bỏ qua số dư theo ngày và lãi đã tính.

## 15. Giao dịch ngoại tệ và tài khoản GL theo đồng tiền

Không cộng trực tiếp số dư USD và VND. Mỗi tài khoản khách hàng và tài khoản GL phải giữ đồng tiền gốc, số tiền gốc và thông tin quy đổi.

Với giao dịch đổi ngoại tệ, cần xác định:

- Tài khoản nguồn và tài khoản nhận.
- Đồng tiền ghi Nợ và đồng tiền ghi Có.
- Tỷ giá mua/bán áp dụng và thời điểm chốt.
- Số tiền quy đổi, quy tắc làm tròn và chênh lệch.
- Tài khoản vị thế/clearing ngoại tệ và tài khoản thu nhập/chi phí tỷ giá.
- Ngày giá trị và thời điểm quyết toán.

Ví dụ khách hàng bán 1.000 USD để nhận VND theo tỷ giá 25.000 VND/USD. Tài khoản USD bị ghi Nợ 1.000 USD; tài khoản VND được ghi Có 25.000.000 VND trước phí/thuế nếu có. Sổ cái phải ghi nhận từng đồng tiền và phần chênh lệch theo cơ chế FX của ngân hàng. Không ghi một bút toán cân bằng bằng cách cộng 1.000 USD với 25 triệu VND như cùng đơn vị.

Nếu có chênh lệch tỷ giá do thay đổi tỷ giá giữa thời điểm giao dịch và quyết toán, phải xác định bên chịu và cách ghi nhận theo chính sách. Không tự điều chỉnh số tiền gốc khách hàng đã xác nhận nếu không có căn cứ hợp đồng.

## 16. Clearing, tài khoản trung gian và suspense

Tài khoản clearing dùng để theo dõi nghĩa vụ phải thu/phải trả trong quá trình thanh toán hoặc đối chiếu giữa các hệ thống. Tài khoản suspense dùng cho khoản chưa xác định đúng đối tượng hoặc bản chất kế toán. Hai loại tài khoản này không phải nơi để giữ sai lệch vô thời hạn.

### Clearing

Ví dụ chuyển tiền ra:

1. Ghi Nợ tài khoản khách hàng và Có phải trả clearing.
2. Khi quyết toán, ghi Nợ clearing và Có tài khoản nostro.

Số dư clearing cuối ngày phải khớp các lệnh chưa quyết toán, khoản đang đối chiếu hoặc khoản đã có xác nhận nhưng chưa hoàn tất bút toán. Không để khoản đã quyết toán vẫn treo trong clearing.

### Suspense

Ví dụ ngân hàng nhận 2.000.000 VND nhưng thiếu thông tin tài khoản thụ hưởng:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán/clearing nhận tiền | Nợ | 2.000.000 VND |
| Tiền nhận chờ xác định người hưởng (suspense liability) | Có | 2.000.000 VND |

Khi xác minh đúng người nhận, chuyển từ suspense sang tiền gửi khách hàng bằng bút toán liên kết. Nếu tiền phải trả lại, tạo bút toán trả lại theo kết quả tra soát. Không tự ghi Có tài khoản khách hàng chỉ để làm hết số dư suspense.

### Tuổi tồn và người xử lý

Mỗi số dư suspense/clearing phải có mã giao dịch, nguyên nhân, đồng tiền, ngày phát sinh, chủ xử lý, thời hạn và hướng xử lý. Báo cáo tuổi tồn phải tách khoản trong thời gian xử lý bình thường với khoản quá hạn cần escalations.

## 17. Bút toán đảo, hoàn tiền và điều chỉnh

Nếu giao dịch đã ghi sổ sai hoặc bị trả lại, không xóa dòng bút toán gốc. Tạo bút toán đảo/điều chỉnh có tham chiếu đến giao dịch gốc để bảo toàn lịch sử.

### Đảo giao dịch chuyển khoản nội bộ

Giao dịch gốc:

| Tài khoản | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng A | Nợ | 5.000.000 VND |
| Tiền gửi khách hàng B | Có | 5.000.000 VND |

Nếu giao dịch phải đảo hoàn toàn và có căn cứ hợp lệ:

| Tài khoản | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng B | Nợ | 5.000.000 VND |
| Tiền gửi khách hàng A | Có | 5.000.000 VND |

Bút toán đảo có mã riêng, tham chiếu TX gốc và lý do. Nếu B đã rút hoặc sử dụng tiền, việc thu hồi có thể không thực hiện được ngay; phải theo quy trình xử lý khoản phải thu/tra soát, không ghi Có lại A nếu ngân hàng chưa có căn cứ hoàn tiền.

### Điều chỉnh một phần

Nếu chỉ sai 100.000 VND phí, chỉ đảo/điều chỉnh phần phí sai. Không đảo toàn bộ giao dịch 5 triệu nếu phần chuyển tiền chính xác và đã quyết toán. Bút toán điều chỉnh phải liên kết đúng tài khoản thu phí và tài khoản khách hàng.

### Hoàn tiền không đồng nghĩa với xóa giao dịch gốc

Sao kê có thể thể hiện giao dịch ghi Nợ ở kỳ trước và dòng ghi Có hoàn tiền ở kỳ sau. Số dư thay đổi theo hai sự kiện. Không xóa dòng gốc khỏi lịch sử hoặc sửa số dư quá khứ mà không có quy trình điều chỉnh ngày giá trị và báo cáo.

## 18. Retry cùng yêu cầu và hai giao dịch hợp lệ độc lập

Trong môi trường quầy, ứng dụng và xử lý theo lô, cùng một lệnh có thể được gửi lại do timeout. Nhưng khách hàng cũng có thể chủ động thực hiện hai giao dịch cùng số tiền và cùng tài khoản nhận. Kế toán phải nhận diện đúng để không ghi sổ trùng hoặc gộp mất giao dịch hợp lệ.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Retry cùng mã giao dịch | Cùng transaction ID/idempotency key và cùng nội dung | Trả trạng thái gốc; không tạo bút toán thứ hai |
| Cùng mã nhưng đổi số tiền/tài khoản | Payload khác giao dịch đã lưu | Báo xung đột; không ghi đè |
| Hai lệnh hợp lệ độc lập | Hai mã yêu cầu riêng và hai chỉ thị hợp lệ | Ghi sổ hai giao dịch riêng nếu đủ điều kiện |
| Timeout sau khi ghi sổ | Không nhận được phản hồi nhưng journal đã tồn tại | Tra cứu journal gốc; không post lại |
| Retry từ lô sau khi một số dòng đã thành công | Lô được gửi lại | Xử lý từng dòng theo mã riêng; dòng đã thành công không ghi lần hai |
| Giao dịch bị trả lại | Có thông điệp trả lại liên kết lệnh gốc | Ghi bút toán hoàn/đảo theo kết quả thực tế |

### Ví dụ retry

Khách hàng gửi TX-900 chuyển 5.000.000 VND. Core banking đã ghi Nợ tài khoản nguồn, tạo journal J-900 và gửi lệnh thanh toán; phản hồi về kênh bị timeout. Khách hàng bấm gửi lại TX-900.

Kết quả đúng:

- Tra cứu TX-900 và journal J-900.
- Trả trạng thái giao dịch gốc.
- Không ghi Nợ tài khoản khách hàng lần hai.
- Không tạo journal mới cho cùng yêu cầu.
- Không tạo thêm khoản phải trả clearing.
- Tiếp tục tra soát trạng thái thanh toán nếu kết quả cuối chưa rõ.

### Hai lệnh hợp lệ cùng số tiền

Khách hàng tạo TX-901 và TX-902, mỗi lệnh chuyển 5.000.000 VND đến cùng người thụ hưởng nhưng để thanh toán hai hóa đơn riêng. Hai mã, hai chỉ thị và hai lần xác nhận độc lập. Ngân hàng phải ghi Nợ tổng 10.000.000 VND cộng phí theo chính sách và tạo hai bộ bút toán riêng.

Không gộp TX-901 và TX-902 thành một giao dịch chỉ vì cùng số tiền và người nhận. Cũng không coi TX-900 retry là giao dịch mới chỉ vì khách hàng đã bấm lại.

## 19. Kiểm soát bộ bút toán cân bằng và mapping tài khoản

Mỗi journal phải có tổng Nợ bằng tổng Có trong cùng đồng tiền hoặc theo cơ chế quy đổi/đồng tiền chức năng được quy định. Một nghiệp vụ có thể có nhiều dòng Nợ/Có, nhưng phải giải thích được mỗi dòng đại diện cho thành phần nào.

Các kiểm soát mapping:

- Loại sản phẩm và loại giao dịch xác định nhóm tài khoản GL.
- Đồng tiền xác định tài khoản GL/tiểu khoản phù hợp.
- Chi nhánh/pháp nhân xác định chiều phân tích nếu ngân hàng quản lý theo đơn vị.
- Tài khoản khách hàng ánh xạ đúng tài khoản kiểm soát.
- Phí, thuế, lãi, gốc và clearing được tách đúng bản chất.
- Journal không được ghi vào tài khoản đã đóng hoặc không còn hiệu lực.
- Thay đổi mapping phải có phiên bản, ngày hiệu lực và phê duyệt.

### Ví dụ kiểm tra cân bằng

Nộp tiền mặt 10 triệu:

- Nợ tiền mặt: 10 triệu.
- Có tiền gửi khách hàng: 10 triệu.

Tổng Nợ = tổng Có = 10 triệu.

Thu nợ vay 20 triệu gồm 18 triệu gốc và 2 triệu lãi phải thu:

- Nợ tiền gửi khách hàng: 20 triệu.
- Có dư nợ cho vay: 18 triệu.
- Có lãi phải thu: 2 triệu.

Tổng Nợ = tổng Có = 20 triệu.

Không dùng một dòng “đối ứng tạm” để làm journal cân bằng khi chưa biết bản chất. Nếu chưa xác định được tài khoản đúng, dùng suspense theo quy trình có chủ sở hữu và thời hạn.

## 20. Đối chiếu sổ phụ khách hàng với GL

Đối chiếu phải thực hiện theo cùng phạm vi:

- Pháp nhân và chi nhánh nếu có phân tách.
- Loại sản phẩm và tài khoản kiểm soát.
- Đồng tiền.
- Ngày nghiệp vụ/ngày hạch toán.
- Trạng thái bút toán (đã post, đang chờ, đã đảo).
- Các khoản điều chỉnh và số dư chuyển tiếp.

### Đối chiếu tiền gửi khách hàng

Tổng số dư các tài khoản tiền gửi khách hàng thuộc cùng nhóm kiểm soát phải khớp số dư tài khoản GL tiền gửi tương ứng. Vì tiền gửi là nợ phải trả, số dư thông thường là Có. Nếu có tài khoản thấu chi hoặc số dư Nợ đặc biệt, phải phân loại đúng tài khoản và chính sách trình bày; không tự bù trừ với tiền gửi Có của khách hàng khác.

### Đối chiếu khoản vay

Tổng dư nợ gốc theo sổ phụ khoản vay phải khớp GL cho vay khách hàng theo sản phẩm/đồng tiền/pháp nhân. Lãi phải thu, lãi dự thu, phí phải thu, lãi quá hạn và dự phòng có thể nằm ở các tài khoản GL riêng; không cộng tất cả vào dư nợ gốc.

### Đối chiếu giao dịch

Với từng giao dịch:

1. Sổ phụ có dòng ghi Nợ/Có đúng số tiền và đồng tiền.
2. Journal có đủ dòng đối ứng và cân bằng.
3. Tài khoản GL đúng mapping.
4. Clearing/nostro khớp trạng thái thanh toán nếu là giao dịch liên ngân hàng.
5. Số dư trước/sau giao dịch tính đúng.
6. Phí, thuế, lãi được tách đúng.
7. Bút toán đảo/hoàn liên kết đúng journal gốc.

## 21. Công thức kiểm soát số dư và biến động

Không dùng một công thức “số dư đầu + tiền vào - tiền ra” cho mọi loại tài khoản GL mà không xét chiều Nợ/Có và bản chất tài khoản.

### Số dư sổ phụ tài khoản tiền gửi

Theo góc nhìn khách hàng:

Số dư cuối = Số dư đầu + Tổng ghi Có khách hàng - Tổng ghi Nợ khách hàng

Đây là cách trình bày phổ biến của tài khoản tiền gửi; các khoản hold/phong tỏa không nhất thiết làm thay đổi số dư sổ phụ đã ghi sổ.

### Số dư GL theo bản chất tài khoản

Với tài khoản có số dư thông thường bên Nợ (ví dụ tiền mặt, cho vay):

Số dư Nợ cuối = Số dư Nợ đầu + Phát sinh Nợ - Phát sinh Có

Với tài khoản có số dư thông thường bên Có (ví dụ tiền gửi khách hàng, phải trả):

Số dư Có cuối = Số dư Có đầu + Phát sinh Có - Phát sinh Nợ

Nếu phát sinh vượt chiều số dư thông thường, cần xác định đó là số dư ngược tính chất, tài khoản ngoại lệ hay lỗi phân loại; không tự đổi dấu để che chênh lệch.

### Số dư khả dụng

Số dư khả dụng = Số dư sổ phụ đã ghi sổ - Hold - Phong tỏa/hạn chế + Hạn mức được phép sử dụng (nếu có)

Hạn mức thấu chi chỉ được cộng khi còn hiệu lực và giao dịch thuộc phạm vi được sử dụng. Không cộng hạn mức tín dụng chung hoặc hạn mức chưa được cấp cho tài khoản thanh toán.

## 22. Đối soát cuối ngày và xử lý chênh lệch

Cuối ngày, ngân hàng phải đối chiếu hệ thống giao dịch, sổ phụ, GL, clearing, nostro, tài khoản phí và các tài khoản chờ.

| Nhóm chênh lệch | Ví dụ | Hướng xử lý |
|---|---|---|
| Sổ phụ có, GL thiếu | Tài khoản khách hàng đã ghi Nợ nhưng control account không có journal | Xác định giao dịch chưa post GL, lỗi batch hoặc mapping; không tạo giao dịch khách hàng lần hai |
| GL có, sổ phụ thiếu | GL đã ghi nhưng tài khoản khách hàng chưa thay đổi | Kiểm tra mapping/subledger interface; đưa vào ngoại lệ có mã |
| Journal không cân bằng | Tổng Nợ khác tổng Có | Chặn hoàn tất hoặc đưa vào quy trình xử lý journal lỗi; không dùng bút toán giả |
| Clearing còn treo | Lệnh đã quyết toán nhưng clearing chưa giảm | Đối chiếu mã thanh toán và bút toán settlement |
| Nostro lệch | Sao kê ngân hàng đại lý khác số dư nội bộ | Tra soát theo ngày giá trị, phí, tỷ giá và mã giao dịch |
| Suspense quá hạn | Tiền chưa xác định người hưởng | Gán chủ xử lý, tra soát và xử lý theo thời hạn |
| Phí sai | Sổ phụ bị thu phí nhưng GL thu nhập/phải thu không khớp | Kiểm tra biểu phí, thuế và bút toán |
| Đảo thiếu liên kết | Có bút toán Có lại khách hàng nhưng không tham chiếu giao dịch gốc | Tra soát và bổ sung liên kết theo quy trình |

### Báo cáo chênh lệch cần có

- Mã giao dịch và journal ID.
- Tài khoản khách hàng và GL liên quan.
- Số tiền, đồng tiền và ngày hạch toán/ngày giá trị.
- Trạng thái sổ phụ, GL và clearing.
- Số dư trước/sau theo từng hệ thống.
- Loại chênh lệch và thời điểm phát hiện.
- Người/đơn vị chịu trách nhiệm.
- Thời hạn xử lý và trạng thái giải quyết.

Không xóa chênh lệch bằng cách sửa trực tiếp số dư khách hàng hoặc ghi một khoản vào suspense mà không có căn cứ. Mọi điều chỉnh phải có bút toán và liên kết nguồn.

## 23. Tải cao, ghi sổ theo lô và tính đúng của số dư

Cuối ngày, ngày trả lương hoặc kỳ thu nợ, ngân hàng có thể xử lý lượng lớn giao dịch cùng lúc. Số dư sổ phụ, GL và clearing phải nhất quán ngay cả khi các giao dịch được ghi theo lô.

Yêu cầu nghiệp vụ:

- Mỗi giao dịch có transaction ID duy nhất và mỗi bộ bút toán có journal ID riêng.
- Một yêu cầu retry cùng mã không tạo thêm sổ phụ entry hoặc journal.
- Hai giao dịch độc lập có mã riêng được ghi nhận riêng, kể cả khi cùng số tiền/tài khoản.
- Tài khoản khách hàng và GL control phải được cập nhật theo cùng business event hoặc có trạng thái chờ đối chiếu rõ ràng.
- Tổng Nợ bằng tổng Có cho từng journal và batch theo quy tắc.
- Batch ghi sổ có mã, ngày nghiệp vụ, số dòng, tổng tiền theo đồng tiền và trạng thái hoàn tất.
- Giao dịch lỗi giữa batch phải được tách rõ: đã post, chưa post, đang chờ hoặc đã đảo.
- Không chạy lại toàn batch khiến các dòng đã thành công bị ghi sổ lần hai.
- Số dư khả dụng phải tính đúng hold, phong tỏa và giao dịch đã post.
- Clearing/nostro phải đối chiếu với trạng thái thanh toán cuối.
- Suspense phải có tuổi tồn, chủ xử lý và thời hạn.
- Báo cáo cuối ngày phải phân biệt lỗi hiển thị, lỗi sổ phụ, lỗi GL và lỗi thanh toán.

### Ví dụ chạy lại batch

Một batch có 1.000 lệnh chuyển tiền. 990 lệnh đã ghi sổ thành công, 5 lệnh bị từ chối trước ghi sổ và 5 lệnh đang chờ xác nhận clearing. Khi batch timeout, không được chạy lại 1.000 lệnh như giao dịch mới.

Hệ thống phải:

- Giữ kết quả 990 lệnh đã ghi sổ và không post lại.
- Giữ 5 lệnh từ chối ở trạng thái thất bại; giải phóng hold nếu có.
- Tra soát 5 lệnh đang chờ theo transaction ID/journal ID và mã clearing.
- Chỉ tiếp tục các lệnh chưa được ghi sổ khi đã xác định rõ trạng thái.
- Đối chiếu tổng số dòng, tổng Nợ/Có và số dư theo từng đồng tiền.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian từ tiếp nhận đến ghi sổ sổ phụ.
2. Thời gian từ sổ phụ đến GL control account.
3. Thời gian hoàn tất batch.
4. Thời gian cập nhật số dư khả dụng.
5. Thời gian xác nhận clearing/nostro.
6. Thời gian phát hiện và xử lý journal thiếu/trùng.
7. Thời gian giải phóng hold và xử lý suspense.

SLA cần quy định p95/p99 theo loại giao dịch và kênh, tỷ lệ ghi sổ đúng hạn, tỷ lệ lệch sổ phụ-GL, journal không cân bằng, clearing treo, hold quá hạn và tuổi tồn suspense. Không đánh giá đạt chỉ bằng tốc độ phản hồi kênh nếu số dư hoặc bút toán chưa đúng.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra tài khoản khách hàng, tài khoản GL, bút toán, số dư và đối soát. Số tài khoản GL cụ thể và thời điểm ghi nhận phải lấy từ hệ thống tài khoản/chính sách kế toán có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| BL-01 | Nộp tiền mặt 10 triệu vào tài khoản thanh toán | Sổ phụ khách hàng Có 10 triệu; GL Nợ tiền mặt/Có tiền gửi khách hàng |
| BL-02 | Rút tiền mặt 3 triệu | Sổ phụ khách hàng Nợ 3 triệu; GL Nợ tiền gửi/Có tiền mặt |
| BL-03 | Rút 3 triệu và thu phí 5 nghìn | Tiền mặt giảm 3 triệu; tiền gửi giảm tổng 3,005 triệu; phí được ghi nhận riêng |
| BL-04 | Chuyển nội bộ 5 triệu từ A sang B | Sổ phụ A Nợ, B Có; GL phản ánh giảm nghĩa vụ nguồn và tăng nghĩa vụ người nhận |
| BL-05 | A và B cùng ánh xạ một GL control account | Tổng biến động ròng control account bằng 0 nhưng hai sổ phụ vẫn có hai dòng đối ứng |
| BL-06 | A và B thuộc hai nhóm sản phẩm GL khác nhau | Ghi giảm control account nguồn và tăng control account nhận đúng số tiền |
| BL-07 | Chuyển liên ngân hàng 8 triệu khi ghi Nợ nguồn | Nợ tiền gửi khách hàng/Có phải trả clearing theo mô hình minh họa |
| BL-08 | Quyết toán lệnh 8 triệu qua nostro | Nợ clearing/Có nostro; clearing giảm đúng số tiền |
| BL-09 | Nhận tiền liên ngân hàng và ghi Có khách hàng trước settlement | Nợ phải thu clearing/Có tiền gửi khách hàng; khi settlement Nợ nostro/Có clearing |
| BL-10 | Ngân hàng chỉ ghi Có sau khi settlement | Ghi trực tiếp theo dòng tiền thực nhận; không ghi thêm khoản phải thu clearing trùng |
| BL-11 | Tiền đến thiếu thông tin người nhận | Ghi vào suspense/chờ xử lý; không ghi Có tài khoản khách hàng suy đoán |
| BL-12 | Xác minh được chủ thể của khoản tiền suspense | Chuyển suspense sang tài khoản khách hàng bằng journal liên kết |
| BL-13 | Giải ngân khoản vay 100 triệu vào tài khoản thanh toán | Nợ dư nợ cho vay/Có tiền gửi khách hàng |
| BL-14 | Giải ngân trực tiếp cho nhà cung cấp | Ghi tăng khoản vay và ghi giảm tiền/clearing; không ghi Có tài khoản tiền gửi khách hàng nếu không nhận tiền |
| BL-15 | Thu nợ 20 triệu gồm 18 triệu gốc, 2 triệu lãi phải thu | Nợ tiền gửi 20 triệu; Có dư nợ gốc 18 triệu và lãi phải thu 2 triệu |
| BL-16 | Thu lãi đã trích trước | Giảm khoản phải trả/lãi phải thu tương ứng; không ghi nhận chi phí/thu nhập lần hai |
| BL-17 | Trả lãi tiền gửi 500 nghìn | Nợ chi phí lãi hoặc phải trả lãi; Có tiền gửi khách hàng |
| BL-18 | Thu phí 50 nghìn đã được ghi nhận phải thu | Giảm tiền gửi và giảm phải thu phí; không ghi thu nhập phí lần hai |
| BL-19 | Hold 8 triệu trên số dư sổ cái 50 triệu | Sổ cái giữ 50 triệu; khả dụng còn 42 triệu theo giả định |
| BL-20 | Hold chuyển thành ghi Nợ 8 triệu | Giải phóng hold và ghi Nợ đúng một lần; khả dụng còn 42 triệu |
| BL-21 | Giao dịch thất bại trước ghi sổ nhưng có hold | Giải phóng hold; không tạo bút toán hoàn nếu chưa có ghi Nợ |
| BL-22 | Ngày hạch toán khác ngày giá trị | Lưu đúng hai mốc; tính lãi và báo cáo theo quy tắc ngày giá trị |
| BL-23 | Sửa ngày giá trị do lỗi ngân hàng | Có căn cứ, phê duyệt, mã điều chỉnh và xử lý lãi/số dư liên quan |
| BL-24 | Giao dịch đổi 1.000 USD sang VND tại 25.000 | Ghi Nợ 1.000 USD, ghi Có 25 triệu VND trước phí; không cộng hai đồng tiền trực tiếp |
| BL-25 | Phát sinh chênh lệch FX khi quyết toán | Ghi nhận theo tài khoản vị thế/lãi lỗ FX và tỷ giá áp dụng |
| BL-26 | Một journal có nhiều dòng Nợ/Có | Tổng Nợ bằng tổng Có theo đồng tiền/quy tắc quy đổi |
| BL-27 | Mapping tài khoản theo sản phẩm và đồng tiền | Chọn đúng GL control account có hiệu lực tại ngày nghiệp vụ |
| BL-28 | Mapping GL bị thay đổi | Có phiên bản, ngày hiệu lực và phê duyệt; không hồi tố giao dịch cũ trái quy tắc |
| BL-29 | Sổ phụ khách hàng đã ghi Nợ nhưng GL thiếu | Tạo ngoại lệ sổ phụ-GL; không ghi Nợ khách hàng lần hai |
| BL-30 | GL đã ghi nhưng sổ phụ chưa cập nhật | Đưa vào ngoại lệ interface; xác minh và khôi phục tính nhất quán |
| BL-31 | Tổng sổ phụ tiền gửi theo control account | Khớp GL tiền gửi theo sản phẩm, đồng tiền, pháp nhân và ngày |
| BL-32 | Tổng dư nợ gốc sổ phụ khoản vay | Khớp GL cho vay; lãi/phí phải thu được đối chiếu riêng |
| BL-33 | Số dư GL tài sản tăng | Tính số dư theo phát sinh Nợ trừ Có và số dư đầu |
| BL-34 | Số dư GL nợ phải trả tăng | Tính số dư theo phát sinh Có trừ Nợ và số dư đầu |
| BL-35 | Retry cùng transaction ID sau timeout | Trả trạng thái gốc; không tạo sổ phụ entry hoặc journal thứ hai |
| BL-36 | Cùng transaction ID nhưng thay số tiền | Báo xung đột; không ghi đè giao dịch gốc |
| BL-37 | Hai lệnh độc lập 5 triệu cùng người nhận | Ghi hai giao dịch và hai bộ bút toán riêng nếu đủ điều kiện |
| BL-38 | Đảo chuyển khoản nội bộ 5 triệu | Tạo bút toán ngược liên kết gốc; không xóa journal ban đầu |
| BL-39 | Chỉ sai phí 100 nghìn | Chỉ điều chỉnh phần phí sai; không đảo toàn bộ tiền chuyển |
| BL-40 | Chuyển tiền đã ghi Nợ nhưng chưa rõ settlement | Giữ clearing/tra soát theo mã gốc; không gửi lại gây ghi Nợ trùng |
| BL-41 | Tiền đã quyết toán nhưng clearing còn treo | Phát hiện chênh lệch và xử lý bút toán settlement |
| BL-42 | Sao kê nostro khác sổ nội bộ | Đối chiếu mã giao dịch, ngày giá trị, phí và tỷ giá |
| BL-43 | Suspense có số dư quá hạn | Có tuổi tồn, nguyên nhân, chủ xử lý và thời hạn |
| BL-44 | Chạy lại batch có 990 dòng đã post, 5 từ chối, 5 pending | Không post lại dòng đã thành công; giữ nguyên trạng thái các dòng còn lại và tra soát pending |
| BL-45 | Hai giao dịch đồng thời trên cùng tài khoản | Số dư khả dụng/hold được tính tuần tự; không vượt số dư/hạn mức |
| BL-46 | Batch nhiều đồng tiền | Tổng Nợ/Có và báo cáo được đối chiếu riêng theo đồng tiền/quy tắc quy đổi |
| BL-47 | Giao dịch bị trả lại sau khi đã ghi Nợ | Tạo bút toán hoàn/đảo đúng số tiền và ngày giá trị, liên kết giao dịch gốc |
| BL-48 | Đối soát phí và thuế | Khớp số tiền khách hàng bị ghi Nợ, thu nhập phí, thuế/phải nộp và biểu phí |
| BL-49 | Đối soát cuối ngày sổ phụ với GL | Không có chênh lệch chưa được gán mã, chủ xử lý và thời hạn |
| BL-50 | Tải cao có retry, timeout và giao dịch độc lập | Số dư, journal, clearing và trạng thái từng giao dịch vẫn đúng; không ghi trùng |

### Những lỗi nghiệp vụ cần tránh

- Coi tài khoản tiền gửi khách hàng là tài sản của ngân hàng thay vì nợ phải trả.
- Coi mọi tài khoản khách hàng đều là nợ phải trả dù đó có thể là tài khoản khoản vay/phải thu.
- Dùng quy tắc Nợ/Có theo góc nhìn khách hàng cho mọi tài khoản GL.
- Chỉ cập nhật sổ phụ mà không ghi GL control account hoặc ngược lại.
- Gộp hai tài khoản khách hàng cùng GL control thành một dòng rồi làm mất dấu vết người gửi/người nhận.
- Ghi nhận giải ngân khoản vay vào tài khoản tiền gửi nhưng bỏ sót dư nợ cho vay.
- Thu nợ gốc/lãi nhưng phân bổ sai thành phần hoặc ghi nhận lãi hai lần.
- Coi hold là bút toán ghi Nợ dù cơ chế chỉ làm giảm khả dụng.
- Giữ hold sau khi ghi sổ hoặc giải phóng hold hai lần.
- Ghi nhận tiền đến chưa rõ người nhận vào một tài khoản khách hàng không có căn cứ.
- Để clearing/suspense treo không có chủ xử lý và thời hạn.
- Cộng trực tiếp các số tiền khác đồng tiền để làm cân journal.
- Chạy lại batch khiến giao dịch đã post bị ghi lần hai.
- Xóa bút toán gốc khi đảo/hoàn thay vì tạo bút toán liên kết.
- Coi timeout là thất bại và gửi lệnh mới khi giao dịch gốc đã ghi sổ.
- Gộp hai lệnh hợp lệ cùng số tiền thành một giao dịch trùng.
- Đối chiếu tổng số dư mà không cùng phạm vi sản phẩm, đồng tiền, pháp nhân và ngày hạch toán.

Một giao dịch được ghi sổ đúng khi sổ phụ phản ánh chính xác tài khoản khách hàng bị tác động, GL phản ánh đúng bản chất tài sản/nợ phải trả/thu nhập/chi phí, journal cân bằng và các tài khoản clearing được xử lý theo trạng thái thanh toán. Retry cùng yêu cầu không tạo thêm bút toán; hai giao dịch độc lập phải có hai dấu vết và tác động riêng. Đối soát cuối ngày phải nối được từng biến động số dư với transaction ID, journal ID, mapping tài khoản và bằng chứng thanh toán.
