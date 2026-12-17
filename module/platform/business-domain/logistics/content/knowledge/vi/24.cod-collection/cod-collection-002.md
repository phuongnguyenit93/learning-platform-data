# Xác định số tiền phải thu tại từng lần giao và từng phần hàng

> **Trọng tâm bài học:** Xác định COD theo đúng phần hàng khách chấp nhận trong từng lần giao, trên phiên bản giá, giảm giá, trả trước và phí đã được duyệt. **Nguyên tắc cốt lõi:** Mỗi phần hàng, nghĩa vụ phí và giao dịch tiền chỉ được ghi nhận một lần; phải tách khoản khách còn nợ khỏi khoản nhân viên chưa nộp và giữ dấu vết khi có chênh lệch.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, phần hàng và lần giao khi xác định phạm vi thu hộ không chồng lấn.
- Tính số phải thu tại một lần giao từ nghĩa vụ tích lũy, trả trước đã phân bổ và COD đã xác nhận.
- Phân bổ giảm giá, trả trước và phí có bảo toàn tổng, không phụ thuộc thứ tự quét hoặc thứ tự giao.
- Thiết kế quy tắc chống thu trùng khi giao đồng thời, mất kết nối và nhận bản tin sai thứ tự.
- Đối chiếu nhật ký quét, bằng chứng giao hàng, giao dịch tiền và bảng kê để đặt chênh lệch đúng khâu.
- Viết tiêu chí nghiệm thu kiểm chứng được cho giao một phần, thanh toán chưa rõ và hủy phần hàng còn lại.

Thu hộ COD không chỉ là lấy trường “tổng tiền” trên đơn hàng rồi hiển thị cho nhân viên giao nhận. Khi một đơn được chia thành nhiều kiện, giao nhiều lần hoặc chỉ được nhận một phần, số tiền cần thu phụ thuộc vào phần hàng thực sự được chấp nhận, khoản trả trước, phí được phép thu và những khoản đã thu ở lần trước.

Mục tiêu của bài là phân tích được quy tắc xác định số tiền phải thu có thể kiểm chứng: cùng một phần hàng không bị thu hai lần; hàng chưa giao không mặc nhiên bị thu; giao thành công không tự động chứng minh đã thu đủ; và tiền khách đã thanh toán không bị coi là chưa trả chỉ vì nhân viên chưa nộp tiền về đơn vị vận chuyển.

Các tình huống và số tiền dưới đây là ví dụ học tập độc lập, dùng đồng Việt Nam (VND), không phải bảng giá hay quy định áp dụng cho mọi doanh nghiệp.

## 1. Bắt đầu từ đúng đối tượng nghiệp vụ

| Đối tượng | Nội dung cần quản lý | Ý nghĩa với COD |
|---|---|---|
| Đơn hàng | Thỏa thuận bán: mặt hàng, số lượng, giá, giảm giá, trả trước, bên trả phí | Là nguồn xác định nghĩa vụ thanh toán nhưng không đồng nghĩa toàn bộ tiền phải thu ngay |
| Kiện hàng | Đơn vị đóng gói, nhãn kiện, hàng chứa trong kiện | Cho biết hàng nào đang được bàn giao; không phải một khoản COD độc lập mặc định |
| Vận đơn | Hồ sơ vận chuyển, tuyến dịch vụ, bên gửi, bên nhận, tập kiện hoặc phần hàng liên quan | Mang chỉ dẫn thu hộ đã được phê duyệt cho phạm vi vận chuyển đó |
| Lần giao | Một lần thực hiện giao, có thời điểm, nhân viên, kết quả và bằng chứng | Là nơi chốt phần hàng khách nhận và số tiền thực tế cần thu trong lần đó |
| Phần hàng | Dòng hàng, đơn vị hàng hoặc tập số lượng được phân bổ rõ ràng | Là đơn vị để tính tiền khi khách chỉ nhận một phần |
| Giao dịch thu tiền | Một lần nhận tiền hoặc kết quả thanh toán, có mã riêng | Giúp chống ghi nhận trùng và liên kết tiền với đúng nghĩa vụ |
| Bảng kê COD | Bảng tổng hợp các khoản phải thu, đã thu, đã nộp và chênh lệch theo phạm vi xác định | Dùng đối chiếu; không thay thế chi tiết tính tiền của từng lần giao |

Một đơn có thể có nhiều kiện và nhiều lần giao. Một lần giao có thể giao nhiều kiện. Mô hình vận đơn có thể khác giữa các đơn vị vận chuyển, vì vậy phải xác định quan hệ thực tế thay vì áp đặt rằng “một kiện = một vận đơn = một lần thu”.

Ví dụ, đơn `DH-610` có hai kiện `K-610-1` và `K-610-2`, cùng thuộc vận đơn `VD-610`. Việc quét cả hai kiện trong cùng một lần giao không được làm số COD cấp vận đơn nhân đôi. Ngược lại, nếu hai kiện thuộc hai vận đơn thu hộ độc lập thì từng phần tiền phải được phân bổ trước; không được sao chép toàn bộ COD của đơn vào cả hai vận đơn.

### Phần hàng phải có khả năng truy ngược

Với sản phẩm có số sê-ri, phần hàng có thể là một mã sản phẩm cụ thể. Với sản phẩm đồng nhất, có thể dùng dòng hàng và số lượng tích lũy, kèm quy tắc phân bổ ổn định. Nếu kho chỉ lưu “kiện 1” mà không biết kiện chứa dòng nào, hệ thống không đủ căn cứ tính COD giao một phần theo hàng hóa.

Khi dữ liệu không đủ, cần chặn nghiệp vụ giao một phần hoặc yêu cầu bổ sung danh sách hàng bên trong theo quy trình được phép. Không để nhân viên tự ước lượng giá trị kiện từ trọng lượng hay số lượng kiện.

## 2. Xác định phạm vi nào được phép thu trong một lần giao

Trước khi tính tiền cần chốt các quyết định nghiệp vụ sau:

1. **Có cho giao một phần không?** Ai cho phép: người bán theo cấu hình, bộ phận điều phối theo ủy quyền hay người bán duyệt từng trường hợp?
2. **Được tách đến mức nào?** Theo kiện nguyên vẹn, dòng hàng hay từng đơn vị? Một bộ sản phẩm bán chung có được tách không?
3. **Khách đang nhận phần nào?** Phải dựa vào danh sách xác nhận trong lần giao, không chỉ dựa vào số kiện đã quét.
4. **Có điều kiện thanh toán theo đợt không?** Quy tắc mặc định thu theo hàng nhận có thể bị thay bằng lịch thanh toán đã thỏa thuận; lịch đó phải được thể hiện rõ trên chỉ dẫn thu hộ.
5. **Ai trả phí và lúc nào phí phát sinh?** Phí do người gửi trả không tự chuyển sang khách nhận. Phí giao lại hoặc phí hoàn không tự động trở thành COD khách phải trả.
6. **Giảm giá và trả trước gắn với phần hàng nào?** Không được khấu trừ toàn bộ cùng một khoản vào nhiều lần giao.
7. **Có thanh toán đang chờ xác minh không?** Nếu có, chưa được kết luận là khách chưa trả rồi thu lại.

Một quy tắc vận hành mẫu có thể là:

> Được giao lẻ từng đơn vị hàng; tính tiền theo phần khách chấp nhận; giá và phân bổ giảm giá lấy từ phiên bản đơn đã duyệt. Phí giao hàng do khách trả được thu một lần tại lần giao thành công đầu tiên. Phần trả trước được phân bổ cố định theo hàng. Giao thất bại không phát sinh khoản thu tại cửa. Mọi thay đổi giá hoặc phí ngoài chỉ dẫn phải được duyệt trước khi thu.

Đây là một lựa chọn để minh họa, không phải chính sách mặc định cho mọi dịch vụ. Với giao nguyên bộ, thu phí theo từng vận đơn hoặc tiền trả trước được ưu tiên khấu trừ hết ở lần đầu, kết quả tính sẽ khác. BA phải ghi rõ lựa chọn thay vì để các bộ phận tự hiểu khác nhau.

## 3. Từ giá trị đơn đến nghĩa vụ thanh toán của phần được nhận

### 3.1. Các thành phần không được trộn lẫn

Với một phần hàng, thường cần tách:

- Giá hàng được chấp nhận trước giảm giá.
- Giảm giá đã phân bổ cho phần đó.
- Các khoản khách phải trả đã được thỏa thuận, chẳng hạn phí giao hàng.
- Tiền trả trước được phép sử dụng cho phần đó.
- Tiền COD đã thu và đã có căn cứ ghi nhận cho cùng nghĩa vụ.
- Điều chỉnh tăng hoặc giảm được người có thẩm quyền phê duyệt.

Phí dịch vụ mà đơn vị vận chuyển khấu trừ khi chuyển tiền cho người bán là một quan hệ khác. Ví dụ khách trả 500.000 đồng, đơn vị vận chuyển khấu trừ phí dịch vụ 10.000 đồng theo hợp đồng với người bán, thì không được sửa lịch sử thành “khách chỉ trả 490.000 đồng”. Số thu của khách và số chuyển người bán phải được trình bày riêng.

### 3.2. Công thức theo nghĩa vụ tích lũy

Tính trên một **phạm vi thu hộ không chồng lấn**, chẳng hạn đơn hàng được quản lý thu hộ tập trung hoặc nhóm nghĩa vụ đã phân bổ cho một vận đơn:

```text
T(a) = Giá hàng đã được chấp nhận đến hết lần giao a
       - Giảm giá được phân bổ cho phần hàng đó
       + Phí khách phải trả đã đủ điều kiện phát sinh đến lúc chốt
       + Điều chỉnh nghĩa vụ được duyệt, có thể tăng hoặc giảm

P(a) = Tiền trả trước đã được phân bổ và được phép cấn trừ
       cho chính phạm vi nghĩa vụ trong T(a)

K(a) = Tiền COD đã ghi nhận hợp lệ cho cùng phạm vi,
       trước khi nhận thêm tiền của lần giao a

Số phải thu tại lần a = max(0, T(a) - P(a) - K(a))

Số trả thừa cần xử lý = max(0, P(a) + K(a) - T(a))
```

Trong công thức này, “đến hết lần giao a” bao gồm phần hàng đang được khách xác nhận nhận ở lần hiện tại. Trước khi giao hoàn tất, đó là bản chốt dự kiến có kiểm soát; sau khi kết quả và thanh toán được ghi nhận, nó trở thành căn cứ đã xác nhận.

Phải phân biệt ba con số:

| Con số | Câu hỏi được trả lời |
|---|---|
| COD dự kiến còn lại của cả đơn | Nếu hoàn tất phần còn lại theo kế hoạch hiện tại thì còn phải thu bao nhiêu? |
| Số phải thu của lần giao hiện tại | Với đúng phần khách nhận và đúng phí phát sinh lúc này, cần nhận thêm bao nhiêu? |
| Tiền thực nhận trong lần giao | Nhân viên hoặc kênh thanh toán thực tế đã nhận bao nhiêu, trạng thái nào? |

Hàng còn chờ giao không được tự cộng vào `T(a)` theo chính sách thu theo hàng nhận. Không lấy COD dự kiến của cả đơn để đòi khách trả cho phần chưa nhận.

### 3.3. Khi nào khoản tiền được tính là đã trả?

- Tiền trả trước phải có căn cứ xác nhận và chỉ được phân bổ một lần.
- Tiền mặt khách đã giao và được nhân viên xác nhận bằng giao dịch thu tiền hợp lệ được tính vào phần đã thu từ khách, dù nhân viên chưa nộp về quỹ.
- Chuyển khoản phải theo trạng thái xác nhận từ nguồn được doanh nghiệp chấp nhận. Một ảnh chụp màn hình không mặc nhiên là thanh toán thành công.
- Thanh toán đang xử lý, mất phản hồi hoặc chưa rõ kết quả phải được treo xác minh. Không mặc định là thành công, cũng không mặc định là thất bại để thu lại.
- Tiền hoàn cho khách và tiền người bán nhận từ đơn vị vận chuyển là các dòng tiền khác, phải liên kết nhưng không ghi đè giao dịch thu gốc.

Nếu doanh nghiệp cho phép giao khi chưa thu đủ, phần thiếu phải trở thành khoản phải thu được phê duyệt, có người chịu trách nhiệm. Không biến một ngoại lệ công nợ thành kết quả “đã thu đủ COD”.

## 4. Phân bổ giảm giá, trả trước và phí trước khi giao một phần

### 4.1. Giảm giá theo dòng hàng và theo toàn đơn

Giảm giá gắn riêng với sản phẩm được gắn trực tiếp vào sản phẩm đó. Giảm giá toàn đơn cần có quy tắc phân bổ, ví dụ theo giá trị đủ điều kiện sau giảm giá riêng. Quy tắc phải chỉ rõ:

- Những dòng nào đủ điều kiện nhận giảm giá.
- Cơ sở phân bổ là giá trị nào.
- Cách xử lý số tiền lẻ.
- Giảm giá có bị tính lại nếu khách từ chối bớt hàng không.
- Ai phê duyệt phiên bản tiền mới nếu điều kiện ưu đãi thay đổi.

Không tự tính lại khuyến mại tại cửa khi chưa có quy tắc. Nếu ưu đãi yêu cầu nhận đủ bộ nhưng khách từ chối một phần, có thể phải chặn giao lẻ, xin duyệt lại giá hoặc dùng quy tắc điều chỉnh đã thỏa thuận. Mỗi lựa chọn phải dẫn đến số tiền hiển thị rõ trước khi thu.

### 4.2. Làm tròn có bảo toàn tổng

Giả sử giảm 10.000 đồng cho ba phần có giá trị bằng nhau. Không thể cấp 3.333 đồng cho cả ba rồi bỏ mất 1 đồng. Một cách thực hiện:

1. Tính phần phân bổ lý thuyết theo tỷ trọng.
2. Lấy phần nguyên theo đơn vị tiền đang dùng.
3. Phân bổ phần dư cho các phần có số dư thập phân lớn nhất.
4. Nếu bằng nhau, dùng khóa sắp xếp ổn định, chẳng hạn mã dòng và thứ tự đơn vị hàng.

Kết quả có thể là 3.334, 3.333 và 3.333 đồng. Tổng đúng 10.000 đồng. Khi khách nhận phần thứ ba trước, hệ thống vẫn dùng phân bổ đã khóa; không chia lại theo thứ tự nhân viên quét.

Cùng nguyên tắc bảo toàn tổng áp dụng khi phân bổ trả trước. Phải biết khoản trả trước nào đã dùng, dùng cho phần nào và còn lại bao nhiêu. Nếu doanh nghiệp dùng phương án “khấu trừ hết ở lần đầu” thay vì chia cố định, hệ thống phải giữ hạn mức trả trước dùng chung và ngăn hai lần giao đồng thời cùng sử dụng khoản đó.

### 4.3. Phí giao hàng có điểm kích hoạt riêng

Ví dụ phí 30.000 đồng do khách trả, thu một lần khi có phần hàng được giao thành công đầu tiên:

- Lần giao thất bại: chưa kích hoạt khoản thu phí này.
- Lần đầu khách nhận hàng: kích hoạt toàn bộ 30.000 đồng.
- Các lần giao tiếp theo: không kích hoạt lại.
- Khách đã nhận hàng rồi yêu cầu trả: xử lý phí theo thỏa thuận riêng, không tự đảo ngược chỉ vì trạng thái hàng thay đổi.

“Thu phí một lần” cần một mã nghĩa vụ phí duy nhất, không chỉ một nhãn trên giao diện. Nếu hai kiện được giao bởi hai nhân viên, cả hai không được đồng thời coi mình là lần giao thành công đầu tiên rồi cùng thu phí.

## 5. Sản phẩm mẫu: ví dụ hoàn chỉnh giao một phần qua nhiều lần

### 5.1. Dữ kiện và chính sách

Đơn `DH-610` có ba đơn vị hàng, cho phép khách nhận lẻ. Các giá trị đã được người bán xác nhận:

| Phần hàng | Giá gốc | Giảm giá phân bổ | Giá hàng sau giảm | Trả trước phân bổ | Tiền hàng còn cần thu |
|---|---:|---:|---:|---:|---:|
| A-1 | 400.000 | 40.000 | 360.000 | 120.000 | 240.000 |
| B-1 | 200.000 | 20.000 | 180.000 | 60.000 | 120.000 |
| B-2 | 200.000 | 20.000 | 180.000 | 60.000 | 120.000 |
| **Tổng** | **800.000** | **80.000** | **720.000** | **240.000** | **480.000** |

Các giả định bổ sung:

- Kiện `K-610-1` chứa A-1 và B-1; kiện `K-610-2` chứa B-2.
- Phí giao hàng 30.000 đồng do khách trả, thu một lần ở lần giao thành công đầu tiên.
- Giá và giảm giá không tính lại khi giao một phần.
- Khoản trả trước phân bổ cố định theo bảng; chưa phát sinh hoàn tiền hay điều chỉnh.
- Chỉ giao khi đã thu đủ số tiền của phần được nhận, trừ khi có ngoại lệ công nợ được duyệt. Ví dụ này không dùng ngoại lệ đó.
- Nếu toàn bộ hàng được nhận, tổng khách còn trả là 510.000 đồng, gồm tiền hàng 480.000 đồng và phí 30.000 đồng.

### 5.2. Lần giao 1: khách chỉ nhận A-1

Nhân viên mở đúng lần giao `LG-610-1`. Khách nhận A-1, chưa nhận B-1; B-2 chưa đến lượt giao. Phần chưa nhận có kết quả riêng, không được ghi giao thành công theo toàn bộ kiện.

```text
T(1) = 360.000 + 30.000 = 390.000
P(1) = 120.000
K(1) = 0
Phải thu lần 1 = 390.000 - 120.000 = 270.000 đồng
```

Nếu thu đủ 270.000 đồng:

- A-1: đã giao; B-1 và B-2: chưa giao theo kết quả cụ thể.
- Giao dịch thu `TH-610-1`: 270.000 đồng, liên kết `LG-610-1`.
- Nghĩa vụ phí 30.000 đồng: đã kích hoạt và đã thanh toán.
- Tiền trả trước đã cấn trừ cho A-1: 120.000 đồng.
- Trả trước còn gắn với B-1 và B-2: 120.000 đồng, chưa được sử dụng cho A-1.
- COD dự kiến còn lại nếu khách nhận hai phần B: 240.000 đồng.

Không được thu 510.000 đồng chỉ vì đó là COD dự kiến ban đầu. Cũng không được lấy toàn bộ trả trước 240.000 đồng để giảm tiền lần đầu, vì giả định của ví dụ là phân bổ cố định.

### 5.3. Lần giao 2: không liên hệ được khách

Không có phần hàng mới được nhận. Phí không kích hoạt thêm và không có điều chỉnh:

```text
T(2) = 390.000
P(2) = 120.000
K(2) = 270.000
Phải thu thêm lần 2 = 0 đồng
```

Số 0 ở đây có nghĩa “không phát sinh khoản cần thu trong lần giao thất bại này”, không có nghĩa cả đơn đã hết nghĩa vụ. Hai phần B vẫn chờ xử lý, COD dự kiến còn lại vẫn là 240.000 đồng.

### 5.4. Lần giao 3: khách nhận B-1 và B-2

```text
T(3) = 720.000 + 30.000 = 750.000
P(3) = 240.000
K(3) = 270.000
Phải thu lần 3 = 750.000 - 240.000 - 270.000
               = 240.000 đồng
```

Sau khi thu đủ, tổng COD đã nhận là 270.000 + 240.000 = 510.000 đồng. Cộng trả trước 240.000 đồng thành 750.000 đồng, đúng bằng tiền hàng sau giảm giá cộng phí.

Nếu nhân viên quét lại B-1, số phải thu không được tăng. Nếu bản tin kết quả lần 1 gửi lại sau lần 3, tổng đã thu cũng không được tăng lên 780.000 đồng. Chìa khóa là ghi nhận duy nhất từng phần hàng và từng giao dịch tiền, không cộng dồn mọi bản tin nhận được.

### 5.5. Nhánh độc lập: B-1 và B-2 bị hủy sau lần giao 1

Đây là phương án thay thế cho lần giao 3, không cộng dồn với nhánh đã nhận đủ hàng. Theo chính sách ví dụ, không tính lại giảm giá và không hoàn phí đã kích hoạt:

- Nghĩa vụ đã thực hiện của A-1 và phí vẫn là 390.000 đồng.
- A-1 đã dùng 120.000 đồng trả trước, đã thu COD 270.000 đồng, nên phần này đã thanh toán đủ.
- 120.000 đồng trả trước gắn với hai phần B chưa giao cần được xử lý theo quy trình hoàn hoặc cấn trừ được khách và bên có thẩm quyền chấp thuận.
- Không thu thêm 240.000 đồng COD của hai phần B bị hủy.
- Không tự ghi COD âm 120.000 đồng để thay cho một giao dịch hoàn tiền có kiểm soát.

Đơn hàng có thể đã hết nhu cầu giao nhưng còn công việc hoàn trả tiền. “Kết thúc giao” và “kết thúc nghĩa vụ tài chính” là hai kết luận khác nhau.

### 5.6. Sản phẩm đầu ra và các quyết định thiết kế

Bảng chốt sau đây là đầu ra nghiệp vụ của nhánh nhận đủ hàng, có thể dùng làm dữ liệu kỳ vọng để nghiệm thu. Cột đã thu tính sau khi hoàn tất lần tương ứng; cột phải thu tính trước khoản nhận thêm của chính lần đó.

| Lần giao | Phần mới nhận | Tích lũy nghĩa vụ T | Trả trước được cấn trừ P | COD hợp lệ trước lần giao K | Phải thu lần này | Tổng COD sau lần giao | COD dự kiến hàng còn lại |
|---|---|---:|---:|---:|---:|---:|---:|
| LG-610-1 | A-1 | 390.000 | 120.000 | 0 | 270.000 | 270.000 | 240.000 |
| LG-610-2 | Không có | 390.000 | 120.000 | 270.000 | 0 | 270.000 | 240.000 |
| LG-610-3 | B-1, B-2 | 750.000 | 240.000 | 270.000 | 240.000 | 510.000 | 0 |

Bộ đầu ra còn gồm bản chốt từng lần, giao dịch thu TH-610-1 và TH-610-3 tương ứng lần 1 và lần 3, bằng chứng bàn giao đúng phần hàng và bảng kê liên kết các giao dịch đó. Mỗi bản chốt ghi phiên bản chỉ dẫn, nghĩa vụ phí duy nhất và người có quyền xử lý; chỉ lưu hoặc cho xem bằng chứng cần thiết theo phân quyền, không đưa dữ liệu cá nhân của khách vào bảng kê chia sẻ ngoài phạm vi được phép.

Ba quyết định thiết kế quan trọng:

1. **Chốt theo phần hàng thay vì số kiện:** A-1 và B-1 cùng kiện nhưng khách chỉ nhận A-1; nếu tính theo kiện sẽ đòi thừa tiền B-1 và làm sai bằng chứng giao hàng.
2. **Phân bổ cố định và tính tích lũy:** Giữ đúng phần trả trước của từng hàng, đồng thời trừ COD đã thu để lần 3 không thu lại phí hoặc tiền lần 1. Cách này cũng giải thích được vì sao lần 2 có số thu bằng 0 nhưng đơn chưa hết COD dự kiến.
3. **Tách nghĩa vụ, thu khách và nộp tiền:** Bản chốt xác định phải thu; giao dịch hợp lệ chứng minh đã thu; bảng kê nộp tiền xác định trách nhiệm giữ tiền. Không dùng việc chưa nộp quỹ để mở lại nợ khách.

Nhánh hủy hai phần B ở mục 5.5 là trường hợp biên thay thế cho hàng cuối của bảng, không được gộp với nhánh nhận đủ. Khi đó bản chốt kết thúc giao phải ghi COD cần thu thêm bằng 0, trả trước chưa sử dụng cần xử lý 120.000 đồng và trạng thái xử lý hoàn/cấn trừ riêng. Các tiêu chí nghiệm thu ở phần sau kiểm chứng cả kết quả bình thường lẫn gửi trùng, sai thứ tự và thiếu thu.

## 6. Luồng chốt số tiền tại cửa

```mermaid
flowchart TD
    A["Xác định lần giao và phiên bản chỉ dẫn thu hộ"] --> B["Xác nhận phần hàng khách nhận"]
    B --> C["Kiểm tra quyền giao một phần và điều kiện phí"]
    C --> D["Tính số phải thu và hiển thị chi tiết"]
    D --> E{"Có thay đổi hoặc kết quả thanh toán chưa rõ?"}
    E -->|Có| F["Tạm dừng thu hoặc bàn giao, xác minh theo thẩm quyền"]
    E -->|Không| G["Khách xác nhận số tiền và phương thức"]
    G --> H["Ghi nhận giao dịch thu tiền"]
    H --> I["Chốt kết quả phần hàng và bằng chứng giao nhận"]
    I --> J["Cập nhật bảng kê COD và nghĩa vụ còn lại"]
```

### 6.1. Chụp lại căn cứ tính tiền

Tại lúc khách xác nhận phần nhận, hệ thống tạo bản chốt có mã và phiên bản, gồm:

- Danh sách phần hàng, số lượng được nhận và phần không nhận.
- Phiên bản giá, giảm giá, trả trước và chỉ dẫn phí.
- Tiền đã thu được sử dụng để tính số dư.
- Phí mới phát sinh và mã nghĩa vụ phí.
- Tổng phải thu, thời điểm tính, nhân viên và thiết bị đang xử lý.

Không cần đưa toàn bộ dữ liệu quản trị ra màn hình khách. Tuy nhiên, nhân viên phải giải thích được “tiền hàng phần nhận + phí - trả trước - tiền đã trả = cần thu thêm”.

### 6.2. Thay đổi sau khi đã tính tiền

Nếu khách đổi từ nhận hai sản phẩm sang nhận một, bản chốt cũ hết hiệu lực và phải tính lại trước khi thu. Nếu giá hoặc phí từ trung tâm thay đổi trong lúc giao, không áp dụng âm thầm vào bản chốt khách đã xác nhận.

Nếu chưa thu: tạo bản chốt mới, thông báo số tiền mới và xin xác nhận lại. Nếu đã thu: giữ lịch sử giao dịch, tạo điều chỉnh và xử lý chênh lệch theo thẩm quyền. Không sửa trực tiếp số tiền của giao dịch đã nhận để làm cho báo cáo khớp.

### 6.3. Chốt hàng và tiền không phải lúc nào cũng đồng thời

Về vận hành, tiền và hàng có thể được xác nhận qua những bước khác nhau. Vì vậy cần có trạng thái trung gian kiểm soát được, chẳng hạn “đã nhận tiền, chờ chốt bàn giao” hoặc “kết quả thanh toán chưa rõ, chưa cho hoàn tất giao”.

Nếu đã thu nhưng không thể bàn giao, ghi sự cố và nghĩa vụ hoàn hoặc xử lý lại. Nếu bằng chứng giao hàng đã có nhưng thiếu giao dịch tiền, cần xác minh thiếu thu hoặc thiếu đồng bộ, không tự sinh giao dịch giả. Mục tiêu là không để đơn xuất hiện như hoàn tất bình thường trong khi một vế chưa được giải quyết.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét lại một kiện hoặc phần hàng rồi cộng lại giá trị hàng | Đồng nhất sự kiện quét với xác nhận nhận hàng; có thể tăng COD hoặc kích hoạt phí hai lần | Dùng quét để nhận diện, chỉ xác nhận mỗi phần hàng một lần trong phạm vi bàn giao; kiểm tra nghĩa vụ phí đã kích hoạt trước khi tính thêm |
| Gửi lại cùng giao dịch thu tiền rồi cộng thêm vào tổng thu | Cộng số bản tin thay vì giao dịch duy nhất; bảng kê báo thừa và làm sai số dư | Cùng mã giao dịch, cùng dữ liệu thì trả kết quả đã có, không ghi thêm; lưu dấu vết gửi lại để kiểm tra |
| Cùng mã giao dịch nhưng số tiền khác vẫn ghi đè | Coi bản tin đến sau là bản sửa được phép; mất căn cứ số tiền khách thực trả | Từ chối tự động, giữ dữ liệu gốc và bản xung đột; chỉ điều chỉnh bằng quy trình phê duyệt có liên kết, không sửa lịch sử |
| Bản tin giao thất bại cũ đến sau giao thành công làm hàng quay về chưa giao | Dùng thời điểm máy chủ nhận thay cho trình tự nghiệp vụ; mở lại khoản đã thu | Gắn đúng mã lần giao, thời gian sự kiện và phiên bản; giữ kết quả hợp lệ của lần sau, chuyển mâu thuẫn trong cùng lần giao sang xác minh |
| Hai nhân viên giao hai kiện cùng lúc đều trừ trả trước và thu phí lần đầu | Không có phân bổ hoặc quyền cập nhật nghĩa vụ dùng chung; thu phí hai lần hoặc dùng trả trước vượt mức | Phân bổ cố định không chồng lấn và cấp quyền duy nhất cho nghĩa vụ phí; nếu chưa bảo đảm quyền thu thì dừng xác minh trước khi thu |
| Chuyển khoản mất phản hồi nhưng thu tiền mặt ngay | Đồng nhất thiếu phản hồi với thanh toán thất bại; khách có thể bị thu hai lần | Treo trạng thái chưa rõ, tra cứu theo mã thanh toán; chỉ đổi phương thức khi kết quả cũ đã được xử lý theo quy tắc của kênh |
| Khách nhận một phần hàng hoặc trả một phần tiền đều ghi là hoàn tất thu đủ | Trộn phạm vi hàng với phạm vi tiền; thiếu thu bị che khuất | Ghi phần thực nhận và số thực thu riêng; nếu còn thiếu thì dừng hoàn tất bình thường hoặc dùng ngoại lệ công nợ đã được duyệt |
| Khách trả đủ nhưng nhân viên nộp thiếu lại bị báo còn nợ | Gộp tiền đã thu khách và tiền đã nộp quỹ; đòi khách trả lần hai | Giữ trạng thái khách đã thanh toán khi có căn cứ; mở chênh lệch nộp tiền theo bảng kê, biên nhận và người giữ tiền để xác minh |
| Trả hàng sau khi thu rồi xóa giao dịch hoặc tự trừ vào lần thu khác | Muốn làm số dư khớp nhanh nhưng mất lịch sử và trách nhiệm hoàn tiền | Tạo nghĩa vụ hoàn/điều chỉnh liên kết giao dịch gốc, theo dõi phê duyệt và thực trả; không xóa khoản khách đã trả |

### Mất kết nối không làm mất trách nhiệm chống thu trùng

Nếu cho phép thu tiền mặt ngoại tuyến, cần quy định ít nhất:

- Thiết bị giữ bản chốt đã được cấp, danh sách phần hàng và mã giao dịch có thể đối chiếu khi đồng bộ.
- Ai đang được quyền xử lý phần hàng đó và quyền có còn hiệu lực không.
- Nhân viên được thu theo bản chốt nào, trong khoảng điều kiện nào; không tự tăng COD khi không xác minh được.
- Sau khi đã nhận tiền, thiết bị ghi nhận bền vững trước khi cho thao tác lại, cung cấp xác nhận cho khách theo quy trình.
- Khi đồng bộ lại, cùng mã giao dịch không tạo thêm khoản thu; xung đột phải được xử lý trước khi kết luận bảng kê đã khớp.

Chỉ có mã giao dịch duy nhất không đủ bảo đảm hai nhân viên ngoại tuyến không thu cùng một nghĩa vụ. Nếu không bảo đảm được một đầu mối có quyền thu hoặc không còn chắc chắn về bản chốt, cần dừng thu và xác minh. Không hứa rằng hệ thống luôn tính đúng dữ liệu dùng chung khi các bên đều không có thông tin mới nhất.

## 7. Dữ liệu tối thiểu và các bất biến nghiệp vụ

### 7.1. Dữ liệu cần truy xuất khi có khiếu nại

| Nhóm | Dữ liệu quan trọng |
|---|---|
| Nhận diện | Mã đơn, vận đơn, kiện, phần hàng, lần giao |
| Căn cứ tiền | Phiên bản chỉ dẫn, giá sau phân bổ, giảm giá, trả trước, nghĩa vụ phí, điều chỉnh được duyệt |
| Bản chốt lần giao | Phần nhận, phần chưa nhận, số phải thu, phiên bản, người xác nhận |
| Nhật ký quét | Mã được quét, loại sự kiện, nhân viên, thiết bị, thời gian sự kiện, thời gian máy chủ nhận, mã sự kiện |
| Thu tiền | Mã giao dịch, số tiền, phương thức, trạng thái, liên kết bản chốt và nghĩa vụ, thời điểm xác nhận |
| Bằng chứng | Bằng chứng giao phần hàng, xác nhận thanh toán phù hợp, người thực hiện và nguồn dữ liệu |
| Đối chiếu | Mã bảng kê, số phải thu, thực thu, nộp quỹ, số chênh lệch, người giữ tiền, trạng thái xử lý |

Nhật ký quét xác định hàng đã đi qua bước nào, POD xác định phần hàng đã giao theo bằng chứng nào, còn giao dịch tiền xác định khoản đã thu. Không dùng một loại bằng chứng thay cho cả ba.

### 7.2. Các bất biến phải kiểm chứng được

1. Tổng phần hàng phân bổ không vượt số lượng đặt đã được duyệt; một đơn vị hàng không đồng thời thuộc hai lần bàn giao thành công còn hiệu lực.
2. Tổng giảm giá phân bổ bằng tổng giảm giá được duyệt trong đúng phạm vi, kể cả phần lẻ.
3. Tổng tiền trả trước đã cấn trừ không vượt khoản trả trước đủ điều kiện; một phần trả trước không bị sử dụng đồng thời ở hai nơi.
4. Một nghĩa vụ phí chỉ được kích hoạt theo đúng số lần và điều kiện của chính sách.
5. Tổng tiền ghi nhận thu là tổng giao dịch hợp lệ duy nhất, không phải tổng số bản tin gửi đến.
6. Số phải thu tại cửa không âm. Số dư có lợi cho khách phải hiện thành khoản cần xử lý, không bị mất khi áp dụng phép chặn số phải thu về 0.
7. Thay đổi giá, kết quả giao hoặc hoàn tiền đều giữ được liên kết với phiên bản và giao dịch gốc.
8. Trạng thái nhân viên đã nộp tiền không quyết định việc khách đã trả tiền hay chưa.

### 7.3. Bảng kê phải thể hiện được chênh lệch ở đúng chỗ

Sau lần giao 1 của ví dụ, bảng kê có thể ghi:

| Chỉ tiêu | Số tiền |
|---|---:|
| Phải thu lần giao 1 | 270.000 |
| Đã thu khách, có giao dịch hợp lệ | 270.000 |
| Thiếu thu khách | 0 |
| Tiền mặt đã nộp theo giao dịch nộp quỹ | 260.000 |
| Chênh lệch cần đối chiếu ở khâu nộp tiền | 10.000 |

Giả định không có số dư tiền mặt trước đó hay khoản bàn giao khác trong phạm vi bảng này. Chênh lệch 10.000 đồng chưa tự chứng minh nguyên nhân hoặc lỗi của cá nhân. Cần đối chiếu biên nhận, người bàn giao, người nhận và giao dịch nộp quỹ. Tuy nhiên, nó không được chuyển thành 10.000 đồng khách còn nợ khi giao dịch thu 270.000 đồng của khách đã được xác minh.

## 8. Chuyển quy tắc thành tiêu chí nghiệm thu

Các tiêu chí dưới đây tập trung vào vận hành thu hộ, không chỉ kiểm tra phép cộng trên giao diện.

### TC1. Nhận một phần thì chỉ thu đúng phần được nhận

**Cho trước:** Dữ kiện `DH-610`, chưa có lần giao thành công và chưa thu COD.

**Khi:** Khách chỉ nhận A-1.

**Thì:** Số phải thu là 270.000 đồng; hiển thị 360.000 đồng tiền hàng sau giảm, 30.000 đồng phí và 120.000 đồng trả trước. B-1, B-2 không được ghi giao thành công hoặc đưa vào nghĩa vụ hàng đã nhận.

### TC2. Giao thất bại không xóa nghĩa vụ của hàng chưa giao

**Cho trước:** Lần giao 1 đã hoàn tất và thu 270.000 đồng.

**Khi:** Lần giao 2 không liên hệ được khách.

**Thì:** Số thu thêm của lần này là 0; COD dự kiến còn lại vẫn 240.000 đồng; không thu phí lần nữa; không kết luận cả đơn đã thanh toán xong.

### TC3. Nhận phần còn lại không thu lại tiền và phí đã thu

**Cho trước:** A-1 đã giao, đã thu 270.000 đồng.

**Khi:** Lần giao 3 nhận cả B-1, B-2.

**Thì:** Phải thu 240.000 đồng; sau thu đủ, tổng COD là 510.000 đồng và nghĩa vụ còn phải thu là 0.

### TC4. Quét trùng và gửi lại không tăng hàng hoặc tiền

**Cho trước:** B-1 đã được ghi nhận trong lần giao 3; giao dịch thu lần 3 có một mã duy nhất.

**Khi:** Quét lại B-1 và gửi lại cùng giao dịch thu với cùng dữ liệu.

**Thì:** Không tăng số lượng giao, không tạo phí mới, không cộng thêm tiền thu; có thể truy ra việc gửi lại qua nhật ký. Nếu cùng mã giao dịch nhưng số tiền khác, phải báo xung đột thay vì ghi đè.

### TC5. Bản tin đến sai thứ tự không đảo lịch sử đã xác nhận

**Cho trước:** Lần giao 3 đã hoàn tất hợp lệ.

**Khi:** Máy chủ mới nhận bản tin giao thất bại của lần giao 2.

**Thì:** Gắn bản tin đúng lần giao 2; không chuyển B-1, B-2 về chưa giao; không mở lại khoản 240.000 đồng đã thu.

### TC6. Thay đổi phần nhận làm bản chốt cũ mất hiệu lực

**Cho trước:** Chưa thu tiền; bản chốt đang tính cho A-1 và B-1 ở lần đầu.

**Khi:** Khách đổi sang chỉ nhận A-1.

**Thì:** Bản chốt cũ không còn dùng để thu. Bản mới phải hiển thị 270.000 đồng, xác nhận lại phần nhận và không giữ phí hay giảm giá theo một phiên bản mâu thuẫn.

### TC7. Thiếu thu không được tự biến thành đã thu đủ

**Cho trước:** Phải thu 270.000 đồng; chính sách không cho giao khi còn thiếu tiền và chưa có ngoại lệ được duyệt.

**Khi:** Khách chỉ trả 250.000 đồng.

**Thì:** Ghi đúng số thực nhận theo kết quả thực tế, không đánh dấu thu đủ. Chưa cho hoàn tất giao bình thường. Nếu không thể tiếp tục, xử lý khoản đã nhận và hàng theo quy trình sự cố, không sửa 250.000 thành 270.000 đồng.

### TC8. Tiền đã thu nhưng nộp thiếu không thành công nợ khách

**Cho trước:** Có căn cứ khách đã trả đủ 270.000 đồng.

**Khi:** Bảng kê nộp quỹ mới xác nhận 260.000 đồng trong cùng phạm vi đối chiếu.

**Thì:** Khách không bị yêu cầu trả lại 10.000 đồng; phát sinh chênh lệch nộp tiền cần xác minh, giữ nguyên giao dịch thu gốc.

### TC9. Thanh toán chưa rõ kết quả không được thu lại ngay

**Cho trước:** Nhân viên khởi tạo thanh toán 270.000 đồng, kênh thanh toán chưa trả kết quả cuối cùng.

**Khi:** Khách yêu cầu chuyển sang trả tiền mặt.

**Thì:** Hệ thống yêu cầu xác minh hoặc hủy theo khả năng của kênh trước khi chấp nhận lần thu mới; không coi việc bấm quay lại là bằng chứng giao dịch cũ thất bại.

### TC10. Phần lẻ phân bổ không phụ thuộc thứ tự giao

**Cho trước:** Ba phần bằng nhau được phân bổ giảm giá 10.000 đồng theo kết quả đã khóa 3.334, 3.333 và 3.333 đồng.

**Khi:** Các phần được giao khác thứ tự ban đầu.

**Thì:** Mỗi phần vẫn giữ số giảm giá đã phân bổ; tổng bằng 10.000 đồng; không mất hoặc phát sinh 1 đồng do tính lại từng lần.

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn dữ liệu giữa các bài. Tất cả số tiền là VND; chỉ dùng bằng chứng được phép truy cập, không bổ sung giao dịch hoặc chứng từ không có thật để làm bảng kê khớp.

### Bài 1. Tính COD theo phần nhận

Một đơn độc lập DH-720 có hai phần hàng X và Y:

- X: giá sau giảm 300.000 đồng, trả trước phân bổ 90.000 đồng.
- Y: giá sau giảm 200.000 đồng, trả trước phân bổ 60.000 đồng.
- Phí khách trả 25.000 đồng, thu một lần ở lần giao thành công đầu tiên.
- Cho phép nhận lẻ; giá không tính lại; không có khoản đã thu hay điều chỉnh trước đó.

Lập bảng kết quả và giải thích các câu sau:

1.1. Lần giao đầu chỉ nhận Y thì phải thu bao nhiêu?

1.2. Sau khi lần đầu thu đủ, lần giao sau nhận X thì phải thu bao nhiêu? Tổng COD là bao nhiêu?

1.3. Nếu bản tin thu tiền lần đầu gửi lại hai lần với cùng mã, cùng dữ liệu thì bảng kê thay đổi thế nào?

1.4. Ở nhánh thay thế của lần đầu, nhân viên thực tế chỉ nhận 150.000 đồng. Có được ghi thu đủ không, và xử lý trạng thái thế nào? Doanh nghiệp không cho giao thiếu tiền, chưa có ngoại lệ.

1.5. Ở nhánh thay thế sau khi Y đã giao và thu đủ, khách hủy X thì khoản trả trước gắn với X cần xử lý thế nào? Phí đã phát sinh không tự hoàn theo chính sách của bài này.

Câu 1.4 và 1.5 là các nhánh riêng; không dùng khoản thiếu thu của câu 1.4 để cộng vào kết quả nhận đủ ở câu 1.2.

### Bài 2. Phân bổ tiền lẻ không lệ thuộc thứ tự giao

Đơn DH-830 có ba phần P-1, P-2, P-3, mỗi phần giá 100.000 đồng. Giảm giá toàn đơn 10.000 đồng chia theo giá trị; lấy số nguyên đồng, phân bổ phần dư cho mã phần hàng tăng dần khi tỷ trọng bằng nhau. Trả trước 30.000 đồng chia đều cố định, phí khách trả bằng 0. Cho giao lẻ, không tính lại giá; chưa thu COD.

2.1. Lập bảng giảm giá, trả trước và tiền hàng còn thu cho từng phần, chứng minh bảo toàn tổng.

2.2. Khách nhận P-3 trước và trả đủ. Tính số phải thu lần đó và số COD dự kiến còn lại; giải thích tại sao không chia lại giảm giá cho hai phần chưa giao.

### Bài 3. Đối chiếu ngoại tuyến, gửi lại và nộp thiếu

DH-901 chỉ có phần Z giá sau giảm 250.000 đồng, trả trước cố định 50.000 đồng, không có phí. LG-901-1 giao Z theo bản chốt S-901-V1 đã được duyệt; chỉ NV-01 có quyền thu còn hiệu lực trong giai đoạn ngoại tuyến. Có bằng chứng được phép sử dụng xác nhận khách nhận Z và trả tiền mặt 200.000 đồng. Các bản tin đồng bộ như sau, cùng một ngày:

| Bản tin | Nội dung và thời gian nghiệp vụ | Thời điểm máy chủ nhận |
|---|---|---|
| E-31 | Giao dịch TX-901, LG-901-1, thu 200.000 đồng lúc 11:00 | 12:10 |
| E-32 | Gửi lại TX-901, cùng dữ liệu như E-31 | 12:11 |
| E-33 | LG-901-0 giao thất bại, xảy ra lúc 10:00 | 12:12 |
| E-34 | Quét lại Z thuộc LG-901-1 lúc 11:01, không có phần hàng mới | 12:13 |

Biên nhận nộp quỹ hợp lệ sau đó chỉ có 190.000 đồng. Giả định không có tiền mặt đầu kỳ, khoản bàn giao khác hoặc hoàn tiền trong phạm vi này.

3.1. Lập bảng quyết định xử lý bốn bản tin: bản tin nào ghi nhận tiền, lưu dấu gửi lại hoặc gắn vào lần giao cũ? Có bản tin nào làm tăng COD hoặc đảo kết quả Z không?

3.2. Lập bảng gồm phải thu khách, đã thu khách, khách còn nợ, đã nộp quỹ và chênh lệch cần xác minh. Nêu bằng chứng cần đối chiếu để xác định nguyên nhân, không quy kết cá nhân chỉ từ chênh lệch.

3.3. Nếu có thêm bản tin cùng TX-901 nhưng số tiền 210.000 đồng, có được ghi đè 200.000 đồng đã xác minh không? Nêu hành động xử lý.

### Bài 4. Thiết kế thu hộ khi giao đồng thời và thanh toán chưa rõ

Đơn DH-950 có M giá sau giảm 180.000 đồng, trả trước 30.000 đồng; N giá sau giảm 120.000 đồng, trả trước 20.000 đồng. Phí khách trả 20.000 đồng, thu duy nhất khi có phần giao thành công đầu tiên, không hoàn khi phần còn lại bị hủy. Hai nhân viên đang trực tuyến, giao M và N trong hai lần giao khác nhau cùng thời điểm. Chưa có COD đã thu. Hệ thống có thể cấp quyền độc quyền cho nghĩa vụ phí và kiểm soát điều kiện chốt từng lần giao; tình huống quy định nhân viên giao M nhận quyền này trước. Phân bổ trả trước cố định; không được giao thiếu tiền, không có ngoại lệ công nợ.

4.1. Tính bản chốt của M, N và tổng COD nếu cả hai được giao, thu đủ; giải thích cơ chế ngăn thu trùng phí khi hai nhân viên cùng thao tác.

4.2. M khởi tạo chuyển khoản đúng số phải thu nhưng chưa rõ kết quả; khách muốn trả tiền mặt. Viết ít nhất ba quy tắc quyết định và hai tiêu chí Cho trước–Khi–Thì để không thu trùng hoặc hoàn tất giao sai. Nếu quyền phí được giải phóng hay chuyển cho N, bản chốt liên quan phải được vô hiệu hóa/tính lại trước khi thu, không tự đổi số tiền khách đã xác nhận.

4.3. Nhánh thay thế: M đã giao và thu đủ, N chưa giao và bị hủy. Xác định COD cần thu thêm, số trả trước cần xử lý và viết một tiêu chí nghiệm thu cho nhánh hủy. Không cộng nhánh này vào nhánh nhận đủ ở câu 4.1.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

### Bài 1

**1.1.** Y phải thu 200.000 - 60.000 + 25.000 = **165.000 đồng**. Phí kích hoạt ở lần nhận Y; trả trước của X chưa được dùng cho Y vì đã phân bổ cố định.

**1.2.** X phải thu 300.000 - 90.000 = **210.000 đồng**. Tổng COD là **375.000 đồng**; cộng trả trước 150.000 đồng bằng tổng nghĩa vụ 525.000 đồng. Phí không thu lại vì đã thanh toán ở lần đầu.

| Lần giao của nhánh nhận đủ | Phần nhận | COD phải thu | Tổng COD sau thu đủ |
|---|---|---:|---:|
| Đầu | Y | 165.000 | 165.000 |
| Sau | X | 210.000 | 375.000 |

**1.3.** Bảng kê chỉ có một giao dịch thu hợp lệ 165.000 đồng cho lần đầu; giữ dấu vết hai lần gửi lại. Cùng mã và cùng dữ liệu không phải hai lần khách trả thêm.

**1.4.** Không được ghi thu đủ: thiếu **15.000 đồng** so với bản chốt 165.000 đồng. Ghi đúng thực nhận 150.000 đồng, chưa hoàn tất giao bình thường; xử lý phần thiếu hoặc khoản đã nhận và hàng theo quy trình sự cố. Không sửa số tiền hay tạo khoản thu giả để khép lần giao.

**1.5.** Không thu COD 210.000 đồng của X bị hủy. **90.000 đồng** trả trước của X cần xử lý hoàn hoặc cấn trừ theo thỏa thuận, thẩm quyền và xác nhận cần thiết; không âm thầm chuyển sang Y. Y đã được thanh toán đủ và phí đã phát sinh không tự hoàn theo dữ kiện nhánh này.

### Bài 2

**2.1.** Kết quả phân bổ:

| Phần | Giảm giá | Giá sau giảm | Trả trước | COD của phần |
|---|---:|---:|---:|---:|
| P-1 | 3.334 | 96.666 | 10.000 | 86.666 |
| P-2 | 3.333 | 96.667 | 10.000 | 86.667 |
| P-3 | 3.333 | 96.667 | 10.000 | 86.667 |
| Tổng | 10.000 | 290.000 | 30.000 | 260.000 |

Phần dư 1 đồng vào P-1 theo khóa ổn định. Tổng giảm giá đúng 10.000 đồng, tổng trả trước đúng 30.000 đồng và COD cộng trả trước bằng 290.000 đồng, nên không thất thoát phần lẻ.

**2.2.** Nhận P-3 phải thu **86.667 đồng**; COD dự kiến còn lại là **173.333 đồng**. Không phân bổ lại vì các phần đã có giá trị được duyệt; chia lại theo thứ tự giao sẽ đổi nghĩa vụ của cùng một phần hàng và có thể làm tổng lệch 1 đồng.

### Bài 3

**3.1.** Xử lý theo danh tính nghiệp vụ thay vì cộng mọi bản tin:

| Bản tin | Quyết định |
|---|---|
| E-31 | Ghi nhận TX-901 đúng một lần: đã thu khách 200.000 đồng, liên kết S-901-V1 và LG-901-1 sau khi kiểm chứng quyền thu, bản chốt và bằng chứng |
| E-32 | Trả kết quả giao dịch đã có, lưu dấu gửi lại; không cộng tiền |
| E-33 | Gắn kết quả thất bại vào LG-901-0; không đảo kết quả thành công của LG-901-1 |
| E-34 | Lưu sự kiện quét lại; không tạo phần nhận mới, không tăng nghĩa vụ hay tiền thu |

Không bản tin gửi lại hoặc đến muộn nào làm tăng COD. Bằng chứng giao phần Z và giao dịch tiền đã xác minh mới là căn cứ cho hai vế hàng, tiền; riêng bản tin thu tiền không đủ để tự xác nhận giao hàng.

**3.2.** Bảng đối chiếu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Phải thu khách | 200.000 |
| Đã thu khách | 200.000 |
| Khách còn nợ | 0 |
| Đã nộp quỹ | 190.000 |
| Chênh lệch nộp tiền cần xác minh | 10.000 |

Đối chiếu giao dịch thu, xác nhận khách trả, bảng kê bàn giao, biên nhận quỹ, người giao–người nhận và phạm vi kỳ đối chiếu. Thiếu ở khâu nộp tiền chưa chứng minh nguyên nhân hay lỗi cá nhân và không chuyển thành nợ của khách đã trả đủ.

**3.3.** Không ghi đè. Giữ TX-901 đã xác minh là 200.000 đồng, lưu bản tin xung đột 210.000 đồng cùng nguồn và thời điểm, chuyển xác minh theo thẩm quyền. Chỉ tạo điều chỉnh có căn cứ, liên kết gốc khi được duyệt; chưa kết luận bảng kê khớp trong khi xung đột còn mở.

### Bài 4

**4.1.** M: 180.000 - 30.000 + 20.000 = **170.000 đồng**. N: 120.000 - 20.000 = **100.000 đồng**. Tổng COD **270.000 đồng**; cộng trả trước 50.000 đồng bằng tiền hàng 300.000 đồng cộng phí 20.000 đồng. Nghĩa vụ phí có mã duy nhất và quyền xử lý chỉ cấp cho lần giao M; N không được tự suy ra mình cũng là lần đầu rồi thu thêm 20.000 đồng. Cấp quyền là kiểm soát trước thu, không tự chứng minh phí đã được khách thanh toán; trạng thái phải phân biệt quyền đang giữ, đã phát sinh và đã thu. Theo chính sách phí phát sinh ở lần thành công đầu, N chưa được chốt giao thành công trước M khi M còn giữ quyền mà chưa hoàn tất. Nếu N cần trở thành lần đầu, phải giải quyết giao dịch đang mở, chuyển quyền và tính lại hai bản chốt trước khi thu: khi đó N là 120.000 đồng, M là 150.000 đồng. Không chỉ khóa phí rồi cho N giao trước mà bỏ qua điểm kích hoạt.

**4.2.** Bộ quy tắc tối thiểu:

- Thanh toán 170.000 đồng chưa rõ phải ở trạng thái chờ xác minh, không ghi thành đã thu đủ hoặc thất bại chỉ vì mất phản hồi.
- Chưa chấp nhận thu tiền mặt cho cùng nghĩa vụ cho đến khi kết quả cũ đã xác minh hoặc được hủy có xác nhận phù hợp của kênh; nếu đã thành công thì không thu lần nữa.
- Chưa hoàn tất giao M bình thường khi chưa đủ căn cứ thanh toán. Nếu đã nhận tiền nhưng chưa giao được, giữ giao dịch và mở sự cố xử lý hàng, tiền.
- Giữ kiểm soát độc quyền nghĩa vụ phí trong lúc xử lý. Không giải phóng quyền khi giao dịch M vẫn có thể thành công rồi để N thu thêm cùng phí; mọi chuyển quyền cần xử lý trạng thái liên quan và bản chốt bị ảnh hưởng trước. N chưa được chốt thành công trước khi điều kiện lần thành công đầu và phí được giải quyết nhất quán.

**TC4.2-A — Cho trước:** M có thanh toán 170.000 đồng đang chờ, chưa giao. **Khi:** Khách đề nghị trả tiền mặt. **Thì:** Không tạo khoản thu tiền mặt và không hoàn tất giao M; N cũng chưa được chốt trước M theo bản chốt chưa có phí của N. Tra cứu kết quả theo mã thanh toán, giữ bản chốt và dấu vết xử lý. Vì kết quả chưa rõ không đồng nghĩa tiền chưa bị trừ hoặc nghĩa vụ phí đã được giải phóng.

**TC4.2-B — Cho trước:** Cùng giao dịch M sau đó được kênh xác nhận thành công, chưa phát sinh thu mới. **Khi:** Nhân viên xác nhận kết quả và bàn giao M đúng bằng chứng. **Thì:** Ghi 170.000 đồng đã thu đúng một lần, phí đã thanh toán một lần; N vẫn chỉ phải thu 100.000 đồng nếu nhận. Nếu kênh xác nhận thất bại cuối cùng thì mới cho chọn phương thức khác với bản chốt còn hiệu lực, vì đó là căn cứ tránh thu hai lần.

**4.3.** COD cần thu thêm cho N bị hủy bằng **0**; **20.000 đồng** trả trước của N là khoản cần xử lý hoàn/cấn trừ, không mất đi và không biến thành COD âm. M đã dùng 30.000 đồng trả trước và thu 170.000 đồng, đủ cho hàng M cùng phí: 200.000 đồng.

**TC4.3 — Cho trước:** M đã giao, thu 170.000 đồng; N chưa giao, còn trả trước 20.000 đồng. **Khi:** N bị hủy hợp lệ. **Thì:** Không thu COD 100.000 đồng của N, không hoàn lại phí theo dữ kiện bài, mở nghĩa vụ xử lý trả trước 20.000 đồng với trạng thái và người phụ trách; chỉ đóng tài chính khi nghĩa vụ này được giải quyết có căn cứ. Vì hết nhu cầu giao không đồng nghĩa hết việc tài chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai kiện cùng một vận đơn không mặc nhiên tạo hai khoản COD bằng nhau?
2. Số phải thu của lần giao hiện tại khác COD dự kiến còn lại của cả đơn ở điểm nào?
3. Nhật ký quét, POD và giao dịch tiền chứng minh ba khía cạnh khác nhau như thế nào?
4. Tại sao khách đã trả đủ không trở thành còn nợ khi nhân viên nộp quỹ thiếu?
5. Nếu trả trước cộng COD đã thu lớn hơn nghĩa vụ sau điều chỉnh, chỉ hiển thị số phải thu bằng 0 đã đủ chưa?
6. Mã giao dịch duy nhất có đủ ngăn hai nhân viên ngoại tuyến cùng thu một nghĩa vụ không? Cần kiểm soát gì thêm?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Kiện là đơn vị đóng gói, còn COD gắn với nghĩa vụ thanh toán đã phân bổ. Hai kiện có thể chứa các phần giá trị khác nhau hoặc cùng thuộc một nghĩa vụ cấp vận đơn, nên sao chép toàn bộ tiền vào từng kiện sẽ thu trùng.
2. Số phải thu hiện tại chỉ căn cứ phần đang nhận, phí đủ điều kiện, trả trước và tiền đã trả cho đúng phạm vi. COD dự kiến còn lại phản ánh phần chưa nhận nếu sẽ giao theo kế hoạch; lần giao thất bại có thể thu 0 nhưng vẫn còn COD dự kiến.
3. Nhật ký quét chứng minh sự kiện nhận diện/di chuyển; POD chứng minh phần hàng bàn giao theo bằng chứng; giao dịch tiền chứng minh khoản đã thu theo trạng thái xác nhận. Không loại nào tự thay thế đầy đủ hai loại kia, vì hàng và tiền có thể chưa chốt cùng lúc.
4. Thu từ khách và nộp tiền về quỹ là hai quan hệ trách nhiệm khác nhau. Khi có căn cứ khách trả đủ, thiếu quỹ là chênh lệch bàn giao/nộp tiền cần xác minh, không phải lý do đòi khách trả lại.
5. Chưa đủ. Phải biểu diễn phần trả thừa hoặc khoản trả trước chưa dùng thành nghĩa vụ xử lý riêng có căn cứ và trạng thái; phép chặn về 0 chỉ ngăn số phải thu âm, không được xóa quyền lợi tiền của khách.
6. Không. Hai nhân viên có thể tạo hai mã giao dịch khác nhau cho cùng khoản nợ. Cần phân bổ không chồng lấn hoặc một đầu mối có quyền thu còn hiệu lực, bản chốt được duyệt và quy tắc dừng xác minh khi không bảo đảm quyền hay số dư mới nhất.

</details>

## Checklist nghiệm thu

- [ ] Đã mô tả quan hệ đơn–kiện–vận đơn–lần giao và nhận diện phần hàng đủ chi tiết để tính tiền khi giao lẻ.
- [ ] Phạm vi thu hộ không chồng lấn; tổng phần hàng được ghi nhận không vượt số lượng được duyệt.
- [ ] Mỗi bản chốt truy được phiên bản giá, giảm giá, trả trước, phần nhận, phí và các giao dịch đã dùng tính số dư.
- [ ] Tổng phân bổ giảm giá và trả trước bảo toàn đến đơn vị đồng; đổi thứ tự giao không đổi số phân bổ đã khóa.
- [ ] Nghĩa vụ phí có điều kiện kích hoạt và mã duy nhất; hai lần giao đồng thời không cùng thu một phí hoặc dùng chung trả trước hai lần.
- [ ] Có ca nghiệm thu giao một phần, lần thất bại và hủy phần còn lại; không thu hàng chưa nhận theo chính sách của bài.
- [ ] Gửi lại cùng giao dịch/cùng dữ liệu không cộng thêm; cùng mã/khác dữ liệu bị giữ xung đột, không ghi đè lịch sử.
- [ ] Bản tin đến muộn được gắn đúng lần giao và phiên bản; không đảo kết quả hợp lệ chỉ vì máy chủ nhận sau.
- [ ] Thanh toán chưa rõ và thu ngoại tuyến có điều kiện dừng/xác minh; chưa đủ căn cứ thì không thu lại hay hoàn tất giao bình thường.
- [ ] Bảng kê tách phải thu, đã thu khách, đã nộp quỹ và chênh lệch; có người phụ trách xác minh, không tự chuyển thiếu quỹ thành nợ khách.
- [ ] Hoàn tiền, trả trước chưa dùng và điều chỉnh có liên kết giao dịch gốc, thẩm quyền và trạng thái riêng; không tạo giao dịch giả để làm khớp số.
- [ ] Nhật ký quét, POD và bằng chứng thanh toán được liên kết đúng phạm vi, chỉ thu thập/chia sẻ dữ liệu cần thiết với người được phép truy cập.

## Kết luận

Số COD đúng được xác định từ **phần hàng được chấp nhận, phiên bản nghĩa vụ được duyệt, trả trước được phân bổ, phí đã đủ điều kiện và tiền thực sự đã thu**. Mã kiện giúp theo dõi vận hành nhưng không tự quyết định số tiền. Mỗi lần giao phải để lại được căn cứ vì sao phải thu con số đó, đã thu bằng giao dịch nào và phần còn lại thuộc về khách, người bán hay người đang giữ tiền.

Một quy tắc đạt yêu cầu là quy tắc vẫn cho kết quả giải thích được khi giao một phần, quét trùng, bản tin sai thứ tự, mất kết nối và lệch bảng kê. Nếu chỉ đúng trong ca giao đủ một lần, mô hình COD chưa đủ cho vận hành thực tế.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm và bối cảnh sự kiện để thiết kế nhật ký quét, nhận diện và đối chiếu phần hàng qua các bước bàn giao.
2. [Cơ sở dữ liệu quốc gia về văn bản pháp luật — Luật Bưu chính số 49/2010/QH12](https://vbpl.vn/): Tra cứu quy định về cung ứng, sử dụng dịch vụ bưu chính, quyền và nghĩa vụ các bên; dùng đối chiếu trách nhiệm vận chuyển và điều kiện dịch vụ trước khi chốt quy trình giao, thu hộ.
3. [Cổng văn bản Chính phủ — Nghị định số 52/2024/NĐ-CP về thanh toán không dùng tiền mặt](https://vanban.chinhphu.vn/): Tra cứu khung pháp lý thanh toán không dùng tiền mặt để phối hợp với quy định và trạng thái xác nhận của kênh thanh toán khi phân tích chuyển khoản thu hộ.

Hai liên kết văn bản dẫn tới cổng chính thức để tìm đúng số hiệu và kiểm tra hiệu lực, sửa đổi tại thời điểm áp dụng. Các nguồn không mặc định ấn định công thức phân bổ COD giao một phần; công thức, phí và thẩm quyền trong bài là chính sách minh họa cần được các bên xác nhận trong chỉ dẫn thu hộ/hợp đồng thực tế.
