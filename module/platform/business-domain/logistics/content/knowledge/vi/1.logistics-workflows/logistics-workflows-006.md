# Các mô hình giao tận nơi, nhận tại điểm và vận chuyển giữa các kho

> **Trọng tâm bài học:** Phân biệt kết quả bàn giao cho người nhận cuối với kết quả nhận giữ tại điểm hoặc nhận chặng liên kho. **Nguyên tắc cốt lõi:** Chỉ kết thúc công việc của đúng kiện, đúng chặng khi có bằng chứng phù hợp; không dùng một nhãn “đã giao” để đóng cả việc giữ hàng, giao cuối và đối soát COD.

## Mục tiêu học tập

- Phân biệt hình thức phục vụ người nhận với các chặng vận chuyển giữa kho trong cùng một hành trình.
- Xác định bên đang giữ kiện, bên có quyền nhận và bằng chứng hoàn tất cho từng mô hình.
- Thiết kế điều kiện chuyển từ giao tận nơi sang nhận tại điểm mà không tạo hai phân công cùng hiệu lực.
- Kiểm chứng nhật ký quét để xử lý nhận thiếu, quét trùng, sự kiện đến muộn và thiết bị mất kết nối.
- Tính số tiền khách đã trả, tiền thực bàn giao và chênh lệch COD mà không làm sai kết quả giao hàng.

Một kiện hàng đã đến địa chỉ giao, đã nằm tại điểm nhận hay đã được kho đích quét nhập là ba kết quả khác nhau. Khi phân tích nghiệp vụ, cần xác định **ai nhận, nhận để làm gì và bằng chứng nào kết thúc trách nhiệm của chặng hiện tại**, thay vì dùng chung một trạng thái “đã giao” cho mọi mô hình.

Bài học xem xét ba mô hình theo luồng hàng, chuyển giao trách nhiệm, sự kiện vận hành và tiền thu hộ. Các mã và số tiền trong ví dụ là dữ liệu giả định; quy tắc dịch vụ được nêu rõ trong từng tình huống, không phải quy định áp dụng cho mọi doanh nghiệp.

## 1. Nhận diện đúng đơn vị đang theo dõi

Trước khi chọn mô hình, cần tách các thực thể sau:

| Thực thể | Câu hỏi nó trả lời | Ví dụ trong bài |
| --- | --- | --- |
| Đơn hàng | Người mua đặt những gì, nghĩa vụ thương mại là gì? | `DH-106` gồm hai nhóm hàng |
| Kiện hàng | Đơn vị vật lý nào được quét, xếp xe và bàn giao? | `K-106-A`, `K-106-B` |
| Vận đơn | Yêu cầu vận chuyển nào quản lý các kiện và điều kiện dịch vụ? | `VD-106`, có danh sách hai kiện |
| Chặng vận chuyển | Hàng đi từ điểm nào đến điểm nào, do ai chịu trách nhiệm? | Kho nguồn → kho đích; kho đích → điểm nhận |
| Lần giao | Một lần thực hiện giao cho người nhận, có kết quả và lý do cụ thể | `LG-106-B-01` bị từ chối nhận |
| Phiên bàn giao | Bên giao chuyển các kiện nào cho bên nhận nào? | Bảng kê xe đến kho đích có hai kiện |

Quan hệ một đơn hàng với nhiều kiện không có nghĩa là hai kiện luôn được nhận cùng lúc. Một vận đơn có thể chứa nhiều kiện theo thiết kế của dịch vụ; nếu hệ thống chỉ cho một kiện mỗi vận đơn, cần thể hiện ràng buộc đó, không âm thầm áp dụng quan hệ nhiều kiện. Tương tự, lần giao cho khách không được dùng thay cho mọi lần quét hay mọi lượt bàn giao giữa hai kho.

**Mô hình phục vụ người nhận và chặng vận chuyển nội bộ là hai trục khác nhau.** Một đơn giao tận nơi vẫn có thể đi qua nhiều kho. Một đơn nhận tại điểm cũng có thể dùng cùng tuyến liên kho với đơn giao tận nơi. Vì vậy, không nên buộc một trường duy nhất nhận ba giá trị loại trừ nhau nếu điều đó làm mất thông tin về mạng vận hành.

Một cách biểu diễn phù hợp hơn:

- Cấp dịch vụ đến người nhận: `DOOR_DELIVERY` hoặc `PICKUP_POINT`.
- Cấp chặng: điểm đi, điểm đến, bên vận chuyển và mục đích bàn giao, chẳng hạn `WAREHOUSE_TRANSFER`.
- Cấp kiện: vị trí được xác nhận gần nhất, đơn vị đang giữ, tình trạng vật lý và tiến độ thực hiện.
- Cấp tài chính: số phải thu, số đã thu, số đã bàn giao tiền và số đã đối soát.

Các tên trên chỉ là ví dụ để làm rõ nghĩa. Điều quan trọng là định nghĩa nghiệp vụ, không phải tên mã trạng thái.

## 2. So sánh ba mô hình theo điểm kết thúc

| Tiêu chí | Giao tận nơi | Nhận tại điểm | Vận chuyển giữa các kho |
| --- | --- | --- | --- |
| Đích của hoạt động đang xét | Địa chỉ giao đã được chấp nhận | Điểm nhận đã được chấp nhận | Kho hoặc cơ sở vận hành đích |
| Bên nhận hàng vật lý | Người nhận hoặc người được ủy quyền hợp lệ | Nhân viên điểm nhận trước; người nhận cuối sau | Người nhận bàn giao của kho đích |
| Điều kiện hoàn tất | Bàn giao đúng kiện, đúng người theo điều kiện dịch vụ, có bằng chứng và kết quả thu tiền tương ứng | Phải tách “điểm đã nhận giữ” với “khách đã nhận hàng” | Kho đích chấp nhận số kiện và ghi nhận chênh lệch theo quy tắc |
| Bằng chứng chính | Bằng chứng giao hàng gắn với lần giao và kiện | Biên nhận tại điểm; bằng chứng khách nhận khỏi điểm | Bảng kê bàn giao, quét nhận, ghi chú thiếu/hỏng và xác nhận chấp nhận |
| Tình huống dễ nhầm | Tới đúng địa chỉ nhưng chưa giao được | Đã sẵn sàng nhận nhưng khách chưa đến | Đã đến kho đích nhưng chưa hoàn tất giao cho khách |
| Nghĩa vụ COD thường cần xác định | Ai được thu và thu tại thời điểm nào? | Điểm có quyền thu không, tiền được bàn giao cho ai? | Chặng này có thực sự được phép thu COD của khách không? |

Không nên kết luận rằng hàng tại kho hoặc điểm nhận đồng nghĩa người mua đã hoàn thành nghĩa vụ nhận hàng. Cũng không nên mặc định mọi dịch vụ nhận tại điểm đều có COD hoặc mọi tuyến liên kho đều không có nghiệp vụ tiền: cần tách phí vận chuyển, tiền thu hộ khách và các khoản tạm ứng hoặc quyết toán riêng.

## 3. Mô hình giao tận nơi

### 3.1. Luồng chuẩn và điều kiện kết thúc

Luồng khái quát gồm: chấp nhận địa chỉ → phân công tuyến → bàn giao kiện cho nhân viên giao → thực hiện lần giao → xác nhận kết quả từng kiện → xử lý COD và bằng chứng → tổng hợp kết quả vận đơn.

```mermaid
flowchart TD
    A["Kho đích giữ kiện"] --> B["Bàn giao cho nhân viên giao"]
    B --> C["Mở lần giao tại địa chỉ đã chấp nhận"]
    C --> D{"Đủ điều kiện bàn giao?"}
    D -->|Có| E["Xác nhận kiện và người nhận"]
    E --> F["Thu tiền nếu dịch vụ yêu cầu"]
    F --> G["Lưu bằng chứng giao và kết quả từng kiện"]
    D -->|Không| H["Ghi lý do và nơi tiếp tục giữ kiện"]
    H --> I["Lập lịch lại hoặc xử lý hoàn theo quy tắc"]
```

Nhân viên “đã đến” là sự kiện của lần giao, không phải bằng chứng hàng đã chuyển cho người nhận. Hệ thống phải đủ dữ liệu để trả lời: kiện nào được giao, cho ai, trong lần giao nào, số tiền đã thu là bao nhiêu và bằng chứng nào hỗ trợ kết quả đó.

### 3.2. Phạm vi nhận và các nhánh không thành công

Một lần giao có thể hoàn tất cả vận đơn, chỉ một phần kiện hoặc không kiện nào. Khả năng nhận một phần là **điều kiện dịch vụ**, không phải quyền tự quyết của nhân viên giao. Nếu hợp đồng không cho tách nhận, việc khách muốn nhận một kiện không đủ để ghi kiện đó thành công.

Các nhóm lý do cần phân biệt:

- Không liên hệ được hoặc không có người nhận tại thời điểm thực hiện.
- Địa chỉ không phục vụ được, thiếu thông tin hoặc cần xác minh thay đổi.
- Người nhận từ chối toàn bộ hoặc từ chối một phần, nếu dịch vụ có cho phép tách.
- Kiện có dấu hiệu hư hỏng, sai kiện hoặc thiếu kiện khi bàn giao.
- Chưa đáp ứng điều kiện tiền thu hộ hoặc xác nhận người nhận.

Mỗi nhóm dẫn đến hành động khác nhau: gọi lại, giữ tại bưu cục, hẹn lịch khác, chuyển điểm nhận, lập biên bản hoặc yêu cầu quyết định của chủ hàng. Trạng thái “giao thất bại” không nên tự động kích hoạt hoàn hàng trong mọi trường hợp.

### 3.3. Trách nhiệm và bằng chứng

Bàn giao cho nhân viên giao làm thay đổi người đang giữ kiện nhưng chưa chấm dứt nghĩa vụ của đơn vị vận chuyển đối với khách. Khi giao thành công, bằng chứng cần gắn tối thiểu với mã kiện, mã lần giao, thời điểm sự kiện, người thực hiện và hình thức xác nhận theo dịch vụ. Chữ ký, mã nhận hoặc ảnh là các phương án khác nhau; không khẳng định một loại bằng chứng luôn bắt buộc cho mọi dịch vụ.

Nếu ảnh hoặc xác nhận được đồng bộ muộn do mất mạng, phải phân biệt thời điểm phát sinh và thời điểm máy chủ tiếp nhận. Một bản ghi đến muộn không được tự động làm trạng thái quay lùi từ “đã giao” về “đang giao”.

## 4. Mô hình nhận tại điểm

### 4.1. Hai lần bàn giao khác mục đích

Nhận tại điểm thường gồm hai lần chuyển giao vật lý riêng:

1. Đơn vị vận chuyển bàn giao kiện cho điểm nhận để lưu giữ và phục vụ khách.
2. Điểm nhận bàn giao kiện cho người nhận cuối hoặc người được ủy quyền theo điều kiện dịch vụ.

Giữa hai lần này có khoảng thời gian lưu giữ. Cần quy định thời điểm bắt đầu tính thời hạn nhận, điều kiện gửi thông báo và cách xử lý quá hạn. “Đã gửi thông báo” không chứng minh khách đã nhận được thông báo, càng không chứng minh khách đã nhận kiện.

Một bộ trạng thái mang ý nghĩa rõ ràng có thể gồm:

| Trạng thái minh họa | Điều đã được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- |
| Đang đến điểm | Kiện được phân tuyến tới điểm | Điểm đã nhận đủ kiện |
| Điểm đã nhận giữ | Có xác nhận nhận vật lý tại điểm | Kiện đã đủ điều kiện cho khách lấy |
| Sẵn sàng nhận | Đủ điều kiện xuất cho khách theo dịch vụ | Khách đã đến, đã thanh toán hoặc đã nhận |
| Khách đã nhận | Có bằng chứng bàn giao cho người nhận hợp lệ | Tiền đã hoàn tất đối soát giữa các bên |
| Quá hạn chờ xử lý | Đã đạt điều kiện quá hạn theo chính sách | Hàng đã hoàn trả thực tế |

Các trạng thái không nhất thiết phải xuất hiện thành từng giá trị trong mọi hệ thống. Tuy nhiên, sự khác nhau về nghĩa và bằng chứng phải được giữ lại để tránh chốt nhầm SLA hoặc trách nhiệm.

### 4.2. Những quy tắc cần làm rõ

- Điểm nào được phép nhận loại hàng, kích thước và dịch vụ tương ứng?
- Khi điểm tạm đóng, đầy chỗ hoặc từ chối kiện hỏng, ai tiếp tục giữ hàng?
- Người nhận có thể ủy quyền không; điểm cần lưu dấu vết xác nhận nào?
- Có được nhận từng kiện của cùng đơn không; xử lý tiền và thời hạn từng kiện thế nào?
- Điểm thu tiền mặt hay chấp nhận phương thức khác; ai chịu trách nhiệm trước khi tiền được bàn giao?
- Khi người nhận yêu cầu chuyển điểm, phải được ai chấp thuận và kiểm soát thế nào để không xuất hai lần?

Bản thân thao tác quét mã không trả lời được toàn bộ câu hỏi trên. Quét một mã nhận phải được đối chiếu với kiện, quyền nhận, trạng thái hiện tại và kết quả đã có; một mã quét lặp không được tạo thêm lần xuất hay thêm khoản thu.

### 4.3. Ví dụ một kiện chưa được nhận

`K-204` được điểm `DN-07` nhận giữ lúc 09:00. Một sự kiện thông báo được ghi lúc 09:05 và kiện chuyển sang sẵn sàng nhận. Đến 16:00, người nhận hỏi hàng nhưng chưa đến điểm. Tại thời điểm đó:

- Vị trí đã xác nhận của kiện là `DN-07`.
- Bên giữ hàng là điểm nhận theo phân công trách nhiệm.
- Người nhận cuối chưa nhận hàng; chưa có bằng chứng xuất kiện.
- Nếu COD chỉ thu khi xuất kiện thì số tiền phải thu còn nguyên, không được ghi đã thu chỉ vì đã thông báo.

## 5. Mô hình vận chuyển giữa các kho

### 5.1. Đơn vị chấp nhận là chặng, không mặc định là đơn hàng

Vận chuyển giữa các kho có thể phục vụ gom hàng, phân vùng, trung chuyển hoặc tái bố trí tồn. Điểm kết thúc của chặng là kho đích chấp nhận các kiện theo bảng kê, không phải người mua nhận đơn hàng.

Luồng điển hình:

1. Kho nguồn xác nhận danh sách kiện đủ điều kiện xuất.
2. Lập bảng kê và bàn giao cho bên thực hiện chặng.
3. Ghi nhận các sự kiện vận chuyển có liên quan.
4. Kho đích kiểm tra, quét nhận và đối chiếu bảng kê.
5. Ghi nhận đủ, thiếu, dư, sai tuyến hoặc hư hỏng.
6. Chốt phần đã chấp nhận, mở xử lý chênh lệch và xác định bên giữ hàng tiếp theo.

Không được dùng sự kiện “xe đến kho” làm kết quả “kho nhận đủ”. Cũng không nên đóng toàn bộ bảng kê là đủ khi mới nhận một phần kiện.

### 5.2. Đối chiếu kiện dự kiến và kiện thực nhận

Giả sử bảng kê `BK-52` có `K-51`, `K-52`, `K-53`. Kho đích quét nhận `K-51`, quét lại `K-51`, nhận `K-53` bị rách bao và phát hiện `K-99` không có trong bảng kê.

| Kiện | Kết quả đối chiếu | Hướng xử lý nghiệp vụ |
| --- | --- | --- |
| `K-51` | Một kiện được nhận; có một lượt quét trùng | Giữ một xác nhận nhận hợp lệ, lưu dấu vết trùng để tra cứu |
| `K-52` | Dự kiến có nhưng chưa nhận | Mở chênh lệch thiếu, xác minh điểm giữ gần nhất |
| `K-53` | Có mặt nhưng tình trạng bất thường | Ghi tình trạng, bằng chứng và quyết định chấp nhận có ghi chú hoặc cách ly theo quy tắc |
| `K-99` | Có thực tế nhưng ngoài bảng kê | Không tự bổ sung để làm bảng kê “khớp”; mở xử lý kiện ngoài danh sách |

Tổng số lượt quét là bốn nhưng không có nghĩa bốn kiện dự kiến đã được nhận. Việc đánh giá hoàn tất phải dựa trên tập mã kiện và kết quả chấp nhận, không dựa đơn thuần số lượt quét.

### 5.3. Tiền và trách nhiệm trong chặng liên kho

Nếu kiện sẽ được thu COD ở chặng giao cuối, kho đích không được ghi số COD của khách thành “đã thu” chỉ vì đã nhập kiện. Phí tuyến, phí xử lý và việc chuyển tiền thu hộ từ một điểm khác là các nghiệp vụ tài chính có đối tượng đối soát riêng.

Khi có chênh lệch, phân biệt ba câu hỏi:

- Ai đang giữ kiện trên thực tế theo bằng chứng gần nhất?
- Chặng nào đã được bên nhận chấp nhận, với điều kiện hay ghi chú gì?
- Theo thỏa thuận dịch vụ, bên nào phải xử lý hoặc chịu khoản tổn thất sau xác minh?

Không thể suy câu trả lời cuối chỉ từ một trường “đã bàn giao”. BA cần mô tả chứng cứ và bước giải quyết, không biến vị trí quét cuối thành kết luận trách nhiệm pháp lý.

## 6. Kết hợp và chuyển đổi mô hình

Một hành trình có thể là kho nguồn → trung tâm chia chọn → kho đích → điểm nhận → người nhận cuối. Đó là nhiều chặng phục vụ mô hình nhận tại điểm, không phải năm lần giao cho khách.

Chuyển từ giao tận nơi sang nhận tại điểm là một thay đổi dịch vụ cần được kiểm soát. Ví dụ, dịch vụ cho phép người nhận yêu cầu chuyển điểm khi kiện chưa giao thành công và chủ hàng đã cho phép hình thức này. Khi đó cần lưu:

| Nhóm thông tin | Nội dung cần xác định |
| --- | --- |
| Yêu cầu | Ai yêu cầu, kiện nào, thời điểm và lý do |
| Điều kiện | Điểm hợp lệ, thời hạn phục vụ, tình trạng kiện và khả năng thu COD |
| Chấp thuận | Quyền chấp thuận theo dịch vụ, kết quả và dấu vết thay đổi |
| Vận hành | Ai lấy kiện từ người đang giữ, ai nhận tại điểm, khi nào sẵn sàng nhận |
| Tài chính | Phân bổ tiền phải thu theo kiện, phí thay đổi nếu có và bên thu |
| Đóng việc cũ | Hủy hoặc kết thúc phân công giao tận nơi còn hiệu lực để tránh giao kép |

Không thay trực tiếp địa chỉ trong lịch sử lần giao đã kết thúc. Lịch sử phải giữ được kế hoạch và kết quả ở thời điểm phát sinh; kế hoạch mới được liên kết với yêu cầu thay đổi đã được chấp nhận.

Nếu yêu cầu đổi điểm đến sau khi kiện đã giao thành công, không mở lại luồng giao thông thường chỉ vì bản tin mới đến muộn. Cần chuyển sang quy trình tra soát hoặc xử lý sau giao phù hợp, với quyền và bằng chứng rõ ràng.

## 7. Dữ liệu tối thiểu cho nhật ký vận hành

Thông tin nên đủ để dựng lại hành trình mà không đồng nhất mọi sự kiện thành một trạng thái:

| Nhóm dữ liệu | Ví dụ | Mục đích |
| --- | --- | --- |
| Định danh | Mã sự kiện, kiện, vận đơn, chặng, lần giao nếu có | Biết sự kiện tác động đến đơn vị nào |
| Loại sự kiện | Xuất kho, nhận tại điểm, khách nhận, từ chối nhận | Phân biệt hành động và ý nghĩa |
| Ngữ cảnh | Điểm thực hiện, bên giao, bên nhận, phân công đang có hiệu lực | Xác định chuỗi giữ hàng và điều kiện chuyển trạng thái |
| Thời gian | Thời điểm xảy ra và thời điểm tiếp nhận trên hệ thống | Giải thích đồng bộ muộn, không xóa lịch sử |
| Kết quả | Kiện nhận đủ, bị từ chối, nhận có ghi chú hoặc chưa xác minh | Không biến hành động quét thành thành công tự động |
| Bằng chứng | Tham chiếu biên nhận, ảnh tình trạng hoặc xác nhận người nhận | Hỗ trợ tra soát đúng sự kiện |
| Tài chính | Khoản phải thu, số đã thu, mã giao dịch, người thu, bảng kê tiền | Đối chiếu tiền độc lập với chuyển động hàng |

Nhật ký quét là bằng chứng vận hành nhưng có thể chứa lỗi. Với thiết bị mất kết nối, cần chính sách tiếp nhận sự kiện muộn và kiểm tra tính hợp lệ trong chuỗi. Với thao tác trùng, hệ thống cần nhận diện cùng một kết quả nghiệp vụ để không nhận hàng hoặc ghi thu hai lần. Với cập nhật sai thứ tự, lưu dấu vết và chuyển kiểm tra khi có mâu thuẫn, thay vì luôn lấy bản tin đến sau cùng làm đúng.

## 8. Sản phẩm mẫu: giao một phần rồi nhận phần còn lại tại điểm

### 8.1. Dữ kiện và chính sách của tình huống

Đơn `DH-106`, vận đơn `VD-106` có hai kiện. Bảng phân bổ COD đã được chủ hàng chấp nhận:

| Kiện | Nội dung quy ước | COD cần thu |
| --- | --- | ---: |
| `K-106-A` | Nhóm hàng A | 350.000 đồng |
| `K-106-B` | Nhóm hàng B | 250.000 đồng |
| Tổng | Hai kiện độc lập để giao | 600.000 đồng |

Dịch vụ trong ví dụ cho phép nhận từng kiện, cho phép chuyển kiện chưa giao sang điểm nhận sau khi yêu cầu được chấp thuận, và chỉ thu COD của kiện được nhận. Không có phí đổi hình thức. Điểm `DN-07` được phép thu COD. Tiền được ghi vào bảng kê riêng của bên thực thu; việc khách trả tiền chưa đồng nghĩa tiền đã được chuyển cho chủ hàng.

### 8.2. Nhật ký và kết quả

| Bước | Sự kiện được xác minh | Kết quả hàng | Kết quả tiền |
| --- | --- | --- | --- |
| 1 | Kho nguồn bàn giao hai kiện cho chặng liên kho | Hai kiện rời kho nguồn | Chưa thu COD của khách |
| 2 | Kho đích nhận đủ hai kiện, bảng kê chặng khớp | Chặng liên kho hoàn tất | COD còn phải thu 600.000 |
| 3 | Nhân viên giao nhận hai kiện theo phân công tận nơi | Hai kiện ở người giao | Chưa thu |
| 4 | Trong lần giao đầu, khách nhận A, từ chối B do chưa bố trí nhận được | A thành công; B chưa giao, giữ theo quy trình | Thu 350.000 cho A; B còn 250.000 |
| 5 | Yêu cầu chuyển B sang `DN-07` được chấp thuận | Đóng phân công cũ cho B, tạo kế hoạch đến điểm | Không phát sinh khoản thu mới |
| 6 | Điểm nhận B và xác nhận sẵn sàng | B đang chờ khách tại điểm | B vẫn chưa thu 250.000 |
| 7 | Khách đến nhận B, đáp ứng điều kiện nhận, trả 250.000 và có bằng chứng | B được nhận; hai kiện đều hoàn tất giao cuối | Tổng đã thu khách 600.000 |
| 8 | Đối soát hai bảng kê của người giao và điểm nhận | Không thay đổi trạng thái giao hàng | Xác nhận tiền thực bàn giao, chênh lệch nếu có |

Ở bước 4, vận đơn có kết quả giao một phần. Không được ghi toàn vận đơn thành công hoặc ghi đã thu 600.000. Ở bước 6, B đã tới điểm nhận nhưng vẫn chưa giao cho khách. Ở bước 7, kết quả giao của hai kiện đã hoàn tất nhưng đối soát tiền vẫn có thể đang mở.

### 8.3. Quyết định thiết kế và lý do

1. **Theo dõi kết quả ở cấp kiện:** nhận một phần cần giữ riêng A và B, tránh đóng sớm nghĩa vụ của kiện chưa nhận.
2. **Tách chặng liên kho khỏi giao cuối:** kho đích nhận đủ không làm mất các việc phải thực hiện với khách.
3. **Tách người giữ hàng với hình thức phục vụ:** B đổi người giữ từ người giao sang điểm nhận, nhưng mọi chuyển giao vẫn cần được xác nhận.
4. **Ghi khoản thu theo kiện và bên thực thu:** ngăn ghi thu trùng khi cùng vận đơn có cả người giao và điểm nhận.
5. **Giữ lịch sử kế hoạch cũ:** tra soát được vì sao có một lần giao tận nơi chưa nhận rồi một lần nhận tại điểm thành công.

### 8.4. Biên: đồng bộ muộn và lệch bảng kê

Giả sử bằng chứng nhận B được thiết bị điểm lưu khi mất mạng. Sau khi có mạng, sự kiện khách nhận gửi hai lần; đồng thời một bản tin “đang chuyển tới điểm” cũ mới tới máy chủ.

Kết quả mong muốn:

- Chỉ có một lần xuất B cho khách và một khoản thu 250.000 hợp lệ.
- Bản tin cũ được lưu để tra soát, không làm B quay về đang vận chuyển.
- Nếu chưa đủ bằng chứng xác định sự kiện nhận là hợp lệ, trạng thái cần được gắn cờ kiểm tra, không tự khẳng định thành công.
- Nếu bảng kê điểm chỉ bàn giao 240.000 trong khi giao dịch thu đã xác nhận 250.000, mở chênh lệch 10.000 với bên phải bàn giao theo quy tắc. Không sửa số khách đã trả thành 240.000 để làm bảng kê cân và không đảo việc khách đã nhận B.

## 9. Bộ tiêu chí nghiệm thu nghiệp vụ mẫu

Các tiêu chí sau chỉ áp dụng theo chính sách đã khai báo ở ví dụ, không thay thế thỏa thuận dịch vụ thực tế.

| Mã | Given — điều kiện | When — hành động | Then — kết quả cần kiểm chứng |
| --- | --- | --- | --- |
| `AC-01` | Bảng kê liên kho có A và B; kho đích mới xác nhận A | Người vận hành yêu cầu đóng đủ bảng kê | Không ghi “đã nhận đủ”; B còn chênh lệch chờ xử lý |
| `AC-02` | A được nhận, B chưa nhận; dịch vụ cho phép nhận một phần | Nhân viên xác nhận lần giao | A hoàn tất, B chưa hoàn tất, vận đơn thể hiện giao một phần |
| `AC-03` | B chưa giao, điểm hợp lệ, yêu cầu đổi đã được chấp thuận | Tạo kế hoạch đưa B đến điểm | Lịch sử giao cũ được giữ; không còn hai phân công xuất B cùng hiệu lực |
| `AC-04` | Điểm đã nhận B, chưa có bằng chứng khách nhận | Gửi thông báo sẵn sàng | B chờ nhận, COD B vẫn còn phải thu |
| `AC-05` | B đã xuất hợp lệ và thu 250.000 | Nhận lại bản tin của cùng giao dịch | Không xuất hoặc thu thêm lần nữa |
| `AC-06` | B đã giao hợp lệ; sự kiện vận chuyển cũ tới muộn | Tiếp nhận bản tin cũ | Không tự động hồi lùi trạng thái; lịch sử còn tra cứu được |
| `AC-07` | Khách đã trả 250.000; bảng kê tiền bàn giao 240.000 | Thực hiện đối soát | Ghi thiếu 10.000 và mở xử lý; không thay đổi kết quả nhận hàng |
| `AC-08` | Dịch vụ khác không cho nhận từng kiện | Khách chỉ muốn nhận A của vận đơn hai kiện | Không áp dụng luồng nhận một phần trong ví dụ; xử lý theo điều kiện của dịch vụ đó |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả trong vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Gán cùng trạng thái “đã giao” khi kho đích nhận, điểm nhận giữ hoặc khách nhận | Bộ phận chăm sóc khách báo hoàn tất khi kiện vẫn đang lưu giữ; trách nhiệm giao cuối bị đóng sớm | Tách kết quả chặng, kết quả nhận giữ và kết quả giao cuối; yêu cầu đúng bằng chứng cho từng kết quả |
| Lấy tên địa điểm thay cho vai trò của bên nhận bàn giao | Mặc định điểm nào cũng được xuất hàng cho khách hoặc thu COD, dù chưa có quyền theo dịch vụ | Gắn từng lần bàn giao với vai trò, phạm vi quyền và mục đích; kiểm tra quyền xuất/thu trước khi xác nhận |
| Quét một vận đơn hoặc đếm lượt quét để kết luận nhận đủ mọi kiện | Kiện thiếu bị che khuất; quét lại một kiện được tính thành kiện thứ hai | Đối chiếu tập mã kiện dự kiến với tập mã nhận hợp lệ; giữ dấu vết trùng nhưng không tăng số kiện đã nhận |
| Đánh dấu toàn bộ COD đã đối soát ngay khi ghi giao thành công | Tiền khách trả, tiền người thu bàn giao và tiền chủ hàng nhận bị nhập làm một; thiếu tiền không còn đầu mối | Lưu ba mốc cùng giao dịch và bảng kê liên kết; mở chênh lệch cho đúng bên bàn giao thay vì sửa kết quả nhận hàng |
| Tự động hoàn sau mọi lần giao không thành công | Kiện bị chuyển hoàn dù dịch vụ cho giao lại hoặc khách đã được chấp thuận nhận tại điểm | Phân nhánh theo lý do và chính sách; chỉ lập kế hoạch hoàn khi điều kiện hoàn được đáp ứng, không coi lệnh hoàn là hàng đã về |
| Sửa đè phân công cũ khi đổi hình thức giao hoặc lấy bản tin tới sau làm trạng thái đúng nhất | Không truy được nơi đang giữ kiện; có thể xuất hai lần hoặc lùi trạng thái đã nhận | Giữ lịch sử, chốt hiệu lực phân công cũ và liên kết kế hoạch mới; đối chiếu thời điểm phát sinh, mã sự kiện và bằng chứng khi tiếp nhận bản tin muộn |

## Bài thực hành

Các bài sau là bốn tình huống độc lập; không cộng gộp hàng hoặc tiền giữa các bài. Giả định chỉ các xác nhận được nêu là đã hợp lệ; dữ liệu chưa có phải được ghi là chờ xác minh, không tự suy thành thành công.

1. **Kho đích chưa nhận đủ.** Bảng kê liên kho có ba kiện `M1`, `M2`, `M3`. Xe đã tới kho; kho chỉ có xác nhận nhận hợp lệ `M1`, `M2`, không có xác nhận nhận `M3`. Chưa có bằng chứng giao cho khách của cả ba kiện. Hãy lập bảng kết quả từng kiện, kết quả đối chiếu bảng kê và thông tin cần tra soát; viết một câu cập nhật tiến độ không gây hiểu nhầm rằng khách đã nhận.
2. **Sẵn sàng không có nghĩa đã nhận.** Kiện `P1` có COD 180.000 đồng. Điểm `DN-08` đã xác nhận giữ đúng kiện và đủ điều kiện phục vụ; hệ thống gửi thông báo thành công nhưng chưa có xác nhận xuất kiện hoặc giao dịch thu. Dịch vụ chỉ thu tiền khi khách nhận. Hãy lập bản ghi gồm bên giữ hàng, trạng thái giao cuối, số còn phải thu và các điều kiện/bằng chứng cần bổ sung để xác nhận khách đã nhận.
3. **Chuyển hình thức khi còn phân công.** Kiện `N1` đang do người giao giữ theo phân công tận nơi còn hiệu lực; chưa có lần giao thành công. Người nhận đề nghị chuyển sang điểm `DN-09`. Dịch vụ cho đổi sau khi người có quyền chấp thuận; `DN-09` phục vụ loại hàng này và được thu COD 220.000 đồng của `N1`. Yêu cầu mới chưa được duyệt. Hãy tạo bảng quyết định cho ba trường hợp: chưa duyệt; đã duyệt nhưng điểm chưa nhận; điểm đã nhận và đủ điều kiện xuất. Nêu cách xử lý phân công cũ, người giữ kiện và số tiền chưa thu tại mỗi trường hợp.
4. **Đối soát không khớp.** Một vận đơn có hai kiện: A thu 120.000 đồng tại địa chỉ, B thu 80.000 đồng tại điểm. Bằng chứng giao và hai giao dịch thu đều hợp lệ. Bảng kê thực bàn giao của người giao là 120.000 đồng, của điểm là 75.000 đồng; không có phí được khấu trừ. Hãy tính tổng khách đã trả, tổng tiền đã bàn giao, chênh lệch theo bên và chênh lệch toàn vận đơn; viết một tiêu chí Given–When–Then ngăn việc biến B thành giao thất bại để cân tiền.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1 — Chỉ chốt phần có bằng chứng.** `M1`, `M2`: kho đích đã nhận theo xác nhận hợp lệ. `M3`: dự kiến trong bảng kê nhưng chưa được kho đích xác nhận nhận; chưa đủ dữ kiện kết luận mất hoặc ai đang giữ. Bảng kê nhận 2/3 kiện, còn thiếu xác nhận một kiện nên chưa được đóng “nhận đủ”. Tra soát quét xuất, bảng kê bàn giao và xác nhận của bên vận chuyển để tìm điểm giữ gần nhất của `M3`. Cập nhật phù hợp: “Kho đích đã xác nhận nhận 2/3 kiện; một kiện đang đối chiếu, chưa có xác nhận giao cho khách.” Xe đến chỉ chứng minh phương tiện đã đến, không chứng minh đủ kiện hoặc giao cuối.
2. **Bài 2 — Giữ hàng và giao cuối tách biệt.** Bên giữ `P1` là `DN-08`; trạng thái phục vụ là sẵn sàng nhận tại điểm, chưa phải khách đã nhận; COD còn phải thu 180.000 đồng, đã thu khách 0 đồng theo dữ liệu bài. Khi khách đến, phải kiểm tra đúng kiện, người nhận hoặc quyền nhận thay theo dịch vụ, việc chưa xuất trước đó, kết quả thanh toán bắt buộc và bằng chứng bàn giao gắn với `P1`. Chỉ khi các điều kiện này được xác nhận mới chốt khách nhận; thông báo thành công không thay thế bằng chứng xuất hoặc thu tiền.
3. **Bài 3 — Thay đổi có hiệu lực, không giao kép.** Bảng quyết định tối thiểu như sau:

   | Trường hợp | Phân công / kế hoạch | Người giữ và trạng thái `N1` | COD còn phải thu |
   | --- | --- | --- | ---: |
   | Yêu cầu chưa duyệt | Giữ nguyên phân công hợp lệ; yêu cầu đổi đang chờ, chưa coi kế hoạch mới có hiệu lực | Người giao vẫn giữ theo bằng chứng đã có; chưa báo sẵn sàng tại điểm | 220.000 đồng |
   | Đã duyệt, điểm chưa nhận | Ghi quyết định; chấm dứt hiệu lực nhiệm vụ giao tận nơi cho `N1` theo thời điểm thay đổi và tạo kế hoạch bàn giao đến điểm; không xóa lịch sử | Chỉ đổi bên giữ khi có bàn giao được xác nhận; nếu chưa có bằng chứng mới thì người giao vẫn là bên giữ đã biết | 220.000 đồng |
   | Điểm đã nhận, đủ điều kiện xuất | Kế hoạch chuyển đến điểm có kết quả; không phục hồi nhiệm vụ giao tận nơi cũ | `DN-09` giữ, `N1` sẵn sàng nhận; khách chưa nhận theo dữ liệu đề | 220.000 đồng |

   BA còn cần quy định thông báo thay đổi cho người giao và điểm, thời điểm cắt hiệu lực, bằng chứng giao–nhận, xử lý nếu điểm từ chối và đối chiếu trước khi xuất. Tiền không giảm chỉ vì đã duyệt đổi điểm hoặc đã nhận giữ.
4. **Bài 4 — Mở thiếu tiền đúng bên.** Khách đã trả `120.000 + 80.000 = 200.000` đồng. Thực bàn giao `120.000 + 75.000 = 195.000` đồng. Người giao chênh lệch `120.000 − 120.000 = 0`; điểm thiếu `80.000 − 75.000 = 5.000` đồng; toàn vận đơn thiếu 5.000 đồng. Tiêu chí: **Given** A và B có bằng chứng nhận và thu hợp lệ, không có phí khấu trừ; **When** đối chiếu bảng kê điểm chỉ ghi 75.000 đồng cho khoản thu 80.000 đồng; **Then** mở chênh lệch thiếu 5.000 đồng với điểm, giữ giao dịch thu và kết quả giao B, đồng thời lưu bằng chứng xử lý. Đảo giao B không tạo ra khoản tiền còn thiếu mà chỉ làm sai lịch sử hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giao tận nơi và vận chuyển giữa kho không nên là hai giá trị loại trừ nhau trong cùng một trường phân loại hành trình?
2. Sự kiện “điểm đã nhận giữ” khác bằng chứng “khách đã nhận” ở chủ thể và nghĩa vụ còn mở nào?
3. Tại sao một vận đơn hai kiện không thể mặc định hoàn tất khi mới có một kiện được nhận hợp lệ?
4. Nếu thiết bị điểm gửi lại cùng một bản tin nhận hàng sau khi có mạng, cần ngăn những kết quả nghiệp vụ nào bị nhân đôi?
5. Sự kiện “đang chuyển tới điểm” phát sinh trước nhưng đến máy chủ sau sự kiện khách nhận hợp lệ có tự động làm lùi trạng thái không? Cần giữ thông tin nào để giải thích?
6. Khách đã nhận và trả đủ COD có đủ để khẳng định chủ hàng đã nhận đủ tiền không? Vì sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Câu 1.** Giao tận nơi là hình thức phục vụ người nhận cuối, còn liên kho là một chặng mạng vận hành. Cùng một kiện có thể dùng cả hai, nên cần mô hình hóa trên hai cấp hoặc hai trục; ép chọn một sẽ làm mất thông tin hành trình.
2. **Câu 2.** Điểm nhận giữ là bên vận hành nhận kiện để lưu giữ và phục vụ tiếp; khách nhận là bàn giao cho người nhận cuối hợp lệ. Sau bước nhận giữ vẫn còn nghĩa vụ bảo quản, xác thực quyền nhận, xuất hàng và thu tiền theo dịch vụ; biên nhận tại điểm không tự đóng các việc đó.
3. **Câu 3.** Bằng chứng đang chỉ bao phủ một kiện. Kiện còn lại có kết quả riêng; nếu dịch vụ cho nhận một phần, tổng hợp vận đơn phải thể hiện phần đã nhận và phần còn mở, không suy rộng kết quả của kiện thứ nhất.
4. **Câu 4.** Không tạo lần xuất thứ hai, tăng số kiện giao, tạo giao dịch thu hoặc khoản phải bàn giao lần nữa cho cùng kết quả đã được xác nhận. Vẫn lưu dấu vết bản tin lặp để tra soát; chống trùng không có nghĩa xóa lịch sử.
5. **Câu 5.** Không tự động lùi chỉ theo thứ tự máy chủ nhận bản tin. Cần giữ thời điểm xảy ra, thời điểm tiếp nhận, mã kiện, mã sự kiện, chặng/phân công và bằng chứng để đặt bản tin vào đúng ngữ cảnh. Nếu có mâu thuẫn thực chất, mở kiểm tra thay vì tùy ý tin một bản tin.
6. **Câu 6.** Chưa đủ. Khách trả cho người thu, người thu bàn giao tiền và chủ hàng nhận tiền là ba kết quả khác nhau. Chỉ đối chiếu chứng từ và khoản tiền thực chuyển mới xác định nghĩa vụ tài chính đã hoàn tất; thiếu tiền không được che bằng cách sửa kết quả giao.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được hình thức phục vụ người nhận với chặng vận chuyển liên kho trong cùng một hành trình.
- [ ] Mỗi kiện có liên kết đúng đơn hàng, vận đơn, chặng và lần giao nếu áp dụng; không dùng mã quét thay cho tất cả các đối tượng.
- [ ] Mỗi kết quả kho nhận, điểm nhận giữ và khách nhận có định nghĩa cùng bằng chứng riêng.
- [ ] Kết quả nhận đủ được đối chiếu theo mã kiện dự kiến và mã kiện nhận hợp lệ, không chỉ theo số lượt quét.
- [ ] Quy tắc nhận một phần và cách phân bổ COD được xác nhận theo dịch vụ trước khi tổng hợp vận đơn.
- [ ] Chuyển hình thức giao có người chấp thuận, thời điểm hiệu lực và cách kết thúc phân công cũ mà vẫn giữ lịch sử.
- [ ] Có nhánh xử lý điểm từ chối, thiếu/hỏng kiện hoặc khách chưa đến; không coi yêu cầu hoàn là hàng đã hoàn thực tế.
- [ ] Kiểm thử gửi trùng và đồng bộ muộn không tạo xuất/thu hai lần hoặc tự động lùi kết quả đã có bằng chứng.
- [ ] Tiền phải thu, tiền đã thu, tiền thực bàn giao và tiền đã đối soát được theo dõi tách biệt, liên kết được với bảng kê.
- [ ] Chênh lệch COD có số tiền, bên cần xử lý và chứng từ; kết quả nhận hàng không bị sửa để làm cân tiền.

## Ghi nhớ

Ba mô hình chỉ được phân biệt chính xác khi biết **đơn vị hàng đang xét, bên nhận của lần bàn giao và điều kiện hoàn tất**. Giao tận nơi kết thúc bằng bàn giao cho người nhận theo dịch vụ; nhận tại điểm phải đi qua bước giữ hàng và xuất cho khách; vận chuyển liên kho kết thúc trách nhiệm chặng theo xác nhận của kho đích.

Dù kết hợp mô hình nào, nhật ký quét, bằng chứng giao và bảng kê COD cần liên kết được nhưng không được thay thế cho nhau. Phân tích tốt giúp không giao kép, không ghi thu trùng, không đóng sớm kiện chưa nhận và không dùng một cập nhật đến muộn để xóa kết quả đã được chứng minh.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ đối chiếu khái niệm và mô hình dịch vụ; không biến chính sách của một hãng hoặc một thị trường thành quy tắc COD chung cho ví dụ học tập.

1. [GS1 — EPCIS and CBV Implementation Guideline, Release 2.0](https://ref.gs1.org/guidelines/epcis-cbv/): tra cứu cách mô tả bước nghiệp vụ, vị trí, thời điểm phát sinh và thời điểm ghi nhận khi theo dõi sự kiện xuất/nhận qua các cơ sở.
2. [UPS Ireland — UPS InfoNotice](https://www.ups.com/ie/en/support/tracking-support/where-is-my-package/how-to-use-infonotice): tham khảo một quy trình chuyển từ giao tại địa chỉ sang chờ khách lấy ở Access Point, kiểm tra trạng thái sẵn sàng và yêu cầu nhận hàng của chính dịch vụ đó.
3. [DHL Express — On Demand Delivery tại Việt Nam](https://ondemand.dhl.com/on-demand-delivery.xhtml?ctrycode=VN): đối chiếu các lựa chọn giao và nhận tại Service Point/Locker, nhận thay và thay đổi địa chỉ; phạm vi lựa chọn phụ thuộc dịch vụ và thị trường.
