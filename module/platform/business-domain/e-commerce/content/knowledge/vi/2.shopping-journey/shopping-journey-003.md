# Xác định những thông tin khách cần trước khi quyết định mua

> Trọng tâm không phải là đưa thật nhiều chữ lên trang sản phẩm, mà là làm rõ khách đang cân nhắc mua đúng thứ gì, phải trả bao nhiêu và nhận được cam kết nào. Một thông tin chỉ giúp quyết định khi khách biết nó áp dụng cho dòng hàng nào, còn phụ thuộc điều kiện gì và có thay đổi trước khi chốt đơn hay không.

## Mục tiêu học tập

- Xác định thông tin tối thiểu để khách lựa chọn sản phẩm, so sánh phương án và xác nhận giao dịch.
- Tách dữ kiện đã xác định khỏi giá, ưu đãi, lượng hàng hoặc thời gian giao còn đang ước tính.
- Chuyển nhu cầu thông tin thành quy tắc hiển thị, điều kiện kiểm tra và kết quả nghiệm thu ở cấp giỏ hàng, dòng hàng.
- Kiểm chứng rằng thay đổi trước khi chốt đơn không làm khách vô tình chấp nhận một giao dịch khác.

## 1. Bắt đầu từ quyết định của khách, không bắt đầu từ danh sách trường

Trong hành trình mua hàng, khách không ra một quyết định duy nhất. Họ lần lượt quyết định sản phẩm có phù hợp không, có nên thêm vào giỏ không, có chấp nhận phương án giao không và có sẵn sàng trả số tiền cuối cùng không. Vì vậy, một trang sản phẩm đầy đủ thông số vẫn có thể chưa đủ thông tin để chốt giao dịch.

Ví dụ, khách biết áo làm từ chất liệu nào nhưng chưa biết biến thể cỡ M có còn hàng. Một khách khác thấy giá 300.000 đồng nhưng chưa biết mức đó chỉ áp dụng cho tài khoản thành viên. Cả hai đều thiếu thông tin có thể làm thay đổi lựa chọn mua, dù trường mô tả sản phẩm không trống.

Khi phân tích nghiệp vụ thương mại điện tử, với mỗi thông tin hãy trả lời bốn câu hỏi:

1. **Quyết định nào cần thông tin này?** Chọn biến thể, chọn người bán, xác nhận ưu đãi hay chọn giao hàng?
2. **Phạm vi nào chịu tác động?** Một đơn vị hàng, một dòng, nhóm của nhà bán hay toàn giỏ?
3. **Điều kiện nào khiến thông tin đúng?** Tài khoản, số lượng, địa chỉ, phương thức thanh toán hay thời điểm kiểm tra?
4. **Nếu thông tin chưa có hoặc thay đổi thì khách được làm gì?** Xem ước tính, nhập thêm dữ kiện, xác nhận lại hoặc bỏ lựa chọn?

Không cần trình bày lại kỹ thuật BA chung. Sản phẩm phân tích của bài này là bộ thông tin giúp khách ra quyết định cho giao dịch cụ thể, kèm các điều kiện để giữ những thông tin đó nhất quán.

## 2. Nhóm thông tin theo điều khách cần biết

### 2.1. “Tôi đang mua đúng cái gì?”

Tên và ảnh chưa đủ để xác định đối tượng mua. Cần mô tả đúng đơn vị bán và những lựa chọn làm thay đổi hàng được giao hoặc quyền được cấp.

| Thông tin | Quyết định được hỗ trợ | Rủi ro nếu mô tả thiếu |
|---|---|---|
| Tên sản phẩm và biến thể đã chọn | Phân biệt màu, cỡ, dung lượng hoặc phiên bản | Khách tưởng đang mua cỡ M nhưng giỏ giữ cỡ mặc định |
| Đơn vị bán và số lượng trong một đơn vị | So sánh một chiếc, một hộp hay một bộ | Giá một chiếc bị hiểu thành giá một hộp nhiều chiếc |
| Thành phần đi kèm và phần không bao gồm | Chọn đúng gói đáp ứng nhu cầu | Ảnh có phụ kiện nhưng phụ kiện không thuộc giá bán |
| Tình trạng và giới hạn sử dụng có ý nghĩa | Cân nhắc hàng mới, hàng đã sử dụng hoặc điều kiện tương thích | Khách mua đúng tên nhưng không dùng được theo nhu cầu đã nêu |
| Bên bán của lựa chọn cụ thể | So sánh cam kết và trách nhiệm xử lý | Hàng của hai nhà bán bị coi là một chào bán giống hệt nhau |

Với hàng số, đối tượng mua có thể là quyền sử dụng, số lượt hoặc thời hạn truy cập chứ không phải một vật phẩm. Chỉ mô tả những điều thật sự áp dụng cho dòng đó, như tài khoản nhận quyền và số người dùng được phép. Không bắt mọi sản phẩm số phải có địa chỉ giao kiện hàng chỉ vì mẫu thông tin của hàng vật lý có trường này.

**Quy tắc mẫu:** nút thêm vào giỏ chỉ tạo dòng sau khi đã xác định được biến thể hoặc phương án bán cần thiết. Nếu chưa chọn cỡ, giao diện phải thể hiện cần chọn cỡ, không tự biến sự im lặng thành lựa chọn mà khách không thấy.

### 2.2. “Tôi phải trả bao nhiêu và vì sao?”

Khách cần phân biệt đơn giá niêm yết, giá áp dụng cho mình, tiền ưu đãi và tổng phải trả. Không dùng một con số “giá từ” làm đại diện cho mọi biến thể hoặc mọi khách nếu điều kiện thực tế khác nhau.

Tối thiểu phải làm rõ:

- Đơn giá của đúng biến thể và số lượng đang chọn.
- Giá hiển thị có phụ thuộc tài khoản, hợp đồng, thời hạn hay phương thức thanh toán không.
- Tiền giảm nào đã được áp dụng, tiền giảm nào mới là khả năng có thể nhận.
- Phạm vi của mức tối thiểu, trần giảm, sản phẩm bị loại trừ và cách xử lý ưu đãi không cộng dồn.
- Phí giao, phí dịch vụ hoặc khoản cộng thêm thuộc giao dịch; khoản nào chưa tính được và cần dữ kiện gì.
- Số tiền phải trả trong lần thu hiện tại nếu có đặt cọc hoặc nhiều đợt thu, đồng thời tách nó khỏi tổng nghĩa vụ thanh toán.

Một mã được gợi ý ở trang sản phẩm không tự chứng minh khách đủ điều kiện sử dụng. “Có thể giảm 10% khi giỏ đủ điều kiện” khác “đã giảm 10%”. Sau khi kiểm tra, cần cho khách biết mã đang áp dụng hay bị từ chối, lý do thực chất và tổng tiền đã thay đổi ra sao.

Nếu phí giao chưa xác định vì chưa có địa chỉ, không trình bày tổng tiền hàng như thể đó là số tiền cuối cùng. Có thể hiện “720.000 đồng tiền hàng; phí giao sẽ được tính sau khi chọn địa chỉ”. Khi khách đã đi đến bước xác nhận có đủ dữ kiện, cần hiển thị số tiền cuối và các thành phần của số tiền đó.

### 2.3. “Tôi có mua được số lượng này không?”

Thông tin “còn hàng” có thể là kết quả kiểm tra tại một thời điểm, không phải quyền sở hữu hàng của khách. Phải phân biệt:

| Thông tin khách thấy | Ý nghĩa nghiệp vụ cần xác định |
|---|---|
| Có thể mua | Hiện tại biến thể hoặc chào bán đủ điều kiện nhận đơn với lượng đang chọn |
| Số lượng tối thiểu hoặc bội số | Điều kiện về lượng phải thỏa, độc lập với giá của một đơn vị |
| Đặt trước | Khách đang chấp nhận cách đáp ứng chưa có hàng sẵn; cần điều kiện và cam kết riêng |
| Đã giữ hàng | Một giữ chỗ thực sự đã được tạo, đúng tài nguyên và có phạm vi hoặc thời hạn xác định |
| Có thể giao đến địa chỉ | Phương án giao đã được kiểm tra cho vùng hoặc địa chỉ tương ứng |

Không ghi “đã giữ cho bạn” chỉ vì khách mở trang hoặc thêm vào giỏ nếu hệ thống chưa tạo giữ chỗ. Khi có giữ chỗ thật, phải nói rõ nó gắn với dòng nào, lượng nào và điều kiện hết hiệu lực. Hết thời gian giữ không được tiếp tục dùng nhãn cũ để thúc khách thanh toán.

Đối với sản phẩm cuối, thông tin hàng còn sẵn cần được kiểm tra lại tại điểm chấp nhận cam kết. Hai khách đều có thể đã nhìn thấy cùng một đơn vị khả dụng. Điều kiện hiển thị trước đó không cho phép tạo hai giữ chỗ thành công vượt tài nguyên.

### 2.4. “Tôi nhận được gì, ở đâu và khi nào?”

Thông tin giao hàng không chỉ là một con số ngày. Nó gồm phương án có thể chọn, địa chỉ hoặc vùng áp dụng, chi phí, phạm vi kiện hàng và mức chắc chắn của thời gian.

Các phân biệt quan trọng:

- **Thời gian chuẩn bị** khác thời gian vận chuyển; cần nói rõ khoảng ước tính đang bao gồm phần nào.
- **Dự kiến giao** khác một cam kết đã được xác nhận trong điều kiện cụ thể.
- **Một đơn tổng** có thể có nhiều nhóm giao, nhiều ngày dự kiến hoặc nhiều nhà bán.
- **Phí giao miễn** có thể chỉ áp dụng một nhóm hàng hoặc chỉ bù tối đa một mức tiền.
- **Hàng số được cấp quyền** không hoàn tất bằng bằng chứng giao kiện của hàng vật lý.

Không suy ra “toàn bộ đơn đã sẵn sàng giao” từ việc một dòng còn hàng. Nếu khách cần nhận cả bộ cùng một lúc, thông tin chia kiện hoặc giao từng phần có thể ảnh hưởng trực tiếp đến quyết định mua và phải được thể hiện trước khi xác nhận phương án đó.

### 2.5. “Nếu đổi ý hoặc có vấn đề thì quyền lợi của tôi là gì?”

Trước khi mua, khách cần tiếp cận được những điều kiện có tác động đáng kể đến lựa chọn: hủy ở giai đoạn nào, trường hợp nào được đề nghị đổi/trả, khoản nào có thể được hoàn và ai tiếp nhận yêu cầu. Nội dung phải là chính sách đang áp dụng cho sản phẩm hoặc giao dịch, không phải lời hứa chung không kiểm chứng được.

Không dùng câu “đổi trả dễ dàng” thay toàn bộ điều kiện. Khi một nhóm hàng có ngoại lệ quan trọng, khách phải biết ngoại lệ đó trước khi chấp nhận, thay vì chỉ thấy sau khi thanh toán.

Ở cấp dòng đơn, cần làm rõ các câu hỏi như:

- Có thể yêu cầu trả một phần số lượng không? Phần nào cần được kiểm tra hoặc phê duyệt?
- Căn cứ tính tiền hàng được hoàn là giá nào và ưu đãi đã phân bổ được xử lý thế nào?
- Phí giao ban đầu và chi phí gửi trả được xử lý theo chính sách nào?
- Hàng mua theo gói có phụ thuộc giữa các thành phần không?
- Yêu cầu được tiếp nhận ở đâu và khách theo dõi tiến độ bằng cách nào?

Đây là yêu cầu phân tích thông tin giao dịch, không phải kết luận về quyền pháp lý mặc định. Khi triển khai thực tế, nội dung chính sách và các ngoại lệ cần được chủ sở hữu có thẩm quyền xác nhận, thay vì BA tự đặt một quy tắc chung cho mọi thị trường.

## 3. Phân lớp thông tin theo thời điểm quyết định

“Có thể xem ở đâu đó” chưa có nghĩa là khách được hỗ trợ đúng lúc. Thông tin quan trọng bị giấu sau một lựa chọn không liên quan có thể không giúp họ phát hiện khác biệt của giao dịch.

| Điểm trong hành trình | Quyết định chính | Thông tin nên có ngay | Phần có thể chờ thêm dữ kiện |
|---|---|---|---|
| Danh sách hoặc kết quả tìm kiếm | Có mở xem sản phẩm không | Tên, ảnh phù hợp, đơn vị bán, khoảng giá đúng điều kiện, dấu hiệu không sẵn hàng nếu đã biết | Phí giao theo địa chỉ cụ thể |
| Trang chi tiết | Có chọn sản phẩm và biến thể không | Đặc tính ảnh hưởng phù hợp, biến thể, bên bán, giá tương ứng, điều kiện ưu đãi, hình thức đáp ứng | Tổng phí giao nếu khách chưa chọn vùng |
| Giỏ hàng | Có tiếp tục với tập dòng này không | Từng dòng, lượng, giá, ưu đãi đang áp, cảnh báo thay đổi, các khoản còn chưa xác định | Một số phương án giao hoặc phí phụ thuộc lựa chọn chưa có |
| Chọn giao và thanh toán | Có chấp nhận phương án cụ thể không | Chi phí, thời gian dự kiến hoặc cam kết, phạm vi nhóm giao, điều kiện của phương thức thanh toán | Không để ẩn khoản bắt buộc còn thiếu nếu khách sắp xác nhận cuối |
| Xác nhận đặt hàng | Có chấp nhận giao dịch cuối không | Tập dòng cuối, giá và ưu đãi cuối, tổng phải trả, khoản thu hiện tại, phương án nhận, chính sách quan trọng và kết quả kiểm tra điều kiện | Nếu vẫn thiếu dữ kiện ảnh hưởng cam kết thì cần xử lý trước, không giả là đã rõ |

Thông tin chi tiết có thể được phân lớp để tránh làm trang khó đọc. Tuy nhiên, phần tóm tắt phải thể hiện đúng điểm hạn chế có thể đảo ngược quyết định. Ví dụ, liên kết chính sách có thể chứa quy trình trả hàng đầy đủ, nhưng ngoại lệ “sản phẩm tùy chỉnh của lựa chọn này không đi theo chính sách đổi ý thông thường” không nên biến mất khỏi điểm quyết định nếu đó là điều kiện đã được xác nhận của giao dịch.

## 4. Tách thông tin cố định, thông tin theo điều kiện và thông tin đã chốt

### 4.1. Một giá trị phải đi kèm ngữ cảnh

Không phải mọi thông tin đều biến động như nhau. Mã biến thể và kích thước có thể tương đối ổn định; ưu đãi theo tài khoản, lượng khả dụng và phí giao lại phụ thuộc đầu vào hoặc thời điểm kiểm tra. Trong yêu cầu nghiệp vụ, mỗi nhóm cần chỉ rõ nguồn và điều kiện sử dụng.

Một bản tính tiền phục vụ xác nhận có thể mô tả bằng các thông tin sau. Đây là cấu trúc nghiệp vụ tham khảo, không bắt buộc thiết kế cơ sở dữ liệu theo các tên trường này:

| Thành phần | Nội dung cần truy vết |
|---|---|
| Phạm vi bản tính | Khách hoặc phiên hợp lệ, từng dòng, biến thể, bên bán, lượng |
| Điều kiện đầu vào | Địa chỉ hoặc vùng giao, phương án giao, ưu đãi đã chọn, điều kiện tài khoản liên quan |
| Kết quả tiền | Đơn giá, giảm theo dòng/nguồn, phí riêng, tổng phải trả và khoản thu hiện tại |
| Kết quả đáp ứng | Khả năng nhận đơn, phương án nhận và trạng thái kiểm tra hoặc giữ chỗ |
| Mức chắc chắn | Ước tính, đã tính theo đầu vào hiện tại, đang kiểm tra hoặc đã chấp nhận cam kết |
| Phiên bản hoặc dấu nhận diện | Căn cứ biết khách đang xác nhận bản nào và thay đổi nào cần xác nhận lại |

Không cần hiển thị mọi mã kỹ thuật cho khách. Giao diện cần cho họ hiểu kết quả, điểm còn chờ và thay đổi có ý nghĩa; dấu nhận diện phục vụ đối chiếu giữa bản đã xem và bản đang được chấp nhận.

### 4.2. Thông tin thay đổi phải có cách kết thúc rõ

Khi lượng, địa chỉ hoặc phương thức thanh toán thay đổi, các kết quả phụ thuộc có thể phải được tính lại. Không giữ mức ưu đãi cũ chỉ để tránh làm khách ngạc nhiên, cũng không âm thầm thay giá rồi nhận đơn ngay.

```mermaid
flowchart TD
    A["Khách chọn sản phẩm và biến thể"] --> B["Thu thập lượng, tài khoản và phương án nhận cần thiết"]
    B --> C["Tính giá, ưu đãi, phí và kiểm tra khả năng đáp ứng"]
    C --> D["Hiển thị bản thông tin để khách quyết định"]
    D --> E["Khách xác nhận giao dịch"]
    E --> F{"Điều kiện vẫn khớp bản đã xác nhận?"}
    F -->|Có| G["Chấp nhận cam kết và giữ bằng chứng của giao dịch"]
    F -->|Không| H["Nêu phần thay đổi và ảnh hưởng đến tiền hoặc đáp ứng"]
    H --> I{"Khách chấp nhận bản mới?"}
    I -->|Có| C
    I -->|Không| J["Giữ khả năng sửa giỏ hoặc dừng mua"]
```

Các bước trong sơ đồ là logic nghiệp vụ. Thứ tự kỹ thuật giữa kiểm tra, giữ chỗ, thu tiền và khôi phục khi thất bại cần được thiết kế sao cho không nhận cam kết sai hoặc tạo tác động lặp. Một màn hình hiển thị đẹp không thay được cơ chế bảo vệ lượng khả dụng và giao dịch tiền phía sau.

Ví dụ, khách chọn ví điện tử để nhận ưu đãi nhưng đổi sang thanh toán khi nhận hàng. Nếu ưu đãi chỉ dành cho ví, hệ thống phải tính lại và cho khách xem tổng mới. Không hiển thị mức giảm của ví ở bản cuối rồi thu thêm tiền sau đó vì khách đã đổi phương thức.

## 5. Ví dụ hoàn chỉnh: đủ thông tin để quyết định mua một giỏ hai dòng

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Mây bán trực tiếp hai dòng hàng vật lý. Tất cả con số trong ví dụ đã bao gồm các khoản nằm trong giá hàng; chỉ cộng thêm phí giao được nêu rõ. Đây là chính sách giả định dùng để phân tích, không phải quy tắc mặc định của cửa hàng hoặc pháp luật.

| Dòng | Lựa chọn đã xác định | Lượng | Đơn giá | Tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | Áo A, xanh, cỡ M; đơn vị bán: chiếc | 2 | 300.000 | 600.000 |
| L2 | Túi B, đen; đơn vị bán: chiếc | 1 | 200.000 | 200.000 |
| **Tổng** | | **3** | | **800.000** |

- Tài khoản khách đủ điều kiện dùng mã MAY10. Mã giảm 10% tiền hàng khi tổng hàng trước giảm từ 700.000 đồng; cả A và B đều thuộc phạm vi áp dụng, không có trần giảm trong ca này.
- Phí giao đã tính cho địa chỉ và phương án khách chọn là 30.000 đồng, không nằm trong nền tính mã. Trong ca cơ sở không có phí nào khác.
- Kết quả kiểm tra cho thấy A có đủ 2 chiếc, B còn 1 chiếc. Bản xem giỏ **chưa tạo giữ chỗ**; phân bổ hàng hợp lệ được xác lập trong bước chấp nhận đơn theo quy trình, không phải từ lúc xem giỏ.
- Khách đã xem phương án giao và khoảng dự kiến theo địa chỉ; chưa có bằng chứng giao hàng. Không dùng chữ “đã giao” hoặc “đã hoàn tất” ở đây.
- Chính sách giả định đã được xác nhận: có thể đề nghị trả một phần; nếu được chấp nhận, hoàn tiền hàng thực trả đã phân bổ cho đơn vị đó, không tính lại ưu đãi của hàng giữ lại. Phí giao ban đầu không hoàn trong nhánh trả một chiếc của ví dụ.
- Khách có thể mở yêu cầu hậu mãi từ đơn; cửa hàng là đầu mối tiếp nhận. Chấp nhận yêu cầu và hoàn tiền thành công là hai kết quả khác nhau.

### 5.2. Bản thông tin khách cần thấy trước khi xác nhận

| Phần hiển thị | Nội dung cho giỏ hiện tại | Ý nghĩa quyết định |
|---|---|---|
| Đối tượng mua | 2 áo A xanh cỡ M, 1 túi B đen; cửa hàng Mây là bên bán | Xác nhận không nhầm biến thể, lượng hoặc bên bán |
| Điều kiện mã | MAY10 đang áp dụng vì tiền hàng 800.000 đạt ngưỡng 700.000 và tài khoản đủ điều kiện | Phân biệt ưu đãi đã được xét với lời gợi ý chung |
| Tiền giảm | L1 giảm 60.000; L2 giảm 20.000 | Giải thích tiền trả theo dòng và căn cứ xử lý về sau |
| Tiền hàng sau giảm | L1: 540.000; L2: 180.000; tổng 720.000 | Kiểm chứng số tiền của tập hàng đang mua |
| Phí và tổng cuối | Phí giao 30.000; tổng phải trả trong lần thu này 750.000 | Không để khách nhầm 720.000 là toàn bộ số phải trả |
| Khả năng đáp ứng | Đủ lượng ở lần kiểm tra hiện tại; giỏ chưa giữ hàng | Không tạo cảm giác chiếc túi cuối chắc chắn đã thuộc về khách |
| Phương án nhận | Địa chỉ và phương án đã chọn; khoảng dự kiến đúng phạm vi giao này | Cho khách đánh giá việc nhận hàng có phù hợp nhu cầu không |
| Hậu mãi ảnh hưởng tiền | Trả một phần theo điều kiện đã nêu; tiền hoàn dựa trên tiền thực trả của đơn vị, không phải giá niêm yết | Cho khách hiểu ưu đãi tác động quyền lợi khi trả hàng |

Đối chiếu phép tính: `800.000 − 80.000 + 30.000 = 750.000 đồng`. Hai chiếc áo có điều kiện giống nhau nên mỗi chiếc nhận 30.000 đồng giảm, tiền hàng thực trả mỗi chiếc là 270.000 đồng. Túi nhận giảm 20.000 đồng, tiền hàng thực trả là 180.000 đồng.

Không bắt khách phải đọc một bảng kỹ thuật dài mới biết tổng tiền. Có thể trình bày ngắn trên giao diện, miễn là các thành phần, điều kiện và điểm còn chưa chắc không bị che khuất.

### 5.3. Nhánh thay đổi trước khi mua: túi cuối đã hết

Trước khi cửa hàng chấp nhận đơn, khách khác giữ hợp lệ chiếc túi B cuối. Nhánh này độc lập với nhánh đơn đã chốt ở phần sau.

Nếu khách muốn bỏ B và mua hai áo, kết quả mới là:

- Tiền hàng trước giảm còn 600.000 đồng, không đạt ngưỡng 700.000.
- MAY10 không còn áp dụng; giá tiền hàng của L1 trở lại 600.000 đồng.
- Giả định phương án giao và phí của nhánh này vẫn là 30.000 đồng; tổng mới là **630.000 đồng**.
- Giá thực trả mỗi áo tăng từ 270.000 lên 300.000 đồng, dù tổng giỏ giảm do đã bỏ túi.

Hệ thống cần thông báo đồng thời việc mất dòng B và việc mất ưu đãi, rồi để khách quyết định trên bản mới. Chỉ nói “tổng tiền giảm còn 630.000” là chưa giải thích đủ thay đổi. Không âm thầm bỏ B, giữ hai áo và nhận đơn vì khách từng xác nhận giỏ 750.000 đồng; đó là tập hàng và điều kiện khác.

Nếu khách không đồng ý, không phát sinh cam kết mua bản mới. Họ có thể sửa giỏ hoặc dừng. Việc có thể đề xuất sản phẩm thay thế không cho phép tự thay sản phẩm mà không có lựa chọn rõ của khách.

### 5.4. Nhánh đơn đã chốt: trả một chiếc áo

Trong nhánh cơ sở, cửa hàng đã chấp nhận đúng giỏ 750.000 đồng, giữ đủ hàng, thu tiền thành công và giao đủ. Sau đó yêu cầu trả một chiếc áo được chấp nhận theo chính sách giả định.

Tiền hàng được hoàn là **270.000 đồng**, không phải giá niêm yết 300.000 đồng. Phí giao 30.000 không hoàn trong nhánh này. Khoản khách thực chi sau khi hoàn thành hoàn tiền là:

`750.000 − 270.000 = 480.000 đồng`.

Đối chiếu độc lập: một áo còn lại 270.000 + túi 180.000 + phí giao 30.000 = 480.000 đồng. Không áp lại ngưỡng 700.000 cho lượng giữ lại vì chính sách đã chốt của ví dụ quy định không tính lại ưu đãi khi trả một phần.

Thông tin trước mua không cần mô phỏng mọi yêu cầu trả trong tương lai. Nhưng phải đủ để khách biết căn cứ hoàn và những khoản bị loại trừ quan trọng; dữ liệu chốt phải đủ để thực hiện đúng điều đã cho họ xem.

### 5.5. Vì sao cần thiết kế bộ thông tin như vậy?

1. **Giữ nhận diện và tiền ở cấp dòng:** tránh dùng một tổng giỏ không thể giải thích khi khách bỏ hoặc trả một món.
2. **Nêu điều kiện ưu đãi và trạng thái kiểm tra:** giúp khách phân biệt mã đang áp dụng với quyền có thể mất khi giỏ đổi.
3. **Tách thông tin khả dụng khỏi giữ chỗ:** bảo vệ kỳ vọng của khách mà không hứa hai lần chiếc cuối.
4. **Giữ bản đã chấp nhận để xử lý hậu mãi:** tránh lấy giá hiện tại hoặc chính sách hiện tại thay căn cứ của giao dịch cũ.

Sản phẩm BA bàn giao từ ca này gồm bảng thành phần tiền, quy tắc đủ điều kiện mã, nội dung cảnh báo khi mất B, điều kiện xác nhận lại và các kết quả kiểm thử tương ứng. Chỉ giao một ảnh giao diện tổng tiền là chưa đủ để kiểm chứng toàn bộ cam kết.

## 6. Tiêu chí nghiệm thu cho thông tin trước khi quyết định

Các tiêu chí dưới đây dựa trên chính sách giả định của ví dụ. Cần tách **đủ thông tin để chọn** khỏi **đủ điều kiện để hệ thống chấp nhận cam kết**; cả hai phải cùng đúng.

### AC1 — Biến thể và đơn vị bán không bị suy ngầm

**Given** áo A có nhiều cỡ và khách chưa chọn cỡ, **When** khách yêu cầu thêm vào giỏ, **Then** hệ thống yêu cầu chọn cỡ hoặc cho thấy rõ lựa chọn cần xác nhận; không tạo một dòng cỡ khác mà khách không nhận biết.

### AC2 — Ước tính không giả làm tổng cuối

**Given** phí giao phụ thuộc địa chỉ nhưng khách chưa nhập địa chỉ, **When** hệ thống hiện tiền giỏ, **Then** phân biệt tiền hàng đã tính với phí giao chưa xác định; không ghi rằng con số tiền hàng là tổng cuối đã bao gồm giao hàng.

### AC3 — Thay đổi giỏ làm mất ưu đãi phải được giải thích

**Given** giỏ A và B trong ví dụ đang được tính 750.000 đồng, **When** B hết và khách cân nhắc chỉ mua hai áo, **Then** hệ thống cho biết B không thể mua, mã MAY10 không đạt ngưỡng và tổng bản mới 630.000 đồng theo giả định phí không đổi. Không tiếp nhận bản mới cho đến khi khách chấp nhận nó.

### AC4 — Thông tin chiếc cuối không cho phép bán vượt

**Given** B còn một chiếc và hai khách đều đã thấy còn hàng nhưng chưa giữ, **When** cả hai yêu cầu chốt mua, **Then** chỉ tối đa một cam kết hợp lệ có thể chiếm chiếc đó. Khách không nhận được hàng phải được báo thay đổi và xử lý lại tập hàng, tiền theo chính sách, không bị hiển thị một đơn thành công thiếu khả năng đáp ứng.

### AC5 — Gửi lại không phải một quyết định mua mới

**Given** yêu cầu chấp nhận bản giỏ đã được tiếp nhận với cùng khách, cùng mã nhận diện và cùng nội dung, **When** khách gửi lại do mất phản hồi, **Then** trả về tiến độ hoặc kết quả của giao dịch đó, không tạo thêm đơn, giữ thêm hàng hoặc thu thêm tiền. Nếu cùng mã nhưng nội dung đổi, phải phát hiện xung đột thay vì sửa ngầm yêu cầu gốc.

### AC6 — Hoàn một phần dựa trên điều kiện đã cho khách chấp nhận

**Given** giỏ cơ sở đã chốt và thu 750.000 đồng, giao đủ, sau đó chấp nhận trả một áo theo chính sách ví dụ, **When** tính khoản hoàn, **Then** tiền hàng được hoàn là 270.000 đồng; không lấy giá mới hoặc tự thu hồi ưu đãi của hàng giữ lại. Chưa có bằng chứng hoàn thành thì không báo “đã hoàn tiền”.

### AC7 — Đổi phương án làm đổi tiền cần xác nhận lại

**Given** một ưu đãi chỉ áp dụng cho phương thức thanh toán cụ thể, **When** khách đổi sang phương thức không đủ điều kiện trước khi chốt, **Then** bản cuối thể hiện rõ mức giảm bị bỏ và số tiền mới; không dùng tổng cũ để nhận quyết định rồi thu theo tổng mới.

## Lỗi thường gặp và cách sửa

| Cách làm thiếu hoặc sai | Hệ quả trong quyết định mua | Cách sửa phù hợp |
|---|---|---|
| Dùng “giá từ” cho mọi biến thể đến tận bước xác nhận | Khách chấp nhận trên kỳ vọng giá thấp không áp dụng cho lựa chọn của mình | Đổi sang giá của biến thể đã chọn, nêu điều kiện trước khi xác nhận |
| Gắn nhãn “đã giảm” cho mã chưa xét tài khoản hoặc ngưỡng | Khách tính sai số tiền mình phải trả | Tách đề xuất ưu đãi, kiểm tra điều kiện và kết quả đã áp dụng |
| Hiện “đã giữ hàng” khi mới thêm giỏ | Khách tưởng có quyền với chiếc cuối dù chưa có giữ chỗ | Chỉ dùng nhãn giữ hàng khi có giữ thực và điều kiện hiệu lực rõ |
| Chỉ cập nhật tổng, không nói dòng hoặc ưu đãi nào thay đổi | Tổng thấp hơn che mất việc giá mỗi món còn lại tăng | Nêu phần thay đổi và ảnh hưởng ở cấp dòng hoặc nhóm phù hợp |
| Dùng cùng thông báo giao cho mọi nhà bán hoặc mọi dòng | Khách không biết đơn có thể chia kiện, giao khác thời gian | Gắn phương án và dự kiến với đúng nhóm đáp ứng |
| Đưa ngoại lệ hậu mãi quan trọng vào nơi khách chỉ thấy sau trả tiền | Khách không có thông tin để đánh giá trước cam kết | Đưa ngoại lệ ảnh hưởng quyết định về đúng điểm lựa chọn và dẫn tới chính sách đầy đủ |
| Lấy cấu hình hiện tại để giải thích đơn cũ | Giá, bên bán hoặc quyền lợi của lần mua trước bị thay thế | Truy vết điều kiện và thành phần tiền của bản đã được chấp nhận |

Một lỗi khác là cố hiển thị toàn bộ dữ liệu nội bộ để chứng minh minh bạch. Danh sách mã kho, mã dịch vụ hoặc trạng thái kỹ thuật không được giải thích có thể khiến khách khó quyết định hơn. Cần đưa kết quả nghiệp vụ dễ hiểu và điểm còn chờ, trong khi vẫn giữ khả năng truy vết nội bộ để kiểm chứng.

## Bài thực hành

### Bài 1 — Giá một chiếc hay giá một hộp?

Trang danh sách ghi “Bút P — 45.000 đồng” và ảnh có một hộp 10 chiếc. Trang chi tiết có hai lựa chọn bán: 1 chiếc giá 45.000 đồng và hộp 10 chiếc giá 400.000 đồng. Khách chưa chọn lựa chọn bán.

Hãy xác định: thông tin nào đang dễ gây hiểu sai; những gì cần thể hiện khi khách chọn hộp; điều kiện để một dòng giỏ hợp lệ được tạo. Viết một tiêu chí nghiệm thu tránh nhầm số lượng “2 hộp” với “2 chiếc”.

### Bài 2 — Ưu đãi đổi theo giỏ

Khách đủ điều kiện mã giảm 10% tiền hàng khi tổng trước giảm từ 500.000 đồng. Giỏ gồm 2 sản phẩm X giá 200.000 đồng mỗi sản phẩm và 1 sản phẩm Y giá 150.000 đồng. Cả hai loại đều đủ điều kiện; không có trần giảm, phí giao cố định 20.000 đồng và không có khoản khác. Trước khi chốt, Y hết hàng; khách cân nhắc mua chỉ hai X.

Tính bản ban đầu và bản mới. Nêu hai thay đổi phải cho khách biết và kết quả cần có trước khi chấp nhận đơn mới. Không giả định rằng khách tự đồng ý chỉ vì tổng cuối giảm.

### Bài 3 — Đủ thông tin trước mua và đúng căn cứ hoàn

Một dòng có 3 chiếc Z, đơn giá 200.000 đồng. Ưu đãi đã áp cho dòng là 60.000 đồng, chia đều; phí giao của đơn là 25.000 đồng. Chính sách giả định: chấp nhận trả một phần theo điều kiện đã công bố; không tính lại ưu đãi hàng giữ lại, không hoàn phí giao trong nhánh trả một chiếc. Cửa hàng đã thu đủ tiền, khách đã nhận đủ hàng; sau đó khách được chấp nhận trả 1 chiếc.

Tính tổng phải trả ban đầu, tiền hàng được hoàn và khoản thực chi còn lại sau khi hoàn thành. Nêu những điều kiện cần tiếp cận được trước khi mua và dữ liệu phải giữ để không tính tiền hoàn theo giá niêm yết.

### Bài 4 — Thiết kế thông báo khi chiếc cuối làm đổi giao dịch

Khách K1 đang xem bản giỏ V1 gồm 1 đèn D giá 500.000 đồng và 1 lõi F giá 100.000 đồng. Mã GIAM10 giảm 10% cho cả hai dòng nếu tiền hàng trước giảm từ 600.000 đồng, không có trần. K1 đủ điều kiện tài khoản; phí giao cố định 20.000 đồng cho cả giỏ hoặc riêng lõi; không có khoản khác. Bản giỏ chưa giữ hàng. Đèn D còn đúng 1 chiếc; lõi đủ hàng.

K1 gửi yêu cầu chốt V1 với mã R1. Trong bước kiểm tra, K2 đã giữ hợp lệ chiếc đèn cuối, nên R1 không thể chấp nhận V1. Chính sách ca này là không tự nhận một phần giỏ; R1 không tạo đơn, không giữ lõi và không khởi tạo thu tiền. K1 có thể cân nhắc bản V2 chỉ mua 1 lõi, nhưng chưa xác nhận V2. Vì mất phản hồi, K1 gửi lại R1 với nội dung V1 không đổi.

Hãy bàn giao: (a) bảng tiền V1 và V2, gồm giảm theo dòng, phí và tổng; (b) thông báo ngắn nêu đủ thay đổi để K1 quyết định, không đánh đồng tổng giỏ thấp hơn với giá mỗi món thấp hơn; (c) ba tiêu chí Given–When–Then cho nhận diện thay đổi, gửi lại R1 và xác nhận V2. Quy định rõ mã/nội dung nào được khách xác nhận cho V2; không dùng lại R1 để âm thầm biến yêu cầu V1 thành mua V2.

<details>
<summary>Gợi ý tự đối chiếu bài thực hành</summary>

**Bài 1:** Ảnh hộp và giá không có đơn vị bán khiến khách có thể hiểu 45.000 đồng là giá 10 chiếc. Khi chọn hộp phải hiện đơn vị “hộp 10 chiếc”, đơn giá hộp 400.000 đồng và lượng hộp. Chỉ tạo dòng khi lựa chọn bán được xác định rõ. Tiêu chí mẫu: **Given** khách chọn hộp 10 chiếc, **When** thêm lượng 2, **Then** giỏ thể hiện 2 hộp, tổng 20 chiếc tương ứng, tiền hàng 800.000 đồng; không biến thành 2 chiếc trị giá 90.000 đồng. Không cần hiện hai loại số lượng ở mọi giao diện, nhưng không được để cách ghi làm sai đơn vị đã chọn.

**Bài 2:** Ban đầu tiền hàng là 550.000 đồng, giảm 55.000 đồng, còn 495.000 đồng; cộng phí giao tổng **515.000 đồng**. Nếu bỏ Y, tiền hàng còn 400.000 đồng, không đạt ngưỡng 500.000 nên không giảm; tổng mới **420.000 đồng**. Cần nói Y không còn khả năng nhận đơn và mã đã mất điều kiện. Giá mỗi X tăng từ 180.000 lên 200.000 đồng, dù tổng giỏ giảm. Khách cần được xem và chấp nhận bản hai X mới trước khi nhận cam kết đó; từ chối bản mới không sinh đơn mua ngoài ý định.

**Bài 3:** Tiền hàng trước giảm 600.000 đồng; sau giảm 540.000 đồng; cộng phí giao tổng **565.000 đồng**. Mỗi Z có tiền hàng thực trả 180.000 đồng, nên hoàn **180.000 đồng**. Thực chi còn **385.000 đồng** = hai Z còn lại 360.000 + phí giao 25.000 đồng. Trước mua, khách cần biết phạm vi áp dụng của trả một phần, căn cứ tiền hoàn, cách xử lý ưu đãi và phí giao trong chính sách. Hệ thống phải giữ biến thể, lượng, giá và giảm phân bổ của bản chốt, chính sách áp dụng cùng lịch sử lượng/tiền đã xử lý; không dùng giá niêm yết hay giá đang bán để thay thế. Chấp nhận hoàn chưa chứng minh tiền đã về khách.

**Bài 4:** Bảng đối chiếu cho hai phương án độc lập:

| Thành phần | V1: đèn và lõi | V2: chỉ lõi |
|---|---:|---:|
| Tiền trước giảm của đèn | 500.000 | Không mua |
| Giảm phân bổ cho đèn | 50.000 | 0 |
| Tiền trước giảm của lõi | 100.000 | 100.000 |
| Giảm phân bổ cho lõi | 10.000 | 0 |
| Tổng tiền hàng sau giảm | 540.000 | 100.000 |
| Phí giao | 20.000 | 20.000 |
| **Tổng phải trả nếu được chấp nhận** | **560.000** | **120.000** |

Thông báo mẫu: “Đèn D không còn khả năng nhận đơn. Nếu chỉ mua lõi F, mã GIAM10 không đạt ngưỡng; lõi tăng từ 90.000 lên 100.000 đồng. Cộng phí giao 20.000 đồng, tổng phương án mới là 120.000 đồng. Chưa có đơn hoặc khoản thu nào được tạo từ R1. Bạn có thể xác nhận phương án mới, sửa giỏ hoặc dừng.” Không ghi rằng V2 đã được đặt chỉ vì khách gửi lại V1.

1. **Given** K1 xác nhận V1 nhưng D đã được K2 giữ hợp lệ, **When** kiểm tra R1, **Then** không nhận giỏ V1 hay tự đặt riêng lõi; thông báo D không còn, mất giảm của F và tổng V2. Cần tách đủ ba thay đổi vì tổng thấp hơn không cho thấy giá lõi đã tăng.
2. **Given** R1 đã có kết quả không chấp nhận V1, **When** K1 gửi lại cùng mã, cùng khách và cùng V1, **Then** trả kết quả/tiến độ của R1, không tạo đơn, giữ lõi hay thu tiền. Việc gửi lại không thể hiện K1 chấp nhận một tập hàng khác.
3. **Given** K1 đã xem V2 chỉ có 1 lõi, tổng 120.000 đồng, **When** K1 xác nhận rõ V2 bằng yêu cầu mới R2 gắn đúng bản này, **Then** hệ thống kiểm tra lại điều kiện và chỉ chấp nhận theo V2 nếu còn hợp lệ. Nếu điều kiện lại đổi thì yêu cầu quyết định lại; không dùng R1 hoặc chấp nhận cũ thay cho xác nhận V2. Gửi lại R2 không tạo tác động lần thứ hai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có liên kết đến chính sách đầy đủ chưa chắc đã đủ thông tin ở điểm khách chọn mua?
2. “Có thể mua tại thời điểm kiểm tra” khác “đã giữ cho khách” ở bằng chứng nào?
3. Một đơn tổng có hai nhóm giao thì thông tin dự kiến nhận cần gắn với phạm vi nào, và vì sao?
4. Vì sao nên giữ bản điều kiện khách đã chấp nhận thay vì chỉ lưu mã sản phẩm và tổng tiền cuối?
5. Nếu giá trị chưa tính được do thiếu địa chỉ, cách trình bày nào tránh biến ước tính thành lời hứa sai mà vẫn cho khách tiếp tục lựa chọn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Khả năng mở tài liệu không bảo đảm khách nhận biết điều kiện quan trọng đúng lúc.** Một ngoại lệ ảnh hưởng trực tiếp đến dòng đang chọn cần được tóm tắt tại điểm quyết định và dẫn đến nội dung đầy đủ. Không cần chép cả chính sách vào mọi màn hình, nhưng không để ngoại lệ chỉ xuất hiện sau khi trả tiền.
2. **Giữ hàng cần một phân bổ thực sự cho đúng khách/giao dịch, tài nguyên và số lượng, kèm điều kiện hiệu lực.** Kết quả tra cứu khả dụng chỉ cho biết tình trạng tại lần kiểm tra; người khác vẫn có thể chiếm đơn vị cuối trước điểm chấp nhận. Không đổi nhãn tra cứu thành giữ chỗ nếu không có bằng chứng đó.
3. **Gắn với từng nhóm đáp ứng và những dòng/phần lượng của nhóm đó.** Hai nhóm có thể có phí, ngày dự kiến và bằng chứng giao khác nhau. Một khoảng giao chung không được khiến khách hiểu sai rằng cả đơn đến cùng lúc nếu thực tế chỉ áp dụng một nhóm.
4. **Bản chốt cho biết con số và quyền lợi được hình thành như thế nào.** Tổng tiền không đủ để suy ra biến thể, ưu đãi phân bổ, phí riêng hay căn cứ hoàn một phần. Lưu điều kiện đã chấp nhận giúp giải thích giao dịch cũ khi danh mục hoặc chính sách hiện tại đã đổi.
5. **Nêu phần đã xác định, phần chưa có và đầu vào cần bổ sung.** Ví dụ, ghi tiền hàng theo lựa chọn hiện tại và chú thích phí giao cần địa chỉ; sau khi có địa chỉ thì tính và hiển thị tổng tương ứng để khách xem trước khi xác nhận. Không dùng số 0 hoặc nhãn “miễn phí” thay cho phí chưa tính.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lựa chọn mua xác định được biến thể, đơn vị bán, số lượng và bên bán, không suy từ ảnh hoặc giá thấp nhất.
- [ ] Giá hiển thị gắn với điều kiện tài khoản, lượng và phương án đã chọn; giá chưa áp dụng không được ghi như giá đã chốt.
- [ ] Mã gợi ý, mã đủ điều kiện và mức giảm đã áp dụng có kết quả rõ, gồm lý do từ chối khi điều kiện không đạt.
- [ ] Bản xác nhận thể hiện từng dòng, giảm phân bổ, phí riêng, tổng phải trả và khoản thu hiện tại nếu khác tổng nghĩa vụ.
- [ ] Khoản chưa xác định được ghi đúng là chưa tính, có đầu vào cần bổ sung, không bị thay bằng miễn phí hoặc tổng cuối giả.
- [ ] Thông tin khả dụng không bị gọi là giữ chỗ; giữ thực có đúng dòng, lượng, phạm vi và điều kiện hiệu lực.
- [ ] Phương án và dự kiến nhận hàng gắn với đúng nhóm giao hoặc quyền được cấp; không suy từ một dòng sang cả đơn.
- [ ] Thay đổi làm mất dòng, mất ưu đãi hoặc tăng giá theo đơn vị được nêu rõ trước khi khách quyết định trên bản mới.
- [ ] Ca tranh đơn vị cuối và gửi lại được kiểm chứng không bán vượt, không tạo cam kết hay khoản thu ngoài bản khách đã xác nhận.
- [ ] Điều kiện hậu mãi quan trọng tiếp cận được trước mua; bản chốt giữ đủ căn cứ tính hoàn một phần và giải thích giao dịch cũ.

## 7. Ghi nhớ khi bàn giao yêu cầu

Một bộ thông tin trước mua có giá trị khi nối được ba việc: khách biết mình chọn gì, hệ thống kiểm tra đúng điều kiện cho lựa chọn đó và bản được chấp nhận còn truy vết được khi xử lý hậu mãi. Cần ưu tiên thông tin có thể làm thay đổi quyết định, thể hiện đúng lúc, đúng dòng và đúng mức chắc chắn.

Với giỏ hàng và từng dòng, luôn phân biệt **thông tin để cân nhắc**, **kết quả đã tính theo đầu vào hiện tại** và **cam kết đã được chấp nhận**. Khi giá, ưu đãi, khả năng đáp ứng hoặc phương án nhận đổi trước cam kết, khách cần được quyết định lại trên kết quả mới, chứ không chỉ nhận thông báo sau khi tiền đã bị thu.

## Tài liệu tham khảo

1. [OECD — Recommendation of the Council on Consumer Protection in E-commerce](https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0422). Tra cứu các phần thông tin về doanh nghiệp, sản phẩm, điều kiện giao dịch và quy trình xác nhận để rà soát dữ kiện khách cần trước mua. Đây là khung tham khảo, không phải căn cứ tự đặt quyền pháp lý chung cho mọi thị trường.
2. [W3C WAI — Understanding WCAG 2.2, Success Criterion 3.3.4: Error Prevention](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data). Đối chiếu cách phòng lỗi ở giao dịch có tác động tài chính, đặc biệt cơ hội kiểm tra, xác nhận và sửa thông tin trước khi hoàn tất. Dùng để đánh giá điểm quyết định, không xem một màn hình xác nhận là cơ chế chống trùng hoặc giữ tồn.
3. [Shopify Help Center — Product details](https://help.shopify.com/en/manual/products/details). Tra cứu cách tổ chức thông tin sản phẩm, giá và các dữ kiện gắn với lựa chọn bán; dùng như ví dụ triển khai chính thức khi xác định thông tin phù hợp cho biến thể và đơn vị bán, không như schema bắt buộc cho mọi cửa hàng.
