# Bàn giao chứng từ và hoàn tất xác nhận nhận hàng của đối tác

> **Trọng tâm bài học:** Chốt đối tác đã nhận những kiện nào, theo phiên bản chứng từ nào và còn bảo lưu gì tại cửa kho. **Nguyên tắc cốt lõi:** Chỉ kết luận nhận hàng trên phạm vi có bằng chứng và người xác nhận đủ quyền; gửi tệp thành công, chữ ký chung hoặc tổng số kiện bằng nhau đều không tự chứng minh đã nhận đủ hàng.

## Mục tiêu học tập

- Xác định bộ chứng từ cần bàn giao và phạm vi kiện hàng mà từng chứng từ đại diện.
- Phân biệt nhận thông điệp, chấp nhận chứng từ, nhận giữ hàng và quyền đưa hàng đi tiếp.
- Thiết kế quy tắc hoàn tất xác nhận cho nhận một phần, nhận có bảo lưu và bàn giao bổ sung.
- Kiểm chứng kết quả bằng nhật ký quét mã, phiên bản bảng kê và người xác nhận khi quét trùng, cập nhật sai thứ tự hoặc mất kết nối.
- Tính COD kỳ vọng theo phạm vi thực nhận và tách nó khỏi tiền thực thu, thực nộp ở giai đoạn giao cuối.

## 1. Một chữ “đã nhận” chưa đủ để kết thúc xuất kho

Cuối ca xuất kho, kho gửi bảng kê sáu kiện cho đối tác vận chuyển. Hộp thư báo gửi thành công, tài xế ký trên màn hình và nhân viên kho đóng chuyến. Đến khi đối soát, đối tác chỉ thừa nhận bốn kiện. Một kiện chưa từng ra khỏi khu tập kết; một kiện bị từ chối do tình trạng bao bì. Nếu hệ thống đã chuyển cả sáu kiện sang “đối tác đã nhận”, chữ ký có tồn tại nhưng kết luận nghiệp vụ vẫn sai.

Bài học này tập trung vào điểm kết thúc bàn giao tại kho: **đối tác nào đã xác nhận nhận những kiện nào, theo bộ chứng từ nào, có bảo lưu gì và ai còn phải xử lý phần còn lại**. Đây không phải bằng chứng giao thành công cho người mua cuối cùng, cũng không phải bằng chứng đã thu tiền COD.

Trong phạm vi phân tích nghiệp vụ logistics, cần biến việc “gửi giấy tờ và xin ký nhận” thành một thỏa thuận có thể kiểm tra ở cấp kiện. Tác động của công nghệ chỉ được xét khi giúp kho và đối tác nhận đúng hàng, xử lý ngoại lệ, giữ bằng chứng và đối soát trách nhiệm.

Các mã, thời điểm, số tiền và quy tắc xử lý trong bài đều là **tình huống giả định phục vụ học tập**. Không xem chúng là quy trình bắt buộc của mọi doanh nghiệp hay yêu cầu pháp lý áp dụng chung.

## 2. Chốt đúng đối tượng trước khi chốt trách nhiệm

Một đơn hàng không đồng nghĩa một kiện; một lần ký nhận cũng không tự động bao phủ toàn bộ vận đơn.

| Đối tượng | Ý nghĩa trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Nhu cầu mua/bán hoặc yêu cầu thực hiện dịch vụ gốc | Toàn bộ hàng của đơn đã rời kho khi một kiện được nhận |
| Kiện hàng | Đơn vị vật lý có mã nhận diện được quét và bàn giao | Mọi kiện cùng đơn hoặc cùng vận đơn cũng đã được nhận |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết hàng với yêu cầu giao nhận | Một trạng thái chung đủ mô tả khác biệt của từng kiện |
| Lượt bàn giao tại kho | Một lần hai bên kiểm đếm và chuyển trách nhiệm giữ hàng theo phạm vi xác định | Đây là một lần giao cho người nhận cuối cùng |
| Lần giao | Một lần thực hiện giao cho người nhận cuối cùng theo quy tắc dịch vụ | Chữ ký nhận tại cửa kho chứng minh lần giao đã thành công |
| Bảng kê bàn giao | Danh sách có phiên bản mô tả phạm vi dự kiến và kết quả bàn giao | Mọi dòng được in ra đều đã được đối tác chấp nhận |

Cần giữ đường nối từ từng kiện đến vận đơn và đơn hàng để tổng hợp, nhưng quyết định nhận hoặc từ chối trong tình huống này nằm ở **cấp kiện**. Nếu một vận đơn có hai kiện và đối tác mới nhận một kiện, trạng thái tổng hợp phải thể hiện chưa nhận đủ thay vì xóa mất khác biệt đó.

Cũng phải xác định đối tác nhận với tư cách nào. Một tài xế nhận hàng thay hãng vận chuyển khác với một nhân viên chỉ nhận phong bì chứng từ. Người có quyền xác nhận số kiện chưa chắc có quyền chấp thuận thay đổi khoản COD hoặc điều kiện dịch vụ. Quy tắc ủy quyền cần được doanh nghiệp và đối tác thống nhất trước khi dùng chữ ký để kết thúc tác vụ.

## 3. Bốn kết luận phải được lưu riêng

### 3.1. Thông điệp đã đến nơi

Máy chủ trả thành công, email không bị trả lại hoặc tệp đã được tải lên chỉ cho biết một bước trao đổi thông tin đã xảy ra. Những tín hiệu này không nói rằng người có trách nhiệm đã kiểm tra nội dung, đồng ý danh sách hay nhận hàng thực tế.

Trạng thái phù hợp là “đã gửi” hoặc “đã nhận kỹ thuật”, không phải “đã nhận đủ hàng”. Khi kết nối thất bại sau khi bên nhận đã xử lý, việc gửi lại cũng không được tạo thêm một lượt nhận hàng.

### 3.2. Bộ chứng từ đã được tiếp nhận và kiểm tra

Bên nhận xác nhận đã mở đúng phiên bản, đối chiếu các trường cần thiết và nêu rõ chứng từ nào hợp lệ, thiếu hoặc cần sửa. Có thể họ đã nhận tệp nhưng chưa chấp nhận nội dung. Có thể họ chấp nhận bảng kê nhưng vẫn chờ chỉ dẫn giao hàng bổ sung.

### 3.3. Hàng thực tế đã được nhận theo phạm vi cụ thể

Đây là kết luận về quyền giữ hàng và trách nhiệm vận hành: mã kiện nào được nhận, ở đâu, bởi vai trò nào, vào thời điểm nào, với tình trạng nào. Một kiện bị từ chối phải có nơi giữ và người xử lý tiếp; không được biến mất khỏi hệ thống vì có chữ ký chung cho chuyến.

### 3.4. Hàng được phép đi tiếp và hồ sơ đã đủ để đóng tác vụ

Đối tác có thể đã nhận giữ kiện nhưng chưa được đưa kiện lên tuyến vì thiếu thông tin giao. Do đó, “đã nhận giữ” khác với “được phép vận chuyển tiếp”. Tương tự, một lượt bàn giao được kết thúc với kết quả nhận một phần không đồng nghĩa toàn bộ kế hoạch xuất kho đã hoàn thành.

| Chiều trạng thái | Ví dụ giá trị | Câu hỏi cần trả lời |
|---|---|---|
| Trao đổi thông tin | Chờ gửi, đã gửi, nhận kỹ thuật, lỗi | Gói thông tin có đến được bên nhận không? |
| Chấp nhận chứng từ | Chờ kiểm tra, cần bổ sung, chấp nhận | Bên nhận đã đồng ý nội dung nào? |
| Quyền giữ hàng từng kiện | Kho giữ, đối tác nhận, đang tranh chấp | Ai thực tế đang chịu trách nhiệm giữ kiện? |
| Quyền đi tiếp | Được đi, tạm giữ, chờ quyết định | Có được đưa kiện vào công đoạn vận chuyển kế tiếp không? |
| Tiền COD | Kỳ vọng phải thu, đã thu, đã nộp, đang lệch | Đây mới là nghĩa vụ thu hay đã có dòng tiền thực tế? |

Không cần biến mọi chiều thành một màn hình riêng. Nhưng dữ liệu và quy tắc phải phân biệt được chúng. Một nhãn “thành công” duy nhất thường che khuất chính ngoại lệ mà kho cần nhìn thấy.

## 4. Bộ chứng từ: mỗi loại phải có mục đích và phạm vi

BA không bắt đầu bằng yêu cầu “đính kèm tất cả giấy tờ”. Hãy hỏi bên nhận dùng từng tài liệu để làm gì và điều gì xảy ra nếu thiếu tài liệu đó.

| Thành phần minh họa | Mục đích vận hành | Phạm vi và điểm cần đối chiếu |
|---|---|---|
| Bảng kê bàn giao có phiên bản | Chốt danh sách dự kiến, nhận, từ chối và chưa xác nhận | Mã lượt bàn giao, mã kiện, liên kết vận đơn, số lượng, ngoại lệ |
| Thông tin vận đơn/nhãn kiện | Nhận diện dịch vụ và đích giao của từng kiện | Mã của kho và mã của đối tác phải nối được với nhau |
| Chỉ dẫn dịch vụ | Thông tin giao, điều kiện xử lý, hướng dẫn liên hệ cần thiết | Không dùng một tệp chung không chỉ rõ áp dụng cho kiện nào |
| Bảng kê COD kỳ vọng | Truyền nghĩa vụ thu cho đúng hàng được nhận | Đơn vị tiền, số tiền từng kiện hoặc quy tắc phân bổ được thỏa thuận |
| Biên bản tình trạng/bảo lưu | Ghi nhận bất thường khi chuyển trách nhiệm | Kiện nào, mô tả quan sát, ảnh liên quan, hai bên có đồng thuận không |
| Xác nhận nhận hàng của đối tác | Bằng chứng đối tác chấp nhận phạm vi thực nhận | Người xác nhận, tư cách, phiên bản bảng kê, thời gian, phạm vi chữ ký |
| Phiếu bổ sung/điều chỉnh | Sửa thông tin sau khi đã có xác nhận | Tham chiếu hồ sơ gốc và nội dung thay đổi, không xóa lịch sử |

Bảng kê đóng bao và bảng kê kiện không thể thay thế nhau nếu hai bên chưa thống nhất đơn vị nhận. Nếu đối tác chỉ nhận một bao niêm phong mà không kiểm đếm kiện bên trong, hệ thống phải ghi nhận **nhận theo bao, tình trạng niêm phong và giới hạn kiểm đếm**. Không được tự suy ra họ đã xác nhận từng kiện bên trong. Tình huống xuyên suốt dưới đây giả định hai bên nhận và xác nhận ở cấp kiện.

### 4.1. Một hồ sơ xác nhận tối thiểu cần trả lời được gì?

1. Lượt bàn giao và điểm bàn giao nào đang được xác nhận?
2. Bên giao, bên nhận, người thực hiện và căn cứ cho phép họ xác nhận là gì?
3. Bảng kê nào, phiên bản nào và những tệp nào thuộc gói hồ sơ đó?
4. Danh sách kiện thực nhận là gì? Danh sách từ chối và chưa xác nhận là gì?
5. Các ngoại lệ áp dụng cho kiện nào và ảnh hưởng tới quyền giữ hoặc quyền đi tiếp ra sao?
6. Sự việc xảy ra lúc nào, hệ thống nhận dữ liệu lúc nào và xác minh lúc nào?
7. Ai còn phải làm gì để khép phần ngoại lệ?

Một chữ ký trên trang cuối chỉ hữu ích khi có thể nối chắc chắn về các câu trả lời trên. Việc kiểm tra hiệu lực pháp lý hoặc yêu cầu lưu trữ chứng từ cụ thể phải được xác nhận với bộ phận phụ trách và thỏa thuận dịch vụ; bài này chỉ mô hình hóa bằng chứng nghiệp vụ.

### 4.2. Quản lý phiên bản không phải chỉ đổi tên tệp

Giả sử bảng kê `BG-01/v1` đã được hai bên xác nhận. Sau đó phát hiện thiếu ghi chú giao hàng của một kiện. Không ghi đè tệp gốc bằng nội dung mới nhưng giữ nguyên nhãn `v1`. Cần giữ ảnh chụp nội dung đã được chấp nhận và tạo bản bổ sung tham chiếu nó.

Có thể dùng mã gói hồ sơ hoặc dấu kiểm tra nội dung để phân biệt tệp; mục đích là tránh hai bên ký hai bản khác nhau mà đều gọi là “bản cuối”. Giá trị kiểm tra tệp chỉ chứng minh sự trùng khớp nội dung được đối chiếu, không tự chứng minh người ký có thẩm quyền hay hàng đã được nhận thực tế.

## 5. Sản phẩm mẫu: sáu kiện, hai lượt bàn giao

Kho `KHO-A` chuẩn bị giao cho đối tác `VC-B`. Chuyến dự kiến `CX-17` có sáu kiện. Các số tiền đều là VND; ví dụ giả định hợp đồng cho phép phân bổ COD đến từng kiện và thu theo phần được giao. Với doanh nghiệp khác, phải xác định lại quy tắc này trước khi dùng.

| Đơn hàng | Vận đơn | Kiện | COD kỳ vọng của kiện | Kết quả tại lượt đầu |
|---|---|---|---:|---|
| DH-A | VD-A1 | K01 | 600.000 | Đối tác nhận |
| DH-A | VD-A1 | K02 | 400.000 | Đối tác nhận |
| DH-B | VD-B1 | K03 | 300.000 | Nhận giữ, tạm dừng đi tiếp do thiếu chỉ dẫn |
| DH-B | VD-B1 | K04 | 200.000 | Chưa có mặt tại cửa xuất |
| DH-C | VD-C1 | K05 | 0 | Đối tác nhận |
| DH-D | VD-D1 | K06 | 0 | Đối tác từ chối vì bao bì không đạt điều kiện nhận đã thỏa thuận |
| **Tổng dự kiến** | | **6 kiện** | **1.500.000** | |

Bảng kê dự kiến `BG-01/v1` chứa sáu kiện. Lượt bàn giao thứ nhất là `BG-01`; lượt bổ sung sau đó sẽ có mã khác. Đối tác nhận giữ không đồng nghĩa người mua đã nhận hay đã trả tiền.

### 5.1. Diễn biến của lượt BG-01

| Thời điểm giả định | Sự kiện và bằng chứng | Kết luận được phép ghi nhận |
|---|---|---|
| 08:00 | Kho khóa danh sách dự kiến `BG-01/v1` gồm sáu kiện | Có phạm vi dự kiến, chưa chuyển trách nhiệm |
| 08:10 | Kho gửi gói chứng từ cho VC-B | Đã gửi chứng từ |
| 08:11 | Cổng đối tác trả mã nhận gói hồ sơ | Nhận kỹ thuật, chưa xác nhận hàng |
| 08:20 | Hai bên đối chiếu tại cửa xuất | Có bốn kiện được nhận, một kiện vắng, một kiện bị từ chối |
| 08:25 | Người được VC-B ủy quyền xác nhận danh sách thực nhận và bảo lưu | VC-B giữ K01, K02, K03, K05; K03 chưa được đi tiếp |
| 08:40 | Kho phát hành `BS-01/v1` bổ sung chỉ dẫn cho K03 | Đã gửi phần sửa, chưa được coi là đối tác đã chấp nhận |
| 08:45 | VC-B xác nhận chấp nhận `BS-01/v1` | Đủ chứng từ cho bốn kiện đã nhận; K03 hết chặn do thiếu chỉ dẫn |
| 09:05 | Hai bên lập `BG-02/v1`, bàn giao riêng K04 | K04 chuyển sang VC-B theo lượt mới |

Việc bổ sung lúc 08:40 không thay đổi sự thật K03 đã được nhận giữ từ 08:25. Nó giải quyết một điều kiện vận hành còn mở. Nếu đối tác không chấp thuận nhận giữ khi thiếu chỉ dẫn thì phải dùng quy tắc khác: K03 vẫn ở kho, không được mô hình hóa theo cách của ví dụ này.

### 5.2. Phạm vi xác nhận phải được viết tường minh

```text
Lượt: BG-01
Tham chiếu: BG-01/v1
Đơn vị kiểm đếm: kiện
Được đối tác nhận: K01, K02, K03, K05
Từ chối: K06 — bao bì không đạt điều kiện nhận
Chưa xác nhận nhận: K04 — chưa có mặt tại cửa xuất
Bảo lưu K03: đối tác nhận giữ; không đưa vào tuyến trước khi chấp nhận chỉ dẫn bổ sung
Kho tiếp tục giữ: K04, K06
COD kỳ vọng gắn với hàng thực nhận: 1.300.000 VND
Tiền COD thực thu tại lượt này: không phát sinh trong tình huống
```

Phải phân biệt “K04 chưa có mặt” với “VC-B làm thiếu K04”. Sự kiện đầu chỉ cho biết chưa có bằng chứng chuyển kiện đó cho đối tác. Nếu có tranh chấp, mở hồ sơ xác minh thay vì tự động quy lỗi cho một bên.

Khi `BG-02` nhận thêm K04, lượng hàng đối tác đã nhận theo hai lượt là **năm mã kiện duy nhất**, COD kỳ vọng tương ứng là 1.500.000 VND. K06 vẫn do kho giữ. Không cộng lại cả danh sách sáu kiện của BG-01 rồi thêm một kiện của BG-02 thành bảy.

### 5.3. Bộ quy tắc và tiêu chí nghiệm thu của sản phẩm mẫu

Sản phẩm BA của ca này gồm bảng đầu vào ở mục 5, diễn biến và xác nhận phạm vi ở trên, cùng bộ quy tắc chốt sau. Người thực hiện có thể dùng chúng để xác định kết quả mà không phải tự đoán ý nghĩa của chữ ký.

| Quy tắc | Điều kiện | Quyết định và việc tiếp theo |
|---|---|---|
| Q1 | VC-B chỉ trả mã nhận gói chứng từ | Chỉ cập nhật nhận kỹ thuật, không chuyển quyền giữ kiện |
| Q2 | Người đủ quyền xác nhận đúng BG-01/v1 với K01, K02, K03, K05 | Ghi nhận bốn kiện do VC-B giữ; K03 có chặn đi tiếp; K04 chưa xác nhận và K06 từ chối vẫn thuộc phần kho xử lý |
| Q3 | Kho gửi BS-01/v1 nhưng chưa có chấp nhận của VC-B | Giữ chặn K03, việc bổ sung còn mở dù tệp gửi thành công |
| Q4 | VC-B chấp nhận bổ sung đúng K03 | Khép điều kiện thiếu chỉ dẫn của K03, không sửa danh sách hoặc thời điểm nhận gốc |
| Q5 | K04 được nhận ở BG-02/v1 | Cộng K04 một lần vào tập đã nhận của CX-17, giữ nguyên dấu vết chưa xác nhận của BG-01 |

**AC-01 — nhận một phần:** Given BG-01/v1 dự kiến sáu kiện và người ký có thẩm quyền; When VC-B xác nhận bốn kiện theo Q2; Then hồ sơ hiển thị 4 nhận, 1 từ chối, 1 chưa xác nhận, COD kỳ vọng 1.300.000 VND, và không kết luận CX-17 đã nhận đủ.

**AC-02 — khép bảo lưu:** Given K03 do VC-B giữ nhưng bị chặn và BS-01/v1 mới chỉ được gửi; When người có quyền của VC-B chấp nhận đúng bản bổ sung; Then chỉ chặn thiếu chỉ dẫn của K03 được gỡ, lưu người/thời điểm chấp nhận, không biến K04 hay K06 thành đã nhận.

**AC-03 — bổ sung và chống tính trùng:** Given BG-01 đã có bốn kiện nhận; When BG-02/v1 xác nhận K04 rồi cùng bản xác nhận được gửi lại; Then tổng qua hai lượt vẫn là năm mã kiện duy nhất, COD kỳ vọng 1.500.000 VND, K06 tiếp tục có việc xử lý ở kho.

Ba lựa chọn thiết kế cần giải thích với kho và đối tác:

1. **Chốt ở cấp kiện thay vì cả vận đơn:** VD-B1 có K03 được nhận giữ và K04 còn ở kho. Một trạng thái vận đơn duy nhất sẽ che mất bên đang giữ từng kiện.
2. **Tách quyền giữ và quyền đi tiếp:** K03 đã chuyển trách nhiệm giữ nhưng thiếu chỉ dẫn. Tách hai chiều giúp điều phối chặn đúng kiện mà không làm sai lịch sử nhận hàng.
3. **Giữ bản gốc và tạo bổ sung/lượt mới:** BS-01 giải quyết thiếu chỉ dẫn, BG-02 chuyển trách nhiệm K04 ở thời điểm khác. Không ghi đè BG-01 giúp đối soát ai nhận gì tại mỗi lần bàn giao.

Nhánh biên cần thống nhất trước: nếu VC-B **không đồng ý nhận giữ khi thiếu chỉ dẫn**, K03 không thuộc tập nhận của BG-01. Khi đó chỉ K01, K02, K05 được nhận, COD kỳ vọng của phần nhận là 1.000.000 VND; K03 ở kho chờ xử lý, không được ghi nhận giữ rồi tự suy ra quyền đi tiếp. Đây là phương án độc lập theo thỏa thuận khác, không cộng với kết quả chính của ca mẫu.

## 6. Từ dữ liệu đối chiếu đến kết luận bàn giao

### 6.1. Chia tập hàng trước khi tính tỷ lệ

Với một lượt, gọi:

- `P`: tập kiện dự kiến trên phiên bản bảng kê được đối chiếu.
- `A`: tập kiện hai bên thống nhất đối tác đã nhận.
- `R`: tập kiện bị từ chối trong lượt đó.
- `U`: tập kiện còn chưa xác nhận, ví dụ chưa xuất hiện hoặc bằng chứng đang mâu thuẫn.

Trong ví dụ BG-01, sau khi phân loại đầy đủ:

```text
P = {K01, K02, K03, K04, K05, K06}
A = {K01, K02, K03, K05}
R = {K06}
U = {K04}

A, R, U không chồng nhau.
A hợp R hợp U = P.
COD kỳ vọng(A) = 600.000 + 400.000 + 300.000 + 0 = 1.300.000 VND.
```

Đây là bất biến của mô hình minh họa sau khi kết thúc kiểm đếm, không phải công thức để ép mọi dữ liệu thực tế vào một kết quả. Nếu một kiện nằm ngoài `P` xuất hiện, phải ghi nhận là **kiện ngoài bảng kê** và quyết định bổ sung phạm vi hoặc tách lượt. Không âm thầm đưa kiện đó vào `A` rồi vẫn giữ nguyên phạm vi chứng từ đã ký.

Nếu hai bên đang tranh chấp một kiện, chưa được đưa kiện vào `A` chỉ để cân số. Giữ hồ sơ đang xác minh, ghi nhận lời khai của từng bên và không kết luận trách nhiệm cuối cùng khi bằng chứng chưa đủ. Số kiện thực tế đã ra cổng vẫn phải được phản ánh theo quan sát, tách khỏi kết luận đã được hai bên thống nhất.

### 6.2. Số lượng bằng nhau vẫn có thể sai

Kho quét bốn kiện, đối tác quét bốn kiện không đảm bảo cùng bốn mã. Ví dụ, phía kho ghi K01, K02, K03, K05 trong khi phía đối tác ghi K01, K02, K03, K06. Chênh lệch tổng bằng không nhưng chênh lệch định danh là K05/K06.

Vì vậy, đối chiếu phải làm theo mã kiện và liên kết nhận diện, sau đó mới tổng hợp số lượng, COD hoặc trọng lượng nếu có. Không dùng chênh lệch trọng lượng để tự thay thế bằng chứng nhận mã kiện khi quy trình đã thống nhất nhận theo kiện.

### 6.3. Điều kiện chuyển trạng thái minh họa

| Tình huống | Quyền giữ hàng | Chứng từ | Kết luận tác vụ |
|---|---|---|---|
| Chỉ có thông báo nhận kỹ thuật | Chưa thay đổi chỉ vì thông báo | Chờ kiểm tra | Chưa hoàn tất xác nhận |
| Quét có mặt nhưng chưa có người nhận xác nhận | Ghi nhận quan sát, chưa tự kết luận đã nhận | Có thể đủ hoặc thiếu | Chờ đối chiếu/xác nhận |
| Nhận rõ từng kiện, chứng từ đủ, không bảo lưu mở | Đối tác giữ các kiện trong A | Chấp nhận | Hoàn tất cho phạm vi A |
| Nhận giữ có điều kiện như K03 | Đối tác giữ K03 | Cần bổ sung | Chưa khép điều kiện; chặn đi tiếp theo thỏa thuận |
| Một phần được nhận, phần còn lại có người xử lý | Tách theo từng kiện | Đủ cho phần nhận | Kết thúc lượt với kết quả một phần; kế hoạch còn việc mở |
| Chữ ký không nối được với phiên bản/danh sách | Chưa đủ căn cứ kết luận cuối cùng | Bằng chứng chưa rõ phạm vi | Yêu cầu làm rõ, không tự đóng nhận đủ |
| Hai bằng chứng đối nghịch về cùng kiện | Đang xác minh | Giữ cả hai nguồn | Không tự chọn bản đến sau làm sự thật |

“Hoàn tất cho phạm vi A” có nghĩa mọi điều kiện đóng phần A được đáp ứng, không đồng nghĩa toàn bộ `P` đã được nhận. Giao diện cần hiển thị ví dụ “4/6 kiện đã nhận; 1 từ chối; 1 chưa xác nhận”, thay vì một dấu xanh không giải thích.

## 7. Quy trình bàn giao chứng từ có điểm kiểm soát

### Bước 1: Chuẩn bị gói hồ sơ và xác định người nhận

Kho chọn phạm vi dự kiến, chốt phiên bản, kiểm tra liên kết mã kiện/vận đơn và trường bắt buộc theo dịch vụ. Đối tác hoặc điều phối xác nhận kênh tiếp nhận và người có quyền ký nhận. Nếu người đến lấy không thuộc danh sách được phép, cần xử lý theo cơ chế thay thế đã thống nhất, không tự tạo ngoại lệ bằng lời.

Trước lúc bàn giao, phải biết chứng từ nào thiếu thì **không được xuất**, chứng từ nào có thể bổ sung sau khi đối tác đồng ý nhận giữ, và ai có quyền chấp thuận điều kiện đó. Không đợi phát hiện thiếu ở cửa xuất mới suy đoán.

### Bước 2: Trao đổi và ghi nhận việc tiếp nhận hồ sơ

Mỗi lần gửi có mã tham chiếu và phiên bản. Trạng thái gửi lại không tạo bản nhận mới. Nếu đổi nội dung, phát hành phiên bản hoặc bổ sung mới để đối tác không xác nhận nhầm tệp.

Lỗi nhận tệp cần một người theo dõi và mốc xử lý. Việc in giấy làm kênh dự phòng phải để lại liên kết về cùng lượt bàn giao; không tạo hai hồ sơ cùng được tính là hai lần xuất.

### Bước 3: Đối chiếu hàng và công bố chênh lệch

Hai bên kiểm tra đơn vị nhận đã thỏa thuận, mã định danh, số lượng và tình trạng. Danh sách chênh lệch phải chỉ rõ từng kiện, không chỉ ghi “thiếu hai”. Kho và đối tác cần nhìn cùng phạm vi trước khi xác nhận.

Nếu hệ thống không kết nối, ghi nhận dữ liệu dự phòng đủ để ghép lại sau: mã lượt, mã kiện, thời điểm thực hiện, người thực hiện, kết quả và bảo lưu. Phương án dự phòng không được dựa vào trí nhớ cuối ca.

### Bước 4: Chốt nhận, từ chối, chưa xác nhận và điều kiện đi tiếp

Đối tác xác nhận rõ tập `A` cùng mọi bảo lưu. Phần `R` và `U` có người giữ hàng hoặc người xác minh, công việc tiếp theo và thời hạn nội bộ. Bên giao không tự ghi “đã nhận” thay bên nhận nếu chưa có cơ chế ủy quyền được chấp thuận.

### Bước 5: Xử lý chứng từ bổ sung mà không viết lại bàn giao gốc

Với K03, kho phát hành `BS-01/v1`, nêu chỉ sửa chỉ dẫn của K03, tham chiếu `BG-01/v1`, giữ nguyên tập nhận của lượt. VC-B chấp nhận phần bổ sung thì điều kiện được khép. Nếu nội dung sửa làm thay đổi số tiền COD hoặc dịch vụ cần phê duyệt khác, phải đi qua quyền xác nhận tương ứng; không coi việc đã nhận giữ hàng là đồng ý với mọi thay đổi sau đó.

### Bước 6: Kết thúc đúng phạm vi và giao việc cho phần tồn

BG-01 được chốt kết quả bốn kiện nhận, một từ chối, một chưa xác nhận. K04 tiếp tục có việc tìm/đưa ra cửa xuất, K06 có việc xử lý tình trạng hàng. Khi K04 bàn giao sau, lập BG-02 và liên kết về phần tồn của kế hoạch CX-17, không mở lại BG-01 để giả vờ K04 đã được nhận từ đầu.

```mermaid
flowchart TD
    A["Khóa phạm vi và phiên bản dự kiến"] --> B["Gửi và tiếp nhận hồ sơ"]
    B --> C["Đối chiếu hàng thực tế"]
    C --> D{"Phạm vi và bằng chứng rõ?"}
    D -->|Chưa rõ| E["Giữ hồ sơ mở và xác minh chênh lệch"]
    E --> C
    D -->|Đã rõ| F["Chốt nhận - từ chối - chưa xác nhận"]
    F --> G{"Phần nhận còn điều kiện mở?"}
    G -->|Có| H["Nhận giữ có bảo lưu và xử lý bổ sung"]
    H --> I["Xác nhận khép điều kiện"]
    G -->|Không| J
    I --> J["Hoàn tất phần đã nhận"]
    F --> K["Theo dõi phần từ chối và chưa xác nhận"]
    K --> L["Lượt bổ sung hoặc xử lý khác theo quyết định"]
```

Sơ đồ không có đường “gửi thành công → nhận đủ hàng”. Cũng không có đường “sửa tệp → tự động xóa bảo lưu” khi đối tác chưa chấp nhận phần sửa.

## 8. Bảo lưu và chữ ký: tránh một bằng chứng mang hai nghĩa

Một bảo lưu có ích phải có phạm vi rõ. “Hàng có vấn đề” là quá rộng. Một mô tả tốt hơn trong tình huống là: “VC-B nhận giữ K03, chưa đưa vào tuyến do thiếu chỉ dẫn giao; kho cung cấp bổ sung, VC-B xác nhận chấp nhận trước khi gỡ chặn”.

| Nội dung | Cần xác định | Rủi ro nếu để trống |
|---|---|---|
| Đối tượng | Mã kiện hoặc đơn vị bao/khay được nhận | Áp dụng nhầm bảo lưu cho cả chuyến |
| Quan sát | Điều thực sự nhìn thấy hoặc kiểm tra được | Biến suy đoán nguyên nhân thành sự thật |
| Tác động | Nhận giữ hay từ chối; có được đi tiếp không | Kho và đối tác đều tưởng bên kia đang xử lý |
| Đồng thuận | Hai bên chấp nhận hay mới là ghi chú một phía | Một bên dùng ghi chú nội bộ làm thỏa thuận chung |
| Việc tiếp theo | Người xử lý, mốc phản hồi và bằng chứng khép | Bảo lưu tồn mãi nhưng lượt bị đóng như sạch lỗi |

Không dùng một chữ ký đã có để tự bổ sung dòng “chấp nhận toàn bộ sáu kiện” sau khi người nhận rời kho. Nếu phạm vi thay đổi, cần xác nhận bổ sung hoặc xác nhận mới có thể truy ngược, tùy quy trình được thống nhất.

Nếu bản giấy và bản điện tử khác nhau, cần giữ cả hai và xác minh phiên bản được hai bên thực sự chấp nhận. Mặc định ưu tiên bản được nhập sau, bản có ảnh đẹp hơn hoặc bản có đủ sáu dòng đều không giải quyết được sự khác biệt về ý chí nhận hàng.

## 9. Nhật ký sự kiện khi quét trùng, đến muộn và mất kết nối

Một nhật ký hữu ích tách **sự kiện vận hành** khỏi **lần hệ thống nhận được thông điệp**. Tối thiểu cần lần theo mã sự kiện, nguồn phát, lượt bàn giao, mã kiện, hành động, kết quả, người/vai trò, thời điểm xảy ra và thời điểm đồng bộ. Không cần đưa dữ liệu cá nhân không phục vụ đối chiếu vào màn hình chung.

### 9.1. Quét trùng không làm tăng số kiện

Tại 08:25, sau khi người có quyền xác nhận phạm vi thực nhận, máy đối tác ghi sự kiện `E-101` nhận K01 thuộc BG-01. Do mất mạng, thiết bị gửi lại cùng sự kiện lúc 09:15 và 09:16. Hai thông điệp truyền lại vẫn đại diện một sự kiện, một kiện được nhận trong lượt đó.

Nếu người nhận quét K01 thêm lần nữa với mã sự kiện mới, đó có thể là quan sát lặp. Hệ thống giữ dấu vết nếu cần nhưng không chuyển trách nhiệm lần hai, không tăng số kiện và không cộng thêm 600.000 VND vào nghĩa vụ COD.

Nếu cùng mã `E-101` lại mang K02 hoặc kết quả trái ngược, đây là xung đột dữ liệu, không phải bản gửi lại an toàn. Cần cách ly để xác minh thay vì ghi đè im lặng.

### 9.2. Sự kiện đến sau không nhất thiết xảy ra sau

Giả sử thông điệp “K01 sẵn sàng tại khu tập kết” xảy ra lúc 08:05 nhưng đến hệ thống lúc 09:18. Trong khi đó, xác nhận nhận K01 lúc 08:25 đã hợp lệ. Việc nhận thông điệp muộn không được kéo K01 từ “đối tác giữ” về “kho giữ”.

Giữ lại sự kiện đến muộn để kiểm toán diễn biến; áp dụng quy tắc chuyển trạng thái theo ý nghĩa, thời điểm thực hiện và thẩm quyền của sự kiện. Không chỉ sắp xếp mọi bản ghi theo thời gian nhận rồi lấy bản cuối làm trạng thái hiện hành.

Ngược lại, một thông điệp “đã nhận” đến muộn cũng không được bỏ qua chỉ vì tác vụ đã kết thúc. Nếu nó đề cập K04 của BG-01 trong khi đã có BG-02 nhận K04, phải đối chiếu nguồn và bằng chứng để tránh tạo hai lần bàn giao cho cùng một chuyển trách nhiệm.

### 9.3. Bản ghi ngoại tuyến cần trải qua đối chiếu khi đồng bộ

Trong ví dụ, nếu xác nhận lúc 08:25 chỉ được đồng bộ lúc 09:10, hồ sơ phải ghi cả hai mốc. Không được thể hiện rằng hệ thống trung tâm đã biết và phê duyệt vào 08:25 nếu điều đó chỉ được xác minh sau.

Khi đồng bộ, kiểm tra:

- Mã lượt và phiên bản bảng kê có đúng với bản tại thời điểm bàn giao không?
- Người ghi nhận có quyền xác nhận phạm vi đó không?
- Bản ghi có trùng, xung đột hoặc nối nhầm sang lượt bổ sung không?
- Các ngoại lệ ghi trên giấy hoặc thiết bị có xuất hiện trong bản trung tâm không?
- Quyết định gỡ chặn K03 có đủ chấp nhận bổ sung hay mới chỉ có thao tác gửi?

Tự động đồng bộ thành công không có nghĩa mọi mâu thuẫn nghiệp vụ đã được giải quyết.

## 10. Liên kết COD và bằng chứng giao cuối mà không đánh đồng

### 10.1. Tại cửa kho: truyền nghĩa vụ, chưa phải thu tiền

Ở BG-01, 1.300.000 VND là COD kỳ vọng của bốn kiện đối tác nhận. Sau BG-02, tổng kỳ vọng của năm kiện đã nhận là 1.500.000 VND. Đây là số tiền gắn với hàng đối tác cần xử lý theo dịch vụ, không phải doanh thu đã thu hoặc tiền đã nộp về kho.

Nếu bảng kê COD vẫn hiển thị sáu kiện dự kiến, cần phân biệt cột dự kiến với cột thực nhận. Với K06 có COD bằng 0 trong ví dụ, chênh lệch tiền không lộ ra dù số kiện sai. Vì vậy kiểm soát COD không thể thay cho kiểm soát phạm vi hàng.

### 10.2. Khi giao một phần cho người nhận

Giả sử sau khi xuất kho, lần giao `LG-A1` của VD-A1 chỉ giao được K01, có bằng chứng giao K01 hợp lệ. K02 chưa giao và sẽ có lần giao sau. Theo quy tắc thu từng kiện đã giả định:

| Kết quả | COD tương ứng | Cách hiểu |
|---|---:|---|
| K01 giao thành công | 600.000 | Có nghĩa vụ thu theo phần đã giao |
| K02 chưa giao | 400.000 | Chưa được ghi là đã giao hoặc đã thu từ người nhận |
| Tổng VD-A1 theo kế hoạch | 1.000.000 | Không được tự ghi đã thu đủ chỉ vì một kiện có bằng chứng giao |

Bằng chứng giao hàng cuối cùng cần nối tới kiện và lần giao tương ứng. Nó không thay thế hồ sơ ai đã nhận giữ K01 tại cửa kho, nhưng giúp xác định giai đoạn phát sinh ngoại lệ. Chữ ký nhận của VC-B ở BG-01 cũng không thể dùng làm bằng chứng người mua đã nhận K02.

### 10.3. Khi tiền thực thu lệch với tiền thực nộp

Giả sử bảng kê thu hộ ghi người giao đã thu K01 là 600.000 VND, nhưng bảng kê nộp tiền chỉ ghi 590.000 VND, không có khoản khấu trừ nào được chấp thuận trong tình huống. Chênh lệch cần xác minh là:

```text
COD đã thu theo bằng chứng thu của K01       600.000 VND
Tiền đã nộp được đối chiếu cho cùng khoản    590.000 VND
Khoản chưa khớp                               10.000 VND
```

Không so 590.000 với 1.000.000 của cả VD-A1 rồi kết luận thiếu 410.000 tiền đã thu; 400.000 của K02 chưa giao là nghĩa vụ chưa phát sinh thu trong lần này. Cũng không sửa số COD kỳ vọng của K01 xuống 590.000 chỉ để bảng kê hết lệch.

Nếu nhận lại bản ghi thu 600.000 với cùng tham chiếu giao dịch, không cộng thành 1.200.000. Nếu có hai giao dịch khác nhau cùng khai cho một khoản thu, phải xác minh có thu trùng thật hay chỉ ghi trùng. Một lần gửi lại không được tạo thêm dòng tiền.

## 11. Trách nhiệm xử lý ngoại lệ và điều kiện đóng hồ sơ

Tại mỗi ngoại lệ cần trả lời “ai đang giữ gì” và “ai đang chờ ai”. Người quản lý tác vụ không nhất thiết là người giữ hàng thực tế.

| Ngoại lệ trong tình huống | Bên giữ hàng | Việc đang mở | Bằng chứng để khép |
|---|---|---|---|
| K03 thiếu chỉ dẫn sau khi được nhận giữ | VC-B | Kho gửi bổ sung; VC-B kiểm tra; điều phối giữ chặn | VC-B chấp nhận BS-01/v1 cho K03 và ghi nhận gỡ chặn |
| K04 chưa có tại cửa xuất | Kho theo kết quả xác minh trong ví dụ | Kho tìm và chuẩn bị lượt sau | BG-02 xác nhận nhận K04; phần tồn của kế hoạch được cập nhật |
| K06 bị từ chối | Kho | Xử lý tình trạng, quyết định xuất lại hoặc hướng khác | Quyết định có thẩm quyền và kết quả xử lý; không mặc nhiên là nhận thành công |
| Xác nhận không rõ phiên bản | Theo thực tế đã ghi nhận, chưa vội kết luận tranh chấp | Hai bên làm rõ phạm vi | Xác nhận bổ sung nối được với đúng danh sách |
| COD K01 đã thu và đã nộp lệch 10.000 | Không suy ra từ trạng thái giữ hàng | Bộ phận đối soát xác minh khoản tiền | Chứng từ bổ sung/điều chỉnh được chấp thuận và số đối chiếu khớp |

Với mô hình minh họa, có thể đóng **phần xác nhận cho tập nhận A** khi:

- Xác định duy nhất phiên bản phạm vi được đối tác chấp nhận và người xác nhận đủ quyền.
- Mọi kiện trong A có kết quả nhận rõ, mọi bảo lưu của phần này đã được khép hoặc được chuyển sang một hồ sơ theo dõi được quy trình cho phép, không làm mất chặn vận hành cần thiết.
- Chứng từ cần cho phần A đã được chấp nhận, không chỉ được gửi.
- Các mã trùng, xung đột và sai khác ảnh hưởng đến kết luận nhận đã được xử lý hoặc hồ sơ vẫn thể hiện chưa thể kết luận.
- Phần ngoài A có trạng thái và việc xử lý riêng; thông báo hoàn tất không gây hiểu rằng cả kế hoạch đã xong.

Không cần đợi tiền COD của người mua được nộp đủ mới kết thúc xác nhận tại cửa kho. Đó là giai đoạn đối soát khác, phải được liên kết chứ không trộn vào điều kiện nhận hàng. Ngược lại, đóng tác vụ tại kho cũng không được đóng luôn hồ sơ lệch COD phát sinh về sau.

## 12. Tiêu chí nghiệm thu bám bằng chứng

Các tiêu chí dưới đây dùng dữ liệu tình huống để kiểm tra yêu cầu. Khi triển khai thực tế cần thống nhất chính sách quyền hạn, thời hạn và chứng từ với các bên, không chỉ sao chép câu chữ.

| Mã | Dữ kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Gửi BG-01/v1, chỉ nhận thông báo kỹ thuật lúc 08:11 | Hồ sơ thể hiện nhận kỹ thuật; không kiện nào tự chuyển sang đối tác giữ |
| NT-02 | Đối tác xác nhận K01, K02, K03, K05; từ chối K06; K04 chưa có | Hiển thị 4 nhận, 1 từ chối, 1 chưa xác nhận; tổng phạm vi vẫn là 6 |
| NT-03 | K03 nhận giữ với bảo lưu thiếu chỉ dẫn | Quyền giữ là VC-B; quyền đi tiếp bị chặn; việc bổ sung có người phụ trách |
| NT-04 | Kho gửi BS-01/v1 nhưng VC-B chưa chấp nhận | Bảo lưu K03 chưa tự khép, không gỡ chặn chỉ vì gửi thành công |
| NT-05 | VC-B chấp nhận BS-01/v1 | Chỉ điều kiện của K03 được khép; tập nhận và bằng chứng BG-01 gốc không bị viết lại |
| NT-06 | Nhận lại E-101 nhận K01 hai lần | Số kiện nhận BG-01 vẫn là 4; COD kỳ vọng vẫn 1.300.000 VND |
| NT-07 | Cùng E-101 nhưng bản sau đổi sang K02 | Ghi nhận xung đột để xử lý, không ghi đè lặng lẽ và không cộng kiện |
| NT-08 | Nhận muộn sự kiện K01 ở tập kết xảy ra trước khi bàn giao | Nhật ký giữ sự kiện đến muộn; trạng thái hiện tại không lùi về kho giữ |
| NT-09 | K04 được nhận theo BG-02/v1 | Tổng duy nhất qua hai lượt là 5 kiện; K04 không xuất hiện như đã nhận ở cả hai lượt |
| NT-10 | Cố đóng cả CX-17 là đã nhận đủ khi K06 còn ở kho | Không cho kết luận nhận đủ; hiển thị phần còn lại cùng người xử lý |
| NT-11 | LG-A1 chỉ giao K01, có bằng chứng giao và thu 600.000 | K02 chưa giao; không đánh dấu toàn bộ VD-A1 đã giao hoặc đã thu 1.000.000 |
| NT-12 | K01 thu 600.000, nộp 590.000, chưa có điều chỉnh được chấp nhận | Hồ sơ đối soát mở lệch 10.000; không sửa COD kỳ vọng để che lệch |

Khi kiểm thử, phải mở được bằng chứng đứng sau con số, không chỉ kiểm tra nhãn trạng thái cuối. Ví dụ với NT-09, cần thấy K04 thuộc BG-02 và BG-01 vẫn lưu kết quả chưa xác nhận ban đầu, thay vì chỉ thấy tổng cuối bằng năm.

## 13. Những câu hỏi BA cần chốt với kho và đối tác

Các câu hỏi hữu ích là câu hỏi làm thay đổi quyết định vận hành:

- Hai bên nhận theo kiện, bao niêm phong hay một đơn vị khác? Nội dung bên trong có được kiểm đếm và xác nhận không?
- Người nào được xác nhận hàng, người nào được chấp thuận bảo lưu, người nào được đổi chỉ dẫn hoặc COD? Khi thay người nhận thì kiểm tra ra sao?
- Chứng từ nào là điều kiện bắt buộc trước khi nhận; loại nào có thể bổ sung sau? Trong thời gian chờ, ai giữ kiện và có được đi tiếp không?
- Chữ ký áp dụng cho bản dự kiến hay tập thực nhận? Làm sao chứng minh hai bên đang xem cùng phiên bản?
- Nếu nhận một phần, thông báo nào gửi cho điều phối và cách tách phần tồn ra sao? Một lượt đã kết thúc với kết quả một phần có được nhầm thành kế hoạch hoàn thành không?
- Nếu mất mạng, bằng chứng dự phòng nào được chấp nhận? Ai đối chiếu khi đồng bộ và ai có quyền giải quyết xung đột?
- Khi đối tác khiếu nại thiếu kiện, cần chuỗi bằng chứng nào từ cửa xuất, quét nhận và lần bàn giao bổ sung? Không có bằng chứng thì trạng thái chờ xác minh là gì?
- COD được phân bổ theo kiện hay chỉ có ở cấp đơn/vận đơn? Giao một phần thì được thu thế nào? Nếu không được thu từng phần, tình huống giao cần chặn hoặc xử lý khác ra sao?
- Kho lưu và cho ai xem bộ hồ sơ? Dữ liệu người nhận cuối cùng nào thực sự cần cho vai trò tại cửa xuất?

Đầu ra của buổi làm rõ không chỉ là danh sách trường dữ liệu. Nó phải có quy tắc ai được kết luận điều gì, căn cứ nào đủ, ngoại lệ đi về đâu và khi nào được phép kết thúc tác vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Lấy gửi thành công làm nhận thành công | Hàng chưa chuyển trách nhiệm nhưng đã mất khỏi việc kho cần theo dõi | Thông báo từ cổng chỉ cập nhật trao đổi thông tin; yêu cầu xác nhận nghiệp vụ riêng nối đúng phạm vi và người nhận |
| Dùng một chữ ký cho cả danh sách dự kiến còn chỉnh sửa | Đối tác bị quy đã nhận cả kiện từ chối hoặc chưa có mặt | Chữ ký bao phủ ảnh chụp phiên bản xác định, ghi riêng tập thực nhận và ngoại lệ; không thêm dòng dưới chữ ký cũ |
| Chỉ đối chiếu tổng số kiện | Bốn kiện đúng số nhưng sai mã vẫn bị kết luận là khớp | Đối chiếu tập mã trước: kho có K05 nhưng đối tác có K06 phải mở chênh lệch K05/K06 dù cùng tổng bốn |
| Đóng chuyến rồi bỏ phần từ chối | K06 còn ở kho nhưng không còn người xử lý hoặc nơi giữ rõ ràng | Tách kết quả lượt với hoàn thành kế hoạch; giữ K06 cùng người phụ trách, việc tiếp theo và bằng chứng khép |
| Sửa quá khứ để xử lý bàn giao bổ sung | Không còn biết K04 thực sự chuyển trách nhiệm khi nào, có thể tính hai lượt nhận | Lập BG-02 nhận K04 lúc 09:05 và liên kết phần tồn; không ghi lại thành đã nhận lúc 08:25 ở BG-01 |
| Cho sự kiện cuối cùng đến hệ thống thắng mọi sự kiện trước | Bản tập kết đến muộn kéo hàng đã nhận về kho; bản xung đột che bằng chứng gốc | Xét ý nghĩa, thời điểm xảy ra, nguồn và thẩm quyền; giữ sự kiện muộn để truy vết, cách ly bản cùng mã nhưng khác nội dung |
| Trộn nhận tại kho với giao cuối và thu hộ | Một chữ ký cửa kho làm sai kết luận giao cho người mua hoặc tiền đã thu/nộp | Liên kết nhưng giữ riêng nhận giữ, giao thành công, tiền thực thu và thực nộp; kiểm tra bằng chứng của từng giai đoạn |

## Bài thực hành

### Bài 1: Chữ ký đã đủ để đóng chưa?

Sử dụng dữ kiện độc lập sau, không cộng vào tình huống BG-01:

- Bảng kê `BT-11/v1` dự kiến Q1, Q2, Q3.
- Đối tác đã quét và đồng ý nhận Q1, Q2.
- Q3 bị từ chối vì không đúng đơn vị đóng gói đã thỏa thuận và còn ở kho.
- Người có quyền ký của đối tác ký dòng “nhận Q1, Q2; từ chối Q3” trên đúng phiên bản.
- Chứng từ Q1 đủ. Đối tác đã nhận giữ Q2 nhưng yêu cầu bổ sung chỉ dẫn trước khi cho đi tiếp.
- Kho đã gửi bổ sung của Q2, chưa có phản hồi chấp nhận.

Hãy xác định: kết quả theo từng kiện; tác vụ nào có thể kết thúc; tác vụ nào còn mở; và vì sao không được ghi “đã nhận đủ ba kiện”. Viết hai tiêu chí nghiệm thu kiểm tra việc gửi bổ sung và gỡ chặn.

### Bài 2: Bản tin đến muộn và gửi lại

Trong một lượt độc lập `BT-22`, phiên bản được chấp nhận có T1, T2. Hai kiện đã được đối tác xác nhận nhận hợp lệ lúc 10:00. Hệ thống trung tâm nhận dữ liệu:

| Thời điểm nhận | Mã sự kiện | Thời điểm xảy ra | Nội dung |
|---|---|---|---|
| 10:01 | EV-1 | 10:00 | Nhận T1 |
| 10:02 | EV-2 | 10:00 | Nhận T2 |
| 10:10 | EV-1 | 10:00 | Gửi lại nhận T1, cùng nội dung |
| 10:11 | EV-0 | 09:50 | T1 ở khu tập kết |
| 10:12 | EV-2 | 10:00 | Bản mang cùng mã nhưng đổi nội dung thành từ chối T2 |

Hãy giải thích sự khác nhau giữa bản gửi lại, sự kiện đến muộn và xung đột. Tổng nào không được tăng? Trạng thái nào không được tự lùi? Hồ sơ nào phải đưa ra xác minh, và vì sao không được tự xóa bằng chứng nhận ban đầu?

### Bài 3: Nhận tại kho, giao một phần và COD

Một tình huống độc lập có đơn `DH-Z`, vận đơn `VD-Z`, hai kiện Z1 và Z2. COD phân bổ được hai bên thỏa thuận: Z1 là 250.000 VND, Z2 là 150.000 VND. Đối tác đã nhận đủ hai kiện tại kho. Lần giao `LG-Z1` chỉ giao thành công Z1, bằng chứng giao ghi đúng Z1. Bảng kê thu ghi 250.000 VND, bảng kê nộp ghi 240.000 VND; chưa có khoản khấu trừ được chấp nhận. Một thông điệp gửi lại cùng mã giao dịch thu 250.000 VND xuất hiện lần nữa.

Hãy nêu bốn kết luận riêng: tình trạng nhận tại kho, tình trạng giao cuối, COD đã thu không tính trùng và khoản lệch cần xác minh. Tại sao không ghi thiếu tiền đã thu là 160.000 VND?

### Bài 4: Thiết kế hồ sơ nhận có bảo lưu khi mất mạng

Tình huống này độc lập với ba bài trước. Kho C giao cho đối tác D theo `BT-44/v1`, gồm M1 có COD kỳ vọng 100.000 VND, M2 có COD 200.000 VND và M3 có COD 0. Hai bên kiểm đếm theo kiện, đồng ý thu COD theo phần được giao. Lúc 14:00 mất mạng, người D đủ quyền ký nhận M1 và M2 trên bản giấy ghi đúng phiên bản; M2 nhận giữ nhưng chặn đi tiếp vì thiếu chỉ dẫn. M3 bị từ chối do rách bao bì và ở lại kho. Dữ liệu và ảnh giấy đồng bộ lúc 14:20. Kho gửi `BS-44/v1` chỉ dẫn cho M2 lúc 14:25; D chỉ chấp nhận lúc 14:35. Bản đồng bộ 14:20 được gửi lại nguyên nội dung lúc 14:40, cùng mã sự kiện.

Yêu cầu đầu ra:

1. Lập bản tóm tắt xác nhận gồm phạm vi, người/vai trò, phiên bản, hai mốc thời gian, bảo lưu, nơi giữ phần từ chối và COD kỳ vọng của phần nhận.
2. Viết ít nhất bốn quy tắc quyết định, bao phủ đồng bộ, chấp nhận bổ sung, gửi lại và điều kiện đóng đúng phạm vi.
3. Viết ba tiêu chí Given–When–Then để kiểm chứng không gỡ chặn quá sớm, không nhân đôi số kiện/COD và không kết luận nhận đủ M3.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

Q1, Q2 thuộc tập được nhận; Q3 thuộc tập từ chối và kho tiếp tục giữ. Q2 do đối tác nhận giữ nhưng chặn đi tiếp. Xác nhận phạm vi nhận đã có bằng chứng rõ; phần hoàn tất chứng từ/điều kiện của Q2 còn mở. Q3 cần việc xử lý riêng. Không thể kết luận toàn bộ bảng kê đã nhận đủ vì Q3 bị từ chối.

Hai tiêu chí có thể dùng:

- Khi kho gửi bổ sung Q2 nhưng đối tác chưa chấp nhận, hệ thống vẫn thể hiện điều kiện mở và không tự gỡ chặn.
- Khi người có quyền của đối tác chấp nhận đúng bản bổ sung cho Q2, điều kiện tương ứng được khép, có dấu vết người/thời điểm; không thay đổi tập nhận và từ chối đã xác nhận trên BT-11/v1.

### Đáp án Bài 2

EV-1 lúc 10:10 là gửi lại cùng sự kiện, không tăng số kiện nhận lên ba. EV-0 đến muộn nhưng xảy ra trước bàn giao; giữ nhật ký, không tự kéo T1 về kho giữ. EV-2 lúc 10:12 dùng cùng mã nhưng đổi nội dung nên là xung đột, phải giữ cả hai bản để xác minh.

Không tự đổi T2 sang từ chối chỉ vì bản sau đến muộn hơn. Cũng không coi bản xung đột là một lượt nhận mới. Hiển thị việc đang xác minh đối với T2 theo chính sách xử lý tranh chấp; số kiện nhận đã có bằng chứng không được nhân đôi, và kết luận cuối cùng chỉ cập nhật khi có giải quyết có căn cứ.

### Đáp án Bài 3

- Nhận tại kho: đối tác đã nhận Z1 và Z2, tổng hai kiện.
- Giao cuối: Z1 thành công ở LG-Z1; Z2 chưa có kết quả giao thành công trong dữ kiện.
- COD đã thu theo giao dịch duy nhất: 250.000 VND, không phải 500.000 VND do bản gửi lại.
- Tiền đã nộp 240.000 VND; khoản lệch với tiền đã thu là 10.000 VND.

Không lấy tổng COD dự kiến 400.000 trừ 240.000 rồi gọi 160.000 là thiếu tiền đã thu. Trong đó 150.000 thuộc Z2 chưa giao, chưa có bằng chứng đã thu. Cần theo dõi khoản đó như nghĩa vụ còn lại, tách với chênh lệch 10.000 của khoản đã thu.

### Đáp án Bài 4

**1. Bản tóm tắt:** `BT-44/v1`, kho C giao và người D đủ quyền nhận, đơn vị kiện; M1/M2 thuộc tập nhận, M3 bị từ chối và kho C giữ. Sự việc nhận xảy ra 14:00, trung tâm nhận bản đồng bộ 14:20, kèm ảnh giấy và mã sự kiện để truy ngược. M2 do D giữ nhưng chưa được đi tiếp vì thiếu chỉ dẫn. COD kỳ vọng của phần nhận là 100.000 + 200.000 = **300.000 VND**, chưa có tiền thực thu ở cửa kho. Cần ghi người xử lý bao bì M3 và bằng chứng khép việc, không bỏ M3 khỏi kế hoạch.

**2. Bốn quy tắc:**

- Chỉ xác nhận bản ngoại tuyến sau khi đối chiếu người đủ quyền, đúng BT-44/v1, danh sách thực nhận và bảo lưu trên giấy; lưu cả thời điểm 14:00 và 14:20, không nói trung tâm đã biết lúc 14:00.
- Gửi BS-44/v1 lúc 14:25 chưa khép điều kiện; đến khi D chấp nhận đúng bản lúc 14:35 mới gỡ chặn thiếu chỉ dẫn của M2, giữ nguyên thời điểm nhận giữ.
- Bản gửi lại 14:40 cùng mã và cùng nội dung không tạo nhận mới, tổng phần nhận vẫn hai kiện và 300.000 VND kỳ vọng. Nếu cùng mã mà đổi nội dung thì giữ hai bản để xác minh thay vì áp dụng quy tắc gửi lại.
- Sau khi chứng từ phần M1/M2 được chấp nhận và bảo lưu đã khép, có thể hoàn tất xác nhận cho hai kiện; kết quả lượt vẫn nhận một phần. M3 có việc xử lý riêng nên không kết luận cả kế hoạch nhận đủ.

**3. Ba tiêu chí nghiệm thu:**

- Given M2 bị chặn và BS-44/v1 mới được gửi; When kiểm tra lúc 14:30; Then M2 vẫn do D giữ nhưng chưa được đi tiếp, vì chưa có chấp nhận bổ sung.
- Given bản đồng bộ hợp lệ đã ghi M1/M2; When nhận lại cùng mã sự kiện lúc 14:40 với nội dung không đổi; Then vẫn hai kiện nhận và COD kỳ vọng 300.000 VND, vì đây là một sự kiện được truyền lại.
- Given M3 bị từ chối và còn ở kho; When khép bảo lưu M2 lúc 14:35 rồi kết thúc lượt; Then kết quả là hai nhận, một từ chối, M3 vẫn có người xử lý và kế hoạch chưa nhận đủ, vì chấp nhận bổ sung M2 không làm thay đổi phạm vi M3.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thông báo nhận kỹ thuật của cổng đối tác không đủ để xác nhận hàng đã được nhận?
2. Có phải quyền giữ kiện và quyền cho kiện đi tiếp luôn chuyển cùng lúc không? Nêu một trường hợp không.
3. Khi hai bên cùng báo bốn kiện, cần so sánh thêm gì trước khi chốt khớp?
4. Tại sao dấu kiểm tra nội dung tệp không tự chứng minh người ký có thẩm quyền?
5. Nếu chỉ nhận một bao niêm phong mà không kiểm đếm bên trong, có thể xác nhận từng kiện trong bao không?
6. Vì sao có thể kết thúc xác nhận bàn giao tại kho trong khi hồ sơ đối soát COD phát sinh về sau vẫn mở?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thông báo kỹ thuật chỉ cho thấy gói thông tin đến hệ thống nhận. Nó chưa có kết luận của người đủ quyền về đúng phạm vi kiện thực nhận, nên không chuyển trách nhiệm giữ chỉ từ thông báo này.
2. Không. K03 có thể do VC-B nhận giữ nhưng chưa được vào tuyến vì thiếu chỉ dẫn; quyền đi tiếp chỉ mở sau khi điều kiện bổ sung được chấp nhận theo thỏa thuận.
3. So sánh tập mã kiện, liên kết nhận diện và đơn vị kiểm đếm trên đúng phiên bản, rồi kiểm tra tình trạng/bảo lưu. Cùng số lượng vẫn có thể lệch K05/K06, dẫn đến quy trách nhiệm nhầm kiện.
4. Nó giúp đối chiếu hai bản có cùng nội dung hay không, không xác minh vai trò của người ký hoặc việc nhận hàng thực tế. Cần thêm căn cứ quyền xác nhận và bằng chứng bàn giao gắn với phạm vi đó.
5. Không tự suy ra được. Chỉ ghi nhận bao, tình trạng niêm phong và giới hạn kiểm đếm đã thỏa thuận; xác nhận cấp kiện cần cơ sở kiểm đếm/chấp nhận tương ứng, không mượn chữ ký cấp bao để nâng phạm vi.
6. Hai tác vụ có đối tượng và bằng chứng khác nhau: cửa kho chốt quyền giữ theo kiện, còn đối soát COD chốt tiền thực thu/thực nộp. Liên kết chúng để truy vết nhưng không dùng việc đóng bàn giao để xóa khoản lệch tiền chưa giải quyết.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được mỗi kiện với vận đơn, đơn hàng và đúng lượt bàn giao; không nhầm lượt bàn giao kho với lần giao cuối.
- [ ] Người xác nhận có quyền cho đúng phạm vi nhận, bảo lưu hoặc thay đổi đang được chấp thuận.
- [ ] Chữ ký nối được tới phiên bản và ảnh chụp danh sách thực nhận không bị ghi đè.
- [ ] Tách rõ nhận kỹ thuật, chấp nhận chứng từ, quyền giữ và quyền đi tiếp của từng kiện.
- [ ] Tập nhận, từ chối và chưa xác nhận không trùng mã, bao phủ phạm vi dự kiến; kiện ngoài bảng kê được xử lý công khai.
- [ ] Mọi bảo lưu có mã kiện, tác động vận hành, người xử lý và bằng chứng khép; gửi bổ sung chưa tự gỡ chặn.
- [ ] Phần bị từ chối/chưa xác nhận có nơi giữ hoặc việc xác minh rõ; đóng lượt không làm mất phần tồn của kế hoạch.
- [ ] Quét/gửi lại cùng sự kiện không tăng số kiện hoặc COD; cùng mã khác nội dung được đưa ra xác minh.
- [ ] Sự kiện muộn không tự kéo lùi trạng thái; bản ngoại tuyến lưu cả lúc xảy ra và lúc đồng bộ cùng bằng chứng dự phòng.
- [ ] COD kỳ vọng theo phần nhận, tiền đã thu và tiền đã nộp được đối chiếu riêng, không sửa kỳ vọng để che lệch.
- [ ] Bàn giao bổ sung tham chiếu kế hoạch gốc nhưng không viết lại danh sách hoặc thời điểm đã ký của lượt trước.
- [ ] Tiêu chí nghiệm thu kiểm tra mở được bằng chứng sau con số và không kết luận nhận đủ khi còn kiện chưa nhận.

## Kết luận

Hoàn tất xác nhận nhận hàng là chốt một kết luận có phạm vi, không phải thu được một chữ ký. Mỗi kết luận cần nối được về đúng kiện, đúng lượt, đúng phiên bản chứng từ, đúng người xác nhận và đúng bằng chứng. Nhận một phần phải giữ phần còn lại nhìn thấy được; bổ sung chứng từ không viết lại lịch sử; quét trùng và đồng bộ muộn không tạo thêm hàng hoặc kéo lùi trách nhiệm. Khi tiếp tục liên kết tới lần giao và COD, vẫn phải giữ riêng các sự thật: ai nhận giữ hàng, ai đã nhận hàng cuối cùng, bao nhiêu tiền đã thu và bao nhiêu đã nộp.

## Tài liệu tham khảo

1. [GS1 XML 3.6 — Receiving Advice, Functional User Guide](https://edi-ecom-xml.gs1.org/functional-user-guide/3_6/RA/a1index.htm): Tra cứu cấu trúc thông điệp xác nhận nhận hàng, tham chiếu chứng từ giao và dữ liệu số lượng nhận để làm rõ phạm vi đối chiếu với đối tác.
2. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình dữ liệu sự kiện, định danh, thời điểm sự kiện và ghi nhận, địa điểm cùng liên kết giao dịch để xây dựng nhật ký bàn giao truy vết được.
3. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra cứu ngữ nghĩa bước nghiệp vụ, trạng thái và quan hệ nguồn/đích khi thống nhất cách diễn giải sự kiện giao, nhận giữa các bên.

Các nguồn trên hỗ trợ chuẩn hóa dữ liệu và nghĩa của thông điệp; bộ quy tắc, thời hạn, quyền xác nhận và cách phân bổ COD trong tình huống là thiết kế minh họa, phải được các bên thỏa thuận trước khi áp dụng.
