# Thực hành tính tiền hoàn cho một món trong combo có quà tặng

> **Trọng tâm bài học:** Tính tiền hoàn cho đúng đơn vị trong combo từ phân bổ giá và mã đã chốt, rồi tách tác động của quà tặng khỏi giá trị hàng trả. **Nguyên tắc cốt lõi:** Một quyền quà chỉ được điều chỉnh một lần và một nghĩa vụ hoàn chỉ được thực hiện đúng số đã duyệt, kể cả khi yêu cầu lặp hoặc kết quả về muộn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Dựng bảng tiền từng thành phần, kiểm tra tổng giá combo, phần mã và tiền đã thu của đơn.
- Tính tiền trả một hoặc nhiều đơn vị theo phân bổ gốc, kể cả phần dư một đồng.
- So sánh ba phương án quà bằng bảng giá trị hàng trả, điều chỉnh và số thực gửi hoàn.
- Đặc tả trạng thái kiểm nhận, quyết định quà và hạn mức hoàn để chặn trùng khi xử lý đồng thời.
- Viết tiêu chí Given–When–Then và đối soát kết quả tiền, hàng, quyền lợi của một hồ sơ trả.

## 1. Bài toán: khách trả một món, không phải trả lại toàn bộ phép tính ban đầu

Một đơn hàng có combo hai món, một sản phẩm mua thêm, một mã giảm giá và một quà tặng giá 0 đồng. Khách chỉ muốn trả một món trong combo. Nhìn giá niêm yết của món đó rồi hoàn lại số tiền tương ứng là cách tính dễ hiểu nhưng có thể sai: khách chưa từng trả đủ giá niêm yết cho món này, phần giảm của combo và mã cấp đơn đã làm thay đổi số tiền thực trả. Ngược lại, lấy giá combo chia đều theo số món cũng có thể hoàn thiếu hoặc hoàn thừa nếu các món có giá trị khác nhau.

Quà tặng đặt thêm một câu hỏi riêng: sau khi trả món, khách còn đáp ứng điều kiện nhận quà hay không? Câu trả lời này quyết định cần nhận lại quà, cho khách giữ theo một ngoại lệ được duyệt, hay áp dụng khoản điều chỉnh đã được thỏa thuận. Nó không biến giá tham chiếu của quà thành số tiền khách đã trả và cũng không tự tạo một khoản hoàn cho quà.

Bài thực hành này đi từ dữ liệu dòng đơn đã chốt đến số tiền có thể gửi hoàn, rồi đối chiếu lại tiền, hàng và quyền lợi. Các mức giá, ngưỡng và chính sách dưới đây là giả định học tập được khai báo rõ, không phải quy tắc mặc định của mọi cửa hàng. Người phân tích phải chốt chính sách của sản phẩm thực tế trước khi chuyển thành yêu cầu.

Kết quả cần giải thích được bằng một câu có căn cứ: “Hoàn cho món nào, bao nhiêu đơn vị, trên phần tiền đã thu nào, điều chỉnh quà theo quyết định nào, và tại sao gửi lại yêu cầu không làm hoàn thêm?”

## 2. Bộ dữ kiện của đơn gốc

### 2.1. Hàng mua, combo và quà

Đơn `DH-CB-010` có các dòng sau. Mọi số tiền tính bằng đồng Việt Nam, đã nằm trên cùng mặt bằng giá của bài; không tách thuế, phí cổng thanh toán hay tỷ giá. Phí giao hàng được mô tả riêng.

| Dòng | Hàng hóa | Số lượng | Giá bán lẻ tham chiếu | Vai trò |
|---|---|---:|---:|---|
| L-A | Bình giữ nhiệt A | 1 | 600.000 | Thành phần combo K |
| L-B | Hộp ăn B | 1 | 400.000 | Thành phần combo K |
| L-C | Túi giữ nhiệt C | 1 | 200.000 | Sản phẩm mua thêm, không thuộc combo |
| L-G | Bộ muỗng G | 1 | 80.000 | Quà tặng, khách trả 0 đồng |

Combo K gồm đúng một A và một B, giá bán chung **900.000 đồng**. Tổng giá tham chiếu của hai thành phần là 1.000.000 đồng, nên giảm bên trong combo là 100.000 đồng. Cửa hàng phân bổ giá combo theo tỷ trọng 600.000:400.000. Dòng cha của combo chỉ là dòng nhóm để hiển thị; khi cộng tiền, sử dụng các dòng thành phần đã phân bổ, không cộng thêm 900.000 đồng của dòng cha một lần nữa.

Cũng có thể thiết kế sổ tiền ở dòng cha rồi truy vết về thành phần. Bài này chọn một cách duy nhất để không đếm hai lần: **các dòng A, B, C là các dòng mang tiền; dòng G có tiền thực trả bằng 0**.

### 2.2. Mã giảm giá cấp đơn

Mã `GIAM110` giảm 110.000 đồng khi nền hàng đủ điều kiện đạt từ 1.000.000 đồng. Các quy tắc của ví dụ:

- Nền xét ngưỡng là tiền hàng sau giảm trong combo, trước mã `GIAM110`, không gồm quà và phí giao.
- A, B và C đều được nhận phân bổ của mã; G không được nhận vì là quà 0 đồng.
- 110.000 đồng được phân bổ theo tỷ trọng tiền hàng sau giảm combo của từng dòng.
- Mã đã hợp lệ khi đơn được xác nhận. Khi chấp thuận một lần trả hàng một phần, **không thu hồi lại phần mã đã phân bổ cho các dòng khách giữ**. Khoản hoàn của dòng trả sử dụng phần mã đã ghi cho chính dòng đó.
- Lịch sử phân bổ ở đơn gốc được giữ nguyên, không tính lại mã bằng giá hoặc chương trình đang chạy vào ngày khách trả hàng.

Quy tắc không thu hồi mã là chính sách riêng của ví dụ, không suy ra rằng mọi mã đều phải xử lý như vậy. Nếu sản phẩm thực tế có thu hồi ưu đãi theo ngưỡng còn giữ, phải đặc tả thành một chính sách khác và tính riêng chênh lệch. Không được vừa dùng đáp án của ví dụ này vừa tự thêm thu hồi mã.

### 2.3. Quyền quà và cách xử lý khi trả hàng

Quà G được nhận khi nền hàng sau giảm combo, trước mã cấp đơn đạt từ **1.000.000 đồng**, không tính quà và phí giao. Quyền này được đánh giá lại trên hàng khách còn giữ sau một lần trả đã được chấp thuận.

Trong bài có ba kết quả xử lý khi khách không còn đủ điều kiện:

| Quyết định | Điều kiện áp dụng | Tác động tiền trong ví dụ |
|---|---|---|
| Nhận lại G | Khách đồng ý trả và cửa hàng đã xác nhận nhận lại đúng quà | Không điều chỉnh tiền quà; G vốn có tiền thực trả 0 |
| Khách giữ G và chấp thuận điều chỉnh | Có chính sách đã công bố cho đơn, khách được thông tin và đồng ý phương án này | Điều chỉnh 60.000 đồng một lần cho quyền quà của đơn |
| Ngoại lệ cho giữ miễn điều chỉnh | Người có thẩm quyền duyệt ngoại lệ và lưu lý do | Điều chỉnh 0 đồng, không đòi quà thêm |

**80.000 đồng** là giá tham chiếu của G. **60.000 đồng** là mức điều chỉnh của đúng chính sách ví dụ. Hai số này không đồng nghĩa, không được tráo cho nhau. Không có quyết định xử lý quà hợp lệ thì chưa có căn cứ tự trừ 60.000 hay 80.000 đồng khỏi khoản hoàn.

Bài không mặc định mọi lý do trả đều có cùng chính sách quà. Với hàng lỗi, giao thiếu hoặc tình huống cần ngoại lệ, sản phẩm có thể quy định cho giữ quà không điều chỉnh. Khi ấy người xử lý phải chọn đúng nhánh chính sách đã được phê duyệt; không coi mức điều chỉnh trong bài là một quyền khấu trừ phổ quát.

### 2.4. Thanh toán, giao và phạm vi lần trả

- Toàn bộ đơn đã được giao và đã thu thành công một lần, không còn công nợ COD.
- Phí giao ban đầu là 30.000 đồng. Trong tình huống gốc, phí này không được hoàn khi khách chỉ trả một món.
- Chưa có lần hoàn tiền, yêu cầu hoàn đang chờ hay điều chỉnh khác trước tình huống gốc.
- Khách yêu cầu trả đúng **một B** thuộc dòng L-B. Đây là một lần trả được cửa hàng chấp thuận theo chính sách ví dụ; không hủy lại toàn bộ combo và không đổi các dòng còn giữ sang giá bán lẻ mới.
- Việc nhận B về chưa đồng nghĩa B có thể bán lại. Kiểm định chất lượng và quyết định nhập tồn bán được là một nhánh riêng.

Không cộng các kết quả của những nhánh “trả quà”, “giữ quà” và “ngoại lệ” với nhau. Mỗi nhánh là một phương án thay thế cho cùng một lần trả B.

## 3. Dựng lại sổ tiền đã chốt trước khi tính hoàn

### 3.1. Phân bổ giá combo xuống thành phần

Tỷ trọng A là 60%, tỷ trọng B là 40%. Vì vậy:

```text
Giá combo phân bổ cho A = 900.000 × 600.000 / 1.000.000 = 540.000
Giá combo phân bổ cho B = 900.000 × 400.000 / 1.000.000 = 360.000

Giảm combo của A = 600.000 − 540.000 = 60.000
Giảm combo của B = 400.000 − 360.000 = 40.000
```

Kiểm tra thứ nhất: 540.000 + 360.000 = 900.000. Kiểm tra thứ hai: 60.000 + 40.000 = 100.000. Nếu tổng các thành phần không khớp giá combo thì chưa được tính tiếp, vì mọi khoản hoàn dựa trên một sổ tiền sai đều không đáng tin dù công thức phía sau đúng.

Cần phân biệt “giảm combo phân bổ cho B” là 40.000 đồng với “giá B sau giảm combo” là 360.000 đồng. Hai số không phải cùng một trường dữ liệu. Nếu hệ thống chỉ lưu một trường tên mơ hồ như `allocatedAmount`, người kiểm thử khó biết nó đại diện cho tiền được giảm hay tiền còn phải trả.

### 3.2. Phân bổ mã cấp đơn

Nền xét mã và quà ban đầu bằng:

```text
540.000 + 360.000 + 200.000 = 1.100.000
```

Đơn đạt ngưỡng 1.000.000 đồng. Mã 110.000 đồng bằng 10% nền nhận giảm trong ví dụ này, nên phân bổ được số nguyên:

| Dòng | Tiền sau giảm combo | Giảm do mã cấp đơn | Tiền hàng thực trả |
|---|---:|---:|---:|
| L-A | 540.000 | 54.000 | 486.000 |
| L-B | 360.000 | 36.000 | 324.000 |
| L-C | 200.000 | 20.000 | 180.000 |
| L-G | 0 | 0 | 0 |
| **Tổng** | **1.100.000** | **110.000** | **990.000** |

Không đưa giá tham chiếu 80.000 đồng của G vào mẫu số. Nếu phân bổ một phần mã cho quà 0 đồng, người mua có thể bị mất một phần giảm giá ở hàng trả tiền hoặc phát sinh giá âm trên quà. Cả hai đều trái với dữ kiện đã công bố.

### 3.3. Tổng tiền đã thu

```text
Tiền hàng thực trả = 486.000 + 324.000 + 180.000 = 990.000
Phí giao ban đầu   = 30.000
Tổng đã thu       = 1.020.000
```

Dòng tiền 1.020.000 đồng cần được gắn với giao dịch thu thành công. Một thông báo thanh toán lặp không làm số tiền đã thu tăng lên 2.040.000 đồng. Nếu hệ thống thực sự ghi nhận hai giao dịch thu khác nhau, đó là tình huống đối soát thanh toán riêng, không được che bằng cách sửa giá các dòng trong bài.

## 4. Tách bốn quyết định trước khi bấm “Hoàn tiền”

Một hồ sơ trả hàng cần đi qua bốn câu hỏi có thể có trạng thái khác nhau:

| Quyết định | Câu hỏi phải trả lời | Không được suy ra tự động |
|---|---|---|
| Quyền trả | B nào, bao nhiêu, lý do nào đã được chấp thuận? | Có yêu cầu của khách không đồng nghĩa đã duyệt trả |
| Giá trị của hàng trả | Đơn vị B này đã được khách trả bao nhiêu? | Giá hiện tại hoặc giá tham chiếu không phải số đã trả |
| Quyền quà sau trả | Giữ G, trả G, thay thế hay miễn điều chỉnh? | G có giá 0 không có nghĩa không cần quyết định |
| Thực hiện hoàn | Khoản nào được duyệt, đã gửi, đang chờ hay đã thành công? | Nhận được yêu cầu gửi hoàn không đồng nghĩa tiền đã về khách |

Thêm một trục kiểm soát hàng vật lý: B đã nhận lại chưa, được nhập kho cách ly hay kho bán được? Quyết định hàng này không được gộp vào trạng thái hoàn tiền. Ví dụ cửa hàng có thể duyệt hoàn sau bằng chứng giao trả theo chính sách, còn hàng về kho sau đó. Ngược lại, nhận được hộp hàng không bảo đảm hộp chứa đúng B đủ điều kiện hoàn.

Trong tình huống gốc, quyền trả B đã được duyệt; giả sử điều kiện giải ngân của cửa hàng yêu cầu đã kiểm nhận B và hoàn tất phương án quà. Bài sẽ ghi rõ lúc nào điều kiện này được thỏa mãn. Nếu dùng một chính sách giải ngân khác, phải thay điểm chặn này một cách minh bạch.

## 5. Ví dụ hoàn chỉnh: trả B trong combo và nhận lại quà G

### 5.1. Xác định tiền của đơn vị B được trả

L-B có một B, tiền hàng thực trả của dòng là 324.000 đồng. Chưa có lần trả hay hoàn nào cho B, nên giá trị hàng trả của lần này là **324.000 đồng**.

Không dùng các số sau làm tiền hoàn:

- 400.000 đồng: giá tham chiếu của B, chưa trừ giảm combo và mã.
- 360.000 đồng: giá B sau giảm combo nhưng chưa trừ 36.000 đồng của mã.
- 450.000 đồng: lấy 900.000 đồng chia đôi bất chấp tỷ trọng A:B là 60:40.
- 495.000 đồng: lấy 990.000 đồng chia đôi, vừa nhầm số dòng vừa trộn cả C vào combo.

### 5.2. Đánh giá lại quyền quà theo đúng nền

Sau khi bỏ B, các dòng mua còn giữ là A và C. Nền xét quyền quà của chúng, theo quy tắc “sau giảm combo, trước mã”, bằng:

```text
A còn giữ = 540.000
C còn giữ = 200.000
Nền còn giữ = 740.000 < 1.000.000
```

Khách không còn đủ điều kiện giữ quà theo quyền ban đầu. Không lấy 666.000 đồng là tiền thực trả của A+C để xét trong chính sách này, vì đó là nền sau mã. Hai nền cùng cho kết luận “không đạt” trong tình huống này nhưng sẽ có thể cho kết quả khác ở sát ngưỡng; nghiệp vụ không được dựa vào sự trùng hợp của một bộ số.

### 5.3. Khép quyết định quà rồi chốt tiền hoàn

Khách chọn trả lại G. Cửa hàng kiểm nhận B và G đúng yêu cầu, xác nhận phương án quà đã hoàn tất. G có tiền thực trả bằng 0 nên nhận lại G không làm tăng khoản hoàn thêm 80.000 đồng. Phí giao 30.000 đồng không hoàn theo dữ kiện bài.

```text
Giá trị B được hoàn          = 324.000
Phí giao được hoàn           =       0
Điều chỉnh vì giữ quà        =       0
Khoản hoàn cho hồ sơ R-B-01  = 324.000
```

Sau khi hoàn thành công:

| Khoản | Số tiền |
|---|---:|
| Đã thu của đơn | 1.020.000 |
| Hoàn thành công cho B | 324.000 |
| Còn giữ sau hoàn | 696.000 |
| Tiền hàng A+C khách giữ | 666.000 |
| Phí giao không hoàn | 30.000 |

Đối chiếu: 696.000 = 486.000 + 180.000 + 30.000. Đơn gốc vẫn lưu 1.020.000 đồng đã thu; sổ hoàn ghi thêm 324.000 đồng đã hoàn. Không sửa giao dịch thu cũ thành 696.000 đồng để làm mất lịch sử.

### 5.4. Đối chiếu hàng và quyền lợi

- A: một đơn vị vẫn ở khách, không có yêu cầu nhận trả.
- B: một đơn vị được chấp thuận và đã nhận lại; trạng thái có thể bán lại còn phụ thuộc kiểm định.
- C: một đơn vị vẫn ở khách.
- G: quyền ban đầu đã được điều chỉnh vì nền hàng còn giữ giảm; một quà đã nhận lại, không còn nghĩa vụ thu hồi cho cùng quyền quà.
- Tiền: hồ sơ R-B-01 đã hoàn đúng 324.000 đồng một lần; không còn tiền đang chờ cho cùng hồ sơ.

Nhận lại một G không được tự sinh quyền tặng một G mới. Nhận lại một B cũng không được tự khôi phục một combo K hoàn chỉnh vào kho nếu A vẫn ở khách và mô hình tồn quản lý từng thành phần.

### 5.5. Sản phẩm mẫu: sổ quyết định từ đơn đã giao đến khoản hoàn duy nhất

Bảng dưới là đầu ra nghiệp vụ hoàn chỉnh cho đúng nhánh trả lại G ở mục 5.3, không phải một lần hoàn bổ sung. Trước T0, đơn đã thu thành công 1.020.000 đồng, A/B/C/G đã giao; phân bổ L-B là 324.000 đồng. Chọn mã ý định hoàn HT-B-01 gắn với R-B-01 và giao dịch thu TT-010. Cửa hàng không dùng một trạng thái chung cho cả nhận hàng và tiền.

| Mốc | Sự kiện và điều kiện | Hàng và quyền quà | Nghĩa vụ hoàn của R-B-01 | Số hoàn thành công của đơn |
|---|---|---|---|---:|
| T0 | Khách đề nghị trả L-B, chưa duyệt | B vẫn ở khách; chưa khẳng định quà đã nhận lại | Chưa được gửi tiền | 0 |
| T1 | Duyệt đúng một B, kiểm tra chưa có hồ sơ khác chiếm quyền | Gắn đơn vị B với R-B-01; nền quà sau trả là 740.000 | Giá trị hàng trả 324.000; chờ phương án G và kiểm nhận | 0 |
| T2 | Khách chọn trả G; kiểm nhận đúng B và G | B vào khu chờ quyết định chất lượng; G đã nhận lại, quyền quà đã khép theo nhánh này | Được duyệt gửi 324.000, phí hoàn 0, điều chỉnh 0 | 0 |
| T3 | Kiểm tra giao dịch thu còn đủ và giữ chỗ hạn mức, gửi HT-B-01 | Không thêm lượng B nhận lại hoặc suất quà | Đang xử lý 324.000, tiếp tục chiếm hạn mức; chưa phải đã hoàn | 0 |
| T4 | Nhân viên bấm lại khi phản hồi chưa rõ | Trả tình trạng R-B-01 hiện có, không nhận thêm một B | Vẫn chỉ HT-B-01 và 324.000 đang xử lý | 0 |
| T5 | Đối soát xác nhận HT-B-01 thành công | Không tự nhập thêm một combo hoàn chỉnh | Chuyển cùng 324.000 từ đang xử lý sang thành công, không cộng cả hai | 324.000 |
| T6 | Thông báo thành công cũ lặp và một yêu cầu mới cố trả cùng B | B đã được xử lý; không còn quyền nhận trả lần nữa | Giữ kết quả cũ; chặn nghĩa vụ mới cho cùng đơn vị | 324.000 |

Kết quả cuối của sổ: giao dịch thu TT-010 vẫn là 1.020.000 đồng; tổng hoàn thành công là 324.000 đồng; đang xử lý của hồ sơ là 0; tiền ròng còn giữ 696.000 đồng. Trên hàng hóa, khách còn A và C; cửa hàng đã nhận đúng một B và một G. Chất lượng B chưa đạt bán lại không làm đổi phép đối chiếu tiền, nhưng phải ngăn tăng tồn bán được sai.

Ở T3, hoàn đã được duyệt chưa có nghĩa tiền về khách. Hạn mức của chính B không còn trống để hồ sơ khác dùng; hạn mức giao dịch thu cũng phải tính phần 324.000 đang xử lý. Khi T5 đến, đó là chuyển trạng thái của cùng một khoản, không phải thêm khoản hoàn thứ hai.

### 5.6. Vì sao chọn thiết kế này?

1. **Chốt tới đơn vị được trả, không chỉ tổng đơn:** Đơn còn tiền của A/C không phải quyền hoàn B thêm lần nữa. Liên kết L-B, đơn vị B và R-B-01 giúp kiểm tra đúng phạm vi trong cả trường hợp nhiều B hoặc nhiều lần trả.
2. **Tách lịch sử giá khỏi quyết định sau bán:** 324.000 đồng là tiền hàng B đã trả; 60.000 đồng của nhánh giữ quà là điều chỉnh có thỏa thuận. Giữ hai vế riêng cho phép giải thích 264.000 đồng mà không sửa giá B hoặc ghi G đã bán với giá 60.000.
3. **Giữ chỗ nghĩa vụ đang xử lý:** Chỉ tính khoản đã thành công sẽ để lộ một khoảng trống lúc chờ phản hồi. Gắn cùng ý định hoàn với khoản chờ giúp chặn thực hiện trùng; bằng chứng thất bại chắc chắn mới cho phép mở bước xử lý lại theo quy trình.
4. **Tách kết quả vật lý khỏi kết quả tiền:** Đã kiểm nhận B/G là điều kiện của nhánh ví dụ, không phải bằng chứng hoàn thành công hay B có thể bán lại. Sổ ba chiều giúp vận hành không “đóng xong” một nghĩa vụ còn treo.

### 5.7. Given–When–Then và nhánh biên của sản phẩm mẫu

| Ca | Given — Dữ kiện trước sự kiện | When — Sự kiện | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| GWT-1 | TT-010 đã thu 1.020.000, phân bổ gốc như mục 3 | Duyệt trả một B theo chính sách gốc | Giá trị hàng trả là 324.000, nền quà còn giữ 740.000; chưa tự ghi hoàn thành công |
| GWT-2 | Chọn trả G nhưng chưa kiểm nhận G, theo điều kiện giải ngân của ví dụ | Nhân viên đề nghị gửi hoàn | Chờ điều kiện quà, không tự ghi G đã về hoặc đổi nhánh giữ quà để trừ tiền |
| GWT-3 | B và G đã kiểm nhận, hạn mức còn đủ, chưa có hoàn khác | Chốt và gửi HT-B-01 | Một nghĩa vụ 324.000, phí hoàn 0, điều chỉnh 0; khoản chuyển sang đang xử lý |
| GWT-4 | HT-B-01 chưa rõ kết quả và đang chiếm 324.000 hạn mức | Gửi lại R-B-01 hoặc tạo hồ sơ khác cho cùng B | Giữ cùng nghĩa vụ/trạng thái; không giữ thêm tiền hoặc chấp thuận lại đơn vị B |
| GWT-5 | HT-B-01 đang xử lý | Hai thông báo xác nhận cùng khoản thành công đến | Chỉ 324.000 thành công; phần đang xử lý của HT-B-01 về 0, tiền ròng còn 696.000 |
| GWT-6 | Nhánh thay thế từ trước T2: khách giữ G, đã chấp thuận điều chỉnh 60.000 và B đủ điều kiện | Gửi hoàn theo phương án giữ quà | Giá trị B vẫn 324.000, điều chỉnh 60.000, gửi 264.000 một lần; không ghi G đã nhận lại |
| GWT-7 | Ca độc lập: món khác có giá trị hàng trả 40.000, đề xuất điều chỉnh 60.000 chưa có phương án vượt trần | Chốt hồ sơ hoàn | Không tạo khoản âm hoặc đóng bằng 0; chuyển quyết định chính sách, chưa giả định đã thu chênh 20.000 |
| GWT-8 | Ca độc lập trước giao: tiền thực thu cho đơn có giữ tồn đã hết hạn, hàng đã được cam kết cho khách khác | Thông báo thanh toán muộn đến | Không tạo hàng/quà hoặc hồ sơ nhận trả giả; mở xử lý khoản thu riêng theo khả năng thực hiện và chính sách, không cộng 324.000 của R-B-01 |

GWT-6 đến GWT-8 là nhánh thay thế/độc lập, không nối vào sổ T0–T6. Với GWT-7, quyết định trả quà, miễn, giới hạn bù trừ hay thu thêm phải được làm rõ trước khi xác định số tiền; bảng không cấp quyền tự chọn một trong các phương án đó.

## 6. Hai nhánh thay thế: giữ quà có điều chỉnh hoặc ngoại lệ miễn điều chỉnh

### 6.1. Khách giữ G và đồng ý điều chỉnh 60.000 đồng

Đây là **nhánh thay thế** cho mục 5, không phải lần hoàn thứ hai sau khi đã trả quà. Nền còn giữ vẫn là 740.000 đồng, nên quyền quà ban đầu không còn. Khách được thông báo phương án, chọn giữ G và đồng ý điều chỉnh 60.000 đồng đúng phiên bản chính sách của đơn.

```text
Giá trị B được hoàn          = 324.000
Điều chỉnh giữ G             =  60.000
Khoản thực gửi hoàn          = 264.000
```

Sau khi khoản hoàn thành công:

```text
1.020.000 − 264.000 = 756.000
756.000 = 486.000 + 180.000 + 30.000 + 60.000
```

Tách hai con số trên giao diện và hồ sơ:

| Nội dung giải thích cho khách | Số tiền |
|---|---:|
| Hoàn tiền hàng B theo số đã trả | 324.000 |
| Điều chỉnh giữ quà G theo phương án đã chọn | −60.000 |
| **Số tiền sẽ chuyển lại** | **264.000** |

Không đổi tiền thực trả gốc của L-G từ 0 thành 60.000 đồng rồi tính lại toàn bộ đơn. Điều chỉnh là sự kiện mới có nguồn gốc, không phải lịch sử mua ban đầu được viết lại. Trạng thái quyền quà cần cho biết khoản điều chỉnh đã được áp dụng, tránh trừ tiếp ở một hồ sơ trả khác.

Nếu khách không đồng ý giữ quà với điều chỉnh thì không đánh dấu là đã thỏa thuận. Hồ sơ cần ở trạng thái chờ chọn phương án hoặc chuyển người có quyền xem xét; không được tự gửi một khoản hoàn thấp hơn mà chỉ ghi lý do nội bộ.

### 6.2. Được duyệt ngoại lệ giữ quà miễn điều chỉnh

Đây là một nhánh độc lập khác. Người có thẩm quyền cho khách giữ G và miễn điều chỉnh, ví dụ để giải quyết một tình huống thuộc chính sách ngoại lệ. Hồ sơ lưu người duyệt, lý do và phạm vi miễn.

Khi đó tiền thực gửi hoàn vẫn là **324.000 đồng**. Khách giữ A, C và G, cửa hàng nhận B; số còn giữ trên sổ tiền là 696.000 đồng. Kết quả này không mâu thuẫn với mục 5, vì phần quà được xử lý bằng một quyết định khác chứ không bằng cùng một nghĩa vụ thu hồi chưa khép.

Không gắn trạng thái “đã trả G” cho nhánh này. Cần phân biệt ít nhất “đã nhận lại”, “giữ có điều chỉnh” và “miễn thu hồi/miễn điều chỉnh” để đối soát vật lý và giải thích khiếu nại sau này.

### 6.3. Nếu giá trị hàng trả nhỏ hơn mức điều chỉnh quà

Giả sử một tình huống khác có giá trị hàng trả chỉ 40.000 đồng nhưng mức điều chỉnh dự kiến là 60.000 đồng. Không trả về số hoàn âm −20.000 đồng và coi như đã thu 20.000 đồng của khách. Cần một quy tắc riêng: yêu cầu trả quà, cho ngoại lệ, giới hạn bù trừ hoặc xử lý phần phải thu qua quy trình được phê duyệt.

Đặt số âm thành 0 chỉ che được lỗi hiển thị, chưa giải quyết nghĩa vụ còn lại. Nếu được phép giới hạn bù trừ ở 40.000 đồng và miễn 20.000 đồng còn lại thì cả hai quyết định phải được ghi rõ. Tình huống gốc không gặp giới hạn này vì 324.000 lớn hơn 60.000.

## 7. Công thức nghiệp vụ và dữ liệu tối thiểu để tái tính

### 7.1. Tính trên đơn vị còn quyền hoàn

Với một đơn vị hàng đã bán, đặt tên các đại lượng theo ý nghĩa:

```text
Tiền thực trả của đơn vị
  = Giá được phân bổ sau giảm combo
  − Phần mã cấp đơn được phân bổ

Giá trị hàng trả của hồ sơ
  = Tổng tiền thực trả của các đơn vị được duyệt trả lần này

Khoản đề nghị gửi hoàn
  = Giá trị hàng trả
  + Phí được duyệt hoàn trong hồ sơ
  − Điều chỉnh được phép bù trừ của chính hồ sơ
```

Công thức cuối chỉ áp dụng sau khi các điều chỉnh đã hợp lệ và chính sách quy định rõ bù trừ. Trong ví dụ gốc không có tái định giá hàng giữ và không thu hồi mã, vì vậy không tự thêm hai thành phần này.

Trước khi gửi hoàn còn phải kiểm tra:

- Đơn vị hàng đã được duyệt trả, chưa bị nhận trả hoặc hoàn lặp ở hồ sơ khác.
- Số tiền còn quyền hoàn của các đơn vị đó không bị dùng đồng thời bởi một khoản hoàn đang chờ.
- Khoản gửi hoàn không vượt khả năng hoàn còn lại của giao dịch thu tương ứng.
- Điều kiện kiểm nhận và xử lý quà đã thỏa mãn theo chính sách được chọn.
- Các khoản đang xử lý được giữ chỗ trong hạn mức hoàn cho đến khi có kết quả chắc chắn, không xem là đã thất bại chỉ vì chờ lâu.

Hạn mức ở mức đơn chỉ là một lớp chặn. Một đơn còn nhiều tiền chưa hoàn không cho phép hoàn lại L-B lần thứ hai: cần kiểm tra cả hạn mức dòng/đơn vị và hạn mức giao dịch thu.

### 7.2. Một bản ghi quyết định đủ để người khác đối chiếu

| Nhóm dữ liệu | Dữ liệu tối thiểu | Vì sao cần |
|---|---|---|
| Định danh đơn | Đơn gốc, dòng mua, thành phần combo, đơn vị/số lượng trả | Phân biệt trả B với trả cả combo hoặc một B khác |
| Chụp giá gốc | Giá tham chiếu dùng phân bổ, giá combo, phần giảm combo, phần mã, tiền thực trả | Tính bằng lịch sử đơn chứ không bằng danh mục hiện tại |
| Chính sách | Phiên bản quy tắc phân bổ, trả một phần, mã và quà, phí được hoàn | Giải thích vì sao ngưỡng hoặc cách điều chỉnh được áp dụng |
| Quyền quà | Mã quyền, nguồn sinh quyền, nền còn giữ, quà đã giao/đã nhận lại | Không thu hồi hoặc bù trừ cùng quyền hai lần |
| Phương án khách chọn | Trả quà, giữ có điều chỉnh, ngoại lệ; thời điểm và bằng chứng đồng ý/duyệt | Tránh trừ tiền chỉ dựa trên ghi chú mơ hồ |
| Hồ sơ trả | Mã hồ sơ, lượng đề nghị/đã duyệt/đã nhận, kết quả kiểm định | Không trộn yêu cầu đang xem xét với lượng đã trả |
| Hồ sơ hoàn | Mã ý định hoàn, tiền hàng, phí, điều chỉnh, tiền gửi hoàn, trạng thái | Tách số được duyệt với số đã thực hiện |
| Đối soát thu | Giao dịch thu, hoàn thành công trước đó, khoản hoàn đang xử lý | Chặn vượt số đã thu và phát hiện callback lặp |

Một mã hồ sơ trả có thể có lịch sử thay đổi phương án trước khi chốt. Sau khi đã gửi hoàn, đổi từ “giữ quà” sang “trả quà” không được âm thầm sửa khoản 264.000 đang xử lý thành 324.000. Cần xác định khoản đầu đã ở trạng thái nào và nếu được phép thay đổi thì ghi một điều chỉnh bổ sung có kiểm soát. Tổng kết quả cuối cùng phải truy vết được, không sinh hai khoản đầy đủ 264.000 và 324.000 cho cùng B.

### 7.3. Dữ liệu tiền và dữ liệu số lượng không thay thế nhau

Một dòng “B đã trả” chưa đủ để biết đã hoàn 324.000 hay 264.000 đồng, vì quyết định quà có thể khác. Một dòng “đã hoàn 264.000” cũng chưa đủ để biết đã nhận lại B hay cho hoàn sớm theo chính sách. Do đó bảng đối chiếu nên đồng thời thấy số lượng và tiền, nhưng không gộp chúng thành một trạng thái chung.

Đối với G, cần tách “đã mất điều kiện nhận theo mức mua”, “nghĩa vụ xử lý quà đã được quyết định” và “đã thực hiện nhận lại/điều chỉnh/miễn”. Mất điều kiện là kết quả đánh giá, không phải bằng chứng quà đã quay về kho.

## 8. Nhiều đơn vị B và hai lần trả nối tiếp

Đây là **biến thể riêng** của bộ dữ kiện, không cộng thêm vào đơn `DH-CB-010` đã giải. Combo vẫn giá 900.000 đồng và vẫn có tổng tham chiếu 1.000.000 đồng, nhưng thành phần gồm một A giá tham chiếu 600.000 đồng và **hai B, mỗi B tham chiếu 200.000 đồng**. C, mã 110.000, quà, ngưỡng và phí giao giữ nguyên như ví dụ.

### 8.1. Phân bổ tới từng đơn vị B

| Đơn vị | Giá sau giảm combo | Phần mã | Tiền thực trả |
|---|---:|---:|---:|
| A-1 | 540.000 | 54.000 | 486.000 |
| B-1 | 180.000 | 18.000 | 162.000 |
| B-2 | 180.000 | 18.000 | 162.000 |
| C-1 | 200.000 | 20.000 | 180.000 |
| G-1 | 0 | 0 | 0 |
| **Tổng tiền hàng** | **1.100.000** | **110.000** | **990.000** |

Khách trả B-1 lần thứ nhất. Nền còn giữ xét quà là 540.000 + 180.000 + 200.000 = **920.000 đồng**, đã dưới 1.000.000 đồng. Không chờ khách trả hết cả dòng B mới đánh giá quyền quà.

- Nếu nhận lại G trong lần thứ nhất: hoàn **162.000 đồng**.
- Nếu khách giữ G và đồng ý điều chỉnh 60.000 đồng: hoàn **102.000 đồng**.
- Nếu miễn điều chỉnh: hoàn **162.000 đồng** và lưu ngoại lệ.

### 8.2. Trả B-2 ở lần thứ hai

Sau khi lần một hoàn tất, khách tiếp tục được duyệt trả B-2. Giá trị thực trả của B-2 là 162.000 đồng. Giả sử không có phí mới và không có điều chỉnh mới khác:

| Cách xử lý G đã khép ở lần một | Hoàn lần một | Hoàn lần hai | Tổng hoàn cho hai B |
|---|---:|---:|---:|
| Đã nhận lại G | 162.000 | 162.000 | 324.000 |
| Đã điều chỉnh 60.000 vì giữ G | 102.000 | 162.000 | 264.000 |
| Đã miễn điều chỉnh | 162.000 | 162.000 | 324.000 |

Không trừ thêm 60.000 đồng lần hai chỉ vì nền còn giữ vẫn thấp hơn ngưỡng. Đây vẫn là cùng một quyền quà G-1 đã được xử lý. Tổng hai lần hoàn ở nhánh giữ quà chỉ bị điều chỉnh 60.000 đồng **một lần**, không thành 120.000 đồng.

Hai hồ sơ muốn trả đồng thời cùng B-1 phải có kết quả loại trừ nhau: chỉ một hồ sơ được chiếm quyền nhận trả/hoàn cho đơn vị đó. Hai hồ sơ trả hai đơn vị khác nhau có thể cùng tồn tại nếu mô hình cho phép, nhưng việc quyết định ai áp dụng điều chỉnh của G-1 cũng phải được phối hợp để không khấu trừ trùng.

### 8.3. Không chia trung bình lại từ phần tiền “còn trên dòng”

Ở nhánh giữ G, lần một gửi hoàn 102.000 đồng không có nghĩa B-1 chỉ từng có giá thực trả 102.000 đồng. Giá trị hàng B-1 vẫn là 162.000 đồng; chênh 60.000 đồng thuộc quyết định giữ quà. Nếu lấy tổng tiền còn giữ sau lần một rồi chia lại cho B-2, hệ thống có thể dồn khoản điều chỉnh vào giá hàng còn lại và làm sai lần hoàn sau.

Giữ riêng ba vế: giá trị hàng đã trả, tiền điều chỉnh quà, tiền đã gửi hoàn. Đây là cách thấy rõ vì sao 162.000 − 60.000 = 102.000 mà không sửa lịch sử giá B-1 hay B-2.

## 9. Làm tròn đến đồng và giới hạn hoàn theo lịch sử phân bổ

### 9.1. Tại sao không tính lại số lẻ khi trả

Nếu giá combo hoặc mã không chia hết theo tỷ trọng, mỗi dòng có thể nhận phần làm tròn khác nhau. Hoàn từng dòng bằng cách tính lại tỷ lệ rồi làm tròn độc lập có thể làm tổng số tiền hoàn khác tổng số tiền khách đã trả.

Quy tắc ví dụ cho tình huống số lẻ: phân bổ theo tỷ trọng, lấy phần nguyên xuống cho mọi dòng, rồi phát phần dư từng đồng theo phần thập phân lớn nhất. Nếu phần thập phân bằng nhau, dùng thứ tự định danh dòng cố định A, B, C. Kết quả được chốt ở đơn, không đổi theo thứ tự khách chọn trả.

### 9.2. Ví dụ số lẻ độc lập

Combo khác có ba thành phần X-A, X-B, X-C với giá tham chiếu 49.999, 49.999 và 50.002 đồng, tổng 150.000 đồng. Giá combo là 100.000 đồng. Đơn chỉ có combo này, không có phí giao, được áp dụng mã giảm 10.001 đồng đã hợp lệ theo chính sách riêng. Không dùng ngưỡng của `GIAM110` cho ví dụ này.

Phân bổ 100.000 đồng theo tỷ trọng:

```text
X-A: 100.000 × 49.999 / 150.000 = 33.332,666...
X-B: 100.000 × 49.999 / 150.000 = 33.332,666...
X-C: 100.000 × 50.002 / 150.000 = 33.334,666...
```

Sau lấy phần nguyên, tổng bằng 99.998 đồng. Hai đồng còn lại vào X-A và X-B theo thứ tự phá hòa đã công bố. Giá sau giảm combo trở thành 33.333, 33.333 và 33.334 đồng.

Tiếp theo phân bổ mã 10.001 đồng theo ba giá vừa chốt:

| Dòng | Giá phân bổ combo | Phần mã chưa làm tròn | Phần mã chốt | Tiền thực trả chốt |
|---|---:|---:|---:|---:|
| X-A | 33.333 | 3.333,63333 | 3.334 | 29.999 |
| X-B | 33.333 | 3.333,63333 | 3.333 | 30.000 |
| X-C | 33.334 | 3.333,73334 | 3.334 | 30.000 |
| **Tổng** | **100.000** | **10.001** | **10.001** | **89.999** |

Ở bước mã, một đồng dư vào X-C vì phần thập phân lớn nhất; đồng tiếp theo vào X-A vì X-A đứng trước X-B trong quy tắc phá hòa. Do đó X-A và X-B có tiền thực trả chênh nhau một đồng dù có cùng giá tham chiếu. Đây là kết quả xác định được, không phải lỗi, miễn là quy tắc nhất quán và tổng khớp.

Khách trả X-A thì giá trị hàng trả là **29.999 đồng**, không tính lại thành 30.000 đồng. Nếu lần lượt trả cả ba và không có điều chỉnh khác, tổng hoàn là 29.999 + 30.000 + 30.000 = 89.999 đồng. Không để mỗi lần hoàn tự làm tròn tỷ lệ 89.999/3 rồi tạo tổng sai.

### 9.3. Phân bổ nhiều đơn vị không được để “đồng dư mất tích”

Nếu một dòng có số lượng lớn hơn một và tổng tiền dòng không chia hết cho số lượng, cần quy tắc tới mức đơn vị hoặc một cách phân bổ tuần tự đã chốt. Ví dụ dòng có ba đơn vị, tổng thực trả 100.000 đồng có thể ghi đơn vị 1 nhận 33.334 đồng, đơn vị 2 và 3 mỗi đơn vị 33.333 đồng. Hồ sơ trả phải biết đang hoàn đơn vị nào hoặc cách gán lượng trả vào các đơn vị tiền này.

Không gán cả ba đơn vị bằng 33.333 đồng rồi bỏ quên một đồng, cũng không để cả ba lần trả đều nhận 33.334 đồng. Thứ tự gán phần dư phải đủ ổn định để gửi lại hồ sơ cho cùng đơn vị không thay đổi số tiền.

## 10. Luồng xử lý, gửi lại yêu cầu và các trạng thái không được đánh đồng

### 10.1. Luồng nghiệp vụ của tình huống gốc

```mermaid
flowchart TD
    A["Khách yêu cầu trả một B"] --> B{"Đơn vị B còn quyền trả?"}
    B -- "Không" --> C["Trả kết quả hồ sơ cũ hoặc từ chối trùng"]
    B -- "Có" --> D["Đọc phân bổ giá gốc của B"]
    D --> E["Xác định giá trị hàng trả 324.000"]
    E --> F["Tính nền quà còn giữ 740.000"]
    F --> G{"Chốt phương án G"}
    G -- "Trả lại" --> H["Chờ kiểm nhận B và G theo chính sách"]
    G -- "Giữ có đồng ý" --> I["Ghi điều chỉnh 60.000 một lần"]
    G -- "Ngoại lệ đã duyệt" --> J["Ghi miễn điều chỉnh"]
    H --> K["Chốt khoản gửi hoàn 324.000"]
    I --> L["Chốt khoản gửi hoàn 264.000"]
    J --> K
    K --> M["Kiểm tra hạn mức và giữ chỗ khoản hoàn"]
    L --> M
    M --> N["Gửi hoàn theo một ý định hoàn duy nhất"]
    N --> O{"Kết quả xác định?"}
    O -- "Chưa" --> P["Giữ trạng thái đang xử lý và đối soát"]
    O -- "Thành công" --> Q["Ghi hoàn một lần và khép nghĩa vụ"]
    O -- "Thất bại chắc chắn" --> R["Mở xử lý lại có kiểm soát"]
```

Nhánh giữ quà và ngoại lệ vẫn phải thỏa mãn điều kiện kiểm nhận B của tình huống gốc. Việc không đi qua bước nhận G trên sơ đồ không cho phép bỏ qua điều kiện trả của B.

### 10.2. Khách hoặc nhân viên gửi lại yêu cầu

Một yêu cầu có thể được gửi lại vì khách bấm hai lần, mất kết nối hoặc nhân viên không thấy phản hồi. Cần nhận diện cùng một ý định trả/hoàn, không chỉ cùng số tiền. Hai yêu cầu khác nhau cùng 324.000 đồng có thể trả hai món khác nhau; một yêu cầu bị gửi lại có thể mang cùng hồ sơ nhưng trạng thái đã tiến thêm.

Với R-B-01:

- Gửi lại trước duyệt: trả trạng thái hiện tại của R-B-01, không tạo thêm lượng B được trả.
- Gửi lại sau khi đã chốt nhưng trước gửi tiền: không ghi điều chỉnh quà lần hai và không giữ chỗ 324.000 đồng lần hai.
- Gửi lại khi khoản hoàn đang xử lý: trả trạng thái đang xử lý, đối soát cùng ý định, không tạo giao dịch hoàn mới chỉ vì chưa thấy kết quả.
- Gửi lại sau thành công: trả đúng kết quả đã hoàn và mã tham chiếu; không cộng thêm một khoản 324.000 đồng nữa.

Nếu có bằng chứng hoàn thất bại chắc chắn và cần thử lại, thử lại phải được gắn với nghĩa vụ cũ, tổng hoàn thành công cho nghĩa vụ đó vẫn không vượt số đã duyệt. Lỗi giao tiếp không phải bằng chứng khoản trước chưa thực hiện.

### 10.3. Đã kiểm nhận hàng nhưng chưa có kết quả hoàn

Một màn hình cần thể hiện được “đã nhận B, chờ hoàn tiền”, thay vì đặt toàn bộ đơn thành “đã hoàn tất” chỉ vì kiện trả đã về. Ngược lại, giao dịch hoàn đã thành công nhưng dữ liệu đối soát về muộn không được làm ứng dụng cho phép hoàn thêm.

Ví dụ nhân viên gửi hoàn 324.000 đồng rồi gặp lỗi chờ phản hồi. Khoản này phải tiếp tục chiếm hạn mức xử lý. Sau đó kết quả thành công đến hai lần, sổ tiền chỉ ghi một lần 324.000 đồng. Nếu hoàn được thực hiện một phần qua nhiều giao dịch do quy trình được duyệt, tổng các phần phải được quản lý như một nghĩa vụ 324.000 đồng, không phải mỗi giao dịch đều có trần 324.000 riêng.

### 10.4. Tồn cuối và thanh toán muộn liên quan thế nào đến bài hoàn?

Tình huống gốc là đơn đã giao và thu đủ, nên không cần tạo giữ tồn mới để xử lý trả B. Tuy nhiên khi truy vết đơn, phải phân biệt nó với hai nhánh xảy ra trước giao:

1. Hai người cùng mua combo cuối nhưng hệ thống giữ từng thành phần. Chỉ một người được cam kết cùng một đơn vị B; người không được xác nhận B không có quyền hoàn giá hàng B chỉ vì đã nhìn thấy B trong giỏ. Nếu tiền thực sự bị thu cho đơn không thể thực hiện, phải có hồ sơ xử lý khoản đã thu tương ứng, không giả lập thành một lần trả hàng vật lý.
2. Giữ tồn đã hết hạn rồi thông báo thanh toán đến muộn. Không tự phục hồi cả combo hay phát thêm quà nếu hàng đã bán cho người khác. Cần quyết định thực hiện được hay hoàn lại khoản thu theo chính sách; đây là tình huống riêng, không cộng 324.000 đồng của bài trả B vào đó.

Một ca kiểm thử phù hợp phải đối chiếu cả nguồn quyền hàng và nguồn tiền. “Có tiền thu” không chứng minh B đã giao; “đã có dòng B” không chứng minh khách đã trả 324.000 đồng cho dòng đó. Khoản hoàn luôn cần gắn đúng nghĩa vụ được xử lý.

## 11. Ma trận tiêu chí nghiệm thu

Các ca sau áp dụng cho bộ dữ kiện gốc, trừ khi cột tiền đề ghi rõ biến thể. Các nhánh độc lập không cộng tồn, tiền hay quyền quà của nhau.

| Mã | Tiền đề và hành động | Kết quả quan sát được |
|---|---|---|
| AC01 | Chốt đơn gồm K, C, G và mã GIAM110 | A/B/C có tiền thực trả 486.000/324.000/180.000; G bằng 0; tổng thu 1.020.000 |
| AC02 | Hiển thị dòng cha K và hai thành phần | Tổng chỉ cộng một lần 900.000 trước mã; không cộng cha và con |
| AC03 | Đề nghị trả một B, chưa duyệt | Chưa tạo hoàn thành công, chưa tăng lượng đã nhận trả |
| AC04 | Duyệt trả B theo chính sách gốc | Giá trị hàng trả là 324.000, không phải 400.000 hay 360.000 |
| AC05 | Tính lại quyền quà sau trả B | Nền là 740.000 trước mã, không đạt 1.000.000; quyết định quà chưa tự hoàn tất |
| AC06 | Khách chọn trả G, chưa kiểm nhận G | Hồ sơ chờ điều kiện quà theo chính sách; chưa giả định G đã về kho |
| AC07 | Đã kiểm nhận B và G đúng hồ sơ | Số gửi hoàn 324.000; không cộng giá tham chiếu 80.000 của G |
| AC08 | Khách giữ G, đồng ý điều chỉnh 60.000 và đã đủ điều kiện trả B | Số gửi hoàn 264.000; hiển thị rõ 324.000 tiền hàng trừ 60.000 điều chỉnh |
| AC09 | Khách chưa chọn/không đồng ý phương án giữ quà | Không tự trừ tiền; hồ sơ chờ quyết định hoặc xử lý ngoại lệ |
| AC10 | Ngoại lệ miễn điều chỉnh đã được duyệt | Hoàn 324.000; lưu lý do, người duyệt và trạng thái giữ quà hợp lệ |
| AC11 | Danh mục tăng giá B sau ngày mua | Tiền của B trong hồ sơ gốc vẫn 324.000, không dùng giá mới |
| AC12 | Chương trình mã kết thúc trước ngày trả | Dùng lịch sử đơn và chính sách trả, không xóa phần mã 36.000 của B |
| AC13 | Trả B khiến nền hàng còn giữ xuống ngưỡng mã | Không tự thu hồi mã của A/C vì chính sách ví dụ đã chốt không thu hồi |
| AC14 | Gửi lại cùng hồ sơ R-B-01 trước/sau duyệt | Chỉ một lượng B được nhận trả và một nghĩa vụ hoàn cho hồ sơ |
| AC15 | Gửi lại khi hoàn 324.000 đang chờ phản hồi | Khoản đang xử lý vẫn chiếm hạn mức; không gửi thêm một khoản hoàn đầy đủ |
| AC16 | Kết quả hoàn thành công đến hai lần | Chỉ ghi một khoản 324.000; trạng thái cuối nhất quán |
| AC17 | Hồ sơ thứ hai muốn trả lại cùng B đã được chiếm quyền | Không hoàn lặp dù đơn còn tiền của A/C chưa hoàn |
| AC18 | Hoàn B thành công theo nhánh trả G | Thu 1.020.000 − hoàn 324.000 = còn giữ 696.000; khớp A+C+phí |
| AC19 | Nhận lại B nhưng B không đạt kiểm định bán lại | Quyết định tiền theo hồ sơ; tồn bán được không tự tăng một B hay một combo hoàn chỉnh |
| AC20 | Biến thể hai B, trả B-1 | Giá trị hàng trả 162.000; nền xét quà còn giữ 920.000 |
| AC21 | Biến thể hai B, lần đầu giữ G có điều chỉnh | Hoàn lần đầu 102.000, ghi quyền G đã điều chỉnh 60.000 |
| AC22 | Sau AC21, trả B-2 ở hồ sơ khác hợp lệ | Hoàn thêm 162.000, không trừ 60.000 lần nữa; tổng hoàn 264.000 |
| AC23 | Ví dụ số lẻ, trả X-A | Hoàn tiền hàng 29.999 theo phân bổ chốt, không làm tròn lại 30.000 |
| AC24 | Có đề nghị điều chỉnh vượt giá trị hàng trả | Không tạo hoàn âm hoặc coi phần âm là đã thu; yêu cầu quyết định theo chính sách riêng |

Với từng ca tiền, người kiểm thử cần nhìn cả bảng dòng, hồ sơ trả, quyết định quà và giao dịch hoàn. Chỉ nhìn tổng cuối ở giao diện có thể bỏ sót lỗi đếm hai lần rồi bù bằng một điều chỉnh khác.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa trong yêu cầu |
|---|---|---|
| Hoàn giá bán lẻ B là 400.000 | Hoàn cả khoản khách chưa trả | Lấy tiền thực trả 324.000 từ phân bổ gốc |
| Chỉ trừ giảm combo, bỏ qua mã cấp đơn | Hoàn thừa 36.000 ở B | Lưu và đọc đủ hai lớp giảm |
| Chia đôi combo vì có hai món | B và A bị gán cùng giá dù tỷ trọng khác | Chốt cơ sở phân bổ và kết quả từng dòng |
| Phân bổ mã vào quà theo giá tham chiếu | Sai tiền hàng, có thể sinh tiền âm ở G | Quà 0 không nằm trong nền nhận mã của ví dụ |
| Trả G rồi cộng 80.000 vào hoàn | Hoàn tiền khách chưa từng trả cho quà | Giao nhận G là xử lý quyền lợi, tiền hoàn G bằng 0 |
| Khách giữ G thì tự trừ giá tham chiếu 80.000 | Khấu trừ sai quy tắc và thiếu lựa chọn | Dùng quyết định hợp lệ; mức ví dụ là 60.000, không tự suy từ giá |
| Mất quyền quà đồng nghĩa đã thu hồi G | Sổ kho và thực tế khác nhau | Tách đánh giá quyền, quyết định và thực hiện |
| Dùng giá hoặc mã hiện tại để tính lại | Cùng một đơn cho tiền hoàn khác theo ngày | Khóa lịch sử giá/phân bổ và phiên bản chính sách |
| Hạ dưới ngưỡng thì tự thu hồi mọi ưu đãi | Trừ thêm ngoài chính sách ví dụ | Đặc tả độc lập quy tắc mã và quy tắc quà |
| Mỗi lần trả B đều trừ quà 60.000 | Một quyền quà bị điều chỉnh nhiều lần | Gắn điều chỉnh với mã quyền và lượng đã xử lý |
| Chỉ chặn tổng hoàn ở mức đơn | Vẫn có thể hoàn B hai lần bằng tiền của A/C | Kiểm soát cả đơn vị hàng, hồ sơ và giao dịch thu |
| Hết thời gian chờ thì coi hoàn thất bại | Tạo hoàn trùng khi kết quả đến muộn | Giữ khoản đang xử lý và đối soát cùng ý định |
| Nhận B về thì cộng lại một combo K vào kho | Hứa bán thêm A dù A vẫn ở khách | Nhập đúng thành phần và trạng thái chất lượng |
| Đặt hoàn âm thành 0 rồi đóng hồ sơ | Giấu nghĩa vụ chưa giải quyết | Chốt cách xử lý phần điều chỉnh vượt khoản hoàn |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, tăng dần từ đối chiếu số tiền đến thiết kế kiểm soát tổng hợp. Làm bài bằng cách viết bảng dòng, bảng quyền quà và bảng tiền hoàn, không chỉ ghi một số cuối. Mọi phương án chính sách phải được nêu trước khi tính; không tự cộng thêm phí hay khấu trừ không có trong đề.

### Bài 1. Đối chiếu ba phương án cho cùng một B

Dùng nguyên bộ dữ kiện `DH-CB-010`. Một B đã được duyệt trả và đã kiểm nhận. Không có khoản hoàn trước, không có khoản đang xử lý, phí giao không hoàn. Xét riêng ba nhánh:

1. Khách trả G, cửa hàng đã kiểm nhận G.
2. Khách giữ G, có đủ bằng chứng đồng ý điều chỉnh 60.000 đồng.
3. Khách được duyệt giữ G miễn điều chỉnh.

Yêu cầu:

- Dựng lại phân bổ giá combo, mã và tiền thực trả cho A/B/C/G.
- Tính nền còn giữ xét quà, nêu vì sao không dùng tiền sau mã cho quy tắc này.
- Với mỗi nhánh, tách giá trị B, điều chỉnh quà, tiền gửi hoàn và tiền còn giữ của đơn.
- Viết một tiêu chí để gửi lại yêu cầu hoặc nhận kết quả thành công hai lần không làm tăng tổng hoàn.

<details>
<summary>Tự đối chiếu bài 1</summary>

Giá sau giảm combo của A/B/C là 540.000/360.000/200.000. Mã phân bổ 54.000/36.000/20.000; tiền thực trả tương ứng 486.000/324.000/180.000. G có tiền thực trả 0; tổng hàng 990.000, tổng thu có phí 1.020.000.

Nền xét quà sau trả B bằng 540.000 + 200.000 = 740.000, thấp hơn 1.000.000. Chính sách chọn nền trước mã, nên số 666.000 sau mã không phải nền cần dùng dù cũng thấp hơn ngưỡng.

| Nhánh độc lập | Giá trị B | Điều chỉnh | Tiền gửi hoàn | Tiền còn giữ sau thành công |
|---|---:|---:|---:|---:|
| Trả G đã kiểm nhận | 324.000 | 0 | 324.000 | 696.000 |
| Giữ G có đồng ý | 324.000 | 60.000 | 264.000 | 756.000 |
| Giữ G được miễn | 324.000 | 0 | 324.000 | 696.000 |

Tiêu chí mẫu: với cùng R-B-01 và cùng ý định hoàn đã thành công, khi nhận lại yêu cầu hoặc nhận kết quả thành công lặp, hệ thống trả kết quả hiện có, không tăng số lượng B đã trả và không tạo giao dịch hoàn hay điều chỉnh G mới. Không cộng tiền của ba nhánh thành một tổng hoàn.

</details>

### Bài 2. Hai B, một quyền quà và hai lần trả

Dùng biến thể ở mục 8: một A và hai B trong combo 900.000, mỗi B có tiền thực trả 162.000. Khách trả B-1, chọn giữ G và chấp thuận điều chỉnh 60.000 đồng. Lần một đã hoàn thành công. Sau đó khách trả B-2, được duyệt và đáp ứng đầy đủ điều kiện kiểm nhận; không có phí mới.

Yêu cầu:

1. Tính nền xét quà sau khi trả B-1 và khoản gửi hoàn lần một.
2. Tính khoản gửi hoàn lần hai và tổng hoàn hai lần.
3. Đối chiếu số tiền còn giữ cuối cùng với hàng A/C, phí giao và điều chỉnh quà.
4. Nếu hồ sơ lần hai được gửi đồng thời hai lần, phải giữ những bất biến nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

Sau trả B-1, nền xét quà là 540.000 + 180.000 + 200.000 = 920.000, không đạt ngưỡng. Giá trị B-1 là 162.000, điều chỉnh giữ G là 60.000, nên gửi hoàn lần một 102.000.

Lần hai, B-2 có giá trị 162.000 và quyền G đã được xử lý ở lần một. Không trừ lại 60.000. Hoàn lần hai 162.000; tổng 102.000 + 162.000 = 264.000.

Số còn giữ là 1.020.000 − 264.000 = 756.000, bằng A 486.000 + C 180.000 + phí 30.000 + điều chỉnh quà 60.000. Tổng giá trị hai B là 324.000 nhưng tổng thực gửi hoàn là 264.000; chênh 60.000 thuộc một quyết định quà, không thuộc thay đổi giá gốc của B.

Hai lần gửi đồng thời cùng hồ sơ B-2 chỉ được chiếm quyền trả/hoàn một đơn vị B-2 và một nghĩa vụ 162.000. Quyền quà G vẫn chỉ có một điều chỉnh 60.000 cho cả chuỗi. Khoản hoàn đang xử lý phải được tính vào lượng tiền đã giữ chỗ; không chỉ dựa vào tổng hoàn đã thành công.

</details>

### Bài 3. Một đồng làm tròn và một kết quả hoàn đến muộn

Dùng ví dụ số lẻ ở mục 9. Sổ chốt ghi tiền thực trả X-A là 29.999, X-B là 30.000 và X-C là 30.000 đồng. Đơn này có một quà H giá thực trả 0; chính sách riêng của tình huống yêu cầu nhận lại H khi khách trả X-A. H đã được kiểm nhận cùng X-A, không có điều chỉnh hay phí được hoàn. Đơn đã thu đủ 89.999 đồng, chưa có lần hoàn trước.

Nhân viên gửi hoàn cho X-A. Màn hình hết thời gian chờ nhưng chưa có bằng chứng thất bại. Nhân viên bấm lại; sau đó kết quả thành công của lần gửi đầu đến hai lần.

Yêu cầu:

- Tính tiền được gửi hoàn và giải thích vì sao không làm tròn lên 30.000.
- Nêu trạng thái và hạn mức trong lúc chờ kết quả, cùng hành vi khi nhân viên bấm lại.
- Tính tiền còn giữ sau khi kết quả thành công đã được ghi nhận.
- Nếu sau đó trả cả X-B và X-C theo đúng chính sách, tổng tiền hàng hoàn tối đa của ba món là bao nhiêu?

<details>
<summary>Tự đối chiếu bài 3</summary>

Khoản hoàn X-A là 29.999 đồng từ sổ phân bổ gốc. Không chia lại tổng 89.999 cho ba món rồi làm tròn độc lập. H có tiền thực trả 0, đã nhận lại nên không phát sinh tiền cộng hoặc trừ cho quà.

Trong lúc chờ, ý định hoàn X-A là đang xử lý, giữ chỗ 29.999 đồng trong hạn mức liên quan. Bấm lại cùng ý định trả trạng thái hiện tại hoặc thực hiện đối soát, không tạo thêm một nghĩa vụ 29.999 đồng. Kết quả thành công lặp chỉ được ghi một lần.

Tiền còn giữ sau hoàn thành công X-A là 89.999 − 29.999 = 60.000 đồng, khớp X-B + X-C. Nếu hoàn cả hai món còn lại và không có điều chỉnh khác, tổng hoàn ba món là 29.999 + 30.000 + 30.000 = 89.999 đồng. Nhận lại H không làm tổng này tăng thêm.

</details>

### Bài 4. Thiết kế hồ sơ hoàn cho combo nhiều đơn vị và hai nhân viên xử lý

Đơn TH-04 độc lập có combo P gồm hai U và một V. Giá tham chiếu mỗi U là 250.000 đồng, V là 500.000 đồng; giá combo P là 800.000 đồng, phân bổ theo tỷ trọng tham chiếu. Ngoài P, khách mua W giá 200.000 đồng. Mã hợp lệ giảm 100.000 đồng phân bổ theo tiền hàng sau giảm combo của toàn bộ U/V/W; khi trả không thu hồi mã hoặc tái định giá hàng giữ. Phí giao 25.000 đồng không hoàn. Đơn đã thu đủ và giao đủ; chưa có lần hoàn trước.

Quà Z giá thực trả 0 được nhận từ nền hàng sau giảm combo, trước mã đạt 900.000 đồng. Khi lần trả làm mất ngưỡng, chính sách riêng cho phép khách chọn giữ Z và đồng ý điều chỉnh 45.000 đồng đúng một lần cho mã quyền QZ-04. Khách đã chọn và đồng ý phương án này; hàng trả đủ điều kiện kiểm nhận. Không dùng mức 60.000 của đơn gốc cho bài này.

Trình tự: duyệt trả U-1, gửi hoàn nhưng phản hồi chưa rõ; nhân viên bấm lại. Sau đó cùng kết quả thành công của khoản này được nhận hai lần. Khi lần đầu đã thành công, khách trả U-2 hợp lệ; hai nhân viên cùng muốn tạo hồ sơ cho chính U-2.

Yêu cầu đầu ra:

1. Lập bảng giá sau combo, phần mã và tiền thực trả cho U-1/U-2/V/W/Z, cùng tổng thu.
2. Tính nền quà sau trả U-1, khoản gửi hoàn lần đầu, lần hai và tiền ròng còn giữ sau hai lần thành công.
3. Dựng sổ trạng thái cho lúc khoản đầu đang chờ, lúc kết quả lặp và lúc hai hồ sơ cạnh tranh U-2; chỉ rõ ai còn quyền hoàn và QZ-04 đã được xử lý ra sao.
4. Viết ba Given–When–Then: gửi lại khoản đầu; tranh cùng U-2; không điều chỉnh QZ-04 lần hai. Đối chiếu cuối phải giải thích được bằng hàng giữ, phí và điều chỉnh chứ không chỉ tổng trừ tổng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Tổng tham chiếu P là 1.000.000 đồng, nên mỗi U được phân bổ 200.000 và V 400.000 đồng. W là 200.000; nền mã 1.000.000, mã 100.000 bằng 10% nền đó.

| Đơn vị | Giá sau combo | Phần mã | Tiền thực trả |
|---|---:|---:|---:|
| U-1 | 200.000 | 20.000 | 180.000 |
| U-2 | 200.000 | 20.000 | 180.000 |
| V | 400.000 | 40.000 | 360.000 |
| W | 200.000 | 20.000 | 180.000 |
| Z | 0 | 0 | 0 |
| **Tổng hàng** | **1.000.000** | **100.000** | **900.000** |

Tổng đã thu gồm phí là 925.000 đồng; không cộng thêm dòng cha P vào các thành phần.

2. Sau trả U-1, nền quà còn giữ là 200.000 + 400.000 + 200.000 = 800.000, dưới 900.000. Giá trị U-1 là 180.000; điều chỉnh QZ-04 là 45.000 nên hoàn lần đầu 135.000. Khi trả U-2, tiền hàng 180.000 vẫn theo bản chốt; QZ-04 đã khép bằng điều chỉnh lần một nên hoàn thêm 180.000. Tổng hoàn 315.000, tiền ròng còn giữ 925.000 − 315.000 = 610.000, đúng bằng V 360.000 + W 180.000 + phí 25.000 + điều chỉnh giữ Z 45.000.

3. Sổ cần tách khoản thực gửi hoàn khỏi giá trị hàng trả:

| Mốc | Quyền đơn vị và quà | Tiền hoàn đang xử lý / thành công |
|---|---|---|
| Khoản đầu đã gửi, chưa rõ kết quả | U-1 đã gắn với hồ sơ; quyết định QZ-04 gắn cùng nghĩa vụ, không cho hồ sơ khác trừ lặp | Đang xử lý 135.000, thành công 0; bấm lại không tạo khoản mới |
| Kết quả đầu thành công lặp | Chỉ ghi một U-1 đã xử lý; QZ-04 điều chỉnh 45.000 một lần | Đang xử lý về 0, thành công 135.000 một lần |
| Hai hồ sơ muốn U-2 | Chỉ một hồ sơ được chiếm quyền U-2; hồ sơ còn lại nhận kết quả trùng/xung đột, không được dùng tiền V/W thay quyền U-2 | Hồ sơ được chấp thuận có một khoản 180.000 đang xử lý; tổng thành công vẫn 135.000 trước kết quả mới |
| Khoản U-2 thành công | Hai U đã trả; Z được giữ theo một điều chỉnh | Đang xử lý 0, tổng thành công 315.000, không phải 495.000 |

4. Ba tiêu chí mẫu:

- Given khoản U-1 đang xử lý 135.000 và chưa có thất bại chắc chắn, When nhân viên gửi lại cùng ý định, Then trả trạng thái hiện tại và giữ đúng một khoản chờ 135.000, không trừ thêm 45.000 hay nhận thêm U-1.
- Given hai hồ sơ cùng yêu cầu U-2 chưa xử lý, When cùng chấp thuận, Then chỉ một hồ sơ được sở hữu quyền hoàn của U-2 với một nghĩa vụ 180.000; hồ sơ còn lại không được gửi hoàn.
- Given QZ-04 đã điều chỉnh 45.000 khi hoàn U-1 thành công, When chốt hồ sơ U-2, Then điều chỉnh mới bằng 0, khoản lần hai 180.000 và sổ ròng cuối 610.000.

Đáp án không dùng 135.000 làm giá mua gốc U-1; 180.000 tiền hàng trừ 45.000 quyết định quà mới tạo số chuyển lại. Nếu khoản đầu chưa có kết quả, không coi QZ-04 là chưa dùng để hồ sơ khác chiếm lần nữa; cần giữ cùng quyết định và xử lý phối hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một món B lại có bốn số 400.000, 360.000, 324.000 và 264.000 mà không được gọi chung là “giá B”?
2. Quà thực trả 0 đồng có làm việc đánh giá quyền quà và kiểm nhận quà trở nên không cần thiết không?
3. Vì sao chỉ chặn tổng hoàn không vượt tổng thu vẫn có thể hoàn sai một món hai lần?
4. Khi màn hình hết thời gian chờ, căn cứ nào cho phép xem khoản hoàn đã thất bại và mở xử lý lại?
5. Một lần hoàn thành công có tự làm B trở lại tồn bán được hoặc khôi phục nguyên combo không?
6. Tại sao chênh một đồng giữa hai món có cùng giá tham chiếu có thể đúng, và cần giữ dữ liệu gì để giải thích?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. 400.000 là giá tham chiếu; 360.000 là giá sau giảm combo; 324.000 là tiền hàng thực trả sau mã; 264.000 là số gửi hoàn ở nhánh giữ G đã bù trừ 60.000 có thỏa thuận. Giữ tên và trường riêng mới truy được nguyên nhân chênh lệch, không ghi đè lịch sử.
2. Không. Số 0 chỉ nói khách chưa trả tiền cho G; quyền nhận phụ thuộc nền và chính sách, còn đã thu hồi hay cho giữ cần quyết định và bằng chứng. Giá tham chiếu không tự thành khoản hoàn hoặc khấu trừ.
3. Tổng đơn còn chứa tiền các món khác. Nếu không khóa quyền của đúng đơn vị và tính khoản đang xử lý, hai hồ sơ có thể cùng hoàn B bằng hạn mức tiền của A/C mà tổng vẫn dưới tổng thu.
4. Hết thời gian chờ chỉ là chưa rõ kết quả. Cần bằng chứng trạng thái cuối đã xác minh qua nguồn kết quả/đối soát phù hợp, bảo đảm khoản trước không còn có thể thành công; bước thử lại phải gắn cùng nghĩa vụ và trần đã duyệt, không tự tạo nghĩa vụ mới.
5. Không. Nhận lại hàng, kiểm định chất lượng, nhập tồn bán được và hoàn tiền là các trục khác nhau. A vẫn ở khách thì một B nhận về không đủ cấu thành nguyên combo; hàng lỗi có thể vẫn ở khu cách ly dù hoàn đã thành công.
6. Phân bổ phần dư hai lớp có thể gán một đồng theo phần thập phân và thứ tự định danh ổn định. Cần lưu cơ sở tỷ trọng, quy tắc làm tròn/phá hòa và kết quả chốt tới đơn vị; không phân lại theo thứ tự khách trả hoặc thứ tự hiển thị.

</details>

## Checklist nghiệm thu

- [ ] Bảng giá từng thành phần cộng đúng giá combo; dòng cha chỉ nhóm, không thu tiền hai lần.
- [ ] Phân biệt giảm combo, mã cấp đơn và tiền hàng thực trả, đúng nền xét ngưỡng đã công bố.
- [ ] Tổng tiền đã thu gắn giao dịch thành công; một thông báo thu lặp không tăng nguồn tiền.
- [ ] Khoản hoàn dùng phân bổ gốc tới đúng đơn vị, kể cả phần dư một đồng và nhiều lần trả.
- [ ] Ba phương án trả quà, giữ có đồng ý và miễn điều chỉnh cho kết quả/quyền lợi riêng, không cộng chéo.
- [ ] Quà giá 0 không nhận phần mã hoặc sinh hoàn giả từ giá tham chiếu trong chính sách của bài.
- [ ] Điều chỉnh quà gắn mã quyền, có bằng chứng hợp lệ và chỉ dùng một lần trong chuỗi hồ sơ.
- [ ] Hồ sơ có điều chỉnh vượt giá trị hàng trả được chuyển quyết định chính sách, không tạo hoàn âm hay đóng giả bằng 0.
- [ ] Tiền hàng, phí được hoàn, điều chỉnh và số thực gửi được giải thích riêng cho khách và đối soát.
- [ ] Kiểm thử cùng ý định gửi lại, hai hồ sơ tranh cùng đơn vị và kết quả thành công đến lặp: không nhận trả/hoàn thêm.
- [ ] Khoản chưa rõ kết quả tiếp tục chiếm hạn mức; chuyển sang thành công không cộng hai lần chờ và thành công.
- [ ] Đối chiếu cuối khớp thu trừ hoàn với hàng khách giữ, phí và điều chỉnh; tồn bán được vẫn theo kiểm định riêng.

## Kết luận thực hành

Một đáp án đáng nghiệm thu không chỉ nói “hoàn 324.000 đồng”. Nó phải chỉ ra 324.000 là tiền thực trả của đúng B sau hai lớp giảm, nền quà sau trả là 740.000, quà đã được xử lý theo nhánh nào, phí nào không hoàn và trạng thái nào cho phép gửi tiền. Nếu khách giữ G theo phương án có điều chỉnh thì số chuyển về là 264.000, nhưng giá trị hàng B vẫn là 324.000.

Giữ nguyên sổ giá gốc, ghi riêng quyết định quà và theo dõi duy nhất từng ý định hoàn giúp giải thích được cả trường hợp đơn giản lẫn trả từng phần, làm tròn, yêu cầu lặp và kết quả đến muộn. Tiền hoàn đúng, lượng hàng nhận lại đúng và quyền lợi đã khép là ba kết quả cần đối chiếu cùng nhau, không thay thế cho nhau.

## Tài liệu tham khảo

1. [Shopify Help Center — Shopify Bundles](https://help.shopify.com/en/manual/products/bundles/shopify-bundles). Tra cứu cách giảm giá của bundle được phân bổ theo trọng số xuống sản phẩm thành phần; dùng để đối chiếu yêu cầu lưu phần giá/giảm của từng món.
2. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần đơn, chọn lượng hàng, phần phí giao và lựa chọn nhập lại tồn; giúp tách quyết định tiền khỏi xử lý hàng.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần, giới hạn tổng hoàn theo khoản thu và các kết quả đang chờ/thất bại; làm căn cứ yêu cầu đối soát trước khi thực hiện lại.

Các nguồn trên là tài liệu sản phẩm để tham khảo mô hình và điểm kiểm soát, không áp đặt chính sách GIAM110 hoặc mức điều chỉnh quà cho mọi cửa hàng. Các giá trị, ngưỡng, lựa chọn quà và quy tắc giữ ưu đãi trong bài là giả định đã khai báo; cần xác nhận chính sách thực tế trước khi áp dụng.
