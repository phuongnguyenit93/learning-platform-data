# Phân tích bán lẻ, bán theo thùng và quy đổi đơn vị tồn kho

> Trọng tâm là nối số lượng khách mua theo chiếc hoặc thùng với đúng lượng hàng cửa hàng phải dành, giao và tiếp nhận khi trả. Nguyên tắc cốt lõi: cùng một nguồn hàng phải được kiểm soát trong một đơn vị tồn chuẩn, nhưng giá bán, điều kiện đóng gói và quyền hoàn vẫn phải giữ theo từng dòng giao dịch đã chốt.

## Mục tiêu học tập

- Phân biệt đơn vị khách đặt mua, đơn vị tính giá, đơn vị tồn kho và đơn vị đóng gói khi cùng một hàng có cách bán lẻ và bán theo thùng.
- Chuyển số lượng bán sang lượng giữ tại từng kho bằng hệ số có hiệu lực, không đếm trùng hàng được bán qua nhiều quy cách.
- Xác định khi nào số chiếc đủ nhưng chưa đủ điều kiện giao một thùng, và khi nào cần một mã hàng đóng sẵn riêng.
- Tính giá, phân bổ ưu đãi và tiền hoàn một phần theo quy cách của dòng gốc, thay vì lấy giá bán lẻ hiện tại.
- Viết tiêu chí nghiệm thu cho hai khách tranh nguồn hàng cuối, yêu cầu đặt gửi lại, thay đổi quy cách và hoàn lệch tiến độ.

## 1. Cùng một hàng nhưng có nhiều cách đếm

Một cửa hàng bán nước trái cây có thể niêm yết “10.000 đồng/lon” và “108.000 đồng/thùng 12 lon”. Khách mua hai thùng và ba lon lẻ. Kho cần biết phải dành bao nhiêu lon, nhân viên giao cần biết cần mấy thùng nguyên niêm phong, còn hậu mãi cần biết lon trả lại thuộc dòng giá thùng hay dòng giá lẻ.

Nếu hồ sơ chỉ có `số lượng = 2`, không có đơn vị, hệ thống không thể xác định đúng nghĩa vụ. Nếu tạo hai nguồn tồn độc lập “24 lon” và “2 thùng” từ cùng một hàng vật lý, cửa hàng có thể nhận bán gấp đôi lượng thực có. Nếu chỉ đổi hai thùng thành 24 lon rồi bỏ quy cách gốc, cửa hàng mất căn cứ giải thích giá và chính sách trả hàng đã hứa với khách.

### 1.1. Bốn đơn vị cần được gọi đúng

| Lớp | Trả lời câu hỏi | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Đơn vị bán | Khách chọn số lượng gì trên dòng mua? | 2 thùng hoặc 3 lon | Hai thùng luôn bằng hai đơn vị tồn |
| Đơn vị định giá | Mức giá đang áp dụng cho lượng nào? | 108.000 đồng/thùng 12 lon | Giá một thùng bằng đúng 12 lần giá lẻ |
| Đơn vị tồn chuẩn | Lượng dùng để cộng, giữ, giao và đối soát nguồn là gì? | Lon nguyên chiếc | Mọi lon đều còn nguyên thùng, đủ điều kiện giao thùng |
| Đơn vị đóng gói/giao nhận | Hàng phải được chuẩn bị và bàn giao theo quy cách nào? | Thùng nguyên niêm phong, mỗi thùng 12 lon cùng loại | Một kiện vận chuyển luôn tương đương một thùng thương mại |

Trong phạm vi bài này, hàng là những đơn vị đếm được, cùng biến thể và có hệ số quy đổi xác định. “Một thùng” phải được giải thích là thùng nào, bao nhiêu đơn vị, loại nào và có yêu cầu nguyên niêm phong không. Không áp hệ số đếm này trực tiếp cho thùng trái cây bán theo khối lượng thực cân hoặc bộ hỗn hợp có nhiều loại thành phần.

### 1.2. Quy cách bán không tự quyết định quan hệ bán sỉ

Khách cá nhân mua một thùng có thể vẫn là giao dịch bán lẻ. Khách doanh nghiệp mua 100 chiếc có thể có giá hợp đồng, hạn mức hoặc quy tắc phê duyệt dù không mua theo thùng. Cần tách hai quyết định:

- **Quy cách:** khách mua lon, lốc hay thùng; bao nhiêu đơn vị cơ sở cho mỗi đơn vị bán.
- **Điều kiện thương mại:** ai được mua theo bảng giá, số lượng tối thiểu, bước số lượng, ưu đãi cộng dồn và cách thanh toán nào.

Ví dụ, quy tắc “chỉ tài khoản đại lý đã được duyệt mới mua từ 5 thùng theo giá hợp đồng” gồm điều kiện tài khoản, mức tối thiểu 5 và hệ số 12 lon/thùng. Đạt 60 lon không tự chứng minh đủ điều kiện dùng giá hợp đồng, còn được duyệt đại lý không tự làm mọi lượng mua hợp lệ.

## 2. Chọn nguồn tồn trước khi chọn công thức quy đổi

Cùng ký hiệu “thùng 12” có thể được vận hành theo những mô hình khác nhau. BA phải xác định hàng vật lý và các thao tác được cho phép trước khi mô tả cách bán.

### 2.1. Một nguồn hàng cơ sở, nhiều quy cách bán

Cửa hàng quản lý nguồn hàng `NUOC-CAM-330` bằng lon. Chào bán lẻ và chào bán thùng cùng tham chiếu tới nguồn này. Bảng quy đổi của ví dụ:

| Lựa chọn bán | Nguồn tồn cơ sở | Đơn vị bán | Hệ số sang lon | Số lượng được đặt |
|---|---|---|---:|---|
| Cam 330 ml, lon lẻ | NUOC-CAM-330 | Lon | 1 | Số nguyên từ 1 |
| Cam 330 ml, thùng 12 | NUOC-CAM-330 | Thùng | 12 | Số nguyên từ 1 |

Một đơn vị trong dòng thùng tương ứng nghĩa vụ 12 lon, nhưng chào bán thùng vẫn có điều kiện đóng gói riêng. Nguồn hàng theo lon giúp đối soát tổng lượng; dữ liệu quy cách hoặc tình trạng đóng gói giúp xác định có giao được nguyên thùng hay không.

Mô hình phù hợp khi cửa hàng có thể theo dõi rõ phần hàng nào còn nguyên thùng, phần nào đã mở và thao tác mở/đóng lại có được phép hay không. Không được mặc định rằng biết tổng số lon là đủ cho tất cả quy tắc giao hàng.

### 2.2. Hàng đóng sẵn có tồn riêng

Nếu một thùng là hàng đóng sẵn có mã nhận diện riêng, không bán lẻ trực tiếp từ nguồn này, cửa hàng có thể quản lý hai nguồn:

- Tồn thùng nguyên `CAM-THUNG12` theo thùng.
- Tồn lon lẻ `CAM-LON` theo lon.

Khi mở một thùng để bán lẻ, cần một nghiệp vụ có kiểm soát: giảm một thùng và tăng 12 lon lẻ, gắn cùng sự kiện chuyển đổi. Hàng không còn đồng thời hiện diện trong cả hai nguồn. Thao tác gửi lại không được tăng thêm 12 lon lần nữa.

Chỉ chuyển 12 lon về một thùng có thể bán khi quy trình đóng gói và chất lượng cho phép. Nếu chính sách yêu cầu thùng nguyên niêm phong từ nhà sản xuất, gom đủ 12 lon rời không tạo được một thùng đáp ứng cam kết đó. Hai nguồn vẫn cần đối soát tổng lượng tương đương, nhưng không vì thế mà cho phép bán thay thế lẫn nhau.

### 2.3. Hai mô hình không được cùng trừ một nghĩa vụ

| Quyết định | Một nguồn cơ sở, nhiều quy cách | Nguồn đóng sẵn tách riêng |
|---|---|---|
| Bán 1 thùng 12 | Giữ 12 lon của nguồn chung, đồng thời bảo đảm điều kiện thùng | Giữ 1 thùng của nguồn đóng sẵn |
| Mở thùng | Thay đổi tình trạng đóng gói, không tự sinh thêm tổng lượng | Chuyển 1 thùng thành 12 lon bằng nghiệp vụ chuyển đổi |
| Giao 1 thùng đã giữ | Chuyển đúng 12 lon từ đã giữ sang đã giao | Chuyển đúng 1 thùng từ đã giữ sang đã giao |
| Sai lầm cần chặn | Trừ 12 lon rồi trừ thêm “1 thùng” như một nguồn khác | Cộng tồn lon nhưng vẫn giữ nguyên thùng cũ để tiếp tục bán |

Các phần tiếp theo dùng **một nguồn cơ sở theo lon**. Đây là lựa chọn của ví dụ, không phải yêu cầu áp dụng cho mọi cửa hàng.

## 3. Đặc tả hệ số, hiệu lực và phạm vi sử dụng

### 3.1. Hệ số phải có đủ ngữ nghĩa

Với hàng đếm được đồng nhất:

`Lượng cơ sở của dòng = Số lượng bán × Số đơn vị cơ sở trong một đơn vị bán`.

Hai thùng, mỗi thùng 12 lon, tạo nghĩa vụ 24 lon. Ba lon lẻ tạo nghĩa vụ 3 lon. Cùng một đơn có tổng 27 lon, nhưng vẫn giữ hai dòng vì giá và quy cách có thể khác nhau.

Một bản quy đổi có thể mô tả bằng bộ thông tin nghiệp vụ sau:

| Thông tin | Ví dụ | Lý do cần giữ |
|---|---|---|
| Hàng/biến thể được áp dụng | Nước cam 330 ml, đúng hương vị và quy cách | Không thay thùng 330 ml bằng thùng 250 ml |
| Đơn vị bán và đơn vị cơ sở | Thùng → lon | Không nhầm chiều nhân/chia |
| Tử số/mẫu số hoặc lượng chính xác | 12 lon/1 thùng | Không dùng giá trị gần đúng cho quan hệ đếm |
| Bước và độ chính xác của lượng bán | Thùng nguyên, bước 1 | Không nhận 0,5 thùng nếu không có cách bán tương ứng |
| Điều kiện đóng gói | Nguyên niêm phong, 12 lon cùng biến thể | Đủ lượng cơ sở vẫn có thể thiếu quy cách giao |
| Hiệu lực và phiên bản | Thùng12-v1 | Không đổi nghĩa của đơn cũ khi quy cách bán mới xuất hiện |
| Trạng thái được dùng để bán mới | Đang mở bán | Giữ lịch sử dù đã đóng chào bán cũ |

Không dùng số thập phân gần đúng như “1 lon = 0,0833 thùng” để tính lượng giữ. Từ đó quy ngược 12 lon có thể không còn đúng một thùng. Hệ số nguyên hoặc phân số chính xác giúp tránh sai lệch tích lũy; mọi quy tắc làm tròn lượng phải được chốt trước, không dùng làm tròn để tạo thêm hàng.

### 3.2. Đổi từ thùng 12 sang thùng 10 không chỉ là sửa một số

Nếu nhà cung cấp ra quy cách 10 lon/thùng, cửa hàng cần xác định đó là chào bán/quy cách mới hay một thay đổi có phiên bản. Tồn thùng 12 cũ, giỏ đã tính theo 12 và đơn đã nhận theo 12 không thể âm thầm đổi sang 10.

Ví dụ, một đơn gốc bán 2 thùng 12 phải còn tra được `2 × 12 = 24 lon`. Sửa hệ số hiện tại thành 10 rồi tính lại đơn cũ thành 20 sẽ làm mất 4 lon nghĩa vụ, làm sai giá mỗi lon và tiền hoàn. Cần giữ cùng bản chốt dòng: đơn vị bán, lượng bán, hệ số đã dùng, lượng cơ sở và điều kiện đóng gói. Đơn mới có thể dùng quy cách mới; hai thế hệ hàng có thể cần phân biệt thêm bằng mã hàng hoặc cách quản lý lô tùy thực tế.

### 3.3. Phân biệt hai loại làm tròn

- **Làm tròn lượng hàng:** phục vụ bước mua, độ chính xác hoặc đơn vị đo. Với lon nguyên chiếc, lượng giữ không được là 11,9996 lon. Đề nghị mua 0,5 thùng bị từ chối theo chính sách ví dụ hoặc được chuyển sang chào bán 6 lon sau khi khách xác nhận, không tự coi như một thùng.
- **Làm tròn tiền:** phục vụ phân bổ giá/ưu đãi/hoàn theo đơn vị tiền. Phần lẻ phải được xử lý sao cho tổng khớp khoản đã chốt; không dùng cách làm tròn tiền để đổi lượng giao.

Khi bán hàng thực cân, lượng đặt dự kiến, lượng giữ ước tính và lượng cân giao thực tế cần hợp đồng riêng về sai số, giá cuối và trần thanh toán. Hệ số “1 thùng = 12 chiếc” của bài này không thay thế hợp đồng đó.

## 4. Giữ hàng chung nhưng vẫn bảo vệ được quy cách giao

### 4.1. Tính khả dụng ở đúng kho và tình trạng

Trong mô hình đơn giản của ví dụ:

`Khả dụng theo lon = Tồn vật lý − Lượng đang giữ hợp lệ − Lượng cách ly`.

Các tập lượng trong công thức phải không chồng nhau. Nếu lượng cách ly đã bị loại khỏi số tồn đầu vào thì không được trừ nó lần nữa. Nếu doanh nghiệp còn tồn an toàn hoặc phân bổ riêng cho kênh bán, phải nêu thêm trong công thức, không ẩn dưới nhãn “còn hàng”.

Một thùng chỉ được hứa khi đồng thời thỏa:

1. Còn đủ lượng cơ sở sau các phân bổ đã có.
2. Có nguồn đóng gói đáp ứng điều kiện thùng tại kho được chọn.
3. Nguồn đó được phép giao cho địa chỉ và cách giao của lần mua.
4. Thao tác giữ không vượt những giới hạn khác đã công bố.

Hai kho mỗi nơi còn 6 lon không tạo được một thùng nguyên niêm phong 12 lon. Nếu cửa hàng được phép gom lại hoặc mở quy cách giao khác, phải có thao tác và sự chấp nhận phù hợp; không tự giao hai túi 6 lon thay cho thùng đã hứa.

### 4.2. Bán lẻ và bán thùng phải tranh cùng tài nguyên

Giả định còn đúng 12 lon đáp ứng một thùng. Khách A mua 1 thùng, khách B mua 1 lon. Nếu không cho mở thùng và toàn bộ 12 lon đang là thùng niêm phong, B chưa có nguồn lon lẻ để giữ. Nếu cho phép mở thùng bán lẻ, hai yêu cầu phải phối hợp cả quyền dùng 12 lon lẫn việc thay đổi đóng gói:

- A giữ thùng thành công trước thì B không được lấy một lon từ thùng đã dành cho A.
- B được phép mở và giữ một lon trước thì còn 11 lon, không đủ thùng cho A.
- Không có kết quả hợp lệ mà cả A lẫn B đều được chấp nhận với tổng 13 lon từ nguồn 12.

Điều kiện này phải được bảo vệ ngay lúc ghi nhận giữ có hiệu lực, không chỉ kiểm tra độc lập trên hai màn hình rồi trừ sau. Có thể dùng nhiều cách triển khai kỹ thuật, nhưng kết quả nghiệp vụ phải kiểm chứng được: tổng phân bổ hợp lệ không vượt nguồn và tình trạng đóng gói không bị hai giao dịch sử dụng cùng lúc.

### 4.3. Không trừ hai lần khi chuyển trạng thái

Giữ 12 lon làm khả dụng giảm 12. Khi kho giao đúng 12 lon đã giữ, tồn vật lý giảm 12 và lượng giữ tương ứng kết thúc. Không được giữ nguyên lượng giữ rồi tiếp tục trừ thêm 12 khỏi khả dụng như một nghĩa vụ mới.

Ngược lại, hết hạn giữ không phải một lần nhận thêm hàng: chỉ bỏ phân bổ cũ còn hiệu lực. Nếu sự kiện hết hạn được gửi lại, không cộng thêm 12 lần thứ hai. Kết quả thanh toán về muộn phải tra chính giữ gốc; khi nguồn đã chuyển cho người khác thì không tự phục hồi giữ cũ bằng một phép cộng/trừ không kiểm soát.

```mermaid
flowchart TD
    A["Khách chọn lượng và quy cách bán"] --> B["Xác định nguồn cơ sở và hệ số có hiệu lực"]
    B --> C["Tính lượng cơ sở cho từng dòng"]
    C --> D["Kiểm tra kho và điều kiện đóng gói"]
    D --> E{"Đủ lượng và đúng quy cách?"}
    E -->|Không| F["Báo thiếu hoặc đề nghị phương án cần xác nhận"]
    E -->|Có| G["Giữ có kiểm soát trên nguồn chung"]
    G --> H["Chốt dòng bán và phân bổ tiền"]
    H --> I["Theo dõi kết quả thu và nghĩa vụ giao"]
    I --> J["Chuyển lượng đã giữ sang đã giao"]
    J --> K["Xét phần lượng trả theo dòng gốc"]
    K --> L["Tách hoàn tiền và kết quả kiểm nhận hàng"]
```

## 5. Giá bán và tiền hoàn đi theo dòng gốc

### 5.1. Giá thùng không nhất thiết là phép nhân giá chiếc

Giá lẻ 10.000 đồng/lon và giá thùng 108.000 đồng/thùng 12 đều có thể hợp lệ theo chính sách cửa hàng. Một lon trong thùng có giá cơ sở phân bổ 9.000 đồng trước ưu đãi, khác giá lẻ 10.000 đồng. Hệ số 12 dùng để tính lượng hàng; không dùng hệ số đó để ép hai giá bằng nhau.

Cũng không được tự chuyển giỏ 12 lon lẻ thành một thùng rẻ hơn. Khách có thể cần lon rời, nhiều người nhận hoặc điều kiện trả khác. Chỉ chuyển khi chính sách cho phép, đủ điều kiện giao và khách thấy kết quả thay đổi. Theo chiều ngược lại, thùng hết hàng cũng không cho phép tự tách 12 lon và thu mức giá cao hơn mà không xác nhận.

Ưu đãi có thể xét theo số thùng, số lon cơ sở, tiền hàng hoặc khách được duyệt. Mỗi điều kiện phải nêu đơn vị:

- “Mua từ 2 thùng” có thể loại ba lon lẻ khỏi lượng xét ngưỡng.
- “Mua từ 24 lon tương đương” có thể cộng dòng lẻ và dòng thùng của đúng hàng đủ điều kiện.
- “Giảm 10% dòng thùng, không giảm lon lẻ” không giống giảm 10% toàn giỏ.
- Giới hạn “tối đa 2 thùng mỗi khách” phải xác định có chặn mua thêm lượng lẻ tương đương hay không; không tự chọn cách quy đổi để lách hoặc mở rộng giới hạn.

### 5.2. Đổi đơn vị hiển thị không tạo một lần giao dịch mới

Nếu khách chỉ đổi cách xem “2 thùng” sang “24 lon tương đương”, lượng giữ và nghĩa vụ tiền không thay đổi. Nếu khách thực sự sửa từ 2 thùng thành 24 lon lẻ, đó là thay đổi lựa chọn thương mại, có thể phải tính lại giá, ưu đãi và nguồn đóng gói. Hai thao tác cần tên và kết quả khác nhau.

Khi một yêu cầu đặt bị gửi lại, khóa nhận diện phải đi cùng nội dung đã chấp nhận, gồm quy cách và hệ số. Cùng mã nhưng đổi 1 thùng 12 thành 1 thùng 10 là nội dung khác, không được trả thành công như bản gửi lại giống hệt, cũng không âm thầm sửa đơn đã có.

### 5.3. Hoàn theo đơn vị nhỏ cần chính sách và phân bổ tiền

Giả định cửa hàng cho trả một phần lon bên trong thùng đã mở, không tính lại giá của phần khách giữ và không hoàn phí giao của ca trả một phần. Với dòng 2 thùng 12 có tiền hàng thực trả 194.400 đồng:

- Lượng gốc của dòng là 24 lon.
- Tiền thực trả phân bổ mỗi lon là `194.400 / 24 = 8.100 đồng`.
- Trả 3 lon được chấp nhận thì tiền hàng được hoàn là `3 × 8.100 = 24.300 đồng`.

Không lấy `3 × 10.000` theo giá lẻ, cũng không lấy giá thùng hiện tại nếu đã thay đổi. Nếu chính sách chỉ nhận trả nguyên thùng, kết quả phải xét điều kiện trả tương ứng; hệ số 12 không tự cấp quyền trả lẻ. Nếu việc mở thùng làm phát sinh điều kiện chất lượng, nêu điều kiện đó trong hồ sơ, không tự coi mọi lon còn nguyên đều đủ điều kiện.

**Khi tiền không chia hết:** ví dụ một thùng 12 đã trả 100.000 đồng. Làm tròn mỗi lon thành 8.333 rồi nhân 12 chỉ được 99.996 đồng. Một chính sách có thể dùng phân bổ hoàn cộng dồn: tiền hoàn đến tổng lượng trả `r` bằng số làm tròn gần nhất của `100.000 × r / 12`, rồi khoản mới là chênh lệch với phần đã phân bổ trước. Theo chính sách ấy, lon đầu là 8.333, lon thứ hai thêm 8.334, trả đủ 12 lon cộng đúng 100.000 đồng. Đây chỉ là một phương án; cách làm tròn và xử lý điểm nửa phải được chốt nhất quán, kể cả khi có yêu cầu đang chờ hoặc thất bại.

Để không hoàn vượt, cần tính cả phần lượng và tiền đã dành cho yêu cầu đang xử lý. Hai yêu cầu khác mã cùng đòi trả một lon không trở thành hai quyền hoàn độc lập. Chỉ nhìn số tiền **đã hoàn thành** rồi cho yêu cầu sau dùng lại toàn bộ số dư sẽ để lọt hoàn chồng.

### 5.4. Nhập hàng trả và hoàn tiền là hai kết quả khác nhau

Chấp nhận hoàn tiền cho 3 lon không tự làm kho có thêm 3 lon bán được. Có thể mới duyệt trả, chưa nhận hàng; đã nhận nhưng còn kiểm tra; hoặc nhận 3 nhưng chỉ 2 đạt chất lượng. Khi đủ điều kiện nhập lại, phải tăng đúng nguồn cơ sở và tình trạng đóng gói.

Lon rời đạt chất lượng không tự tái tạo thùng nguyên niêm phong. Một lần hoàn thành hoàn tiền cũng không được cộng kho lần nữa nếu hàng đã được tiếp nhận trước đó. Cần truy vết riêng: dòng bán gốc, phần lượng được xét trả, lần nhận hàng, kết quả kiểm nhận, nghĩa vụ hoàn và giao dịch hoàn.

## 6. Ví dụ hoàn chỉnh: hai thùng, ba lon lẻ và trả một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Sáng bán cùng nước cam 330 ml qua hai chào bán: lon lẻ 10.000 đồng/lon và thùng 12 giá 108.000 đồng/thùng. Mọi giá dưới đây là giá cuối của ví dụ, không cộng thêm thuế hoặc phụ phí ngoài số đã nêu.

- Tồn chuẩn quản lý theo lon; cả hai chào bán dùng chung nguồn `NUOC-CAM-330`.
- Chào bán thùng yêu cầu 12 lon cùng loại, nguyên niêm phong của nhà sản xuất. Không tự đóng lon rời thành thùng và không cho mở thùng để đáp ứng lon lẻ trong ca này.
- Giảm 10% tiền hàng cho cả hai dòng, không có trần, không giảm phí giao. Quyền dùng ưu đãi được kiểm tra và chốt trước khi nhận đơn.
- Phí giao kho K-HN là 12.000 đồng, K-HCM là 18.000 đồng; ca này dùng hai kho nên tổng phí 30.000 đồng.
- Đơn chỉ được chấp nhận khi giữ đủ mọi dòng. Thu tiền một lần sau khi giữ thành công; mất phản hồi thì theo dõi cùng giao dịch, không tạo khoản thu mới.
- Được trả lẻ một phần lon trong thùng nếu yêu cầu đã được thẩm định và chấp nhận; không thu hồi ưu đãi của phần giữ lại, không hoàn phí giao ban đầu trong nhánh này.
- Trong luồng chính, khoản hoàn cho cả 4 lon trả đã được duyệt. Kết quả kiểm nhận 3 lon tốt và 1 lon hỏng chỉ quyết định khả năng bán lại trong ca này, không tự thay quyết định hoàn đã nêu.

Tồn trước khi nhận yêu cầu, các phần đã giữ và cách ly là những tập tách biệt:

| Kho | Tồn vật lý | Đã giữ cho đơn khác | Cách ly | Khả dụng theo lon | Cấu phần khả dụng |
|---|---:|---:|---:|---:|---|
| K-HN | 26 | 4 | 2 | 20 | 1 thùng niêm phong 12 lon và 8 lon rời |
| K-HCM | 14 | 1 | 1 | 12 | 1 thùng niêm phong 12 lon |
| **Tổng** | **40** | **5** | **3** | **32** | **2 thùng và 8 lon rời khả dụng** |

Các lượng đã giữ/cách ly trong bảng đều thuộc phần lon rời, không nằm trong hai thùng khả dụng. Không có điều chuyển kho trong ca này.

### 6.2. Bản chốt dòng mua và tiền

Khách mua L1 gồm 2 thùng 12 và L2 gồm 3 lon lẻ. Hai dòng không gộp làm một dòng 27 lon vì có giá và quy cách khác nhau.

| Dòng | Lượng bán | Hệ số đã chốt | Lượng cơ sở | Tiền trước giảm | Giảm 10% | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|---:|
| L1, thùng 12 | 2 thùng | 12 lon/thùng | 24 lon | 216.000 | 21.600 | 194.400 |
| L2, lon lẻ | 3 lon | 1 lon/lon | 3 lon | 30.000 | 3.000 | 27.000 |
| **Tổng hàng** | | | **27 lon** | **246.000** | **24.600** | **221.400** |

Khách chấp nhận **251.400 đồng**, gồm 221.400 đồng tiền hàng và 30.000 đồng phí giao. Tương đương mỗi lon của L1 đã trả 8.100 đồng, mỗi lon của L2 đã trả 9.000 đồng. Sự khác biệt này được giữ đến hậu mãi.

### 6.3. Phân bổ giữ và giao theo kho

| Nguồn | Phân bổ cho L1 | Phân bổ cho L2 | Tổng giữ mới | Khả dụng còn lại |
|---|---:|---:|---:|---:|
| K-HN | 1 thùng, 12 lon | 3 lon rời | 15 lon | 5 lon rời |
| K-HCM | 1 thùng, 12 lon | 0 | 12 lon | 0 |
| **Tổng** | **24 lon** | **3 lon** | **27 lon** | **5 lon** |

Không có hàng bị đếm hai lần giữa chào bán thùng và chào bán lẻ. Một thùng thương mại có thể nằm trong một kiện vận chuyển cùng hàng khác; mã kiện không thay thế định danh dòng và lượng bên trong.

Khi xuất đủ hàng đã giữ, K-HN còn vật lý 11 lon, vẫn có 4 lon giữ cho đơn khác và 2 lon cách ly, nên khả dụng là 5 lon. K-HCM còn vật lý 2 lon, gồm 1 đã giữ và 1 cách ly, nên khả dụng 0. Phân bổ giữ của **đơn này** đã chuyển thành giao, không tiếp tục nằm trong số đang giữ để bị trừ lần nữa.

### 6.4. Nhật ký đầu-cuối và nhánh hậu mãi

| Mốc | Sự kiện và bằng chứng | Kết quả về lượng/quy cách | Kết quả về tiền |
|---|---|---|---|
| E1 | Khách xác nhận hai dòng, giá và hai khoản phí | L1 cần 24 lon trong 2 thùng nguyên; L2 cần 3 lon rời | Chấp nhận 251.400 đồng, chưa kết luận đã thu |
| E2 | Yêu cầu R-SANG-01 giữ đủ theo bảng kho | Có 27 lon giữ đúng cấu phần, gắn mã yêu cầu và bản giỏ | Đủ điều kiện khởi tạo thu theo chính sách ca này |
| E3 | Khách gửi lại R-SANG-01 cùng nội dung | Trả tiến độ/kết quả cũ, không giữ thêm 27 lon | Không tạo khoản thu độc lập thứ hai |
| E4 | Xác nhận thu thành công đúng giao dịch | Giữ vẫn theo đúng nguồn, chưa suy ra đã giao | Tổng đã thu 251.400 đồng một lần |
| E5 | Hai kho bàn giao đúng cấu phần; khách nhận đủ | Đã giao 24 lon của L1 và 3 lon của L2 | Không có khoản hoàn phát sinh chỉ vì đã giao |
| E6 | Chấp nhận trả 3 lon thuộc L1 và 1 lon thuộc L2 | Dành quyền trả 4 lon, còn phải kiểm soát các yêu cầu chồng | Nghĩa vụ hoàn 24.300 + 9.000 = 33.300 đồng |
| E7 | K-HN nhận đủ 4 lon trả; 3 tốt, 1 hỏng | Tăng vật lý 4, tăng cách ly 1, tăng khả dụng 3 lon rời | Chưa thông báo đã hoàn chỉ vì đã nhập hàng |
| E8 | Gửi hoàn 33.300; dịch vụ chưa có kết quả cuối | Không nhập 4 lon thêm lần nữa | Theo dõi đang hoàn; tiền đã hoàn thành vẫn 0 |
| E9 | Dịch vụ xác nhận hoàn thành; tin lặp sau đó | Không đổi lượng do thông báo tiền | Đã hoàn 33.300 một lần, thu ròng 218.100 đồng |

Đối chiếu tiền cuối luồng: `21 lon L1 × 8.100 + 2 lon L2 × 9.000 + 30.000 phí = 218.100 đồng`. Phần lượng từng dòng cũng khớp: L1 giao 24, nhận trả 3, khách giữ 21; L2 giao 3, nhận trả 1, khách giữ 2. Không đổi lượng đặt gốc của L1 từ 2 thùng thành một con số lẻ để che lịch sử trả.

Sau E7, K-HN có vật lý `11 + 4 = 15 lon`, cách ly `2 + 1 = 3 lon`, vẫn giữ 4 lon cho đơn khác, nên khả dụng `15 − 3 − 4 = 8 lon`. Cả 8 đều là lon rời, **không có thùng nguyên niêm phong khả dụng**. K-HCM vẫn khả dụng 0. Hoàn tiền E9 không làm những số tồn này tăng thêm.

### 6.5. Bộ quyết định cần bàn giao và lý do

1. **Một nguồn cơ sở dùng chung:** hai cách bán không thể hứa bán cùng hàng vật lý hai lần. Kết quả giữ phải đối chiếu được theo lon và kho.
2. **Hai dòng thương mại riêng:** thùng và lon lẻ có giá thực trả khác nhau; bỏ dòng gốc sẽ làm hoàn 3 lon L1 nhầm sang mức 9.000 hoặc 10.000 đồng/lon.
3. **Đóng gói là một điều kiện thật:** 12 lon rời không được quảng bá như thùng nguyên. Cần biết nguồn thùng nào đã dành, không chỉ tổng lượng.
4. **Hệ số đã chốt còn hiệu lực lịch sử:** chào bán mới chuyển thùng 10 không đổi nghĩa vụ 24 lon của L1 và không đổi phần tiền được hoàn.
5. **Tách hàng với tiền:** E7 có thể hoàn tất tiếp nhận nhưng E8 còn khoản hoàn mở. Khách cần thấy đúng tiến độ; bản ghi tiền không được kiêm vai trò biên nhận kho.

### 6.6. Các nhánh ngoại lệ độc lập

- **Thùng K-HCM không còn khả dụng trước E2:** theo chính sách chốt toàn đơn, không xác nhận thành công. Phần giữ tại K-HN đã tạo phải được giải phóng đúng một lần; nếu đề nghị đổi thành lon rời hoặc giao thiếu thì khách phải chấp nhận bản điều kiện mới. Không lấy 5 lon còn lại ở K-HN để tuyên bố đã đủ một thùng khác.
- **Khách sửa hai thùng thành hai lon nhưng dùng lại R-SANG-01:** phát hiện xung đột nội dung. Không đổi đơn gốc và không trả kết quả cũ như thể hai nội dung tương đương; khách cần một lần xác nhận mới theo quy trình sửa giỏ.
- **Quy cách hiện tại chuyển từ 12 sang 10 sau E5:** tra hệ số 12 và phân bổ giá của L1 khi xét trả. Quy cách mới chỉ ảnh hưởng giao dịch mới có hiệu lực tương ứng.
- **Một lon đã được dành trong E6 nhưng có yêu cầu khác mã:** kiểm tra phần lượng đang xét trả/hoàn, không chấp nhận thêm cùng lon chỉ vì khoản hoàn E8 chưa thành công. Nếu nhận diện phần vật lý chưa đủ rõ, đưa vào xử lý xung đột thay vì tự cộng hai quyền hoàn.

## 7. Tiêu chí nghiệm thu theo lượng, quy cách và tiền

### AC1. Chuyển số lượng bán sang lượng cơ sở chính xác

**Given** dòng mua 2 thùng 12 và dòng mua 3 lon cùng nguồn cơ sở, **When** khách xác nhận lần mua, **Then** tổng nghĩa vụ cơ sở là 27 lon; hồ sơ vẫn giữ riêng `2 thùng × 12` và `3 lon × 1`, không chỉ giữ một tổng không có nguồn gốc.

### AC2. Chào bán lẻ và thùng không được có hai tồn ảo độc lập

**Given** chỉ còn 12 lon chung và được phép mở thùng, một yêu cầu mua thùng cùng một yêu cầu mua lẻ tranh nguồn, **When** kết quả giữ có hiệu lực, **Then** tổng giữ hợp lệ không vượt 12 lon. Nếu thùng được dành trước, yêu cầu lẻ không lấy từ thùng đó; nếu nguồn đã mở và giữ một lon trước, không báo thùng nguyên còn sẵn.

### AC3. Đủ tổng lượng chưa đủ điều kiện giao nguyên thùng

**Given** K1 có 6 lon rời và K2 có 6 lon rời, không có thùng niêm phong và không cho tái đóng, **When** khách mua 1 thùng nguyên 12 lon, **Then** không xác nhận giữ thành công dù tổng cộng 12 lon. Phương án giao khác, nếu có, phải hiển thị rõ và được chấp nhận trước khi tạo cam kết mới.

### AC4. Gửi lại không nhân lượng hoặc tiền

**Given** R-SANG-01 đã được tiếp nhận cho giỏ 27 lon và cùng điều kiện giá, **When** khách gửi lại nguyên nội dung vì mất phản hồi, **Then** quay về giao dịch gốc, không giữ thêm 27 lon, không tạo thêm đơn và không khởi tạo khoản thu mới. Cùng mã nhưng đổi đơn vị/hệ số/nội dung phải có kết quả xung đột rõ.

### AC5. Chuyển giữ sang giao không làm giảm khả dụng hai lần

**Given** K-HN đã giữ 15 lon của đơn và còn khả dụng 5 lon, **When** kho giao đúng 15 lon đã giữ, **Then** tồn vật lý giảm 15 và phân bổ giữ của đơn kết thúc; khả dụng vẫn là 5 nếu các yếu tố khác không đổi. Bản tin xuất kho lặp không xuất thêm lần nữa.

### AC6. Hậu mãi dùng giá và hệ số gốc

**Given** L1 đã giao 24 lon từ 2 thùng 12 với tiền hàng 194.400 đồng và chính sách cho trả lẻ, **When** chấp nhận trả 3 lon, **Then** tiền hàng được hoàn là 24.300 đồng. Đổi chào bán hiện tại thành thùng 10 hoặc đổi giá lẻ không làm thay kết quả của L1.

### AC7. Không hoàn vượt phần lượng đang còn quyền

**Given** một yêu cầu đã dành 3 lon và 24.300 đồng của L1 để xử lý trả/hoàn, **When** yêu cầu khác đòi cùng phần hàng trong lúc khoản hoàn chưa hoàn tất, **Then** phần đang dành được tính vào kiểm soát. Không tạo thêm nghĩa vụ cho cùng quyền trả chỉ vì tổng tiền đã hoàn thành vẫn bằng 0.

### AC8. Kiểm nhận hàng trả không đồng nghĩa hoàn tiền hoặc khôi phục thùng

**Given** nhận 4 lon trả, chỉ 3 lon đạt chất lượng, **When** ghi nhận kết quả kiểm nhận, **Then** vật lý tăng 4, cách ly tăng 1, khả dụng tăng 3 lon rời theo dữ kiện; không tăng một thùng và không chuyển khoản hoàn sang đã thành công. Khi dịch vụ hoàn xác nhận sau đó, không nhập lại hàng lần nữa.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa |
|---|---|---|
| Lưu số lượng mà thiếu đơn vị và hệ số | Không biết “2” là hai lon hay 24 lon; giao và giữ sai lượng | Gắn đơn vị bán, lượng bán, hệ số đã chốt và lượng cơ sở với từng dòng |
| Tạo tồn thùng và tồn lon từ cùng hàng nhưng không có quy tắc loại trừ | Cùng 12 lon được hứa qua hai chào bán | Chọn mô hình nguồn rõ; nếu tách nguồn, dùng nghiệp vụ chuyển đổi có giảm/tăng đối ứng |
| Dùng phép chia tổng khả dụng cho 12 để báo số thùng nguyên | Bán thùng từ lon rời hoặc từ lượng nằm rải rác nhiều kho | Kiểm tra riêng điều kiện đóng gói, kho và nguồn có thể giao |
| Cộng giữ thùng rồi trừ thêm lượng tương đương khi xuất | Khả dụng giảm hai lần, cửa hàng báo hết hàng giả | Mô tả chuyển trạng thái của cùng phân bổ, đối soát trước và sau sự kiện |
| Coi giá thùng bằng giá lẻ nhân hệ số | Bỏ qua giá quy cách, ưu đãi và điều kiện tài khoản | Tách quy đổi lượng khỏi bảng giá, nêu rõ điều kiện áp dụng từng dòng |
| Đổi hệ số hiện tại rồi dùng tính lại mọi đơn cũ | Mất nghĩa vụ hàng và sai quyền hoàn khi thùng 12 thành thùng 10 | Giữ quy cách có phiên bản và bản chốt dòng gốc; thay đổi mới có hiệu lực riêng |
| Hoàn lon trả từ dòng thùng bằng giá lẻ hôm nay | Hoàn vượt hoặc thiếu khoản khách thực trả | Dùng phân bổ tiền đã chốt, chính sách trả lẻ và quy tắc làm tròn có tổng khớp |
| Chỉ kiểm tra lượng đã hoàn, bỏ lượng đang xét | Hai yêu cầu khác mã có thể hoàn chồng cùng phần hàng | Dành quyền trên lượng và tiền khi tiếp nhận xử lý, phục hồi có kiểm soát nếu yêu cầu kết thúc không thành công |
| Nhận hàng trả là tăng bán được và tạo lại thùng ngay | Bán hàng lỗi hoặc hứa thùng nguyên từ lon rời | Tách tiếp nhận, kiểm nhận, tình trạng đóng gói, khả dụng và kết quả hoàn tiền |

## Bài thực hành

### Bài 1. Quy đổi nguồn nhưng vẫn giữ quy cách giao

Kho A có 36 chai vật lý: 12 chai đang giữ cho đơn khác, 6 chai cách ly; 18 chai khả dụng gồm một thùng niêm phong 12 chai và 6 chai rời. Kho B có 8 chai rời khả dụng, không có thùng nguyên. Cửa hàng không cho mở hoặc tái đóng thùng trong ca này. Khách muốn mua 2 thùng 12 và 2 chai lẻ, theo chính sách chốt toàn giỏ.

Hãy lập lượng cơ sở từng dòng; xác định giỏ có được chấp nhận không; giải thích vì sao phép cộng khả dụng toàn hệ thống chưa đủ trả lời; nêu một phương án sửa giỏ có thể giao ngay nhưng phải được khách xác nhận. Không chuyển thùng thành chai rời ngầm và không giả định có điều chuyển kho.

### Bài 2. Cùng mặt hàng, khác căn cứ tiền hoàn

Cửa hàng bán một hộp 6 giá 114.000 đồng và hai chiếc lẻ giá 22.000 đồng/chiếc. Hai dòng được giảm 10% tiền hàng, không có trần; phí giao 16.000 đồng không được giảm. Đơn đã thu đủ và giao đủ. Theo chính sách đã chốt, được trả một phần chiếc bên trong hộp, không tính lại ưu đãi và không hoàn phí giao của ca này. Khách được chấp nhận trả 2 chiếc từ dòng hộp và 1 chiếc từ dòng lẻ.

Hãy lập bảng tiền sau giảm từng dòng, tính tổng ban đầu, khoản hoàn mỗi dòng và tiền thu ròng khi hoàn xong. Nêu dữ liệu phải còn giữ nếu cửa hàng đang thay quy cách mới thành hộp 5. Nếu kho chỉ kiểm nhận 2 trong 3 chiếc trả là đạt chất lượng, cần phân biệt kết quả tồn với kết quả tiền như thế nào?

### Bài 3. Đặc tả giữ thùng cuối và kết quả đến muộn

Còn đúng một thùng niêm phong 12 chai, không có chai rời. Cửa hàng cho mở thùng để bán lẻ nhưng không cho tái đóng để bán như thùng nguyên. A yêu cầu mua 1 thùng bằng mã R-A; B yêu cầu độc lập mua 1 chai bằng mã R-B. Chính sách chỉ thu sau khi giữ đủ; giữ có hạn; một sự kiện mở thùng và các lượng giữ phát sinh phải được đối chiếu cùng nhau.

Hãy mô tả hai nhánh hợp lệ tùy bên thắng quyền dùng nguồn; viết ba bất biến về lượng, tình trạng đóng gói và khoản thu. Trong nhánh A giữ trước nhưng giữ đã hết hạn, sau đó B mở thùng và mua thành công 1 chai, hãy nêu kết quả cần có khi xác nhận thu của A đến muộn và khi R-A được gửi lại. Không tự lấy lại chai của B và không giả định mọi kết quả tiền muộn đều có thể hủy tức thời.

### Bài 4. Bàn giao quy cách cũ khi hàng trả và tiền hoàn lệch tiến độ

Một kho quản lý nước táo bằng chai. Trước đơn O-44 có 42 chai vật lý, 6 chai đang giữ cho đơn khác và 6 chai cách ly; hai tập này không chồng nhau. Phần khả dụng gồm hai thùng niêm phong, mỗi thùng 12 chai, và 6 chai rời. Không mở hoặc tái đóng thùng trong ca này.

O-44 mua L1 là 1 thùng 12 giá 120.000 đồng và L2 là 4 chai lẻ giá 12.000 đồng/chai. Cả hai dòng được giảm 10% tiền hàng, không có trần; phí giao 18.000 đồng không giảm. Đơn đã giữ đủ, thu đủ, giao đủ; lượng giữ của chính O-44 đã kết thúc khi xuất kho. Các lượng giữ cho đơn khác và cách ly ban đầu không đổi. Chính sách đã chốt cho phép trả lẻ từ thùng, không tính lại ưu đãi, không hoàn phí giao.

Sau đó, cửa hàng mở chào bán thùng 10 chai cho lần mua mới nhưng còn giữ thông tin thùng 12 của O-44. Khách được duyệt trả 2 chai thuộc L1 và 1 chai thuộc L2; đã nhận cả 3 chai, trong đó 2 chai đạt chất lượng và 1 chai chuyển cách ly. Cả ba chai đều được duyệt hoàn theo dữ kiện, không phụ thuộc kết quả bán lại. Khoản hoàn của L1 đã thành công; khoản hoàn của L2 đang xử lý, chưa có kết quả cuối. Một yêu cầu khác mã đòi hoàn lại đúng chai L2 ấy vừa được gửi đến. Không có biến động nào khác.

Hãy bàn giao: (a) bảng lượng gốc, lượng còn ở khách và căn cứ hệ số của từng dòng; (b) bảng tiền đã thu, nghĩa vụ hoàn, đã hoàn, còn chờ và thu ròng tại thời điểm quan sát; (c) lượng vật lý, cách ly, đang giữ và khả dụng của kho sau giao rồi sau nhận trả, tách thùng nguyên với chai rời; (d) ba tiêu chí Given–When–Then về đổi quy cách, yêu cầu chồng quyền và tin hoàn lặp. Không dùng quy cách 10 để sửa nghĩa vụ lịch sử và không giả định khoản đang xử lý đã thất bại.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Hai thùng cần 24 chai ở quy cách nguyên thùng; hai chai lẻ cần 2 chai rời, tổng nghĩa vụ 26 chai. Khả dụng toàn hệ thống cũng là `18 + 8 = 26`, nhưng chỉ có một thùng nguyên 12 chai. Giỏ không được chấp nhận theo chính sách chốt toàn giỏ. Một phương án có thể giao là 1 thùng nguyên và 2 chai lẻ; cửa hàng có đủ nguồn cho phương án ấy, nhưng phải tính lại giá/ưu đãi/phí theo điều kiện thực tế và cho khách xác nhận. Không tự đổi thùng thứ hai thành 12 chai rời: quy cách đã khác và lượng rời khả dụng chỉ có 14 chai trước khi phục vụ các phần khác.

**Bài 2:**

| Dòng | Trước giảm | Giảm | Tiền hàng thực trả | Phân bổ một chiếc |
|---|---:|---:|---:|---:|
| 1 hộp 6 | 114.000 | 11.400 | 102.600 | 17.100 |
| 2 chiếc lẻ | 44.000 | 4.400 | 39.600 | 19.800 |

Tổng đã thu là `102.600 + 39.600 + 16.000 = 158.200 đồng`. Hoàn dòng hộp là `2 × 17.100 = 34.200`; hoàn dòng lẻ là `19.800`; tổng nghĩa vụ hoàn **54.000 đồng**. Khi hoàn hoàn tất, tiền thu ròng còn **104.200 đồng**, kiểm lại bằng `4 × 17.100 + 1 × 19.800 + 16.000`. Hộp 5 mới không thay hệ số 6, lượng giao gốc và căn cứ phân bổ của dòng cũ. Kho nhận 3 chiếc không chứng minh cả 3 bán lại được: theo dữ kiện chỉ 2 đạt chất lượng, phần còn lại tiếp tục theo tình trạng không khả dụng phù hợp. Việc hoàn thành 54.000 đồng cần bằng chứng tiền riêng; không tăng tồn lần nữa khi nhận thông báo hoàn.

**Bài 3:** Nếu A dành thùng trước, giữ 12 chai trong thùng cho A, B không được mở hoặc lấy 1 chai từ nguồn đã dành. Nếu B được mở và giữ 1 chai trước, 11 chai còn lại là hàng rời; A không thể được hứa 1 thùng nguyên dù sản phẩm vẫn còn hàng. Ba bất biến: tổng giữ/đã giao có hiệu lực không vượt nguồn theo thời điểm; cùng một thùng không vừa còn nguyên cho A vừa đã mở cho B; mỗi giao dịch chỉ được thu theo quyền giữ và nội dung đã chấp nhận, gửi lại không sinh khoản thu mới.

Trong nhánh tiền A đến muộn, giữ A đã kết thúc và B đã mua 1 chai. Không phục hồi một thùng niêm phong cho A từ 11 chai rời, không lấy hàng B và không báo giao thành công chỉ vì có tiền. Phải ghi nhận đúng khoản thu đã xảy ra, xác minh khả năng đáp ứng và xử lý nghĩa vụ tiền theo chính sách thất bại/hoàn hoặc phương án khác được khách chấp nhận. Nếu chưa có kết quả hoàn cuối thì theo dõi khoản mở. R-A gửi lại phải tra giao dịch gốc và trạng thái hiện tại của nó, không tái giữ 12 chai, không tạo đơn hoặc thu lần nữa. Tin hết hạn, mở thùng, thu hay hoàn lặp đều phải được đối chiếu để không nhân tác động.

**Bài 4:** Dòng L1 vẫn có lượng bán gốc 1 thùng, hệ số 12, tương đương giao 12 chai; đã trả 2 nên khách giữ 10. Dòng L2 vẫn có lượng bán gốc 4 chai, hệ số 1; đã trả 1 nên khách giữ 3. Không đổi lượng đặt của L1 thành một phần thùng 10 hoặc sửa hệ số để khớp hàng còn ở khách.

| Thành phần | Tiền hàng sau giảm | Căn cứ một chai | Nghĩa vụ hoàn được duyệt | Đã hoàn thành | Còn đang xử lý |
|---|---:|---:|---:|---:|---:|
| L1: 1 thùng 12 | 108.000 | 9.000 | 2 × 9.000 = 18.000 | 18.000 | 0 |
| L2: 4 chai lẻ | 43.200 | 10.800 | 1 × 10.800 = 10.800 | 0 | 10.800 |
| **Tổng tiền hàng** | **151.200** | | **28.800** | **18.000** | **10.800** |

Đã thu ban đầu **169.200 đồng** gồm 151.200 tiền hàng và 18.000 phí giao. Tại thời điểm quan sát, thu ròng theo giao dịch đã hoàn thành là `169.200 − 18.000 = 151.200 đồng`, vẫn còn nghĩa vụ 10.800 đồng. Nếu khoản còn chờ sau đó thành công, thu ròng mới còn **140.400 đồng**, khớp `10 × 9.000 + 3 × 10.800 + 18.000`. Con số sau cùng không được dùng như số tiền đã hoàn ở thời điểm hiện tại.

| Điểm đối soát kho | Vật lý | Giữ đơn khác | Cách ly | Khả dụng | Cấu phần khả dụng |
|---|---:|---:|---:|---:|---|
| Trước O-44 | 42 | 6 | 6 | 30 | 2 thùng 12 và 6 chai rời |
| Sau xuất đủ O-44 | 26 | 6 | 6 | 14 | 1 thùng 12 và 2 chai rời |
| Sau nhận và kiểm 3 chai trả | 29 | 6 | 7 | 16 | 1 thùng 12 và 4 chai rời |

Xuất hàng làm vật lý giảm 16, đồng thời kết thúc giữ của O-44, không tiếp tục trừ thêm 16 khỏi khả dụng. Nhận trả làm vật lý tăng 3 nhưng cách ly tăng 1, nên chỉ thêm 2 chai rời khả dụng. Thùng 12 còn lại không tự trở thành thùng 10 vì chào bán mới; cần nghiệp vụ xử lý quy cách riêng nếu cửa hàng muốn chuyển đổi nguồn ấy.

Ba tiêu chí mẫu:

1. **Given** O-44 đã chốt L1 theo thùng 12 và chào bán mới dùng thùng 10, **When** xét trả 2 chai của L1, **Then** vẫn tra lượng giao 12 và mức 9.000 đồng/chai đã phân bổ; nghĩa vụ hoàn là 18.000 đồng, không tính theo giá hoặc hệ số hiện tại.
2. **Given** quyền trả đúng 1 chai của L2 đã được dành cho khoản 10.800 đồng đang xử lý, **When** nhận yêu cầu khác mã cho cùng chai, **Then** phát hiện phần quyền chồng nhau, không tạo thêm nghĩa vụ hoàn. Nếu cần xác minh, giữ hồ sơ xung đột có liên kết với yêu cầu gốc, không tự coi yêu cầu mới là trả chai khác.
3. **Given** kho đã nhận đủ 3 chai và khoản L1 đã hoàn thành, **When** nhận lại tin hoàn L1 hoặc nhận kết quả cuối hợp lệ cho khoản L2, **Then** mỗi giao dịch tiền chỉ có một tác động; kho không nhận thêm chai lần nữa. Với L2, chỉ sau bằng chứng thành công mới chuyển 10.800 đồng từ chờ sang đã hoàn; thu ròng khi đó là 140.400 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một hàng bán theo chiếc và theo thùng có thể dùng chung nguồn tồn nhưng không nên bị gộp thành một dòng thương mại duy nhất?
2. Hệ số “12 chai/thùng” có chứng minh giá thùng phải bằng 12 lần giá chai lẻ không? Nó có tự chứng minh khách được trả từng chai không?
3. Nếu toàn hệ thống có 24 chai khả dụng nhưng nằm ở nhiều kho và đều là chai rời, có thể hứa giao hai thùng nguyên niêm phong không? Cần kiểm chứng thêm điều gì?
4. Tại sao đổi cách hiển thị 2 thùng thành 24 chai tương đương khác với sửa lựa chọn mua thành 24 chai lẻ?
5. Vì sao lượng và tiền đang dành cho yêu cầu trả/hoàn chưa có kết quả cuối vẫn phải được tính vào giới hạn quyền còn lại?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Nguồn chung bảo vệ tổng hàng, dòng riêng bảo vệ điều kiện bán.** Hai cách bán có thể dùng cùng hàng vật lý nên phải tránh giữ trùng; nhưng giá, bước mua, đóng gói và chính sách hậu mãi có thể khác. Giữ dòng gốc giúp giải thích một chai trả lại thuộc mức tiền và quy cách nào.
2. **Không cho cả hai kết luận.** Hệ số chỉ nối lượng bán với lượng cơ sở. Giá thùng có thể theo bảng giá riêng, còn quyền trả lẻ phải do chính sách đã được chấp nhận quy định; quy đổi lượng không tự tạo quyền thương mại mới.
3. **Chưa thể hứa.** Phải có nguồn đáp ứng điều kiện nguyên niêm phong, đủ lượng tại kho có thể giao và phân bổ chưa bị người khác chiếm. Phép cộng 24 chai không tạo ra hai thùng thực tế; nếu được phép tái đóng hoặc đổi phương án giao thì vẫn phải kiểm tra quy trình và sự chấp nhận tương ứng.
4. **Đổi hiển thị không đổi cam kết; sửa lựa chọn có thể đổi cam kết.** Ở trường hợp đầu vẫn là hai thùng theo cùng giá và điều kiện. Ở trường hợp sau phải kiểm tra lại giá lẻ, ưu đãi và nguồn hàng rời, không giữ nguyên ngầm mọi kết quả cũ chỉ vì lượng cơ sở đều bằng 24.
5. **Chưa hoàn thành không có nghĩa quyền ấy chưa được sử dụng để xử lý.** Nếu yêu cầu thứ hai được dùng lại toàn bộ phần đang dành, hai tác vụ có thể cùng hoàn cho một chai khi kết quả về. Phải quản lý phần lượng/tiền đã dành cùng các trạng thái kết thúc, chỉ giải phóng quyền khi có căn cứ và không tạo tác động lặp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng có đơn vị bán, lượng bán, hệ số đã chốt và lượng tồn cơ sở đối chiếu được.
- [ ] Quy cách thùng nêu rõ số đơn vị, biến thể và điều kiện nguyên niêm phong hoặc khả năng tái đóng.
- [ ] Chọn rõ mô hình nguồn dùng chung hay nguồn đóng sẵn riêng, không tạo hai tồn ảo từ cùng hàng vật lý.
- [ ] Khả dụng được tính theo kho và tình trạng bằng các tập lượng không chồng nhau.
- [ ] Giữ bán lẻ và giữ thùng cạnh tranh cùng nguồn, không vượt lượng hoặc dùng cùng một thùng ở hai tình trạng đồng thời.
- [ ] Sự kiện giữ, hết hạn, chuyển giữ sang giao và chuyển đổi đóng gói có nhận diện để gửi lại không nhân lượng.
- [ ] Giá thùng, giá lẻ, ngưỡng ưu đãi và bước mua ghi đúng đơn vị, không suy một điều kiện từ điều kiện khác.
- [ ] Thay quy cách mới không ghi đè hệ số, lượng giao hoặc giá phân bổ của đơn cũ.
- [ ] Tiền hoàn bám dòng và phần lượng được duyệt; quy tắc làm tròn bảo đảm tổng khớp và không vượt tiền thực trả theo chính sách.
- [ ] Giới hạn quyền trả/hoàn tính cả phần đang xử lý, có nhánh cho yêu cầu khác mã nhưng chồng cùng phần hàng.
- [ ] Kiểm nhận hàng trả, bán lại chai rời, khôi phục thùng và hoàn tiền có bằng chứng riêng; không tự coi một kết quả thay cho các kết quả còn lại.

## 8. Ghi nhớ khi bàn giao yêu cầu

Một đặc tả bán lẻ và bán theo thùng phải trả lời đồng thời: khách mua quy cách nào, lượng cơ sở tương ứng bao nhiêu, nguồn vật lý nào đáp ứng được và tiền của dòng đó hình thành thế nào. Chỉ có công thức nhân 12 chưa đủ; chỉ có giá theo thùng cũng chưa đủ để bảo đảm có thùng thật.

Khi đọc một hồ sơ giao dịch, cần nối được lượng bán gốc qua hệ số đã chốt đến lượng giữ, lượng giao, phần nhận trả và lượng có thể bán lại. Ở chiều tiền, cần nối riêng giá/ưu đãi đã phân bổ đến nghĩa vụ hoàn, khoản đang xử lý và khoản hoàn thành. Hai chuỗi có liên quan nhưng không thay thế bằng chứng của nhau. Giữ được cả hai giúp xử lý chiếc cuối, thay đổi quy cách và yêu cầu gửi lại mà không làm mất hàng, mất quyền lợi hay hoàn trùng.

## Tài liệu tham khảo

1. [Odoo 19.0 — Units of measure](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/uom.html). Tra cứu quan hệ giữa đơn vị bán/mua và đơn vị theo dõi tồn, cùng việc quy đổi lượng trên chứng từ. Đây là ví dụ triển khai chính thức; chính sách giữ nguồn, niêm phong và hiệu lực lịch sử của cửa hàng vẫn phải được đặc tả riêng.
2. [Shopify Help Center — Displaying unit prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/unit-pricing). Tra cứu giá trên đơn vị đo để so sánh các quy cách đóng gói. Dùng để phân biệt giá tham chiếu hiển thị với đơn vị khách thực sự mua và lượng kho phải đáp ứng, không coi hiển thị giá đơn vị là cơ chế quy đổi tồn.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn phần, hoàn một phần và lựa chọn nhập lại tồn. Đối chiếu việc tách kết quả hoàn tiền khỏi quyết định khôi phục hàng có thể bán; các giả định trả lẻ và không hoàn phí giao trong bài là chính sách riêng của tình huống học tập.
