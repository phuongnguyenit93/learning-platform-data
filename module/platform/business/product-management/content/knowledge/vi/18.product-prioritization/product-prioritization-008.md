# Kết hợp phụ thuộc, rủi ro, độ khẩn cấp và công việc bắt buộc

> **Trọng tâm bài học:** Chuyển danh sách xếp hạng theo giá trị thành phương án thực thi có phụ thuộc, hạn, năng lực và điều kiện tiếp tục rõ ràng. **Nguyên tắc cốt lõi:** Xác nhận ràng buộc và tạo phương án khả thi trước khi so sánh giá trị; không dùng điểm ưu tiên để bỏ qua nghĩa vụ hoặc giới hạn rủi ro đã được xác nhận.

## Mục tiêu học tập

- Phân biệt phụ thuộc, rủi ro, độ khẩn cấp và công việc bắt buộc trong một yêu cầu sản phẩm.
- Lập đồ thị phụ thuộc, xác định đầu ra mở khóa và phát hiện công việc có thể làm song song.
- Tính tổng công sức của gói kết quả, năng lực còn lại và độ dư lịch bằng cùng đơn vị thời gian.
- Thiết kế phương án ưu tiên có phạm vi tối thiểu, điều kiện tiếp tục và nhánh xử lý khi giả định sai.
- Kiểm chứng quyết định bằng lịch theo thời gian, bằng chứng nghiệm thu và bản ghi đánh đổi có chủ sở hữu.

## Bối cảnh và phạm vi

Một danh sách ưu tiên theo giá trị có thể trông hợp lý nhưng vẫn không thực hiện được: tính năng đứng đầu chưa có dữ liệu đầu vào; hạng mục phải hoàn tất trước khi một hệ thống cũ đóng cửa lại nằm cuối bảng; hai nhóm đều dự định dùng cùng một chuyên gia trong cùng một tuần. Vấn đề không nhất thiết nằm ở công thức chấm điểm. Danh sách đó chưa phản ánh điều kiện thực tế để chuyển giá trị thành kết quả.

Trong quản lý sản phẩm, cần nối hai câu hỏi:

- **Nên đầu tư vào kết quả nào?** Dựa trên vấn đề của người dùng, bằng chứng về nhu cầu, định vị và giá trị kỳ vọng.
- **Có thể tạo ra kết quả đó bằng cách nào, theo thứ tự nào và trước lúc nào?** Dựa trên phụ thuộc, rủi ro, thời gian và các nghĩa vụ đã được xác nhận.

Bài học này trình bày cách biến một bảng xếp hạng thành phương án ưu tiên có thể triển khai, giải thích được và cập nhật được. Mục đích không phải bảo vệ một lộ trình cố định, mà là sử dụng nguồn lực hữu hạn để giải quyết đúng vấn đề mà không bỏ qua các giới hạn quan trọng.

## 1. Bốn yếu tố không có cùng vai trò

| Yếu tố | Câu hỏi cần trả lời | Tác động lên quyết định |
|---|---|---|
| Phụ thuộc | Muốn làm hoặc phát hành việc này thì điều gì phải có trước? | Hình thành gói công việc, thứ tự và đường đi đến kết quả |
| Rủi ro | Điều gì có thể khiến kết quả không xảy ra hoặc gây tổn thất không chấp nhận được? | Yêu cầu học thêm, giảm thiểu, dự phòng hoặc dừng phương án |
| Độ khẩn cấp | Nếu chậm, giá trị hoặc khả năng đáp ứng nghĩa vụ thay đổi thế nào? | Xác định cửa sổ thời gian và thời điểm cần bắt đầu |
| Công việc bắt buộc | Nghĩa vụ hay điều kiện vận hành nào thực sự phải đáp ứng? | Tạo ràng buộc cho lựa chọn và phạm vi tối thiểu |

Không nên gom cả bốn yếu tố thành một cột “quan trọng”. Một phụ thuộc chưa được đáp ứng có thể làm phương án chưa khả thi; một nghĩa vụ được xác nhận có thể không được phép bỏ; một cơ hội khẩn cấp vẫn có thể không đáng làm. Chúng cần những cách xử lý khác nhau.

Ví dụ, “khách hàng lớn muốn có tính năng vào thứ Sáu” mới là một yêu cầu có ngày mong muốn. Muốn coi đó là việc bắt buộc, phải biết có cam kết nào đã được chấp thuận, phạm vi cam kết là gì, ai có thẩm quyền thay đổi và hậu quả thực tế nếu chậm. Không biến sức ép từ người đề xuất thành ràng buộc cứng chỉ bằng cách thêm nhãn đỏ.

## 2. Phân biệt điều kiện cứng, giả định và lựa chọn

Trước khi xếp việc, ghi rõ ba loại thông tin:

1. **Điều kiện cứng đã xác nhận:** chẳng hạn một nhà cung cấp đã thông báo ngừng giao diện cũ vào ngày cụ thể, và sản phẩm vẫn phải duy trì luồng người dùng đang sử dụng.
2. **Giả định cần kiểm chứng:** chẳng hạn nhóm tin rằng phải xây dịch vụ mới trước khi thử tính năng, nhưng chưa xem xét giải pháp dùng dữ liệu mẫu.
3. **Lựa chọn có thể thương lượng:** chẳng hạn ra mắt tất cả phân khúc cùng lúc thay vì triển khai trước cho một nhóm nhỏ.

Phân loại này quyết định nơi cần sáng tạo. Không “linh hoạt” với điều kiện bắt buộc bằng cách lờ đi hậu quả; hãy linh hoạt về cách đáp ứng, phạm vi, phương án thay thế hoặc thời điểm của phần không bắt buộc. Ngược lại, đừng khóa một lựa chọn thiết kế thành nghĩa vụ nếu chưa có lý do.

Với mỗi mục được gọi là bắt buộc, dùng một thẻ ngắn:

| Trường | Nội dung cần ghi |
|---|---|
| Nguồn và bằng chứng | Thông báo nhà cung cấp, cam kết đã được phê duyệt hoặc đánh giá của người có trách nhiệm |
| Kết quả tối thiểu | Trạng thái cần đạt, không phải toàn bộ danh sách tính năng mong muốn |
| Hạn và độ linh hoạt | Ngày hết hạn; phần nào có thể đổi; ai có quyền đồng ý |
| Hậu quả nếu không đáp ứng | Luồng nào ngừng hoạt động, nhóm người dùng nào bị ảnh hưởng, nghĩa vụ nào không được thực hiện |
| Người xác nhận | Người chịu trách nhiệm nghiệp vụ, vận hành, bảo mật hoặc pháp lý tùy trường hợp |
| Bằng chứng hoàn tất | Kiểm tra, nghiệm thu, tài liệu hay quan sát cần có trước khi đóng việc |

Không phải việc nào có chữ “tuân thủ” cũng tự động đứng đầu. Cần người có chuyên môn xác nhận yêu cầu áp dụng và hạn thực tế. Tuy nhiên, một khi điều kiện bắt buộc đã được xác nhận, không dùng điểm giá trị thấp để biện minh cho việc bỏ qua nó.

## 3. Phụ thuộc: ưu tiên theo đường đi đến kết quả

### 3.1. Nhận diện đúng loại phụ thuộc

Phụ thuộc xuất hiện ở nhiều lớp:

- **Kỹ thuật:** cần một giao diện dữ liệu trước khi nối màn hình với dữ liệu thật.
- **Dữ liệu:** cần ghi nhận sự kiện đúng trước khi đọc kết quả thử nghiệm.
- **Nghiệp vụ:** cần chốt chính sách hoàn tiền trước khi xây luồng tự phục vụ.
- **Bên ngoài:** cần quyền truy cập, phản hồi hoặc chứng nhận từ một đơn vị khác.
- **Năng lực dùng chung:** nhiều việc cần cùng một người hoặc một môi trường kiểm thử.
- **Học tập:** cần xác nhận người dùng hiểu đề xuất giá trị trước khi đầu tư triển khai rộng.

Một số việc phụ thuộc để **bắt đầu**, một số chỉ phụ thuộc để **phát hành**. Phân biệt hai mốc giúp phát hiện phần có thể làm song song. Chẳng hạn giao diện có thể được phát triển bằng dữ liệu mẫu, nhưng chưa được phát hành trước khi hợp đồng dữ liệu thật được kiểm tra.

### 3.2. Vẽ đồ thị nhỏ, không chỉ ghi chú trong từng thẻ

Quy ước `A → B` nghĩa là B cần đầu ra của A:

```mermaid
flowchart LR
    A["A. Chốt định nghĩa sự kiện"] --> B["B. Gắn và kiểm tra đo lường"]
    B --> D["D. Chạy thử nghiệm giới hạn"]
    C["C. Thiết kế biến thể và kiểm thử giao diện"] --> D
    D --> E["E. Quan sát dữ liệu và chỉ số bảo vệ"]
    E --> F["F. Đánh giá bằng chứng kết quả"]
    F --> G["G. Mở rộng, điều chỉnh hoặc dừng"]
```

D chỉ bắt đầu khi **cả B và C** sẵn sàng. C có thể làm song song với A và B nếu các giả định thiết kế đã rõ. Nếu có hai phương án thay thế, phải ghi rõ đó là lựa chọn “A hoặc B”, không cộng cả hai như hai điều kiện đồng thời.

Các mã trong sơ đồ chỉ minh họa luồng thử nghiệm này, độc lập với mã của tình huống sáu tuần ở mục 7. Nhánh quan sát sau D nhắc rằng phát hành biến thể chưa phải là bằng chứng đã tạo ra kết quả.

Với mỗi mũi tên, hỏi:

- Đây là điều kiện thật hay thói quen tổ chức?
- Phụ thuộc vào toàn bộ A hay chỉ một phần đầu ra của A?
- Có thể dùng hợp đồng dữ liệu, dữ liệu mẫu, thử nghiệm thủ công hoặc triển khai giới hạn không?
- Ai sở hữu đầu ra, khi nào nhận được và dấu hiệu nào báo chậm?

Không xóa phụ thuộc chỉ để lịch đẹp hơn. Một cách tách việc chỉ hợp lệ khi nó vẫn giữ được yêu cầu về chất lượng, an toàn và khả năng kiểm chứng.

Nếu A chờ B trong khi B lại chờ A, chưa có một trình tự thực hiện hợp lệ. Cần tách đầu ra, xác định giao diện trung gian hoặc chọn lại phương án. Đừng đưa vòng phụ thuộc vào lộ trình rồi hy vọng các nhóm tự giải quyết.

### 3.3. Tính cả gói để tránh ưu tiên giả

Giả sử tính năng F có giá trị cao và được ước lượng bảy ngày công, nhưng cần ba ngày công bổ sung đo lường E. Chi phí để đạt trạng thái có thể đánh giá F là:

```text
Gói đạt kết quả F = E + F = 3 + 7 = 10 ngày công
```

So sánh F ở mức bảy ngày công với một sáng kiến đã tính đủ công việc nền là so sánh lệch. Ngược lại, nếu E phục vụ nhiều sáng kiến, không cộng toàn bộ chi phí E lặp lại vào tổng nguồn lực của từng sáng kiến khi chọn cùng lúc. Ghi E thành việc chung, chỉ tính một lần trong phương án.

Giá trị “mở khóa” của một hạng mục nền phụ thuộc vào các kết quả phía sau thực sự được chọn. Không ghi nhận toàn bộ giá trị tiềm năng của năm tính năng nếu lộ trình chỉ có nguồn lực cho một tính năng.

## 4. Rủi ro: ưu tiên bằng chứng và biện pháp xử lý

Rủi ro không đồng nghĩa với “việc khó”. Trong quyết định sản phẩm, có thể phải đối diện với:

- **Rủi ro giá trị:** người dùng không cần hoặc không chọn giải pháp.
- **Rủi ro sử dụng:** người dùng cần nhưng không thể hoàn thành thao tác.
- **Rủi ro khả thi:** công nghệ hoặc năng lực hiện có không đáp ứng được.
- **Rủi ro kinh doanh và vận hành:** chi phí phục vụ quá lớn, quy trình hỗ trợ không theo kịp hoặc triển khai gây gián đoạn.
- **Rủi ro tổn hại:** phương án có thể ảnh hưởng nghiêm trọng đến dữ liệu, sự an toàn hoặc quyền lợi người dùng.

Làm rõ rủi ro theo một phát biểu có thể kiểm tra:

> Nếu lượng yêu cầu tăng như giả định của chiến dịch, luồng đặt hàng có thể chậm vượt ngưỡng nhóm vận hành chấp nhận, làm tăng đơn không hoàn tất. Hiện chưa có kiểm tra tải đại diện cho mức sử dụng đó.

Tốt hơn nhiều so với “rủi ro kỹ thuật cao”. Phát biểu rõ cho phép giao chủ sở hữu, xác định bằng chứng và chọn biện pháp.

### 4.1. Đánh giá vừa đủ để quyết định

Một bảng rủi ro hữu ích có: sự kiện, dấu hiệu/bằng chứng, mức ảnh hưởng, khả năng xảy ra ước lượng, mức chưa biết, người chịu trách nhiệm, biện pháp và rủi ro còn lại. Khi bằng chứng yếu, dùng khoảng hoặc mô tả định tính thay vì tạo xác suất có vẻ chính xác.

Tích “xác suất × thiệt hại” có thể là một ước lượng tham khảo nếu hai đầu vào có cơ sở và đơn vị rõ ràng. Nó không thay thế giới hạn an toàn hoặc nghĩa vụ đã xác nhận. Hai phương án có tổn thất trung bình tương tự vẫn có thể rất khác nhau về hậu quả nghiêm trọng nhất và khả năng phục hồi.

### 4.2. Chọn cách xử lý trước khi cộng thêm điểm

| Cách xử lý | Ví dụ trong phát triển sản phẩm |
|---|---|
| Tránh | Không mở rộng một luồng chưa đáp ứng điều kiện phát hành |
| Giảm | Kiểm thử, giới hạn đối tượng, bổ sung giám sát hoặc cơ chế hoàn tác |
| Chia sẻ trách nhiệm có thỏa thuận | Thống nhất hỗ trợ và cam kết vận hành với đối tác; vẫn làm rõ trách nhiệm còn lại của mình |
| Chấp nhận có chủ sở hữu | Ghi rõ mức rủi ro còn lại, người có thẩm quyền chấp nhận và điều kiện xem xét lại |

Đừng tự nhận thay người có trách nhiệm một rủi ro vượt thẩm quyền của nhóm sản phẩm.

Nếu chưa biết có nên đầu tư hay không, ưu tiên một bước học tập nhỏ có thể làm thay đổi quyết định: phỏng vấn kiểm chứng vấn đề, nguyên mẫu, thử nghiệm kỹ thuật hoặc kiểm tra tải. Bước này phải có câu hỏi, giới hạn thời gian, tiêu chí kết thúc và hành động cho từng kết quả. “Nghiên cứu thêm” không có điểm dừng chỉ trì hoãn lựa chọn.

Ví dụ: “Dành tối đa bốn ngày công để đánh giá khả năng chịu tải theo kịch bản đã thống nhất. Nếu đạt, tiếp tục chuẩn bị chiến dịch; nếu không đạt, giảm quy mô hoặc hoãn chiến dịch và ước lượng lại phương án.” Kết quả đạt chỉ giảm rủi ro đã được kiểm tra, không chứng minh toàn bộ hệ thống không còn rủi ro.

## 5. Khẩn cấp: nhìn giá trị theo thời gian, không nhìn tiếng nói lớn nhất

Hai việc có cùng giá trị tại thời điểm hiện tại có thể cần thứ tự khác nhau:

- Việc A còn gần nguyên giá trị nếu làm sau hai tuần.
- Việc B chỉ có ích trước khi chiến dịch bắt đầu; sau đó giá trị giảm mạnh.

Cần mô tả **hình dạng của thiệt hại do chậm**, không chỉ gắn nhãn “gấp”.

| Tình huống | Đặc điểm thời gian | Cách xử lý |
|---|---|---|
| Cơ hội tương đối ổn định | Chậm một khoảng ngắn chưa làm mất nhiều giá trị | So sánh với các cơ hội khác theo giá trị và nguồn lực |
| Cơ hội mất dần | Mỗi khoảng trì hoãn đều làm mất một phần lợi ích | Xem xét chi phí trì hoãn và thời gian đến kết quả |
| Cửa sổ hữu hạn | Phải sẵn sàng trước sự kiện hoặc mốc thị trường | Kiểm tra toàn bộ chuỗi phụ thuộc trước hạn |
| Nghĩa vụ có mốc dừng | Chậm có thể khiến không đáp ứng điều kiện đã xác nhận | Lập kế hoạch ngược, bảo vệ phạm vi tối thiểu và đường dự phòng |

Một công việc có ngày đề xuất không nhất thiết có cửa sổ giá trị thật. Hỏi “Nếu chậm một tuần, điều gì thay đổi và có bằng chứng nào?” Nếu câu trả lời chỉ là “vì đã đưa vào slide”, đó là một cam kết nội bộ cần xem xét, không phải bằng chứng nhu cầu người dùng biến mất.

### 5.1. Tính thời điểm cần bắt đầu

Đừng đợi đến gần hạn mới gọi việc là khẩn cấp:

```text
Ngày bắt đầu muộn nhất có kế hoạch
= Hạn cần sẵn sàng
  − Thời lượng chuỗi phụ thuộc quyết định ngày hoàn tất
  − Khoảng đệm được chọn

Độ dư lịch
= Ngày bắt đầu muộn nhất có kế hoạch − Ngày bắt đầu dự kiến
```

Tất cả đại lượng phải dùng cùng lịch làm việc. Thời lượng chuỗi phụ thuộc cần tính cả thời gian chờ, phê duyệt và kiểm chứng, không chỉ thời gian trực tiếp làm. Với các nhánh song song, xét nhánh chi phối ngày hoàn tất; khi cùng tranh một nguồn lực, phải điều chỉnh lịch theo năng lực thật.

Ngày công là lượng lao động; ngày lịch là thời gian trôi qua. Mười ngày công không tự động bằng năm ngày lịch khi có hai người. Một số bước không thể chia nhỏ, và người thứ hai có thể không sở hữu kỹ năng cần thiết.

Độ dư âm cho biết phương án hiện tại không đáp ứng hạn theo giả định đã dùng. Đó là tín hiệu cần đổi phạm vi, đổi cách làm, điều chỉnh nguồn lực có xác nhận hoặc thương lượng lại cam kết. Không giải quyết bằng cách đánh dấu tất cả công việc là “ưu tiên số một”.

## 6. Kết hợp các yếu tố bằng hai vòng quyết định

### Vòng A: Tạo tập phương án khả thi

1. Xác nhận mục tiêu sản phẩm và kết quả cho người dùng.
2. Xác nhận các điều kiện bắt buộc, phạm vi tối thiểu và hạn thực tế.
3. Gom công việc cùng phụ thuộc thành các gói đạt kết quả.
4. Xác định năng lực theo thời gian, vai trò và các nguồn lực khan hiếm.
5. Loại hoặc sửa phương án vi phạm hạn, phụ thuộc hoặc giới hạn rủi ro không được phép vượt.

“Loại phương án” không nhất thiết là bỏ mục tiêu. Có thể thay đổi cách đạt mục tiêu. Ví dụ, thay vì xây đầy đủ một bảng điều khiển, thử cung cấp một báo cáo phạm vi hẹp nếu báo cáo đó vẫn trả lời được câu hỏi cốt lõi của người dùng và có cách vận hành chấp nhận được.

Nếu ngay cả tập việc bắt buộc tối thiểu cũng vượt năng lực, **chưa có lộ trình khả thi**. Cần đưa ra chênh lệch nguồn lực, hậu quả và các lựa chọn cụ thể để người có thẩm quyền quyết định. Không lấp khoảng thiếu bằng giả định làm thêm giờ vô hạn hoặc bỏ kiểm chứng cần thiết.

### Vòng B: Chọn giá trị tốt nhất trong các phương án khả thi

Khi đã biết phần nguồn lực còn lại, so sánh các lựa chọn theo:

- Giá trị kỳ vọng đối với vấn đề ưu tiên và định vị sản phẩm.
- Bằng chứng hỗ trợ và mức chưa chắc chắn.
- Thiệt hại do trì hoãn hoặc cửa sổ có thể mất.
- Tổng công sức của gói, gồm phần mở khóa và công việc phát hành cần thiết.
- Khả năng giảm một bất định có ảnh hưởng lớn đến đầu tư tiếp theo.
- Chi phí cơ hội của việc sử dụng nguồn lực khan hiếm.

Có thể dùng công cụ chấm điểm đã được nhóm thống nhất để hỗ trợ so sánh. Nhưng không ép tất cả yếu tố thành các điểm cộng độc lập. Nếu phần “giá trị” đã bao gồm lợi ích giảm lỗi, không cộng lại cùng lợi ích ấy trong cột “giảm rủi ro”. Nếu đã tính phần mất giá trị do chậm, cần tránh thưởng thêm lần nữa chỉ vì nhãn “khẩn cấp”.

Kết quả cuối cùng nên gồm **việc được chọn, thứ tự, điều kiện tiếp tục và việc chưa chọn**. Một con số xếp hạng không thay thế được bốn nội dung này.

## 7. Sản phẩm mẫu: phương án ưu tiên sáu tuần hoàn chỉnh

Đây là tình huống giả định phục vụ học tập, không phải dữ liệu thực tế của một doanh nghiệp.

Một nhóm quản lý ứng dụng đặt hàng cho cửa hàng có mục tiêu giảm đơn không hoàn tất và duy trì khả năng đặt hàng. Nhóm có hai kỹ sư, mỗi người năm ngày làm việc mỗi tuần, trong sáu tuần:

```text
Năng lực danh nghĩa: 2 × 5 × 6 = 60 ngày công
Dành cho vận hành và gián đoạn thông thường: 12 ngày công
Năng lực dùng để lập kế hoạch: 48 ngày công, phân bổ 8 ngày công/tuần
```

Khoản dành cho vận hành không được tính lần nữa là nguồn lực rảnh để cam kết tính năng. Giả sử các đầu việc dưới đây có thể phân chia phù hợp giữa hai kỹ sư và không có nút thắt kỹ năng riêng; đây là giả định phải kiểm tra nếu áp dụng vào nhóm thật.

### 7.1. Dữ kiện và các gói công việc

Nhà cung cấp đã xác nhận giao diện đặt hàng v1 ngừng hoạt động vào **cuối tuần 4**. Nhóm phải duy trì luồng đang có, nhưng không cần bổ sung tính năng mới trong lần chuyển đổi. Một chiến dịch riêng dự kiến bắt đầu **đầu tuần 5**; có thể hủy chiến dịch nếu điều kiện vận hành chưa đạt.

| Mã | Công việc | Ngày công | Phụ thuộc và điều kiện |
|---|---|---:|---|
| A | Xin và kiểm tra quyền truy cập môi trường v2 | 1 | Có thêm thời gian chờ đối tác tối đa một tuần trong giả định kế hoạch |
| B | Xây bộ chuyển đổi sang v2 | 8 | Sau A; công việc có thể chia phù hợp cho hai kỹ sư |
| C | Kiểm thử đầu cuối và kiểm chứng phương án hoàn tác trước khi v1 đóng | 4 | Sau B |
| D | Chuyển đổi, theo dõi và xác nhận luồng đặt hàng | 1 | Sau C; mục tiêu hoàn tất đầu tuần 4 |
| E | Bổ sung đo lường bước bỏ dở đặt hàng | 3 | Không có phụ thuộc trong danh sách |
| F | Xây và kiểm thử biến thể đơn giản hóa bước đặt hàng | 7 | Sau E; cần thêm thời gian quan sát sau triển khai để kết luận hiệu quả |
| I | Kiểm tra tải và kết luận khả năng phục vụ chiến dịch | 4 | Phải có kết luận trước khi tiếp tục G |
| G | Chuẩn bị luồng nhận đơn cho chiến dịch | 6 | Sau I và chỉ tiếp tục nếu điều kiện đã thống nhất được đáp ứng; sẵn sàng cuối tuần 4 |
| H | Bảng điều khiển báo cáo đầy đủ | 20 | Không có hạn cứng trong sáu tuần |

Ở tình huống này, phương án hoàn tác về v1 chỉ dùng được khi v1 còn hoạt động. Khi v1 đã đóng, nhóm cần kế hoạch xử lý sự cố trên v2 hoặc phương án duy trì dịch vụ đã được người phụ trách vận hành chấp thuận. Không coi “có rollback” là lời giải vô thời hạn.

Nhóm đã kiểm chứng rằng vấn đề bỏ dở đặt hàng đáng đầu tư. Nhu cầu báo cáo là có thật nhưng bằng chứng cho phạm vi đầy đủ H còn yếu hơn. Chiến dịch có cửa sổ thời gian thật nhưng không phải nghĩa vụ bắt buộc.

Các gói ban đầu:

```text
Duy trì đặt hàng:       A + B + C + D = 14 ngày công
Kiểm chứng cải tiến:    E + F         = 10 ngày công
Chuẩn bị chiến dịch:    I + G         = 10 ngày công
Báo cáo đầy đủ:         H             = 20 ngày công
Tổng:                                 54 ngày công
```

54 lớn hơn 48: không thể nhận cả bốn gói trong phạm vi và giả định hiện tại. Chênh lệch sáu ngày công chỉ nói lên thiếu năng lực tổng thể; còn phải kiểm tra cả năng lực trước từng hạn.

### 7.2. Lựa chọn phạm vi và trình tự

Nhóm chọn ba gói đầu, với G là lựa chọn có điều kiện sau I. Nhóm cũng xác định được lát cắt **H1, tám ngày công**, chỉ cung cấp báo cáo hằng ngày cho một nhóm cửa hàng, không có lịch sử mở rộng hay xuất báo cáo tùy chỉnh. Người dùng mục tiêu xác nhận lát cắt này vẫn hữu ích; H1 có thể phát hành độc lập, không phải “làm được 40% H”.

Tổng kế hoạch cơ sở:

```text
14 + 10 + 10 + 8 = 42 ngày công
48 − 42 = 6 ngày công chưa cam kết
```

Một lịch minh họa, **với điều kiện A được xác nhận sẵn sàng cuối tuần 1 và I đạt tiêu chí**, là:

| Tuần | Phân bổ ngày công | Tổng | Mốc hoặc điều kiện cần giữ |
|---|---|---:|---|
| 1 | A: 1; E: 3; I: 4 | 8 | Xác nhận quyền truy cập; quyết định có tiếp tục G không |
| 2 | B: 8 | 8 | Bộ chuyển đổi đủ điều kiện chuyển sang kiểm thử |
| 3 | C: 4; G: 4 | 8 | C hoàn tất trước D; G chỉ làm sau khi I đạt |
| 4 | D: 1; G: 2; F: 5 | 8 | D mục tiêu đầu tuần; G hoàn tất trước chiến dịch |
| 5 | F: 2; H1: 6 | 8 | F sẵn sàng triển khai giới hạn và bắt đầu quan sát |
| 6 | H1: 2; chưa cam kết: 6 | 8 | H1 hoàn tất; giữ lựa chọn sử dụng sáu ngày công còn lại |

Cột “chưa cam kết” là năng lực chưa giao việc, không phải công việc đã thực hiện. Lịch trên chỉ là một phương án phân bổ theo tuần, chưa thay thế lịch chi tiết và xác nhận của người làm.

Điểm quan trọng của phương án:

- A được kéo lên sớm vì thời gian chờ bên ngoài, không phải vì nó có giá trị trực tiếp lớn nhất.
- B, C và D bảo vệ điều kiện duy trì dịch vụ. Mục tiêu D đầu tuần 4 để còn khoảng thời gian xử lý trước khi v1 đóng; cần kiểm tra độ đủ của khoảng đệm bằng ước lượng cụ thể.
- I được làm sớm để tránh chi sáu ngày công cho G khi điều kiện vận hành chưa đạt.
- F có giá trị nhưng không có hạn cứng, nên có thể trải qua tuần 4 và 5. Xây xong F chưa đồng nghĩa đã chứng minh giảm bỏ dở.
- H không được nhận nguyên gói. H1 chỉ được chọn vì tạo kết quả độc lập, không chỉ vì vừa ô lịch.
- Sáu ngày công chưa cam kết không bù được một hạn đã lỡ ở tuần 2. Năng lực xuất hiện sau không thể tự chuyển ngược thời gian.

### 7.3. Khi giả định thay đổi

Nếu A chưa sẵn sàng cuối tuần 1, nhóm cần đánh giá ngay đường đi B → C → D. Có thể làm phần không cần quyền truy cập bằng dữ liệu mẫu nếu hợp lệ, nhưng vẫn phải giữ thời gian kiểm chứng với hệ thống thật. Nếu vẫn không đạt hạn, trình bày phương án và hậu quả cho người có thẩm quyền thay vì hứa ngày cũ.

Nếu I không đạt, **không tự động tiếp tục G**. Nhóm cần so sánh giảm quy mô chiến dịch, khắc phục điểm nghẽn hoặc hủy chiến dịch. Ngày công của G chưa sử dụng chỉ trở thành năng lực có thể phân bổ lại sau khi quyết định dừng hoặc đổi phạm vi được xác nhận.

Nếu B tăng ước lượng, xem xét giảm hoặc lùi công việc tùy chọn trong các tuần liên quan, rồi dựng lại lịch. Việc bỏ H1 ở tuần 5–6 không đương nhiên cứu được mốc chuyển đổi tuần 4; cần chỉ ra nguồn lực nào thực sự được giải phóng trước hạn.

Nếu F triển khai xong nhưng dữ liệu chưa đủ, tiếp tục quan sát theo tiêu chí đã định. Không gắn kết luận thành công vào ngày hoàn tất phát triển chỉ để báo cáo lộ trình đẹp.

### 7.4. Bộ quy tắc quyết định và tiêu chí nghiệm thu

**Sản phẩm đầu ra** của ca này là lịch 42 ngày công ở mục 7.2, bộ quy tắc dưới đây và bản ghi quyết định ở mục 8. Đây là phương án cơ sở có điều kiện, không phải cam kết rằng các giả định chắc chắn xảy ra. Vai trò trong tình huống: quản lý sản phẩm sở hữu lựa chọn phạm vi; trưởng kỹ thuật xác nhận ước lượng và phụ thuộc; người phụ trách vận hành xác nhận điều kiện phục vụ; người phụ trách chiến dịch quyết định giảm quy mô hoặc hủy chiến dịch trong thẩm quyền của mình.

| Mã quy tắc | Khi quan sát được | Quyết định áp dụng | Bằng chứng để đóng hoặc xem xét lại |
|---|---|---|---|
| Q1 | A sẵn sàng cuối tuần 1; các ước lượng giữ nguyên | Giữ A–D là gói tối thiểu 14 ngày công; D mục tiêu đầu tuần 4 | Kết quả C, xác nhận luồng sau D và phương án xử lý lỗi trên v2 được vận hành chấp thuận |
| Q2 | I đạt các điều kiện vận hành đã thống nhất trước khi kiểm tra | Cho phép G dùng sáu ngày công và hoàn tất cuối tuần 4 | Kết luận I có người xác nhận; G được kiểm tra trước khi bắt đầu chiến dịch |
| Q3 | I không đạt hoặc chưa đủ bằng chứng | Giữ G ở trạng thái bị chặn; so sánh giảm quy mô, khắc phục hoặc hủy, không ngầm giữ lời hứa cũ | Quyết định của người phụ trách; ước lượng mới và kết quả kiểm tra lại nếu đổi quy mô |
| Q4 | A trễ hoặc B tăng ước lượng, đe dọa D | Dựng lại chuỗi A–D, chỉ rõ năng lực trước hạn và đưa quyết định vượt thẩm quyền lên người phụ trách | Lịch sửa đổi có thời gian chờ, kiểm chứng thật và khoảng đệm; không lấy chỗ trống tuần 6 để bù hạn tuần 4 |
| Q5 | F đã triển khai nhưng chưa đủ dữ liệu kết quả | Ghi “đã triển khai, chưa kết luận”; tiếp tục quan sát theo tiêu chí đã chốt | Dữ liệu đủ điều kiện phân tích và chỉ số bảo vệ trong giới hạn trước khi kết luận mở rộng |

Tiêu chí chấp nhận cho chính phương án ưu tiên:

1. **Given** năng lực kế hoạch là tám ngày công mỗi tuần và I đạt, **When** đối chiếu lịch cơ sở, **Then** mỗi tuần không vượt tám ngày công, tổng cam kết là 42, còn sáu ngày công chưa cam kết và không dùng lại 12 ngày công dành cho vận hành.
2. **Given** C chưa hoàn tất hoặc chưa xác nhận được phương án vận hành sau khi v1 đóng, **When** đánh giá mức sẵn sàng của D, **Then** không ghi chuyển đổi đã đủ điều kiện chỉ vì B đã xây xong; trưởng kỹ thuật và vận hành phải xác nhận phần còn thiếu.
3. **Given** I không đạt, **When** cập nhật kế hoạch, **Then** G vẫn bị chặn cho tới khi có phương án được chấp thuận và bằng chứng mới phù hợp; bảng ưu tiên ghi rõ cam kết nào thay đổi.
4. **Given** có yêu cầu báo cáo mới trước tuần 4, **When** cân nhắc thay thế công việc, **Then** bản ghi phải nêu việc bị lùi, nguồn lực đúng thời điểm và hậu quả với D/G; chỉ có tổng ngày công còn trống là chưa đủ để chấp nhận.

Ba lựa chọn thiết kế cần bảo vệ là: tách A làm sớm để lộ thời gian chờ; đặt I trước G để quyết định đầu tư dựa trên bằng chứng; chọn H1 có giá trị độc lập thay cho H đầy đủ để giữ phương án vừa năng lực. Nhánh Q3 và Q4 bảo đảm kế hoạch vẫn có cách phản ứng khi điều kiện cơ sở sai, thay vì tiếp tục mọi việc theo quán tính.

## 8. Ghi lại quyết định để các bên hiểu cùng một kế hoạch

Một bản ghi ngắn nên trả lời:

```text
Mục tiêu: Duy trì luồng đặt hàng và kiểm chứng khả năng giảm bỏ dở.

Điều kiện bắt buộc: Chuyển đổi khỏi v1 trước khi nhà cung cấp đóng cuối tuần 4.
Phạm vi tối thiểu: Giữ luồng hiện hữu, kiểm chứng và có phương án vận hành khi có lỗi.

Được chọn: A–D; E–F; I; G có điều kiện; H1 phạm vi hẹp.
Chưa chọn: H đầy đủ và các phần vượt phạm vi H1.

Giả định chính: A sẵn sàng cuối tuần 1; năng lực kế hoạch 8 ngày công/tuần;
I đạt điều kiện trước G; phân bổ kỹ năng phù hợp.

Điểm xem xét lại: A trễ; I không đạt; ước lượng đường chuyển đổi thay đổi;
chỉ số vận hành vượt giới hạn đã thống nhất.

Quyết định cần chuyển cấp: Nguy cơ không giữ được luồng đặt hàng trước hạn;
chấp nhận rủi ro vượt thẩm quyền nhóm; thay đổi cam kết với bên liên quan.
```

Khi truyền đạt, phân biệt **đã cam kết**, **dự kiến** và **chỉ làm nếu điều kiện đạt**. “G có trong lộ trình” nhưng không nói đến điều kiện I sẽ dễ bị hiểu thành một lời hứa vô điều kiện.

Với thay đổi ưu tiên, nói rõ công việc nào bị thay thế, hệ quả đối với người dùng và mốc nào thay đổi. Không thêm một việc khẩn cấp vào kế hoạch mà giữ nguyên mọi lời hứa khác.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. Cộng điểm cho mọi yếu tố rồi chọn tính năng cao điểm dù chưa đủ điều kiện phát hành | Nhầm điểm so sánh với điều kiện khả thi; một việc được xếp đầu nhưng vẫn không thể phát hành, hoặc lợi ích giảm rủi ro bị tính hai lần | Tách vòng ràng buộc khỏi vòng so sánh giá trị. Sai: “F cao điểm nên làm trước E”. Đúng: so cả gói E + F và xác nhận điều kiện đo lường trước khi chọn. |
| 2. Gắn nhãn bắt buộc cho mọi công việc hạ tầng | Nhầm giải pháp quen thuộc với nghĩa vụ; năng lực bị khóa vào đầu tư nền chưa gắn với kết quả được chọn | Ghi nguồn xác nhận, hậu quả, hạn và phạm vi tối thiểu; hỏi công việc mở khóa kết quả nào, giảm rủi ro nào và có lát cắt nhỏ hơn không. Không có bằng chứng thì giữ là đề xuất cần làm rõ, không tự nâng thành ràng buộc. |
| 3. Chỉ ước lượng phần phát triển tính năng | Bỏ kiểm thử, chuyển dữ liệu, hướng dẫn hỗ trợ và theo dõi phát hành làm gói trông rẻ hơn thực tế; việc “xong” nhưng chưa sử dụng được | Tính mọi điều kiện đạt kết quả vào gói. Sai: chuyển đổi chỉ tốn B = 8. Đúng: A + B + C + D = 14 ngày công, chưa kể thời gian chờ phải thể hiện trên lịch. |
| 4. Chỉ nhìn tổng số người, quên năng lực theo vai trò và thời điểm | Người duy nhất phê duyệt bảo mật có thể bận đúng tuần cần thiết; tổng năng lực đủ nhưng mốc vẫn trễ | Xác nhận lịch của nguồn lực khan hiếm và thời gian chờ. Ghi riêng công sức, thời lượng và người phụ trách; không đổi mười ngày công thành năm ngày lịch chỉ vì có hai người. |
| 5. Dùng khoản dự phòng cho gián đoạn để nhận thêm cam kết ngay từ đầu | Nhầm 12 ngày công vận hành với sáu ngày công chưa cam kết; kế hoạch mất khả năng hấp thụ sự cố nhưng vẫn báo đủ bảo vệ | Giữ hai khoản riêng. Nếu đề xuất lấy dự phòng làm tính năng, nêu rõ mức bảo vệ bị giảm, đánh giá lại hạn và xin quyết định đúng thẩm quyền trước khi sửa cam kết. |
| 6. Tiếp tục G chỉ vì đã chuẩn bị hoặc đã chi tiền, dù I không đạt | Chi phí chìm lấn át bằng chứng mới; tiếp tục mở rộng có thể tạo thêm chi phí và rủi ro không chấp nhận được | Giữ G bị chặn; so sánh chi phí và lợi ích còn lại của khắc phục, giảm quy mô hoặc dừng. Chỉ tiếp tục khi điều kiện và người chấp nhận rủi ro còn lại đã rõ. |
| 7. Lập kế hoạch một lần rồi giữ nguyên khi A trễ hoặc có việc khẩn mới | Bỏ qua giả định thay đổi khiến các nhóm giữ những lời hứa không còn cùng khả thi; thêm việc mà không bỏ việc khác | Cập nhật nhánh phụ thuộc bị ảnh hưởng và mọi nhánh tranh cùng nguồn lực. Ghi việc bị thay thế, mốc đổi và hậu quả; không cần chấm lại toàn danh sách nếu thay đổi chỉ giới hạn ở một nhánh. |

## Bài thực hành

Mỗi bài dưới đây là **một tình huống độc lập**; không mang thay đổi từ bài trước sang bài sau. Các con số là dữ liệu giả định cho học tập. Nộp bảng hoặc bản ghi quyết định ngắn, không chỉ nêu một nhãn ưu tiên.

### Bài 1. Tính đủ gói trước khi xếp hạng

**Đầu vào:** Một nhóm còn 12 ngày công kế hoạch sau khi đã trừ vận hành. E là đo lường, cần ba ngày công; F là biến thể đặt hàng, cần bảy ngày công và chỉ đánh giá được sau E. H1 là báo cáo độc lập, cần tám ngày công. Không việc nào có hạn cứng, không có phụ thuộc khác.

**Đầu ra:** Tính công sức và năng lực còn lại của hai phương án E + F và H1. Kết luận có nhận đồng thời cả hai được không; nêu hai loại bằng chứng cần có để chọn giữa chúng thay vì chỉ nhìn việc nào nhỏ hơn.

### Bài 2. Tách hoàn tất triển khai khỏi kết quả

**Đầu vào:** F được xây và kiểm thử xong, triển khai giới hạn cuối tuần 5. Mục tiêu là giảm bỏ dở đặt hàng. Kế hoạch đánh giá đã thống nhất có thời gian quan sát và chỉ số bảo vệ, nhưng cuối tuần 5 dữ liệu chưa đủ điều kiện phân tích. Người phụ trách muốn ghi “F thành công”.

**Đầu ra:** Viết trạng thái báo cáo thay thế trong tối đa ba câu; liệt kê bằng chứng đã có, bằng chứng còn thiếu và điều kiện cho phép kết luận thành công hoặc cần điều chỉnh.

### Bài 3. Xử lý phụ thuộc bên ngoài bị trễ

**Đầu vào:** Giao diện v1 đóng cuối tuần 4. A là quyền truy cập v2, nay chỉ sẵn sàng cuối tuần 2 thay vì cuối tuần 1. Sau A cần B: tám ngày công, C: bốn ngày công kiểm thử thật, rồi D: một ngày công chuyển đổi. Nhóm có tám ngày công kế hoạch mỗi tuần. Chưa biết chính xác công việc nào chia được, thời lượng kiểm chứng và thời gian chờ bổ sung.

**Đầu ra:** Liệt kê ít nhất bốn thông tin cần xác nhận trước khi hứa lại ngày D; phân biệt phần có thể chuẩn bị bằng dữ liệu mẫu với bằng chứng phải chờ hệ thống thật. Viết điều kiện chuyển cấp nếu lịch sửa đổi không đáp ứng hạn.

### Bài 4. Thiết kế nhánh dừng sau kiểm chứng

**Đầu vào:** Chiến dịch dự kiến bắt đầu đầu tuần 5 nhưng có thể hủy. I đã dùng bốn ngày công và kết luận chưa đáp ứng điều kiện vận hành. G cần thêm sáu ngày công, chưa bắt đầu, chỉ được tiếp tục khi I đạt. Chưa có ước lượng chi phí khắc phục hay kết quả kiểm tra với quy mô thấp hơn.

**Đầu ra:** Lập bảng hai phương án khác nhau, mỗi phương án có hành động, bằng chứng hoặc người xác nhận cần có, điều kiện tiếp tục/dừng G và tác động nguồn lực. Không giả định việc giảm quy mô tự động an toàn hoặc coi sáu ngày công là đã tiêu.

### Bài 5. Tổng hợp quyết định khi có yêu cầu chen ngang

**Đầu vào:** Tuần 3 đã phân bổ C: bốn ngày công và G: bốn ngày công, bằng toàn bộ năng lực tám ngày công của tuần. C phải hoàn tất trước D ở tuần 4; G cần thêm hai ngày công tuần 4 để sẵn sàng cuối tuần 4. Một yêu cầu báo cáo mới cần ba ngày công ngay tuần 3, chưa có nghĩa vụ hoặc cửa sổ giá trị được xác nhận. Sáu ngày công chưa cam kết chỉ nằm ở tuần 6; không có nguồn lực bổ sung được xác nhận.

**Đầu ra:** Tính mức vượt năng lực tuần 3; viết bản ghi đề xuất hoãn yêu cầu mới hoặc thay thế việc cũ, kèm thông tin còn phải xác minh, việc có thể bị lùi, hậu quả và người quyết định. Nêu rõ vì sao chỗ trống tuần 6 không tự giải quyết yêu cầu tuần 3.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** E + F = 3 + 7 = **10 ngày công**, còn **hai**; H1 = **tám ngày công**, còn **bốn**. Nhận cả hai cần **18 ngày công**, vượt năng lực **sáu**, nên chưa có phương án nhận đồng thời trong giới hạn đã cho. Cần bằng chứng về mức độ quan trọng của vấn đề/kết quả kỳ vọng và mức tin cậy hoặc tổn thất do trì hoãn của từng cơ hội. Chọn H1 chỉ vì nhỏ hơn sẽ bỏ qua giá trị; chọn F mà bỏ E sẽ so sai chi phí đạt kết quả.
2. **Bài 2:** Có thể báo: “F đã được xây, kiểm thử và triển khai giới hạn cuối tuần 5. Dữ liệu kết quả chưa đủ điều kiện phân tích nên chưa kết luận giảm bỏ dở. Nhóm tiếp tục quan sát theo kế hoạch đánh giá và kiểm tra chỉ số bảo vệ.” Bằng chứng sẵn có xác nhận đầu ra, chưa xác nhận kết quả. Chỉ kết luận khi dữ liệu đạt điều kiện đã thống nhất, kết quả đáp ứng tiêu chí và không vi phạm giới hạn bảo vệ; nếu chưa đủ thì giữ trạng thái chưa kết luận, không tự đặt ngưỡng mới sau khi nhìn số liệu.
3. **Bài 3:** Cần xác nhận ít nhất: phần B thực sự cần quyền truy cập; khả năng chia việc và kỹ năng người làm; thời lượng thực tế của C/D; thời gian chờ đối tác hoặc phê duyệt; khoảng đệm và phương án vận hành sau v1. B không thể giữ nguyên giả định bắt đầu tuần 2 nếu toàn bộ B cần A. Có thể chuẩn bị hợp đồng dữ liệu, dữ liệu mẫu và kịch bản kiểm thử trước, nhưng quyền truy cập, tích hợp v2 và bằng chứng kiểm thử thật vẫn phải xác nhận. Không thể kết luận chắc chắn kịp hay trễ chỉ từ ngày công. Nếu lịch sửa đổi cho thấy không giữ được luồng đặt hàng trước hạn, trình bày chênh lệch, phạm vi tối thiểu và phương án duy trì dịch vụ cho người có thẩm quyền quyết định, không âm thầm giữ ngày cũ.
4. **Bài 4:** Phương án một là **giảm quy mô hoặc khắc phục rồi kiểm tra lại**: cần ước lượng phần mới, điều kiện phục vụ được vận hành chấp thuận và kết quả kiểm tra phù hợp trước khi mở G; nếu vẫn không đạt hoặc không còn kịp thì dừng/hoãn. Chi phí kiểm tra lại và khắc phục phải đưa vào lịch, nên chưa thể khẳng định kế hoạch còn khả thi. Phương án hai là **hủy/hoãn chiến dịch** theo quyết định của người phụ trách, giữ G không thực hiện và cập nhật cam kết liên quan. Bốn ngày công của I đã dùng không được lấy lại; sáu ngày công G chưa dùng chỉ trở thành năng lực để phân bổ lại sau khi xác nhận dừng/đổi kế hoạch, đúng thời điểm và kỹ năng. Chi phí đã bỏ ra không phải lý do tiếp tục khi điều kiện chưa đạt.
5. **Bài 5:** Tuần 3 thành **11 ngày công**, vượt **ba**. Đề xuất cơ sở là chưa nhận yêu cầu mới trong tuần 3: chưa có bằng chứng về nghĩa vụ/cửa sổ giá trị đủ để thay C hoặc G. Cần xác minh người dùng hưởng lợi, hậu quả chậm, lát cắt tối thiểu và hạn thật; quản lý sản phẩm phối hợp trưởng kỹ thuật, vận hành và người phụ trách chiến dịch để xác nhận đánh đổi đúng thẩm quyền. Nếu chọn chen ngang, phải chỉ rõ ít nhất ba ngày công đúng kỹ năng được giải phóng trước hạn, lịch sửa đổi và ảnh hưởng lên D/G. C bị lùi đe dọa D; G bị lùi có thể mất chiến dịch. Sáu ngày công tuần 6 không quay ngược về tuần 3; bỏ H1 ở tuần 5–6 cũng không mặc nhiên cứu một mốc trước đó.

</details>

## Câu hỏi tự kiểm tra

1. Phụ thuộc để bắt đầu khác phụ thuộc để phát hành như thế nào? Sự khác biệt này cho phép nhóm làm gì?
2. Một yêu cầu được gắn nhãn “tuân thủ” cần những bằng chứng gì trước khi trở thành ràng buộc của kế hoạch?
3. Vì sao hai rủi ro có cùng tổn thất kỳ vọng vẫn có thể cần cách xử lý khác nhau?
4. Độ dư lịch âm có ý nghĩa gì? Vì sao chỉ tăng điểm khẩn cấp không giải quyết được nó?
5. Nếu E mở khóa ba sáng kiến nhưng chỉ hai sáng kiến được chọn, cần xử lý công sức E và giá trị mở khóa như thế nào?
6. Khi A chờ B và B lại chờ A, nhóm có thể lập thứ tự thực thi hợp lệ ngay không? Cần thay đổi điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Phụ thuộc để bắt đầu ngăn công việc khởi động; phụ thuộc để phát hành chỉ ngăn đưa kết quả vào sử dụng. Nhóm có thể chuẩn bị hoặc xây phần độc lập bằng hợp đồng dữ liệu/dữ liệu mẫu, nhưng vẫn phải giữ cổng kiểm chứng thật trước phát hành. Phân biệt đúng tránh chờ không cần thiết mà không xóa điều kiện chất lượng.
2. **Câu 2:** Cần nguồn yêu cầu có thể kiểm chứng, người chuyên môn xác nhận yêu cầu áp dụng, phạm vi tối thiểu, hạn, hậu quả và người có quyền chấp thuận thay đổi. Nhãn do người đề xuất tự đặt chưa đủ; ngược lại, nghĩa vụ đã xác nhận không thể bị bỏ chỉ vì điểm giá trị thấp.
3. **Câu 3:** Giá trị trung bình không thể hiện đầy đủ mức tổn hại nghiêm trọng nhất, độ bất định hoặc khả năng phục hồi. Một giới hạn an toàn hay nghĩa vụ cứng có thể loại một phương án dù tích xác suất và thiệt hại giống phương án khác; cần xét mức rủi ro còn lại và đúng người chấp nhận.
4. **Câu 4:** Theo ước lượng, lịch làm việc và khoảng đệm đã dùng, phương án dự kiến bắt đầu muộn hơn thời điểm cần bắt đầu. Tăng điểm không tạo thêm thời gian hoặc năng lực; phải đổi phạm vi/cách làm, xác nhận nguồn lực hoặc điều chỉnh cam kết và dựng lại lịch.
5. **Câu 5:** Trong tổng năng lực của phương án chọn cả hai sáng kiến, tính E chung một lần và cộng phần riêng của từng sáng kiến. Chỉ ghi nhận giá trị gắn với các kết quả thực sự được chọn, không cộng toàn bộ tiềm năng của sáng kiến thứ ba; nếu so phương án độc lập thì mỗi phương án phải chứa đủ E mà nó cần.
6. **Câu 6:** Chưa có trình tự hợp lệ vì tồn tại vòng phụ thuộc. Cần tách đầu ra nhỏ hơn, thống nhất giao diện trung gian hoặc chọn cách giải khác để phá vòng, rồi xác nhận lại điều kiện thật; đưa cả hai vào cùng một tuần không tự xóa vòng chờ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi việc gọi là bắt buộc có nguồn bằng chứng, người xác nhận, hạn và phạm vi tối thiểu được ghi rõ.
- [ ] Phân biệt được điều kiện cứng, giả định cần kiểm chứng và lựa chọn có thể thương lượng trong phương án.
- [ ] Đồ thị ghi đúng chiều phụ thuộc, không có vòng chờ chưa xử lý và phân biệt điều kiện bắt đầu/phát hành.
- [ ] Công sức bao gồm phần mở khóa, kiểm chứng và phát hành; công việc dùng chung chỉ tính một lần trong tổng phương án.
- [ ] Lịch dùng cùng đơn vị, tính thời gian chờ và xác nhận năng lực theo tuần, vai trò hoặc kỹ năng khan hiếm.
- [ ] Mốc bắt đầu cần thiết và khoảng đệm đã được so với hạn; mọi độ dư âm đều có phương án xử lý thay vì chỉ đổi nhãn ưu tiên.
- [ ] Rủi ro quan trọng có bằng chứng, chủ sở hữu, biện pháp và điều kiện tiếp tục/dừng; rủi ro vượt thẩm quyền đã được chuyển đúng người.
- [ ] Khoản dự phòng vận hành tách khỏi năng lực chưa cam kết; không dùng năng lực sau hạn để chứng minh một mốc trước hạn khả thi.
- [ ] Bản ghi nêu rõ việc được chọn, việc chưa chọn, điều kiện có hiệu lực và việc bị thay thế nếu xuất hiện yêu cầu mới.
- [ ] Ca A trễ/I không đạt đã có nhánh quyết định; kết quả phát triển và kết quả người dùng có bằng chứng nghiệm thu riêng.

## Kết luận

Ưu tiên tốt không chỉ là chọn việc có vẻ đem lại nhiều giá trị nhất. Cần biết điều gì phải xảy ra trước, rủi ro nào cần xử lý, giá trị thay đổi theo thời gian ra sao và nghĩa vụ nào thực sự không được bỏ.

Hãy bảo vệ phạm vi bắt buộc tối thiểu, tính đủ gói công việc, đưa thời gian chờ vào lịch, kiểm chứng bất định lớn trước khi đầu tư sâu và giữ rõ các điều kiện tiếp tục. Khi bằng chứng thay đổi, cập nhật phương án và nói thẳng phần đánh đổi. Nhờ vậy, lộ trình trở thành một cách điều hành quyết định sản phẩm, không chỉ là danh sách lời hứa.

## Tài liệu tham khảo

- [The Scrum Guide 2020 — Ken Schwaber và Jeff Sutherland](https://scrumguides.org/scrum-guide.html): Tra mục Product Owner, Product Backlog và Adaptation để đối chiếu trách nhiệm sắp thứ tự công việc, tính minh bạch và điều chỉnh theo bằng chứng. Hướng dẫn này không quy định một công thức chấm điểm duy nhất.
- [The Four Big Risks — Silicon Valley Product Group](https://www.svpg.com/four-big-risks/): Tra phân loại rủi ro giá trị, sử dụng, khả thi và khả năng đáp ứng điều kiện kinh doanh, cùng nguyên tắc xử lý rủi ro lớn sớm. Phần rủi ro tổn hại trong bài là góc xem xét bổ sung, không phải loại thứ năm được nguồn này định nghĩa.
- [Project dependencies — Atlassian Agile Coach](https://www.atlassian.com/agile/project-management/project-management-dependencies): Tra loại phụ thuộc, cách ánh xạ quan hệ công việc và tác động lên trình tự/lịch. Dùng để rà khả năng làm song song, điểm bàn giao và rủi ro trễ do phụ thuộc.
