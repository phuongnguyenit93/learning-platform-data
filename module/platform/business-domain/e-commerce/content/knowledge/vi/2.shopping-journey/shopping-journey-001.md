# Theo dõi hành trình từ khám phá sản phẩm đến xác nhận nhận hàng

> Trọng tâm của hành trình mua hàng là theo dõi điều khách đã thấy, điều khách đã chấp nhận và điều cửa hàng thực sự thực hiện cho từng dòng hàng. Nguyên tắc cốt lõi là không lấy việc đi qua một màn hình làm bằng chứng rằng đơn đã được chấp nhận, tiền đã thu hoặc khách đã nhận đủ hàng.

## Mục tiêu học tập

- Phân biệt bước khách trải nghiệm với sự kiện làm thay đổi cam kết hàng, tiền và quyền lợi.
- Nối được một lựa chọn sản phẩm qua giỏ, dòng đơn, lần thanh toán và phần hàng được giao mà không tạo giao dịch trùng khi khách quay lại.
- Xác định điều kiện chuyển tiếp và bằng chứng cần có từ khám phá sản phẩm đến xác nhận nhận hàng.
- Thiết kế kết quả quan sát được cho giỏ thay đổi giá, tranh mua sản phẩm cuối, gửi lại yêu cầu, giao chia kiện và nhận thiếu hàng.

## 1. Theo dõi hành trình không phải đếm màn hình

Khách có thể xem sản phẩm trong ứng dụng, hỏi đường giao qua một kênh hỗ trợ, thêm hàng trên trình duyệt rồi thanh toán ở điện thoại. Khách cũng có thể quay lại nhiều lần, bỏ giỏ, đổi địa chỉ hoặc đổi biến thể trước khi mua. Vì vậy, hành trình không phải một đường thẳng bắt buộc mọi người đi qua đúng một lần.

Trong phạm vi bài này, điểm bắt đầu là **khách tiếp cận một thông tin hoặc chào bán có thể dẫn đến lựa chọn sản phẩm**. Chặng đích là **xác nhận kết quả nhận hàng có căn cứ cho phần đơn liên quan**. Nếu còn phần thiếu hoặc đang tranh chấp, phải giữ phần đó mở để xác minh; chỉ phần có kết quả rõ mới được kết thúc theo quy tắc đã thiết kế. Xác nhận nhận hàng không tự xóa quyền đổi trả hay đóng mọi nghĩa vụ hậu mãi.

Cần tách hai lớp theo dõi:

| Lớp | Câu hỏi cần trả lời | Ví dụ | Điều không được suy ra |
| --- | --- | --- | --- |
| Hành vi trong hành trình | Khách đã làm gì, đang vướng ở đâu? | Xem một trang, chọn màu, mở giỏ, quay lại thanh toán | Xem hoặc thêm giỏ không chứng minh đã mua |
| Sự kiện nghiệp vụ | Cam kết hoặc nghĩa vụ nào đã thay đổi? | Chấp nhận đặt hàng, giữ 1 chiếc, thu tiền thành công, xác nhận nhận 1 chiếc | Có sự kiện không có nghĩa mọi phần còn lại của đơn cùng hoàn tất |

Một lần tải lại trang xác nhận có thể tạo thêm lượt xem nhưng không được tạo thêm đơn. Ngược lại, thanh toán có thể đã thành công dù khách chưa nhìn thấy trang xác nhận do mất mạng. Báo cáo hành trình và trạng thái đơn phải giữ được sự khác biệt này.

**Sản phẩm phân tích cần bàn giao** không chỉ là sơ đồ các trang. Tối thiểu phải có bản đồ chặng, điều kiện chuyển tiếp, thông tin đã chốt theo dòng và cách xử lý khi kết quả chưa rõ hoặc chỉ một phần đơn tiến triển.

## 2. Những đối tượng phải nối được suốt hành trình

### 2.1. Từ sản phẩm đến chào bán và dòng giao dịch

Một sản phẩm có thể có nhiều màu, cỡ, nhà bán hoặc điều kiện giao khác nhau. Khách xem “Áo X” chưa đủ xác định thứ sẽ được giữ và giao. Khi thêm giỏ phải biết khách chọn biến thể nào, của bên nào, với đơn vị bán nào.

| Đối tượng | Nội dung cần theo dõi | Vì sao cần giữ liên kết |
| --- | --- | --- |
| Sản phẩm và biến thể | Mẫu, màu/cỡ, quy cách, thuộc tính quyết định món hàng | Tránh giao sai dù tên sản phẩm giống nhau |
| Chào bán | Bên bán, giá đang chào, điều kiện áp dụng và khả năng cung cấp | Cùng sản phẩm không có nghĩa cùng cam kết bán |
| Dòng giỏ | Chào bán đã chọn, số lượng mong muốn, lựa chọn đi kèm | Là ý định còn có thể sửa, chưa mặc nhiên là cam kết |
| Bản tính tiền | Phần hàng đủ điều kiện, ưu đãi, phí và tổng tiền trong một phiên bản | Biết khách đã thấy con số nào trước khi xác nhận |
| Dòng đơn đã chấp nhận | Danh tính món hàng và điều kiện giao dịch đã chốt | Không lấy cấu hình danh mục mới thay lịch sử đơn |
| Phần thực hiện đơn | Dòng, lượng, nguồn cung và kiện/lần giao liên quan | Đơn có thể chia kiện, giao một phần hoặc gặp ngoại lệ |
| Kết quả nhận hàng | Ai hoặc nguồn nào xác nhận, nhận phần nào, còn thiếu gì | Không ép một kết quả chung che mất phần chưa được xác minh |

Nếu chuyển từ khách vãng lai sang tài khoản, cần giữ lựa chọn còn hợp lệ và cho khách biết thay đổi do hợp nhất giỏ. Không âm thầm cộng hai dòng chỉ vì tên hiển thị giống nhau: chúng có thể khác nhà bán, quy cách, giá hoặc quà kèm.

### 2.2. Mỗi loại mã trả lời một câu hỏi khác nhau

- Mã theo dõi hành trình giúp nối các lần tương tác trong phạm vi được thiết kế. Nó không tự đủ để ra lệnh thu tiền.
- Mã giỏ xác định tập lựa chọn đang sửa. Một giỏ có thể có nhiều bản tính tiền.
- Mã yêu cầu đặt hàng xác định một ý định chốt đã được hệ thống tiếp nhận. Gửi lại cùng mã và cùng nội dung phải nối về cùng giao dịch, không tạo giao dịch mới.
- Mã đơn và mã dòng xác định cam kết đã chấp nhận.
- Mã lần thanh toán nối kết quả tiền với đúng nghĩa vụ. Một đơn có thể có lần thử thất bại và lần khác thành công; không cộng mọi lần thử thành tiền đã thu.
- Mã kiện và sự kiện giao nhận xác định phần thực hiện hàng. Một đơn tổng có thể có nhiều kiện, một dòng có thể được chia lượng qua nhiều kiện.

Đây là yêu cầu liên kết nghiệp vụ, không bắt buộc thiết kế hệ thống dùng đúng một bảng hoặc đúng tên trường như trên. BA cần làm rõ **mã nào nhận diện việc gửi lại, mã nào nhận diện một giao dịch mới** và điều gì xảy ra khi cùng mã đi kèm nội dung khác.

## 3. Bản đồ các chặng và cổng chuyển tiếp

```mermaid
flowchart TD
    A["Khám phá sản phẩm và điều kiện chào bán"] --> B["Chọn biến thể, bên bán và số lượng"]
    B --> C["Giỏ hàng và bản tính tiền"]
    C --> D{"Khách chấp nhận điều kiện còn hiệu lực?"}
    D -->|Không| C
    D -->|Có| E["Kiểm tra khả năng đáp ứng và giữ hàng"]
    E --> F{"Đạt chính sách chốt đơn?"}
    F -->|Không| G["Thông báo thay đổi và xử lý phần giữ cần nhả"]
    G --> C
    F -->|Có| H["Chấp nhận dòng đơn và theo dõi thanh toán"]
    H --> I["Thực hiện đơn theo phần lượng"]
    I --> J["Giao từng kiện và thu nhận bằng chứng"]
    J --> K{"Kết quả nhận hàng đã rõ?"}
    K -->|Chưa| L["Giữ phần chưa rõ mở và xác minh"]
    L --> J
    K -->|Rõ| M["Xác nhận phần đã nhận và ghi phần ngoại lệ"]
```

Sơ đồ minh họa một cửa hàng giữ hàng trước khi thu tiền. Nếu mô hình dùng đặt cọc, trả sau hoặc thanh toán khi giao, cổng tiền khác đi; không được sao chép thứ tự này thành quy tắc chung cho mọi cửa hàng.

| Chặng | Việc khách thấy hoặc làm | Kiểm tra và kết quả nghiệp vụ | Căn cứ chuyển tiếp |
| --- | --- | --- | --- |
| Khám phá | Tìm, xem gợi ý hoặc mở một chào bán | Hiển thị thông tin đủ để tiếp tục lựa chọn; ghi nhận phiên bản khi có ý nghĩa cho giao dịch | Đã chọn được chào bán hoặc khách rời đi; chưa tạo giữ hàng |
| Lựa chọn | Chọn biến thể, lượng và tùy chọn | Xác định đúng món, đơn vị bán, giới hạn lựa chọn | Lựa chọn hợp lệ để thêm giỏ |
| Giỏ và tính tiền | Kiểm tra giỏ, mã ưu đãi, địa chỉ và phương thức giao | Tính lại điều kiện, phí và thời gian dự kiến theo dữ kiện hiện có | Khách thấy bản tính tiền đủ thông tin, biết phần nào chưa được bảo đảm |
| Gửi yêu cầu đặt | Xác nhận mua với nội dung cụ thể | Kiểm tra lại điều kiện và thực hiện chính sách giữ/chốt toàn giỏ hoặc từng phần | Kết quả chấp nhận/từ chối/chờ xử lý có thể truy vết |
| Thanh toán | Thực hiện hoặc chờ kết quả tiền | Phân biệt đang thử, đang chờ, thất bại, đã thu; nối với giao dịch gốc | Đủ điều kiện thực hiện hàng theo phương thức được chọn |
| Thực hiện đơn | Theo dõi cửa hàng chuẩn bị và giao | Ghi phần lượng được cấp và đưa vào từng kiện | Bằng chứng bàn giao đúng phần hàng, không chỉ đổi nhãn đơn tổng |
| Giao nhận | Nhận một hoặc nhiều kiện | Thu nhận kết quả giao, đối chiếu phần hàng, tiếp nhận nhận thiếu/sai/lỗi | Xác định phần đã nhận và phần ngoại lệ với nguồn bằng chứng |

Mỗi chặng phải có **lối ra không thành công hoặc chưa rõ**. Nếu bảng chỉ có đường thành công, yêu cầu thường bị thiếu ở đúng những điểm tốn công hỗ trợ nhất: thanh toán chưa rõ, giữ hàng hết hạn, giao thất bại hoặc khách không đồng ý với kết quả vận chuyển.

## 4. Các mốc chốt không được đánh đồng

### 4.1. Thấy giá không phải đã giữ giá

Trang tìm kiếm có thể hiển thị giá khởi điểm. Trang chi tiết có thể hiển thị giá cho biến thể mặc định. Khi đổi địa chỉ, chọn lượng hoặc nhập mã, kết quả tính tiền có thể khác.

Cần xác định rõ:

1. Giá nào chỉ là thông tin tham khảo để khám phá?
2. Giá nào được tính cho đúng lựa chọn của khách?
3. Bản tính nào được khách chấp nhận khi gửi yêu cầu?
4. Nếu bản tính hết hiệu lực hoặc điều kiện thay đổi, khách có phải xác nhận lại không?

Không được lấy giá mới làm giá đã chấp nhận của một đơn cũ. Cũng không được tự giữ một giá không còn hiệu lực chỉ vì sản phẩm từng xuất hiện trong giỏ, trừ khi chính sách đã cam kết như vậy.

### 4.2. Thêm giỏ không mặc nhiên giữ tồn

Nhiều giỏ có thể cùng chứa sản phẩm cuối. Nếu cửa hàng không giữ hàng ở bước thêm giỏ, giao diện phải tránh tạo kỳ vọng rằng “trong giỏ” đồng nghĩa “đã dành riêng”.

Tại điểm thực sự giữ hàng, BA cần mô tả kết quả có thể kiểm chứng:

- Đúng chào bán/biến thể và đúng lượng được giữ.
- Hai yêu cầu cạnh tranh không cùng nhận cam kết vượt nguồn khả dụng.
- Thời hạn giữ và điều kiện gia hạn hoặc giải phóng được xác định.
- Chuyển từ giữ tạm sang cam kết không trừ hàng lần thứ hai cho cùng phần lượng.
- Hết hạn hoặc xử lý thất bại lặp lại không cộng khả dụng nhiều lần.

Nếu chính sách là chốt toàn giỏ, thất bại một dòng phải xử lý phần đã giữ của dòng khác. Nếu cho phép mua phần còn lại, cần chỉ ra phần nào được tiếp tục và lúc nào khách phải chấp nhận giá/ưu đãi/phí mới.

### 4.3. Nhấn thanh toán không chứng minh đã thu tiền

Chuyển sang trang cổng thanh toán, nhận phản hồi thành công trên trình duyệt và nhận kết quả đối soát là những sự kiện khác nhau. Nguồn nào đủ thẩm quyền xác nhận đã thu phải được thiết kế rõ.

Khi khách mất mạng sau thao tác thanh toán:

- Trải nghiệm có thể hiện “Đang xác minh”, kèm cách quay lại đơn đang xử lý.
- Hệ thống phải tìm kết quả của lần thanh toán đã có trước khi khởi tạo thu lần mới.
- Thông báo kết quả lặp không làm tăng tiền đã thu hoặc tạo thêm nghĩa vụ giao.
- Nếu tiền đến sau khi giữ hàng hết hạn, phải kiểm tra lại khả năng đáp ứng và xử lý quyền lợi; không tự lấy phần hàng đã cam kết cho khách khác.

### 4.4. Đã giao cho vận chuyển không phải khách đã nhận

Cần phân biệt: đã chuẩn bị, đã bàn giao kiện, đang vận chuyển, có kết quả giao và có kết quả nhận hàng đủ căn cứ theo thiết kế. Một mã vận đơn không tự chứng minh bên trong có đủ mọi dòng của đơn.

Trong đơn chia kiện, trạng thái tổng phải phản ánh còn phần nào chưa hoàn tất. Không đổi cả đơn thành “Đã nhận đủ” khi kiện đầu tiên đến nơi. Nếu người nhận khác người mua, quy tắc xác nhận cần chỉ rõ ai được ghi nhận kết quả và bằng chứng nào được chấp nhận.

### 4.5. Khách xác nhận nhận hàng không đồng nghĩa mất mọi quyền hậu mãi

Nút xác nhận nhận hàng có thể ghi nhận một mốc nhận đủ, một phần lượng hoặc một tuyên bố của người dùng. Ý nghĩa cụ thể phải rõ trong yêu cầu, giao diện và lịch sử.

Không tự thêm quy tắc “đã bấm nhận hàng thì không được khiếu nại”. Nếu có cơ chế tự chuyển trạng thái khi hết thời hạn chờ, cần phân biệt nguồn **tự động theo quy tắc** với **khách chủ động xác nhận**; không hiển thị sai rằng khách đã xác nhận. Các nghĩa vụ còn mở phải có lối xử lý riêng.

## 5. Ghi nhận tiến độ ở cấp dòng và phần lượng

Một đơn có 2 áo và 1 túi không phải ba đơn giống nhau, cũng không phải một khối không thể tách. Cần giữ ít nhất các chiều sau độc lập:

| Chiều | Ví dụ dữ kiện | Câu hỏi đối chiếu |
| --- | --- | --- |
| Lựa chọn và cam kết | Đặt 2 áo xanh cỡ M, chấp nhận đủ 2 | Lượng được chấp nhận có đúng lựa chọn đã xác nhận không? |
| Tài nguyên | Đang giữ 2, sau đó chuyển thành phân bổ để giao | Có trừ giữ lại khi chỉ chuyển trạng thái cùng phân bổ không? |
| Tiền | Tiền áo sau giảm 540.000, đã thu và phần có thể hoàn | Đã thu cho nghĩa vụ nào, khoản giảm nào gắn với mỗi đơn vị? |
| Thực hiện hàng | 2 áo trong kiện P1, túi trong kiện P2 | Mỗi phần lượng được giao trong kiện nào? |
| Bằng chứng giao nhận | Vận chuyển báo P1 đã giao; khách báo P1 thiếu 1 áo | Đó là hai nguồn về hai phạm vi nào, có xung đột cần xử lý không? |
| Ngoại lệ | Đang xác minh thiếu 1 áo, phần áo còn lại đã xác nhận nhận | Ai xử lý, còn mở đến điều kiện nào? |

Không lấy số kiện bằng số sản phẩm. Không cộng “đã giao theo vận chuyển” và “đã nhận theo khách” để thành số lượng giao mới: chúng có thể mô tả cùng phần lượng ở những lớp bằng chứng khác nhau.

Với mỗi quan hệ dòng–kiện, lượng được phân công phải không vượt phần còn phải thực hiện nếu không có lý do nghiệp vụ như giao thay thế được ghi riêng. Nhận thiếu, trả hàng và giao bù phải giữ dấu vết; không sửa lượng đặt ban đầu xuống để làm báo cáo trông như đã giao đủ.

### Nhật ký tối thiểu có ích cho phân tích

| Trường thông tin | Ý nghĩa nghiệp vụ |
| --- | --- |
| Sự kiện và nguồn | Khách gửi yêu cầu, cửa hàng chấp nhận, cổng xác nhận thu, vận chuyển báo giao, khách báo thiếu |
| Thời điểm xảy ra và thời điểm hệ thống biết | Hữu ích khi tin giao đến chậm hoặc sự kiện không về đúng thứ tự |
| Đối tượng và phạm vi | Giỏ/bản tính, đơn/dòng, kiện, lượng hoặc thành phần tiền liên quan |
| Kết quả trước/sau hoặc thay đổi được xác nhận | Đủ giải thích tại sao nhãn cho khách đổi và nghĩa vụ nào phát sinh |
| Liên kết giao dịch gốc | Nối gửi lại, thông báo lặp, yêu cầu xác minh và kết quả xử lý về đúng việc ban đầu |
| Việc còn mở và đầu mối | Không để phần chưa rõ biến mất sau khi đổi trạng thái tổng |

Chỉ thu thập dữ liệu cá nhân cần thiết cho việc thực hiện và truy vết. Không đưa địa chỉ đầy đủ, số điện thoại hoặc thông tin thanh toán nhạy cảm vào bản đồ phân tích hành trình không cần đến chúng. Mã tham chiếu và dữ liệu giả định đủ cho các sản phẩm học tập trong bài.

## 6. Ví dụ hoàn chỉnh: một lần mua, hai kiện và một lần mất phản hồi

### 6.1. Bối cảnh và chính sách giả định

Cửa hàng Mây bán trực tiếp, giữ hàng ở bước chấp nhận yêu cầu đặt; thêm giỏ chưa giữ hàng. Khách Lan mua:

| Dòng | Lựa chọn | Lượng | Đơn giá | Trước giảm | Giảm phân bổ | Tiền hàng phải trả |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo A, xanh, cỡ M | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Túi B, đen | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| **Tổng hàng** | | **3** | | **1.000.000** | **100.000** | **900.000** |

Dữ kiện bổ sung:

- Mã ưu đãi giảm 100.000 đồng cho tiền hàng đủ điều kiện, phân bổ theo giá trị trước giảm; không tính phí giao. Cả hai dòng đều đủ điều kiện.
- Phí giao 30.000 đồng: 20.000 gắn nhóm áo, 10.000 gắn nhóm túi. Tổng khách phải trả là **930.000 đồng**.
- Khách phải xác nhận lại khi giá, ưu đãi, lượng hoặc phí thay đổi trước chốt.
- Cửa hàng chỉ chấp nhận nếu giữ được toàn bộ giỏ. Giữ tạm tối đa 10 phút; giao hàng chỉ được khởi động sau khi đã xác nhận thu đủ.
- Nguồn khả dụng có 2 áo và đúng 1 túi. Một khách khác có thể đang xem hoặc thêm chiếc túi đó vào giỏ nhưng chưa giữ.
- Cùng mã yêu cầu, cùng khách và cùng nội dung chỉ đại diện cho một ý định đặt. Cùng mã mà khác nội dung bị báo xung đột.
- Đơn được chia hai kiện: P1 gồm 2 áo, P2 gồm 1 túi. Hai kiện có thể tới khác thời điểm.

Mọi quy tắc và số tiền ở đây là giả định tự chứa cho bài học, không phải chính sách mặc định của mọi cửa hàng.

### 6.2. Nhật ký hành trình và kết quả đầu-cuối

| Mốc | Khách hoặc hệ thống thực hiện | Kết quả phải giữ | Điều chưa được kết luận |
| --- | --- | --- | --- |
| H1 | Lan mở chào bán và chọn đúng biến thể | Áo xanh M, túi đen và bên bán Mây | Chưa giữ bất kỳ món nào |
| H2 | Thêm 2 áo, 1 túi và chọn địa chỉ để tính phí | Giỏ C1 và bản tính Q1 tổng 930.000 | Chưa bảo đảm túi cuối dành cho Lan |
| H3 | Lan chấp nhận Q1, gửi yêu cầu R1 | Nội dung lựa chọn, bản tính và ý định đặt cụ thể | Chưa báo đặt thành công chỉ vì đã nhận yêu cầu |
| H4 | R1 thắng quyền giữ túi cuối, giữ đủ cả hai dòng | Đơn O1 có L1=2, L2=1; giữ 2 áo và 1 túi, có hạn giữ | Chưa ghi đã thu tiền |
| H5 | Lan gửi thanh toán T1; trình duyệt mất phản hồi | O1/T1 đang được xác minh, có đường quay lại | Không coi mất phản hồi là thất bại cuối cùng |
| H6 | Nguồn xác nhận hợp lệ báo T1 đã thu 930.000 trong hạn giữ | Thu đủ một lần, chuyển phân bổ đã giữ sang thực hiện | Không trừ hàng lần nữa; chưa coi khách đã nhận |
| H7 | Lan mở lại trang; R1 và kết quả tiền được gửi lại | Hiển thị O1, không tạo O2 hoặc thu lần hai | Lượt xem mới không phải đơn mới |
| H8 | Cửa hàng đóng gói P1/P2 và bàn giao | L1: 2 áo trong P1; L2: 1 túi trong P2 | Chưa đánh dấu nhận đủ toàn đơn |
| H9 | P1 tới trước, có bằng chứng giao phù hợp; Lan xác nhận nhận đủ 2 áo | L1 được xác nhận nhận đủ; L2 còn đang giao | Đơn tổng chưa nhận đủ vì P2 còn mở |
| H10 | P2 tới; bằng chứng và xác nhận phù hợp cho 1 túi | L2 nhận đủ, toàn O1 đã xác định nhận đủ 3 sản phẩm | Không tuyên bố mọi quyền hậu mãi chấm dứt |

Kết quả bàn giao của nhánh thành công:

- **Hàng:** đã chấp nhận 2 áo + 1 túi; đã có kết quả nhận đủ đúng các phần lượng đó.
- **Tiền:** đã thu 930.000 đồng một lần; không có khoản hoàn trong nhánh này.
- **Truy vết:** C1/Q1 → R1 → O1/L1/L2 → T1 → P1/P2 → kết quả nhận của từng phần.
- **Trải nghiệm:** tại H5 khách thấy đang xác minh; tại H9 thấy đã nhận áo, túi còn giao; tại H10 mới thấy nhận đủ toàn đơn.

### 6.3. Ba quyết định thiết kế quan trọng

1. **Giữ phiên bản bản tính khách đã chấp nhận.** Nhờ vậy có thể đối chiếu tổng 930.000, ưu đãi 60.000/40.000 và điều kiện giao của giao dịch, thay vì tính lại theo danh mục hiện tại.
2. **Tách nhận yêu cầu, chấp nhận đơn và xác nhận thu tiền.** Mất phản hồi ở H5 không làm cửa hàng tạo một giao dịch thu mới hoặc thông báo sai đơn đã hủy. R1/T1 giúp nối về việc cũ.
3. **Theo dõi nhận hàng theo dòng–lượng–kiện.** P1 hoàn tất không làm P2 biến mất; khách và hỗ trợ cùng giải thích được vì sao đơn còn đang giao một phần.

### 6.4. Các nhánh ngoại lệ độc lập

**Nhánh A — Khách khác thắng túi cuối trước H4:** R1 không được chấp nhận toàn giỏ. Nếu phần áo đã được giữ trong lúc xử lý thì phải nhả đúng phần đó. Không khởi tạo T1 theo chính sách ví dụ. Cho Lan biết dòng thiếu hàng; nếu Lan muốn chỉ mua áo, phải có bản tính mới và một xác nhận mới, không âm thầm giữ ưu đãi 100.000 của giỏ cũ.

**Nhánh B — Tiền đến sau khi giữ hết hạn:** không áp dụng nhánh H6 thành công trong hạn. Nếu túi đã được cam kết cho người khác, O1 không được tự nhận lại túi đó. Cần ghi khoản thu thực tế, kết quả không thể đáp ứng và hướng xử lý theo chính sách đã công bố; chưa có kết quả hoàn thì không báo khách đã nhận lại tiền.

**Nhánh C — P1 có báo giao nhưng Lan báo thiếu 1 áo:** nguồn vận chuyển có thể xác nhận một kiện đã giao, trong khi Lan xác nhận bên trong chỉ nhận 1 áo. Giữ cả hai thông tin, mở ngoại lệ cho **1 áo của L1**, không sửa lượng đặt từ 2 xuống 1 và không tác động P2. Phần áo Lan xác nhận đã nhận vẫn có thể ghi nhận riêng; toàn đơn chưa có kết quả nhận đủ không tranh chấp.

Nếu nhánh C sau đó được duyệt hoàn đúng một áo theo chính sách giả định không thu hồi ưu đãi của phần giữ lại và không hoàn phí giao, tiền hoàn hàng là **540.000 / 2 = 270.000 đồng**. Sau khi thực sự hoàn thành, tiền thu ròng còn **660.000 đồng** = 270.000 cho áo giữ lại + 360.000 cho túi + 30.000 phí giao. Đây là nhánh xử lý được chọn riêng sau xác minh, không cộng vào nhánh thành công H1–H10 và không mặc định mọi báo thiếu đều được duyệt ngay.

## 7. Tiêu chí nghiệm thu tại các điểm dễ đứt hành trình

### AC1 — Giá thay đổi trước khi chấp nhận

**Given** khách đang xem Q1 với tổng 930.000 đồng nhưng điều kiện ưu đãi không còn hợp lệ tại thời điểm chốt, **When** hệ thống kiểm tra lại, **Then** hiển thị bản tính mới và yêu cầu xác nhận phù hợp; không thu mức mới chỉ vì khách từng chấp nhận mức cũ.

### AC2 — Nhiều người cùng mua sản phẩm cuối

**Given** chỉ còn 1 túi khả dụng, hai khách gửi hai ý định mua độc lập và chưa ai giữ, **When** hệ thống thực hiện giữ theo chính sách, **Then** tổng lượng cam kết hợp lệ không vượt 1; chỉ yêu cầu giữ đủ toàn giỏ được đi tiếp đến thu tiền. Không giả định người nhấn trước theo giờ thiết bị luôn thắng.

### AC3 — Gửi lại cùng ý định đặt

**Given** R1 đã được tiếp nhận cho Lan với nội dung cụ thể, **When** Lan gửi lại R1 cùng nội dung vì chưa có phản hồi, **Then** trả O1 hoặc tiến độ/kết quả của R1, không sinh đơn, giữ hoặc thu độc lập lần nữa. Nếu R1 bị từ chối thì gửi lại không được biến thành một cơ hội mua mới mà không có ý định mới.

### AC4 — Cùng mã nhưng khác nội dung

**Given** R1 đại diện cho 2 áo và 1 túi, **When** yêu cầu mang R1 đổi thành 3 áo, **Then** báo xung đột và không sửa cam kết gốc. Một lựa chọn mới phải được kiểm tra và xác nhận theo quy trình mới.

### AC5 — Thanh toán chưa rõ và thông báo lặp

**Given** T1 đã được khởi tạo nhưng trình duyệt không nhận kết quả, **When** khách quay lại hoặc cùng kết quả thu được gửi thêm lần nữa, **Then** hệ thống đối chiếu T1, giữ đúng một tác động thu 930.000 nếu đã xác nhận thành công và không tự tạo T2 chỉ để bỏ trạng thái chờ.

### AC6 — Giao một phần

**Given** P1 gồm 2 áo đã được xác nhận nhận đủ, P2 gồm 1 túi còn đang giao, **When** hệ thống tổng hợp trạng thái O1, **Then** hiển thị nhận một phần với L1 hoàn tất nhận, L2 chưa hoàn tất; không dùng việc P1 đã giao để đổi toàn O1 sang nhận đủ.

### AC7 — Xung đột bằng chứng nhận hàng

**Given** vận chuyển báo P1 đã giao nhưng khách báo thiếu 1 áo, **When** tiếp nhận báo thiếu hợp lệ, **Then** lưu phạm vi 1 áo và nguồn bằng chứng, mở việc xác minh, giữ lịch sử cam kết 2 áo và không tự đổi P2 hoặc hoàn tiền ngay như thể đã có quyết định duyệt.

### AC8 — Kết quả giao đến muộn hoặc khác thứ tự

**Given** P1 đã có kết quả nhận được xác minh, **When** hệ thống mới nhận lại thông báo cũ “đang vận chuyển” của chính P1, **Then** không ghi lùi phần đã nhận chỉ dựa vào thứ tự nhận tin. Phải xét thời điểm, ý nghĩa sự kiện và quy tắc điều chỉnh; sự kiện sửa kết quả có căn cứ phải được xử lý như một điều chỉnh có truy vết, không xóa lịch sử.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mỗi lượt mở trang cảm ơn được tính là một đơn thành công | Khách tải lại làm báo cáo tăng nhưng không có giao dịch mới | Tách lượt tương tác khỏi sự kiện chấp nhận đơn có mã nghiệp vụ |
| Hiển thị trong giỏ là đã giữ hàng khi không có chính sách giữ | Khách kỳ vọng mua được sản phẩm cuối nhưng cửa hàng chưa cam kết | Ghi rõ mốc giữ và chỉ báo giữ thành công khi có kết quả thực tế |
| Tính lại đơn đã chốt bằng giá hoặc mã hiện hành | Không giải thích được giá đã mua và số hoàn từng phần | Giữ bản tính, phân bổ và điều kiện đã chấp nhận theo dòng |
| Hễ hết chờ phản hồi thanh toán thì tạo lần thu mới | Có thể thu hai lần dù khách chỉ muốn mua một lần | Đối chiếu lần cũ, phân biệt chưa rõ với thất bại cuối và quy tắc thử lại |
| Một nhãn đơn tổng thay cho mọi dòng và kiện | Giao một kiện làm mất phần chưa giao hoặc tranh chấp | Tổng hợp từ phạm vi dòng–lượng–kiện và giữ ngoại lệ riêng |
| Lấy báo giao kiện làm xác nhận khách nhận đủ nội dung | Không còn lối báo thiếu hoặc sai hàng | Phân biệt nguồn và phạm vi bằng chứng; mở luồng xác minh |
| Xóa lịch sử hàng thiếu bằng cách giảm lượng đặt gốc | Báo cáo trông đủ nhưng mất nghĩa vụ giao/hoàn | Giữ lượng đã cam kết, thêm sự kiện thiếu/giao bù/hủy/hoàn riêng |
| Nhận tin sau cùng luôn ghi đè trạng thái trước | Sự kiện cũ về chậm làm đơn đã nhận quay lại đang giao | Xét ý nghĩa, thời điểm và điều kiện chuyển trạng thái; giữ dấu điều chỉnh |

## Bài thực hành

### Bài 1 — Phân biệt hành vi và cam kết

Khách xem cùng chào bán 4 lần, thêm 1 chiếc vào giỏ 2 lần, gửi yêu cầu mua R8, cửa hàng chấp nhận thành O8 và khách mở trang xác nhận 3 lần. Giả định R8 chỉ có một kết quả chấp nhận, không có giữ hoặc thanh toán nào khác ngoài giao dịch đó.

Hãy phân loại các dấu vết thành hành vi và sự kiện nghiệp vụ. Nêu số đơn được chấp nhận có thể kết luận từ dữ kiện và vì sao không thể suy số lượng đã nhận từ các lượt xem.

### Bài 2 — Giỏ thay đổi trước khi chốt

Giỏ có 2 sản phẩm C, đơn giá 250.000 đồng/chiếc. Q2 có giảm toàn dòng 50.000 đồng và phí giao 20.000 đồng. Trước khi khách gửi yêu cầu, chương trình giảm đã hết hiệu lực; giá hàng và phí không đổi. Chính sách yêu cầu khách chấp nhận lại mọi tổng tiền tăng; thêm giỏ chưa giữ hàng.

Hãy tính tổng cũ và tổng mới. Viết kết quả hệ thống phải hiển thị và nêu hai điều không được tự kết luận khi khách chưa xác nhận bản tính mới.

### Bài 3 — Đơn chia kiện và phần lượng chưa rõ

O9 đã chấp nhận 3 cốc giống nhau, giao 2 cốc trong P9A và 1 cốc trong P9B. Khách xác nhận nhận đủ 2 cốc của P9A. P9B có thông báo “đã giao” từ vận chuyển nhưng khách báo chưa nhận; chưa có kết quả xác minh cuối.

Lập bảng kết quả theo kiện và cho biết có thể hiển thị O9 đã nhận đủ hay chưa. Nêu các thông tin cần giữ để không nhầm báo giao của P9B với một cốc mới hoặc xóa quyền yêu cầu xác minh.

### Bài 4 — Thiết kế ca tồn cuối và gửi lại

Chào bán Z còn đúng 1 chiếc. K1 gửi yêu cầu R21 mua 1 chiếc; K2 gửi yêu cầu R22 độc lập cũng mua 1 chiếc. Hệ thống chỉ thu khi giữ hàng thành công, mỗi yêu cầu chỉ có một tác động giữ, chưa có ai giữ trước ca này. K1 gửi lại R21 cùng nội dung do mất phản hồi.

Viết hai nhánh kết quả hợp lệ tùy yêu cầu thắng giữ. Với mỗi nhánh, nêu điều R21 gửi lại được phép và không được phép tạo ra. Viết thêm một tiêu chí nghiệm thu cho trường hợp kết quả thu của yêu cầu thắng đến sau thời hạn giữ và chiếc Z đã được cam kết hợp lệ cho một giao dịch khác; không tự chọn cách đáp ứng hoặc hoàn khi đề chưa có chính sách xử lý cuối.

<details>
<summary>Gợi ý đối chiếu các bài thực hành</summary>

**Bài 1.** Lượt xem, thêm giỏ và mở lại trang là hành vi; R8 được tiếp nhận và O8 được chấp nhận là các dấu mốc nghiệp vụ khác nhau. Có thể kết luận **1 đơn được chấp nhận**, không phải 3 đơn theo lượt mở xác nhận. Dữ kiện chưa nêu bằng chứng giao hoặc nhận nên chưa kết luận khách đã nhận bất kỳ chiếc nào. Hai lần thêm giỏ cũng chưa đủ suy lượng đặt cuối nếu không biết quy tắc cộng/cập nhật giỏ; kết quả chấp nhận phải dùng dòng đơn thực tế.

**Bài 2.** Tổng cũ là `2 × 250.000 − 50.000 + 20.000 = 470.000 đồng`. Tổng mới là `500.000 + 20.000 = 520.000 đồng`, tăng 50.000. Phải cho khách biết ưu đãi hết hiệu lực, thấy tổng mới và lựa chọn xác nhận hoặc sửa/dừng. Không tự thu 520.000 từ xác nhận giá cũ và không tuyên bố đã giữ 2 sản phẩm chỉ vì chúng đang nằm trong giỏ. Chưa có chấp nhận mới thì cũng chưa được tuyên bố khách đồng ý mua với điều kiện mới.

**Bài 3.**

| Phạm vi | Bằng chứng vận chuyển/nhận hiện có | Kết quả nên theo dõi |
| --- | --- | --- |
| P9A, 2 cốc | Khách đã xác nhận nhận đủ | 2 cốc nhận được xác định theo dữ kiện |
| P9B, 1 cốc | Vận chuyển báo giao, khách báo chưa nhận | Kết quả nhận đang tranh chấp/xác minh, không coi khách đã xác nhận |
| O9, 3 cốc | Một phần rõ, một phần chưa rõ | Chưa xác nhận nhận đủ toàn đơn |

Giữ mã đơn/dòng, quan hệ lượng của mỗi kiện, nguồn và thời điểm bằng chứng, mã vụ việc, người xử lý và điều kiện kết thúc xác minh. Không cộng hai báo cáo về cùng P9B thành hai lần giao, không xóa lượng đặt 3 xuống 2 và không đổi P9A về chưa nhận chỉ vì P9B có ngoại lệ.

**Bài 4.** Nếu R21 thắng giữ thì R22 không được cam kết chiếc đó; gửi lại R21 nối về giao dịch đang xử lý hoặc kết quả của R21, không giữ/thu mới. Nếu R22 thắng thì R21 bị từ chối theo ca này; gửi lại R21 không tự tạo thêm cơ hội mua Z hoặc thu tiền. Trong cả hai nhánh, tổng lượng giữ hợp lệ không vượt 1 tại một thời điểm, mỗi ý định giữ thành công không có tác động lặp.

Tiêu chí thanh toán muộn có thể viết: **Given** giữ của yêu cầu thắng đã hết hạn, chiếc Z đã được cam kết hợp lệ cho giao dịch khác và có kết quả xác nhận tiền của yêu cầu cũ đến sau, **When** xử lý kết quả đó, **Then** ghi nhận đúng khoản tiền và liên kết gốc, không lấy lại chiếc Z của giao dịch khác, không báo đã đáp ứng đơn cũ; mở kết quả xử lý theo chính sách đã công bố với đầu mối và trạng thái chưa hoàn tất phù hợp. Đề chưa cho chính sách cuối nên không tự tuyên bố đã hoàn tiền hoặc đã có sản phẩm thay thế.

</details>

## Câu hỏi tự kiểm tra

1. Một khách bắt đầu tìm sản phẩm trên điện thoại rồi mở lại giỏ trên máy tính. Vì sao mã phiên truy cập không nên là căn cứ duy nhất để xác định đó là một đơn mới?
2. Vì sao cần giữ cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận được sự kiện trong hành trình giao hàng?
3. Bản tính tiền khách đã xem và bản tính tiền khách đã chấp nhận khác nhau ở giá trị truy vết nào?
4. Vì sao “đã chuẩn bị đủ hàng”, “đã bàn giao kiện” và “khách đã nhận đủ” phải có căn cứ khác nhau?
5. Nếu một phần đơn chưa có kết quả nhận rõ ràng, vì sao không nên xóa trạng thái đã nhận của phần còn lại hoặc đóng toàn bộ đơn cho gọn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Phiên truy cập nhận diện một ngữ cảnh tương tác, không mặc nhiên nhận diện ý định mua.** Khách đổi thiết bị có thể vẫn tiếp tục giỏ hoặc yêu cầu cũ. Cần liên kết trong phạm vi được phép với giỏ, mã yêu cầu và cam kết đã có; không tạo thêm đơn chỉ vì phiên mới. Ngược lại, không gộp hai ý định đặt độc lập chỉ vì chúng thuộc cùng khách.
2. **Thứ tự hệ thống biết tin có thể khác thứ tự nghiệp vụ đã xảy ra.** Một báo cáo đang giao được chuyển đến sau bằng chứng nhận hàng không tự có quyền ghi lùi kết quả. Hai thời điểm cùng nguồn, mã và ý nghĩa sự kiện giúp phân biệt tin cũ về chậm với điều chỉnh hợp lệ; vẫn phải có quy tắc xử lý thay vì chỉ sắp xếp theo giờ.
3. **Bản đã xem giải thích thông tin khách từng được cung cấp; bản đã chấp nhận là căn cứ đối chiếu điều kiện của ý định chốt cụ thể.** Nếu chỉ giữ bản xem gần nhất, hệ thống có thể gán nhầm giá hoặc ưu đãi mà khách chưa đồng ý. Cần nối bản chấp nhận với đúng nội dung yêu cầu và xử lý xác nhận lại khi điều kiện thay đổi trước chốt.
4. **Đó là ba kết quả ở ba phạm vi thực hiện khác nhau.** Kiểm đủ trong kho không chứng minh đã giao vận chuyển; biên nhận kiện không chứng minh khách nhận đủ nội dung bên trong. Mỗi mốc cần nguồn bằng chứng, phần lượng và điều kiện đạt riêng, để lỗi giao thiếu không bị che bởi nhãn hoàn tất của chặng trước.
5. **Trạng thái phải phản ánh đúng từng phần nghĩa vụ.** Xóa phần đã nhận làm sai tiến độ và có thể tạo giao bù trùng; đóng toàn bộ làm mất việc cần xác minh. Giữ kết quả rõ của phần đã nhận, mở ngoại lệ có chủ sở hữu cho phần chưa rõ, rồi tổng hợp trạng thái đơn từ các kết quả đó.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ điểm bắt đầu, điểm đích và các lối ra chưa thành công hoặc chưa rõ của hành trình.
- [ ] Phân biệt dấu vết xem/thêm giỏ/mở trang với sự kiện tiếp nhận, chấp nhận, thu tiền và nhận hàng.
- [ ] Nối đúng chào bán và biến thể qua dòng giỏ, bản tính được chấp nhận và dòng đơn, không suy theo tên hiển thị.
- [ ] Lưu được giá, ưu đãi phân bổ, phí và điều kiện khách đã chấp nhận; có quy tắc xác nhận lại trước chốt.
- [ ] Xác định mốc giữ hàng, thời hạn và cách nhả; kiểm chứng tranh sản phẩm cuối không cam kết vượt lượng khả dụng.
- [ ] Gửi lại cùng mã/cùng nội dung nối về kết quả cũ; cùng mã/khác nội dung không âm thầm sửa cam kết gốc.
- [ ] Thanh toán mất phản hồi có trạng thái xác minh và liên kết lần cũ; kết quả lặp không tạo thu hoặc nghĩa vụ giao trùng.
- [ ] Ánh xạ từng dòng và phần lượng tới đúng kiện; một kiện hoàn tất không làm mọi phần đơn được coi nhận đủ.
- [ ] Giữ nguồn, hai thời điểm và phạm vi bằng chứng giao/nhận; xung đột hoặc tin đến muộn có quy tắc xử lý có truy vết.
- [ ] Ngoại lệ có phần lượng, đầu mối và điều kiện kết thúc; không sửa lượng đặt gốc để che thiếu hàng, không báo đã hoàn khi chưa có kết quả hoàn.

## 8. Ghi nhớ

Theo dõi hành trình tốt là nối được **lựa chọn → bản tính được chấp nhận → cam kết theo dòng → tiền → phần hàng thực hiện → bằng chứng nhận**. Mỗi chặng có thể có kết quả thành công, từ chối, chưa rõ hoặc chỉ thành công một phần.

Khi đặc tả, hãy thử lần lượt ba câu hỏi: nếu khách gửi lại thì có tạo nghĩa vụ trùng không; nếu chỉ một dòng tiến triển thì phần còn lại có bị che mất không; nếu hai nguồn báo khác nhau thì hệ thống còn giải thích được kết quả cho khách không. Một hành trình chỉ chạy tốt trên đường thành công nhưng thất lạc đơn, hàng hoặc quyền lợi ở các nhánh này vẫn chưa được theo dõi đầy đủ.

## Tài liệu tham khảo

1. [Shopify Help Center — Shopify Checkout](https://help.shopify.com/en/manual/checkout-settings/). Tra cứu luồng từ giỏ đến nhập thông tin giao hàng, thanh toán và đặt hàng; đối chiếu việc kiểm tra khả dụng theo chặng. Mốc giữ tồn của Shopify là ví dụ nền tảng cụ thể, không thay thế chính sách giả định của cửa hàng Mây.
2. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status). Tra cứu các chiều trạng thái đơn, tiền, thực hiện và trả hàng, đặc biệt thực hiện một phần; dùng để rà việc không lấy một nhãn tổng thay cho mọi nghĩa vụ.
3. [Shopify Help Center — Order tracking at Shopify](https://help.shopify.com/en/manual/fulfillment/setup/order-status-page/order-tracking). Tra cứu liên kết mã theo dõi, thông báo và trang trạng thái cho khách quay lại xem tiến độ. Đây là cơ chế theo dõi lô giao, không tự chứng minh khách đã xác nhận đủ từng sản phẩm bên trong kiện.
