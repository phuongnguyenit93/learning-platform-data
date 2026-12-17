# Phân tích việc bỏ giỏ, bỏ bước chốt đơn và bỏ thanh toán

> Trọng tâm là phân biệt khách ngừng tương tác ở đâu với giao dịch thực sự đã phát sinh nghĩa vụ gì. Nguyên tắc cốt lõi: không có thêm thao tác trên giao diện không chứng minh rằng chưa thu tiền, hàng đã được nhả hoặc đơn phải bị hủy.

## Mục tiêu học tập

- Phân biệt dấu hiệu bỏ giỏ, dừng ở phiên chốt đơn và rời luồng thanh toán theo đối tượng, bằng chứng và hệ quả nghiệp vụ.
- Xác định mẫu số, cửa sổ quan sát và nhóm kết quả chưa rõ khi đo rơi rụng trong hành trình mua.
- Đặc tả việc quay lại mua mà không giữ giá sai, hứa hàng quá khả dụng hoặc tạo đơn và khoản thu trùng.
- Viết tiêu chí nghiệm thu cho sản phẩm cuối, thanh toán đến muộn và hoàn tiền từng phần sau một giao dịch được khôi phục.

## 1. Ba nơi khách dừng, ba câu hỏi nghiệp vụ khác nhau

Trong bài này, **bỏ** là tên gọi ngắn cho một trạng thái quan sát: hồ sơ không tiến tới mốc tiếp theo trong khoảng theo dõi đã công bố. Không dùng từ đó như bằng chứng chắc chắn về ý định vĩnh viễn của khách. Khách có thể chuyển thiết bị, hỏi người nhận quà, mất kết nối, chờ ngân hàng hoặc hoàn tất ở một luồng khác mà hệ thống chưa nối được.

Phạm vi bài là giao dịch thương mại điện tử ở cấp giỏ và dòng đơn. Không trình bày lại phương pháp BA chung, không thiết kế chiến dịch tiếp thị và không mặc định phải gửi nhắc mua cho mọi khách ngừng thao tác. Tên cửa hàng, dữ liệu và chính sách dưới đây đều là giả định học tập.

| Vị trí dừng quan sát | Đối tượng cần xem | Câu hỏi phải trả lời trước | Không được suy ra chỉ từ việc khách rời trang |
|---|---|---|---|
| Giỏ hàng chưa chuyển sang chốt | Giỏ và phiên bản dòng giỏ | Khách đã chọn gì, đã thấy mức tiền nào, có mở phiên chốt hợp lệ không? | Khách đã đặt mua; cửa hàng đã giữ hàng; khách phải trả số tiền từng thấy |
| Đã mở phiên chốt nhưng chưa có kết quả đặt được chấp nhận | Phiên chốt, bản tính, yêu cầu đặt nếu có | Còn thiếu xác nhận nào; yêu cầu có thực sự chưa được chấp nhận hay chỉ mất phản hồi? | Không có đơn ở phía nghiệp vụ; mọi quyền ưu đãi vẫn còn nguyên khi quay lại |
| Đã chuyển sang thanh toán rồi ngừng tương tác | Đơn, lần thử thanh toán và kết quả tiền | Có khoản thu hợp lệ, kết quả đang xử lý hay kết quả chưa rõ? | Khách chưa trả; có thể tạo lần thu mới; được giải phóng mọi nghĩa vụ với khách |

Một yêu cầu đặt hàng có thể đã được chấp nhận dù trang xác nhận không tải được. Một lần thanh toán có thể thành công dù khách không quay về website. Vì vậy, **sự vắng mặt của sự kiện giao diện** và **bằng chứng về kết quả giao dịch** phải được lưu thành hai loại thông tin riêng.

### 1.1. Chốt rõ các mốc của chính cửa hàng đang phân tích

Không có một thời điểm giữ tồn hoặc tạo đơn duy nhất phù hợp mọi mô hình. Cần ghi rõ hợp đồng nghiệp vụ trước khi gắn nhãn rơi rụng. Cửa hàng Mây trong ví dụ chọn:

1. Thêm hàng vào giỏ chỉ lưu lựa chọn; chưa giữ hàng và chưa giữ lượt ưu đãi.
2. Mở phiên chốt cho phép tính tiền và kiểm tra điều kiện; giá hiển thị còn phải được kiểm chứng khi gửi đặt.
3. Gửi yêu cầu đặt hợp lệ sẽ kiểm tra phiên bản giỏ, giá, ưu đãi và giữ đủ hàng. Chỉ khi đủ điều kiện, cửa hàng chấp nhận đơn và cho khởi tạo thanh toán trả trước.
4. Hàng giữ cho đơn chờ thanh toán có thời hạn cụ thể; hết hạn phải đi qua quy tắc xử lý tài nguyên và tiền đã công bố trong hệ thống.
5. Đã thu tiền, đã giao hàng, đã chấp nhận trả và đã hoàn tiền là các kết quả khác nhau.

Với cửa hàng khác, đơn có thể được tạo để theo dõi trước khi giữ hàng, hoặc giữ ngắn ngay trong phiên chốt. Khi đó cần đổi các mốc trong phân tích, không bê nguyên quy tắc Mây thành mặc định nền tảng.

## 2. Tách trạng thái tương tác khỏi trạng thái hàng và tiền

### 2.1. Không dùng một nhãn “bỏ” để điều khiển cả giao dịch

Một hồ sơ có thể đồng thời có các trạng thái sau:

| Chiều theo dõi | Kết quả có thể quan sát trong một giao dịch |
|---|---|
| Tương tác | Không có thao tác mới trong cửa sổ quan sát |
| Phiên chốt | Đã chuyển thành đơn, không được tiếp tục dùng để tạo đơn độc lập thứ hai |
| Giữ hàng | Đang giữ, đã chuyển sang cam kết đáp ứng, hoặc đã được giải phóng |
| Tiền | Chưa thu, đang xử lý, chưa rõ, đã thu, đang hoàn hoặc đã hoàn |
| Đáp ứng | Chưa giao, giao một phần, giao đủ hoặc không còn khả năng đáp ứng |
| Hậu mãi | Không có yêu cầu mở, đang xét trả hoặc đang thực hiện quyền lợi đã duyệt |

Ví dụ: khách đã trả đủ nhưng tắt trình duyệt. Trạng thái tương tác có thể là không hoạt động; đơn và tiền vẫn hợp lệ. Không được biến khách thành một người “chưa thanh toán” để gửi họ vào lần thu mới.

Ngược lại, giỏ còn hiển thị sản phẩm không chứng minh tồn đang được giữ. Khách quay lại giỏ một ngày sau phải thấy đúng tình trạng hiện tại trước khi chấp nhận mua, không được hưởng một lời hứa về tồn mà cửa hàng chưa từng đưa ra.

### 2.2. Các trường hợp dễ bị gắn nhãn sai

- **Đổi thiết bị:** phiên truy cập mới không mặc nhiên là ý định mua mới. Nếu có căn cứ nhận diện được phép, nối về giỏ hoặc đơn hiện có; không gộp dữ liệu chỉ vì hai lượt có vẻ giống nhau.
- **Nhiều tab:** tab A còn giỏ cũ, tab B đã tạo đơn. Tab A không được tạo thêm đơn từ phiên chốt đã chuyển đổi chỉ vì khách bấm lại.
- **Mất phản hồi:** hệ thống tiếp nhận yêu cầu nhưng trình duyệt không nhận kết quả. Trước khi kết luận dừng ở bước chốt, phải tra kết quả của đúng yêu cầu đó.
- **Thanh toán trả chậm hoặc COD:** không được đưa đơn không cần trả trước vào mẫu số “phải hoàn tất thanh toán online trước khi thực hiện đơn”. Chưa thu tiền ở thời điểm đặt có thể là đúng thiết kế, không phải bỏ thanh toán.
- **Chia đơn theo nhà bán:** một lần chốt có thể sinh nhiều đơn con hợp lệ. Đếm số đơn con như số lần khách quay lại mua sẽ làm sai cả chuyển đổi lẫn chống trùng.
- **Trả một phần sau mua:** đơn đã chuyển đổi không trở thành bỏ giỏ chỉ vì sau đó có hoàn tiền. Chuyển đổi đặt hàng, kết quả tiền và kết quả hậu mãi là các thước đo khác nhau.

## 3. Đặt cửa sổ quan sát và mẫu số trước khi tính tỷ lệ

### 3.1. Hồ sơ nào được đem so sánh?

Một báo cáo cần chốt tối thiểu các quyết định sau:

| Quyết định đo | Ví dụ đặc tả đủ rõ | Lỗi khi bỏ qua |
|---|---|---|
| Đơn vị phân tích | Một ý định giao dịch được nối qua giỏ, phiên chốt và nhóm đơn; giữ được lịch sử phiên bản | Một khách có ba tab bị tính thành ba người bỏ giỏ |
| Điều kiện vào mẫu | Giỏ có ít nhất một dòng đủ điều kiện phân tích; loại dữ liệu thử nghiệm theo quy tắc đã xác định | Giỏ rỗng hoặc lượt kiểm tra nội bộ làm tăng mẫu số |
| Mốc bắt đầu nhóm | Các giỏ đủ điều kiện được ghi nhận trong cùng khoảng thời gian chọn nhóm | So giỏ mới hôm nay với đơn thành công phát sinh từ giỏ tuần trước |
| Hạn theo dõi chuyển tiếp | Theo dõi mỗi hồ sơ đủ thời lượng đã chọn, kể cả khi thời lượng kết thúc ngoài ngày lập nhóm | Giỏ mới tạo gần giờ khóa sổ bị coi bỏ ngay |
| Định nghĩa đi tiếp | Chấp nhận đơn theo bằng chứng nghiệp vụ, không phải chỉ tải màn hình “thành công” | Chặn quảng cáo hoặc lỗi mạng trở thành không chuyển đổi giả |
| Điểm khóa báo cáo | Ghi thời điểm trích dữ liệu và khoảng chờ sự kiện đến muộn | Số liệu đang thiếu thông báo tiền được báo như kết quả cuối |

Không lấy số giỏ phát sinh trong ngày chia trực tiếp cho số đơn phát sinh cùng ngày rồi coi đó là tỷ lệ của cùng hành trình. Hai tập có thể không cùng nguồn. Muốn đọc theo nhóm, phải nối được đơn về các giỏ của nhóm; muốn đọc theo sự kiện trong ngày thì phải đặt tên báo cáo đúng bản chất khác đó.

Ví dụ quy ước phân tích của Mây: giỏ không có tương tác mới trong **30 phút** được đánh dấu *không hoạt động tạm thời*. Báo cáo chờ thêm **5 phút** cho luồng sự kiện thông thường trước khi công bố nhóm quan sát; sự kiện đến muộn vẫn có thể làm điều chỉnh kết quả sau đó. Đây là tham số giả định của báo cáo, **không phải hạn hủy đơn, hạn giữ hàng hoặc bằng chứng tiền đã thất bại**.

Nếu khách quay lại sau cửa sổ, giữ được lịch sử “đã không hoạt động rồi quay lại”, đồng thời tính kết quả theo quy tắc nhóm đã chọn. Không xóa sự kiện cũ, nhưng cũng không giữ nhãn “chưa mua” khi đã có bằng chứng mua thuộc hồ sơ đó.

### 3.2. Một ví dụ tính đúng nhưng không vội quy nguyên nhân

Giả định một nhóm có **100 hồ sơ giỏ đủ điều kiện**, đã được theo dõi đến cùng điểm báo cáo. Trong ví dụ đơn giản này, mỗi ý định tạo tối đa một đơn, mọi đơn được chấp nhận đều chọn trả trước; không có COD và không có chia đơn con.

- 60 hồ sơ đã mở phiên chốt.
- 45 hồ sơ có đơn được chấp nhận.
- Trong 45 đơn đó: 40 đã có xác nhận thu thành công; 3 đang chờ xác minh kết quả tiền; 2 đã kết thúc luồng hiện tại với kết quả xác nhận chưa thu và không còn lần thử đang xử lý.

| Chỉ số | Tính toán | Đọc kết quả đúng |
|---|---:|---|
| Chưa tiến từ giỏ sang chốt trong cửa sổ | `(100 − 60) / 100 = 40%` | 40 hồ sơ chưa có mốc chốt thuộc cửa sổ; chưa kết luận tất cả vĩnh viễn không mua |
| Chưa có đơn được chấp nhận trong các hồ sơ đã mở chốt | `(60 − 45) / 60 = 25%` | 15 hồ sơ chưa đạt mốc chấp nhận; cần tách dừng chủ động, lỗi điều kiện và kết quả yêu cầu chưa rõ |
| Chưa có xác nhận thu trong các đơn trả trước | `(45 − 40) / 45 ≈ 11,11%` | 5 đơn chưa ghi nhận thu; không gọi cả 5 là bỏ thanh toán |
| Kết quả tiền chưa rõ | `3 / 45 ≈ 6,67%` | Một nhóm công việc đối soát còn mở, không phải thất bại đã xác minh |
| Luồng hiện tại đã kết thúc, xác nhận chưa thu | `2 / 45 ≈ 4,44%` | Có bằng chứng về kết quả tiền của 2 hồ sơ; vẫn chưa biết khách tự bỏ hay gặp nguyên nhân khác |

Không cộng `40% + 25% + 11,11%` thành tỷ lệ bỏ toàn hành trình vì ba tỷ lệ có mẫu số khác nhau. Có thể báo riêng rằng **40/100 hồ sơ đã có xác nhận thu** tại điểm đo, đồng thời giữ 3 hồ sơ chưa rõ thay vì ép chúng vào nhóm thất bại.

Đếm theo lần thử thanh toán còn dễ sai hơn: một đơn có thể có lần thử đã thất bại rồi một lần thử khác được phép thành công. Lần thử thất bại là dữ liệu cần phân tích, nhưng không làm đơn đó thành hai đơn hay một khách đã bỏ mua. Quy tắc tạo lần thử tiếp theo phải dựa trên kết quả của lần cũ, không chỉ dựa vào số lần khách bấm nút.

### 3.3. Dấu hiệu liên quan không tự chứng minh nguyên nhân

Một khách thấy phí giao rồi dừng là một quan sát về trình tự. Nó chưa chứng minh phí giao là nguyên nhân duy nhất. Khách có thể chờ người nhận, thay địa chỉ hoặc gặp lỗi sau đó. Bản phân tích nên tách:

- **Sự kiện quan sát:** phí giao được tính lại; khách xem tổng mới; không có thao tác tiếp theo.
- **Lý do hệ thống ghi rõ:** địa chỉ ngoài vùng giao; ưu đãi hết hạn; giữ hàng không thành công; thanh toán bị từ chối với nhóm kết quả phù hợp.
- **Lý do khách tự cung cấp:** khách chọn lý do hoặc trả lời câu hỏi, nếu có.
- **Giả thuyết cần kiểm chứng:** mức phí có thể làm giảm khả năng đi tiếp; chưa được ghi như một kết luận chắc chắn về từng khách.

Không thay lý do thiếu dữ liệu bằng “khách không muốn mua”. Giữ nhóm *chưa xác định* giúp không sửa sai chỗ, chẳng hạn giảm giá trong khi lỗi thực sự là yêu cầu chốt đã thành công nhưng không trả được trang xác nhận.

## 4. Ghi nhận đủ bằng chứng để nối hành trình

Sự kiện phục vụ phân tích phải giúp đối chiếu kết quả nghiệp vụ mà không trở thành một bản sao chứa mọi dữ liệu cá nhân hoặc thông tin thanh toán nhạy cảm.

| Nhóm dữ liệu | Nội dung đủ dùng cho bài toán | Mục đích |
|---|---|---|
| Nhận diện hồ sơ | Mã giỏ, mã phiên bản, mã phiên chốt; mã nhóm đơn nếu phát sinh | Nối tiến trình và nhận diện một phiên đã chuyển đổi |
| Phạm vi dòng | Mã dòng, chào bán/biến thể, lượng theo phiên bản | Biết khách bỏ cả giỏ hay chỉ bỏ một dòng |
| Bản tính được trình bày | Tiền hàng, giảm theo dòng và nguồn ưu đãi, phí, tổng; bản nào đã được khách chấp nhận | Phân biệt điều từng thấy với điều đã đồng ý |
| Yêu cầu đặt | Mã yêu cầu, phạm vi khách hợp lệ, nội dung liên quan và kết quả xử lý | Phân biệt thử lại với ý định đặt mới |
| Giữ hàng | Mã giữ, dòng/kho, lượng, hạn và kết quả nhả/chuyển tiếp | Không hứa lại tài nguyên đã giải phóng hoặc trừ hai lần |
| Tiền | Mã giao dịch tham chiếu, số tiền, loại kết quả và thời điểm xác minh | Tách giao diện đóng khỏi khoản thu hoặc nghĩa vụ hoàn |
| Sự kiện | Mã sự kiện, nguồn, thời điểm xảy ra và thời điểm nhận | Xử lý tin lặp, tin muộn và đối soát giữa các nguồn |
| Phân loại phân tích | Cửa sổ áp dụng, mốc cuối quan sát, nhóm kết quả chưa rõ, phiên bản quy tắc | Giải thích được vì sao một hồ sơ nằm trong nhóm rơi rụng |

Không cần ghi số thẻ, mã bảo mật, mật khẩu hoặc toàn bộ dữ liệu thanh toán vào luồng phân tích hành trình. Mã tham chiếu đủ để người có thẩm quyền đối soát ở hệ thống chịu trách nhiệm. Cũng không suy rằng được nối mọi thiết bị và mọi tài khoản vì mục tiêu tăng tỷ lệ chuyển đổi; phạm vi nhận diện phải được xác định riêng.

**Sự kiện gửi lại cần giữ cùng ý nghĩa:** một lần tải lại trang không làm phát sinh thêm một lượt giỏ đủ điều kiện, một yêu cầu đặt hay một khoản thu. Đối với thao tác nghiệp vụ, mã nhận diện chống trùng phải gắn với đúng người/phạm vi được phép và nội dung giao dịch. Dùng lại mã nhưng đổi giỏ phải được phát hiện xung đột; thay mã mới không tự được phép vượt qua việc phiên chốt đã chuyển thành đơn.

## 5. Thiết kế khách quay lại mà không tạo giao dịch sai

```mermaid
flowchart TD
    A["Phát hiện hồ sơ không có tương tác mới"] --> B["Tra kết quả của giỏ, yêu cầu đặt và đơn liên quan"]
    B --> C{"Đã có xác nhận thu hợp lệ?"}
    C -->|Có| D["Đưa khách về đơn và kết quả đáp ứng hoặc xử lý ngoại lệ"]
    C -->|Chưa có| E{"Tiền hoặc yêu cầu đặt còn chưa rõ?"}
    E -->|Có| F["Theo dõi giao dịch gốc và mở việc xác minh"]
    E -->|Không| G{"Có đơn hoặc giữ hàng còn hiệu lực?"}
    G -->|Có| H["Tiếp tục trong phạm vi đơn và điều kiện còn hiệu lực"]
    G -->|Không| I["Tính lại giỏ theo hàng, giá và ưu đãi hiện tại"]
    I --> J["Cho khách xác nhận thay đổi trước yêu cầu đặt mới"]
    F --> K["Cập nhật phân loại khi có kết quả đã đối chiếu"]
    H --> K
    D --> K
```

### 5.1. Quay lại giỏ chưa có đơn

Giữ lại lựa chọn giúp khách không phải nhập lại mọi thứ, nhưng phải kiểm chứng các điều kiện đang ảnh hưởng quyết định mua:

- Biến thể và chào bán còn được bán không; số lượng mong muốn còn đáp ứng được không?
- Giá trước giảm có đổi không; mã giảm còn hiệu lực, còn lượt và còn đủ ngưỡng không?
- Phí giao theo địa chỉ, cách chia kiện hoặc phương thức nhận có đổi không?
- Dòng bị bỏ có làm mất ưu đãi toàn giỏ hoặc làm thay đổi phí của dòng còn lại không?

Hiển thị rõ thay đổi có ý nghĩa rồi yêu cầu chấp nhận theo quy tắc cửa hàng. Không vừa xóa một sản phẩm hết hàng vừa giữ tổng cũ; cũng không tự thu tổng mới vì khách từng đồng ý một giỏ khác.

### 5.2. Quay lại phiên chốt hoặc đơn đã tồn tại

Nếu phiên còn hợp lệ và chưa chuyển đổi, tiếp tục ở đúng bước thiếu. Nếu đã có đơn, ưu tiên đưa khách về đơn hiện có và kết quả của yêu cầu gốc. Chỉ mở một giao dịch mới khi đã xác định việc đó phù hợp hợp đồng nghiệp vụ, không phải vì người dùng không nhìn thấy đơn cũ trên màn hình.

Đơn đã được chấp nhận có bản chốt riêng. Không cập nhật lại giá lịch sử của đơn theo giỏ hiện tại. Nếu cần thay đổi đơn, phải đi qua quy tắc thay đổi cam kết và xử lý phần tiền/hàng liên quan; đó không còn là việc khôi phục giỏ đơn thuần.

### 5.3. Rời thanh toán: cần một nhánh “chưa rõ” thực sự

Khách đóng trang ngân hàng, ứng dụng hoặc cửa sổ thanh toán là tín hiệu tương tác. Hệ thống phải đối chiếu đúng giao dịch trước khi quyết định:

| Kết quả đã đối chiếu | Xử lý nghiệp vụ | Thông tin có thể cho khách thấy |
|---|---|---|
| Thu thành công, đơn còn đáp ứng được | Tiếp tục đơn theo cam kết, không thu thêm | Đã xác nhận tiền của đơn và tiến độ đáp ứng phù hợp |
| Đã xác nhận không thu, không còn lần thử mở | Cho tiếp tục/thử lại theo điều kiện đơn và tài nguyên còn hiệu lực | Lần trước chưa thu thành công; điều kiện tiếp tục cụ thể |
| Chưa có kết quả đủ tin cậy | Giữ liên kết với giao dịch gốc, có việc đối soát và điều kiện chuyển tiếp | Đang xác minh; không thông báo “chưa trả” như sự thật đã biết |
| Đã thu nhưng cam kết hàng không còn thực hiện được | Xử lý nghĩa vụ với khoản đã nhận, theo phương án đã chốt cho khách | Không còn khả năng thực hiện; tiến độ xử lý tiền và đầu mối rõ ràng |

Không giữ hàng vô thời hạn chỉ để báo cáo trông đẹp. Nhưng khi nhả hàng, phải lưu được việc đó và không làm mất tác vụ đối soát tiền. Nếu kết quả thu đến sau lúc nhả, trạng thái “hết hạn giữ” không được dùng để bỏ qua khoản tiền thật hoặc tự lấy hàng đã giữ cho khách khác.

### 5.4. Phân biệt nhắc mua với xử lý giao dịch

Một tin nhắc giỏ hoặc ưu đãi mới không thay thế việc xử lý đơn đã tồn tại. Bản yêu cầu nếu có nhắc khách phải nêu điều kiện được gửi, phạm vi liên hệ và điều kiện ngừng; không suy quyền gửi chỉ từ dữ liệu không hoạt động. Trước khi gửi một lời mời “thanh toán lại”, cần loại hồ sơ đã trả, tiền chưa rõ, đã hủy đang hoàn hoặc có yêu cầu hậu mãi đang mở.

Nếu chính sách thử nghiệm cho thêm mã khôi phục giỏ, mã đó vẫn phải có phạm vi đủ điều kiện và thứ tự cộng ưu đãi rõ ràng. Không sửa lại phân bổ giá của đơn cũ đã chốt và không để một ý định bị gửi lặp chiếm nhiều lượt khuyến mãi.

## 6. Ví dụ hoàn chỉnh: ba điểm dừng và một giao dịch có quyền lợi cần giữ

### 6.1. Giỏ gốc và quy tắc của cửa hàng Mây

Đơn vị tiền là đồng. Giá dưới đây đã là giá dùng để tính trong tình huống; không cộng thêm khoản khác ngoài phí giao nêu rõ.

| Dòng | Hàng | Lượng | Đơn giá | Tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | Cốc xanh C, đúng biến thể | 2 | 200.000 | 400.000 |
| L2 | Bộ sạc S | 1 | 300.000 | 300.000 |
| **Tổng** | | | | **700.000** |

- Mã M70 giảm 70.000 cho tiền hàng từ 600.000 trở lên, áp dụng cho cả hai dòng; không giảm phí giao.
- Phân bổ theo tiền trước giảm: L1 nhận 40.000, L2 nhận 30.000. Hai cốc cùng điều kiện giá nên mỗi cốc nhận 20.000 giảm.
- Phí giao là 20.000 cho giỏ này. Không có ưu đãi khác.
- Giỏ chưa giữ hàng. Khi chấp nhận đơn trả trước, giữ đủ tài nguyên cho đơn trong 10 phút.
- Tiền hàng phải trả của L1 là 360.000, L2 là 270.000; tổng cần thu là **650.000**.
- Trong nhánh trả một phần được duyệt, không thu hồi ưu đãi của hàng giữ lại, không hoàn phí giao đã thực hiện; hoàn theo tiền thực trả từng đơn vị. Các nhánh dưới **độc lập**, không cộng lượng bán hoặc tiền hoàn giữa các nhánh.

### 6.2. Nhánh A — Bỏ giỏ rồi quay lại khi bộ sạc hết hàng

Khách mở giỏ G-A phiên bản 1, thấy tổng 650.000 rồi dừng. Chưa có phiên chốt, yêu cầu đặt hay khoản thu. Sau cửa sổ quan sát, giỏ được phân loại tạm thời là chưa chuyển sang chốt.

Khi khách quay lại, bộ sạc không còn khả dụng. Nếu khách chọn bỏ L2, giỏ mới chỉ có hai cốc, tiền trước giảm **400.000**, không đủ ngưỡng 600.000 của M70. Giả định phí giao hai cốc vẫn 20.000 thì tổng mới là **420.000**, không phải 380.000 và không phải tổng cũ 650.000.

Sản phẩm bàn giao cần ghi:

| Nội dung | Kết quả |
|---|---|
| Lựa chọn trước đây | G-A phiên bản 1, hai cốc và một bộ sạc; từng hiển thị 650.000 |
| Thay đổi | Bộ sạc hết hàng; khách chọn bỏ dòng; mã M70 không còn đủ điều kiện |
| Điều kiện mới | G-A phiên bản 2, hai cốc; không giảm M70; phí 20.000; tổng 420.000 |
| Quyền quyết định của khách | Xem thay đổi rồi xác nhận, sửa tiếp hoặc dừng; chưa xác nhận không được coi đồng ý mua |
| Hàng và tiền | Chưa có giữ hàng hoặc thu tiền chỉ từ việc khách quay lại |
| Phân tích hành trình | Giữ dấu vết lần dừng; nếu đi tiếp thì cập nhật mốc của hồ sơ theo quy tắc đo |

Không xóa lịch sử lần đầu để làm như chưa từng bỏ giỏ. Cũng không tính một khách đã quay lại thành cả một thất bại vĩnh viễn và một ý định mới nếu quy tắc đã nối hai lượt này về cùng hồ sơ.

### 6.3. Nhánh B — Rời bước chốt trước khi gửi đặt

Giỏ G-B còn đủ hai dòng, mở phiên chốt CH-B và thấy tổng 650.000. Khách chưa xác nhận gửi đặt, không có yêu cầu đặt được tiếp nhận. Khách rời trang để hỏi lại địa chỉ người nhận.

Theo chính sách Mây, chưa giữ hàng ở mốc này. Bản yêu cầu phải thể hiện rõ phần thiếu là xác nhận giao dịch, không báo “đơn đang chờ trả tiền”. Khi quay lại, kiểm tra lại địa chỉ/phí, lượng khả dụng và quyền dùng mã. Nếu giỏ đã đổi từ một tab khác thì không chốt từ bản cũ mà không xác minh.

Trong báo cáo, đây là hồ sơ đã mở chốt nhưng chưa có đơn được chấp nhận. Chỉ biết mốc thiếu; không được khẳng định phí giao hay thao tác nhập địa chỉ là nguyên nhân nếu chưa có dữ liệu hỗ trợ.

### 6.4. Nhánh C — Đơn được chấp nhận, khách rời thanh toán

Ở nhánh này, bộ sạc chỉ còn một chiếc; cốc đủ cho giỏ. Khách K1 và K2 cùng muốn chốt giỏ như bảng gốc. Chính sách không bán vượt hàng và chỉ khởi tạo thu sau khi giữ đủ cả giỏ.

Giả định K1 thắng giữ bộ sạc. Yêu cầu R-C của K1 được chấp nhận, sinh đơn O-C, giữ hai cốc và một bộ sạc; K2 không được hứa bộ sạc đó. K1 gửi lại R-C cùng nội dung vì mất phản hồi thì nhận lại O-C hoặc tiến độ của nó, không tạo đơn, giữ hàng hay khoản thu độc lập mới.

| Mốc | Bằng chứng | Kết quả đúng |
|---|---|---|
| Chấp nhận R-C | Đúng giỏ đã xác nhận, giữ đủ hàng | O-C lưu tổng 650.000 và phân bổ 360.000/270.000 cùng phí 20.000 |
| Khởi tạo giao dịch P-C | Giao dịch thu nối về O-C | Theo dõi 650.000, chưa coi đã thu chỉ vì có mã giao dịch |
| K1 đóng cửa sổ thanh toán | Chỉ có tín hiệu rời giao diện | Ghi không hoạt động; tiền vẫn phải xét theo P-C |
| Chưa có kết quả đủ rõ | Chưa xác minh thu hoặc không thu | Mở việc đối soát; không tạo lời khẳng định khách chưa trả |
| Có kết quả thu trước khi giữ hết hiệu lực | Đã đối chiếu đúng P-C, O-C và 650.000 | Ghi đã thu; chuyển đơn sang thực hiện theo cam kết, không thu lại |
| Bằng chứng thu được gửi lại | Cùng tác động của giao dịch gốc | Không cộng thêm 650.000 và không tạo thêm nghĩa vụ giao |

**Ngoại lệ độc lập:** giả định giữ đã được giải phóng theo quy trình hết hạn trong lúc kết quả tiền chưa rõ, rồi bộ sạc được giữ hợp lệ cho người khác. Sau đó đối soát xác nhận P-C đã thu 650.000. Cửa hàng không được lấy bộ sạc của khách khác, không được để O-C trôi vào nhóm “khách bỏ nên không xử lý”. Chính sách giả định cho ca này là không giao tách và hoàn toàn bộ khoản đã nhận nếu không còn đáp ứng được giỏ. Nghĩa vụ hoàn của O-C là **650.000**, không phải 700.000 tiền niêm yết hoặc chỉ 270.000 của bộ sạc.

Phải theo dõi riêng chấp nhận nghĩa vụ hoàn, đang thực hiện và xác nhận đã hoàn. Tin thu hoặc thao tác xử lý gửi lại không tạo thêm nghĩa vụ hoàn thứ hai; chưa có bằng chứng hoàn thành thì không báo khách đã nhận lại tiền. Việc đóng ca phân tích không được xóa hồ sơ tiền còn phải giải quyết.

### 6.5. Nhánh D — Khôi phục mua thành công rồi trả một cốc

Nhánh này không kế tiếp ngoại lệ đã hoàn toàn bộ ở trên. Giả định khách quay lại đúng O-D, tiền 650.000 đã được xác nhận trong hạn, cửa hàng giao đủ hai dòng. Khách yêu cầu trả một cốc và yêu cầu được chấp nhận theo chính sách đã nêu.

- Tiền hàng một cốc đã trả là `(400.000 − 40.000) / 2 = 180.000`.
- Khoản hoàn được duyệt là **180.000**; không hoàn phí giao trong ca này, không thu hồi mã của hàng giữ lại.
- Sau khi hoàn thành, tiền thu ròng là `650.000 − 180.000 = 470.000`.
- Đối chiếu độc lập: cốc còn giữ 180.000 + bộ sạc 270.000 + phí giao 20.000 = **470.000**.

Gửi lại cùng yêu cầu trả không được hoàn thêm. Nếu khách gửi yêu cầu mới cho cốc còn lại, kiểm tra lượng còn đủ điều kiện và phần tiền còn có thể hoàn, tính cả lượng/tiền đang dành cho tác vụ xử lý; không chặn mọi yêu cầu sau chỉ vì dòng đã có một lần hoàn.

Kết quả hành trình vẫn là đã đặt mua và đã thu thành công; có hậu mãi một phần. Không sửa giao dịch thành bỏ thanh toán để loại khỏi báo cáo chuyển đổi, và không lấy giỏ hiện tại để tính lại 180.000 của đơn đã chốt.

### 6.6. Vì sao các quyết định trên cần tách riêng?

1. **Nhận diện mốc theo bằng chứng:** giúp phân biệt một cơ hội bán còn dang dở với một khoản tiền cửa hàng thực sự phải xử lý.
2. **Giữ phiên bản và phân bổ theo dòng:** giải thích được cả tổng mới 420.000 của giỏ chưa đặt lẫn khoản hoàn 180.000 của đơn đã chốt; hai phép tính phục vụ hai hoàn cảnh khác nhau.
3. **Không lấy tương tác làm quyền sửa cam kết:** khách rời giao diện không tự cho phép hủy đơn đã thu hoặc thu lần nữa; kết quả gốc phải được tìm trước.
4. **Tách cửa sổ phân tích khỏi hạn tài nguyên:** báo cáo có thể chờ dữ liệu, còn hàng có hạn giữ riêng; nghĩa vụ với tiền vẫn cần chủ sở hữu khi hai lịch này không trùng nhau.

## 7. Tiêu chí nghiệm thu theo các điểm dừng

| Mã | Điều kiện và hành động | Kết quả cần kiểm chứng |
|---|---|---|
| AC1 | Giỏ mới tạo chưa đủ thời gian quan sát, đến lúc khóa báo cáo | Nằm ở nhóm chưa đủ cửa sổ, không bị tính như giỏ đã bỏ đủ điều kiện |
| AC2 | Khách rời giỏ chưa có đơn, sau đó quay lại cùng hồ sơ trong phạm vi nối được | Giữ lịch sử lần dừng; nối tiến trình đúng hồ sơ, không tự giữ tồn từ dấu vết giỏ cũ |
| AC3 | Giỏ nhánh A mất bộ sạc và khách chọn bỏ L2 | Tính lại ngưỡng M70; thể hiện tổng 420.000 và cần xác nhận điều kiện mới |
| AC4 | Khách rời màn hình chốt nhưng R-C đã được tiếp nhận, phản hồi bị mất | Tra R-C và trả O-C/tiến độ cũ; không suy “chưa có đơn” từ việc trang xác nhận không tải |
| AC5 | Hai khách cùng chốt bộ sạc cuối trong chính sách giữ đủ giỏ | Không tồn tại hai cam kết giữ hợp lệ cho cùng chiếc; khách không giữ được không bị khởi tạo thu theo luồng thành công |
| AC6 | K1 gửi lại R-C cùng nội dung; sau đó thử dùng R-C với số lượng khác | Lượt giống nhận kết quả cũ, không nhân tác động; lượt khác nội dung bị phát hiện xung đột và không sửa đơn gốc âm thầm |
| AC7 | Khách đã đóng cửa sổ nhưng P-C đang chưa rõ | Không ghi kết quả không thu như sự thật đã biết; có tác vụ xác minh, mã giao dịch gốc và điều kiện kết thúc |
| AC8 | Thu 650.000 được xác minh sau khi đã nhả hàng, giỏ không còn đáp ứng và áp chính sách ngoại lệ của ví dụ | Không bán vượt hàng; ghi một nghĩa vụ hoàn đủ 650.000 và theo dõi đến kết quả, không bỏ qua vì nhãn bỏ thanh toán |
| AC9 | Đơn đã giao đủ, trả một cốc ở nhánh D được duyệt và thao tác hoàn gửi lại | Chỉ hoàn 180.000 một lần cho yêu cầu đó; giữ đúng quyền của dòng còn lại và số tiền còn có thể hoàn |
| AC10 | Nhóm báo cáo có 3 kết quả tiền chưa rõ và 2 luồng xác nhận chưa thu như ví dụ 100 giỏ | Tách hai nhóm; không xuất một cột “5 khách cố ý bỏ thanh toán” hoặc cộng tỷ lệ khác mẫu số |

Mỗi tiêu chí cần kiểm tra cả phần khách được thông báo và trạng thái thực tế. Thông báo “đang xác minh” nhưng tác vụ phía sau đã tự khởi tạo lần thu mới vẫn không đạt; sửa chữ trên giao diện không thay thế quy tắc giao dịch.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Không có lượt xem tiếp theo là hủy đơn | Hủy cả đơn đã trả hoặc đang có kết quả tiền chưa rõ | Dùng dữ liệu tương tác cho phân loại quan sát; dùng bằng chứng giao dịch để quyết định đơn |
| Đếm từng lần bấm trả tiền như một khách độc lập | Phóng đại số bỏ và số đơn; khó thấy một giao dịch đã thành công | Nối lần thử về đúng ý định/đơn, giữ số lần thử như một chỉ số riêng |
| Hết cửa sổ phân tích thì nhả mọi giữ chỗ | Nhả sai hạn hợp lệ hoặc bỏ quên tiền đã phát sinh | Đặc tả riêng hạn quan sát, hạn phiên, hạn giữ và kết quả tiền |
| Giỏ cũ quay lại vẫn hưởng mọi mức giảm cũ | Ưu đãi hết hạn hoặc không đủ ngưỡng vẫn được áp; hoàn sau mua mất căn cứ | Kiểm tra điều kiện trước xác nhận mới; bảo toàn riêng bản chốt của đơn đã có |
| Coi chưa nhận thông báo tiền là chưa thu | Thu lặp hoặc nhắc thanh toán nhầm cho khách đã trả | Có nhóm chưa rõ và quy trình đối soát giao dịch gốc |
| Lấy tỷ lệ rơi sau trang phí giao để khẳng định phí cao là nguyên nhân | Đầu tư sửa sai vấn đề, che lỗi kỹ thuật hoặc thay đổi tồn | Tách sự kiện, lý do xác nhận, phản hồi khách và giả thuyết |
| Giảm lượng đặt gốc sau khi trả hàng để làm báo cáo gọn | Mất lịch sử mua và quyền trả của phần còn lại | Theo dõi lượng đặt, giao, trả và hoàn riêng theo dòng/phần lượng |
| Đưa COD vào tỷ lệ thất bại thanh toán online | Coi luồng mua hợp lệ là lỗi hoặc bỏ | Phân nhóm theo nghĩa vụ thanh toán trước khi chọn mẫu số |

## Bài thực hành

### Bài 1 — Đọc phễu có kết quả tiền chưa rõ

Một nhóm có 200 hồ sơ giỏ đã đủ cửa sổ quan sát; 130 mở chốt, 100 có đơn trả trước được chấp nhận. Trong 100 đơn: 88 đã xác nhận thu, 7 còn đang xác minh, 5 đã kết thúc luồng hiện tại với kết quả xác nhận chưa thu và không còn lần thử mở. Mỗi hồ sơ có tối đa một đơn; không có COD, chia đơn con hoặc hoàn tiền trong điểm đo này.

Hãy tính: tỷ lệ chưa tiến từ giỏ sang chốt; tỷ lệ chưa đạt chấp nhận trong nhóm đã mở chốt; tỷ lệ chưa có xác nhận thu trong nhóm đơn; tỷ trọng chưa rõ và xác nhận chưa thu. Viết hai câu báo cáo không quy tất cả cho ý định bỏ mua của khách. Nêu vì sao không cộng các tỷ lệ để kết luận tỷ lệ bỏ toàn hành trình.

### Bài 2 — Khôi phục giỏ có ưu đãi mất ngưỡng

Giỏ chưa từng được chấp nhận thành đơn gồm hai cốc, mỗi cốc 150.000, và một túi 300.000. Mã G60 giảm 60.000 cho tiền hàng từ 500.000 trở lên; áp dụng cả hai dòng, phân bổ theo giá trước giảm. Phí giao 20.000, không có khoản khác. Lúc đầu khách thấy tổng tiền rồi rời giỏ; chưa giữ hàng, chưa thu tiền.

Khi quay lại, túi hết hàng. Khách chọn bỏ túi; giá cốc và phí giao không đổi. Hãy tính tổng lúc đầu, tổng mới và phần thay đổi của ưu đãi. Nêu dữ liệu cần cho khách xác nhận và hai tác động không được thực hiện chỉ vì khách mở lại giỏ. Nếu đây là một đơn đã được chấp nhận trước đó thì vì sao không được áp cách xử lý giỏ này trực tiếp vào lịch sử đơn?

### Bài 3 — Phân loại ba nhánh rời thanh toán

Giỏ gồm L1 giá 300.000 và L2 giá 200.000, mỗi dòng một sản phẩm. Mã giảm 50.000 khi tiền hàng từ 500.000 trở lên, phân bổ theo giá trước giảm; phí giao 20.000. Cửa hàng chỉ nhận cả giỏ, chỉ khởi tạo thu sau khi giữ đủ, và nhả giữ theo quy trình hết hạn riêng. L1 là sản phẩm có đơn vị cuối. Trong nhánh không còn đáp ứng sau khi thu được xác minh muộn, chính sách là hoàn toàn bộ, không giao tách. Trong nhánh giao đủ rồi trả L1 được duyệt, không thu hồi ưu đãi dòng giữ lại và không hoàn phí giao đã thực hiện.

Xét **ba nhánh độc lập**:

- A: khách đóng cửa sổ; kết quả tiền chưa rõ; giữ hàng còn hiệu lực.
- B: giữ đã nhả, L1 đang được giữ hợp lệ cho khách khác; sau đó xác minh đã thu đủ tổng của đơn.
- C: đã xác minh thu trong hạn và giao đủ; khách được duyệt trả L1, rồi gửi lại cùng yêu cầu trả vì chưa nhận phản hồi.

Tính tổng cần thu, phân bổ giảm và số tiền phải xử lý trong B/C. Với A, nêu điều đã biết, điều chưa biết và vì sao không tự tạo lần thu mới. Viết ba tiêu chí nghiệm thu bảo vệ chiếc cuối, khoản thu và quyền hoàn từng phần.

### Bài 4 — Thiết kế bảng phân loại khi dữ liệu đến muộn

Tại điểm khóa báo cáo 10:00, năm hồ sơ sau đều đã đủ cửa sổ quan sát 30 phút và khoảng chờ dữ liệu 5 phút. Mỗi hồ sơ là một ý định riêng; không có COD, không chia đơn con. Giả định không có thay đổi khác ngoài dữ kiện trong bảng:

| Hồ sơ | Bằng chứng tại 10:00 | Thông tin bổ sung tại 10:05 |
|---|---|---|
| H1 | Giỏ có hàng, chưa mở chốt; chưa có đơn, giữ hay thu | Không có tin mới |
| H2 | Đã mở chốt, chưa gửi yêu cầu đặt; chưa có đơn, giữ hay thu | Không có tin mới |
| H3 | Đơn O3 được chấp nhận; giao dịch P3 xác nhận chưa thu, không còn lần thử mở; giữ đã hết hạn | Không có tin mới |
| H4 | Đơn O4 được chấp nhận, giữ còn hiệu lực; P4 chưa rõ; khách đóng trang | Bằng chứng hợp lệ xác nhận P4 đã thu 330.000 đồng lúc 09:58, trong hạn giữ |
| H5 | Đơn O5 đã xác nhận thu 550.000 đồng qua P5 và giao đủ; khách đã rời trang | Thông báo thu cũ được gửi lại, không có khoản tiền mới |

Hãy lập bảng cho từng hồ sơ gồm: mốc cuối có bằng chứng tại 10:00, tác vụ giao dịch còn phải làm, và cập nhật cần thực hiện tại 10:05. Đối với **ba đơn O3/O4/O5**, tính tỷ lệ đã xác nhận thu, chưa rõ và xác nhận chưa thu ở cả hai điểm báo cáo. Viết ba tiêu chí nghiệm thu để kết quả đến muộn không làm thu trùng, không làm sai phân loại lịch sử và không bị đếm thành giao dịch mới. Không suy ra lý do khách chủ động bỏ mua từ bảng này.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Chưa tiến sang chốt: `(200 − 130) / 200 = 35%`. Chưa đạt chấp nhận trong nhóm mở chốt: `(130 − 100) / 130 ≈ 23,08%`. Chưa có xác nhận thu: `12 / 100 = 12%`, gồm 7% chưa rõ và 5% xác nhận chưa thu ở luồng đã kết thúc.

Có thể báo: “Nhóm có 88 đơn đã xác nhận thu và 7 đơn đang chờ xác minh; 5 đơn còn lại đã kết thúc luồng hiện tại mà chưa thu.” “70 hồ sơ chưa mở chốt, 30 hồ sơ đã mở chốt chưa có đơn được chấp nhận; chưa đủ bằng chứng để quy toàn bộ cho quyết định chủ động bỏ mua.” Các tỷ lệ dùng 200, 130 và 100 làm mẫu số khác nhau nên không được cộng. 88/200 = 44% là tỷ lệ hồ sơ trong nhóm đã xác nhận thu tại điểm đo, không phải cơ sở để gọi mọi hồ sơ còn lại là thất bại cuối cùng.

**Bài 2.** Tiền hàng đầu tiên là `2 × 150.000 + 300.000 = 600.000`. G60 đủ ngưỡng; hai dòng đều có giá trước giảm 300.000 nên mỗi dòng nhận 30.000 giảm. Tổng đầu tiên là `600.000 − 60.000 + 20.000 = 560.000`.

Sau khi bỏ túi, tiền hàng chỉ còn 300.000, dưới ngưỡng; không áp G60. Tổng mới **320.000**, không phải 290.000 bằng cách giữ lại phần giảm cốc cũ. Cần nêu túi hết hàng, lượng còn lại, ưu đãi mất điều kiện, phí và tổng mới rồi để khách quyết định. Không tự giữ hàng từ dấu vết giỏ; không khởi tạo thu theo giá cũ hoặc mới chỉ vì khách mở lại. Nếu đã có đơn được chấp nhận, bản chốt và nghĩa vụ của đơn là căn cứ riêng; phải xử lý thay đổi cam kết/không đáp ứng và tiền liên quan, không xóa dòng rồi sửa lịch sử theo giỏ hiện tại.

**Bài 3.** Tiền hàng 500.000; L1 nhận 30.000 giảm, L2 nhận 20.000. Tiền hàng thực trả lần lượt **270.000** và **180.000**. Tổng cần thu là `270.000 + 180.000 + 20.000 = 470.000`.

- A: biết khách đã rời giao diện và hàng còn giữ; chưa biết thu thành công hay không. Tiếp tục xác minh giao dịch gốc và theo dõi hạn giữ riêng. Tạo khoản thu mới khi chưa biết lần cũ có thể làm khách trả hai lần; không được mô tả A như một thất bại đã xác minh.
- B: có tiền thực thu 470.000 nhưng không còn khả năng thực hiện giỏ theo chính sách. Không lấy L1 đã giữ cho khách khác; ghi một nghĩa vụ hoàn **470.000** và theo dõi đến xác nhận hoàn. Không hoàn 500.000 theo giá niêm yết và không chỉ hoàn 270.000 vì ca này không giao tách.
- C: hoàn L1 đúng **270.000** một lần cho yêu cầu đã được duyệt. Sau khi hoàn thành, thu ròng còn **200.000**, gồm 180.000 của L2 và 20.000 phí giao. Lượt gửi lại không nhân nghĩa vụ; còn phải giữ đúng khả năng xét yêu cầu hậu mãi sau của L2 theo chính sách.

Ba tiêu chí có thể viết: (1) Khi hai khách tranh chiếc cuối, tổng giữ hợp lệ không vượt một và gửi lại không giữ thêm. (2) Khi kết quả tiền chưa rõ, thao tác quay lại không tạo khoản thu độc lập mới; kết quả đã đối chiếu nối về giao dịch gốc. (3) Khi cùng yêu cầu trả L1 được gửi lại, tổng hoàn cho yêu cầu đó không vượt 270.000 và không làm L2 bị coi đã trả.

**Bài 4.** Bảng kết quả giữ tách trạng thái quan sát khỏi công việc giao dịch:

| Hồ sơ | Mốc cuối có bằng chứng tại 10:00 | Tác vụ đúng và cập nhật tại 10:05 |
|---|---|---|
| H1 | Có giỏ, chưa mở chốt trong cửa sổ | Chỉ phân loại chưa đi tiếp; nếu khách quay lại phải tính lại điều kiện. Không hủy một đơn chưa tồn tại hoặc coi giỏ cũ là giữ hàng |
| H2 | Đã mở chốt, chưa gửi đặt | Giữ lịch sử mốc chốt và xác nhận còn thiếu; chưa có khoản thu để đối soát theo đề. Không tự tạo đơn chờ tiền |
| H3 | Có đơn, xác nhận chưa thu và không còn lần thử mở | Nếu khách tiếp tục, kiểm tra lại khả năng đáp ứng và điều kiện theo quy tắc đơn. Giữ đã hết hạn nên không hứa tài nguyên cũ; không gán nguyên nhân cố ý bỏ mua |
| H4 | Có đơn và khoản tiền chưa rõ | Tại 10:00 có tác vụ xác minh P4, không thu mới. Tại 10:05 ghi đã thu 330.000 theo bằng chứng đúng giao dịch, thời điểm thu 09:58; tiếp tục đơn đã giữ hợp lệ và không giữ/thu lần thứ hai |
| H5 | Đã thu và giao đủ, dù không còn tương tác | Không đưa vào luồng mời thanh toán lại. Tin P5 lặp không tăng tiền thu, số đơn hoặc nghĩa vụ giao; giữ kết quả giao dịch đã xác nhận |

Tại 10:00, mẫu số là **3 đơn trả trước**, gồm 1 đã xác nhận thu, 1 chưa rõ và 1 xác nhận chưa thu: mỗi nhóm **1/3 ≈ 33,33%**. Tại 10:05, đã xác nhận thu là **2/3 ≈ 66,67%**, chưa rõ **0/3 = 0%**, xác nhận chưa thu **1/3 ≈ 33,33%**. Không đưa H1/H2 vào mẫu số tiền vì chưa có đơn cần thanh toán trong đề. Tổng tiền thu hợp lệ của O4/O5 sau cập nhật là **880.000 đồng**, không phải 1.430.000 do cộng lại tin của O5.

Ba tiêu chí nghiệm thu: (1) **Given** P4 chưa rõ và khách quay lại, **When** nhận xác nhận hợp lệ của cùng P4, **Then** cập nhật một khoản thu 330.000 và tiếp tục O4, không tạo đơn hoặc khoản thu mới. (2) **Given** báo cáo 10:00 đã lưu trạng thái chưa rõ, **When** có tin lúc 10:05 về kết quả lúc 09:58, **Then** lưu thời điểm nghiệp vụ, thời điểm biết tin và phiên bản điều chỉnh, không giả làm báo cáo cũ đã biết điều đó từ đầu. (3) **Given** P5 đã được tính thu, **When** cùng tác động được thông báo lại, **Then** tiền, đơn và nghĩa vụ giao không tăng; báo cáo nhóm vẫn dựa trên ba đơn ban đầu. Các điều kiện này bảo vệ cả giao dịch thực lẫn ý nghĩa của số liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một giỏ vừa hết cửa sổ không hoạt động chưa đủ căn cứ để giải phóng lượng giữ của một đơn liên quan?
2. Một đơn có hai lần thử thu thất bại rồi một lần thu thành công. Vì sao không nên báo ba khách bỏ thanh toán?
3. Vì sao cần giữ cả thời điểm sự kiện xảy ra và thời điểm hệ thống biết kết quả khi phân tích bỏ thanh toán?
4. Vì sao “khách đã quay lại” và “giao dịch đã được khôi phục thành công” phải là hai mốc khác nhau?
5. Việc hoàn một phần sau khi giao đủ có làm lần đặt mua ban đầu trở thành bỏ giỏ không? Các chiều báo cáo nào cần tách?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Cửa sổ tương tác không phải hợp đồng giữ tài nguyên.** Đơn có thể còn giữ hợp lệ hoặc đã có tiền chưa rõ cần xử lý. Phải xét hạn giữ, quy tắc đơn và giao dịch tiền riêng; dùng nhãn không hoạt động để nhả có thể làm mất cam kết với khách đã trả.
2. **Lần thử là con của giao dịch, không phải số khách hay số đơn.** Cần giữ lịch sử lỗi để phân tích, nhưng kết quả của đơn đã có thu thành công. Tách chỉ số lần thử khỏi kết quả theo ý định/đơn giúp không phóng đại rơi rụng và không bỏ sót một tác động thu bị gửi lại.
3. **Kết quả xảy ra trước có thể được biết sau.** Nếu chỉ dùng lúc nhận tin, hồ sơ được mô tả như chưa thu dù tiền đã phát sinh; nếu sửa lịch sử không ghi dấu điều chỉnh, báo cáo cũ mất khả năng giải thích. Hai thời điểm cùng nguồn và mã giao dịch cho phép đối soát và công bố cập nhật minh bạch.
4. **Quay lại là một hành vi, còn khôi phục thành công cần bằng chứng của mốc đã định.** Khách có thể mở lại giỏ nhưng không chấp nhận giá mới, hoặc mở đơn trong khi tiền vẫn chưa rõ. Cần xác định mốc thành công là chấp nhận đơn, thu hợp lệ hay kết quả khác; không lấy lượt mở trang để khẳng định đã mua.
5. **Không.** Lần chấp nhận đặt hàng và khoản thu đã có vẫn là sự kiện lịch sử. Tách chuyển đổi đặt hàng, kết quả thu/hoàn, đáp ứng từng phần và hậu mãi; nếu báo doanh số ròng thì áp định nghĩa chỉ số đó riêng, không xóa mốc mua để làm phễu trở thành chưa chuyển đổi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhãn bỏ giỏ, bỏ chốt hoặc bỏ thanh toán nêu rõ mốc thiếu, đơn vị phân tích và cửa sổ quan sát.
- [ ] Nhóm so sánh được nối từ giỏ đến phiên chốt và đơn; không đếm tab, lần bấm hoặc đơn con thành ý định mới ngoài quy tắc.
- [ ] Giỏ mới chưa đủ cửa sổ được tách khỏi nhóm đã theo dõi đủ; báo cáo có thời điểm khóa và cách nhận sự kiện muộn.
- [ ] Tỷ lệ từng chặng ghi đúng mẫu số; nhóm COD hoặc không cần trả trước không bị đưa vào lỗi thanh toán online.
- [ ] Tách chưa có bằng chứng thu, kết quả chưa rõ và xác nhận chưa thu; hồ sơ chưa rõ có người xử lý và điều kiện kết thúc.
- [ ] Khi khách quay lại, tra yêu cầu và đơn gốc trước; gửi lại không tạo thêm đơn, khoản thu, lượt ưu đãi hoặc giữ hàng.
- [ ] Giỏ chưa chốt được tính lại giá, ngưỡng mã, lượng khả dụng và phí; thay đổi có ý nghĩa cần khách xác nhận.
- [ ] Hạn giữ hàng tách khỏi cửa sổ phân tích; tranh đơn vị cuối không tạo hai giữ hợp lệ và tiền đến muộn không chiếm hàng của người khác.
- [ ] Bản chốt theo dòng được giữ riêng với giỏ hiện tại; hoàn một phần dựa vào lượng và tiền còn đủ điều kiện, kể cả tác vụ đang xử lý.
- [ ] Tin thu/hoàn lặp không tăng số dư; điều chỉnh báo cáo giữ được nguồn, hai thời điểm và dấu vết phiên bản thay vì xóa lịch sử.

## 8. Ghi nhớ khi đặc tả cải thiện chuyển đổi

Một hồ sơ rời hành trình cần được mô tả bằng **mốc cuối có bằng chứng**, không chỉ bằng trang cuối đã xem. Đo lường cần có đơn vị, nhóm, cửa sổ và phần chưa rõ; xử lý giao dịch cần có trạng thái hàng, tiền và cam kết theo dòng.

Khôi phục đúng không nhất thiết là cho khách bấm thanh toán nhanh hơn. Có lúc cần tính lại giỏ và hỏi khách xác nhận; có lúc cần trả về đơn cũ; có lúc cần đối soát hoặc hoàn khoản đã nhận. Cải thiện tỷ lệ chuyển đổi nhưng làm thu trùng, hứa chiếc cuối cho hai người hoặc hoàn sai tiền của dòng hàng là một kết quả nghiệp vụ không đạt.

## Tài liệu tham khảo

1. [Shopify Help Center — Recovering abandoned checkouts](https://help.shopify.com/en/manual/promoting-marketing/create-marketing/abandoned-checkouts). Tra cứu định nghĩa và giới hạn của trải nghiệm bỏ chốt cũ, nhật ký thanh toán và các điều kiện không gửi tin khôi phục. Đây là ví dụ theo nền tảng; không lấy ngưỡng thời gian hoặc khả năng liên hệ của Shopify thay cho chính sách giả định của Mây.
2. [Google Analytics — Measure ecommerce](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce). Tra cứu các mốc thêm/bỏ hàng, bắt đầu chốt, mua và hoàn cùng dữ liệu từng sản phẩm; dùng để đặt câu hỏi về ánh xạ sự kiện và phạm vi đo. Luồng đo hành vi không thay thế sổ giao dịch hoặc bằng chứng thanh toán.
3. [Stripe — Fulfill orders](https://docs.stripe.com/checkout/fulfillment). Đối chiếu lý do không chỉ dựa vào trang quay về sau thanh toán, cách theo dõi kết quả trả chậm và yêu cầu không thực hiện tác động nhiều lần cho cùng giao dịch. Dùng làm ví dụ chứng minh rời trang không đồng nghĩa chưa trả tiền, không áp nguyên cơ chế kỹ thuật cho mọi cửa hàng.
