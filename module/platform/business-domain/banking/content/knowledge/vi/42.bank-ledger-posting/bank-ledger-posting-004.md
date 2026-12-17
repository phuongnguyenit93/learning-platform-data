# Nguyên tắc cân đối hai vế của bộ bút toán

Trong sổ cái ngân hàng, mỗi nghiệp vụ ghi sổ phải phản ánh đồng thời nguồn hình thành và nơi sử dụng giá trị. Tổng phát sinh Nợ của một bộ bút toán phải bằng tổng phát sinh Có theo đồng tiền hạch toán và quy tắc quy đổi được áp dụng. Nguyên tắc này giúp sổ cái giữ cân đối khi ngân hàng nhận tiền gửi, giải ngân, thu nợ, chuyển tiền, thu phí, thanh toán liên ngân hàng hoặc điều chỉnh giao dịch.

Cân đối Nợ/Có là điều kiện cần của một bộ bút toán, nhưng chưa đủ để kết luận nghiệp vụ đúng. Một bộ bút toán vẫn có thể cân bằng dù ghi nhầm tài khoản khách hàng, sai khoản vay, sai người thụ hưởng, sai ngày giá trị hoặc ghi nhận trùng. Vì vậy, ngân hàng phải kiểm tra đồng thời tính cân đối kế toán, tính đúng của đối tượng nghiệp vụ, số dư, hạn mức, quyền phê duyệt và trạng thái giao dịch.

Bài này giải thích nguyên tắc cân đối từ góc nhìn sổ cái ngân hàng, sử dụng các giao dịch tiền gửi, chuyển tiền, giải ngân, thu nợ, lãi/phí, ngoại tệ và tài khoản trung gian. Các tài khoản và số liệu là ví dụ minh họa; sơ đồ tài khoản thực tế phải theo hệ thống tài khoản, chính sách kế toán và quy định áp dụng của ngân hàng.

## 1. Bộ bút toán và nguyên tắc cân đối

Một giao dịch ngân hàng có thể tạo một hoặc nhiều dòng bút toán. Các dòng đó hợp thành một bộ bút toán có cùng mã tham chiếu nghiệp vụ.

| Thành phần | Ý nghĩa |
|---|---|
| Mã giao dịch | Nhận diện chỉ thị hoặc nghiệp vụ khách hàng. |
| Mã bộ bút toán | Nhận diện tập hợp dòng Nợ/Có được ghi nhận cùng nghiệp vụ. |
| Ngày hạch toán | Ngày giao dịch được ghi vào sổ kế toán. |
| Ngày giá trị | Ngày dùng để xác định hiệu lực số dư/lãi theo quy tắc sản phẩm. |
| Tài khoản sổ cái | Tài khoản GL ghi nhận tài sản, nợ phải trả, vốn, thu nhập, chi phí hoặc tài khoản trung gian. |
| Tài khoản phụ | Liên kết đến tài khoản khách hàng, khoản vay, tiền gửi có kỳ hạn hoặc đối tượng chi tiết. |
| Phát sinh Nợ/Có | Số tiền ghi vào một bên của tài khoản. |
| Đồng tiền | Đồng tiền giao dịch và đồng tiền hạch toán/quy đổi. |
| Trạng thái | Chờ ghi sổ, đã ghi sổ, bị từ chối, đang tra soát hoặc đã đảo. |

Nguyên tắc cơ bản:

\[
\sum \text{Phát sinh Nợ} = \sum \text{Phát sinh Có}
\]

Đẳng thức này áp dụng cho từng bộ bút toán hoàn chỉnh. Nếu một nghiệp vụ có nhiều dòng, tổng tất cả dòng Nợ phải bằng tổng tất cả dòng Có. Không yêu cầu mỗi dòng riêng lẻ phải có một dòng đối ứng một-một; một dòng Nợ có thể đối ứng với nhiều dòng Có hoặc ngược lại.

Ví dụ một khoản chuyển tiền 20 triệu đồng, phí 5.000 đồng và thuế trên phí 500 đồng có thể tạo một dòng Nợ 20.005.500 đồng và ba dòng Có: tiền gửi người nhận 20 triệu, thu nhập phí 5.000 đồng và thuế phải nộp 500 đồng. Bộ bút toán vẫn cân bằng.

## 2. Ý nghĩa Nợ/Có theo góc nhìn ngân hàng

Nợ và Có không đồng nghĩa trực tiếp với tiền ra và tiền vào trong mọi tài khoản. Ý nghĩa của chúng phụ thuộc loại tài khoản kế toán.

| Loại tài khoản | Tăng số dư thông thường | Giảm số dư thông thường | Ví dụ ngân hàng |
|---|---|---|---|
| Tài sản | Nợ | Có | Tiền mặt, tiền gửi tại ngân hàng khác, khoản cho vay, lãi phải thu. |
| Nợ phải trả | Có | Nợ | Tiền gửi khách hàng, tiền chuyển phải trả, thuế phải nộp. |
| Vốn chủ sở hữu | Có | Nợ | Vốn và các quỹ thuộc vốn chủ sở hữu. |
| Thu nhập | Có | Nợ | Thu nhập lãi, thu nhập phí. |
| Chi phí | Nợ | Có | Chi phí hoạt động, chi phí dự phòng/tổn thất theo sơ đồ áp dụng. |

Tiền gửi khách hàng là một khoản nợ phải trả của ngân hàng. Khi khách hàng nộp tiền, nghĩa vụ tiền gửi của ngân hàng tăng nên tài khoản tiền gửi khách hàng được ghi Có. Khi khách hàng rút hoặc chuyển tiền đi, nghĩa vụ tiền gửi giảm nên tài khoản này được ghi Nợ.

Khoản cho vay khách hàng là tài sản của ngân hàng. Khi giải ngân, tài sản cho vay tăng nên ghi Nợ khoản cho vay. Khi thu hồi gốc, tài sản cho vay giảm nên ghi Có khoản cho vay.

Cần luôn xác định đang nhìn từ sổ kế toán ngân hàng hay sao kê của khách hàng. “Tài khoản khách hàng bị ghi Nợ” trên sao kê có nghĩa số dư tiền gửi của khách hàng giảm; trên sổ cái ngân hàng, tài khoản nợ phải trả tiền gửi khách hàng cũng được ghi Nợ.

## 3. Tài khoản sổ cái và tài khoản phụ

Ngân hàng thường cần cả tài khoản sổ cái tổng hợp và tài khoản phụ để quản lý chi tiết.

- **Sổ cái (GL):** phản ánh tổng giá trị theo từng nhóm tài sản, nợ phải trả, thu nhập, chi phí và tài khoản trung gian.
- **Sổ phụ khách hàng:** phản ánh số dư chi tiết của từng tài khoản thanh toán/tiền gửi.
- **Sổ phụ khoản vay:** phản ánh gốc, lãi, phí, kỳ trả và dư nợ của từng khoản vay.
- **Sổ phụ tiền gửi có kỳ hạn:** phản ánh số tiền gửi, ngày đáo hạn, lãi suất và lãi phải trả.
- **Sổ thanh toán/clearing:** theo dõi tiền đang đi qua tuyến thanh toán hoặc đang chờ quyết toán.
- **Sổ tài khoản treo/suspense:** theo dõi khoản chưa xác định được đối tượng hoặc kết quả cuối.

Tổng số dư các sổ phụ phải khớp với tài khoản GL tương ứng theo phạm vi, đồng tiền và thời điểm đối chiếu. Một tài khoản GL “Tiền gửi khách hàng” có thể tổng hợp hàng nghìn tài khoản phụ; không thể chỉ nhìn tổng GL để biết một khách hàng cụ thể có bị ghi nợ sai hay không.

## 4. Ví dụ tiền gửi: nhận tiền mặt và rút tiền

### 4.1. Khách hàng nộp tiền mặt 100 triệu đồng

Khi ngân hàng nhận 100.000.000 đồng tiền mặt và ghi có vào tài khoản thanh toán của khách hàng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền mặt | Tiền mặt tại quỹ: 100.000.000 | |
| Ghi có tiền gửi khách hàng | | Tiền gửi khách hàng: 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Tác động:
- Tài sản tiền mặt của ngân hàng tăng 100 triệu.
- Nghĩa vụ tiền gửi khách hàng tăng 100 triệu.
- Số dư tài khoản khách hàng tăng 100 triệu.
- Tổng Nợ bằng tổng Có.

Nếu giao dịch mới chỉ được nhập nhưng tiền mặt chưa được kiểm đếm và nhận hợp lệ, không được ghi nhận tiền gửi đã có hiệu lực như một giao dịch hoàn tất.

### 4.2. Khách hàng rút tiền mặt 20 triệu đồng

| Bút toán | Nợ | Có |
|---|---:|---:|
| Giảm nghĩa vụ tiền gửi | Tiền gửi khách hàng: 20.000.000 | |
| Xuất tiền mặt | | Tiền mặt tại quỹ: 20.000.000 |
| **Tổng** | **20.000.000** | **20.000.000** |

Tác động:
- Số dư tiền gửi khách hàng giảm 20 triệu.
- Tài sản tiền mặt của ngân hàng giảm 20 triệu.
- Số dư sau rút phải khớp với sao kê và sổ phụ.
- Nếu có phí rút tiền, phí là thành phần riêng, không cộng nhầm vào số tiền mặt giao cho khách hàng.

## 5. Ví dụ chuyển tiền nội bộ và thu phí

Khách hàng An chuyển 20.000.000 đồng từ tài khoản của mình sang tài khoản Bình trong cùng ngân hàng. Phí chuyển tiền là 5.000 đồng, thuế trên phí theo giả định là 500 đồng và được thu cùng lúc.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản An | Tiền gửi khách hàng An: 20.005.500 | |
| Ghi có tài khoản Bình | | Tiền gửi khách hàng Bình: 20.000.000 |
| Ghi nhận thu nhập phí | | Thu nhập phí: 5.000 |
| Ghi nhận thuế phải nộp | | Thuế phải nộp: 500 |
| **Tổng** | **20.005.500** | **20.005.500** |

Nếu số dư An trước giao dịch là 50.000.000 đồng và Bình là 2.000.000 đồng:
- An còn 29.994.500 đồng.
- Bình có 22.000.000 đồng.
- Phần 5.000 đồng là thu nhập phí theo giả định.
- Phần 500 đồng là khoản thuế phải nộp, không phải thu nhập phí.

Không ghi Có tài khoản Bình 20.005.500 đồng vì chỉ thị chuyển là 20 triệu. Không ghi Nợ tài khoản An 20 triệu rồi thu phí hai lần. Nếu biểu phí quy định thu phí riêng, bộ bút toán có thể gồm một giao dịch phí riêng nhưng phải liên kết cùng giao dịch và thu đúng một lần.

## 6. Chuyển tiền liên ngân hàng và tài khoản clearing

Chuyển tiền liên ngân hàng có thể cần tài khoản thanh toán trung gian để theo dõi nghĩa vụ với hệ thống thanh toán hoặc ngân hàng nhận.

Ví dụ lệnh chuyển 50.000.000 đồng ra ngân hàng khác. Khi ngân hàng đã chấp nhận lệnh và ghi nợ khách hàng, nhưng tiền chưa quyết toán cuối cùng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản khách hàng | Tiền gửi khách hàng: 50.000.000 | |
| Ghi nhận nghĩa vụ thanh toán đang chờ | | Phải trả thanh toán/clearing: 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Khi ngân hàng thực hiện thanh toán qua tài khoản tại ngân hàng khác hoặc tài khoản quyết toán tương ứng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Xóa nghĩa vụ clearing | Phải trả thanh toán/clearing: 50.000.000 | |
| Giảm tài sản thanh toán | | Tiền gửi thanh toán tại ngân hàng khác: 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Tên và chiều tài khoản đối ứng phụ thuộc vị thế thanh toán, hệ thống thanh toán và sơ đồ tài khoản thực tế. Điểm quan trọng là khoản clearing phải được tất toán theo xác nhận thanh toán, không tự xóa chỉ vì đã gửi thông điệp chuyển tiền.

Nếu lệnh bị từ chối trước khi ghi nợ khách hàng, không phát sinh bút toán thu tiền. Nếu khách hàng đã bị ghi nợ nhưng giao dịch bị ngân hàng nhận trả lại, ngân hàng ghi nhận dòng tiền hoàn và hoàn trả khách hàng bằng bút toán có liên kết giao dịch gốc.

## 7. Giải ngân khoản vay

Ngân hàng giải ngân 500.000.000 đồng vào tài khoản thanh toán của khách hàng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Tăng khoản cho vay | Cho vay khách hàng: 500.000.000 | |
| Ghi có tiền gửi khách hàng | | Tiền gửi khách hàng: 500.000.000 |
| **Tổng** | **500.000.000** | **500.000.000** |

Tác động:
- Tài sản cho vay của ngân hàng tăng 500 triệu.
- Nghĩa vụ tiền gửi của ngân hàng tăng 500 triệu.
- Dư nợ gốc khoản vay tăng 500 triệu.
- Số dư tài khoản khách hàng tăng 500 triệu nếu tiền được giải ngân vào tài khoản tại ngân hàng.

Nếu giải ngân trực tiếp cho nhà cung cấp, tài khoản Có có thể là tiền gửi của nhà cung cấp hoặc tài khoản thanh toán phù hợp; hồ sơ giải ngân phải chứng minh người nhận và mục đích đúng hợp đồng. Không ghi có tài khoản người vay nếu dòng tiền thực tế được chuyển thẳng cho bên thụ hưởng.

## 8. Thu hồi gốc và lãi khoản vay

Giả định khách hàng trả 106.000.000 đồng gồm:
- Gốc đến hạn: 100.000.000 đồng.
- Lãi đã ghi nhận phải thu: 5.000.000 đồng.
- Phí đến hạn: 1.000.000 đồng.

Bút toán thu tiền:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản khách hàng | Tiền gửi khách hàng: 106.000.000 | |
| Thu hồi gốc | | Cho vay khách hàng: 100.000.000 |
| Thu lãi phải thu | | Lãi phải thu: 5.000.000 |
| Thu phí phải thu | | Phí phải thu: 1.000.000 |
| **Tổng** | **106.000.000** | **106.000.000** |

Tác động:
- Dư nợ gốc giảm 100 triệu.
- Lãi phải thu giảm 5 triệu.
- Phí phải thu giảm 1 triệu.
- Tiền gửi khách hàng giảm 106 triệu.

Nếu lãi chưa được ghi nhận phải thu trước đó, tài khoản Có có thể là thu nhập lãi thay vì lãi phải thu. Không vừa ghi Có lãi phải thu vừa ghi Có thu nhập lãi cho cùng một khoản tiền.

## 9. Ghi nhận lãi phát sinh và thu lãi

Giả định khoản vay phát sinh 5.000.000 đồng lãi trong kỳ và ngân hàng ghi nhận lãi phải thu:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nhận lãi phải thu | Lãi phải thu: 5.000.000 | |
| Ghi nhận thu nhập lãi | | Thu nhập lãi: 5.000.000 |
| **Tổng** | **5.000.000** | **5.000.000** |

Khi khách hàng trả lãi 5 triệu:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Thu lãi từ tài khoản khách hàng | Tiền gửi khách hàng: 5.000.000 | |
| Xóa lãi phải thu | | Lãi phải thu: 5.000.000 |
| **Tổng** | **5.000.000** | **5.000.000** |

Không ghi nhận thu nhập lãi lần thứ hai khi thu tiền nếu thu nhập đã được ghi nhận lúc trích lập lãi phải thu. Nếu khoản vay thuộc trường hợp không tiếp tục dồn tích lãi nội bảng theo chính sách, phải theo dõi và ghi nhận theo quy tắc riêng.

## 10. Phí dịch vụ, thuế và khoản thu hộ

Phí ngân hàng có thể được thu ngay, ghi nhận phải thu trước hoặc thu hộ cho bên thứ ba. Cần xác định bản chất từng khoản:

- Phí thuộc thu nhập của ngân hàng.
- Thuế phát sinh trên phí và phải nộp theo quy định.
- Khoản thu hộ không thuộc thu nhập của ngân hàng.
- Phí được miễn/giảm theo quyết định có thẩm quyền.
- Phí được hoàn khi giao dịch bị đảo hoặc không hoàn tất theo điều kiện.

Ví dụ phí 100.000 đồng và thuế 10.000 đồng thu cùng lúc:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản khách hàng | Tiền gửi khách hàng: 110.000 | |
| Thu nhập phí | | Thu nhập phí: 100.000 |
| Thuế phải nộp | | Thuế phải nộp: 10.000 |
| **Tổng** | **110.000** | **110.000** |

Nếu ngân hàng thu hộ 100.000 đồng cho một đối tác, tài khoản Có có thể là phải trả đối tác thay vì thu nhập phí. Không phân loại khoản thu hộ thành doanh thu của ngân hàng.

Khi miễn phí, phải có quyết định hợp lệ và lưu mức phí được miễn. Không tạo bút toán thu phí rồi xóa bằng thao tác sửa dữ liệu; nếu đã ghi sổ, điều chỉnh phải có chứng từ và bút toán phù hợp.

## 11. Giao dịch ngoại tệ và cân đối theo đồng tiền

Một giao dịch ngoại tệ có thể có số tiền theo đồng tiền giao dịch và giá trị quy đổi theo đồng tiền hạch toán. Ngân hàng cần lưu:
- Đồng tiền ghi Nợ tài khoản khách hàng.
- Đồng tiền ghi Có tài khoản người nhận.
- Tỷ giá áp dụng và thời điểm chốt.
- Số tiền quy đổi theo đồng tiền hạch toán.
- Phí và thuế.
- Chênh lệch tỷ giá nếu có.
- Quy tắc làm tròn và tài khoản vị thế ngoại tệ.

Ví dụ khách hàng đổi 250.000.000 VND để nhận 10.000 USD theo tỷ giá minh họa 25.000 VND/USD. Giá trị quy đổi tương đương 250.000.000 VND. Ở sổ phụ khách hàng:
- Tài khoản VND bị ghi Nợ 250 triệu.
- Tài khoản USD được ghi Có 10.000 USD.

Trong sổ cái theo đồng tiền hạch toán VND, ngân hàng cần phản ánh giá trị tương đương và các tài khoản vị thế/ngoại hối theo sơ đồ áp dụng. Không cộng trực tiếp 250 triệu VND với 10.000 USD để kiểm tra cân đối. Nếu tỷ giá kế toán và tỷ giá giao dịch khác nhau, chênh lệch phải được ghi nhận vào tài khoản phù hợp, không để bộ bút toán mất cân đối.

## 12. Bút toán nhiều dòng và phân bổ cho nhiều đối tượng

Một bộ bút toán có thể có nhiều dòng Nợ và Có. Ví dụ thu 100 triệu từ một tài khoản để thanh toán ba khoản vay:
- Gốc khoản vay A: 30 triệu.
- Gốc khoản vay B: 25 triệu.
- Gốc khoản vay C: 35 triệu.
- Lãi phải thu: 8 triệu.
- Phí phải thu: 2 triệu.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ nguồn tiền | Tiền gửi khách hàng: 100.000.000 | |
| Thu gốc khoản vay A | | Cho vay A: 30.000.000 |
| Thu gốc khoản vay B | | Cho vay B: 25.000.000 |
| Thu gốc khoản vay C | | Cho vay C: 35.000.000 |
| Thu lãi | | Lãi phải thu: 8.000.000 |
| Thu phí | | Phí phải thu: 2.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Bộ bút toán cân bằng, nhưng nghiệp vụ chỉ đúng nếu:
- Khách hàng có quyền dùng nguồn tiền để trả cả ba khoản vay.
- Thứ tự phân bổ phù hợp hợp đồng/ủy quyền.
- Mỗi khoản vay và kỳ trả được xác định đúng.
- Tổng tiền phân bổ không vượt 100 triệu.
- Gốc, lãi và phí được ghi riêng.
- Số dư từng khoản vay giảm đúng thành phần.

Một bộ bút toán cân bằng không tự chứng minh quyền phân bổ tiền cho nhiều khoản vay.

## 13. Tài khoản trung gian và suspense

Tài khoản clearing dùng để theo dõi nghĩa vụ thanh toán đang đi qua một tuyến hoặc đang chờ đối tác quyết toán. Tài khoản suspense dùng để tạm theo dõi khoản chưa xác định được đối tượng hoặc kết quả theo chính sách.

Ví dụ ngân hàng nhận 30 triệu đồng từ một ngân hàng khác nhưng chưa xác định được tài khoản thụ hưởng. Khi nhận tiền:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền thanh toán | Tiền gửi thanh toán tại ngân hàng khác: 30.000.000 | |
| Tạm ghi nhận khoản chưa xác định | | Tiền nhận chờ xác định/suspense: 30.000.000 |
| **Tổng** | **30.000.000** | **30.000.000** |

Khi xác minh được người nhận và đủ điều kiện ghi có:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Xóa khoản suspense | Tiền nhận chờ xác định/suspense: 30.000.000 | |
| Ghi có người thụ hưởng | | Tiền gửi khách hàng: 30.000.000 |
| **Tổng** | **30.000.000** | **30.000.000** |

Khoản suspense phải có mã nguồn, ngày phát sinh, lý do, người xử lý, tuổi tồn đọng và kết quả cuối. Không để tài khoản treo trở thành nơi che giấu chênh lệch hoặc ghi nhận thu nhập tạm thời.

Giao dịch chưa rõ kết quả không có nghĩa được phép ghi có người nhận. Nếu tiền đã ghi nợ khách hàng nhưng chưa xác định trạng thái thanh toán, phải theo dõi nghĩa vụ tương ứng và tra soát theo mã giao dịch gốc.

## 14. Cân đối theo từng bộ bút toán, lô và ngày

Ngân hàng cần kiểm tra ở nhiều cấp:

1. **Bộ bút toán:** tổng Nợ bằng tổng Có của từng nghiệp vụ.
2. **Lô giao dịch:** tổng bút toán của các giao dịch trong lô khớp tổng số tiền, số phí và số thuế của lô.
3. **Sổ phụ và sổ cái:** tổng chi tiết tài khoản khách hàng/khoản vay khớp tài khoản GL tương ứng.
4. **Tài khoản thanh toán:** số dư clearing khớp với xác nhận từ hệ thống thanh toán/đối tác.
5. **Cuối ngày:** tổng phát sinh, số dư đầu/cuối, giao dịch chờ và tài khoản treo được đối soát.

Không dùng việc tổng Nợ bằng tổng Có toàn ngày để kết luận mọi giao dịch đều đúng. Hai giao dịch sai có thể bù trừ nhau về tổng nhưng vẫn làm sai số dư từng khách hàng.

Ví dụ giao dịch A ghi thiếu Có 10 triệu và giao dịch B ghi thừa Có 10 triệu; tổng lô vẫn có thể cân bằng sau một bút toán bù, nhưng tài khoản khách hàng A/B vẫn sai. Đối soát phải truy về từng mã giao dịch và từng tài khoản phụ.

## 15. Ngày hạch toán, ngày giá trị và tính lãi

Ngày hạch toán và ngày giá trị có thể khác nhau:
- Ngày hạch toán xác định thời điểm giao dịch vào sổ kế toán.
- Ngày giá trị xác định thời điểm hiệu lực để tính lãi hoặc xác định quyền sử dụng tiền theo quy tắc.
- Giờ cut-off, ngày nghỉ và lịch thanh toán có thể ảnh hưởng ngày giá trị.
- Điều chỉnh ngày giá trị có thể làm thay đổi lãi tiền gửi, lãi vay hoặc phí.

Bộ bút toán vẫn phải cân đối dù ngày giá trị khác ngày hạch toán. Không sửa ngày hạch toán để che việc ghi sổ muộn. Nếu cần điều chỉnh ngày giá trị, phải có căn cứ, quyền phê duyệt và cách tính lại lãi/chi phí.

## 16. Hủy, đảo và hoàn bút toán

Cần phân biệt:
- **Hủy trước ghi sổ:** chưa phát sinh bút toán cuối; khoản giữ có thể được giải phóng.
- **Đảo sau ghi sổ:** tạo bộ bút toán ngược với bộ gốc và liên kết mã tham chiếu.
- **Hoàn tiền:** ghi nhận dòng tiền trả lại; có thể khác ngày và khác số tiền so với giao dịch gốc.
- **Điều chỉnh một phần:** chỉ đảo phần sai hoặc phần được hoàn, không xóa toàn bộ nếu phần còn lại hợp lệ.

Ví dụ bộ bút toán gốc chuyển 20 triệu nội bộ:
- Nợ tiền gửi An 20 triệu.
- Có tiền gửi Bình 20 triệu.

Nếu cần đảo toàn bộ và tiền đã quay lại ngân hàng:
- Nợ tiền gửi Bình 20 triệu hoặc tài khoản đối ứng nhận hoàn phù hợp.
- Có tiền gửi An 20 triệu.

Bút toán đảo phải có mã tham chiếu đến giao dịch gốc, lý do, người duyệt, ngày hạch toán và ngày giá trị. Không xóa hoặc sửa trực tiếp bộ bút toán gốc vì sẽ mất lịch sử kiểm toán.

## 17. Phân biệt retry với hai giao dịch hợp lệ độc lập

Một yêu cầu chuyển tiền có thể được gửi lại do timeout, mất kết nối hoặc không nhận được phản hồi. Retry cùng một chỉ thị phải tham chiếu giao dịch gốc và không tạo thêm bộ bút toán có hiệu lực.

| Tiêu chí | Retry cùng giao dịch | Hai giao dịch độc lập |
|---|---|---|
| Mã chỉ thị | Cùng mã gốc/khóa chống lặp. | Hai mã riêng. |
| Ý định khách hàng | Một lần chuyển tiền được gửi lại để tra cứu/tiếp tục. | Hai lần chuyển tiền được xác nhận riêng. |
| Số tiền thực ghi nợ | Một lần. | Mỗi giao dịch ghi nợ một lần nếu đủ điều kiện. |
| Bộ bút toán | Một bộ bút toán có hiệu lực. | Hai bộ bút toán riêng. |
| Số dư | Giảm một lần. | Giảm theo tổng hai lệnh hợp lệ. |
| Phí | Không thu lại do retry. | Có thể thu phí từng giao dịch theo biểu phí. |
| Đối soát | Lần gửi lại tham chiếu mã gốc. | Đối chiếu riêng hai mã giao dịch. |

Ví dụ tài khoản nguồn có 100 triệu:
- Lệnh TRF-001 chuyển 60 triệu đã ghi sổ nhưng phản hồi bị mất.
- Khách hàng gửi lại TRF-001.
- Ngân hàng tra cứu bộ bút toán gốc và trả kết quả; số dư không giảm thêm 60 triệu.

Nếu khách hàng tạo TRF-002 độc lập chuyển thêm 30 triệu và có xác nhận riêng:
- TRF-001 giảm 60 triệu.
- TRF-002 giảm 30 triệu.
- Số dư còn 10 triệu trước phí.
- Hai bộ bút toán đều hợp lệ nếu hạn mức và quyền đạt.

Nếu hai lệnh độc lập 60 triệu và 50 triệu được gửi đồng thời từ cùng tài khoản có 100 triệu, ngân hàng phải kiểm tra số dư sau khoản giữ/ghi sổ của lệnh được chấp nhận trước. Không để hai lệnh cùng dùng số dư cũ 100 triệu và ghi nợ tổng 110 triệu nếu không có hạn mức thấu chi hợp lệ.

## 18. Quyền phê duyệt đối với bút toán và điều chỉnh

Các bút toán tự động theo giao dịch hợp lệ có thể được ghi sổ theo quyền hệ thống đã phê duyệt. Bút toán thủ công, điều chỉnh sai lệch, ghi giảm phí, đảo giao dịch hoặc xử lý tài khoản suspense cần phân quyền phù hợp.

Cần lưu:
- Người/đơn vị lập bút toán.
- Người kiểm soát và người phê duyệt.
- Lý do nghiệp vụ và mã giao dịch gốc.
- Tài khoản Nợ/Có và số tiền.
- Chứng từ, quyết định hoặc kết quả tra soát.
- Ngày hạch toán, ngày giá trị và đồng tiền.
- Phiên bản quy tắc/tài khoản sử dụng.
- Kết quả sau ghi sổ và người đối soát.

Người lập không tự duyệt điều chỉnh nếu chính sách yêu cầu maker-checker. Không dùng bút toán thủ công để làm cân tổng ngày mà không xác định nguyên nhân chênh lệch.

## 19. Lỗi thường gặp khi kiểm tra cân đối Nợ/Có

| Lỗi | Biểu hiện | Hậu quả |
|---|---|---|
| Đảo bên Nợ/Có | Ghi Có khoản cho vay khi giải ngân thay vì ghi Nợ. | Dư nợ và tài sản ngân hàng sai chiều. |
| Gộp phí vào tiền chuyển | Người nhận được ghi có cả phần phí. | Số tiền người nhận sai với chỉ thị. |
| Ghi giảm gốc bằng cả tiền gốc và lãi | Thu 106 triệu nhưng ghi giảm gốc 106 triệu. | Dư nợ gốc thấp sai 6 triệu; lãi phải thu không được xóa đúng. |
| Thiếu dòng thuế | Ghi nợ khách hàng tổng phí và thuế nhưng chỉ ghi Có thu nhập phí. | Bộ bút toán mất cân đối hoặc thuế bị ghi sai. |
| Ghi nhận trùng | Retry tạo thêm bộ bút toán. | Số dư khách hàng và doanh thu/clearing sai. |
| Bỏ sót tài khoản trung gian | Ghi có người nhận trước khi có kết quả thanh toán. | Báo cáo thanh toán và nghĩa vụ phải trả sai. |
| Sai tài khoản phụ | GL đúng tổng nhưng ghi vào nhầm khách hàng/khoản vay. | Tổng sổ cái có thể cân bằng nhưng nghĩa vụ cá nhân sai. |
| Sai ngày giá trị | Ghi đúng số tiền nhưng sai ngày hiệu lực. | Lãi tiền gửi/lãi vay và quyền sử dụng tiền sai. |
| Làm tròn không nhất quán | Tổng dòng chi tiết lệch dòng tổng. | Chênh lệch treo, báo cáo không khớp. |
| Đảo không liên kết | Bút toán đảo không tham chiếu bộ gốc. | Khó truy nguyên và đối soát. |

Khi một bộ bút toán mất cân đối, không tự tạo dòng “chênh lệch” vào thu nhập/chi phí để ép bằng nhau. Phải xác định dòng bị thiếu, sai tài khoản, sai đồng tiền hoặc sai số tiền, sau đó sửa bằng quy trình có kiểm soát.

## 20. Tải cao, độ trễ và tính đúng của sổ cái

Trong giờ cao điểm, nhiều lệnh có thể cùng ghi Nợ một tài khoản hoặc cùng cập nhật một khoản vay. Ngân hàng cần đảm bảo:
- Kiểm tra số dư khả dụng và hạn mức tại thời điểm chấp nhận ghi sổ.
- Các dòng trong một bộ bút toán được ghi nhận nhất quán; không để chỉ một phía có hiệu lực cuối cùng.
- Một mã giao dịch chỉ tạo một bộ bút toán có hiệu lực.
- Hai giao dịch độc lập được ghi riêng và kiểm tra số dư sau giao dịch trước.
- Sổ phụ khách hàng và GL cập nhật theo cùng quy tắc thời điểm.
- Tài khoản clearing/suspense không bị treo vô thời hạn.
- Bút toán đảo liên kết đúng bộ gốc.
- Giao dịch chưa rõ kết quả được đưa vào tra soát thay vì phát lại mù quáng.

Các chỉ tiêu cần theo dõi:
- Thời gian từ khi lệnh đủ điều kiện đến khi bộ bút toán được ghi sổ.
- Thời gian sổ phụ và GL phản ánh cùng kết quả.
- Độ trễ p95/p99 theo loại giao dịch.
- Số bộ bút toán mất cân đối hoặc bị từ chối.
- Số giao dịch ghi một phía hoặc chờ clearing.
- Số lần retry và số lần phát hiện trùng.
- Tuổi tồn đọng của tài khoản suspense.
- Số dư tài khoản trung gian chưa đối chiếu.

Ví dụ SLA minh họa: 95% chuyển tiền nội bộ đủ điều kiện được ghi sổ trong 2 giây; 99% trạng thái sổ phụ/GL đồng bộ trong 5 giây; mọi giao dịch ghi một phía được đưa vào danh sách đối soát trong chu kỳ vận hành. Ngưỡng thật phải theo cam kết dịch vụ của ngân hàng. Không đánh đổi tính cân đối và chính xác số dư để đạt thời gian phản hồi.

## 21. Đối soát sổ phụ, sổ cái và tài khoản thanh toán

Đối soát cần thực hiện ở từng cấp:
- Tổng phát sinh Nợ/Có của bộ bút toán.
- Số dư từng tài khoản khách hàng với sổ phụ.
- Tổng sổ phụ tiền gửi với GL tiền gửi khách hàng.
- Tổng sổ phụ khoản vay với GL cho vay và lãi phải thu.
- Phí/thuế với biểu phí, hóa đơn và tài khoản phải nộp.
- Clearing với xác nhận từ hệ thống thanh toán/ngân hàng đối tác.
- Suspense với danh sách khoản chưa xác định và tuổi tồn đọng.
- Giao dịch đảo/hoàn với bộ bút toán gốc.
- Tổng lô và tổng ngày với báo cáo vận hành.

Ví dụ cuối ngày:
- GL tiền gửi khách hàng tăng ròng 200 triệu.
- Tổng sổ phụ các tài khoản tiền gửi tăng ròng 198 triệu.
- Chênh lệch 2 triệu cần được phân tích theo mã giao dịch, thời điểm ghi sổ, tài khoản phụ, giao dịch đang chờ hoặc bút toán lỗi.
- Không ghi Có/Nợ một tài khoản thu nhập 2 triệu chỉ để làm hai báo cáo bằng nhau.

Đối soát phải xác định được giao dịch nào tạo chênh lệch, ai xử lý, thời hạn, chứng từ và bút toán điều chỉnh nếu cần.

## 22. Trạng thái bộ bút toán và giao dịch

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Giao dịch | Mới tạo | Chưa hoàn tất chỉ thị. |
| Giao dịch | Chờ xác thực/phê duyệt | Chưa đủ điều kiện ghi sổ. |
| Giao dịch | Đã tiếp nhận | Ngân hàng nhận lệnh nhưng chưa chắc đã ghi sổ. |
| Giao dịch | Đang xử lý | Đang kiểm tra hoặc thực hiện. |
| Giao dịch | Đã ghi sổ | Số dư và bút toán đã cập nhật theo quy tắc. |
| Giao dịch | Chưa rõ kết quả | Thiếu xác nhận cuối; cần tra cứu mã gốc. |
| Giao dịch | Bị từ chối/hủy | Không có hiệu lực ghi sổ cuối cùng hoặc đã hủy hợp lệ. |
| Giao dịch | Đã đảo/hoàn | Có bộ bút toán điều chỉnh liên kết giao dịch gốc. |
| Bộ bút toán | Chờ ghi sổ | Các dòng đã được xác định nhưng chưa có hiệu lực. |
| Bộ bút toán | Đã ghi sổ | Tổng Nợ/Có cân bằng và đã được ghi nhận. |
| Bộ bút toán | Bị từ chối | Không được ghi sổ do lỗi hoặc thiếu điều kiện. |
| Bộ bút toán | Đã đảo một phần/toàn bộ | Có bộ đảo hoặc điều chỉnh tham chiếu bộ gốc. |

Một giao dịch có thể đã được tiếp nhận nhưng bộ bút toán chưa ghi sổ. Không thông báo thành công chỉ vì đã có mã giao dịch. Ngược lại, nếu bộ bút toán đã ghi sổ nhưng phản hồi bị mất, phải tra cứu và trả trạng thái gốc thay vì tạo bộ mới.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Nộp tiền mặt | Khách hàng nộp 100 triệu vào tài khoản. | Nợ tiền mặt 100 triệu, Có tiền gửi khách hàng 100 triệu; số dư tăng đúng. |
| Rút tiền mặt | Khách hàng rút 20 triệu. | Nợ tiền gửi khách hàng 20 triệu, Có tiền mặt 20 triệu. |
| Chuyển nội bộ có phí | Chuyển 20 triệu, phí 5.000, thuế 500. | Nợ nguồn 20.005.500; Có người nhận 20 triệu, phí 5.000, thuế 500. |
| Số dư sau chuyển | Nguồn 50 triệu, người nhận 2 triệu. | Nguồn còn 29.994.500; người nhận có 22 triệu. |
| Chuyển liên ngân hàng chờ quyết toán | Khách hàng đã ghi nợ nhưng tuyến chưa quyết toán. | Có tài khoản clearing/phải trả phù hợp; không ghi có người nhận cuối cùng trước điều kiện. |
| Giải ngân vào tài khoản khách hàng | Giải ngân 500 triệu. | Nợ cho vay 500 triệu, Có tiền gửi khách hàng 500 triệu. |
| Thu gốc/lãi/phí | Thu 106 triệu gồm gốc 100, lãi 5, phí 1 triệu. | Nợ tiền gửi 106; Có cho vay 100, lãi phải thu 5, phí phải thu 1. |
| Ghi nhận lãi phải thu | Lãi kỳ 5 triệu phát sinh. | Nợ lãi phải thu 5, Có thu nhập lãi 5. |
| Thu lãi đã dồn tích | Khách hàng trả 5 triệu lãi đã ghi nhận phải thu. | Nợ tiền gửi 5, Có lãi phải thu 5; không ghi nhận thu nhập lần hai. |
| Thu phí và thuế | Phí 100.000, thuế 10.000. | Nợ tiền gửi 110.000; Có thu nhập phí 100.000 và thuế phải nộp 10.000. |
| Thu hộ | Ngân hàng nhận hộ 100.000 cho đối tác. | Ghi Có phải trả đối tác; không phân loại thành thu nhập phí. |
| Giao dịch nhiều dòng | Thu 100 triệu cho ba khoản vay, lãi và phí. | Tổng Nợ 100 triệu bằng tổng Có 100 triệu; từng khoản vay/thành phần đúng. |
| Ngoại tệ | Đổi 250 triệu VND nhận 10.000 USD ở tỷ giá 25.000. | Lưu cả hai đồng tiền, tỷ giá và giá trị hạch toán; không cộng trực tiếp VND với USD. |
| Khoản nhận chưa rõ người hưởng | Nhận 30 triệu nhưng chưa xác định tài khoản đích. | Theo dõi suspense 30 triệu; không ghi có nhầm khách hàng. |
| Xác định được người hưởng | Xác minh người nhận của khoản suspense 30 triệu. | Nợ suspense 30 triệu, Có tiền gửi người nhận 30 triệu. |
| Bộ bút toán mất cân đối | Tổng Nợ 100 triệu, tổng Có 99 triệu. | Không ghi sổ; báo chênh 1 triệu và xác định dòng thiếu. |
| Tổng ngày cân nhưng sai tài khoản phụ | Một khách hàng bị ghi thừa, khách hàng khác ghi thiếu cùng số tiền. | Phát hiện ở đối soát chi tiết; không chỉ dựa vào tổng GL. |
| Hủy trước ghi sổ | Lệnh chưa tạo bút toán cuối và được hủy. | Không có bút toán cuối; giải phóng khoản giữ nếu có. |
| Đảo sau ghi sổ | Giao dịch gốc đã ghi sổ và được duyệt đảo. | Tạo bộ bút toán ngược có mã tham chiếu; không xóa bộ gốc. |
| Retry cùng mã | TRF-001 đã ghi sổ nhưng phản hồi mất; gửi lại cùng mã. | Chỉ một bộ bút toán có hiệu lực; không ghi nợ/ghi có lần hai. |
| Hai giao dịch độc lập | TRF-001 60 triệu và TRF-002 30 triệu, hai chỉ thị riêng. | Hai bộ bút toán; số dư giảm tổng 90 triệu nếu đủ điều kiện. |
| Hai lệnh đồng thời vượt số dư | Số dư 100 triệu, hai lệnh độc lập 60 và 50 triệu. | Không chấp nhận cả hai theo số dư cũ; lệnh sau kiểm tra lại số dư/giới hạn. |
| Ngày giá trị khác ngày hạch toán | Giao dịch được hạch toán hôm nay nhưng ngày giá trị theo lịch thanh toán. | Lưu riêng hai ngày; tính lãi theo ngày giá trị đúng quy tắc. |
| Clearing chưa quyết toán | Tài khoản clearing còn 50 triệu cuối ngày. | Có mã giao dịch, đối tác, tuổi tồn đọng và trạng thái tra soát; không xóa số dư treo. |
| Tải cao | Nhiều lệnh cùng ghi Nợ một tài khoản. | Không vượt số dư/hạn mức; mỗi giao dịch ghi một lần; p95/p99 theo SLA. |
| Sổ phụ và GL lệch | Tổng sổ phụ tiền gửi lệch GL 2 triệu. | Lập danh sách chênh theo mã/tài khoản; không dùng bút toán cân tổng không căn cứ. |
| Đối soát cuối ngày | Có chuyển tiền, giải ngân, thu nợ, phí và một giao dịch chưa rõ. | Tổng Nợ/Có từng bộ cân; số dư sổ phụ/GL/clearing khớp hoặc có chênh lệch được giao xử lý. |

Nghiệm thu chỉ đạt khi từng bộ bút toán cân bằng; Nợ/Có được xác định theo đúng bản chất tài khoản từ góc nhìn ngân hàng; sổ phụ khách hàng/khoản vay khớp GL; gốc, lãi, phí, thuế và tài khoản trung gian được ghi riêng; giao dịch chưa rõ kết quả không bị coi là thành công; retry không tạo bộ bút toán thứ hai; hai giao dịch độc lập được ghi riêng; và mọi chênh lệch đều truy nguyên, có người xử lý và đối soát đến trạng thái cuối cùng.
