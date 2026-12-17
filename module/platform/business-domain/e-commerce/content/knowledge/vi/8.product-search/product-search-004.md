# Xác định ý nghĩa nghiệp vụ của từng lựa chọn sắp xếp

> **Trọng tâm:** Đặc tả lời hứa của từng lựa chọn sắp xếp bằng tập hàng, khóa so sánh, ngữ cảnh và thứ tự có thể kiểm chứng. **Nguyên tắc cốt lõi:** Nhãn, giá và thứ hạng phải cùng phản ánh đúng quyền mua đang xét; một vị trí trong danh sách không giữ tồn, xác nhận ưu đãi hay thay căn cứ hoàn tiền của giao dịch cũ.

## Mục tiêu học tập

- Phân biệt đơn vị sản phẩm, biến thể và đề xuất bán khi xác định khóa sắp xếp.
- Thiết kế hợp đồng cho giá, mức phù hợp, độ mới, bán chạy, đánh giá và mức giảm, gồm quy tắc hòa và dữ liệu thiếu.
- Tính thứ tự đầy đủ từ dữ liệu mẫu; chỉ ra ảnh hưởng của giá thành viên, biến thể khớp và phân bổ ưu đãi.
- Kiểm chứng thay đổi ngữ cảnh, phân trang và phiên dữ liệu mà không đánh tráo lời hứa đang hiển thị.
- Xử lý chiếc cuối, yêu cầu gửi lại và hoàn một phần mà không biến thứ hạng thành cam kết giao dịch.

## 1. Sắp xếp là một lời hứa với người mua

Khi khách chọn **Giá thấp đến cao**, họ không chỉ yêu cầu đổi vị trí các thẻ sản phẩm. Họ đang tin rằng giá trên các thẻ là những mức giá có thể so sánh trong cùng điều kiện mua. Nếu sản phẩm đứng đầu nhờ giá của màu khác, cỡ khác hoặc ưu đãi khách không được dùng, danh sách có thể đúng về phép so sánh số nhưng sai về nghiệp vụ.

Tương tự, **Bán chạy** phải nói rõ đang đếm lượt đặt, lượng đã thanh toán hay lượng còn được giữ sau hủy và trả. **Mới nhất** cần một mốc có nghĩa với người mua; chỉnh một lỗi chính tả hoặc nhập thêm hàng không đương nhiên biến sản phẩm cũ thành sản phẩm mới. **Đánh giá cao** không thể đánh đồng một sản phẩm chưa có đánh giá với sản phẩm có điểm bằng không.

Bài này tập trung vào hợp đồng nghiệp vụ giữa nhãn sắp xếp, tập sản phẩm hợp lệ, dữ liệu dùng so sánh và thứ tự thực tế. Không lựa chọn công nghệ tìm kiếm, thiết kế công thức học máy hoặc trình bày lại kiến thức BA cơ bản.

Sau khi học, người phân tích cần lập được:

- Danh mục các lựa chọn sắp xếp và ý nghĩa cụ thể của từng lựa chọn.
- Đơn vị được xếp hạng, giá trị đại diện và điều kiện được tham gia danh sách.
- Chính sách xử lý hòa điểm, thiếu dữ liệu, thay đổi ngữ cảnh và phân trang.
- Bộ ví dụ có thứ tự đầu ra xác định được, kể cả khi giá, tồn hoặc ưu đãi thay đổi.
- Tiêu chí nghiệm thu phân biệt được lời hứa ở danh sách với cam kết lúc đặt hàng.

## 2. Chốt đơn vị và tập đủ điều kiện trước khi xếp thứ tự

### 2.1. Sản phẩm, biến thể hay đề xuất bán?

Ba danh sách có vẻ giống nhau nhưng cần hợp đồng khác nhau:

| Đơn vị trên mỗi thẻ | Khách đang so sánh | Hệ quả khi xác định khóa sắp xếp |
|---|---|---|
| Một sản phẩm với nhiều biến thể | Các mẫu hàng | Giá, tồn và ưu đãi phải lấy từ những biến thể khớp nhu cầu; thẻ cần chỉ rõ biến thể tạo ra mức giá đại diện |
| Một biến thể cụ thể | Các cấu hình có thể mua | So sánh giá, khả năng mua và điểm liên quan của đúng biến thể đó |
| Một đề xuất bán của nhà bán | Cùng hàng nhưng khác nhà bán/điều kiện | Phải làm rõ giá hàng, phí, khu vực giao và quyền lợi theo từng đề xuất; không mượn giá nhà bán A để xếp thẻ nhà bán B |

Trong bài này, danh sách ví dụ hiển thị **mỗi sản phẩm một thẻ**, nhưng chỉ xét các biến thể thỏa toàn bộ tiêu chí cứng của khách. Giá đại diện là mức thấp nhất có thể áp dụng cho một đơn vị thuộc tập biến thể khớp. Nếu dùng một chính sách khác, đặc tả phải thay cả cách tính lẫn nội dung thẻ; không chỉ sửa tên trường.

Ví dụ, khách tìm giày đen cỡ 40. Một sản phẩm có giày đỏ cỡ 40 giá 600.000đ và giày đen cỡ 40 giá 1.000.000đ. Với truy vấn này, không được dùng 600.000đ để đưa sản phẩm lên đầu danh sách giá tăng dần. Hai tiêu chí đen và cỡ 40 phải cùng đúng ở một biến thể, không lấy màu từ biến thể này và cỡ từ biến thể khác.

### 2.2. Lọc và sắp xếp làm hai việc khác nhau

**Lọc** quyết định hàng nào được tham gia. **Sắp xếp** quyết định thứ tự trong tập tham gia. Không được dùng sắp xếp để vô tình đưa hàng bị chặn bán, hàng không phục vụ địa chỉ hoặc nhà bán mất quyền nhận đơn trở lại danh sách được phép mua.

Một luồng hợp lý về nghĩa nghiệp vụ:

```mermaid
flowchart TD
    A["Nhu cầu và ngữ cảnh khách"] --> B["Xác định sản phẩm và biến thể khớp"]
    B --> C["Áp dụng điều kiện hiển thị và quyền mua"]
    C --> D["Tính giá trị đại diện trong cùng ngữ cảnh"]
    D --> E["Áp dụng lựa chọn sắp xếp đã công bố"]
    E --> F["Phá hòa bằng quy tắc ổn định"]
    F --> G["Phân trang và hiển thị căn cứ so sánh"]
    G --> H["Kiểm tra lại khi đưa vào giỏ và đặt hàng"]
```

Trình tự xử lý kỹ thuật có thể được tối ưu, nhưng kết quả phải tương đương với hợp đồng trên. Đặc biệt, lấy một trang rồi mới lọc hàng không đủ điều kiện có thể khiến khách thấy trang rỗng, thiếu sản phẩm hoặc hiểu sai thứ tự.

Có hai chính sách hợp lệ nhưng không được trộn lẫn:

1. **Ẩn hàng chưa thể mua:** Chỉ sắp xếp hàng đủ điều kiện trong ngữ cảnh hiện tại. Nếu khách bật “Còn hàng”, các biến thể không còn lượng khả dụng không được tạo giá đại diện.
2. **Vẫn cho khám phá hàng hết tồn:** Hàng hết tồn có thể xuất hiện với nhãn rõ ràng. Nếu đẩy toàn bộ hàng hết tồn xuống cuối, nhãn cần diễn đạt quy tắc kết hợp, chẳng hạn “Ưu tiên còn hàng, rồi giá tăng dần”. Không gọi đơn giản “Giá thấp đến cao” nếu thứ tự toàn danh sách không tăng theo giá.

### 2.3. Ngữ cảnh tối thiểu đi cùng một lần sắp xếp

| Thành phần | Vì sao có thể làm đổi thứ tự |
|---|---|
| Từ khóa, ngành hàng, bộ lọc, số lượng dự kiến | Thay tập biến thể khớp và điều kiện giá theo số lượng |
| Địa chỉ hoặc vùng giao đã biết | Thay quyền mua, phí nếu phí thuộc khóa, hoặc thời gian giao nếu xếp theo hạn nhận |
| Loại khách/quyền thành viên | Thay giá được dùng nếu chương trình đã được xác thực |
| Tiền tệ và cách trình bày thuế | Tránh so sánh các mức giá không cùng cơ sở |
| Mốc đánh giá dữ liệu | Xác định giá chương trình, lượng tồn và số đo bán hàng đang dùng |
| Phiên bản chính sách sắp xếp | Giải thích được vì sao cùng dữ liệu lại ra thứ tự khác sau khi thay quy tắc |

Không đưa thông tin cá nhân không cần thiết vào giao diện hoặc dấu vết. Để tái hiện một quyết định giá thành viên, thường cần biết nhóm quyền đã áp dụng và phiên bản chính sách, không cần công khai hồ sơ khách trên thẻ sản phẩm.

## 3. Một hợp đồng cho mỗi lựa chọn sắp xếp

Nhãn ngắn cần được hỗ trợ bởi định nghĩa chính xác trong đặc tả và phần giải thích phù hợp trên giao diện.

| Nhãn lựa chọn | Ý nghĩa cần chốt | Điều không được tự ngầm hiểu |
|---|---|---|
| Phù hợp nhất | Ưu tiên mức đáp ứng ý định tìm kiếm trong tập hợp lệ | Không mặc nhiên đồng nghĩa trả phí cao nhất hoặc bán chạy nhất |
| Giá thấp đến cao | Tăng dần theo giá so sánh của biến thể khớp, trong ngữ cảnh đã xác định | Không lấy giá rẻ nhất của mọi biến thể; không dùng mã chưa đủ điều kiện |
| Giá cao đến thấp | Giảm dần theo cùng một định nghĩa giá | Không đổi sang giá niêm yết chỉ vì chiều sắp xếp đảo lại |
| Mới nhất | Giảm dần theo mốc mới có ý nghĩa đã chọn | Không tự dùng ngày cập nhật hoặc ngày nhập tồn |
| Bán chạy | Giảm dần theo số đo bán hàng và cửa sổ đã công bố | Không mặc nhiên đếm mọi lượt tạo đơn hoặc trộn mọi khoảng thời gian |
| Đánh giá cao | Giảm dần theo điểm đánh giá hợp lệ, với xử lý số lượng và thiếu điểm | Không coi hàng chưa có đánh giá là hàng bị chấm 0 sao |
| Giảm giá nhiều | Giảm dần theo tỷ lệ hoặc số tiền giảm thực sự áp dụng, chọn một nghĩa rõ ràng | Tỷ lệ phần trăm và số tiền tuyệt đối không cùng một thứ tự |

Mỗi hợp đồng nên trả lời được ít nhất tám câu hỏi: xếp đối tượng gì; ai được tham gia; tính theo dữ liệu nào; tính ở mốc nào; tăng hay giảm; hòa thì làm gì; thiếu dữ liệu thì làm gì; hiển thị căn cứ nào để khách kiểm chứng.

Nếu danh mục không hỗ trợ một lựa chọn, nên ẩn hoặc vô hiệu hóa với lý do rõ. Không giữ lựa chọn “Đánh giá cao” rồi âm thầm chuyển sang thứ tự mặc định mà không cho khách biết. Nếu từ khóa mới không còn hỗ trợ lựa chọn cũ, giao diện cần phản ánh lựa chọn thực tế đang dùng.

## 4. Giá tăng hoặc giảm: cùng một cơ sở so sánh

### 4.1. Định nghĩa giá so sánh cho một đơn vị

Chính sách mẫu của bài:

> Giá so sánh là tiền hàng cho một đơn vị của biến thể khớp, cùng tiền tệ, theo cách trình bày thuế thống nhất; đã áp dụng giảm trực tiếp được xác định cho khách hiện tại. Chưa gồm phí giao theo giỏ, chưa trừ mã theo ngưỡng giỏ chưa hình thành và chưa trừ quyền lợi chưa được xác thực.

Đây là lựa chọn thiết kế phục vụ ví dụ, không phải quy tắc bắt buộc cho mọi cửa hàng. Nếu sản phẩm có giá bắt buộc theo gói hoặc số lượng tối thiểu, thẻ phải cho biết đơn vị mua và chi phí tối thiểu. Không xếp một thùng theo giá mỗi chai rồi hiển thị như khách có thể mua lẻ một chai.

Với sản phẩm có nhiều biến thể cùng khớp, cần thống nhất:

- Biến thể nào đủ điều kiện tạo giá đại diện.
- Khi nhiều biến thể cùng giá, ưu tiên biến thể nào và giữ liên kết sang biến thể đó thế nào.
- Có hiển thị “từ” hay khoảng giá không, và điều kiện để mức thấp nhất thực sự có thể mua.
- Khi biến thể rẻ nhất hết hàng, thẻ được tính lại ra sao.

Một mức “từ 100.000đ” chỉ áp dụng nếu mua ít nhất mười đơn vị không tương đương với giá 100.000đ cho nhu cầu một đơn vị. Nếu cho phép so sánh theo giá đơn vị ở ngưỡng mua khác nhau, giao diện phải gắn ngưỡng ngay cạnh giá và nhãn sắp xếp phải nói đúng cơ sở đó.

### 4.2. Khuyến mãi nào được tham gia khóa giá?

| Tình huống | Có dùng để giảm giá so sánh theo chính sách mẫu? | Căn cứ |
|---|---|---|
| Giảm trực tiếp công khai trên biến thể, còn hiệu lực, đủ số lượng một | Có | Quyền lợi xác định được cho giao dịch đang so sánh |
| Giá thành viên đã xác thực quyền và còn hiệu lực | Có | Ngữ cảnh khách đã đủ điều kiện; thẻ nêu rõ giá thành viên |
| Giá thành viên với khách chưa đăng nhập/xác thực | Không | Có thể giới thiệu quyền lợi riêng, không mượn giá đó để xếp kết quả như giá khách đang được mua |
| Mã giảm giỏ từ 1.500.000đ, chưa có giỏ được xét | Không | Một sản phẩm riêng chưa chứng minh đủ ngưỡng hoặc tổ hợp |
| Mã chỉ có số lượt hữu hạn, chưa giữ quyền dùng | Không coi là cam kết chắc chắn | Có thể hiển thị khả năng áp dụng với điều kiện; kiểm tra quyền ở điểm chốt |
| Hoàn tiền sau giao dịch bởi một bên khác | Không trừ vào giá trả ngay | Tiền khách cần trả và khoản có thể nhận sau là hai nghĩa khác nhau |

Nếu sản phẩm đứng đầu nhờ mã giảm chưa được xác nhận, khách có thể chỉ phát hiện giá thật sau khi đã dành thời gian chọn hàng. Đặc tả phải ngăn sai lệch ngay từ khóa sắp xếp, không chỉ thêm dòng chú thích ở trang thanh toán.

### 4.3. Giá hàng khác tổng tiền của giỏ

Giá tăng dần không phải lời hứa tổng chi tiêu thấp nhất nếu còn phí giao, phí dịch vụ, yêu cầu số lượng tối thiểu hoặc khuyến mãi theo tổ hợp. Có thể minh họa rõ sự khác biệt mà không làm phức tạp nhãn:

- A có tiền hàng 900.000đ và phí giao riêng 70.000đ.
- B có tiền hàng 950.000đ và phí giao riêng 10.000đ.
- Theo **giá hàng tăng dần**, A đứng trước B.
- Theo **tổng tạm tính một sản phẩm giao tới địa chỉ X**, B là 960.000đ, A là 970.000đ nên B đứng trước A.

Nếu cửa hàng có lựa chọn thứ hai, phải chốt địa chỉ, số lượng, phạm vi phí và cách xử lý phí chưa biết. Không dùng phí bằng 0 khi thực ra chưa tính được. Một giỏ nhiều nhà bán cũng không thể lấy một lần phí giao ở thẻ rồi nhân máy móc theo từng dòng.

### 4.4. Hòa giá và tiền tệ

Hai thẻ cùng giá cần quy tắc phá hòa ổn định, ví dụ điểm phù hợp giảm dần rồi mã sản phẩm tăng dần. Đây là quy tắc mẫu có chủ đích; cửa hàng có thể chọn khác nhưng phải kiểm thử được. Giữ cùng thứ tự khi tải lại một tập dữ liệu không đổi giúp khách so sánh và quay lại thẻ vừa xem.

Nếu hiển thị tiền sau làm tròn, cần chốt thứ tự dựa trên giá trị nào. Hai mức nội bộ khác nhau nhưng cùng hiện “1.000.000đ” có thể được coi hòa ở độ chính xác giá bán đã công bố. Không để thứ tự nhảy khó giải thích vì phần lẻ mà người mua không thể nhìn thấy. Với nhiều tiền tệ, cần một tiền tệ so sánh thống nhất cùng mốc chuyển đổi hoặc không cho trộn; tuyệt đối không so sánh trực tiếp hai con số khác đơn vị.

## 5. Phù hợp nhất: giải thích được ưu tiên mà không giả làm phép đo tuyệt đối

**Phù hợp nhất** thường là lựa chọn mặc định cho tìm kiếm có từ khóa. Điều quan trọng với BA không phải công thức kỹ thuật chi tiết, mà là các quan hệ ưu tiên và ràng buộc không được vi phạm.

Ví dụ chính sách có thể quy định:

1. Hàng phải qua điều kiện hiển thị và các bộ lọc cứng.
2. Mã biến thể khớp chính xác không bị hiểu thành một từ tên hàng ngẫu nhiên.
3. Hàng đáp ứng cùng một biến thể cho các thuộc tính bắt buộc được ưu tiên hơn hàng chỉ khớp từ rời rạc, nếu chính sách vẫn cho phép nhóm gần đúng xuất hiện.
4. Khi trả nhóm gần đúng, nhóm đó được phân biệt với kết quả khớp đủ; không âm thầm bỏ cỡ hoặc màu để có nhiều kết quả.
5. Một yếu tố thương mại bổ sung không được đảo ngược ràng buộc cứng của khách hoặc khiến thẻ nói sai căn cứ giá.

Không nên đưa ra một số điểm có vẻ tuyệt đối như “phù hợp 98%” nếu chưa có nghĩa có thể giải thích và kiểm chứng. Đặc tả có thể dùng nhóm ưu tiên cùng ví dụ thứ tự mong đợi thay vì giả định người mua hiểu một điểm kỹ thuật.

### 5.1. Cá nhân hóa và nội dung tài trợ

Nếu lịch sử hoặc quyền khách làm thay đổi thứ tự mặc định, cần ghi nhận phạm vi tác động và cách hành xử cho khách mới. Đừng để cùng lựa chọn **Giá thấp đến cao** bị cá nhân hóa đến mức thẻ đắt đứng trước thẻ rẻ mà không có quy tắc đã công bố.

Vị trí tài trợ không phải thứ hạng tự nhiên. Nếu có vị trí này, nó phải được nhận diện rõ và không làm sai thứ tự của phần được gọi là danh sách giá tăng dần. Một phương án là tách khu vực tài trợ khỏi danh sách đang sắp xếp. Một phương án khác cần nhãn và thiết kế khác đủ rõ để người mua không hiểu đó là kết quả của phép sắp xếp họ đã chọn.

## 6. Mới nhất: định nghĩa “mới” và ngăn làm mới giả

Các mốc có thể được chọn:

| Mốc | Phù hợp với lời hứa nào? | Nguy cơ nếu dùng sai |
|---|---|---|
| Lần đầu công bố để khách có thể mua trong kênh | “Mới mở bán” | Cần phân biệt giữa tạo bản nháp và thực sự mở bán |
| Ngày phát hành sản phẩm do nguồn xác định | “Mới phát hành” | Không phải lúc nào cũng có dữ liệu đáng tin hoặc cùng nghĩa giữa ngành hàng |
| Lần bổ sung biến thể khớp nhu cầu | “Mới có cấu hình này” | Không nên làm cả mẫu hàng cũ thành mẫu mới nếu giao diện không nói vậy |
| Lần có hàng lại | “Vừa có hàng lại” | Đây là một nhu cầu riêng, không đồng nghĩa mới ra mắt |
| Lần cập nhật mô tả | “Vừa cập nhật” trong một màn hình quản trị phù hợp | Không nên dùng thay mới mở bán ở màn hình khách |

Chính sách ví dụ trong bài chọn **lần đầu mở bán hợp lệ của sản phẩm trong kênh hiện tại**, không lấy ngày chỉnh sửa. Gỡ rồi bật lại hoặc thay ảnh không được đặt lại mốc này. Nhãn hướng tới khách là “Mới mở bán”.

Nếu một sản phẩm mở bán trước nhưng chỉ hôm nay có cỡ 40, hợp đồng sản phẩm vẫn dùng mốc mở bán sản phẩm. Muốn giúp khách khám phá cỡ vừa có, nên tạo tín hiệu hoặc lựa chọn riêng thay vì đánh tráo định nghĩa.

Khi thiếu ngày, sản phẩm không tự được gán ngày hiện tại. Có thể đặt cuối nhóm đã có mốc và theo dõi lỗi dữ liệu; nếu yêu cầu dữ liệu bắt buộc để nhận nhãn “mới”, sản phẩm thiếu mốc không được nhận nhãn đó. Mốc tương lai do đặt lịch chỉ có hiệu lực khi điều kiện hiển thị mở bán đã thỏa.

## 7. Bán chạy: chọn số đo, cửa sổ và ảnh hưởng của hủy/trả

### 7.1. Chọn một nghĩa có thể đối soát

Các số đo dưới đây có thể phục vụ mục tiêu khác nhau:

- **Lượt đặt:** Dễ phản ánh ý định nhưng gồm đơn chưa trả tiền, yêu cầu lặp và đơn bị hủy.
- **Số lượng đã thanh toán:** Gần giao dịch hơn nhưng vẫn có phần hủy hoặc trả.
- **Số lượng giữ lại của nhóm giao dịch:** Phản ánh lượng bán còn lại theo chính sách đã chọn; cập nhật khi có hủy/trả hợp lệ.
- **Doanh thu thực giữ lại:** Nhấn mạnh tiền, không đồng nghĩa nhiều đơn vị được mua.
- **Số người mua khác nhau:** Nhấn mạnh độ phủ người mua, cần quy tắc nhận diện và chống đếm lặp riêng.

Không đổi giữa các số đo mà giữ nguyên cùng nhãn/cùng báo cáo như thể không có thay đổi. Đặc biệt, hàng giá cao đứng đầu theo doanh thu không chứng minh được hàng đó bán nhiều đơn vị nhất.

### 7.2. Chính sách mẫu dùng trong bài

Giả sử cửa hàng chọn **số lượng đã thanh toán còn giữ lại**, tính theo sản phẩm, trong 30 ngày đã kết thúc trước mốc chụp dữ liệu. Cửa sổ dùng múi giờ cửa hàng, có mốc bắt đầu bao gồm và mốc kết thúc không bao gồm được lưu cụ thể. Đơn thuộc cửa sổ dựa trên thời điểm thanh toán đủ điều kiện, không phải thời điểm trả hàng.

Với mỗi sản phẩm:

```text
Q_ban_chay = Q_thanh_toan_trong_cua_so
            - Q_huy_thuoc_nhom_giao_dich_do
            - Q_tra_hang_duoc_chap_thuan_thuoc_nhom_giao_dich_do
```

Ba lượng phải được chuẩn hóa để không trừ trùng cùng một đơn vị. Phần trả được chấp thuận chỉ có thể thuộc lượng chưa bị hủy và có quyền trả tương ứng. Những thay đổi được ghi nhận tới đúng mốc chụp dữ liệu; trả hàng còn chờ duyệt chưa làm giảm số đo theo chính sách này. Bồi hoàn thiện chí mà khách vẫn giữ hàng không bị hiểu thành một đơn vị trả hàng.

Ví dụ A có 120 đơn vị đã thanh toán trong cửa sổ, 10 đơn vị bị hủy và 5 đơn vị trả được chấp thuận, không chồng nhau. A có số đo 105. B có 110 đơn vị đã thanh toán, không hủy/trả nên số đo 110; B đứng trước A. Nếu dùng tổng tiền hoặc tổng lượt tạo đơn thì có thể ra kết quả khác, nhưng đó không phải hợp đồng này.

Một đơn đặt 100 sản phẩm nhưng chưa trả tiền không tăng số đo. Gửi lại một yêu cầu hoặc một thông báo thanh toán không tạo thêm 100 đơn vị. Với đơn chứa nhiều dòng, chỉ lượng thuộc đúng sản phẩm/biến thể được cộng. Trả một đơn vị của dòng ba đơn vị không xóa cả dòng khỏi số đo.

### 7.3. Tổng sản phẩm hay chỉ biến thể khớp?

Cửa hàng phải chọn rõ một trong hai:

- Tổng doanh số sản phẩm qua mọi biến thể, vì nhãn muốn mô tả mức phổ biến của mẫu hàng.
- Doanh số của riêng tập biến thể khớp truy vấn, vì nhãn muốn mô tả mức phổ biến của cấu hình đang tìm.

Bài này chọn phương án đầu và ghi rõ trên giải thích “theo tổng lượng sản phẩm bán còn giữ lại trong 30 ngày”. Giá vẫn lấy từ biến thể khớp, còn số đo bán chạy tổng hợp ở sản phẩm. Hai mức tổng hợp khác nhau này không mâu thuẫn nếu được công bố đúng; không được giải thích rằng cỡ 40 bán chạy nhất chỉ từ số liệu của cả mẫu.

### 7.4. Độ trễ không phải lý do được đổi nghĩa

Có thể dùng ảnh chụp dữ liệu cập nhật định kỳ. Đặc tả cần đặt thời hạn chấp nhận độ trễ và hiển thị mốc nếu người dùng cần hiểu. Nhãn nên tránh hứa “bán chạy ngay lúc này” khi số đo chỉ cập nhật theo ngày. Khi nguồn chưa cập nhật đúng hạn, không thay dữ liệu thiếu bằng 0 như thể sản phẩm thực sự không bán được; cần chính sách giữ bản hợp lệ trước hoặc thông báo lựa chọn tạm không sẵn sàng.

## 8. Đánh giá cao và giảm giá nhiều: tránh những thứ hạng gây hiểu nhầm

### 8.1. Điểm đánh giá và độ dày dữ liệu

Hợp đồng đơn giản có thể dùng điểm trung bình của các đánh giá đủ điều kiện hiển thị tại mốc chụp. Cần chốt cấp đánh giá sản phẩm hay nhà bán; không dùng điểm phục vụ của nhà bán làm điểm chất lượng sản phẩm nếu nhãn nói điều khác.

Ví dụ chính sách minh họa:

1. Chỉ dùng đánh giá đã được chấp nhận theo chính sách công bố của cửa hàng; nội dung bị loại khỏi hiển thị không tự động còn tham gia điểm mà không có định nghĩa riêng.
2. Sản phẩm có ít nhất một đánh giá hợp lệ đứng trong nhóm có điểm; nhóm chưa có điểm đặt sau.
3. So sánh điểm trung bình ở độ chính xác được công bố; hòa thì số đánh giá hợp lệ nhiều hơn đứng trước, sau đó điểm phù hợp và mã ổn định.
4. Hiển thị điểm cùng số đánh giá để khách thấy khác biệt giữa 5,0 từ một người và 4,9 từ hàng trăm người.

Theo chính sách này, 5,0 từ một đánh giá vẫn đứng trước 4,9 từ 200 đánh giá. Nếu cửa hàng muốn chống độ bất định của mẫu nhỏ bằng số đo điều chỉnh, phải đặt tên/giải thích phù hợp và cung cấp ví dụ. Không vừa hứa sắp đúng theo sao hiển thị vừa âm thầm dùng một điểm khác khiến 4,9 đứng trước 5,0.

Sản phẩm chưa có điểm không phải sản phẩm 0 sao. Dữ liệu lỗi không phải đánh giá thật; cần xử lý nhóm dữ liệu lỗi tách khỏi kết luận chất lượng hàng.

### 8.2. Tỷ lệ giảm và số tiền giảm

A từ 1.000.000đ còn 800.000đ: giảm 200.000đ, tương đương 20%. B từ 500.000đ còn 350.000đ: giảm 150.000đ, tương đương 30%.

- Nếu chọn **Tỷ lệ giảm cao nhất**, B đứng trước A.
- Nếu chọn **Số tiền giảm cao nhất**, A đứng trước B.
- Nếu chọn **Giá thấp đến cao**, B đứng trước A vì 350.000đ thấp hơn 800.000đ, không phải vì nhãn giảm giá.

Giá tham chiếu phải có định nghĩa và nguồn hợp lệ theo chính sách cửa hàng; không tự dựng giá gạch ngang để tạo phần trăm lớn. Bài này chỉ dùng số liệu giả định để phân tích cách sắp xếp, không xác nhận tính hợp lệ của bất kỳ cách quảng cáo giá nào ngoài thực tế.

Không tính tỷ lệ theo hai biến thể khác nhau. Với sản phẩm nhiều biến thể, nếu thẻ đại diện bởi biến thể X, tỷ lệ giảm cần thuộc X hoặc nhãn phải chỉ rõ đây là mức “giảm đến” của một biến thể khác và không được dùng như quyền lợi chắc chắn cho cấu hình khách đang tìm.

Với chương trình mua hai giảm thêm, không biến giá sau phân bổ của một giỏ giả định thành giá một đơn vị chắc chắn trên danh sách. Nếu hỗ trợ sắp xếp theo một cấu hình giỏ đã biết, phải giữ cùng cấu hình, điều kiện ưu đãi và đơn vị so sánh cho tất cả kết quả.

## 9. Sản phẩm mẫu: cùng tập hàng, nhiều thứ tự đúng khác nhau

### 9.1. Dữ kiện có thể tính độc lập

Khách vãng lai tìm **giày chạy bộ đen, cỡ 40, còn hàng**, một đôi. Các giá dưới đây là tiền hàng cùng cơ sở thuế, không gồm phí giao; không có quy tắc mua tối thiểu. Mọi sản phẩm đều qua điều kiện hiển thị và cùng ngành hàng. Trường “phù hợp” chỉ là số thứ tự ưu tiên do nhóm nghiệp vụ đã chốt cho ca, số lớn hơn được ưu tiên; không tuyên bố đây là công thức tìm kiếm dùng chung.

| Mã | Biến thể đen 40 khớp | Giá thường | Giảm trực tiếp công khai | Giá thành viên riêng | Tồn khả dụng | Ưu tiên phù hợp |
|---|---|---:|---:|---:|---:|---:|
| R1 | R1-B40 | 1.200.000đ | 10% | Không có | 1 | 95 |
| R2 | R2-B40 | 1.000.000đ | Không có | Không có | 2 | 90 |
| R3 | R3-B40 | 900.000đ | Không có | 765.000đ nếu xác thực thành viên | 3 | 80 |
| R4 | R4-B40 | 1.100.000đ | 10% | Không có | 1 | 85 |
| R5 | R5-B40 | 850.000đ | Không có | Không có | 0 | 92 |
| R6 | R6-B40 | 1.000.000đ | Không có | Không có | 4 | 88 |
| R7 | R7-B40 | 1.050.000đ | Không có | Không có | 2 | 82 |

R1 còn có biến thể đỏ 40 giá 800.000đ và đen 39 giá 700.000đ. R2 còn có đen 41 giá 650.000đ. Các biến thể thêm này đều không đáp ứng đồng thời màu đen và cỡ 40, nên không được làm giá đại diện cho truy vấn.

| Mã | Lần đầu mở bán trong kênh | Số lượng bán còn giữ lại 30 ngày | Điểm đánh giá công bố | Số đánh giá hợp lệ |
|---|---|---:|---:|---:|
| R1 | 01/06 của năm giả định | 105 | 4,8 | 120 |
| R2 | 05/06 của năm giả định | 110 | 4,7 | 200 |
| R3 | 10/06 của năm giả định | 80 | 5,0 | 1 |
| R4 | 08/06 của năm giả định | 100 | 4,8 | 150 |
| R5 | 12/06 của năm giả định | 150 | 4,9 | 80 |
| R6 | 03/06 của năm giả định | 110 | 4,7 | 100 |
| R7 | 11/06 của năm giả định | 0 | Chưa có điểm | 0 |

Các ngày chỉ là dữ kiện cùng năm trong bài tập; mốc chụp sau tất cả ngày mở bán trong bảng. Cửa sổ 30 ngày và quyền khách giữ nguyên trong toàn ca. Mọi số đo đã được cung cấp tại cùng mốc, không tự cộng thêm một cửa sổ khác.

### 9.2. Loại và tính đại diện trước khi xếp

R5 bị loại vì khách bật “Còn hàng” và biến thể khớp có tồn khả dụng bằng 0. Không được giữ R5 chỉ vì bán chạy hoặc đánh giá tốt. Sáu sản phẩm còn lại có giá so sánh:

| Mã | Cách tính | Giá dùng cho khách vãng lai |
|---|---|---:|
| R1 | 1.200.000 × 90% | 1.080.000đ |
| R2 | Giá thường, không lấy đen 41 | 1.000.000đ |
| R3 | Chưa xác thực thành viên | 900.000đ |
| R4 | 1.100.000 × 90% | 990.000đ |
| R6 | Giá thường | 1.000.000đ |
| R7 | Giá thường | 1.050.000đ |

Giả sử quy tắc phá hòa mặc định là ưu tiên phù hợp giảm dần rồi mã sản phẩm tăng dần. Riêng đánh giá cao dùng số đánh giá làm khóa phụ trước ưu tiên phù hợp. Riêng tỷ lệ giảm chỉ đưa nhóm có giảm công khai áp dụng được lên trước, rồi hòa theo ưu tiên phù hợp. Sản phẩm không có giảm vẫn được xem trong nhóm phía sau; không nhận nhãn phần trăm bằng 0 như một ưu đãi.

### 9.3. Các kết quả phải quan sát được

| Lựa chọn | Thứ tự kết quả | Điểm cần giải thích |
|---|---|---|
| Phù hợp nhất | R1, R2, R6, R4, R7, R3 | Theo ưu tiên phù hợp đã chốt, R5 không được trở lại |
| Giá thấp đến cao | R3, R4, R2, R6, R7, R1 | R2/R6 hòa 1.000.000đ; ưu tiên phù hợp đặt R2 trước |
| Giá cao đến thấp | R1, R7, R2, R6, R4, R3 | Chỉ đảo chiều khóa giá; quy tắc phá hòa không tự bị đảo |
| Mới mở bán | R7, R3, R4, R2, R6, R1 | Dùng lần đầu mở bán, không dùng lần cập nhật |
| Bán chạy | R2, R6, R1, R4, R3, R7 | R2/R6 hòa 110; phá hòa bằng ưu tiên phù hợp |
| Đánh giá cao | R3, R4, R1, R2, R6, R7 | R4 trước R1 nhờ số đánh giá; R7 chưa có điểm đặt cuối |
| Tỷ lệ giảm cao nhất | R1, R4, R2, R6, R7, R3 | R1/R4 cùng giảm công khai 10%; R3 không được dùng quyền thành viên chưa có |

Trong nhóm không giảm, ca này tiếp tục dùng ưu tiên phù hợp: R2, R6, R7, R3. Không dùng giá để phá hòa nếu hợp đồng đã chọn cách khác. Việc viết rõ thứ tự giúp phát hiện cả những sai khác nhỏ khó thấy khi chỉ kiểm tra sản phẩm đầu danh sách.

### 9.4. Ngữ cảnh thay đổi có kiểm soát

**Khách xác thực thành viên:** R3 có giá so sánh 765.000đ nếu đủ mọi điều kiện của chương trình. Giá trên thẻ và giải thích cần cập nhật cùng lúc. Trong dữ liệu này R3 vốn đã đứng đầu giá tăng nên thứ tự có thể không đổi; không vì không đổi thứ tự mà bỏ qua kiểm thử giá và nhãn. Quyền thành viên cũng không tự biến giảm 15% riêng của R3 thành ưu đãi công khai cho khách khác.

**R4 hết chiếc cuối:** Với bộ lọc còn hàng giữ nguyên, R4 ra khỏi tập đủ điều kiện của phiên kết quả mới. Giá tăng dần mới là R3, R2, R6, R7, R1. Không được dùng R4 như kết quả vẫn mua được chỉ vì bản danh sách cũ chưa được làm mới.

**Hết chương trình công khai của R1:** Giá R1 trở lại 1.200.000đ cho lần đánh giá sau. Không dùng một khóa giá sau giảm đã hết hạn nhưng hiển thị giá thường. Nếu đang xem phiên kết quả cũ, cần cách cập nhật hoặc thông báo giá đã đổi trước khi khách xác nhận giao dịch.

**R7 được chỉnh mô tả:** Không đổi mốc mới mở bán và không tăng số đo bán. **R5 có tồn lại:** Có thể tham gia phiên kết quả mới; không ghi lại mốc mở bán chỉ vì bổ sung tồn.

### 9.5. Gói bàn giao đầu-cuối và lý do thiết kế

Gói đặc tả hoàn chỉnh gồm bảng dữ liệu 9.1, bảng khóa 9.2, bảy thứ tự chuẩn 9.3 và các quy tắc chuyển tiếp sau. Mọi nhánh dưới đây là **ca kiểm thử độc lập**, bắt đầu từ dữ liệu vãng lai ban đầu; không lấy thay đổi thành viên hay hết tồn ở nhánh khác cộng vào cùng một ca. Chọn ba thẻ mỗi trang và mã phiên S1 để quan sát phân trang.

| Quy tắc | Cho trước và hành động | Đầu ra nghiệm thu cần lưu |
|---|---|---|
| TK-01 — Duyệt giá tăng | Vãng lai, còn hàng, giày đen 40, dữ liệu S1 không đổi | Trang một R3, R4, R2; trang hai R6, R7, R1. Mỗi thẻ lưu đúng biến thể, giá so sánh, khóa phá hòa và phiên S1; R5 không xuất hiện |
| TK-02 — Đổi lựa chọn | Đang trang hai S1, khách chọn đánh giá cao | Bắt đầu trang một của phiên dùng lựa chọn mới: R3, R4, R1; trang hai R2, R6, R7. R7 hiện chưa có đánh giá, không phải 0 sao |
| TK-03 — Xác thực quyền giá | Từ giá tăng vãng lai, khách đủ quyền thành viên R3 | Tạo ngữ cảnh mới, bắt đầu lại trang một; R3 hiện 765.000đ với nhãn thành viên, các khóa khác không đổi. Giá thay dù thứ tự sáu sản phẩm vẫn giữ nguyên |
| TK-04 — Chiếc cuối | Hai khách cùng thấy R4 một đôi trong S1, cùng yêu cầu mua | Chỉ tối đa một đôi được chấp nhận; người không giữ được nhận kết quả hiện hành và không bị thu như đơn thành công. Phiên mới với bộ lọc còn hàng loại R4; không xóa bằng chứng danh sách cũ để giả như khách chưa từng thấy |
| TK-05 — Gửi lại | Một yêu cầu mua R4 đã được chấp nhận trước đó | Cùng mã/cùng nội dung trả đúng giao dịch đã có và trạng thái hiện tại; không giữ hoặc thu thêm. Cùng mã/đổi nội dung trả xung đột, không thành đơn thứ hai |
| TK-06 — Sau giao dịch | Đơn R3/R6 độc lập theo dữ kiện mục 10.4 đã thu 1.710.000đ, R3 được chấp thuận trả | Nghĩa vụ hoàn R3 là 810.000đ; chỉ ghi đã hoàn khi có xác nhận thành công. R6 giữ 900.000đ; xác nhận gửi lại không làm tăng lũy kế. Điều chỉnh lượng bán của R3, nếu thuộc cửa sổ, độc lập với trạng thái hoàn tiền |

**Bốn quyết định thiết kế cần giải thích được:**

1. **Lọc trước rồi xác định khóa:** R5 bán nhiều vẫn không quay lại vì vi phạm điều kiện còn hàng. Cách này bảo vệ ý nghĩa “được tham gia”, thay vì dùng thứ hạng bù cho việc lọc sai.
2. **Khóa chính đổi chiều, khóa phụ giữ nghĩa:** R2 trước R6 cả ở giá tăng lẫn giá giảm vì hai giá hòa nhau. Đảo toàn bộ mảng sẽ đảo cả phá hòa và không còn đúng hợp đồng đã chốt.
3. **Lưu phiên để tái hiện, không lưu phiên để cấp quyền:** S1 giúp kiểm thứ tự xuyên trang. Kiểm tra tại điểm chấp nhận mới quyết định tồn, quyền ưu đãi và tiền; vì vậy TK-04 không mâu thuẫn với việc ảnh chụp vẫn có R4.
4. **Tách sự kiện bán khỏi nghĩa vụ tiền:** Trả được chấp thuận có thể đổi số đo bán chạy trước khi hoàn tiền có kết quả. Dùng hai dấu vết riêng ngăn việc nhãn bán chạy vô tình tuyên bố khách đã nhận lại tiền.

**Nhánh ngoại lệ cần bàn giao riêng:** Nếu nguồn số đo bán chạy đã quá hạn cập nhật theo thỏa thuận của cửa hàng, không thay mọi số bằng 0 rồi âm thầm xếp theo mới nhất. Chính sách của ca là tạm không cho chọn bán chạy, báo dữ liệu chưa sẵn sàng và giữ lựa chọn thực tế khách đang dùng. Nếu khách chủ động chọn giá tăng, tạo phiên mới tương ứng; lựa chọn trên giao diện, nhãn giải thích và thứ tự trả về phải cùng đổi. Mốc quá hạn cụ thể phải được chốt trong đặc tả vận hành trước triển khai, không suy ra từ cửa sổ 30 ngày.

## 10. Phân trang và thay đổi dữ liệu: giữ lời hứa trong cả hành trình

### 10.1. Đổi lựa chọn phải bắt đầu từ đầu danh sách

Khách ở trang ba của giá tăng dần rồi chọn mới nhất. Nếu giữ nguyên trang ba, họ bỏ qua hai trang mới nhất mà không biết. Theo chính sách mẫu, đổi lựa chọn, bộ lọc hoặc ngữ cảnh có ảnh hưởng đến thứ tự sẽ bắt đầu lại trang đầu và thể hiện trạng thái đang áp dụng.

Điều này cũng áp dụng khi địa chỉ khiến một phần hàng không được giao, xác thực thành viên làm đổi giá, hoặc số lượng dự kiến làm đổi ngưỡng mua. Nếu một thay đổi không ảnh hưởng tập và khóa, có thể giữ vị trí theo thiết kế; không được mặc định mọi thay đổi đều tương đương.

### 10.2. Chọn chính sách nhất quán cho một phiên kết quả

Có hai hướng cần quyết định có chủ đích:

- **Phiên ảnh chụp ổn định:** Các trang tiếp theo dùng cùng tập và khóa sắp xếp đã chụp trong thời hạn. Khách ít thấy trùng hoặc bỏ sót do sản phẩm mới chen vào. Tuy nhiên, quyền mua và giá vẫn cần kiểm tra lại tại điểm chốt; ảnh chụp danh sách không giữ tồn.
- **Danh sách cập nhật liên tục:** Mỗi lần tải dùng dữ liệu mới. Phải chấp nhận và giải thích nguy cơ vị trí thay đổi, đồng thời có quy tắc tránh lặp/nhảy kết quả phù hợp. Nếu không bảo đảm thứ tự xuyên trang, không hứa một chuyến duyệt là một ảnh chụp đầy đủ.

Bài này chọn ảnh chụp có hạn cho thứ tự và tập ban đầu, kèm chỉ báo/kiểm tra khả năng mua hiện hành khi cần. Khi ảnh chụp hết hạn hoặc ngữ cảnh đổi, bắt đầu phiên mới thay vì nối trang thuộc hai tập khác nhau. Không biến “ổn định” thành quyền tiếp tục mua hàng đã bị chặn chất lượng: lệnh chặn phải được tôn trọng ở điểm phát sinh cam kết, kể cả khi thẻ cũ còn xuất hiện như dữ liệu khám phá.

Đặc tả kỹ thuật có thể dùng phương tiện phân trang khác nhau; yêu cầu nghiệp vụ là xác định kết quả mong đợi khi có chèn, xóa, hòa khóa và thay giá, không bắt buộc một cấu trúc dữ liệu cụ thể.

### 10.3. Thứ hạng không giữ tồn hoặc bảo đảm ưu đãi

Hai khách cùng thấy R4 còn một đôi và cùng đứng thứ hai trong giá tăng dần. Việc thẻ xuất hiện ở vị trí thuận lợi không tạo quyền sở hữu tồn cho cả hai. Khi đặt hàng, hệ thống chỉ được chấp nhận lượng trong khả năng thực tế; kết quả có thể là một khách được mua, khách còn lại nhận giải thích và lựa chọn khác.

Yêu cầu đặt hàng gửi lại cùng mã và cùng nội dung phải trả kết quả cũ, không tạo đơn mới, giữ thêm tồn hoặc thu lại tiền. Thứ tự tìm kiếm không thay thế nhận diện yêu cầu ở điểm đặt. Nếu khách đổi số lượng nhưng gửi lại mã cũ, cần xử lý xung đột thay vì coi đó là bản lặp không đổi.

### 10.4. Giá đã dùng để sắp xếp không phải căn cứ tự tính lại khoản hoàn

Giả sử sau khi mua khách có đơn hai dòng: R3 giá gốc tại giao dịch 900.000đ và R6 giá gốc 1.000.000đ. Đơn được giảm **190.000đ theo tỷ lệ tiền hàng**, không có thuế/phí tách riêng trong ca này. Phân bổ giảm là 90.000đ cho R3, 100.000đ cho R6; thực trả lần lượt 810.000đ và 900.000đ, tổng 1.710.000đ.

Nếu khách trả một đôi R3 và chính sách giả định chấp thuận hoàn toàn bộ tiền hàng dòng đó, nghĩa vụ hoàn là **810.000đ**, không phải 900.000đ theo giá đang hiện ở danh sách và không phải giá thành viên mới 765.000đ. Phần R6 giữ lại không bị tự tính lại ưu đãi vì bài giả định bảo lưu phân bổ ban đầu khi trả một phần. Không có nghĩa vụ phí hay khoản khác trong ca này.

Sau khi bên thanh toán xác nhận khoản hoàn 810.000đ thành công, tiền hàng giữ ròng là 900.000đ. Nhận lại cùng thông báo không làm phát sinh một khoản hoàn thứ hai. Nếu mới yêu cầu hoàn nhưng chưa có kết quả, trạng thái vẫn là phải hoàn/đang xử lý, không ghi đã hoàn chỉ từ phép tính đúng.

Số đo bán chạy của R3 có thể giảm một đơn vị theo hợp đồng tại mục 7 khi trả hàng được chấp thuận và thuộc nhóm giao dịch trong cửa sổ. Việc giảm số đo không có nghĩa khoản hoàn tiền đã thành công; hai sự thật cần dấu vết độc lập.

## 11. Tiêu chí nghiệm thu và các lỗi cần chặn

### 11.1. Bộ tiêu chí có đầu vào và kết quả quan sát được

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| SX-01 | Tìm đen 40, R1 có các biến thể như mục 9 | Chọn giá tăng dần | R1 dùng 1.080.000đ, không dùng 700.000đ hoặc 800.000đ; thẻ dẫn đúng biến thể khớp |
| SX-02 | Khách vãng lai, R3 có giá thành viên 765.000đ | Xếp theo giá | Dùng 900.000đ và không trình bày giá thành viên như quyền đang có |
| SX-03 | Tập dữ liệu mẫu, còn hàng đang bật | Đổi giữa mọi lựa chọn | R5 luôn bị loại; sắp xếp không vượt điều kiện lọc |
| SX-04 | R2 và R6 cùng giá 1.000.000đ | Đảo chiều tăng/giảm giá | R2 vẫn trước R6 theo phá hòa đã chọn; không đảo toàn bộ danh sách một cách máy móc |
| SX-05 | Dữ liệu và ngữ cảnh không đổi | Tải lại cùng phiên | Các cặp hòa giữ thứ tự; không ngẫu nhiên đổi vị trí |
| SX-06 | Sản phẩm đã mở bán, chỉ sửa mô tả | Chọn mới mở bán | Mốc mới không bị đặt lại; vị trí không tăng chỉ vì sửa nội dung |
| SX-07 | A có 120 trả tiền, 10 hủy, 5 trả hợp lệ; B có 110 giữ lại | Chọn bán chạy | B trước A vì 110 lớn hơn 105, không dùng lượt tạo đơn |
| SX-08 | Đơn tạo chưa trả tiền và callback thanh toán đã nhận một lần | Tạo đơn đó hoặc nhận lại callback | Đơn chưa trả không tăng số đo; callback lặp không cộng thêm lượng |
| SX-09 | R4 4,8 từ 150 đánh giá; R1 4,8 từ 120 | Chọn đánh giá cao | R4 trước R1; điểm và số đánh giá trên thẻ khớp dữ liệu dùng xếp |
| SX-10 | R7 chưa có điểm | Chọn đánh giá cao | R7 thuộc nhóm chưa có điểm phía sau, không hiển thị thành 0 sao |
| SX-11 | A giảm 20%/200.000đ; B giảm 30%/150.000đ | Chọn từng loại giảm | Tỷ lệ giảm: B trước; số tiền giảm: A trước; hai nhãn không dùng chung nghĩa mập mờ |
| SX-12 | Khách ở trang ba giá tăng | Chọn mới mở bán hoặc thay ngữ cảnh làm đổi giá | Tạo phiên phù hợp và về trang đầu; không nối các trang từ hai thứ tự |
| SX-13 | Phiên ảnh chụp cũ có R4 một đôi, hai người cùng đặt | Hệ thống quyết định chấp nhận | Tối đa một đôi được cam kết; khách không thành công không bị thu tiền/giữ tồn như đã thành công |
| SX-14 | Yêu cầu đặt đã thành công | Gửi lại cùng mã/nội dung | Trả đúng giao dịch cũ, không tạo thêm cam kết; cùng mã/nội dung khác bị phát hiện xung đột |
| SX-15 | Đơn R3/R6 có phân bổ ở mục 10.4 | Trả R3 và xác nhận hoàn | Hoàn đúng 810.000đ, giữ 900.000đ tiền hàng R6; sự kiện lặp không hoàn trùng |
| SX-16 | Một khóa giá không tính được vì dữ liệu lỗi | Sắp xếp theo giá | Không coi giá thiếu là 0 để lên đầu; dùng chính sách thiếu dữ liệu đã chốt và báo đúng trạng thái |

Khi nghiệm thu, cần kiểm tra cả nhãn đang chọn, dữ liệu trên từng thẻ, thứ tự đầy đủ và kết quả sau tương tác. Chỉ kiểm tra sản phẩm đầu danh sách bỏ sót lỗi hòa khóa, sai biến thể hoặc xáo trộn ở trang sau.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa ở hợp đồng nghiệp vụ |
|---|---|---|
| Mỗi chiều giá lấy một trường khác nhau | Giá tăng và giá giảm không còn là hai cách nhìn cùng tập | Chốt một định nghĩa giá, chỉ đổi hướng khóa chính |
| Lấy giá rẻ nhất toàn sản phẩm | Khách tìm cỡ/màu cụ thể bị thu hút bằng cấu hình không mua | Lấy đại diện từ tập biến thể cùng khớp; hiển thị căn cứ |
| Đếm đơn nháp hoặc yêu cầu gửi lại là lượt bán | Bán chạy bị thổi phồng và dễ không đối soát được | Chọn sự kiện đủ điều kiện, đơn vị lượng và chống lặp |
| Dùng ngày cập nhật làm ngày mới mà không công bố | Nhà bán chỉnh nhẹ để đẩy vị trí; khách không khám phá đúng hàng mới | Phân biệt mở bán, cập nhật, bổ sung tồn và biến thể |
| Trộn điểm sản phẩm với điểm nhà bán | Thẻ có vẻ chất lượng tốt dù đang dùng một số đo khác | Xác định cấp đánh giá và giữ nhãn đúng nghĩa |
| Tự đặt giá thiếu, phí chưa biết hoặc điểm thiếu bằng 0 | Dữ liệu lỗi biến thành lợi thế hoặc đánh giá xấu giả | Giữ trạng thái chưa biết và chính sách nhóm riêng |
| Đưa vị trí trả phí vào giữa danh sách giá mà không phân biệt | Khách không thể hiểu vì sao giá không tăng dần | Tách/nhận diện vị trí tài trợ; giữ lời hứa phần tự nhiên |
| Giữ trang hiện tại sau khi đổi thứ tự | Khách bỏ qua kết quả đầu và tưởng lựa chọn không tác dụng | Quy định reset phiên/vị trí và hiển thị trạng thái |
| Dùng giá danh sách mới để tính hoàn của đơn cũ | Sai quyền lợi khách và có thể hoàn vượt thu | Bám thực trả, phân bổ dòng và hoàn lũy kế của giao dịch |

## Bài thực hành

### Bài 1. Khóa giá của biến thể khớp

Khách vãng lai tìm áo đen cỡ L, một chiếc, bật còn hàng. Mỗi sản phẩm một thẻ. Dữ kiện:

- A có đen L giá 500.000đ giảm công khai 10%, tồn hai; trắng L giá 300.000đ, tồn năm.
- B có đen L giá 420.000đ, tồn một; đen M giá 250.000đ, tồn ba.
- C có đen L giá 400.000đ, tồn không; đỏ L giá 200.000đ, tồn bốn.
- D có đen L giá 480.000đ, tồn một; thành viên đã xác thực được giá 390.000đ nhưng khách hiện tại chưa xác thực.

1. Xác định tập sản phẩm tham gia và giá đại diện cho khách hiện tại.
2. Viết thứ tự giá tăng và giá giảm.
3. Khách xác thực thành viên đủ điều kiện của D. Giá và thứ tự nào thay đổi?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. C bị loại vì biến thể khớp đen L hết tồn. A dùng 450.000đ, không dùng trắng L; B dùng 420.000đ, không dùng đen M; D dùng 480.000đ vì chưa có quyền thành viên.
2. Giá tăng: B, A, D. Giá giảm: D, A, B. Không có cặp hòa trong dữ liệu này.
3. D dùng 390.000đ và cần nhãn giá thành viên phù hợp. Giá tăng thành D, B, A; giá giảm thành A, B, D. Không đưa C lại vào danh sách vì xác thực thành viên không làm có tồn cho đen L.

</details>

### Bài 2. Bán chạy không phải doanh thu cao nhất

Cửa hàng dùng số lượng đã thanh toán còn giữ lại của nhóm giao dịch trong cửa sổ 30 ngày. Tất cả lượng dưới đây thuộc đúng cửa sổ và không chồng nhau giữa hủy với trả. Mốc cập nhật chung, không có dữ liệu thiếu.

| Sản phẩm | Lượng đã thanh toán | Lượng hủy | Lượng trả được chấp thuận | Giá bán một đơn vị tại giao dịch |
|---|---:|---:|---:|---:|
| P | 80 | 5 | 5 | 1.000.000đ |
| Q | 100 | 15 | 10 | 400.000đ |
| R | 72 | 0 | 0 | 2.000.000đ |

1. Tính số đo và viết thứ tự bán chạy.
2. Một callback của giao dịch P được gửi lại nguyên vẹn, chứa lượng hai đơn vị đã cộng trước đó. Số đo có tăng không?
3. Nếu nhóm kinh doanh muốn dùng tiền hàng giữ lại thay cho lượng, thứ tự theo số liệu này là gì, giả sử không có khoản giảm khác? Vì sao cần đổi đặc tả thay vì âm thầm thay công thức?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. P: 80 − 5 − 5 = 70. Q: 100 − 15 − 10 = 75. R: 72. Thứ tự theo lượng là Q, R, P.
2. Không. Callback lặp không đại diện một giao dịch/đơn vị bán mới; số đo P vẫn 70 theo dữ kiện.
3. P là 70.000.000đ; Q là 30.000.000đ; R là 144.000.000đ. Thứ tự theo tiền là R, P, Q. Đây là số đo khác và có thể trái kỳ vọng “mua nhiều nhất”; cần định nghĩa, nhãn/giải thích và bộ nghiệm thu phù hợp. Các phép tính chỉ dùng giả định giữ nguyên giá cho toàn lượng từng sản phẩm trong đề.

</details>

### Bài 3. Phân biệt thứ hạng, quyền đặt và quyền hoàn

Danh sách giá tăng đang dùng ảnh chụp có hạn. Sản phẩm X chỉ còn một chiếc, Y đủ tồn. Khách K1 và K2 cùng thấy X. K1 được chấp nhận đơn một X giá 600.000đ và một Y giá 400.000đ. Đơn có giảm 100.000đ phân bổ tỷ lệ tiền hàng; không có phí, thuế riêng hoặc nguồn tiền khác. K1 đã thanh toán thành công 900.000đ và nhận đủ hai dòng hàng. Chỉ K1 được cam kết X; K2 chưa có đơn được chấp nhận. Chính sách bảo lưu phân bổ cho phần giữ lại khi trả một phần. K1 sau đó được chấp thuận trả X và bên thanh toán xác nhận hoàn thành công khoản đúng nghĩa vụ.

1. Danh sách đã hiển thị X cho cả hai có tạo quyền giữ tồn cho cả hai không?
2. K1 gửi lại cùng mã đặt/cùng nội dung: cần quan sát gì?
3. Tính thực trả từng dòng và khoản hoàn X. Nếu giá X ngoài danh sách hiện giảm còn 500.000đ, có tính lại khoản hoàn theo giá đó không?
4. Phân biệt trạng thái khoản hoàn khi mới lập yêu cầu và sau xác nhận thành công; gửi lại xác nhận có được hoàn thêm không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Không. Ảnh chụp phục vụ duyệt danh sách không giữ tồn; chỉ tối đa một X được chấp nhận. K2 cần nhận kết quả không thể mua X hiện tại và lựa chọn phù hợp, không nhận một đơn thành công giả.
2. Trả lại đúng đơn của K1; không tạo đơn mới, không giữ X/Y thêm và không thu thêm tiền. Khóa cũ với nội dung thay đổi cần xử lý xung đột, không tự coi là giao dịch mới hợp lệ.
3. Giảm X 60.000đ, Y 40.000đ. Thực trả X 540.000đ, Y 360.000đ, tổng 900.000đ. Hoàn X 540.000đ; giá hiện tại 500.000đ không thay quyền hoàn từ giao dịch gốc. Sau khi hoàn thành công, tiền hàng giữ lại là 360.000đ.
4. Mới lập yêu cầu: phải hoàn/đang xử lý, tùy trạng thái thực tế, chưa được nói đã hoàn. Có xác nhận thành công: ghi đã hoàn 540.000đ cùng tham chiếu. Nhận lại xác nhận không tạo khoản hoàn mới hoặc tăng hoàn lũy kế.

</details>

### Bài 4. Thiết kế hợp đồng và kiểm thử xuyên trang

Một cửa hàng đèn hiển thị một thẻ cho mỗi sản phẩm. Khách tìm **đèn trắng 12 W**, một chiếc, chỉ xem hàng có thể mua. Tất cả giá cùng tiền tệ/cơ sở thuế, không có ưu đãi hay phí trong khóa; tồn của các biến thể khớp đều đủ. Phiên S1 chụp dữ liệu sau:

| Mã | Biến thể đáp ứng đồng thời trắng và 12 W | Giá biến thể khớp | Ưu tiên phù hợp | Điểm công bố | Số đánh giá |
|---|---|---:|---:|---:|---:|
| A | Có | 500.000đ | 80 | 4,8 | 10 |
| B | Có | 450.000đ | 90 | 4,8 | 30 |
| C | Có | 500.000đ | 70 | 4,8 | 30 |
| D | Không; chỉ có đen 12 W và trắng 9 W | Không có giá cho tổ hợp khớp | 99 | 5,0 | 100 |
| E | Có | 500.000đ | 85 | Chưa có điểm | 0 |

Quy tắc đề bài: giá tăng phá hòa bằng phù hợp giảm rồi mã tăng; đánh giá cao xếp nhóm có điểm trước, điểm giảm, số đánh giá giảm, phù hợp giảm rồi mã tăng. Mỗi trang hai thẻ, ảnh chụp có hạn giữ thứ tự; lúc quyết định mua phải kiểm tra lại. Sau khi khách xem trang một giá tăng S1, F trắng 12 W giá 400.000đ, tồn đủ, được mở bán. Đây là dữ liệu mới, không có trong S1. Các khóa khác của S1 không đổi.

1. Viết hai hợp đồng rút gọn và thứ tự đầy đủ cho giá tăng, đánh giá cao. Nêu rõ vai trò của D và E.
2. Viết trang một, trang hai của S1; nêu F nằm ở đâu khi tiếp tục S1 và khi bắt đầu phiên mới S2 giá tăng.
3. Nếu khách đang trang hai S1 đổi sang đánh giá cao, phải bắt đầu ở đâu? Nếu nguồn giá của B lỗi trước khi mua, có được thu 450.000đ chỉ dựa vào thẻ cũ không?
4. Viết ba Given–When–Then chứng minh không ghép biến thể, không trộn phiên và không dùng thứ hạng để chấp nhận giao dịch chưa kiểm chứng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. **Giá tăng:** đơn vị thẻ sản phẩm; chỉ lấy cùng biến thể trắng 12 W có thể mua; giá một chiếc đã xác định tăng dần, hòa theo phù hợp giảm rồi mã tăng. Thứ tự **B, E, A, C**. **Đánh giá cao:** cùng tập hợp lệ; nhóm có điểm xếp theo điểm giảm, số đánh giá giảm, phù hợp giảm rồi mã tăng; nhóm chưa có điểm đặt sau. Thứ tự **B, C, A, E**. D bị loại vì không có một biến thể cùng thỏa; không dùng 5,0 hay ưu tiên 99 cứu điều kiện sai. E thuộc nhóm chưa có điểm, không được diễn giải thành đánh giá 0 sao.
2. S1 trang một **B, E**; trang hai **A, C**. F không chèn vào S1; phiên mới S2 có thứ tự **F, B, E, A, C**, trang một **F, B**. Khách cần lựa chọn làm mới hoặc chỉ báo phù hợp để thấy hàng mới; không lặng lẽ nối trang S2 vào S1 vì sẽ gây lặp/bỏ sót.
3. Đổi lựa chọn tạo phiên mới và về trang đầu của đánh giá cao, không giữ số trang hai. Với B lỗi giá tại điểm mua, thẻ cũ không đủ chứng cứ giá hiện hành: chưa chấp nhận hay thu tiền cho giao dịch mới; kiểm tra/khôi phục nguồn, thông báo trạng thái và xin xác nhận nếu tổng thực tế thay đổi. Không lấy giá thiếu bằng 0, cũng không sửa lịch sử giá của đơn đã chấp nhận từ trước.
4. Ba ca minh họa: **Cho** D có hai biến thể lệch điều kiện, **khi** xếp theo đánh giá cao cho trắng 12 W, **thì** D không xuất hiện dù có điểm cao nhất. **Cho** đã xem B/E ở trang một S1 và F vừa mở, **khi** tải tiếp cùng S1 còn hiệu lực, **thì** trang hai A/C, không có thẻ trùng và không chèn F; F chỉ tham gia phiên mới. **Cho** khách thấy B giá 450.000đ trong S1 nhưng nguồn giá hiện hành không xác định, **khi** gửi yêu cầu mua mới, **thì** không có cam kết/thu tiền thành công chỉ từ ảnh chụp; phản hồi nêu cần kiểm tra giá. Ba ca kiểm ba lớp khác nhau: tập tham gia, phiên xếp hạng và điểm cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá tăng và giá giảm không được tự dùng hai trường giá khác nhau?
2. Khi khách xác thực thành viên mà thứ tự không đổi, có thể bỏ kiểm thử thay đổi ngữ cảnh không?
3. Vì sao giảm lượng bán chạy sau khi chấp thuận trả không đồng nghĩa khoản hoàn đã thành công?
4. Cửa hàng muốn đặt 4,9 sao từ 200 đánh giá trước 5,0 sao từ một đánh giá. Cần làm rõ điều gì trước khi gọi đó là “Đánh giá cao”?
5. Một nhà bán cập nhật ảnh hoặc nhập tồn mới. Có nên tự đổi mốc “Mới mở bán” không?
6. Phiên sắp xếp còn hiệu lực nhưng sản phẩm bị chặn chất lượng. Phiên đó cho khách quyền đặt hàng tiếp không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai chiều phải là hai cách xem **cùng giá so sánh trong cùng ngữ cảnh**; chỉ đảo khóa chính. Nếu chiều tăng dùng giá ưu đãi còn chiều giảm dùng giá niêm yết, danh sách trả lời hai câu hỏi khác nhau nhưng lại có nhãn như cùng một câu hỏi.
2. Không. Giá áp dụng, nhãn quyền và phiên/ngữ cảnh phải cập nhật dù thứ tự tình cờ giống cũ. R3 từ 900.000đ xuống 765.000đ vẫn đứng đầu là ví dụ: kiểm riêng thứ tự sẽ bỏ sót lỗi quyền giá.
3. Hợp đồng bán chạy dùng **lượng trả được chấp thuận**; hoàn thành công cần bằng chứng từ luồng tiền. Một sự kiện đổi số đo không chứng minh tiền đã về, nên dấu vết lượng và tiền cần tách độc lập.
4. Đó không còn là xếp giảm đơn thuần theo sao hiển thị. Phải chốt số đo điều chỉnh/ưu tiên độ tin cậy, tên hoặc giải thích, xử lý dữ liệu ít và bộ ví dụ nghiệm thu; không để khách tưởng thứ tự đúng theo con số sao mà thực tế dùng công thức khác.
5. Không theo hợp đồng của bài: mốc là lần đầu mở bán hợp lệ trong kênh. Cập nhật hoặc có hàng lại có thể có tín hiệu riêng; đặt lại mốc sẽ đánh tráo độ mới và tạo khả năng đẩy hạng giả.
6. Không. Phiên giúp tái hiện danh sách, không vượt chặn hay giữ quyền mua. Tại điểm tạo cam kết phải áp dụng lệnh chặn hiện hành, giải thích đúng và không thu tiền cho một yêu cầu chưa được chấp nhận hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lựa chọn có tên, đơn vị xếp hạng, tập tham gia, khóa chính, hướng và khóa phá hòa xác định được.
- [ ] Thẻ giá dùng cùng biến thể đáp ứng mọi điều kiện cứng; mở chi tiết không chuyển sang biến thể tạo giá khác.
- [ ] Giá so sánh thống nhất tiền tệ, số lượng, thuế và phạm vi phí; quyền ưu đãi chưa đủ không làm giảm khóa.
- [ ] Hai chiều giá chỉ đổi hướng khóa chính; dữ liệu hòa giữ đúng quy tắc đã công bố khi tải lại.
- [ ] Mốc mới phân biệt mở bán, tạo dữ liệu, cập nhật và có hàng lại; kiểm thử sửa ảnh không tự tăng độ mới.
- [ ] Bán chạy có đơn vị, cửa sổ, mốc chụp và cấp tổng hợp rõ; lượng hủy/trả không trừ trùng và thông báo lặp không cộng thêm.
- [ ] Điểm đánh giá ghi đúng cấp đối tượng, số lượng và độ chính xác; thiếu điểm không bị biến thành 0 sao.
- [ ] Tỷ lệ giảm khác số tiền giảm; giá tham chiếu và giá sau giảm thuộc cùng biến thể và quyền đang xét.
- [ ] Đổi lựa chọn/ngữ cảnh tạo phiên phù hợp, về vị trí đầu; kiểm xuyên trang khi chèn, xóa hoặc hết hạn phiên.
- [ ] Dữ liệu thiếu/quá hạn không âm thầm thành 0 hay đổi lựa chọn; giao diện phản ánh đúng thứ tự thực tế đang dùng.
- [ ] Ca chiếc cuối và yêu cầu gửi lại chứng minh không vượt tồn, tạo đơn, giữ chỗ hoặc thu tiền trùng.
- [ ] Hoàn một phần dựa thực trả phân bổ gốc và lũy kế; trạng thái đã hoàn chỉ có sau xác nhận, độc lập với điều chỉnh số đo bán.

## Kết luận

Một lựa chọn sắp xếp chỉ đáng tin khi tên gọi, tập hàng, khóa so sánh và dữ liệu trên thẻ cùng nói một điều. Giá phải thuộc biến thể và quyền ưu đãi đang xét; bán chạy phải có đơn vị, cửa sổ và quy tắc hủy/trả; mới nhất phải có mốc mới thực sự; điểm đánh giá phải đi cùng căn cứ và trạng thái thiếu điểm.

Đầu ra cần bàn giao không chỉ là danh sách tên trong một ô chọn. Đó là một bộ hợp đồng có ví dụ thứ tự, quy tắc phá hòa, xử lý dữ liệu thiếu, thay ngữ cảnh và phân trang. Thứ hạng giúp khách khám phá; quyền mua, giữ tồn, thu tiền và hoàn một phần vẫn phải được quyết định ở đúng giao dịch, theo từng dòng và bằng chứng thực tế.

## Tài liệu tham khảo

Các hợp đồng về giá theo ngữ cảnh, lần đầu mở bán và lượng giữ lại 30 ngày trong bài là **thiết kế giả định để luyện phân tích**, không phải tuyên bố về cách mặc định của Shopify. Khi chọn nền tảng, đối chiếu định nghĩa gốc với yêu cầu riêng thay vì coi tên khóa giống nhau là hành vi giống nhau.

1. [Shopify Help Center — Editing collection details and layout](https://help.shopify.com/en/manual/products/collections/collection-layout): Tra cứu ý nghĩa các lựa chọn sắp xếp bộ sưu tập, căn cứ bán chạy/độ mới và lưu ý giá nền so với giá theo thị trường hoặc danh mục; dùng để nhận ra khoảng cách với hợp đồng giả định của bài.
2. [Shopify Storefront API — ProductCollectionSortKeys](https://shopify.dev/docs/api/storefront/latest/enums/ProductCollectionSortKeys): Tra cứu các khóa sắp xếp khả dụng và điều kiện dùng mức phù hợp khi có truy vấn; tên khóa cần được ánh xạ vào đặc tả nghiệp vụ, không tự bổ sung nghĩa chưa có tài liệu.
3. [Shopify Liquid — collection](https://shopify.dev/docs/api/liquid/objects/collection): Tra cứu thuộc tính thứ tự mặc định, thứ tự được chọn và các lựa chọn sắp xếp của bộ sưu tập để kiểm tra trạng thái giao diện khớp yêu cầu thực tế.
