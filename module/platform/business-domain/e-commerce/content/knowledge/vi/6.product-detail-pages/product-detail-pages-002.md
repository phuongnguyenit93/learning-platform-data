# Mô tả giá hiển thị, khoảng giá và giá theo biến thể

> Trọng tâm là làm cho mỗi con số trên trang sản phẩm trả lời được khách đang xem giá của mặt hàng nào, trong điều kiện nào và cho bao nhiêu hàng. Nguyên tắc cốt lõi: giá tham khảo, khoảng giá của các lựa chọn và số tiền khách đã chấp nhận trên dòng đơn là ba căn cứ khác nhau; không dùng con số rẻ nhất trên trang để thay cho giá của biến thể khách thực sự mua.

## Mục tiêu học tập

- Phân biệt giá đại diện, khoảng giá, giá biến thể được chọn và tổng số tiền của một lần mua.
- Đặc tả tập biến thể, thời điểm và ngữ cảnh làm căn cứ tính giá thấp nhất hoặc cao nhất.
- Xác định lúc phải tính lại giá, quyền dùng ưu đãi và khoản phí khi khách thay đổi lựa chọn.
- Viết tiêu chí nghiệm thu cho giá cũ trên trình duyệt, biến thể cuối hết hàng và yêu cầu chốt bị gửi lại.
- Tính tiền thực trả và tiền hoàn của từng đơn vị từ bản phân bổ ưu đãi đã được chấp nhận.

## 1. Một con số giá phải gắn với một lời giải thích

Trang thông tin bán hàng thường đồng thời có giá lớn dưới tên sản phẩm, giá bên cạnh lựa chọn màu/cỡ, giá cũ gạch ngang, thông tin mã giảm, giá khi mua nhiều và phí giao ước tính. Chỉ đặt tất cả các con số lên giao diện không đủ để chứng minh khách có thể hiểu đúng số tiền của mình.

BA cần lập hợp đồng ý nghĩa cho từng loại giá. Hợp đồng đó tối thiểu xác định: đối tượng được định giá; đơn vị bán; ngữ cảnh áp dụng; khoản đã bao gồm; điều kiện chưa được đáp ứng; điểm phải xác nhận lại. Không dùng một tên trường chung như `price` để che đi những khác biệt này trong đặc tả.

| Giá hoặc số tiền | Đang trả lời câu hỏi nào? | Chưa được suy ra |
|---|---|---|
| Giá đại diện của sản phẩm | Có một cách mua nào trong phạm vi công bố bắt đầu ở mức này không? | Mọi màu/cỡ đều có giá đó |
| Khoảng giá | Các lựa chọn thuộc tập đã xác định có mức thấp nhất và cao nhất bao nhiêu? | Khách chắc chắn mua được mọi mức nằm giữa hai đầu |
| Giá của biến thể được chọn | Mặt hàng cụ thể này có đơn giá nào trong ngữ cảnh hiện tại? | Tổng cuối đã gồm mọi phí, ưu đãi theo giỏ hoặc điều chỉnh lượng |
| Giá sau ưu đãi đủ điều kiện | Nếu thỏa điều kiện đã nêu, phần hàng sẽ còn bao nhiêu? | Khách hiện tại chắc chắn đủ quyền dùng mã |
| Tiền hàng của dòng giỏ | Đơn giá và lượng đang chọn tạo thành khoản nào? | Hàng đã được giữ, đơn đã được chấp nhận |
| Tổng phải trả | Bản tính của toàn bộ giao dịch yêu cầu khách trả bao nhiêu? | Đã thu tiền hoặc đã hoàn tất giao hàng |
| Giá và phân bổ trên dòng đơn | Khách đã mua mặt hàng nào với căn cứ tiền nào? | Đây là giá bán hiện tại của danh mục |

**Ví dụ đơn giản:** trang áo hiển thị “Từ 200.000 đồng/chiếc”. Khách chọn áo đen cỡ M có đơn giá 240.000 đồng. Con số chính phải chuyển sang giá của lựa chọn này hoặc tách rõ “Giá lựa chọn: 240.000 đồng/chiếc”; không giữ 200.000 đồng ở vị trí khiến khách tưởng mình được mua áo đen với mức thấp nhất.

Điều cần kiểm chứng không phải độ lớn chữ hay màu sắc, mà là quan hệ giữa lựa chọn và lời giải thích về giá. Cách trình bày cụ thể có thể khác nhau; kết quả nghiệp vụ vẫn phải cho phép khách xác định được giá áp dụng cho mình trước khi chấp nhận.

### 1.1. Tách đơn giá khỏi đơn vị và số lượng

“200.000 đồng” chưa đầy đủ nếu không biết đó là giá một chiếc, một hộp hai chiếc hay một bộ có nhiều thành phần. Khi đơn vị bán thay đổi, cả đơn giá hiển thị và lượng hàng sẽ được cam kết phải được giải thích lại.

- Bán một chiếc: ghi rõ đơn vị chiếc và lượng chọn.
- Bán một hộp: giá chính của hộp không được bị thay bằng giá quy đổi một chiếc mà không có nhãn.
- Bán theo khối lượng: cần phân biệt đơn giá theo kg với tiền ước tính cho lượng khách yêu cầu; lượng cân thực tế có thể cần một bản xác nhận cuối theo chính sách.
- Bộ tự chọn: chưa đủ cấu hình thì mức “từ” chỉ có giá trị nếu có một cấu hình hợp lệ thực sự đạt mức đó và các điều kiện được nêu rõ.

Các loại hàng cân hay bộ ghép có thể cần quy tắc riêng sâu hơn. Trong bài này, ví dụ chính dùng đơn vị chiếc, lượng nguyên và giá đã bao gồm các khoản thuế áp dụng trong giả định; không có chuyển đổi ngoại tệ hay phụ phí khác ngoài phí giao đã công bố.

### 1.2. Không gộp giá tham khảo với tiền đã thu

Khách xem 240.000 đồng trên trang, thêm vào giỏ rồi đóng trình duyệt chưa tạo một khoản thu. Ngay cả khi giỏ có tổng tiền, trạng thái tiền vẫn phải theo dõi riêng. Một thông báo “Giá đã cập nhật” không có ý nghĩa là “Đã thu thêm”.

Ngược lại, khi đã có giao dịch được chấp nhận và thu tiền theo giá cũ, việc danh mục đổi giá không tự cho phép hệ thống sửa số đã thu hoặc tiền được hoàn. Hai phía của ranh giới chấp nhận phải được đặc tả riêng.

## 2. Tính giá đại diện và khoảng giá từ đúng tập lựa chọn

Khoảng giá không nên được định nghĩa mơ hồ là lấy nhỏ nhất và lớn nhất trong mọi dòng dữ liệu mang cùng mã sản phẩm. Một sản phẩm có thể chứa biến thể chưa mở bán, biến thể đã dừng, mức giá riêng cho doanh nghiệp hoặc giá thuộc một đơn vị tiền khác. Trộn các tập đó tạo ra khoảng có vẻ chính xác về số học nhưng không có ý nghĩa với người đang xem.

### 2.1. Xác định tập đủ điều kiện trước khi lấy hai đầu

Với mỗi vùng giá đại diện, BA phải chốt ít nhất các yếu tố sau:

| Yếu tố | Câu hỏi phải có câu trả lời | Ví dụ quyết định trong bài |
|---|---|---|
| Phạm vi sản phẩm | Chỉ các biến thể của sản phẩm nào? | Áo cơ bản P-AO, không cộng sản phẩm tương tự |
| Kênh và nhà bán | Đang xem chào bán của ai? | Cửa hàng Mộc trên kênh bán lẻ trực tuyến |
| Tiền tệ và đơn vị | Có thể so sánh các giá không? | Đồng Việt Nam, cho một chiếc |
| Quyền giá của khách | Giá công khai hay bảng giá dành riêng? | Giá công khai; không dùng giá hợp đồng doanh nghiệp |
| Trạng thái bán | Có tính lựa chọn chưa mở hoặc đã dừng không? | Không tính lựa chọn chưa mở bán |
| Khả năng đáp ứng | Có tính lựa chọn đang hết hàng không? | Trong ví dụ chỉ tính biến thể còn có thể nhận mua lúc tra cứu |
| Thời điểm | Áp dụng bản giá nào? | Bản giá có hiệu lực tại thời điểm trả kết quả |
| Ưu đãi | Giá đã trừ ưu đãi nào? | Chưa trừ mã theo tổng giỏ; chỉ công bố riêng điều kiện mã |

Quyết định về việc đưa biến thể hết hàng vào khoảng giá phải được nêu thành chính sách cụ thể. Nếu cửa hàng chọn trình bày khoảng giá của toàn bộ bộ sưu tập, kể cả lựa chọn tạm hết, phải ghi nhãn phù hợp và thể hiện rõ khả dụng từng lựa chọn. Không trộn hai cách giữa danh sách tìm kiếm và trang chi tiết khiến khách không tìm được mức đã quảng bá.

Trong ví dụ của bài, tập tính khoảng là **biến thể đang mở bán và còn có thể nhận mua ở thời điểm tra cứu**, theo cùng bảng giá công khai. Đây là giả định nghiệp vụ, không phải mặc định bắt buộc của mọi nền tảng.

### 2.2. Một mức “từ” phải có lựa chọn đạt được

Nếu trang ghi “Từ 180.000 đồng” nhưng lựa chọn duy nhất giá 180.000 đồng chưa mở bán, con số đó không thuộc tập đã chọn ở trên. Không sửa lỗi bằng cách để khách chọn xong mới báo không mua được; phải sửa nguồn tính hoặc cách diễn giải giá đại diện.

BA cần mô tả được đường đi từ mức thấp nhất tới lựa chọn tương ứng: màu/cỡ hoặc cấu hình nào, bảng giá nào, thời hạn nào, có điều kiện lượng mua hay không. Một giá chỉ tồn tại trong dữ liệu lịch sử hoặc yêu cầu quyền khách không có không phải giá bắt đầu hợp lệ cho ngữ cảnh hiện tại.

### 2.3. Ba kết quả biên của tập giá

1. **Không có lựa chọn đủ điều kiện:** không hiển thị khoảng rỗng, giá 0 hoặc giá thấp nhất còn lưu từ lần trước như một lời mời mua hiện tại. Hiển thị trạng thái chưa có lựa chọn mua được và vẫn cho phép xem thông tin theo chính sách.
2. **Chỉ có một mức giá:** có thể hiển thị một giá duy nhất thay vì “200.000–200.000 đồng”. Vẫn phải ghi đơn vị và xác định biến thể trước khi nhận đơn.
3. **Có nhiều mức giá:** hiển thị khoảng hoặc mức “từ” theo thiết kế đã chọn; khi khách chọn cụ thể thì dùng giá của lựa chọn, không nội suy giữa hai đầu.

Khoảng 200.000–240.000 đồng không chứng minh tồn tại biến thể giá 210.000 đồng. Hai đầu chỉ là phép tổng hợp trên một tập rời rạc. Đặc tả và kiểm thử cần đọc danh sách lựa chọn thực tế, không phát sinh giá cho cấu hình chưa được định nghĩa.

### 2.4. Khoảng của tập đã lọc khác khoảng của toàn sản phẩm

Nếu khách lọc màu trắng, hệ thống có thể hiển thị khoảng của các cỡ màu trắng. Nếu vẫn giữ khoảng toàn sản phẩm, phải bảo đảm nhãn không khiến khách hiểu đó là khoảng của tập đã lọc. Điều kiện lọc là một phần ngữ cảnh giá, không chỉ một thao tác trang trí.

Ví dụ: trắng M giá 200.000, trắng L giá 220.000, đen M giá 240.000. Khoảng toàn sản phẩm đang mua được là 200.000–240.000. Sau khi lọc màu trắng, khoảng theo chính sách lọc là 200.000–220.000. Chọn trắng L cho giá cụ thể 220.000; hệ thống không tự chọn cỡ M chỉ để giữ giá thấp nhất.

## 3. Hiển thị giá của đúng biến thể và đúng ngữ cảnh

Lựa chọn biến thể là quyết định mua một mặt hàng cụ thể. Kết quả giá nên đi cùng định danh lựa chọn, đơn vị bán, ngữ cảnh và hiệu lực của bản tính. Nếu những thành phần này đến không cùng lúc, trang có thể ghép ảnh của cỡ L với giá cỡ M hoặc hiển thị khả dụng mới với giá cũ.

### 3.1. Mô tả một bộ kết quả lựa chọn nhất quán

Một bộ kết quả hiển thị cần cho người đọc đối chiếu được:

- Đúng tổ hợp màu/cỡ hoặc cấu hình hợp lệ.
- Đúng chào bán và bảng giá của người đang mua.
- Đơn giá cho đơn vị được bán, không phải đơn giá quy đổi khác.
- Khoản giảm trực tiếp đã có hiệu lực, nếu thực sự áp dụng.
- Những ưu đãi còn phụ thuộc khách, giỏ hoặc cách trả tiền.
- Thông tin phí đã có căn cứ và khoản chưa thể xác định.
- Khả năng chọn lượng và trạng thái có thể tiếp tục đặt.

Không yêu cầu một cấu trúc cơ sở dữ liệu cụ thể. Yêu cầu nghiệp vụ là các thông tin phải cùng mô tả một lựa chọn, và việc chuyển lựa chọn không để người mua nhầm giá áp dụng.

### 3.2. Chưa chọn đủ thì không tạo một lựa chọn ngầm

Nếu sản phẩm cần chọn cả màu và cỡ, mới chọn màu đen chưa xác định được mặt hàng bán. Trang có thể hiển thị khoảng của các cỡ đen mua được, nhưng không được coi khách đã chọn cỡ rẻ nhất. Nếu hệ thống tự chọn một biến thể mặc định, lựa chọn đó phải thực sự được thể hiện và có thể kiểm chứng, không chỉ ẩn trong yêu cầu thêm giỏ.

Cùng một sản phẩm có thể có cỡ chưa được cung ứng. Chọn tổ hợp không tồn tại phải trả lý do đúng, không tự ghép các thuộc tính rồi lấy giá thấp nhất của sản phẩm để nhận đơn.

### 3.3. Thay đổi lượng có thể đổi giá, nhưng phải theo chính sách

Giá 200.000 đồng/chiếc cho lượng 1 không tự chứng minh lượng 10 vẫn cùng giá hoặc được giảm. Nếu có bậc lượng, đặc tả phải xác định:

| Quy tắc cần chốt | Ví dụ nội dung đủ rõ |
|---|---|
| Phạm vi xét lượng | Tổng chiếc của cùng biến thể hay cộng cả các cỡ thuộc sản phẩm |
| Cách áp bậc | Khi đạt bậc thì toàn dòng đổi đơn giá, hay chỉ phần lượng vượt bậc |
| Bước và lượng tối thiểu | Được mua 7 chiếc hay phải theo hộp 6 chiếc |
| Khả năng cộng ưu đãi | Có được dùng thêm mã giảm toàn giỏ không |
| Khi trả một phần | Có tính lại bậc của phần giữ lại không, theo chính sách đã chốt |

Không đưa mức dành cho 100 chiếc lên làm giá chính cho người đang chọn 1 chiếc mà không ghi điều kiện. Nếu cần so sánh, ghi rõ “Giá khi mua từ 100 chiếc” và giữ riêng giá của lượng hiện tại.

### 3.4. Phản hồi cũ không được thắng lựa chọn mới

Khách chọn trắng M rồi nhanh chóng đổi sang đen M. Kết quả tính trắng M về chậm sau kết quả đen M không được ghi đè giá 240.000 bằng 200.000. Tiêu chí cần mô tả theo lựa chọn còn hiệu lực, không dựa vào giả định phản hồi mạng luôn theo đúng thứ tự thao tác.

Khi đang đợi giá của lựa chọn mới, trang không được tiếp tục dùng giá cũ như đã được xác nhận cho lựa chọn đó. Có thể thể hiện đang tính, tạm khóa hành động cần giá chính xác hoặc dùng cách khác phù hợp; đầu ra bắt buộc là không gửi một yêu cầu chốt có mặt hàng và căn cứ tiền mâu thuẫn.

## 4. Giảm giá, giá so sánh và tổng phải trả phải được tách đúng

### 4.1. Giá giảm trực tiếp khác giá kỳ vọng sau mã

Một biến thể có đơn giá công khai 240.000 đồng; mã giảm chỉ dùng khi giỏ đủ 500.000 đồng. Trang có thể công bố ưu đãi và điều kiện, nhưng không mặc nhiên ghi 216.000 đồng là giá của người đang mua một chiếc nếu họ chưa đủ ngưỡng.

Cụm “Giá sau mã” phải trả lời được mã nào, khách nào đủ quyền, giỏ nào đủ điều kiện, trần nào và thứ tự áp dụng nào. Không dùng một mức giảm tối đa cho mọi biến thể rồi để phần khác tự giải thích sau khi khách đã đặt.

### 4.2. Không áp phần trăm hai lần và không nhân trần theo dòng

Nếu chính sách là giảm 10% toàn giỏ, trần 60.000 đồng một lần, việc hiển thị từng biến thể không biến ưu đãi thành trần 60.000 cho mỗi biến thể. Khi giỏ thay đổi, phải tính lại trên đúng phạm vi và phân bổ một khoản giảm hợp lệ xuống các dòng.

Giá trên trang chi tiết có thể chưa biết phần giảm phân bổ cuối vì chưa biết toàn giỏ. Điều đó không phải lỗi nếu trang thể hiện đúng tính có điều kiện. Lỗi xảy ra khi trang coi một phép tính giả định như căn cứ đã chốt cho đơn thực tế.

### 4.3. Giá gạch ngang và tỷ lệ giảm cần cùng căn cứ so sánh

Nếu hiển thị giá tham chiếu và giá bán, hai số phải cùng mặt hàng, đơn vị, tiền tệ và điều kiện so sánh đã được xác nhận. Không lấy giá cao của cỡ L làm giá tham chiếu cho cỡ M để tạo tỷ lệ giảm lớn. Không suy ra quy tắc pháp lý cụ thể từ bố cục giá; việc công bố giá tham chiếu phải được cửa hàng rà soát theo bối cảnh áp dụng.

Trong đặc tả, nếu chưa có căn cứ so sánh được phê duyệt thì không tự điền giá gạch ngang. Một nhãn “khuyến mãi” không thay cho dữ kiện chứng minh mức trước và mức sau thực sự nói về cùng lựa chọn.

### 4.4. Giá hàng không phải tổng thanh toán

Bản tính nên tách các thành phần có ý nghĩa:

1. Tiền hàng theo từng dòng và lượng.
2. Giảm trực tiếp hoặc ưu đãi phân bổ.
3. Phí giao, phí dịch vụ hoặc thành phần khác theo chính sách thực tế.
4. Tổng phải trả trong bản tính đã cho khách chấp nhận.

Nếu chưa có địa chỉ nên chưa xác định được phí giao, phải thể hiện trạng thái đó thay vì dùng 0 như một khoản phí đã được miễn. Khi đã xác định phí, phải nối nó với đúng phương án nhận và bản giỏ. Thay địa chỉ hoặc chọn nhận tại điểm có thể làm bản tính thay đổi mà không làm giá đơn vị hàng thay đổi.

## 5. Từ giá hiển thị đến cam kết đơn và quyền được hoàn

Một bản hiển thị còn mới không phải là giữ hàng. Một bản giá đã chấp nhận cũng không tự chứng minh tiền đã thu. BA phải nối những cổng quyết định này nhưng không gộp chúng làm một trạng thái.

```mermaid
flowchart TD
    A["Khách mở trang sản phẩm"] --> B["Xác định ngữ cảnh và tập biến thể mua được"]
    B --> C["Hiển thị một giá hoặc khoảng có nhãn"]
    C --> D["Khách chọn đủ biến thể và lượng"]
    D --> E["Tính giá lựa chọn và điều kiện ưu đãi"]
    E --> F["Tạo bản giỏ cùng phí đã có căn cứ"]
    F --> G{"Điều kiện còn đúng khi chốt?"}
    G -->|Không| H["Báo thay đổi và xin xác nhận lại"]
    H --> D
    G -->|Có| I["Giữ hàng đúng biến thể và chấp nhận giao dịch"]
    I --> J["Theo dõi kết quả thu tiền riêng"]
    J --> K["Giao theo dòng và phần lượng"]
    K --> L["Tính quyền hoàn từ bản chốt gốc khi phát sinh trả"]
```

### 5.1. Chọn một chính sách giá có thể nghiệm thu

Có hệ thống giữ giá trong một thời hạn; có hệ thống kiểm tra lại ở thời điểm chốt. Bài học không bắt buộc một lựa chọn. Tuy nhiên, không được vừa mô tả “giá được giữ” vừa âm thầm đổi giá ở cổng đặt mà không định nghĩa điều kiện hết hiệu lực và sự chấp nhận mới.

Trong ví dụ chính, trang và giỏ cung cấp giá tại lúc tính; **chưa bảo đảm giá đến khi đơn được chấp nhận**. Khi khách chốt, hệ thống kiểm tra lại giá, ưu đãi và lượng. Nếu số phải trả tăng hoặc phạm vi mua thay đổi, khách phải thấy bản mới và xác nhận trước khi tạo cam kết theo bản đó.

### 5.2. Chiếc cuối và giá thấp nhất còn hiệu lực

Khi biến thể giá thấp nhất hết chiếc cuối, tập tính khoảng có thể thay đổi. Kết quả xem trang trước đó vẫn là bằng chứng khách từng được cung cấp thông tin gì, không phải quyền giữ chiếc cuối cho họ.

Nếu khách đã chọn biến thể đó trong giỏ nhưng chưa được giữ hàng, lúc chốt có thể nhận kết quả không đáp ứng. Không âm thầm đổi sang cỡ khác hoặc biến thể giá cao hơn. Nếu khách muốn lựa chọn thay thế, đó phải là một bản lựa chọn và bản tính được xác nhận lại.

Nếu hàng đã được giữ hợp lệ cho một yêu cầu trước đó, yêu cầu gửi lại của chính giao dịch không được tính như một người mua mới để tự từ chối vì tồn khả dụng hiện tại đã về 0. Cần nhận diện giao dịch gốc và trả tiến độ hoặc kết quả của nó.

### 5.3. Giá đổi sau mua không sửa lịch sử

Sau khi chấp nhận, dòng đơn cần giữ đủ căn cứ về biến thể, đơn vị, đơn giá, ưu đãi được phân bổ và chính sách liên quan. Khi trả một đơn vị, phải xác định phần lượng còn có thể trả và phần tiền còn có thể hoàn, kể cả lượng hoặc tiền đang dành cho các yêu cầu đã được tiếp nhận nhưng chưa hoàn tất.

Không tính hoàn bằng giá thấp nhất hiện tại của sản phẩm. Không tính hoàn bằng giá niêm yết hiện tại của biến thể nếu khách đã mua với ưu đãi. Không tăng khả dụng tồn chỉ vì đã hoàn tiền khi hàng trả chưa đủ điều kiện nhập lại.

## 6. Ví dụ hoàn chỉnh: áo ba mức giá, ưu đãi có trần và trả một phần

### 6.1. Bối cảnh và dữ kiện giả định

Cửa hàng Mộc bán sản phẩm P-AO. Giá dưới đây là đồng Việt Nam cho một chiếc, đã bao gồm các khoản thuế của ví dụ. Không có khoản thuế bổ sung. Mọi biến thể trong bảng dùng cùng một đơn vị bán.

| Biến thể | Màu/cỡ | Giá công khai | Trạng thái tại lúc tra cứu | Được tính vào khoảng trong ví dụ? |
|---|---|---:|---|---|
| V-WM | Trắng/M | 200.000 | Mở bán, có 3 chiếc khả dụng | Có |
| V-WL | Trắng/L | 220.000 | Mở bán, có 2 chiếc khả dụng | Có |
| V-BM | Đen/M | 240.000 | Mở bán, còn đúng 1 chiếc khả dụng | Có |
| V-BL | Đen/L | 260.000 | Mở bán nhưng hết hàng, không nhận đặt trước | Không |
| V-LIM | Xanh/M | 180.000 | Chưa mở bán | Không |

Các chính sách của tình huống:

- Khoảng giá chỉ tính các biến thể mở bán và đang có khả năng nhận mua theo bảng giá công khai.
- Mã MO10 giảm 10% tiền hàng khi tiền hàng từ 500.000 đồng; trần giảm 60.000 đồng cho cả giao dịch; mọi biến thể trong giỏ ví dụ đều đủ điều kiện.
- Không cộng MO10 với ưu đãi khác. Phí giao không nằm trong nền xét ngưỡng và tính giảm.
- Khoản giảm được phân bổ theo tỷ lệ tiền hàng trước giảm của từng dòng. Trong dữ kiện này các số phân bổ chia hết đến đồng, không cần xử lý phần dư.
- Phí giao của giỏ chính là 30.000 đồng. Đơn chỉ được chấp nhận nếu giữ được toàn bộ lượng đã chọn.
- Chỉ ghi nhận đã thu khi có kết quả thanh toán thành công được xác minh cho giao dịch gốc.
- Khi chấp nhận trả một phần, không tính lại quyền ưu đãi của hàng giữ lại; hoàn tiền hàng theo phân bổ gốc. Phí giao đã thực hiện không được hoàn trong nhánh trả một chiếc của ví dụ.
- Mã yêu cầu đặt hàng gắn đúng khách và nội dung đã xác nhận; gửi lại cùng mã và cùng nội dung không sinh cam kết mới.

### 6.2. Các màn giá khách phải đọc được

| Trạng thái lựa chọn | Kết quả giá cần thể hiện | Lý do |
|---|---|---|
| Chưa chọn màu/cỡ | 200.000–240.000 đồng/chiếc | Tập đủ điều kiện gồm V-WM, V-WL, V-BM |
| Chọn màu trắng, chưa chọn cỡ | 200.000–220.000 đồng/chiếc nếu trang dùng khoảng theo bộ lọc | Hai cỡ trắng thuộc tập hiện tại |
| Chọn trắng/L | Giá lựa chọn 220.000 đồng/chiếc | Đã xác định V-WL |
| Chọn đen/M | Giá lựa chọn 240.000 đồng/chiếc | Đã xác định V-BM; không dùng mức từ 200.000 |
| Chọn đen/L | Không nhận mua, nêu rõ hết hàng theo tình huống | Giá danh mục 260.000 không chứng minh có lượng đáp ứng |
| Nhìn ưu đãi MO10 khi chưa có giỏ đủ ngưỡng | Nêu điều kiện từ 500.000, giảm 10%, trần 60.000 | Chưa có căn cứ công bố giá sau mã cho lần mua cụ thể |

Mức 180.000 không xuất hiện trong khoảng vì V-LIM chưa mở bán. Mức 260.000 không nằm trong khoảng mua được của ví dụ vì V-BL đang hết hàng. Nếu cửa hàng thay đổi chính sách phạm vi khoảng, phải đổi cả nhãn và ca kiểm thử, không chỉ đổi phép lấy giá.

### 6.3. Bản tính của giỏ chính

Khách chọn 2 chiếc V-WM và 1 chiếc V-BM. Đây là một giao dịch độc lập, không cộng với các nhánh ngoại lệ ở dưới.

| Dòng | Lượng | Đơn giá | Trước giảm | Giảm MO10 phân bổ | Tiền hàng khách trả |
|---|---:|---:|---:|---:|---:|
| L1: V-WM | 2 | 200.000 | 400.000 | 37.500 | 362.500 |
| L2: V-BM | 1 | 240.000 | 240.000 | 22.500 | 217.500 |
| **Tổng hàng** | **3** | | **640.000** | **60.000** | **580.000** |

Kiểm tra mức giảm: 10% × 640.000 = 64.000 đồng, vượt trần nên chỉ giảm **60.000 đồng**. Tỷ lệ phân bổ cho L1 là 400.000/640.000; phần giảm L1 bằng 60.000 × 400.000/640.000 = **37.500 đồng**. L2 nhận **22.500 đồng**; tổng hai phần đúng 60.000 đồng.

Mỗi chiếc V-WM có tiền hàng thực trả **181.250 đồng**. Tổng phải trả của đơn là 580.000 + 30.000 phí giao = **610.000 đồng**. Trang sản phẩm không được suy giá V-BM sau MO10 là 216.000 trong giỏ này: giảm 10% đã bị giới hạn ở cấp giao dịch, nên phần thực trả của L2 là **217.500 đồng**.

### 6.4. Nhật ký đầu-cuối và đầu ra bàn giao

| Mốc | Bằng chứng hoặc hành động | Kết quả hàng, giá và tiền cần có |
|---|---|---|
| E1 | Khách mở P-AO | Thấy khoảng 200.000–240.000 cùng đơn vị và điều kiện MO10 |
| E2 | Chọn V-BM | Thấy 240.000 cho đúng đen/M; biết còn khả dụng không đồng nghĩa đã giữ |
| E3 | Giỏ có L1 và L2 như bảng 6.3 | Có bản tính 610.000, giảm 60.000 được phân bổ; khách xác nhận nội dung này |
| E4 | Gửi yêu cầu R-MOC-01 | Kiểm tra điều kiện còn đúng và giữ đúng 2 V-WM, 1 V-BM; không lấy V-BL thay cho V-BM |
| E5 | Chấp nhận O-MOC-01 | Lưu căn cứ giá và phân bổ gắn đúng bản yêu cầu; đơn được chấp nhận nhưng tiền chưa tự coi đã thu |
| E6 | Nhận kết quả thu thành công 610.000 | Đối chiếu giao dịch thu gốc; thông báo lặp không tạo thêm khoản thu |
| E7 | Giao đủ ba chiếc | Ghi lượng đã giao theo L1/L2; không sửa giá vì danh mục hiện tại đã đổi |
| E8 | Khách được chấp nhận trả 1 chiếc V-WM | Dành đúng phần lượng 1 của L1 cho yêu cầu trả; tính quyền hoàn 181.250 đồng |
| E9 | Gửi hoàn tiền | Ghi đang xử lý cho 181.250; chưa thông báo khách đã nhận tiền |
| E10 | Có xác nhận hoàn thành hợp lệ | Đã hoàn 181.250 một lần; gửi lại cùng yêu cầu trả kết quả cũ |

Đối soát sau E10:

- Tổng đã thu: **610.000 đồng**.
- Tổng đã hoàn thành công: **181.250 đồng**.
- Tiền thu ròng: **428.750 đồng**.
- Kiểm tra bằng thành phần còn lại: 181.250 cho chiếc trắng giữ lại + 217.500 cho chiếc đen + 30.000 phí giao = **428.750 đồng**.
- L1 đã giao 2, đã chấp nhận trả 1; quyền xét trả chiếc còn lại được quản lý riêng theo chính sách, không tự chặn mọi yêu cầu tiếp theo của L1.

Bộ bàn giao phù hợp cho bài này gồm bảng phạm vi khoảng giá, bảng giá theo biến thể, điều kiện MO10, bản tính đã phân bổ, nhật ký sự kiện và các tiêu chí nghiệm thu. Chỉ gửi ảnh chụp con số 610.000 không đủ vì người kiểm thử không biết cách con số đó hình thành.

### 6.5. Vì sao chọn các quyết định trên?

1. **Khoảng dùng tập mua được của đúng ngữ cảnh:** người xem có thể tìm được lựa chọn tạo ra mức thấp nhất tại lúc tính; không quảng bá lựa chọn chưa mở.
2. **Giá biến thể thay thế giá đại diện khi đã chọn đủ:** loại bỏ việc dùng 200.000 cho V-BM thực tế giá 240.000.
3. **Ưu đãi theo giỏ được tính một lần và phân bổ:** trần 60.000 không bị nhân theo dòng và tiền hoàn có căn cứ cho từng chiếc.
4. **Bản chốt không chạy theo danh mục hiện tại:** quyền hoàn của giao dịch cũ vẫn giải thích được dù cửa hàng đổi giá hoặc dừng biến thể.
5. **Tách quyền hoàn khỏi kết quả hoàn:** mất phản hồi không dẫn đến thông báo sai hoặc hoàn trùng; phần lượng đang xử lý vẫn được tính vào giới hạn.

### 6.6. Các nhánh ngoại lệ độc lập

| Nhánh | Dữ kiện thay đổi | Kết quả đúng |
|---|---|---|
| A: chiếc đen cuối đã thuộc người khác | V-BM không còn giữ được trước khi chấp nhận R-MOC-01 | Không tự đổi sang V-BL hoặc bỏ L2 rồi thu 610.000; theo chính sách toàn giỏ, xử lý thất bại và nhả phần giữ cần hoàn tác |
| B: khách bỏ L2 trước khi chốt | Giỏ chỉ còn 2 V-WM, tiền hàng 400.000 | Không đủ ngưỡng MO10; tổng mới là 400.000 + 30.000 = 430.000; phải trình bày bản mới để khách xác nhận |
| C: V-WM tăng giá trước khi chấp nhận | Đơn giá mới 210.000; L2 vẫn 240.000 | Tiền hàng 660.000; giảm vẫn bị trần 60.000; phí giao 30.000; tổng mới 630.000; không thu theo bản 610.000 rồi tự thu thêm 20.000 |
| D: đổi giá sau khi đơn đã chấp nhận | V-WM hiện tại 210.000 nhưng đơn gốc giữ giá 200.000 và phân bổ cũ | Trả một V-WM của O-MOC-01 vẫn xét theo 181.250 trong nhánh chính; không dùng đơn giá mới hoặc khoảng mới để tính hoàn |
| E: phản hồi đặt bị mất | R-MOC-01 đã được tiếp nhận, khách gửi lại đúng nội dung | Trả giao dịch/tiến độ gốc; không giữ thêm ba chiếc và không tạo thu thứ hai. Cùng mã nhưng đổi lượng phải được phát hiện xung đột |

Với nhánh A, nếu có khoản tiền đang chờ xác minh hoặc đã thu do diễn tiến tích hợp, phải theo dõi nó bằng giao dịch gốc và xử lý nghĩa vụ tương ứng. Không ghi “thất bại” rồi quên khoản tiền; cũng không suy kết quả thu chỉ từ việc trang xác nhận bị lỗi.

## 7. Tiêu chí nghiệm thu trọng yếu

### AC1 — Khoảng giá chỉ lấy từ tập đã công bố

**Given** bảng biến thể và chính sách ở mục 6.1, **When** khách chưa chọn biến thể, **Then** khoảng mua được là 200.000–240.000 đồng/chiếc; không có 180.000 hoặc 260.000 trong khoảng này. Có thể truy ngược hai đầu về V-WM và V-BM tại thời điểm tính.

### AC2 — Giá cụ thể theo lựa chọn hiện tại

**Given** khách đang xem khoảng toàn sản phẩm, **When** chọn đủ đen/M, **Then** giá lựa chọn là 240.000 đồng/chiếc. Một phản hồi về trắng/M đến sau không được ghi đè thành 200.000 trong khi lựa chọn vẫn là đen/M.

### AC3 — Không suy tổ hợp hoặc giữ ngầm

**Given** khách chỉ chọn màu đen mà chưa chọn cỡ, **When** bấm tiếp tục hành động cần xác định mặt hàng, **Then** hệ thống yêu cầu hoặc thể hiện rõ lựa chọn đầy đủ theo thiết kế; không tự gửi V-BM như thể khách đã chọn. Lượt xem giá không tự giữ chiếc cuối.

### AC4 — Mã có trần được tính và phân bổ đúng

**Given** giỏ L1/L2 ở bảng 6.3 và khách đủ quyền dùng MO10, **When** tính bản chốt, **Then** giảm toàn giỏ là 60.000, phân bổ L1 37.500 và L2 22.500; tổng cuối 610.000. Không áp giảm 60.000 hai lần hoặc hiển thị L2 sau mã thành 216.000 như kết quả của giỏ này.

### AC5 — Thay đổi trước chốt cần xác nhận lại

**Given** khách đã xem bản 610.000 nhưng V-WM tăng lên 210.000 trước khi chấp nhận, **When** yêu cầu được kiểm tra lại, **Then** cung cấp bản 630.000 và lý do thay đổi; không chấp nhận hoặc thu theo bản mới khi chưa có xác nhận phù hợp. Giá gốc hiển thị trên trang không bị dùng như bằng chứng khách đồng ý số mới.

### AC6 — Tranh chiếc cuối không đổi biến thể để che thiếu

**Given** V-BM chỉ còn một chiếc và hai khách gửi yêu cầu độc lập, **When** xử lý giữ hàng, **Then** tổng lượng giữ hợp lệ của V-BM không vượt 1; bên không đáp ứng nhận kết quả rõ. Không thay bằng đen/L, cộng tồn của trắng/M hoặc cam kết cùng một chiếc cho cả hai.

### AC7 — Gửi lại nối về cam kết cũ

**Given** R-MOC-01 đã tạo một giao dịch gốc, **When** gửi lại cùng mã và cùng nội dung, **Then** trả kết quả hoặc tiến độ của giao dịch đó, không tạo đơn/giữ/thu mới. Nếu cùng mã nhưng nội dung thay đổi, xử lý xung đột thay vì sửa âm thầm dòng đã chốt.

### AC8 — Hoàn theo phân bổ gốc và phần lượng còn quyền

**Given** O-MOC-01 đã thu 610.000, đã giao đủ và được chấp nhận trả 1 V-WM theo chính sách ví dụ, **When** tính và thực hiện hoàn, **Then** quyền hoàn là 181.250, không phải 200.000 hay giá bán hiện tại. Phần lượng và tiền của yêu cầu đang xử lý được giữ trong giới hạn; gửi lại không hoàn thêm lần thứ hai.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Lấy mọi bản giá trong danh mục để tính “từ” | Giá của biến thể chưa mở hoặc khách không đủ quyền được quảng bá như mua được | Chốt tập biến thể, kênh, bảng giá, đơn vị, tiền tệ và thời điểm trước khi lấy hai đầu |
| Giữ giá thấp nhất sau khi khách chọn biến thể đắt hơn | Giỏ và trang nói hai số cho cùng lựa chọn | Tách vùng đại diện và giá lựa chọn; kiểm phản hồi cũ không thắng lựa chọn mới |
| Hiển thị giá một chiếc như giá một hộp | Khách hiểu sai lượng nhận và tổng tiền | Gắn đơn vị bán với giá; đặt giá quy đổi ở vùng được ghi nhãn riêng |
| Dùng giá sau mã mà bỏ ngưỡng hoặc trần | Khách không đủ điều kiện vẫn kỳ vọng một mức không tồn tại | Nêu ưu đãi có điều kiện; chỉ xác nhận giá sau ưu đãi khi đã tính đúng ngữ cảnh |
| Áp trần giảm của toàn giỏ cho từng dòng | Giảm vượt chính sách và sai tiền hoàn | Tính một khoản giảm theo phạm vi, rồi phân bổ xuống dòng và đơn vị |
| Coi còn hàng trên trang là đã giữ | Hai khách cùng được hứa biến thể cuối | Xác định cổng giữ và chấp nhận; không dùng kết quả đọc giá/khả dụng thay quyền phân bổ |
| Tính hoàn bằng giá niêm yết hoặc khoảng giá hiện tại | Hoàn vượt hoặc thiếu tiền hàng khách thực trả | Truy bản chốt và ưu đãi phân bổ của đúng dòng, tính cả phần đang xử lý |
| Dùng giá 0 khi chưa xác định phí | Khách tưởng được miễn phí và phản đối số tăng ở bước cuối | Phân biệt chưa biết với bằng 0; chỉ chốt phí khi có đủ căn cứ và xác nhận |

## Bài thực hành

### Bài 1 — Tìm tập giá đại diện

Một sản phẩm có ba cỡ cùng đơn vị chiếc và cùng giá công khai bằng đồng Việt Nam. Cỡ S giá 150.000 đang mở, còn 2 chiếc; cỡ M giá 170.000 đang mở nhưng hết hàng và không nhận đặt trước; cỡ L giá 190.000 đang mở, còn 1 chiếc. Một cỡ thử nghiệm giá 130.000 chưa mở bán. Chính sách chỉ đưa biến thể mua được tại lúc tra cứu vào khoảng.

Hãy xác định khoảng ban đầu, giá khi chọn L và khoảng sau khi chiếc L cuối được giữ hợp lệ cho một khách khác. Nêu lý do không được lấy 130.000 làm giá “từ”, và phân biệt việc khoảng mới chỉ còn một mức với giá của một đơn đã được chấp nhận trước đó.

### Bài 2 — Giá sau mã có trần và hoàn từng đơn vị

Giỏ gồm 3 chiếc X giá 120.000/chiếc và 1 chiếc Y giá 240.000. Mã giảm 10% tiền hàng khi từ 500.000, trần 45.000 cho cả giao dịch. Mọi dòng đủ điều kiện; không có ưu đãi khác; phí giao 25.000 không nằm trong nền tính giảm. Phân bổ giảm theo tỷ lệ tiền hàng trước giảm. Đơn đã chốt, thu và giao đủ. Chính sách cho trả một chiếc X, không tính lại ưu đãi phần giữ và không hoàn phí giao của ca này.

Hãy tính mức giảm toàn giỏ, phân bổ theo dòng, tiền hàng mỗi X, tổng phải trả, tiền hoàn một X và tiền thu ròng sau hoàn thành. Giải thích vì sao giá 108.000 cho X tính bằng giảm 10% riêng chưa phải kết quả của giỏ đã cho.

### Bài 3 — Viết kết quả cho phản hồi cũ và chiếc cuối

Trang có V-A giá 300.000 và V-B giá 360.000; mỗi biến thể là một chiếc khác nhau. V-A còn đúng 1 chiếc, V-B còn 4 chiếc. Khách K chọn V-A, rồi chuyển sang V-B trước khi phản hồi giá V-A về. Khách T độc lập giữ thành công chiếc V-A cuối. K chốt V-B với mã R-K và bị mất phản hồi; hệ thống đã tiếp nhận R-K nhưng đề chưa cho biết kết quả thu tiền.

Hãy viết ba tiêu chí Given–When–Then cho: phản hồi giá V-A về sau; K quay lại xem V-A; K gửi lại R-K cùng nội dung. Nêu tối thiểu hai kết luận không được tự suy từ dữ kiện, gồm một kết luận về tồn và một kết luận về tiền. Không đổi V-A thành V-B để giả lập cùng một chiếc.

### Bài 4 — Bàn giao khoảng giá mới khi đơn cũ còn khoản hoàn chờ

Đây là ca độc lập với ví dụ Mộc và ba bài trên. Cửa hàng bán cốc theo chiếc, giá đã gồm các khoản thuế của ca. Tại T0, các biến thể cùng bảng giá công khai gồm S giá 120.000 đồng còn 2 chiếc; M giá 180.000 đồng còn 1 chiếc; L giá 220.000 đồng nhưng hết hàng, không nhận đặt trước; X giá 80.000 đồng chưa mở bán. Khoảng giá chỉ gồm lựa chọn mở bán và mua được lúc tra cứu.

Khách chốt O-4 với 2 S và 1 M. Mã C10 giảm 10% tiền hàng khi từ 300.000 đồng, trần 35.000 đồng cho cả giỏ; mọi dòng đủ điều kiện, không cộng ưu đãi khác. Phân bổ giảm theo tỷ lệ tiền trước giảm; phí giao 25.000 đồng không thuộc nền giảm. Đơn đã được chấp nhận, thu đủ và giao đủ. Khi trả một chiếc, không tính lại ưu đãi phần giữ lại và không hoàn phí giao của nhánh này.

Tại T1, cửa hàng đã nhập bổ sung hàng: S còn 3 chiếc giá mới 135.000, M còn 2 chiếc giá mới 195.000, L còn 1 chiếc giá 220.000; X vẫn chưa mở. Một chiếc S của O-4 đã được chấp nhận trả với mã R-4; khoản hoàn đang xử lý, chưa có xác nhận thành công. Một thông báo mới có mã tiếp nhận khác lại đề nghị trả đúng chiếc S đã thuộc R-4, không phải chiếc S còn lại. Giả định cửa hàng có bằng chứng xác định hai đề nghị cùng phần lượng; không suy điều đó chỉ từ việc chúng cùng SKU.

Hãy bàn giao: (a) khoảng và giá khi chọn M tại T0/T1, cùng tổng một giỏ mua mới 2 S + 1 M tại T1 nếu dùng C10 và phí giao không đổi; (b) bảng phân bổ và tiền hoàn của đơn O-4; (c) tổng đã thu, tổng hoàn thành công, tiền thu ròng hiện tại và số dự kiến còn lại nếu R-4 hoàn thành; (d) ba tiêu chí Given–When–Then về phản hồi giá cũ, xử lý đề nghị chồng phần lượng và bản chốt cũ sau đổi giá. Nêu rõ phần lượng đang dành cho R-4 và không tự khóa quyền xét trả chiếc S còn lại.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Tập ban đầu gồm S và L nên khoảng là **150.000–190.000 đồng/chiếc**. Chọn L cho giá 190.000, không phải mức thấp nhất 150.000. Khi L không còn khả dụng theo chính sách, chỉ S còn trong tập; có thể hiển thị **150.000 đồng/chiếc** cùng trạng thái lựa chọn thích hợp. Cỡ thử nghiệm chưa mở không thuộc tập, nên giá 130.000 không chứng minh có thể mua trong ngữ cảnh này. Việc tập hiện tại thay đổi không sửa giá hoặc phân bổ của một giao dịch đã được chấp nhận trước đó; phải truy đúng bản chốt của giao dịch ấy.

**Bài 2:** Tiền X trước giảm là 360.000, Y là 240.000, tổng **600.000 đồng**. Giảm 10% tính ra 60.000 nhưng bị trần còn **45.000**. X nhận 45.000 × 360.000/600.000 = **27.000**, Y nhận **18.000**. Tiền hàng X còn 333.000 cho 3 chiếc, tức **111.000 đồng/chiếc**; Y còn 222.000. Tổng phải trả **580.000 đồng** = 333.000 + 222.000 + 25.000. Hoàn 1 X là **111.000**, tiền thu ròng **469.000 đồng** = 2 × 111.000 + 222.000 + 25.000. Giá 108.000 lấy 10% riêng bỏ qua tác động của trần toàn giỏ, nên không phải tiền đã phân bổ thực sự cho X trong giao dịch này.

**Bài 3:** Có thể viết các tiêu chí sau:

1. **Given** lựa chọn đang có hiệu lực là V-B, **When** phản hồi giá V-A về chậm, **Then** không ghi 300.000 thành giá áp dụng cho V-B; thông tin hiển thị và yêu cầu chốt tiếp tục gắn đúng V-B hoặc ở trạng thái chờ xác minh phù hợp.
2. **Given** T đã giữ hợp lệ chiếc V-A cuối và không có lượng khác của V-A, **When** K quay lại chọn V-A để tạo một giao dịch mới, **Then** không hứa giữ được chiếc đó; thể hiện không đáp ứng tại thời điểm kiểm tra, không lấy 4 chiếc V-B bù vào tồn V-A.
3. **Given** R-K đã được tiếp nhận cho nội dung mua V-B, **When** K gửi lại cùng mã và nội dung, **Then** nối về giao dịch/kết quả của R-K, không giữ hoặc thu thêm. Nếu đang xử lý thì trả tiến độ của giao dịch gốc, không tự tạo giao dịch thứ hai.

Không được kết luận K có một giữ chỗ V-A chỉ vì từng chọn nó trên trang. Cũng không được kết luận đã thu, chưa thu hay thu thất bại cho R-K vì đề chỉ nêu mất phản hồi và đã tiếp nhận; phải kiểm kết quả tiền của giao dịch gốc. Việc T giữ V-A không chứng minh giao dịch V-B của K đã thất bại.

**Bài 4:** Tại T0, tập gồm S/M nên khoảng là **120.000–180.000 đồng/chiếc**, chọn M cho giá **180.000**. Tại T1, tập có S/M/L nên khoảng là **135.000–220.000 đồng/chiếc**, chọn M cho giá **195.000**. X chưa mở không tạo mức bắt đầu 80.000; L chỉ được đưa vào tập T1 khi đã mua được. Giỏ mua mới tại T1 có tiền hàng 2 × 135.000 + 195.000 = 465.000, giảm bị trần còn 35.000, cộng phí giao 25.000 nên tổng **455.000 đồng**; khách phải chấp nhận bản này trước cam kết mới, không sửa O-4 thành số đó.

| Phần của O-4 tại bản chốt T0 | Trước giảm | Giảm phân bổ | Tiền hàng đã chốt |
|---|---:|---:|---:|
| L1: 2 S | 240.000 | 20.000 | 220.000, tức 110.000 mỗi chiếc |
| L2: 1 M | 180.000 | 15.000 | 165.000 |
| Tổng hàng | 420.000 | 35.000 | 385.000 |
| Phí giao | 25.000 | 0 | 25.000 |

Giảm tính ra 42.000 nhưng trần là 35.000; phân bổ 35.000 × 240.000/420.000 = 20.000 cho L1, phần còn lại 15.000 cho L2. Vì vậy, quyền hoàn chiếc S đã được chấp nhận là **110.000 đồng**, không phải giá mới 135.000 hoặc giá trước giảm 120.000.

Tại thời điểm đang xử lý R-4: đã thu **410.000 đồng**; hoàn thành công **0**; tiền thu ròng **410.000 đồng**; nghĩa vụ hoàn đang mở **110.000 đồng**. Nếu hoàn thành đúng R-4, tiền thu ròng còn **300.000 đồng** = 110.000 chiếc S giữ lại + 165.000 chiếc M + 25.000 phí giao. Không ghi 300.000 là tiền thu ròng hiện tại trước bằng chứng hoàn thành. L1 đã giao 2 chiếc, đang dành 1 chiếc cho trả R-4; đề nghị mới về chính chiếc đó không được dành thêm 1 chiếc hoặc tạo thêm nghĩa vụ hoàn. Chiếc S khác vẫn được xét riêng theo điều kiện trả và giới hạn còn lại, không bị khóa toàn dòng chỉ vì R-4 chưa xong.

Ba tiêu chí có thể bàn giao:

1. **Given** lựa chọn hiện tại là M tại T1, **When** phản hồi cũ về giá S tại T0 đến muộn, **Then** không hiển thị 120.000 như giá M hoặc dùng nó để chốt M; giá lựa chọn phải gắn đúng M và ngữ cảnh còn hiệu lực.
2. **Given** R-4 đã dành chiếc S xác định và nghĩa vụ hoàn 110.000 đang mở, **When** tiếp nhận mã khác nhưng cùng phần lượng, **Then** nhận diện quan hệ với hồ sơ đang xử lý và không tạo khoản hoàn thứ hai; việc kiểm soát chồng phần lượng không dựa riêng vào mã gửi lại. Không suy khoản tiền đã hoàn từ việc hồ sơ được tiếp nhận.
3. **Given** O-4 đã được chấp nhận tại T0, **When** danh mục/khả dụng đổi tại T1 và phát sinh hậu mãi O-4, **Then** giữ căn cứ 110.000 cho chiếc S trong bản chốt gốc; không tính theo khoảng mới hoặc tự áp lại C10 lên phần hàng giữ lại.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết hai đầu của khoảng giá chưa đủ để kết luận một mức ở giữa có biến thể mua được?
2. Khi chỉ còn một mức trong tập đủ điều kiện, có thể hiển thị một giá duy nhất nhưng vẫn phải kiểm tra gì trước lúc nhận đơn?
3. Giá giảm trực tiếp và giá kỳ vọng sau mã theo tổng giỏ khác nhau ở căn cứ xác nhận nào?
4. Vì sao lựa chọn màu/cỡ mới và kết quả giá về chậm phải được đối chiếu cùng ngữ cảnh, thay vì dùng kết quả đến cuối?
5. Khi đơn đã chấp nhận, khoảng giá hiện tại giảm xuống thì hệ thống có được dùng mức mới để tự tính lại tiền hoàn của dòng cũ không? Cần truy những dữ kiện nào?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Khoảng chỉ tổng hợp một tập giá rời rạc.** Nếu tập có 120.000 và 180.000 thì không chứng minh có lựa chọn 150.000. Cần nối mức giá với biến thể, trạng thái bán và ngữ cảnh thật; không nội suy thành lời mời mua.
2. **Vẫn xác định đúng mặt hàng, lượng, ngữ cảnh và điều kiện lúc chốt.** Một giá duy nhất chỉ nói các lựa chọn trong tập đang có cùng mức, không chứng minh khách đã chọn đủ thuộc tính hoặc hàng đã được giữ. Cần kiểm tra giá/ưu đãi/phí còn hiệu lực và khả năng đáp ứng theo chính sách.
3. **Giá giảm trực tiếp đã là giá bán hiệu lực của lựa chọn; mã theo giỏ còn phụ thuộc phạm vi và quyền dùng.** Mã có thể yêu cầu ngưỡng, giới hạn mức giảm hoặc loại trừ dòng. Chỉ sau khi kiểm tra các điều kiện và phân bổ đúng mới biết tiền thực trả của từng đơn vị; không lấy phần trăm quảng bá làm kết quả mặc định.
4. **Thứ tự nhận tin không xác định lựa chọn khách đang muốn mua.** Kết quả cũ có thể về sau kết quả mới và vẫn hoàn toàn đúng cho yêu cầu cũ. Cần đối chiếu định danh biến thể, lượng, bản yêu cầu và ngữ cảnh còn hiệu lực, để không ghép giá của một lựa chọn với mặt hàng khác.
5. **Không tự sửa căn cứ của đơn cũ bằng mức danh mục hiện tại.** Truy đúng biến thể, đơn vị bán, lượng đã giao/đã trả/đang xử lý, đơn giá và ưu đãi phân bổ gốc, phí và chính sách hậu mãi đã chấp nhận, cùng tiền đã thu/hoàn/đang dành. Giá hiện tại chỉ là thông tin tham khảo cho lần mua khác nếu không có một chính sách điều chỉnh riêng được xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vùng giá nêu được đối tượng, đơn vị bán, tiền tệ và ngữ cảnh áp dụng; không gộp giá hàng với tổng thanh toán.
- [ ] Tập tính hai đầu có điều kiện rõ về mở bán, khả năng nhận mua, quyền bảng giá và thời điểm; truy được lựa chọn tạo ra hai đầu.
- [ ] Có kết quả riêng khi tập rỗng, chỉ còn một mức hoặc chứa nhiều mức; không dùng giá 0 hay giá cũ để che chưa có lựa chọn mua được.
- [ ] Khoảng sau lọc và khoảng toàn sản phẩm có nhãn đúng phạm vi; không coi mọi mức giữa hai đầu là một biến thể tồn tại.
- [ ] Khi chọn đủ màu/cỡ, giá cụ thể gắn đúng biến thể và lượng; không gửi ngầm lựa chọn rẻ nhất mà khách chưa xác nhận.
- [ ] Giá gạch ngang, giá hiện tại và giá quy đổi cùng căn cứ so sánh; các mức chưa đủ điều kiện không bị trình bày như giá chắc chắn áp dụng.
- [ ] Ưu đãi có ngưỡng, trần, phạm vi và thứ tự rõ; tổng giảm phân bổ bằng đúng giảm hợp lệ, không nhân trần theo từng dòng.
- [ ] Phản hồi cũ không ghi đè giá của lựa chọn mới; mọi thay đổi tiền hoặc phạm vi trước chấp nhận cần bản tính và xác nhận phù hợp.
- [ ] Ca tranh biến thể cuối không dùng tồn của cỡ khác để bù; gửi lại cùng giao dịch không tạo đơn, giữ hàng hoặc thu tiền mới.
- [ ] Dòng đơn giữ được căn cứ giá/ưu đãi đã chốt; tính hoàn từng đơn vị và quản lý phần lượng/tiền đang xử lý để không hoàn chồng.
- [ ] Phân biệt quyền hoàn, hoàn đang xử lý và hoàn thành; đối soát tổng thu, tổng hoàn thành công và phần tiền còn lại bằng đúng thành phần của ca.

## 8. Ghi nhớ khi bàn giao mô tả giá

Giá hiển thị có ý nghĩa khi nối được con số với đúng lựa chọn và điều kiện. Khoảng giá cần một tập rõ ràng; giá biến thể cần định danh và ngữ cảnh; tổng thanh toán cần một bản tính được chấp nhận; tiền hoàn cần bản chốt gốc và phần lượng còn quyền.

Một đặc tả hoàn chỉnh không kết thúc ở “đổi số trên giao diện khi chọn cỡ”. Nó phải mô tả cả phản hồi về chậm, biến thể cuối không còn đáp ứng, ưu đãi mất điều kiện, bản giá thay đổi trước chốt và yêu cầu gửi lại. Sau khi chốt, thay đổi của danh mục không được âm thầm viết lại điều khách đã mua hoặc số tiền họ được hoàn.


## Tài liệu tham khảo

1. [Shopify Liquid — product](https://shopify.dev/docs/api/liquid/objects/product). Tra cứu các thuộc tính giá tổng hợp và lựa chọn biến thể, như price_min, price_max, price_varies và selected_or_first_available_variant. Dùng để đối chiếu sự khác nhau giữa số tổng hợp ở cấp sản phẩm với lựa chọn hiện tại; chính sách tập mua được của bài vẫn phải được đặc tả riêng.
2. [Shopify Help Center — Setting sale prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/sale-pricing). Tra cứu giá bán, giá so sánh và việc phân biệt giá giảm trực tiếp với ưu đãi tự động hoặc dùng mã. Dùng để rà nhãn giá của từng biến thể, không suy điều kiện pháp lý hay quy tắc giảm cho mọi hệ thống.
3. [Shopify Help Center — Displaying unit prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/unit-pricing). Tra cứu giá quy đổi theo lượng/đơn vị cơ sở và quan hệ với giá của quy cách bán. Dùng để kiểm tra khách đang nhìn giá một chiếc, một gói hay mức quy đổi, không dùng giá quy đổi thay số tiền phải trả của lần mua.
