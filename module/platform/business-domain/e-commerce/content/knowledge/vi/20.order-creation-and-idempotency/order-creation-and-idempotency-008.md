# Phân tích thứ tự tạo đơn, giữ tồn và giữ quyền dùng ưu đãi

> **Trọng tâm bài học:** Chọn thứ tự ghi hồ sơ mua, giữ hàng và giữ quyền ưu đãi theo ranh giới chấp nhận cùng các nhánh thất bại. **Nguyên tắc cốt lõi:** Chỉ cam kết đúng bản mua khi mọi quyền bắt buộc đã được bảo vệ; gửi lại, hết hạn và xử lý bù không được tạo thêm hàng, lượt mã hoặc khoản tiền.

## Mục tiêu học tập

- Phân biệt hồ sơ chờ, quyết định chấp nhận, giữ hàng, phân bổ và quyền dùng ưu đãi bằng bằng chứng nghiệp vụ.
- So sánh các thứ tự xử lý và chỉ ra quyền đã phát sinh, rủi ro cùng nghĩa vụ bù ở từng điểm dừng.
- Thiết kế cửa chấp nhận bảo vệ đúng phiên bản mua khi giữ quyền, hết hạn và gửi lại cạnh tranh.
- Đối chiếu số đơn, số lượng hàng, hạn mức ưu đãi và tiền qua luồng thành công, thất bại hoặc chưa rõ kết quả.
- Viết tiêu chí nghiệm thu cho sản phẩm cuối, lượt mã cuối, phản hồi mất và hoàn một phần theo phân bổ gốc.

Một khách bấm đặt hàng khi chỉ còn một sản phẩm và một lượt dùng mã giảm giá. Nếu hệ thống tạo đơn trước rồi mới phát hiện không giữ được hàng, khách có thể nhìn thấy một lời xác nhận không thực hiện được. Nếu giữ hàng trước nhưng không lưu được dấu vết lần mua, hàng có thể bị treo mà không ai biết phải giải phóng cho ai. Nếu chỉ kiểm tra mã còn lượt mà không giữ quyền dùng, hai khách có thể cùng được hứa một quyền lợi cuối cùng.

Bài học tập trung vào quyết định nghiệp vụ giữa ba việc: ghi nhận đơn, bảo đảm phần hàng có thể thực hiện và bảo đảm quyền dùng ưu đãi. Mục tiêu của bản phân tích là xác định **khi nào cửa hàng được phép chấp nhận đơn**, tác động nào còn tạm giữ, tác động nào đã trở thành cam kết, và phải xử lý thế nào khi một bước thất bại hoặc chưa biết kết quả. Thứ tự gọi các chức năng chỉ có ý nghĩa sau khi các ranh giới đó đã rõ.

Các mã đơn, thời hạn, số tiền và chính sách dưới đây là dữ kiện giả định để học và kiểm thử. Chúng không phải chính sách chung cho mọi nhà bán hay đặc tính bắt buộc của một nền tảng.

## 1. Chốt câu hỏi nghiệp vụ trước khi vẽ thứ tự

Yêu cầu “tạo đơn, giữ tồn, áp mã” thường gom nhiều ý nghĩa vào ba động từ. Người phân tích cần tách ít nhất các câu hỏi sau:

- “Tạo đơn” là cấp một mã theo dõi, lưu một bản yêu cầu hay cửa hàng đã chấp nhận bán?
- “Giữ tồn” là giữ tạm trong lúc khách chờ, phân bổ cho một đơn đã chấp nhận hay ghi nhận hàng đã ra khỏi kho?
- “Giữ ưu đãi” là xác nhận khách đủ điều kiện, dành một lượt trong hạn mức hay tính lượt đã sử dụng?
- Khách có được chấp nhận mua thiếu một dòng hoặc bỏ mã nếu một quyền không giữ được không?
- Tiền được yêu cầu trước hay sau chấp nhận đơn? Kết quả tiền chưa rõ có làm thay đổi khả năng giữ hàng không?
- Khi phản hồi mất, đâu là bằng chứng để trả lại kết quả cũ thay vì thực hiện lại cả ba việc?

Một sơ đồ chỉ ghi `tạo đơn → giữ tồn → giảm giá` chưa trả lời được câu nào trong số này. Nó có thể đúng về thứ tự thao tác nhưng sai về lời hứa với khách.

### 1.1. Sản phẩm phân tích phải bàn giao được

Sau bài này, một bản đặc tả đủ dùng cần có:

| Đầu ra | Nội dung phải nhìn thấy |
| :--- | :--- |
| Ranh giới chấp nhận | Điều kiện đồng thời về phiên bản mua, hàng, ưu đãi và tiền nếu có |
| Bảng tác động | Mỗi bước tạo mới, giữ tạm, chuyển cam kết hay giải phóng điều gì |
| Ma trận thất bại | Phân biệt thất bại xác định, kết quả chưa rõ, hết hạn và xung đột |
| Hợp đồng nhận diện | Một ý định mua và từng tác động có mã, phạm vi, số lượng riêng |
| Cửa quyết định cạnh tranh | Bên nào có quyền chốt khi hết hạn, chấp nhận và giải phóng gặp nhau |
| Bằng chứng đối chiếu | Truy từ đơn đến lượt giữ hàng, lượt giữ mã và quyết định cuối |
| Tiêu chí nghiệm thu | Kiểm chứng từng sổ hàng, quyền lợi, tiền; không chỉ đếm số đơn |

Bài không chọn cơ sở dữ liệu, hàng đợi hay giao thức triển khai. Kiến trúc có thể dùng nhiều cách để đáp ứng cùng hợp đồng nghiệp vụ. Người phân tích vẫn phải phát biểu được kết quả đúng và kết quả bị cấm khi có cạnh tranh.

## 2. Phân biệt đối tượng, quyền và sự kiện

### 2.1. Các đối tượng dễ bị nhập làm một

| Đối tượng | Ý nghĩa nghiệp vụ | Không được suy ra chỉ từ đối tượng này |
| :--- | :--- | :--- |
| Ý định mua | Một lần khách xác nhận một tập dữ kiện mua cụ thể | Đã có đơn được chấp nhận hoặc đã thu tiền |
| Yêu cầu tạo đơn | Một lần truyền hoặc xử lý của ý định mua | Một lần mua mới khi gửi lại |
| Hồ sơ đơn chờ quyết định | Bản ghi có mã để theo dõi kết quả đang xử lý | Cửa hàng đã hứa giao đúng mọi dòng |
| Đơn được chấp nhận | Cam kết bán theo phiên bản và điều kiện đã chốt | Đã thanh toán, đã xuất kho hoặc đã giao |
| Lượt giữ hàng | Quyền dành một lượng hàng trong phạm vi, thời hạn và trạng thái xác định | Hàng đã ra khỏi kho |
| Lượt giữ quyền ưu đãi | Quyền dành hạn mức dùng ưu đãi cho một lần mua | Mã đã tiêu dùng vĩnh viễn hoặc tiền giảm đã được hoàn |
| Quyết định dùng ưu đãi | Ghi nhận ưu đãi đã gắn với đơn được chấp nhận theo chính sách | Sẽ tự được trả lại khi đơn hủy hoặc trả hàng |
| Lần thử thanh toán | Một lần yêu cầu hoặc xử lý tiền | Có tiền thật đã thu thành công |

Trong bài, “lượt” là đơn vị quyền dùng đã được chính sách định nghĩa. Một chiến dịch có thể giới hạn số đơn, số sản phẩm hoặc ngân sách giảm giá. Không được lấy số lượt đặt vào bài toán ngân sách tiền mà không đổi đơn vị và quy tắc.

### 2.2. Tách yêu cầu, quyết định và kết quả thực hiện

Ví dụ, “yêu cầu giữ 1 bình” có thể nhận kết quả đang xử lý. “Quyết định cấp giữ 1 bình” xác lập quyền của lần mua trong phạm vi đã nêu. “Đã chuyển lượt giữ thành phân bổ cho đơn” là một bước khác. “Đã xuất bình” lại thuộc thực hiện kho.

Với mã giảm giá cũng cần tách:

1. Khách nhập mã.
2. Hệ thống đánh giá tập hàng và khách có đủ điều kiện không.
3. Hệ thống cấp một quyền giữ trong hạn mức còn lại.
4. Quyền đó được sử dụng cho một đơn được chấp nhận.
5. Sau hủy hoặc trả, có thể phát sinh quyết định khôi phục quyền theo chính sách riêng.

Kiểm tra đủ điều kiện ở bước 2 không bảo đảm còn hạn mức ở bước 3. Ngược lại, có một quyền giữ cũng không chứng minh phiên bản giỏ mới vẫn đủ điều kiện.

## 3. Xác định phiên bản mua và các mốc cam kết

### 3.1. Bản dữ kiện khách đã xác nhận

Thứ tự chỉ có thể kiểm chứng nếu mọi bước nói về cùng một lần mua. Bản dữ kiện tối thiểu thường cần:

- Mã ý định mua, người mua hoặc chủ thể được xác minh, kênh và phạm vi cửa hàng.
- Phiên bản giỏ hoặc bản chụp các dòng, biến thể, số lượng và lựa chọn giao hàng.
- Đơn giá, tiền giảm từng loại, phí, thuế nếu có, tổng phải trả và tiền tệ.
- Ưu đãi đã chọn, phiên bản quy tắc, phạm vi đủ điều kiện và kết quả phân bổ.
- Phương thức thanh toán, điều kiện chấp nhận và thời hạn được công bố.
- Chính sách đối với thiếu hàng, mất lượt ưu đãi và thay đổi tổng tiền.

Không nhất thiết lưu mọi dữ liệu trùng lặp. Nhưng phải dựng lại được khách đã đồng ý điều gì mà không chạy lại theo danh mục và chính sách hiện tại.

### 3.2. Bốn mốc dùng trong mô hình tham chiếu

| Mốc | Ý nghĩa | Khách nên hiểu gì? |
| :--- | :--- | :--- |
| M1: tiếp nhận | Có mã theo dõi cho ý định mua, chưa đủ điều kiện chấp nhận | Yêu cầu đang được kiểm tra |
| M2: có đủ quyền tạm giữ | Hàng và hạn mức ưu đãi đã được dành đúng phiên bản, còn hiệu lực | Chưa mặc nhiên là đơn được chấp nhận |
| M3: chấp nhận đơn | Quyết định có hiệu lực, các quyền được bảo vệ cho cam kết tương ứng | Cửa hàng đã nhận đơn theo điều kiện công bố |
| M4: kết thúc giai đoạn chờ thanh toán hoặc thực hiện tiếp | Có kết quả tiếp theo như thanh toán đủ, hết hạn chờ hoặc hủy | Xem từng trục hàng, tiền và quyền lợi |

Mô hình có thể gộp M2 và M3 về mặt triển khai. Ngược lại, M1 có thể chưa cần cấp số đơn chính thức. Đặc tả phải giữ được khác biệt ý nghĩa dù số màn hình hoặc số lời gọi ít hơn.

### 3.3. Thay đổi đầu vào giữa chừng

Nếu khách đổi số lượng, địa chỉ làm đổi phí, cách giao hoặc mã ưu đãi trong khi đang chờ, cần xác định:

- Đây là sửa một yêu cầu chưa chấp nhận hay tạo một lần xác nhận mới?
- Những quyền giữ cũ nào còn phù hợp, quyền nào phải điều chỉnh hoặc giải phóng?
- Có cần khách xác nhận lại tổng tiền không?
- Phản hồi cũ đang trên đường về được hiển thị với phiên bản nào?

Không được dùng quyền giữ của giỏ phiên bản 7 để chấp nhận âm thầm giỏ phiên bản 8. Cùng một mã yêu cầu nhưng nội dung mua khác phải có kết quả xung đột hoặc quy trình sửa được quy định, không tùy tiện áp dụng “bản mới nhất”.

## 4. Hiểu đúng hai loại giữ quyền

### 4.1. Giữ tồn theo phần hàng có thể thực hiện

Một lượt giữ tồn phải gắn với ít nhất chủ sở hữu nghiệp vụ, mã hàng hoặc biến thể, địa điểm hoặc nguồn đáp ứng nếu cần, số lượng, thời hạn, trạng thái và phiên bản quyền.

Một cách biểu diễn cho bài học là:

```text
Tồn dành cho bán chưa xuất
  = lượng chưa bị cam kết
  + lượng đang giữ tạm có hiệu lực
  + lượng đã phân bổ cho đơn được chấp nhận nhưng chưa xuất
```

Ba nhóm ở vế phải không chồng lấn. “Lượng chưa bị cam kết” mới là phần có thể cấp thêm trong phạm vi bài. Hàng cách ly, hư hỏng hoặc không được bán không nằm trong nguồn dành cho bán này.

Khi 1 đơn vị giữ tạm chuyển thành phân bổ, giữ tạm giảm 1 và phân bổ tăng 1. Không trừ thêm 1 lần vào nguồn vật lý chỉ vì tên trạng thái đổi. Khi xuất kho, nguồn hàng chưa xuất và phân bổ chưa xuất cùng giảm theo chứng từ tương ứng.

Đây là mô hình giải thích số lượng, không phải công thức bắt buộc cho mọi phần mềm tồn kho. Nếu hệ thống dùng một sổ hợp nhất, bản phân tích vẫn phải chỉ ra cách tránh đếm cùng đơn vị ở hai nhóm.

### 4.2. Giữ quyền dùng ưu đãi

Với chiến dịch giới hạn theo số đơn, có thể mô tả:

```text
Hạn mức chiến dịch
  = lượt chưa cấp
  + lượt giữ tạm còn hiệu lực
  + lượt đã sử dụng chưa được khôi phục theo chính sách
```

Cũng phải xét giới hạn trên từng khách, từng mã hoặc từng nhóm hàng nếu chính sách có. Còn lượt toàn chiến dịch không có nghĩa một khách đã dùng hết quyền cá nhân được dùng thêm.

Cần chốt rõ thời điểm chuyển từ giữ tạm sang đã sử dụng:

- Tại chấp nhận đơn.
- Tại thu tiền thành công.
- Tại một mốc khác đã công bố và có cách giữ quyền trong giai đoạn chờ.

Bài tham chiếu chọn **tính dùng tại chấp nhận đơn**, sau đó quyết định khôi phục là nghiệp vụ riêng. Nếu nhà bán chọn tính dùng tại thanh toán, phải mô tả quyền đó được bảo vệ thế nào khi đơn đã chấp nhận nhưng chưa thanh toán. Không thể vừa hứa mức giá giảm vừa cho quyền giữ hết hạn và cấp lại cho khách khác mà không có phương án bảo đảm cam kết.

### 4.3. Cùng một thời hạn chưa đủ bảo đảm cùng một quyết định

Cho cả hai lượt giữ cùng hết hạn sau năm phút có thể giúp vận hành, nhưng không tự làm chúng nhất quán. Một lượt có thể được cấp muộn, bị thu hồi hoặc đang chờ xác nhận. Quyết định chấp nhận phải kiểm tra quyền cụ thể và bảo đảm chúng không bị giải phóng hoặc tái cấp trái với kết quả đã chốt.

Người phân tích cần hỏi về **cửa quyết định**: khi chấp nhận và hết hạn cạnh tranh, kết quả nào được coi có hiệu lực, bằng chứng nào xác định người thắng và ai chịu trách nhiệm xử lý phần còn lại. So sánh hai con số đồng hồ hiển thị trên hai màn hình không đủ thay thế hợp đồng đó.

## 5. So sánh các thứ tự khả dĩ bằng tác động nghiệp vụ

Không có một thứ tự cơ học đúng cho mọi mô hình bán. Có thể chấp nhận bán theo tồn tương lai, cho đặt trước hoặc chỉ chấp nhận sau thu tiền. Những mô hình này cần chính sách riêng. Với mô hình chỉ bán hàng có thể dành ngay và giữ nguyên ưu đãi khách xác nhận, các phương án dưới đây có đánh đổi khác nhau.

| Phương án | Ưu điểm nghiệp vụ | Rủi ro cần giải quyết | Điều kiện để dùng được |
| :--- | :--- | :--- | :--- |
| Ghi hồ sơ chờ → giữ hàng → giữ ưu đãi → chấp nhận | Có dấu vết sớm, dễ giải thích đang chờ bước nào | Giữ hàng thành công nhưng ưu đãi thất bại; hồ sơ chờ bị hiểu nhầm là đã nhận đơn | Trạng thái chờ rõ, có kết thúc và giải phóng đúng quyền |
| Ghi hồ sơ chờ → giữ ưu đãi → giữ hàng → chấp nhận | Bảo vệ mã hiếm trước khi dành hàng | Chiếm lượt ưu đãi cho yêu cầu không còn hàng | Giữ ngắn có kiểm soát, có chống lạm dụng và bù trừ khi thiếu hàng |
| Giữ cả hai quyền rồi mới cấp số đơn chính thức | Số đơn chính thức chỉ dành cho kết quả đủ điều kiện | Các quyền có thể mồ côi nếu không có định danh trước số đơn | Có mã ý định mua và dấu vết bền vững để nối lại |
| Chấp nhận đơn rồi tìm hàng và mã | Giao diện có thể phản hồi nhanh | Hứa hàng hoặc giá không bảo đảm; phát sinh hủy không mong muốn | Chỉ phù hợp nếu “chấp nhận” thực ra là chờ hoặc chính sách bán thiếu đã được công bố |
| Thu tiền trước khi hoàn tất quyền hàng và mã | Có thể phù hợp một mô hình cam kết thanh toán cụ thể | Tiền đã thu nhưng không thể bán, hoàn có thể chưa xong | Phải có chính sách, thời hạn, nghĩa vụ hoàn và cách thông báo minh bạch |

Tiêu chí chọn không chỉ là ít bước hoặc tốc độ phản hồi. Cần cân nhắc quyền nào khan hiếm hơn, khả năng khôi phục, chi phí chiếm giữ, mức độ chịu chờ của khách và nghĩa vụ khi đã thu tiền.

Trong phần tiếp theo, chọn phương án đầu để phân tích. Lựa chọn này là **giả định ca học**, không phải khuyến nghị mọi hệ thống phải gọi giữ hàng trước giữ ưu đãi.

## 6. Luồng tham chiếu và điểm chốt chấp nhận

Sơ đồ dưới đây biểu diễn quyết định nghiệp vụ của phương án tham chiếu. Nhánh chưa rõ phải tra lại đúng tác động; nó không cấp quyền thực hiện lại bằng một mã mua mới. Chỉ nhánh có quyết định chấp nhận được xác minh mới đi tiếp sang tiền và thực hiện.

```mermaid
flowchart TD
    A["Nhận diện ý định và bản mua khách xác nhận"] --> B{"Đã có kết quả cho cùng dữ kiện?"}
    B -- Có --> C["Trả kết quả cũ và tình hình hiện tại đúng phạm vi"]
    B -- Chưa --> D["Kiểm báo giá và điều kiện của bản mua"]
    D --> E{"Cấp đủ quyền hàng thành công?"}
    E -- Có --> F{"Cấp quyền ưu đãi thành công?"}
    E -- Thất bại xác định --> G["Không chấp nhận và kết thúc đúng quyền đã cấp"]
    F -- Thất bại xác định --> G
    E -- Chưa rõ --> H["Tra quyết định theo cùng chủ sở hữu và tác động"]
    F -- Chưa rõ --> H
    H --> I["Giữ kết quả đang xác minh và theo dõi nghĩa vụ còn mở"]
    F -- Có --> J{"Cửa chấp nhận bảo vệ mọi quyền cùng bản mua?"}
    J -- Không còn đủ điều kiện --> G
    J -- Chưa rõ kết quả --> H
    J -- Chấp nhận có hiệu lực --> K["Lưu cam kết và chuyển quyền theo chính sách"]
    K --> L["Tiếp tục thanh toán và thực hiện đúng nghĩa vụ"]
    L --> C
    G --> M["Xác minh giải phóng hoặc giữ ngoại lệ bù có người xử lý"]
```

### 6.1. Các bước và tác động

| Bước | Điều kiện vào | Tác động được phép | Chưa được phép |
| :--- | :--- | :--- | :--- |
| S1. Nhận diện lần xác nhận | Có chủ thể và bản dữ kiện mua xác định | Tạo hoặc tìm lại hồ sơ theo ý định mua | Tạo thêm hồ sơ cho cùng một lần gửi lại hợp lệ |
| S2. Kiểm tra phiên bản và báo giá | Dữ kiện đầy đủ, cùng phạm vi | Xác định tổng, điều kiện ưu đãi và nhu cầu hàng | Dùng giá mới khác mức khách đồng ý mà không có quyết định phù hợp |
| S3. Giữ hàng | Bản mua còn hiệu lực, số lượng hợp lệ | Dành đúng lượng cho đúng chủ sở hữu | Coi kiểm tra “còn hàng” là đã giữ thành công |
| S4. Giữ quyền ưu đãi | Đủ điều kiện, còn hạn mức | Dành đúng quyền cho cùng bản mua | Trừ lượt đã dùng lần thứ nhất rồi lại trừ khi chấp nhận |
| S5. Chốt chấp nhận | Mọi điều kiện bắt buộc được bảo đảm cùng quyết định | Lưu cam kết, chuyển quyền tạm thành quyền của đơn theo chính sách | Chấp nhận với một quyền đã hết hiệu lực hoặc đã thuộc chủ khác |
| S6. Tiếp tục tiền và thực hiện | Đơn đã chấp nhận theo mô hình của ca | Yêu cầu thanh toán, hiển thị hướng dẫn tiếp theo | Tự coi yêu cầu thanh toán là đã thu thành công |
| S7. Trả kết quả | Có kết quả đang xử lý, chấp nhận hoặc từ chối có căn cứ | Trả mã, phạm vi, số tiền và việc tiếp theo | Dùng một nhãn “lỗi” cho cả thất bại và chưa biết kết quả |

Nếu hàng hoặc ưu đãi thất bại xác định trước S5, không chấp nhận đơn. Quyền đã giữ thành công ở bước trước cần được giải phóng hoặc tiếp tục chờ theo một chính sách có giới hạn, không để treo vô thời hạn.

Nếu S5 chưa biết kết quả do mất phản hồi, không tự giả định chưa chấp nhận để giải phóng mọi quyền. Cần tìm quyết định theo chính định danh nghiệp vụ và xử lý theo thẩm quyền đã xác định.

### 6.2. Điều kiện bắt buộc tại điểm chốt

Với mô hình này, có thể phát biểu:

> Chỉ chấp nhận bản mua V cho ý định I nếu các dòng và số tiền V đã được khách xác nhận, lượng hàng cần thiết được bảo vệ cho I, quyền ưu đãi được bảo vệ cho I và mọi điều kiện thanh toán tiên quyết đã được đáp ứng theo chính sách. Quyết định chấp nhận phải ngăn cùng quyền đó bị giải phóng hoặc cấp cho người khác như thể I chưa được chấp nhận.

Câu cuối rất quan trọng. Đọc thấy hai quyền “đang hiệu lực” rồi chờ một khoảng trước khi lưu chấp nhận vẫn có thể gặp hết hạn ở giữa. Bản phân tích cần yêu cầu kết quả nhất quán tại cửa quyết định; không mô tả một lần đọc trạng thái như bằng chứng bảo đảm tất cả bước sau.

### 6.3. Một bản ghi kết quả để đối chiếu

```json
{
  "purchase_intent": "PI-808",
  "purchase_version": "V7",
  "order": "O-808",
  "acceptance_decision": "AD-808-1",
  "commercial_result": "ACCEPTED",
  "inventory_rights": ["IH-808-A", "IH-808-B"],
  "promotion_right": "PH-808-1",
  "pricing_snapshot": "PS-808-V7",
  "amount_due_vnd": 750000,
  "payment_result": "NOT_YET_COLLECTED"
}
```

Đây là minh họa dữ liệu nghiệp vụ, không phải hợp đồng giao diện đã chọn. Điều cần nghiệm thu là có thể tra được quyết định AD-808-1 dùng đúng các quyền và bản giá nào, thay vì chỉ có một số tổng hoặc một dòng nhật ký “thành công”.

## 7. Bảo toàn hàng, quyền lợi và tiền qua từng bước

### 7.1. Bất biến của cùng một ý định mua

- Một ý định với cùng dữ kiện đã chốt chỉ có một quyết định chấp nhận có hiệu lực trong phạm vi được định nghĩa.
- Số lượng hàng được dành cho ý định bằng nhu cầu đã chấp nhận, không nhân theo số lần truyền yêu cầu.
- Một quyền ưu đãi không đồng thời thuộc hai ý định đã được chấp nhận.
- Chuyển giữ tạm sang đã sử dụng là chuyển trạng thái cùng quyền, không phải tạo thêm một lượt sử dụng.
- Bỏ một dòng hoặc mất một mã làm đổi nghĩa vụ tiền cần có quyết định theo chính sách, và cần khách đồng ý lại khi phạm vi cam kết thay đổi.
- Giao dịch tiền không được cộng lại chỉ vì kết quả đặt hàng hoặc kết quả thanh toán được nhận thêm lần nữa.

### 7.2. Bất biến toàn nguồn khan hiếm

Với nguồn chỉ còn một bình:

```text
Tổng giữ tạm hợp lệ cho bình
+ tổng phân bổ chưa xuất cho bình
<= 1
```

Không chỉ kiểm tra từng đơn giữ 1 là đúng. Hai đơn cùng giữ 1 sẽ vi phạm tổng nguồn. Tương tự, nếu chiến dịch chỉ còn một lượt, tổng quyền cấp mới có hiệu lực không được vượt một lượt dù từng khách riêng lẻ vẫn đủ điều kiện.

Các bất biến phải xét đúng nguồn, phạm vi cửa hàng, địa điểm và loại quyền. Cộng tồn của kho không giao được tới địa chỉ khách có thể tạo một lời hứa sai dù tổng số toàn hệ thống vẫn dương.

### 7.3. Giải phóng cũng là một tác động cần chống lặp

Một yêu cầu giải phóng phải nêu đúng quyền, chủ sở hữu, lượng còn có thể giải phóng và phiên bản quyết định. Nhận hai thông báo hủy không được cộng trả hai lần vào tồn chưa cam kết hoặc số lượt mã.

Nếu IH-808-B đã chuyển sang phân bổ cho đơn được chấp nhận, một tác vụ dọn giữ hết hạn cũ không được giải phóng nó như lượt giữ tạm. Nếu quyền cũ đã kết thúc và đơn mới có quyền khác, không được “bù” bằng cách tác động vào bất kỳ lượt giữ đang tồn tại cùng mã hàng.

## 8. Ví dụ hoàn chỉnh: đơn hai dòng với bình cuối và lượt mã cuối

### 8.1. Dữ kiện đầu vào

Khách xác nhận ý định PI-808, bản mua V7, gồm:

| Dòng | Số lượng | Đơn giá | Thành tiền trước giảm |
| :--- | ---: | ---: | ---: |
| L1: áo A | 2 | 300.000 | 600.000 |
| L2: bình B | 1 | 200.000 | 200.000 |
| Tổng hàng | 3 | | 800.000 |

Chính sách giả định của ca:

- Mã `SAVE80` giảm 80.000 đồng cho tập hàng trên, phân bổ theo giá trị trước giảm: L1 nhận 60.000, L2 nhận 20.000.
- Phí giao 30.000 đồng, không được giảm bởi mã; không có khoản thuế phải cộng thêm trong ca.
- Khách chỉ đồng ý mua đủ cả hai dòng với mã đã chọn, không tự bỏ dòng hoặc bỏ mã.
- Kho phù hợp còn nguồn dành cho bán chưa xuất gồm A: 10 chiếc, B: 1 chiếc. Trước yêu cầu này không có giữ tạm hay phân bổ nào cho hai mã trong nguồn đang xét.
- Chiến dịch cho 100 lượt; đã sử dụng 98 lượt, có 1 lượt giữ hợp lệ của một ý định khác. Chỉ còn 1 lượt có thể cấp mới cho PI-808.
- Quyền tạm giữ trong ca có thời hạn năm phút. Khi chấp nhận thành công, giữ hàng chuyển thành phân bổ cho đơn; quyền mã chuyển thành đã sử dụng. Không để một thời hạn dọn giữ tạm cũ tiếp tục giải phóng những quyền đã chuyển.
- Đơn được chấp nhận trước bước thu tiền. Cửa hàng cho khách thời gian thanh toán riêng sau chấp nhận và bảo vệ quyền hàng, mã trong thời gian đó theo chính sách ca.
- Nếu đơn hết hạn chờ thanh toán mà chưa thu tiền, cần một quyết định hủy; giải phóng phân bổ chưa thực hiện và khôi phục lượt mã đúng một lần theo chính sách ca. Chính sách này không tự áp dụng cho trả hàng sau giao.

Tiền phải trả:

```text
L1 sau giảm = 600.000 - 60.000 = 540.000
L2 sau giảm = 200.000 - 20.000 = 180.000
Tiền hàng sau giảm = 720.000
Tổng phải trả = 720.000 + 30.000 = 750.000 đồng
```

Mỗi áo chịu 30.000 đồng giảm và có giá trị thực trả 270.000 đồng. Lưu phân bổ này để xử lý trả một phần sau này; không lấy giá hiện tại để tính lại.

### 8.2. Luồng thành công và sổ quyền

| Mốc | Hồ sơ mua/đơn | Hàng A | Hàng B | Lượt `SAVE80` của PI-808 |
| :--- | :--- | :--- | :--- | :--- |
| T0 | Chưa tiếp nhận | Chưa cam kết 10 | Chưa cam kết 1 | Chưa cấp |
| T1 | Ghi hồ sơ chờ O-808 gắn PI-808/V7 | Không đổi | Không đổi | Không đổi |
| T2 | Giữ IH-808-A: 2 A và IH-808-B: 1 B | Giữ tạm 2, chưa cam kết 8 | Giữ tạm 1, chưa cam kết 0 | Chưa cấp |
| T3 | Cấp PH-808-1 cho V7 | Như T2 | Như T2 | Giữ tạm 1 |
| T4 | AD-808-1 chấp nhận O-808/V7 | Giữ tạm 0, phân bổ 2, chưa cam kết 8 | Giữ tạm 0, phân bổ 1, chưa cam kết 0 | Giữ tạm 0, đã dùng 1 |
| T5 | Thu thành công PAY-808-1: 750.000 | Không đổi vì thu tiền không phải xuất hàng | Không đổi | Không trừ thêm lượt |
| T6 | Trả kết quả hoặc nhận lại yêu cầu PI-808/V7 | Không giữ thêm | Không giữ thêm | Không tính dùng thêm |

Ở T3, toàn chiến dịch có 98 lượt đã dùng, 2 lượt giữ, 0 lượt chưa cấp. Ở T4, toàn chiến dịch có 99 lượt đã dùng, 1 lượt giữ của ý định khác, 0 lượt chưa cấp. Việc chuyển PH-808-1 không làm tổng vượt 100.

Sổ hàng cũng bảo toàn: sau T4, A vẫn có nguồn chưa xuất 10, gồm 8 chưa cam kết và 2 phân bổ; B vẫn có nguồn chưa xuất 1, toàn bộ đã phân bổ. Chưa có bằng chứng hàng ra khỏi kho nên chưa giảm nguồn chưa xuất.

### 8.3. Phản hồi chấp nhận bị mất

Giả sử T4 đã có hiệu lực nhưng phản hồi không về tới thiết bị khách. Thiết bị gửi lại PI-808/V7.

Kết quả đúng:

- Tìm và trả O-808 cùng quyết định AD-808-1 hoặc trạng thái đang hoàn tất việc trả kết quả nếu cần.
- Không tạo O-809 cho cùng ý định.
- Không giữ thêm 2 A và 1 B.
- Không xin một lượt mã mới vì quyền cũ “không còn ở trạng thái giữ tạm”. Quyền đó đã chuyển thành đã dùng cho O-808.
- Không tạo khoản thu thứ hai nếu PAY-808-1 đã được khởi tạo hoặc đã thành công cho cùng nghĩa vụ.

Đặc biệt, trả lời “hết bình B” chỉ vì lượt gửi lại nhìn thấy chưa cam kết bằng 0 là sai. Bình B đang thuộc chính đơn O-808; cần nhận diện chủ sở hữu trước khi thực hiện lại kiểm tra cấp quyền mới.

### 8.4. Bản bàn giao kết quả ca chính

| Thành phần | Kết quả phải truy được |
| :--- | :--- |
| Ý định và phiên bản | PI-808/V7, không đổi theo lần truyền |
| Cam kết | O-808, AD-808-1, đủ L1 × 2 và L2 × 1 |
| Giá | Bản chụp PS-808-V7, tổng 750.000, giảm L1: 60.000 và L2: 20.000 |
| Hàng | IH-808-A và IH-808-B đã chuyển thành phân bổ, không còn quyền giữ tạm trùng |
| Ưu đãi | PH-808-1 là một quyền đã dùng, liên kết O-808 và tập dòng được giảm |
| Tiền | PAY-808-1 thành công 750.000, tách khỏi thời điểm chấp nhận |
| Gửi lại | Trả lại cùng kết quả, số đơn/quyền giữ/lượt mã/khoản thu không tăng |
| Bước tiếp | Chờ thực hiện hàng; không gán “đã giao” từ việc thanh toán đủ |

Các lựa chọn thiết kế cần giải thích với các bên liên quan:

1. Ghi hồ sơ chờ sớm để nối lại được khi phản hồi mất, nhưng không gọi đó là cam kết đã nhận đủ hàng.
2. Giữ cả lượng hàng và quyền mã vì khách không chấp nhận mua thiếu hoặc tăng tiền khi mất mã.
3. Chuyển quyền tại chấp nhận để bảo vệ lời hứa; tác vụ hết hạn giữ tạm cũ không được phá phân bổ của đơn.
4. Lưu giá và phân bổ theo V7 vì hậu mãi cần biết giá trị của từng phần, không chỉ tổng giảm đầu đơn.

### 8.5. Nhánh ngoại lệ của cùng bộ dữ kiện: mất lượt mã cuối

Xét nhánh thay thế tại T3, không cộng vào sổ thành công: IH-808-A và IH-808-B đã giữ đủ hàng, nhưng PH-808-1 nhận kết quả thất bại xác định vì lượt cuối đã được cấp hợp lệ cho ý định khác. Chưa có AD-808-1 có hiệu lực và chưa thu tiền.

| Quyết định bàn giao | Kết quả phải chứng minh |
| :--- | :--- |
| Không chấp nhận PI-808/V7 | Khách chưa đồng ý bỏ mã; không gửi xác nhận đơn 750.000 hoặc tự thu 830.000 |
| Kết thúc đúng IH-808-A và IH-808-B | Trước khi có bên khác được cấp, nguồn A trở về chưa cam kết 10 và B trở về 1 sau giải phóng thành công; không tăng hàng vật lý |
| Ghi rõ nếu giải phóng chưa xong | Có nghĩa vụ bù gắn từng quyền và chủ sở hữu; không báo đã trả quyền chỉ vì đã gửi yêu cầu |
| Nhận lại PI-808/V7 | Trả quyết định cùng lý do cũ; không giữ thêm hàng, không lấy lượt mã của người thắng |

**Cho trước** nhánh mất mã này và chưa có khoản thu, **khi** xử lý thất bại cùng một lần gửi lại, **thì** số đơn được chấp nhận và tiền thu/hoàn đều bằng 0; tổng quyền hàng còn hiệu lực của PI-808 về 0 sau khi bù hoàn tất. Nếu khách muốn mua không mã, đó là đề nghị 830.000 cần xác nhận và kiểm tra nguồn hiện tại; nó không sửa ngầm lịch sử V7.

## 9. Phân tích thất bại từng điểm và xử lý bù

Các nhánh dưới đây là những khả năng thay thế từ đầu vào tương ứng, không cộng chúng vào sổ thành công ở phần trước.

| Điểm dừng | Sự thật đã biết | Kết quả thương mại | Việc phải xử lý |
| :--- | :--- | :--- | :--- |
| Chưa giữ được hàng B | Không có quyền cho đủ tập hàng | Không chấp nhận | Giải phóng phần A đã giữ nếu có; không dùng mã |
| Giữ đủ hàng, mã thất bại xác định | Có hàng nhưng không bảo đảm giá khách đồng ý | Không chấp nhận theo ca | Giải phóng đúng giữ hàng; đề xuất phương án mới nếu chính sách cho phép |
| Gửi yêu cầu giữ mã nhưng mất phản hồi | Chưa biết PH có được cấp hay không | Chưa đủ căn cứ chấp nhận hoặc kết luận thất bại | Tra kết quả theo nhận diện; không xin mã mới bằng một định danh khác |
| Lưu chấp nhận có kết quả chưa rõ | Các quyền có thể đã chuyển cho đơn | Chờ xác minh quyết định | Không giải phóng mù; phân xử theo quyền sở hữu và trạng thái đã chốt |
| Biết chắc chấp nhận không thành công | Chưa có cam kết có hiệu lực | Từ chối hoặc kết thúc yêu cầu | Kết thúc các quyền tạm theo phạm vi; giữ dấu vết để không cấp lại do bản tin cũ |
| Sau chấp nhận nhưng thu tiền thất bại | Có đơn, có phân bổ và quyền đã dùng | Không tự xóa cam kết | Theo chính sách chờ thanh toán, thử lại hoặc quyết định hủy; không trừ thêm lượt mã |
| Bước giải phóng quyền thất bại | Yêu cầu đã kết thúc nhưng một quyền còn treo | Không được tuyên bố mọi tài nguyên đã trả | Ghi nghĩa vụ bù đang mở, cảnh báo tuổi treo và tiếp tục đối chiếu |

### 9.1. Bù trừ không phải xóa lịch sử

Giải phóng IH-808-A sau thất bại trước chấp nhận không làm hồ sơ “chưa từng tồn tại”. Cần giữ bằng chứng quyền đã được cấp rồi kết thúc, để bản tin thành công đến muộn không làm sống lại yêu cầu cũ.

Tương tự, hoàn tiền là một nghiệp vụ mới có thể đang chờ hoặc thất bại. Không được xóa khoản thu để mô tả như chưa thu. Nếu một nhánh đã thu tiền nhưng không tạo được cam kết bán, phải theo dõi nghĩa vụ trả lại và giao dịch hoàn cho đến khi có kết quả.

### 9.2. Không tăng tổng tiền âm thầm để chữa thiếu lượt mã

Nếu PI-808 giữ hàng nhưng PH thất bại vì lượt cuối đã thuộc khách khác, tổng không được tự đổi từ 750.000 thành 830.000 rồi thu tiền. 830.000 là báo giá cho một đề nghị khác. Khách phải có lựa chọn và xác nhận theo chính sách trước khi phát sinh cam kết mới.

Nếu cho phép tiếp tục mua không mã, cần lưu liên hệ với yêu cầu trước và tạo phiên bản xác nhận mới. Không được giữ cả lượt hàng cũ lẫn lượt hàng mới cho cùng nhu cầu mà không kiểm soát phần chuyển tiếp.

### 9.3. Hoạt động bù phải có người chịu trách nhiệm

Đặc tả cần chỉ rõ trạng thái “đang giải phóng”, “đã giải phóng”, “không còn quyền được giải phóng” và “cần đối soát”. Không nên dùng một cột `is_cancelled` để thay thế tất cả.

Một yêu cầu đã bị từ chối thương mại nhưng còn giữ treo cần hiện trong vận hành. Người mua không cần thấy chi tiết kỹ thuật, nhưng không nên bị hướng dẫn tạo vô hạn yêu cầu mới nếu điều đó tiếp tục chiếm thêm quyền.

## 10. Cạnh tranh, hết hạn và gửi lại

### 10.1. Hai khách tranh bình cuối

Hai ý định PI-X và PI-Y cùng yêu cầu bình B còn 1. Cả hai đều có thể đã nhìn thấy “còn hàng” trước đó. Tại quyết định cấp quyền, chỉ một ý định được bảo vệ lượng 1 trong mô hình bán này.

Nhánh đúng có thể là X thắng hàng, Y không được cấp hàng. Nếu Y đã giữ một lượt mã trước đó do dùng thứ tự khác, quyền mã của Y phải được xử lý kết thúc. Nếu X lại không giữ được mã và giải phóng hàng, Y chỉ có thể được cấp quyền qua một quyết định mới còn hợp lệ; không suy rằng Y tự động thắng từ lần thất bại cũ.

Không được dùng tiền đến trước làm căn cứ tước bình đã được cam kết hợp lệ cho người khác, trừ khi có một chính sách và quy trình riêng đã công bố. Với mô hình đang học, thu tiền muộn ở bên thua hàng tạo ngoại lệ tiền, không tạo thêm một bình.

### 10.2. Chấp nhận cạnh tranh với hết hạn

Có hai kết quả hợp lệ cho cùng một bộ quyền:

| Kết quả được chốt | Hệ quả bắt buộc |
| :--- | :--- |
| Chấp nhận thắng | Quyền chuyển sang cam kết; tác vụ hết hạn giữ tạm không giải phóng lại |
| Hết hạn kết thúc quyền thắng | Không dùng quyền đó để chấp nhận; muốn mua tiếp cần quy trình xác nhận/cấp quyền còn hợp lệ |

Kết quả bị cấm là vừa chấp nhận dựa trên quyền cũ vừa giải phóng và cấp quyền ấy cho người khác. Nếu bằng chứng tại các bên mâu thuẫn, cần trạng thái đối soát có chủ sở hữu; không lấy bản tin đến cuối cùng ghi đè mọi quyết định.

Thời hạn trên giao diện nên diễn đạt đúng: đồng hồ chờ không phải lời bảo đảm một quyền đã được gia hạn nếu thao tác gia hạn còn chưa rõ kết quả. Gia hạn cũng cần kiểm soát chủ sở hữu và phiên bản; yêu cầu cũ đến muộn không tự mở rộng quyền của một phiên mua đã kết thúc.

### 10.3. Gửi lại ở từng lớp

Có ít nhất bốn trường hợp cần tách:

1. **Cùng ý định, cùng dữ kiện:** trả lại hoặc tiếp tục kết quả cũ, không cấp thêm tác động.
2. **Cùng định danh nhưng dữ kiện khác:** trả xung đột hoặc đưa qua quy trình sửa được định nghĩa; không trộn quyền cũ với giá mới.
3. **Một lần mua mới được khách xác nhận:** có danh tính nghiệp vụ mới và phải kiểm tra nguồn lực hiện tại, dù nội dung giống lần trước.
4. **Thông báo đối tác gửi lặp:** không cộng lại cùng khoản thu, quyền giữ hay quyết định chỉ vì mã lần giao thông báo khác nhau.

Một khóa chống trùng ở lớp tạo đơn không tự bảo vệ đủ các bước giữ hàng, dùng mã và khởi tạo tiền. Tiêu chí nghiệm thu phải đếm riêng tác động ở từng sổ và kiểm tra quan hệ chủ sở hữu.

## 11. Nối thứ tự tạo đơn với thanh toán, hủy và trả một phần

### 11.1. Thanh toán là điều kiện nào trong mô hình đang xét?

Có thể đặt thu tiền trước hoặc sau một ranh giới tùy mô hình bán, nhưng phải công bố rõ. Trong ca PI-808, chấp nhận trước thu tiền; vì vậy:

- Trước thu, tổng phải trả 750.000 vẫn là nghĩa vụ của đơn, không phải tiền đã thu.
- Yêu cầu thu đang xử lý không cho phép ghi “đã thanh toán”.
- Thu thất bại không tự chứng minh giữ hàng đã được giải phóng.
- Chờ thanh toán hết hạn cần quyết định hủy theo chính sách và xử lý đúng phân bổ, mã.
- Kết quả thu thành công đến sau quyết định hủy cần xác minh giao dịch và nghĩa vụ trả tiền; không khôi phục đơn nếu hàng đã được cấp hợp lệ cho người khác.

Một mô hình yêu cầu thu tiền thành công trước chấp nhận cần định nghĩa thời hạn giữ và nhánh thu thành công nhưng chấp nhận không thể hoàn tất. Không nên đổi tên “đơn được chấp nhận” theo từng màn hình để che nhánh khó này.

### 11.2. Hủy trước thực hiện và khôi phục mã

Với ca chính, giả sử hủy toàn đơn vì hết hạn chưa thu tiền, mọi hàng chưa xuất. Nếu chính sách ca cho khôi phục mã, sổ cần chuyển đúng một lần:

- Phân bổ A giảm 2, B giảm 1; lượng chưa cam kết tăng tương ứng.
- Quyền PH-808-1 từ đã dùng sang đã được khôi phục theo quyết định hủy.
- Tổng tiền đã thu vẫn 0; không tạo hoàn 750.000 khi chưa có khoản thu.
- Thông báo hủy hoặc tác vụ dọn lặp không tạo thêm hàng hoặc lượt mã.

Nếu thực tế đã thu 750.000 mà kết quả tới muộn, chỉ tiêu tiền thay đổi: có khoản thu thật và nghĩa vụ hoàn cần xử lý. Không sửa lịch sử thành “chưa từng thu” để khớp với lý do hủy.

### 11.3. Trả một áo sau giao không quay lại giữ mã lúc đặt

Trong nhánh thành công đã thu đủ và đã giao, khách trả một áo L1. Giả định chính sách ca: đủ điều kiện hoàn giá trị thực trả của áo, không hoàn phí giao, không xét lại ưu đãi của phần giữ và không khôi phục lượt `SAVE80` khi trả một phần.

```text
Giá trị hoàn một áo = 300.000 - 30.000 = 270.000
Thu ròng sau hoàn thành công = 750.000 - 270.000 = 480.000
Giá trị hàng khách giữ = 270.000 + 180.000 = 450.000
Hàng giữ + phí không hoàn = 450.000 + 30.000 = 480.000
```

Nhận lại cùng yêu cầu trả không tạo khoản hoàn mới. Việc kho nhận áo và việc áo đủ chất lượng nhập bán lại cũng tách khỏi quyết định hoàn tiền. Không được “đảo ngược toàn bộ bước đặt hàng” để trả một áo vì như vậy có thể giải phóng cả bình đã giao và khôi phục sai lượt mã.

## 12. Tiêu chí nghiệm thu và bằng chứng đối chiếu

Các tiêu chí dưới đây cần chạy với dữ liệu cụ thể, có thể đối chiếu trước/sau. Điều kiện “đúng chính sách” chỉ có giá trị khi chính sách đã được chỉ tên và phiên bản.

| Mã | Cho trước / Khi | Kết quả phải kiểm chứng |
| :--- | :--- | :--- |
| AC-01 | PI-808/V7 được tiếp nhận, chưa cấp quyền | Có hồ sơ theo dõi nhưng chưa thông báo nhận đủ hàng hoặc đã thanh toán |
| AC-02 | Chỉ còn 1 B, hai ý định cùng xin 1 | Tổng giữ và phân bổ có hiệu lực không vượt 1; bên thua có kết quả rõ |
| AC-03 | Chỉ còn 1 lượt mã có thể cấp mới | Không cấp lượt có hiệu lực cho hai ý định; kiểm cả hạn mức khách nếu có |
| AC-04 | Giữ A thành công nhưng B thất bại | Không chấp nhận tập mua đủ; quyền A được kết thúc đúng phạm vi |
| AC-05 | Giữ đủ hàng nhưng mã thất bại | Không thu 830.000 thay 750.000 khi khách chưa đồng ý; không để giữ treo vô hạn |
| AC-06 | Yêu cầu giữ mã có kết quả chưa rõ | Không kết luận chưa giữ và cấp một quyền mới; có khả năng tra quyết định cũ |
| AC-07 | Mọi quyền đủ tại cửa chấp nhận | Cam kết trỏ đúng V7, đúng quyền; quyền được bảo vệ sau điểm chốt |
| AC-08 | Chuyển giữ hàng sang phân bổ | Tổng nguồn chưa xuất bảo toàn, không trừ hàng vật lý thêm lần nữa |
| AC-09 | Quyền mã chuyển sang đã dùng | Số lượt giữ giảm và đã dùng tăng tương ứng, không tính hai lượt |
| AC-10 | Mất phản hồi sau AD-808-1 rồi gửi PI-808/V7 | Vẫn một O-808, một bộ quyền, một lượt mã; không báo hết hàng do chính đơn đã giữ |
| AC-11 | Cùng PI-808 nhưng thay số lượng hoặc mã | Có kết quả xung đột hoặc quy trình sửa; không chấp nhận âm thầm bản mới |
| AC-12 | Hết hạn và chấp nhận cạnh tranh | Chỉ một quyết định có hiệu lực cho cùng quyền; không vừa phân bổ vừa cấp lại |
| AC-13 | Tác vụ hết hạn cũ đến sau chấp nhận | Không giải phóng phân bổ đã thuộc đơn được chấp nhận |
| AC-14 | Hủy trước thu và trước thực hiện theo chính sách ca | Giải phóng đúng hàng, khôi phục mã một lần, tiền đã thu và tiền hoàn đều 0 |
| AC-15 | Thu thành công tới muộn sau hủy khi hàng đã cấp cho bên khác | Không tự hồi sinh đơn; ghi nhận khoản thu và nghĩa vụ trả tiền có liên kết |
| AC-16 | Trả một áo trong nhánh đã giao, yêu cầu gửi lại | Hoàn đúng 270.000 một lần, thu ròng 480.000; không giải phóng bình hay trả lượt mã sai chính sách |

Bằng chứng tối thiểu cho một lần nghiệm thu cần nối được: ý định → bản mua → quyết định → quyền hàng/quyền mã → cam kết → giao dịch tiền khi có. Với lỗi cần bù, phải nhìn thấy cả việc thương mại đã kết thúc lẫn nghĩa vụ tài nguyên hoặc tiền còn mở.

Đừng chỉ chụp màn hình một đơn để chứng minh chống trùng. Cần đối chiếu số lượng giữ ở nguồn, phân bổ của đơn, lượt mã toàn chiến dịch và các giao dịch tiền liên quan.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa trong đặc tả |
| :--- | :--- | :--- |
| Cấp số đơn là gửi ngay “đặt hàng thành công” | Khách hiểu đã có hàng và mức giá được bảo đảm dù quyền chưa đủ | Tách hồ sơ chờ và quyết định chấp nhận, viết rõ thông điệp từng mốc |
| Kiểm tra tồn rồi để lâu mới giữ | Hai khách cùng vượt qua kiểm tra một sản phẩm cuối | Đòi hỏi kết quả cấp quyền có chủ sở hữu, có bất biến tổng nguồn |
| Chỉ kiểm điều kiện mã, không giữ hạn mức | Cùng một lượt cuối được hứa cho nhiều người | Tách đủ điều kiện và cấp quyền dùng hạn mức |
| Trừ lượt lúc giữ rồi lại trừ lúc chấp nhận | Chiến dịch hết lượt sớm, khách mất quyền không có đơn tương ứng | Mô tả chuyển trạng thái cùng quyền và đối chiếu số lượt |
| Mất phản hồi là đánh dấu thất bại rồi tạo mới | Có thể xuất hiện đơn, giữ hàng hoặc khoản thu đôi | Có trạng thái chưa rõ, nhận diện và truy vấn quyết định cũ |
| Bù theo mã hàng mà không theo quyền/chủ sở hữu | Giải phóng hàng của một đơn khác hoặc phiên mua mới | Gắn thao tác bù với quyền cụ thể, lượng còn lại và quyết định gốc |
| Dọn hết hạn không kiểm quyền đã chuyển | Đơn đã nhận nhưng hàng hoặc mã bị cấp lại | Quy định cửa chuyển quyền và xử lý tác vụ hết hạn cũ |
| Tự bỏ mã hoặc giảm số lượng để cứu đơn | Thu tiền hay cam kết một tập hàng khách chưa xác nhận | Tạo đề nghị và phiên bản xác nhận phù hợp trước cam kết mới |
| Chống trùng ở đơn nhưng bỏ qua tác động con | Một đơn tồn tại với hai lượt giữ hoặc hai lần dùng mã | Nghiệm thu riêng sổ hàng, ưu đãi và tiền theo cùng chủ sở hữu |
| Hoàn một phần bằng cách đảo toàn đơn | Trả sai tồn, sai mã, sai tiền; mất lịch sử phần đã giao | Dùng dòng, số lượng và phân bổ gốc cho từng tác động hậu mãi |
| Coi hoàn đã yêu cầu là đã trả tiền | Khách được báo đã nhận tiền dù giao dịch còn chờ | Tách nghĩa vụ, lần thử và kết quả hoàn thực tế |
| Chọn một thứ tự rồi coi mọi nhánh đã an toàn | Mâu thuẫn vẫn xảy ra ở khoảng chuyển tiếp hoặc hết hạn | Phân tích từng cửa quyết định, kết quả chưa rõ và nghĩa vụ bù |

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, đi từ nhận diện lời hứa sai đến thiết kế luồng có thất bại và xác nhận lại. Không cộng quyền hoặc tiền giữa các bài.

### Bài 1. Tìm lời hứa vượt quá bằng chứng

Một cửa hàng chỉ bán hàng có thể dành ngay. Khách đồng ý mua 1 tai nghe giá 500.000, dùng mã giảm 50.000 và phí giao 20.000. Hệ thống hiện thực hiện:

1. Cấp đơn O-A và gửi “Cửa hàng đã nhận đơn 470.000”.
2. Kiểm tra tồn và thấy còn 1.
3. Giữ một lượt mã.
4. Xin giữ hàng, nhận thất bại xác định vì khách khác đã giữ chiếc cuối.

Cửa hàng không cho bán chờ và khách chưa đồng ý mua sản phẩm thay thế.

**Đầu ra yêu cầu:** Chỉ rõ mốc thông điệp sai; đề xuất thứ tự và trạng thái tối thiểu; liệt kê quyền phải kết thúc; giải thích có được hoàn 470.000 ngay không khi đề chưa nói đã thu tiền.

<details>
<summary>Tự đối chiếu bài 1</summary>

Thông điệp ở bước 1 vượt quá bằng chứng vì chưa có quyền hàng. Có thể giữ O-A như hồ sơ chờ, nhưng phải nói đang kiểm tra. Với thứ tự tham chiếu, nhận diện lần mua → kiểm báo giá → cấp giữ hàng → cấp giữ mã → chốt chấp nhận. Một phương án giữ mã trước hàng cũng có thể dùng nếu bù đúng.

Ở dữ kiện hiện tại, hàng không được cấp, nên không chấp nhận tập mua. Quyền mã đã giữ cần kết thúc theo quyết định thất bại, chống giải phóng lặp. Không được tự thay hàng hoặc ghi nhận đã chấp nhận rồi xóa dấu vết.

Tổng đề nghị 500.000 − 50.000 + 20.000 = 470.000 là nghĩa vụ dự kiến, không chứng minh tiền đã thu. Chưa có bằng chứng khoản thu thì không tạo hoàn 470.000. Nếu phát hiện đã thu thật, phải ghi khoản thu cùng nghĩa vụ hoàn như một nhánh bổ sung có căn cứ.

</details>

### Bài 2. Phân xử hết hạn và chấp nhận

Ý định PI-B có quyền IH-B giữ 1 máy, PH-B giữ 1 lượt mã. Cả hai có thời hạn đến mốc H. Tác vụ E muốn kết thúc quyền tại H. Tác vụ A muốn chấp nhận đơn theo hai quyền đó. Chưa có tiền đã thu. Các bên đưa ra hai báo cáo: kho nói đã chuyển IH-B thành phân bổ; dịch vụ ưu đãi nói PH-B đã được giải phóng và cấp cho PI-C.

**Đầu ra yêu cầu:** Mô tả hai kết quả hợp lệ có thể chọn ở cửa quyết định; chỉ ra tại sao báo cáo hiện tại không đủ để công bố thành công; đề xuất thông tin phải đối chiếu và điều cấm khi sửa ngoại lệ. Không yêu cầu chọn công nghệ khóa hay giao dịch.

<details>
<summary>Tự đối chiếu bài 2</summary>

Nếu chấp nhận thắng, cả hai quyền cần được bảo vệ cho đúng cam kết và tác vụ E không được tái cấp chúng. Nếu hết hạn thắng, không dùng bộ quyền đó chấp nhận; phần đã chuyển sai cần được đối chiếu và xử lý đúng chủ sở hữu. Cả hai kết quả phải được chọn bằng một hợp đồng quyết định có căn cứ, không theo thứ tự phản hồi tới giao diện.

Hiện tại chỉ có bằng chứng phân bổ hàng và một quyền mã đã thuộc PI-C, chưa chứng minh có một quyết định chấp nhận nhất quán. Cần tra mã quyết định, phiên bản quyền, thời điểm hiệu lực theo thẩm quyền, bản mua được chấp nhận, trạng thái các tác động và lịch sử cấp/giải phóng.

Không được lấy lại quyền mã đã cấp hợp lệ cho PI-C chỉ để làm sổ PI-B trông đẹp. Không tự tăng tiền của PI-B, không tạo hàng hoặc dùng mã vượt hạn mức, không xóa báo cáo mâu thuẫn. Nếu chưa thể khôi phục nhất quán, giữ ngoại lệ có người xử lý và trả kết quả trung thực theo chính sách. Chưa có khoản thu nên không giả tạo một giao dịch hoàn.

</details>

### Bài 3. Một đơn nhưng ba sổ chưa đúng

Khách xác nhận PI-C/V3 mua 2 cốc, mỗi cốc 150.000; giảm 30.000 cho dòng, phí 20.000. Sau mất phản hồi, hệ thống trả cùng O-C nên nhóm dự án kết luận đã chống trùng thành công. Đối chiếu lại thấy:

- Có hai quyền hàng IH-C1 và IH-C2, mỗi quyền giữ 2 cốc cho cùng PI-C/V3.
- Mã giảm giá đã ghi hai lượt dùng.
- Một khoản thu PAY-C thành công 290.000, được thông báo thành công hai lần.
- Chưa có xuất kho.

**Đầu ra yêu cầu:** Tính nghĩa vụ đúng; nêu sai lệch từng sổ; xác định cần truy vết gì trước khi bù; viết ba tiêu chí nghiệm thu giúp lần sau không chỉ đếm số đơn.

<details>
<summary>Tự đối chiếu bài 3</summary>

Nghĩa vụ đúng là 2 × 150.000 − 30.000 + 20.000 = 290.000. Một O-C chưa đủ chứng minh đúng: hàng đang giữ 4 thay vì nhu cầu 2, mã dùng 2 thay vì 1. Một PAY-C thành công được báo hai lần vẫn chỉ là 290.000 đã thu nếu xác minh cùng giao dịch và cùng phạm vi tài khoản; không phải 580.000.

Trước bù, cần tìm quyền nào gắn quyết định có hiệu lực, quyền nào thừa, đã chuyển phân bổ hay chưa, lịch sử dùng mã và chủ sở hữu. Chỉ kết thúc quyền thừa đúng định danh và đảo lượt mã thừa theo quyết định có bằng chứng; không giải phóng cả hai quyền rồi giả định có thể xin lại ngay. Không hoàn tiền chỉ vì có hai thông báo của một khoản thu.

Ba tiêu chí mẫu: gửi lại PI-C/V3 giữ tổng đúng 2 cốc và không tăng số quyền có hiệu lực; cùng quyết định chỉ tính một lượt mã; nhận hai thông báo PAY-C không tăng tổng thu và không khởi tạo khoản thu thay thế. Cả ba tiêu chí phải được kiểm ở sổ tương ứng, không chỉ ở trang O-C.

</details>

### Bài 4. Bàn giao luồng đủ hàng nhưng mất mã rồi khách xác nhận lại

Khách xác nhận PI-D/V1 mua 1 túi 400.000 và 1 bình 200.000, mã giảm 60.000 phân bổ túi 40.000, bình 20.000, phí 25.000. Khách chỉ chấp nhận mua đủ với mã. Đã giữ được hàng; khi xin quyền mã, kết quả thất bại xác định vì hết hạn mức. Chưa có chấp nhận đơn, chưa thu tiền. Chính sách cho phép đề xuất mua không mã nhưng phải giải phóng bộ giữ cũ trước khi kết thúc PI-D/V1; khách xác nhận mua mới bằng PI-E/V1 sau đó. Không bảo đảm hàng còn ở lần xác nhận mới.

**Đầu ra yêu cầu:** Lập bảng bước–quyền–kết quả cho hai ý định; tính hai tổng đề nghị; nêu cách xử lý nếu bình cuối được người khác giữ trước PI-E; viết bốn tiêu chí nghiệm thu về thông điệp, giải phóng, phiên bản và hàng cuối.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tổng PI-D/V1 là 400.000 + 200.000 − 60.000 + 25.000 = 565.000. Vì mất quyền mã và khách không chấp nhận bỏ mã, không chốt đơn theo V1. Kết thúc quyền giữ túi và bình đúng chủ sở hữu, lưu PI-D/V1 thất bại và không có tiền thu. Nếu giải phóng chưa xong thì còn nghĩa vụ bù, chưa được báo đã trả hết quyền.

Đề nghị không mã là 400.000 + 200.000 + 25.000 = 625.000. PI-E/V1 là lần mua mới khách xác nhận, phải kiểm tra lại giá, hàng và điều kiện hiện tại. Theo chính sách đề, không chuyển ngầm bộ giữ của PI-D sang PI-E. Nếu người khác đã giữ bình cuối, PI-E không được chấp nhận đủ tập hàng; xử lý phần túi đã giữ nếu có và thông báo đúng kết quả. Không tước quyền hợp lệ của người khác vì khách từng có một ý định thất bại trước đó.

| Ý định | Bước chính | Kết quả quyền | Kết quả thương mại/tiền |
| :--- | :--- | :--- | :--- |
| PI-D/V1 | Giữ hàng rồi xin mã | Hàng đã giữ cần giải phóng; không có quyền mã thành công | Không chấp nhận 565.000; không thu, không hoàn |
| PI-D/V1 | Xác minh kết thúc | Mọi quyền cũ đã kết thúc hoặc hiện nghĩa vụ bù rõ ràng | Lịch sử vẫn giữ lý do mất mã |
| PI-E/V1 | Xác nhận đề nghị mới 625.000 | Xin quyền hàng theo nguồn hiện tại, không xin mã của đề cũ | Chỉ chấp nhận nếu đủ điều kiện mới |
| PI-E/V1 | Gặp thiếu bình | Không cấp bình; giải phóng phần còn lại theo chính sách | Không tạo cam kết đủ hai dòng và không thu 625.000 |

Bốn tiêu chí mẫu: mất mã không gửi nhận đơn 565.000 hoặc tự thu 625.000; giải phóng lặp PI-D không trả hàng hai lần; gửi lại PI-D không biến thành PI-E hoặc dùng giá mới; khi PI-E thua bình cuối thì tổng cấp quyền không vượt nguồn và không xâm phạm người thắng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có số đơn và báo giá hợp lệ vẫn chưa đủ để nói cửa hàng đã chấp nhận tập hàng?
2. Khác biệt giữa đủ điều kiện dùng mã và có quyền dùng hạn mức ảnh hưởng thế nào khi chỉ còn một lượt mã?
3. Vì sao đặt cùng thời hạn cho giữ hàng và giữ ưu đãi vẫn cần một cửa quyết định chấp nhận?
4. Chuyển hai áo từ giữ tạm sang phân bổ có làm giảm thêm hai áo vật lý không? Vì sao?
5. Khi kết quả cấp quyền chưa rõ, đổi sang mã ý định mới để thử lại có thể gây sai lệch gì?
6. Vì sao trả một áo sau giao không thể được xử lý bằng cách đảo ngược toàn bộ luồng giữ quyền ban đầu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Số đơn có thể chỉ nhận diện hồ sơ chờ, còn báo giá mô tả điều kiện đề nghị. Cần quyết định có hiệu lực gắn đúng bản mua và các quyền hàng, ưu đãi, điều kiện tiền tiên quyết; nếu chưa đủ, thông điệp chỉ được mô tả đang kiểm tra.
2. Đủ điều kiện trả lời khách và tập hàng có được áp dụng quy tắc không; quyền hạn mức trả lời lượt khan hiếm đã dành cho ai. Hai khách có thể cùng đủ điều kiện nhưng không được cùng nhận một lượt cuối. Phải kiểm cả hạn mức chiến dịch và giới hạn cá nhân nếu có.
3. Cùng thời hạn không chứng minh hai quyền còn thuộc cùng chủ tại lúc chốt. Chấp nhận có thể cạnh tranh với kết thúc hoặc tái cấp; cần một kết quả có thẩm quyền bảo vệ đủ quyền cho cam kết, cùng cách đối soát nếu bằng chứng mâu thuẫn.
4. Không. Trong mô hình bài, giữ tạm giảm hai và phân bổ chưa xuất tăng hai, nên nguồn chưa xuất không đổi. Giảm vật lý thêm ở bước chuyển sẽ đếm cùng lượng hai lần; chỉ chứng từ xuất hợp lệ mới tác động phần tương ứng của nguồn chưa xuất.
5. Quyền cũ có thể đã được cấp dù phản hồi mất. Mã mới có thể tạo thêm giữ hàng, giữ mã hoặc tác động tiền cho cùng nhu cầu. Phải tra theo chủ sở hữu và định danh tác động cũ, giữ trạng thái chưa rõ cùng trách nhiệm xử lý thay vì coi như chưa làm.
6. Áo trả chỉ sử dụng quyền hậu mãi của một phần dòng theo giá và phân bổ đã chốt; bình cùng áo còn lại vẫn thuộc lịch sử đã giao. Đảo toàn luồng có thể giải phóng cả đơn, trả sai lượt mã và xóa căn cứ tiền. Kho nhận trả, kiểm tra bán lại và giao dịch hoàn cũng có bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt hồ sơ tiếp nhận với cam kết bán; mỗi thông điệp chỉ khẳng định điều đã có bằng chứng.
- [ ] Mọi bước cùng trỏ đúng chủ thể, phạm vi cửa hàng, ý định và bản mua đã được xác nhận.
- [ ] Ma trận thứ tự chỉ rõ quyền nào đã cấp và nghĩa vụ nào còn mở khi từng bước thất bại.
- [ ] Thử hai khách tranh một bình và một lượt mã; tổng quyền có hiệu lực không vượt từng nguồn khan hiếm.
- [ ] Kiểm riêng điều kiện dùng mã, hạn mức chiến dịch và hạn mức khách; không dùng một kết quả thay cả ba.
- [ ] Cửa chấp nhận bảo vệ cả hàng và ưu đãi; hết hạn không đồng thời tái cấp cùng quyền cho bên khác.
- [ ] Chuyển giữ tạm sang phân bổ hoặc đã dùng bảo toàn số lượng và lượt; không trừ thêm theo tên trạng thái.
- [ ] Cùng PI-808/V7 gửi lại vẫn một O-808 và một bộ quyền; khoản thu không tăng theo số lần nhận phản hồi.
- [ ] Kết quả cấp quyền hoặc chấp nhận chưa rõ được truy lại đúng tác động; không giải phóng mù hay tạo mã mới để thử.
- [ ] Giải phóng có chủ sở hữu, định danh và kết quả; yêu cầu bù lặp không cộng lại hàng hoặc lượt mã.
- [ ] Mất mã không tự tăng 750.000 thành 830.000; đề nghị mới phải được xác nhận và kiểm tra nguồn hiện tại.
- [ ] Nhánh trả một áo hoàn 270.000 một lần, thu ròng 480.000; không đảo quyền của bình hay khôi phục mã sai chính sách.

## Ghi nhớ khi bàn giao thứ tự xử lý

Khi chốt một yêu cầu mới, hãy đi từ dữ kiện khách xác nhận tới quyền hàng, quyền ưu đãi và quyết định chấp nhận, rồi lần theo từng nhánh chưa rõ hoặc thất bại. Một thứ tự tốt phải giải thích được cả việc đã hứa gì và việc còn phải hoàn tất, đồng thời giữ đúng từng đơn vị hàng, từng lượt quyền lợi và từng khoản tiền qua các lần gửi lại.

## Tài liệu tham khảo

1. [commercetools — Inventory overview](https://docs.commercetools.com/api/inventory-overview): Tra khái niệm tồn và các chế độ kiểm tra/giữ nguồn để đặt câu hỏi về mốc bảo vệ hàng; không coi một chế độ nền tảng là thứ tự bắt buộc của ca học.
2. [commercetools — Discount Codes](https://docs.commercetools.com/api/projects/discountCodes): Tra điều kiện áp dụng và giới hạn số lần dùng toàn chiến dịch hoặc theo khách. Mô hình giữ lượt, thời điểm chuyển dùng và khôi phục trong bài vẫn là hợp đồng nghiệp vụ phải đặc tả, không mặc định nền tảng cung cấp cùng cơ chế.
3. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện thao tác gửi lại và xung đột dữ kiện để đối chiếu riêng tác động tiền. Cơ chế chống lặp của một nhà cung cấp không thay thế việc bảo vệ sổ hàng, quyền ưu đãi và quyết định chấp nhận đơn.
