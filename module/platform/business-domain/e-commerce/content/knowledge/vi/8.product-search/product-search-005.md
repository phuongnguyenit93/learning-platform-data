# Phân tích kết quả tìm kiếm khi một sản phẩm có nhiều biến thể

> **Trọng tâm:** Xác định sản phẩm xuất hiện nhờ biến thể nào, rồi giữ cùng bằng chứng đó cho ảnh, giá, số đếm và điều hướng. **Nguyên tắc cốt lõi:** Không ghép các thuộc tính hoặc điều kiện giao dịch từ những lựa chọn khác nhau thành một lời hứa mua hàng; thẻ gộp không thay thế mã biến thể và tiền ở từng dòng đơn.

## Mục tiêu học tập

- Phân biệt đơn vị khớp, đơn vị hiển thị và đơn vị giao dịch khi một sản phẩm có nhiều biến thể hoặc đề xuất bán.
- Xác định tập biến thể cùng thỏa thuộc tính, giá, số lượng, công bố và khả năng giao trong một ngữ cảnh cụ thể.
- Tính giá đại diện, khoảng giá, số kết quả và số đếm bộ lọc nhất quán với chính sách nhóm đã chọn.
- Đặc tả điều hướng và xử lý thay đổi trạng thái mà không tự đổi màu, cỡ, nhà bán hoặc giá khách đang chấp nhận.
- Kiểm chứng tranh chiếc cuối, yêu cầu gửi lại và hoàn từng phần bằng mã biến thể, lượng và phân bổ thực trả lịch sử.

Một mẫu áo có thể có sáu tổ hợp màu và kích thước; một mẫu máy có nhiều dung lượng; cùng một thực phẩm có nhiều quy cách đóng gói. Khách thường muốn thấy một sản phẩm để so sánh, nhưng điều kiện họ đưa ra lại chỉ đúng với một vài biến thể. Nếu gộp thông tin không đúng, kết quả có thể hứa một tổ hợp chưa từng tồn tại: lấy màu từ biến thể này, kích thước từ biến thể khác, giá thấp nhất từ biến thể hết hàng rồi hiển thị nút mua như thể mọi điều kiện cùng thỏa mãn.

Bài học này phân tích kết quả tìm kiếm ở cả cấp sản phẩm lẫn cấp biến thể. Đầu ra không phải một thuật toán tìm kiếm chung, mà là bộ quy tắc để xác định sản phẩm nào được xuất hiện, biến thể nào chứng minh sản phẩm phù hợp, thông tin nào được hiển thị và điều gì phải được kiểm tra lại khi khách mua. Các chính sách trong ví dụ là giả định học tập được nêu tường minh, không đại diện cho mọi cửa hàng.

## 1. Đặt đúng đơn vị: thứ được tìm không nhất thiết là thứ được hiển thị

### 1.1. Ba cấp dữ liệu cần tách

| Cấp | Ví dụ | Ý nghĩa trong kết quả tìm kiếm |
|---|---|---|
| Sản phẩm | Mẫu áo An | Đối tượng nhóm để khách nhận ra một mẫu hàng và so sánh giữa các mẫu |
| Biến thể | Áo An, xanh, M, mã A-X-M | Tổ hợp thực tế có thuộc tính, giá, tồn và quyền mua riêng |
| Đề xuất bán | A-X-M do nhà bán S1 bán qua kênh web | Điều kiện giao dịch cụ thể khi một biến thể có nhiều nhà bán hoặc nhiều kênh |

Trong phạm vi ví dụ chính, mỗi biến thể có một đề xuất bán duy nhất. Nếu thực tế có nhiều đề xuất bán, phải mở rộng phép kiểm tra tới một đề xuất bán phù hợp, không ghép giá của S1 với khả năng giao của S2. Việc gom cùng một sản phẩm không cho phép trộn các điều kiện giao dịch không thể cùng thực hiện.

Một bản ghi biến thể nên có ít nhất mã ổn định, liên kết sản phẩm cha, thuộc tính nhận diện và trạng thái được công bố. Giá, lượng có thể bán và điều kiện phục vụ có thể phụ thuộc ngữ cảnh. Nhãn hiển thị như “Xanh / M” giúp khách hiểu, nhưng không nên thay thế mã biến thể trong kết quả, liên kết sang trang chi tiết hoặc dòng giỏ.

### 1.2. Hai cách hiển thị đều có thể hợp lệ

**Một thẻ cho một sản phẩm:** Phù hợp khi khách đang khám phá mẫu hàng. Thẻ có thể hiển thị biến thể đại diện và số lựa chọn liên quan. Cần giữ được tập biến thể khớp ở phía sau, nếu không việc nhóm sẽ làm mất bằng chứng đáp ứng bộ lọc.

**Một thẻ cho một biến thể:** Phù hợp khi mã, quy cách hoặc tổ hợp cụ thể là đối tượng so sánh chính. Cần thể hiện rõ biến thể, tránh hàng chục thẻ giống nhau khiến khách tưởng có hàng chục sản phẩm độc lập.

Không có lựa chọn mặc định đúng cho mọi ngành hàng. BA cần chốt đơn vị hiển thị cho từng hành trình và giữ nhất quán giữa số kết quả, sắp xếp, phân trang, liên kết và hành động mua. Có thể dùng hai kiểu ở hai màn hình khác nhau, nhưng chuyển kiểu phải giải thích được và không nhân đôi đối tượng trong cùng một danh sách.

## 2. Phân loại điều kiện trước khi ghép kết quả

Điều kiện ở sản phẩm cha và điều kiện ở biến thể có vai trò khác nhau:

| Nhóm điều kiện | Cấp thường dùng | Ví dụ | Rủi ro khi áp dụng sai cấp |
|---|---|---|---|
| Nhãn hiệu, dòng sản phẩm | Sản phẩm | Thương hiệu Sen, mẫu An | Lặp cùng một điều kiện ở nhiều biến thể rồi đếm thành nhiều sản phẩm |
| Màu, kích thước, dung lượng | Biến thể | Xanh, M, 256 GB | Ghép màu và kích thước thuộc hai biến thể khác nhau |
| Giá, tồn, trạng thái bán | Biến thể hoặc đề xuất bán | Không quá 300.000đ, còn hàng | Dùng giá rẻ nhất hoặc tồn tổng để chứng minh sai tổ hợp |
| Khả năng giao, khu vực phục vụ | Đề xuất bán và ngữ cảnh | Giao tới địa chỉ hiện tại | Ghép khả năng giao của một kho với biến thể nằm ở kho khác |
| Số lượng khách muốn mua | Dòng yêu cầu | Hai chiếc cùng biến thể | Thấy tồn dương rồi kết luận đủ cho mọi số lượng |
| Ưu đãi của giỏ | Tập dòng giỏ và điều kiện khách | Giảm 100.000đ khi đủ ngưỡng | Gắn một giá sau giảm cho mọi biến thể dù chưa biết giỏ |

Thuộc tính được kế thừa từ sản phẩm cha cần có quy tắc rõ. Nếu tất cả biến thể của một mẫu đều dùng chất liệu cotton thì có thể lưu chất liệu ở sản phẩm. Nếu một biến thể dùng chất liệu khác, không được tiếp tục xem nhãn chung là bằng chứng cho mọi biến thể. Dữ liệu thiếu không đồng nghĩa với đạt điều kiện.

Một điều kiện có thể chỉ dùng để xếp hạng thay vì loại kết quả. Ví dụ khách “ưu tiên màu xanh” khác với bộ lọc bắt buộc “màu xanh”. Cần nêu rõ đâu là ràng buộc bắt buộc, đâu là sở thích và cách trình bày phương án không đạt sở thích. Không tự chuyển yêu cầu bắt buộc thành tùy chọn chỉ để có nhiều kết quả.

## 3. Nguyên tắc cùng một biến thể làm chứng

### 3.1. Định nghĩa tập biến thể khớp

Gọi `Q` là truy vấn và bộ lọc đã chuẩn hóa, `C` là ngữ cảnh khách hàng, kênh, địa chỉ, số lượng và mốc đánh giá. Với mỗi sản phẩm P, tập ứng viên là các biến thể thuộc P và được phép công bố trong C.

Tập khớp `M(P,Q,C)` chỉ gồm những biến thể ứng viên đồng thời đạt toàn bộ điều kiện bắt buộc áp dụng ở cấp biến thể hoặc đề xuất bán. Điều kiện sản phẩm cha phải được kiểm tra riêng. Khi hiển thị một thẻ cho mỗi sản phẩm, P xuất hiện khi điều kiện sản phẩm cha đạt và tập khớp không rỗng.

Có thể mô tả quy tắc như sau, đây là đặc tả nghiệp vụ chứ không bắt buộc một cách cài đặt:

```text
Một sản phẩm được đưa vào kết quả khi:
- các điều kiện bắt buộc ở sản phẩm cha đạt;
- tồn tại ít nhất một biến thể được công bố;
- cùng biến thể đó thỏa toàn bộ điều kiện bắt buộc ở cấp biến thể;
- nếu có nhiều đề xuất bán, ít nhất một đề xuất bán của biến thể
  đồng thời thỏa các điều kiện giao dịch bắt buộc của ngữ cảnh.
```

“Có màu xanh” và “có kích thước M” ở hai dòng dữ liệu khác nhau không chứng minh rằng sản phẩm có biến thể xanh-M. Tương tự, có biến thể xanh-M giá 280.000đ nhưng hết hàng và biến thể xanh-L giá 260.000đ còn hàng không chứng minh có xanh-M còn hàng dưới 300.000đ.

### 3.2. Chốt AND/OR ở đúng vị trí

Một chính sách phổ biến trong ví dụ học tập:

- Chọn nhiều giá trị trong cùng một thuộc tính là OR: xanh **hoặc** đen.
- Các thuộc tính khác nhau kết hợp bằng AND: màu thuộc tập đã chọn **và** kích thước M.
- Các điều kiện giá, số lượng và khả năng giao cùng áp dụng lên biến thể làm chứng.
- Nhiều thuộc tính trên một biến thể vẫn phải thuộc đúng một dòng biến thể.

Nếu cửa hàng dùng cách khác, phải mô tả rõ trên giao diện và trong tiêu chí nghiệm thu. “Màu xanh và màu đen” cũng có thể là yêu cầu mua hai dòng khác nhau, không phải một biến thể có đồng thời hai màu. Khi người dùng đang tạo bộ sản phẩm, phải tách bài toán đó khỏi bộ lọc một dòng hàng.

### 3.3. Không dùng biến thể ẩn làm bằng chứng công khai

Một biến thể chưa công bố, bị chặn theo kênh hoặc không thuộc phạm vi khách được xem không được làm sản phẩm cha xuất hiện thông qua bộ lọc, số đếm, giá thấp nhất hay nhãn màu. Nếu không, danh sách có thể vô tình tiết lộ lựa chọn chưa ra mắt hoặc dẫn tới trang chi tiết không thể chọn.

Biến thể hết hàng có được tìm thấy hay không là quyết định khác. Có cửa hàng cho xem để đăng ký nhận thông báo; có cửa hàng chỉ trả hàng có thể mua ngay. Cần chốt hai chế độ và nhãn tương ứng. Không dùng “đang được công bố” thay cho “còn hàng”, cũng không xem “hết hàng” là “đã ẩn”.

## 4. Bộ dữ liệu mẫu và kết quả đúng

### 4.1. Danh mục tại cùng một mốc đánh giá

Cửa hàng bán áo, hiển thị một thẻ cho mỗi sản phẩm. Giá dưới đây là giá hàng cho một chiếc trong cùng ngữ cảnh khách vãng lai, chưa có ưu đãi giỏ; phí vận chuyển được tính riêng khi đủ thông tin. Các biến thể được ghi “Có” ở cột giao A có thể phục vụ địa chỉ A. Lượng có thể bán đã trừ giữ chỗ còn hiệu lực, không phải lượng tồn vật lý.

| Sản phẩm | Mã biến thể | Màu | Cỡ | Giá một chiếc | Lượng có thể bán | Công bố | Giao A |
|---|---|---|---|---:|---:|---|---|
| An | A-X-M | Xanh | M | 280.000đ | 0 | Có | Có |
| An | A-X-L | Xanh | L | 260.000đ | 4 | Có | Có |
| An | A-D-M | Đen | M | 300.000đ | 2 | Có | Có |
| Bình | B-X-M | Xanh | M | 290.000đ | 3 | Có | Có |
| Bình | B-D-M | Đen | M | 240.000đ | 5 | Có | Có |
| Bình | B-X-L | Xanh | L | 270.000đ | 2 | Có | Có |
| Cát | C-X-M | Xanh | M | 250.000đ | 1 | Có | Không |
| Cát | C-D-M | Đen | M | 230.000đ | 5 | Có | Có |
| Dương | D-X-M | Xanh | M | 220.000đ | 6 | Không | Có |
| Dương | D-D-M | Đen | M | 310.000đ | 2 | Có | Có |

Tên “Đen” dùng ký hiệu D trong mã, không phải một thuộc tính bổ sung. Sản phẩm Dương được công bố qua D-D-M; riêng D-X-M chưa được phép công bố nên không được dùng làm giá thấp nhất của thẻ công khai.

### 4.2. Các truy vấn cần phân biệt

| Truy vấn và ngữ cảnh | Sản phẩm trả về | Biến thể làm chứng | Giải thích |
|---|---|---|---|
| Xanh, M, tối đa 300.000đ, mua ngay một chiếc, giao A | Bình | B-X-M | An hết đúng xanh-M; Cát không giao A; Dương không công bố đúng tổ hợp |
| Đen, M, tối đa 300.000đ, mua ngay một chiếc, giao A | An, Bình, Cát | A-D-M; B-D-M; C-D-M | D-D-M vượt giá trần |
| Xanh hoặc đen, M, tối đa 300.000đ, mua ngay một chiếc, giao A | An, Bình, Cát | A-D-M; B-X-M và B-D-M; C-D-M | Mỗi sản phẩm chỉ một thẻ, dù Bình có hai biến thể khớp |
| Xanh, M, tối đa 300.000đ, mua ngay hai chiếc, giao A | Bình | B-X-M | Một đơn vị của Cát không đủ, kể cả khi đổi sang địa chỉ được phục vụ |
| Xanh, M, không yêu cầu còn hàng, không xét địa chỉ, chỉ khám phá | An, Bình, Cát | A-X-M; B-X-M; C-X-M | An phải có nhãn hết hàng; không được có nút mua ngay khả dụng cho A-X-M |
| Mã chính xác A-X-L, giao A, mua một chiếc | An | A-X-L | Hiển thị hoặc mở đúng xanh-L, không tự chọn A-D-M vì là màu phổ biến |

Bảng cho thấy sản phẩm cha không mang một trạng thái “phù hợp” cố định. Nó phù hợp vì có bằng chứng từ tập khớp theo đúng truy vấn và ngữ cảnh tại một mốc cụ thể.

Nếu người dùng tìm chính xác A-X-M và bật bộ lọc “mua ngay”, cần một chính sách xung đột rõ. Ví dụ này trả không có kết quả phù hợp cho yêu cầu mua ngay, đồng thời có thể trình bày riêng thông tin A-X-M hết hàng. Không âm thầm thay bằng A-X-L rồi coi là khớp chính xác. Thông tin bổ sung không được cộng vào số kết quả đáp ứng bộ lọc.

## 5. Chọn biến thể đại diện mà không làm sai lời hứa

### 5.1. Chọn trong tập khớp, không chọn toàn danh mục

Với thẻ sản phẩm gộp, cần một quy tắc chọn đại diện quan sát được. Ví dụ:

1. Nếu truy vấn xác định đúng một mã biến thể được công bố và không mâu thuẫn các điều kiện bắt buộc, dùng biến thể đó.
2. Nếu không, chọn biến thể trong tập khớp theo thứ tự phù hợp đã chốt.
3. Khi bằng điểm, dùng tiêu chí ổn định như mã biến thể để tránh thẻ nhảy giữa các lần tải cùng dữ kiện.
4. Lưu mã đại diện và tập khớp cùng kết quả, không yêu cầu giao diện suy lại từ toàn bộ màu/cỡ.

Có thể ưu tiên giá thấp nhất trong tập khớp, mức phù hợp cao nhất hoặc lựa chọn khác. Tuy nhiên, hình ảnh, tên màu/cỡ, giá và khả năng mua hiển thị phải cùng mô tả được biến thể đang đại diện. Không dùng ảnh màu xanh, giá của đen-M và tồn của xanh-L trên một nút mua duy nhất.

Với truy vấn “xanh hoặc đen, M, tối đa 300.000đ, giao A”, nếu chính sách đại diện là giá thấp nhất trong tập khớp thì An dùng A-D-M giá 300.000đ, Bình dùng B-D-M giá 240.000đ, Cát dùng C-D-M giá 230.000đ. Mỗi thẻ chỉ hiện một đại diện nhưng vẫn có thể ghi số lựa chọn khớp: lần lượt 1, 2, 1.

### 5.2. Màu hoặc cỡ xuất hiện trên thẻ có nghĩa gì?

Một dãy chấm màu có thể mang một trong hai nghĩa: mọi màu công bố của sản phẩm, hoặc các màu còn phù hợp với bộ lọc hiện tại. BA phải chọn và ghi nhãn khi cần. Nếu hiển thị cả màu không khớp, cần phân biệt rõ việc chọn màu đó sẽ đổi ngữ cảnh và có thể làm sản phẩm không còn đáp ứng yêu cầu.

Ví dụ An xuất hiện nhờ A-D-M. Chấm xanh có thể vẫn được hiển thị như một lựa chọn khác của sản phẩm, nhưng không được ngụ ý xanh-M còn hàng. Khi khách chọn xanh, giao diện phải hiển thị tổ hợp và trạng thái thực; không giữ nguyên giá 300.000đ và nút mua của đen-M như thể chỉ thay ảnh.

Không bắt buộc thẻ phải cho chọn đủ mọi thuộc tính. Khi chưa có biến thể duy nhất, hành động hợp lý là “Chọn phân loại” hoặc mở trang chi tiết. Nút “Thêm vào giỏ” chỉ được dùng khi quy tắc đã xác định rõ mã biến thể, số lượng và điều kiện tương ứng mà khách đang chấp nhận.

## 6. Giá hiển thị, khoảng giá và ưu đãi

### 6.1. Phân biệt ba phép tổng hợp giá

| Cách hiển thị | Phạm vi tính | Điều kiện để không gây hiểu nhầm |
|---|---|---|
| Một giá cụ thể | Biến thể đại diện | Phải chỉ ra hoặc suy ra rõ tổ hợp nào mang giá đó |
| Khoảng giá | Các biến thể trong phạm vi đã chốt | Nêu rõ khoảng của lựa chọn phù hợp, của hàng đang bán hay của toàn mẫu |
| “Từ ...” | Giá thấp nhất trong phạm vi đã chốt | Phải có ít nhất một lựa chọn thực sự đáp ứng điều kiện công bố và ngữ cảnh dùng để tính |

Ở truy vấn xanh-M giao A, thẻ Bình phải hiển thị 290.000đ nếu giá được hiểu là giá cho lựa chọn đang khớp. Giá 240.000đ của B-D-M không đáp ứng màu xanh, nên không được dùng làm lời hứa “mua xanh-M từ 240.000đ”. Nếu cửa hàng vẫn muốn giới thiệu “các màu khác từ 240.000đ”, đó là thông tin phụ có nhãn rõ, không thay giá của lựa chọn đang được tìm.

Ở truy vấn xanh hoặc đen, M, giao A, khoảng giá cho tập khớp của Bình là 240.000–290.000đ. Giá 270.000đ của B-X-L không tham gia vì cỡ L không khớp. Không thêm giá của biến thể ẩn dù nó rẻ hơn.

### 6.2. Không biến giá có điều kiện thành giá chắc chắn

Giá theo thành viên, mã giảm, số lượng mua hoặc ngưỡng giỏ phải gắn điều kiện. Nếu bộ lọc ngân sách dùng giá hàng trước giảm thì danh sách không được lén dùng giá sau mã để cho một biến thể vượt trần lọt vào. Nếu chính sách thực sự lọc theo giá ưu đãi đủ điều kiện, phải biết khách, chương trình, số lượng và mọi điều kiện cần thiết trước khi kết luận.

Một ưu đãi giảm trên giỏ chưa thể trở thành giá cố định của từng biến thể trong danh sách trống giỏ. Cách trình bày có thể là “có ưu đãi khi đủ điều kiện”, hoặc giá dự kiến với giả định hiển thị rõ. Khi khách thêm/bỏ dòng, ưu đãi và giá phải được kiểm tra lại; không dùng giá tìm kiếm cũ làm cam kết thu tiền.

Phí vận chuyển cũng vậy. Khi chưa có địa chỉ hoặc chưa biết giỏ, không gọi giá một chiếc là tổng phải trả. Nếu tính được khoản phải trả cho một giỏ cụ thể, phải lưu phạm vi giỏ, thời điểm và giả định dùng để đưa ra con số.

## 7. Đếm kết quả, bộ lọc và lựa chọn còn khả dụng

### 7.1. Một sản phẩm có nhiều biến thể khớp vẫn là một kết quả gộp

Với truy vấn xanh hoặc đen, M, tối đa 300.000đ, mua một chiếc, giao A, có bốn biến thể khớp thuộc ba sản phẩm. Nếu giao diện dùng thẻ sản phẩm thì số kết quả là 3, không phải 4. Nếu giao diện dùng thẻ biến thể thì số kết quả là 4 và mỗi thẻ phải nhận diện rõ tổ hợp.

Số “2 lựa chọn phù hợp” trên thẻ Bình chỉ tính B-X-M và B-D-M. Không tính B-X-L hoặc toàn bộ số SKU trong danh mục. Cần xác định liệu “lựa chọn” là biến thể, màu hay đề xuất bán. Hai cỡ cùng màu là hai biến thể nhưng chỉ một màu; hai nhà bán của một biến thể cũng không thành hai màu.

### 7.2. Số đếm cạnh bộ lọc phải có định nghĩa

Giả sử khách đã chọn cỡ M, giá không quá 300.000đ, mua ngay một chiếc, giao A, chưa chọn màu. Nếu số đếm màu là số **sản phẩm** đáp ứng khi bổ sung màu đó thì:

- Xanh: 1 sản phẩm, là Bình.
- Đen: 3 sản phẩm, là An, Bình, Cát.

Không cộng 1 và 3 để nói có 4 sản phẩm, vì Bình thuộc cả hai tập. Nếu cửa hàng đếm biến thể hoặc giữ/bỏ bộ lọc đang chỉnh theo cách khác, số đếm sẽ khác và phải được chỉ rõ. Một tiêu chí nghiệm thu chỉ ghi “số facet đúng” là chưa đủ; phải có bộ dữ liệu, các bộ lọc giữ lại, bộ lọc tạm bỏ và đơn vị đếm.

Có thể tính số đếm sau khi tạm bỏ riêng lựa chọn hiện tại của cùng thuộc tính, nhưng vẫn giữ các điều kiện khác. Đây là một lựa chọn thiết kế để khách thấy phương án thay thế, không phải phép cộng trực tiếp từ danh sách hiện tại. Điều quan trọng là mọi con số được tính trên cùng một chính sách có thể giải thích.

### 7.3. Khi đổi một thuộc tính làm mất tổ hợp

Từ An đen-M sang màu xanh, cỡ M vẫn tồn tại nhưng hết hàng. Có thể giữ M và báo hết hàng, hoặc yêu cầu khách chọn lại cỡ theo thiết kế đã chốt. Không tự chuyển sang L rồi để khách tưởng vẫn đang mua M.

Khi một tổ hợp không tồn tại, khác với tồn tại nhưng hết hàng. Hai trạng thái cần thông điệp và hành động khác nhau. “Không có xanh-M” không nên mời đăng ký báo có hàng nếu danh mục chưa bao giờ có tổ hợp đó; “xanh-M hết hàng” có thể có hành động chờ hàng nếu cửa hàng hỗ trợ.

## 8. Sắp xếp và phân trang sau khi nhóm

Một kiểu lỗi phổ biến là lấy 20 biến thể đầu rồi gom thành sản phẩm. Trang có thể chỉ còn 7 thẻ vì một mẫu chiếm nhiều biến thể, trong khi số tổng và trang sau bị trùng. Cần đặc tả kết quả cuối theo đơn vị hiển thị, bất kể bên trong hệ thống xử lý theo thứ tự nào.

Với thẻ sản phẩm và sắp xếp giá tăng, ví dụ này dùng giá thấp nhất trong tập khớp của mỗi sản phẩm. Truy vấn đen-M, tối đa 300.000đ, giao A cho thứ tự Cát 230.000đ, Bình 240.000đ, An 300.000đ. Trang cỡ hai thẻ phải là Cát/Bình rồi An. Không lấy giá thấp nhất toàn bộ sản phẩm An là 260.000đ để đưa An lên trước sai phạm vi.

Các quy tắc cần chốt:

- Một sản phẩm xuất hiện tối đa một lần trong một danh sách gộp của cùng phiên truy vấn.
- Số thẻ tối đa mỗi trang tính sau nhóm, không tính số biến thể làm chứng.
- Thứ tự giữa sản phẩm bằng giá hoặc bằng điểm phải có tiêu chí phụ ổn định.
- Tổng số và trạng thái trang cuối phải dùng cùng đơn vị với danh sách.
- Khi khách đổi bộ lọc, địa chỉ, số lượng hoặc kiểu nhóm, đó là ngữ cảnh mới; vị trí phân trang cũ không tự giữ nguyên nếu không còn hợp lệ.
- Khi dữ liệu thay đổi trong lúc xem, cần quyết định mức ổn định của phiên và cách cập nhật. Không hứa “không bao giờ trùng/thiếu giữa hai lần tải” nếu không có cơ chế bảo đảm tương ứng.

Với dữ liệu động, có thể dùng một phiên kết quả ổn định hoặc cho phép cập nhật có kiểm soát. Dù chọn cách nào, kiểm tra quyền mua và lượng có thể bán vẫn phải chạy tại điểm tạo cam kết, không bị đóng băng theo một ảnh chụp tìm kiếm.

## 9. Từ thẻ kết quả sang trang chi tiết và dòng giỏ

### 9.1. Bảo toàn ý định và mã biến thể

Liên kết từ kết quả nên mang đủ thông tin để trang chi tiết mở đúng biến thể đại diện hoặc ít nhất giải thích được lựa chọn nào đã đưa khách tới trang. Với mã B-X-M, cần mở xanh-M giá tương ứng, không trở về đen-M chỉ vì đó là biến thể mặc định của mẫu Bình.

Trang chi tiết đọc lại trạng thái hiện hành. Nếu biến thể cũ không còn khả dụng, phải thông báo sự thay đổi; không giấu bằng cách tự chọn tổ hợp rẻ nhất khác. Khách có thể xem lựa chọn thay thế, nhưng thay thế không phải hành động đã được khách đồng ý.

Dòng giỏ phải ghi mã biến thể thực, thuộc tính hiển thị tại thời điểm xác nhận, số lượng và căn cứ giá/ưu đãi cần thiết. Chỉ lưu mã sản phẩm cha sẽ không đủ để giữ đúng hàng, hoàn đúng tiền hoặc giải thích khách đã chọn cỡ nào.

### 9.2. Không tạo cam kết tồn tại bước tìm kiếm

Luồng nghiệp vụ có thể mô tả như sau:

```mermaid
flowchart TD
    A["Truy vấn và ngữ cảnh"] --> B["Kiểm tra điều kiện sản phẩm cha"]
    B --> C["Tìm biến thể cùng thỏa điều kiện"]
    C --> D{"Tập khớp có rỗng?"}
    D -- "Có" --> E["Không đưa vào kết quả phù hợp"]
    D -- "Không" --> F["Nhóm và chọn đại diện trong tập khớp"]
    F --> G["Hiển thị giá, thuộc tính, nhãn nhất quán"]
    G --> H["Mở đúng biến thể và kiểm tra lại"]
    H --> I["Khách xác nhận dòng giỏ và tổng tiền"]
    I --> J["Yêu cầu chấp nhận và giữ lượng trong cùng quyết định"]
    J --> K{"Điều kiện và lượng còn đủ?"}
    K -- "Có" --> L["Ghi kết quả chấp nhận và giữ lượng đúng một lần"]
    K -- "Không" --> M["Trả kết quả mới, không âm thầm đổi biến thể"]
```

Sơ đồ tách “được tìm thấy” khỏi “được chấp nhận mua”. Kiểm tra lượng và tạo quyền giữ ở nhánh thành công phải thuộc cùng một quyết định có thẩm quyền; không kiểm còn hàng xong để một yêu cầu khác giữ mất lượng rồi vẫn chấp nhận theo kết quả cũ. Giao diện tìm kiếm có thể cập nhật chậm hơn thay đổi tồn, nhưng sự chậm đó không cho phép hệ thống bán vượt lượng hoặc thay hàng mà không xác nhận.

### 9.3. Hai khách cùng mua biến thể cuối

Giả sử B-X-M chỉ còn một chiếc có thể bán tại mốc T. Hai khách cùng thấy Bình trong kết quả. Đó chưa phải lỗi vì tìm kiếm không giữ hàng cho cả hai. Tại điểm chấp nhận đặt hàng, chỉ tối đa một yêu cầu được giữ chiếc cuối nếu không có chính sách bán vượt.

Bên không được chấp nhận nhận thông tin B-X-M không còn đủ. Hệ thống không tự dùng B-D-M để hoàn tất đơn chỉ vì vẫn cùng sản phẩm Bình. Nếu khách đồng ý đổi sang đen-M, đó là thay đổi dòng, cần kiểm tra lại giá, ưu đãi, tồn và tổng tiền.

Yêu cầu đặt hàng gửi lại cùng mã và cùng nội dung phải trả kết quả đã được ghi nhận, không tạo đơn và giữ tồn mới. Cùng mã nhưng đổi B-X-M sang B-D-M là xung đột nội dung, không được coi là lần gửi lại vô hại. Việc nhóm sản phẩm ở màn hình tìm kiếm không được làm mất khả năng phân biệt hai biến thể ở giao dịch.

## 10. Sản phẩm mẫu: từ thẻ gộp tới hai dòng đơn và hoàn một phần

Khách tìm “xanh hoặc đen, M, giao A”, chọn hai chiếc B-X-M và một chiếc B-D-M. Tại thời điểm đặt, lượng có thể bán lần lượt là 3 và 5 như bảng mẫu; giỏ này có thể đủ lượng nếu không có yêu cầu khác được chấp nhận trước.

Để dễ kiểm chứng phép phân bổ, ca riêng này áp dụng giá chương trình đã xác nhận là 300.000đ cho mỗi B-X-M và 400.000đ cho B-D-M. Đây là **ngữ cảnh giá mới được thông báo và được khách đồng ý**, không phải lấy lại giá tìm kiếm 290.000đ/240.000đ ở bảng cũ. Không có phí giao hoặc thuế tách riêng. Mã giảm 100.000đ cho giỏ đạt 1.000.000đ được phân bổ theo giá trị dòng; nếu trả một phần, chính sách mẫu bảo lưu ưu đãi đã phân bổ cho phần khách giữ lại.

| Dòng | Biến thể và lượng | Tiền trước giảm | Giảm phân bổ | Thực trả |
|---|---|---:|---:|---:|
| L1 | B-X-M, 2 chiếc | 600.000đ | 60.000đ | 540.000đ |
| L2 | B-D-M, 1 chiếc | 400.000đ | 40.000đ | 360.000đ |
| Tổng | 3 chiếc, cùng mẫu Bình | 1.000.000đ | 100.000đ | 900.000đ |

Dù kết quả tìm kiếm chỉ có một thẻ Bình, giao dịch có hai dòng biến thể. Sau khi cả đơn được thanh toán và giao, khách trả một chiếc B-X-M; ca này đã qua bước chấp nhận hàng trả theo chính sách. Quyền hoàn tiền hàng là 270.000đ, tức một nửa thực trả của L1, không phải giá niêm yết hiện tại, không phải giá 290.000đ trên kết quả tìm kiếm cũ và không phải 300.000đ trước giảm.

Sau khi khoản hoàn được xác nhận thành công, đối chiếu là:

- Thực thu ban đầu: 900.000đ.
- Hoàn một chiếc xanh-M: 270.000đ.
- Giá trị thực trả còn giữ: 270.000đ của một xanh-M cộng 360.000đ của một đen-M, bằng 630.000đ.
- 270.000đ đã hoàn cộng 630.000đ phần giữ lại bằng 900.000đ.

Nếu sau đó khách trả B-D-M trong một yêu cầu hợp lệ riêng, số tiền hàng có thể hoàn thêm cho dòng L2 là 360.000đ, không lấy giá tìm kiếm hiện tại. Mọi khoản hoàn cần gắn dòng, lượng, nghĩa vụ và tham chiếu xử lý; gửi lại yêu cầu hoàn không nhân đôi nghĩa vụ. “Đã tiếp nhận trả” và “đã hoàn thành công” là hai sự kiện khác nhau.

Hàng trả về cũng không tự trở thành tồn được bán ngay. Nó cần kết quả kiểm tra phù hợp trước khi lượng có thể bán thay đổi. Điều đó có thể làm sản phẩm xuất hiện trở lại ở chế độ mua ngay, nhưng không phục hồi một đơn cũ hoặc tạo một giao dịch mới mà khách chưa xác nhận.

Bài học của tình huống không phải luôn phải dùng hai dòng cho mọi cách đóng gói. Đó là: đơn vị giao dịch phải bảo toàn đúng biến thể, đơn vị bán và phân bổ tiền đã được chấp nhận. Không dùng mức gộp trên màn hình tìm kiếm để xóa khác biệt nghiệp vụ phía sau.

### Gói đầu ra hoàn chỉnh cho phát triển và kiểm thử

Trong nhánh thành công, mã đặt R501 cùng giỏ đã xác nhận tạo đơn O501; chưa có giao dịch khác giữ lượng trước nó. Cả hai dòng được giao và yêu cầu trả T501 cho một B-X-M được chấp thuận. Bảng sau cụ thể hóa các bước của chính ca này, không cộng dồn với ca tranh chiếc cuối ở mục 9.3.

| Mốc / điều kiện | Quyết định và kết quả phải quan sát | Bằng chứng nghiệm thu |
|---|---|---|
| Khám phá ở ngữ cảnh giá mục 4 | Một thẻ Bình; truy được B-X-M và B-D-M trong tập khớp; không biến một thẻ thành một dòng hàng duy nhất | Mã sản phẩm, tập khớp, mã đại diện và căn cứ giá |
| Đổi sang chương trình mục 10 | Trình bày lại hai dòng, giá 300.000đ/400.000đ, giảm 100.000đ và tổng 900.000đ; chỉ tiếp tục khi khách xác nhận | Phiên bản giỏ, điều kiện mã, phân bổ L1/L2 và xác nhận tổng mới |
| Chấp nhận R501 | O501 có L1 giữ hai B-X-M, L2 giữ một B-D-M; quyền giữ được ghi một lần và có hạn theo chính sách đặt hàng | R501 gắn O501, nội dung yêu cầu và lượng giữ theo đúng mã biến thể |
| Gửi lại R501 cùng nội dung | Trả kết quả O501 đã ghi; không giữ thêm lượng hoặc tạo khoản thu mới | Cùng mã đơn, số lần giữ và nghĩa vụ thanh toán không tăng |
| Tiền được xác nhận thành công trong hạn giữ | Ghi thu 900.000đ một lần; chuyển quyền giữ tạm thành lượng phân bổ cho đơn trả tiền, không để tác vụ hết hạn chờ thanh toán hủy nhầm | Tham chiếu thu thực, trạng thái tiền và lượng phân bổ L1/L2 |
| Giao đủ rồi nhận T501 hợp lệ | L1 có lượng trả được chấp thuận bằng một; nghĩa vụ hoàn RF501 là 270.000đ; L2 vẫn giữ nguyên thực trả 360.000đ | Liên kết T501–L1–B-X-M, phân bổ gốc, số lượng và RF501 |
| Kết quả RF501 chưa rõ hoặc bị gửi lặp | Hiển thị đang xử lý/đang đối soát theo bằng chứng; không tạo RF502 cho cùng nghĩa vụ chỉ vì chưa nhận phản hồi | Một nghĩa vụ đang mở, tham chiếu xử lý được tái đối chiếu |
| Xác nhận RF501 thành công | Đã hoàn 270.000đ; thu ròng 630.000đ; một B-X-M giữ lại thực trả 270.000đ và B-D-M 360.000đ | Tổng đã hoàn cộng thực trả phần giữ bằng 900.000đ; sự kiện lặp không đổi tiền |

### Vì sao chọn thiết kế này?

1. **Một thẻ nhưng hai dòng có danh tính riêng:** Nhóm để dễ tìm không được xóa màu/cỡ khi giữ hàng, giao hoặc trả. L1/L2 giữ nguyên mã biến thể nên trả B-X-M không ảnh hưởng quyền lợi B-D-M.
2. **Công bố giá mới trước cam kết:** Giá chương trình là ngữ cảnh mới, không phải sửa thầm giá trên thẻ tìm kiếm. Lưu xác nhận và phiên bản giỏ giúp giải thích vì sao giá thu khác ảnh chụp kết quả cũ.
3. **Giữ lượng tại điểm chấp nhận, chống lặp theo nội dung:** R501 bảo vệ một giao dịch cụ thể, không chỉ sản phẩm cha. Đổi biến thể với mã cũ là xung đột, còn gửi lại cùng nội dung không tạo giữ/thu mới.
4. **Hoàn theo phân bổ lịch sử và bằng chứng thực tế:** RF501 dựa trên thực trả của lượng được trả; giá tìm kiếm hiện tại không có quyền sửa giao dịch gốc. Tách phải hoàn, đang hoàn và đã hoàn để không báo tiền về trước bằng chứng.

**Nhánh ngoại lệ — mất lượng trước khi chấp nhận:** Nếu một yêu cầu khác được chấp nhận trước khiến B-X-M chỉ còn một, R501 không thể giữ đủ hai B-X-M. Chính sách riêng của nhánh này là nhận đủ cả giỏ hoặc không nhận: không tạo O501 thành công, không thu 900.000đ và không để lại giữ tạm B-D-M treo. Có thể đề nghị một B-X-M cùng một B-D-M, nhưng đây là giỏ mới 700.000đ trước giảm; không đạt ngưỡng 1.000.000đ nên không hưởng mã 100.000đ. Khách phải xác nhận lại 700.000đ trước một yêu cầu mới; tuyệt đối không tăng B-D-M lên hai chiếc hay đổi cỡ để “đủ giỏ”.

## 11. Bộ quyết định và thông tin bàn giao

BA có thể bàn giao một bảng quy tắc thay vì chỉ mô tả “gộp SKU giống nhau”:

| Mã | Quyết định | Chính sách của ví dụ | Bằng chứng cần lưu hoặc quan sát |
|---|---|---|---|
| SR-01 | Đơn vị hiển thị | Một thẻ cho mỗi sản phẩm | Mã sản phẩm của từng thẻ không lặp trong cùng danh sách |
| SR-02 | Cách khớp | Một biến thể cùng thỏa mọi điều kiện biến thể bắt buộc | Tập mã biến thể khớp, ngữ cảnh và điều kiện đã áp dụng |
| SR-03 | Công bố | Không dùng biến thể ẩn ở kết quả công khai | Không có giá, màu, số đếm hay liên kết hé lộ biến thể ẩn |
| SR-04 | Khả năng mua | Có chế độ khám phá và chế độ mua ngay phân biệt | Nhãn hết hàng, số lượng yêu cầu, khả năng giao và hành động phù hợp |
| SR-05 | Đại diện | Chọn trong tập khớp; bằng điểm có tiêu chí phụ ổn định | Một mã đại diện cùng ảnh, thuộc tính, giá nhất quán |
| SR-06 | Giá và sắp xếp | Giá thấp nhất của tập khớp trong ngữ cảnh hiện tại | Giá dùng để sort bằng giá tương ứng với phạm vi đã công bố |
| SR-07 | Đếm | Đếm sản phẩm sau nhóm; facet theo định nghĩa giữ/bỏ bộ lọc | Bộ dữ liệu và kết quả kỳ vọng theo từng lựa chọn |
| SR-08 | Điều hướng | Mở đúng biến thể, đọc lại điều kiện hiện hành | Mã được truyền và thông báo nếu trạng thái thay đổi |
| SR-09 | Cam kết mua | Kiểm tra và giữ lượng tại điểm đặt; chống lặp | Kết quả chấp nhận, mã yêu cầu, dòng và lượng được giữ |
| SR-10 | Sau mua | Hoàn theo dòng và thực trả phân bổ gốc | Lượng đã trả, nghĩa vụ hoàn, hoàn lũy kế và kết quả thực tế |

Không cần để lộ mọi dữ liệu nội bộ cho khách. Tập mã biến thể khớp và lý do chọn đại diện có thể là bằng chứng kiểm thử/vận hành. Dữ liệu trả cho giao diện chỉ nên đủ để trình bày chính xác, điều hướng và bảo vệ quyền truy cập.

Khi có khoảng trễ cập nhật tìm kiếm, cần xác định mốc dữ liệu hiển thị và cách phát hiện chênh lệch khi mở chi tiết hoặc chốt giỏ. Một số đếm cũ không làm giá hoặc tồn trở thành cam kết. Tuy vậy, cửa hàng vẫn cần cơ chế phát hiện và giảm lỗi dữ liệu, không dùng câu “sẽ kiểm tra lại khi đặt” để biện minh cho kết quả sai kéo dài.

## 12. Tiêu chí nghiệm thu theo trường hợp

Các ca sau dùng dữ liệu ở mục 4, trừ khi ca nêu ngữ cảnh mới:

1. **Không ghép thuộc tính chéo:** Khi tìm xanh-M, mua ngay một chiếc, giá tối đa 300.000đ và giao A, chỉ Bình xuất hiện; An không được xuất hiện nhờ xanh-L cùng đen-M.
2. **Đúng một biến thể làm chứng:** Kết quả Bình lưu hoặc truy được B-X-M là biến thể khớp; giá và ảnh hiển thị không lấy từ B-D-M nếu chưa có nhãn giải thích khác.
3. **Không lộ biến thể ẩn:** D-X-M không làm Dương xuất hiện, không hạ giá “từ”, không tăng số màu xanh hoặc facet công khai.
4. **Phân biệt khám phá và mua ngay:** Khi bỏ điều kiện còn hàng và không xét địa chỉ, An có thể xuất hiện cho xanh-M nhưng A-X-M được ghi hết hàng và không thể thêm ngay như còn lượng.
5. **Số lượng có tác động:** Khi yêu cầu mua hai chiếc B-X-M và chỉ còn một chiếc có thể bán, kết quả mua ngay theo lượng hai không coi đó là đủ. Nếu vẫn giới thiệu sản phẩm, phải ghi rõ lượng tối đa hoặc thiếu lượng theo chính sách đã chốt.
6. **Nhóm không nhân kết quả:** Với xanh hoặc đen-M giá tối đa 300.000đ, mua một chiếc, giao A, có ba thẻ sản phẩm; Bình có hai biến thể phù hợp nhưng chỉ một thẻ.
7. **Khoảng giá theo tập khớp:** Trong ca trên, Bình có khoảng 240.000–290.000đ; trong ca chỉ xanh-M, giá cho lựa chọn khớp là 290.000đ.
8. **Facet không cộng sai:** Với cỡ M, giá tối đa 300.000đ, mua một chiếc, giao A, facet đếm sản phẩm cho xanh bằng 1 và đen bằng 3; tổng kết quả không được suy ra bằng phép cộng hai số này.
9. **Sắp xếp sau nhóm:** Tìm đen-M theo giá tăng, cỡ trang hai sản phẩm: trang đầu là Cát/Bình, trang sau là An, không lặp Bình vì có nhiều biến thể.
10. **Chuyển lựa chọn có giải thích:** Từ thẻ An đen-M, khách chọn xanh; giao diện không âm thầm đổi M thành L hoặc tiếp tục dùng trạng thái mua của đen-M.
11. **Liên kết đúng ý định:** Mở kết quả mã A-X-L đưa tới xanh-L. Nếu biến thể ngừng bán trước khi mở, trang thông báo thay đổi và không tự xác nhận tổ hợp khác.
12. **Tranh chiếc cuối:** Hai khách cùng thấy B-X-M còn một chiếc; tại điểm đặt chỉ tối đa một chiếc được chấp nhận. Khách còn lại không tự nhận B-D-M.
13. **Gửi lại cùng giao dịch:** Lặp cùng mã đặt và cùng nội dung trả cùng kết quả cũ, không giữ hoặc thu thêm. Cùng mã nhưng đổi biến thể được nhận diện là nội dung xung đột.
14. **Ưu đãi chưa đủ điều kiện:** Một giá sau giảm có điều kiện giỏ không được dùng để đưa biến thể vượt trần vào kết quả lọc theo giá trước giảm. Nếu giao diện có giá dự kiến, giả định được hiển thị rõ.
15. **Hoàn một phần không theo thẻ gộp:** Với ca riêng ở mục 10, trả một B-X-M có quyền hoàn 270.000đ tiền hàng; B-D-M vẫn là dòng được giữ. Gửi lại yêu cầu hoàn không tạo khoản hoàn thứ hai.
16. **Cập nhật dữ liệu không xóa lịch sử:** Giá tìm kiếm hoặc trạng thái bán thay đổi sau mua không sửa phân bổ giá đã chấp nhận, mã biến thể của dòng cũ hoặc quyền hoàn được tính từ giao dịch gốc.

Mỗi ca kiểm thử cần chỉ ra dữ liệu đầu vào, thời điểm thay đổi, ngữ cảnh và kết quả quan sát. Riêng ca đồng thời phải kiểm tổng lượng chấp nhận và các hiệu ứng giữ/thu tiền, không chỉ kiểm thông báo ở hai màn hình.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa đặc tả |
|---|---|---|
| Dùng các danh sách màu/cỡ độc lập ở sản phẩm cha để quyết định khớp | Tạo tổ hợp không tồn tại hoặc không thể mua | Yêu cầu có cùng một biến thể làm chứng cho toàn bộ điều kiện |
| Gộp thẻ nhưng vẫn đếm SKU | Số kết quả không khớp danh sách, trang bị hụt hoặc lặp | Chốt đơn vị đếm và phân trang sau nhóm |
| Lấy giá nhỏ nhất toàn sản phẩm cho mọi bộ lọc | Khách bấm vào không mua được lựa chọn mong muốn ở giá đã thấy | Tính theo tập khớp hoặc ghi rõ giá của lựa chọn khác |
| Chọn ảnh và tồn độc lập với biến thể đại diện | Thẻ mô tả một lời hứa không thể thực hiện | Cùng mã đại diện dẫn xuất ảnh, thuộc tính, giá và hành động |
| Coi có một đơn vị là đủ cho yêu cầu bất kỳ | Kết quả “mua được” dù lượng khách muốn không đủ | Đưa số lượng yêu cầu vào ngữ cảnh và phân biệt đủ/một phần/không đủ |
| Ẩn biến thể ở trang chi tiết nhưng vẫn dùng trong facet | Lộ dữ liệu chưa công bố và tạo lối điều hướng cụt | Áp dụng phạm vi công bố trước mọi tổng hợp công khai |
| Đổi biến thể khi gửi lại yêu cầu nhưng giữ nguyên mã giao dịch | Tạo đơn sai hoặc giữ trùng vì hiểu nhầm nội dung mới | So sánh nội dung ổn định của giao dịch, phát hiện xung đột |
| Lưu đơn ở cấp sản phẩm cha | Không biết đã bán màu/cỡ nào, hoàn sai tiền và sai lượng | Bảo toàn mã biến thể, lượng và phân bổ tiền ở dòng giao dịch |
| Hiểu số tồn tìm kiếm là giữ chỗ | Hứa cùng chiếc cuối cho nhiều khách | Tách quan sát khỏi cam kết; xử lý đồng thời tại điểm chấp nhận |
| Trộn ngữ cảnh giá cũ và mới | Không đối chiếu được giá khách đã chấp nhận | Ghi rõ mốc, điều kiện và sự xác nhận khi thay đổi giá/giỏ |

## Bài thực hành

### Bài 1. Kiểm tra kết quả gộp và giá đại diện

Dùng nguyên bảng ở mục 4. Khách tại địa chỉ A tìm cỡ M, chọn xanh hoặc đen, giá một chiếc không quá 300.000đ, muốn mua ngay một chiếc. Danh sách gộp theo sản phẩm; đại diện là biến thể rẻ nhất trong tập khớp, sắp xếp tăng theo giá đại diện.

1. Liệt kê tập biến thể khớp của từng sản phẩm.
2. Cho biết số thẻ, thứ tự thẻ và giá đại diện.
3. Nếu khách đổi thành chỉ màu xanh, tập kết quả thay đổi thế nào? Giá 240.000đ có còn là giá đại diện hợp lệ của Bình không?
4. Viết một ca kiểm thử để ngăn D-X-M làm lộ thông tin qua giá “từ”.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. An có A-D-M; Bình có B-X-M và B-D-M; Cát có C-D-M; Dương không có biến thể khớp. A-X-M hết hàng, C-X-M không giao A, D-X-M không công bố, D-D-M vượt giá.
2. Có ba thẻ: Cát đại diện C-D-M 230.000đ; Bình đại diện B-D-M 240.000đ; An đại diện A-D-M 300.000đ.
3. Chỉ Bình còn khớp qua B-X-M, giá đại diện là 290.000đ. Giá 240.000đ của đen-M không còn thuộc tập khớp, chỉ có thể là thông tin phụ của lựa chọn khác với nhãn rõ.
4. Với người xem công khai, khi tìm xanh-M hoặc đọc giá thấp nhất của Dương, D-X-M không tham gia kết quả/giá/số màu; Dương không xuất hiện cho truy vấn này. Không chỉ kiểm việc thiếu nút chọn D-X-M ở trang chi tiết.

</details>

### Bài 2. Phân trang và số đếm không cùng nghĩa

Cũng dùng bảng ở mục 4, đặt cỡ M, giá tối đa 300.000đ, mua một chiếc, giao A. Facet màu đếm số sản phẩm thỏa khi bổ sung màu tương ứng; tạm chưa chọn màu. Danh sách gộp theo sản phẩm. Khi khách chọn đen, danh sách sắp xếp tăng theo giá biến thể khớp, cỡ trang hai thẻ.

1. Tính số đếm xanh và đen. Vì sao tổng của chúng không phải tổng số sản phẩm?
2. Khi chọn đen, viết hai trang kỳ vọng.
3. Nếu bộ phận tìm kiếm đề nghị lấy hai SKU đầu rồi mới gộp, nêu một rủi ro và viết quy tắc đầu ra cần bảo vệ.
4. Nếu khách đổi địa chỉ sang nơi C-X-M được phục vụ, trong khi các dữ kiện khác giữ nguyên, cần tính lại những gì? Không giả định rằng mọi biến thể khác cũng được phục vụ ở địa chỉ mới.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Xanh bằng 1, đen bằng 3. Bình thuộc cả hai tập nên cộng hai số sẽ đếm Bình hai lần. Tổng sản phẩm cho truy vấn chưa chọn màu là 3 trong ngữ cảnh A.
2. Trang 1: Cát/C-D-M 230.000đ và Bình/B-D-M 240.000đ. Trang 2: An/A-D-M 300.000đ.
3. Hai SKU có thể thuộc cùng một sản phẩm, làm một trang chỉ còn một thẻ và khiến sản phẩm đó lặp ở trang khác. Quy tắc đầu ra: tối đa hai sản phẩm khác nhau trên mỗi trang đầy đủ, một sản phẩm không lặp trong cùng phiên danh sách và tổng đếm theo sản phẩm sau nhóm. Không buộc một thuật toán nội bộ cụ thể.
4. Tính lại tập khớp theo khả năng giao của từng biến thể, số đếm facet, số kết quả, đại diện, giá theo tập khớp và phân trang. Chỉ biết C-X-M đổi từ không được phục vụ sang được phục vụ chưa đủ để kết luận mọi kết quả ở địa chỉ mới; phải có dữ kiện phục vụ của các biến thể còn lại.

</details>

### Bài 3. Từ chiếc cuối tới hoàn một phần

Đây là ca độc lập, không cộng dồn với giao dịch ở mục 10. Sản phẩm P có P-X-M giá 300.000đ/chiếc và P-D-M giá 400.000đ/chiếc, đều công bố và giao được địa chỉ khách. P-X-M chỉ còn một chiếc có thể bán, P-D-M có ba chiếc. Hai khách K1/K2 cùng thấy thẻ P. K1 đặt một X-M và một D-M; ưu đãi giỏ giảm cố định 70.000đ khi đủ 700.000đ, phân bổ theo giá trị dòng. K2 chỉ muốn một X-M. Không có phí giao, thuế tách riêng hay nguồn tiền khác. Cửa hàng không bán vượt, không tự thay biến thể và bảo lưu ưu đãi của phần giữ lại khi trả một phần.

1. K1 được chấp nhận và giữ X-M trước K2. K2 phải nhận kết quả gì, hệ thống có được tự tạo dòng D-M thay không?
2. K1 gửi lại cùng mã đặt và cùng nội dung hai lần. Nêu các hiệu ứng không được lặp. Nếu đổi X-M thành D-M nhưng dùng lại mã cũ thì sao?
3. Tính phân bổ giảm và thực trả của hai dòng K1.
4. Sau thanh toán và giao, yêu cầu trả P-X-M của K1 được chấp nhận. Tính quyền hoàn tiền hàng, số tiền còn giữ sau khi hoàn thành công; nêu dữ liệu giúp không hoàn trùng.
5. Khi hàng trả về kho nhưng chưa qua kiểm tra, kết quả mua ngay có được tự tăng lượng X-M không?

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. K2 không được chấp nhận X-M vì không còn đủ lượng; không tự dùng D-M dù cùng thẻ sản phẩm P. Có thể trình bày lựa chọn thay thế để K2 tự xác nhận trong ngữ cảnh mới.
2. Chỉ có một đơn được chấp nhận, một lần giữ một X-M và một D-M theo giao dịch gốc, không tạo khoản thu bổ sung do gửi lại. Cùng mã nhưng đổi mã biến thể là nội dung xung đột, cần từ chối hoặc xử lý theo chính sách xung đột đã công bố, không coi là lần lặp tương đương.
3. Tổng trước giảm 700.000đ. X-M được phân bổ 30.000đ giảm, thực trả 270.000đ; D-M được phân bổ 40.000đ giảm, thực trả 360.000đ. Tổng thu 630.000đ.
4. Quyền hoàn X-M là 270.000đ. Sau khi hoàn thành công, phần khách giữ là D-M với thực trả 360.000đ; 270.000đ cộng 360.000đ bằng 630.000đ. Cần gắn yêu cầu trả với dòng, mã biến thể, số lượng, phân bổ gốc; theo dõi nghĩa vụ hoàn, tham chiếu xử lý và hoàn lũy kế. Việc nhận lại cùng yêu cầu không được mở một nghĩa vụ hoàn mới cho cùng lượng.
5. Không. Lượng có thể bán chỉ tăng theo kết quả kiểm tra và quyết định cho phép bán lại. Hoàn tiền, nhận hàng trả và đưa hàng về tồn bán được là các sự kiện khác nhau.

</details>

### Bài 4. Một biến thể, nhiều đề xuất bán và dữ kiện bị thiếu

Ca độc lập bán bình nước, giá là tiền hàng cho một bình, chưa tính phí giao. Các sản phẩm cha đều công bố. Khách cần **màu xanh, dung tích đúng 750 ml, mua ngay hai bình cùng một biến thể từ một đề xuất bán, giao A, giá mỗi bình tối đa 300.000đ**. Không ghép lượng của nhiều đề xuất; thiếu bằng chứng giao được xem là chưa đủ điều kiện xuất hiện trong tập mua ngay, không kết luận chắc chắn là không phục vụ. Danh sách gộp sản phẩm, đại diện là đề xuất rẻ nhất đủ điều kiện; bằng giá dùng mã đề xuất tăng dần.

| Sản phẩm | Biến thể | Màu / dung tích | Đề xuất bán | Giá mỗi bình | Lượng có thể bán | Công bố biến thể | Giao A |
|---|---|---|---|---:|---:|---|---|
| Hạ | H-X-750 | Xanh / 750 ml | S1-H | 250.000đ | 4 | Có | Không |
| Hạ | H-X-750 | Xanh / 750 ml | S2-H | 290.000đ | 2 | Có | Có |
| Hạ | H-D-750 | Đen / 750 ml | S1-HD | 230.000đ | 5 | Có | Có |
| Lam | L-X-750 | Xanh / 750 ml | S1-L | 280.000đ | 1 | Có | Có |
| Lam | L-X-1000 | Xanh / 1.000 ml | S1-LL | 270.000đ | 3 | Có | Có |
| Mây | M-X-750 | Xanh / 750 ml | S1-M | 220.000đ | 5 | Không | Có |
| Nắng | N-X-750 | Xanh / 750 ml | S1-N | 295.000đ | 2 | Có | Chưa có dữ kiện |

1. Lập tập biến thể và đề xuất đủ điều kiện; ghi số thẻ, đại diện, giá mỗi bình và tiền hàng hai bình được phép hiển thị.
2. Nêu lý do loại từng đề xuất còn lại. Có được ghép giá S1-H với giao hàng S2-H hoặc lấy dung tích của L-X-750 cùng tồn L-X-1000 không?
3. Trong một nhánh độc lập, chỉ đổi S2-H từ hai bình có thể bán thành một, còn dữ kiện khác giữ nguyên. Kết quả mua ngay là gì? Viết thông điệp không làm lộ M-X-750 và không nói chắc Nắng không giao A.
4. Viết bốn tiêu chí Given–When–Then bao phủ đồng nhất đề xuất, lượng hai bình, dữ kiện giao thiếu và việc mở đúng biến thể/đề xuất từ thẻ.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Chỉ Hạ có bằng chứng H-X-750 qua S2-H. Có một thẻ, đại diện H-X-750/S2-H, giá mỗi bình 290.000đ; tiền hàng hai bình là 580.000đ, chưa phải tổng thanh toán có phí giao. Giá 250.000đ không hợp lệ cho lựa chọn giao A.
2. S1-H không giao A; S1-HD sai màu; S1-L thiếu lượng hai; S1-LL sai dung tích; S1-M không công bố; S1-N thiếu dữ kiện giao. Mỗi lựa chọn phải đồng thời thỏa điều kiện nên không ghép giữa nhà bán hay giữa hai biến thể. Dung tích 1.000 ml không tự được hiểu là “tốt hơn” yêu cầu đúng 750 ml.
3. Không còn kết quả xác nhận phù hợp mua ngay hai bình. Thông điệp ví dụ: “Chưa có lựa chọn được xác nhận đủ hai bình xanh 750 ml để giao tới A trong mức giá này. Bạn có thể đổi số lượng hoặc yêu cầu kiểm tra khả năng giao của lựa chọn đang thiếu thông tin.” Không hé lộ biến thể ẩn, không âm thầm giảm lượng và không biến trạng thái chưa biết của Nắng thành từ chối giao chắc chắn.
4. **AC-1:** Given S1-H rẻ nhưng không giao A, S2-H giao A và đủ hai; When hiển thị Hạ; Then ảnh/thuộc tính/mã theo H-X-750 và giá 290.000đ theo S2-H, không có lời hứa mua ở 250.000đ. **AC-2:** Given nhánh S2-H chỉ còn một và nhu cầu là hai; When lọc mua ngay; Then Hạ không thuộc tập xác nhận phù hợp, không gộp lượng từ S1-H. **AC-3:** Given S1-N chưa có dữ kiện giao; When đánh giá; Then không xác nhận đủ điều kiện mua ngay, đồng thời không ghi lý do chắc chắn “không giao A”. **AC-4:** Given khách mở thẻ Hạ/S2-H ở nhánh đủ lượng; When sang chi tiết; Then mở H-X-750 và S2-H, đọc lại giá/lượng/giao; nếu thay đổi phải báo và yêu cầu xác nhận mới thay vì tự chọn S1-H.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sản phẩm có màu xanh và cỡ M chưa đủ để kết luận có xanh-M phù hợp?
2. Đơn vị hiển thị là sản phẩm có bắt buộc đơn vị đếm cạnh từng bộ lọc cũng là sản phẩm không? Cần chốt điều gì?
3. Khi nào mức giá thấp nhất toàn sản phẩm không thể dùng làm giá đại diện của kết quả hiện tại?
4. “Tổ hợp không tồn tại”, “tổ hợp hết hàng” và “biến thể không công bố” khác nhau thế nào đối với hành động của khách?
5. Vì sao một phiên kết quả ổn định không bảo đảm giữ được chiếc cuối khi khách chốt đơn?
6. Sau mua, thay đổi tập biến thể khớp hoặc giá trên thẻ có được làm đổi số tiền hoàn cho dòng đã trả không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Màu và cỡ có thể thuộc hai biến thể khác nhau; ngay cả xanh-M tồn tại vẫn cần cùng biến thể/đề xuất đạt giá, lượng, công bố và giao trong ngữ cảnh hiện tại. Bằng chứng là tổ hợp thật cùng thỏa, không phải hợp của các danh sách thuộc tính.
2. Không bắt buộc, nhưng phải nêu đơn vị và chính sách giữ/bỏ bộ lọc rõ ràng. Đếm biến thể, màu hoặc đề xuất đều có nghĩa khác đếm sản phẩm; số facet không được tự cộng thành tổng sản phẩm khi các tập giao nhau.
3. Khi biến thể tạo giá thấp nhất không nằm trong tập khớp, không công bố hoặc không có đề xuất phù hợp ngữ cảnh. Có thể giới thiệu giá của lựa chọn khác với nhãn tách biệt, không dùng nó để hứa giá cho tổ hợp khách đang tìm.
4. Không tồn tại nghĩa là danh mục không có tổ hợp đó; hết hàng nghĩa là có tổ hợp nhưng chưa mua được lượng hiện tại; không công bố nghĩa là người xem không được nhận thông tin về lựa chọn đó. Chờ báo có hàng chỉ phù hợp nếu có tổ hợp và cửa hàng hỗ trợ; biến thể ẩn không được hé qua giá/facet.
5. Phiên tìm kiếm ổn định chỉ bảo vệ cách xem danh sách, không giữ lượng cho từng người. Tại quyết định chấp nhận phải kiểm và giữ lượng nhất quán với giao dịch đang cạnh tranh; kết quả cũ không có quyền cho phép bán vượt.
6. Không. Quyền hoàn bám mã biến thể, lượng được trả và thực trả phân bổ của giao dịch đã chấp nhận, theo chính sách áp dụng cho đơn đó. Thẻ hiện tại phục vụ khám phá mới, không viết lại lịch sử; trạng thái đã hoàn còn cần bằng chứng kết quả tiền thực tế.

</details>

## Checklist nghiệm thu

- [ ] Chốt riêng đơn vị khớp, hiển thị, đếm và giao dịch; kiểm được một sản phẩm không nhân thẻ ngoài chính sách.
- [ ] Mỗi kết quả có ít nhất một biến thể/đề xuất cùng thỏa toàn bộ điều kiện bắt buộc trong đúng ngữ cảnh.
- [ ] Có ca màu/cỡ chéo, giá/tồn chéo và nhiều nhà bán để chứng minh không ghép bằng chứng giả.
- [ ] Phạm vi công bố áp dụng trước danh sách, giá thấp nhất, chấm màu, facet và liên kết; biến thể ẩn không rò qua tổng hợp.
- [ ] Đại diện thuộc tập khớp; ảnh, thuộc tính, giá, nhãn và hành động đều bám cùng mã đại diện/đề xuất.
- [ ] Giá đơn vị, khoảng giá và tiền hàng cho lượng yêu cầu được ghi đúng phạm vi; ưu đãi giỏ chưa đủ điều kiện không trở thành giá chắc chắn.
- [ ] Facet có định nghĩa đơn vị và giữ/bỏ bộ lọc; bộ dữ liệu chứng minh các tập giao nhau không bị cộng thành tổng sai.
- [ ] Sắp xếp, tiêu chí đồng hạng, tổng đếm và phân trang nhất quán sau nhóm; đổi ngữ cảnh xử lý lại vị trí trang.
- [ ] Liên kết mở đúng mã biến thể/đề xuất; trạng thái đổi trước mua được thông báo, không âm thầm đổi tổ hợp hoặc nhà bán.
- [ ] Kiểm thử tranh chiếc cuối và yêu cầu gửi lại; tổng lượng được chấp nhận không vượt lượng hợp lệ, không giữ/thu trùng.
- [ ] Dòng đơn bảo toàn biến thể, lượng và phân bổ tiền gốc; hoàn một phần có nghĩa vụ và tham chiếu chống lặp riêng.
- [ ] Phân biệt dữ kiện thiếu, không phù hợp, hết hàng và không công bố; phần thay thế không được cộng vào tập đáp ứng hoặc tự đặt thay khách.

## Kết luận

Kết quả tìm kiếm gộp theo sản phẩm chỉ đáng tin khi luôn truy ngược được biến thể nào đáp ứng yêu cầu. Cùng một biến thể phải làm chứng cho thuộc tính, giá và điều kiện mua bắt buộc; đại diện, số đếm, sắp xếp và điều hướng phải theo cùng phạm vi đã chốt. Khi khách giao dịch, đơn vị cần bảo toàn là biến thể ở từng dòng cùng số lượng và tiền đã được xác nhận. Nhờ vậy, một thẻ sản phẩm thuận tiện để khám phá không biến thành một lời hứa mơ hồ lúc giữ chiếc cuối, gửi lại yêu cầu hoặc hoàn một phần.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để đối chiếu mô hình biến thể và cách trình bày; chính sách nghiệp vụ của các ca học tập trong bài là giả định được nêu riêng, không phải tuyên bố mọi nền tảng đều thực thi giống nhau.

1. [Shopify Help Center — Variants](https://help.shopify.com/en/manual/products/variants): Tra cứu tổ hợp tùy chọn tạo thành biến thể, dữ liệu riêng và phạm vi công bố theo kênh/catalog.
2. [Shopify Developers — Support product variants](https://shopify.dev/docs/storefronts/themes/product-merchandising/variants): Tra cứu liên kết tới biến thể, lựa chọn biến thể và đồng bộ ảnh/giá với biến thể đang chọn.
3. [Shopify Developers — Storefront filtering](https://shopify.dev/docs/storefronts/themes/navigation-search/filtering/storefront-filtering): Tra cứu bộ lọc cấp sản phẩm/biến thể, giá, khả dụng và quan hệ AND giữa bộ lọc, OR giữa giá trị.
4. [Shopify Developers — Search template](https://shopify.dev/docs/storefronts/themes/architecture/templates/search): Tra cứu phạm vi trang kết quả tìm kiếm, dữ liệu truy vấn và kết quả hiển thị để đối chiếu hợp đồng giao diện.
