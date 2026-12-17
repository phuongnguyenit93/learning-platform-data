# Thực hành nghiệm thu kết quả tìm kiếm theo địa chỉ và lựa chọn biến thể

> **Trọng tâm:** Xây bộ bằng chứng nghiệm thu để mỗi thẻ kết quả được chứng minh bằng đúng biến thể, số lượng và địa bàn khách đang chọn. **Nguyên tắc cốt lõi:** Kết quả tìm không tạo cam kết tồn hay tiền; phải kiểm riêng điểm chấp nhận và quyền lợi lịch sử khi gửi lại hoặc hoàn một phần.

## Mục tiêu học tập

- Lập bảng kỳ vọng theo địa bàn, biến thể, giá, số lượng và thời hạn nhận, có dữ kiện đúng tại biên.
- Chứng minh một lựa chọn bán cùng thỏa mọi điều kiện và phân biệt số thẻ sản phẩm với số SKU khớp.
- Thiết kế ca đổi nơi nhận, đổi biến thể và phản hồi đến muộn, kèm bằng chứng ngữ cảnh hiện hành.
- Kiểm chứng tranh chiếc cuối và yêu cầu gửi lại bằng tác động lên đơn, lượng giữ và khoản thu, không chỉ bằng ảnh giao diện.
- Đối chiếu giá tìm với thực trả phân bổ và khoản hoàn từng phần; phân biệt tính lại giỏ chưa cam kết với quyền của đơn đã mua.

Khi khách chọn giày xanh cỡ 38 và nhập địa chỉ nhận, một thẻ sản phẩm đúng phải có một lựa chọn bán thật sự thỏa cả màu, cỡ, giá và khả năng giao trong ngữ cảnh đó. Không thể lấy màu từ biến thể thứ nhất, cỡ từ biến thể thứ hai và lời hứa giao từ kho không phục vụ nơi nhận. Bài thực hành này xây dựng bộ bằng chứng để nghiệm thu từ kết quả tìm đến dòng giỏ và điểm chấp nhận đơn, sau đó đối chiếu một lần hoàn từng phần.

Dữ liệu, địa bàn, giá và chính sách dưới đây đều là **giả định của cửa hàng thực hành**, không phải cam kết giao hàng hay mặc định của một nền tảng cụ thể. Các ca độc lập đều khởi tạo lại dữ liệu. Chỉ những ca ghi rõ “tiếp nối” mới dùng trạng thái do bước trước tạo ra.

## 1. Xác định đầu ra trước khi thao tác

Sau buổi thực hành, người học cần bàn giao được một gói nghiệm thu có thể chạy lại, không chỉ một tập ảnh chụp màn hình:

1. Bộ dữ liệu sản phẩm, biến thể, đề xuất bán, tồn và địa bàn có mã định danh rõ ràng.
2. Hợp đồng kết quả cho từng ngữ cảnh: đầu vào nào được áp dụng, kết quả nào xác nhận được và dữ kiện nào còn thiếu.
3. Ma trận ca kiểm thử, gồm kết quả ở cấp sản phẩm lẫn tập biến thể làm chứng.
4. Bằng chứng các nhánh đổi địa chỉ, chọn lại biến thể, hết tồn và phản hồi cũ đến muộn.
5. Đối chiếu từ một lựa chọn tìm kiếm đến một dòng đơn: không giữ hoặc thu trùng khi gửi lại, không lấy giá tìm hiện tại để tính hoàn của đơn đã mua.

Bài này không hướng dẫn lại kỹ thuật BA nền tảng hoặc thiết kế máy tìm kiếm. Trọng tâm là chốt **nghĩa nghiệp vụ của kết quả đúng** và chứng minh sự nhất quán giữa nơi nhận, biến thể, giá, tồn và quyền lợi đã cam kết.

### 1.1. Đơn vị kiểm tra

Một sản phẩm là mẫu để gom thẻ. Một biến thể là tổ hợp có thể chọn mua, chẳng hạn xanh/cỡ 38. Một đề xuất bán còn có nhà bán và phương án thực hiện. Trong bộ dữ liệu này mỗi SKU chỉ có một nhà bán và một phương án thực hiện; vẫn phải ghi rõ giả định đó để không đem kết luận áp dụng sai khi mở rộng nhiều nhà bán hoặc nhiều kho.

Đối tượng làm chứng tối thiểu là:

`SKU + nhà bán + phương án thực hiện + số lượng + địa bàn nhận + phiên bản dữ liệu`

Không cần buộc mọi hệ thống dùng đúng bộ trường này. Điều cần nghiệm thu là có thể truy ra **cùng một lựa chọn bán** đã làm căn cứ cho màu, cỡ, giá, khả dụng và lời hứa giao.

### 1.2. Phân biệt ba kết luận

| Kết luận | Ý nghĩa trong buổi thực hành | Không được diễn giải thành |
|---|---|---|
| Đủ điều kiện theo ảnh chụp tìm kiếm | Có bằng chứng phù hợp tại phiên bản đã đánh giá | Đã giữ hàng hoặc đã xác nhận đơn |
| Không đủ điều kiện | Có dữ kiện xác nhận một điều kiện bắt buộc không đạt | Mọi sản phẩm cùng mẫu đều không bao giờ mua được |
| Chưa xác định | Thiếu địa bàn, dịch vụ giao lỗi hoặc đầu vào chưa đủ | Không giao được, hết hàng hoặc không có sản phẩm |

Địa chỉ đầy đủ không đồng nghĩa hệ thống đã phân giải được địa bàn. Ngược lại, một mã địa bàn hợp lệ có thể đủ để tính khả năng giao trong bài này mà không cần ghi lại địa chỉ cá nhân vào hồ sơ kiểm thử.

## 2. Dựng bộ dữ liệu có thể kiểm soát

### 2.1. Mốc thời gian và chính sách dùng chung

Thời điểm cơ sở `T0 = 12/01/2027 09:00`, múi giờ `UTC+07:00`. Thời hạn khách yêu cầu nếu có là **nhận không muộn hơn 15/01/2027 18:00**, bao gồm đúng mốc bằng. Kết quả hẹn giao trong bảng là dữ kiện giả lập được phê duyệt cho lần thực hành, không phải dự đoán của người kiểm thử.

Có bốn ngữ cảnh nơi nhận:

| Mã | Ngữ cảnh | Kết luận có thể dùng |
|---|---|---|
| H | Địa bàn H, thuộc vùng phục vụ tại Hà Nội trong dữ liệu mẫu | Dùng cột H của đề xuất bán |
| D | Địa bàn D, thuộc vùng phục vụ tại Đà Nẵng trong dữ liệu mẫu | Dùng cột D của đề xuất bán |
| O | Địa bàn ngoài toàn bộ vùng phục vụ mẫu | Không có phương án giao hợp lệ |
| U | Chưa nhập hoặc chưa xác định được địa bàn | Chưa được kết luận khả năng giao |

Không suy rộng rằng mọi địa chỉ trong một thành phố có kết quả giống nhau. Các mã H và D chỉ đại diện **vùng mẫu đã được cấu hình**, không thay cho ranh giới giao thật của doanh nghiệp.

Quy ước bổ sung:

- Đồng tiền là VND; giá một chiếc/đôi là giá của một đơn vị bán. Không có thuế hoặc phí phải cộng thêm trong **bộ ca tìm kiếm**. Khi làm ca tiền ở mục 9 cũng giả định phí giao bằng 0.
- Giá tìm kiếm là giá bán công khai của đúng SKU tại T0, **chưa trừ mã giảm theo tổng giỏ**. Ngưỡng “không quá 500.000đ” nghĩa là `giá <= 500.000đ` cho một đơn vị.
- Màu xanh và cỡ 38 phải đồng thời thuộc cùng SKU. Trong một thuộc tính nếu khách chọn nhiều giá trị thì dùng OR; giữa các thuộc tính dùng AND.
- Chế độ chính của bài là **chỉ hiện lựa chọn có thể mua** với số lượng đã nhập, mặc định bằng 1. Không có đặt trước hoặc mua vượt tồn.
- Tồn khả dụng là lượng còn có thể nhận cam kết mới, đã trừ các giữ chỗ còn hiệu lực. Không lấy tồn vật lý để thay số này và không trừ giữ chỗ thêm lần nữa.
- Tìm kiếm và xem chi tiết **không giữ tồn**. Giữ tồn chỉ phát sinh tại điểm chấp nhận đơn quy định ở mục 8.
- Một sản phẩm được tính một kết quả nếu có ít nhất một SKU đủ điều kiện. Tập biến thể khớp và SKU đại diện phải được lưu trong bằng chứng, không chỉ đếm thẻ.
- Hàng không công bố bị loại trước tìm kiếm, số đếm, gợi ý và các lý do phục hồi. Không dùng chúng để chứng minh “cửa hàng vẫn có hàng”.

### 2.2. Danh mục và đề xuất bán

Tất cả dòng công khai dưới đây đều thuộc ngành giày, cùng thương hiệu mẫu, đang được phép nhận đơn mới. Mỗi SKU chỉ xuất hiện ở một dòng, không có kho dự phòng chưa khai báo.

| Sản phẩm | SKU | Màu | Cỡ | Giá một đơn vị | Tồn khả dụng | Giao vùng H | Giao vùng D | Công bố |
|---|---|---|---:|---:|---:|---|---|---|
| P10 — Giày An | A-X38 | Xanh | 38 | 480.000đ | 1 | 14/01 18:00 | Không phục vụ | Có |
| P10 — Giày An | A-X39 | Xanh | 39 | 460.000đ | 3 | 14/01 18:00 | 16/01 18:00 | Có |
| P10 — Giày An | A-T38 | Trắng | 38 | 430.000đ | 2 | 14/01 18:00 | 16/01 18:00 | Có |
| P20 — Giày Bình | B-X38 | Xanh | 38 | 490.000đ | 2 | 14/01 18:00 | 16/01 18:00 | Có |
| P20 — Giày Bình | B-X39 | Xanh | 39 | 420.000đ | 5 | 14/01 18:00 | 16/01 18:00 | Có |
| P30 — Giày Chi | C-X38 | Xanh | 38 | 510.000đ | 2 | 14/01 18:00 | 16/01 18:00 | Có |
| P40 — Giày Duyên | D-X38 | Xanh | 38 | 470.000đ | 4 | Không phục vụ | 14/01 18:00 | Có |
| P50 — Giày Em | E-X38 | Xanh | 38 | 450.000đ | 0 | 14/01 18:00 | 15/01 18:00 | Có |
| P60 — Giày Ẩn | F-X38 | Xanh | 38 | 440.000đ | 4 | 14/01 18:00 | 14/01 18:00 | Không |

Ngày giao trong bảng đều thuộc tháng 01/2027 và cùng múi giờ T0. “Không phục vụ” là kết luận phủ định đã biết cho đúng đề xuất bán và địa bàn. Nó khác với cột bị thiếu dữ liệu hoặc dịch vụ không trả kết quả.

Bộ dữ liệu có chín SKU, sáu sản phẩm, trong đó chỉ năm sản phẩm được công bố. Không lấy số chín hoặc sáu làm kết quả dự kiến của một truy vấn đã lọc. P50 vẫn có dữ kiện ngày giao nhưng tồn bằng 0; ngày giao không biến nó thành hàng có thể mua trong chế độ chính.

### 2.3. Truy vấn cơ sở Q0

`Q0 = giày + màu xanh + cỡ 38 + giá <= 500.000đ + số lượng 1 + chỉ hiện có thể mua`

Q0 chưa có thời hạn nhận. Địa bàn là một đầu vào riêng và phải được ghi vào từng ca. Việc tách này giúp phân biệt:

- Không có phương án giao: A-X38 tại D.
- Có giao nhưng không kịp thời hạn: B-X38 tại D nếu thêm hạn 15/01 18:00.
- Không còn lượng khả dụng: E-X38 tại cả H và D.
- Vượt trần giá: C-X38 tại cả H và D.

Đây là bốn nguyên nhân khác nhau. Không gộp thành một nhãn “không có hàng”.

## 3. Lập bảng kỳ vọng trước khi xem giao diện

### 3.1. Ma trận SKU làm chứng cho Q0

| SKU | Màu/cỡ đạt? | Giá đạt? | Lượng 1 đạt? | Q0 tại H | Q0 tại D |
|---|---|---|---|---|---|
| A-X38 | Có | Có | Có | Đạt | Không phục vụ |
| A-X39 | Không, sai cỡ | Có | Có | Loại | Loại |
| A-T38 | Không, sai màu | Có | Có | Loại | Loại |
| B-X38 | Có | Có | Có | Đạt | Đạt, nhận 16/01 |
| B-X39 | Không, sai cỡ | Có | Có | Loại | Loại |
| C-X38 | Có | Không | Có | Loại do giá | Loại do giá |
| D-X38 | Có | Có | Có | Không phục vụ | Đạt |
| E-X38 | Có | Có | Không | Loại do tồn | Loại do tồn |
| F-X38 | Không được xét ở lớp công khai | Không công bố | Không công bố | Không xuất hiện | Không xuất hiện |

Bảng này là bằng chứng nội bộ của **dữ liệu kiểm thử do nhóm sở hữu**. Không đưa thông tin SKU ẩn vào thông báo cho người mua. Ở kết quả công khai, chỉ chứng minh chúng không bị rò rỉ.

### 3.2. Kết quả gom thẻ và thứ tự

Bài thực hành dùng thứ tự **giá tăng dần**; khi bằng giá dùng mã sản phẩm tăng dần. Giá sắp xếp và giá trên thẻ lấy từ SKU đủ điều kiện có giá thấp nhất của sản phẩm, không lấy giá thấp nhất của toàn bộ mẫu.

| Ngữ cảnh | Thẻ theo đúng thứ tự | Tập SKU làm chứng | Giá và nhãn đại diện |
|---|---|---|---|
| Q0, H | P10, P20 | P10: {A-X38}; P20: {B-X38} | P10: 480.000đ, nhận 14/01; P20: 490.000đ, nhận 14/01 |
| Q0, D | P40, P20 | P40: {D-X38}; P20: {B-X38} | P40: 470.000đ, nhận 14/01; P20: 490.000đ, nhận 16/01 |
| Q0, H, nhận chậm nhất 15/01 18:00 | P10, P20 | A-X38; B-X38 | Cả hai đáp ứng thời hạn |
| Q0, D, nhận chậm nhất 15/01 18:00 | P40 | D-X38 | B-X38 bị loại do không kịp, không phải do ngoài vùng |
| Q0, H, lượng 2 | P20 | B-X38 | P10 không đủ lượng 2; không lấy A-X39 để bù |
| Q0, O | Không có thẻ đủ điều kiện | Rỗng đã xác nhận | Giữ nguyên điều kiện; giải thích không có phương án giao mẫu |
| Q0, U | Yêu cầu bổ sung nơi nhận | Chưa xác nhận tập đủ điều kiện | Không trình bày số 0 như kết luận không có hàng |

Với U, có thể hiển thị khu vực khám phá riêng gồm P10, P20 và P40 theo tiêu chí đã biết, gắn rõ “cần địa chỉ để kiểm tra giao”. Đó không phải tập “có thể mua” đã xác nhận; bài này không cho phép cộng ba thẻ đó vào số đếm chính hay bật cam kết giao. Nếu thiết kế chỉ yêu cầu nhập nơi nhận trước khi trả kết quả, vẫn đạt hợp đồng, miễn không biến trạng thái thiếu ngữ cảnh thành kết quả rỗng đã xác nhận.

### 3.3. Kiểm tra số đếm theo đơn vị đã chốt

Kết quả Q0 tại H có **hai sản phẩm và hai SKU khớp**. Nếu bỏ điều kiện cỡ nhưng vẫn chọn xanh, giá không quá 500.000đ, H, lượng 1 thì:

- P10 có A-X38 và A-X39.
- P20 có B-X38 và B-X39.
- Tổng vẫn là **hai sản phẩm**, nhưng có **bốn SKU khớp**.
- Giá đại diện của P10 là 460.000đ, của P20 là 420.000đ; thứ tự lúc này là P20 rồi P10.

Số đếm cạnh một giá trị bộ lọc trong bài là **số sản phẩm nếu chọn giá trị đó**, giữ các thuộc tính khác và bỏ riêng ràng buộc hiện tại của thuộc tính đang đếm. Với Q0 tại H:

| Bộ lọc đang đếm | Giá trị | Tập sản phẩm làm chứng | Số đếm |
|---|---|---|---:|
| Cỡ, giữ màu xanh | 38 | P10, P20 | 2 |
| Cỡ, giữ màu xanh | 39 | P10, P20 | 2 |
| Màu, giữ cỡ 38 | Xanh | P10, P20 | 2 |
| Màu, giữ cỡ 38 | Trắng | P10 qua A-T38 | 1 |

Không cộng 2 + 2 thành bốn sản phẩm khi chọn cả cỡ 38 và 39. Các tập có phần giao, cần hợp theo ID sản phẩm. Các số đếm này cũng không được lấy từ toàn bộ danh mục chưa xét địa bàn và tồn.

## 4. Chuẩn bị bằng chứng và điều kiện chạy lại

Trước khi chạy từng ca, người kiểm thử ghi mã bộ dữ liệu `CAT-01`, phiên bản chính sách giao `DEL-01`, phiên bản giá `PRICE-01`, thời điểm T0 và trạng thái tồn cơ sở. Khi biến đổi một dữ kiện, ghi rõ phiên bản mới và không để nó tràn sang ca độc lập tiếp theo.

Mẫu biên bản gọn:

| Trường | Nội dung cần lưu |
|---|---|
| Mã ca và loại ca | Độc lập hay tiếp nối; điều kiện khởi tạo |
| Đầu vào chuẩn hóa | Truy vấn, màu, cỡ, giá, số lượng, địa bàn, thời hạn nhận, lựa chọn sắp xếp |
| Phiên bản/ngữ cảnh | Mã yêu cầu hoặc thế hệ truy vấn, dữ liệu và thời điểm đánh giá |
| Kỳ vọng cấp thẻ | ID sản phẩm, thứ tự, số đếm, giá và nhãn giao |
| Bằng chứng cấp lựa chọn | SKU hoặc tập SKU khớp, phương án thực hiện, lý do đạt/không đạt |
| Hành động tiếp theo | Mở chi tiết, đổi biến thể, thêm giỏ hoặc xác nhận đơn |
| Tác động nghiệp vụ | Lượng giữ mới, số đơn, tiền dự kiến/đã thu, khoản hoàn nếu thuộc ca đó |
| Kết quả | Đạt/không đạt/chưa chạy; sai lệch và bằng chứng tái hiện |

Ảnh màn hình giúp chứng minh nhãn; dữ liệu đọc lại hoặc bằng chứng được nhóm cung cấp giúp chứng minh SKU và tác động. Không có ảnh nào tự chứng minh “không thu trùng” nếu chưa đối chiếu giao dịch. Không cần mở dữ liệu thật của khách hoặc lưu đầy đủ địa chỉ, số điện thoại để chạy dữ liệu mẫu.

Tránh chạy toàn bộ ca trên một giỏ đã thay đổi nhiều lần rồi giải thích kết quả theo trí nhớ. Một ca độc lập phải có điều kiện đầu vào độc lập. Một ca nhiều bước phải đánh số thứ tự và nêu trạng thái chuyển tiếp cụ thể.

## 5. Chạy ma trận địa chỉ, biến thể và giá

### 5.1. Các ca độc lập chính

| Mã | Đầu vào hoặc thay đổi so với Q0 | Kỳ vọng có thể nghiệm thu |
|---|---|---|
| S01 | H, lượng 1, không hạn nhận | P10 rồi P20; chứng cứ A-X38/B-X38; giá 480.000đ/490.000đ; không có giữ tồn |
| S02 | D, lượng 1, không hạn nhận | P40 rồi P20; chứng cứ D-X38/B-X38; ngày nhận 14/01 và 16/01; P10 không xuất hiện |
| S03 | H, thêm hạn 15/01 18:00 | Giữ P10/P20; không loại hàng chỉ vì có ngày giao khác ngày đặt |
| S04 | D, thêm hạn 15/01 18:00 | Chỉ P40; B-X38 loại vì giao muộn hơn hạn |
| S05 | D, hạn bằng đúng 16/01 18:00 | P40 rồi P20; B-X38 đạt tại dấu bằng |
| S06 | H, đổi thành cỡ 39 | P20 giá 420.000đ rồi P10 giá 460.000đ; mở đúng B-X39/A-X39 |
| S07 | H, đổi thành trắng/cỡ 38 | Chỉ P10 qua A-T38, giá 430.000đ |
| S08 | H, xanh, chọn cỡ 38 hoặc 39 | Hai thẻ P20 rồi P10; bốn SKU khớp; không có bốn thẻ trùng |
| S09 | H, giữ Q0 nhưng lượng 2 | Chỉ P20; A-X38 còn một nên không đủ; số lượng nhập vẫn là 2 |
| S10 | H, Q0 nhưng trần 480.000đ | Chỉ P10; A-X38 đạt đúng trần; B-X38 vượt trần |
| S11 | H, Q0 nhưng trần 479.999đ | Tập đã xác nhận rỗng; không dùng A-X39 giá 460.000đ hay A-T38 giá 430.000đ để giữ P10 |
| S12 | O, đủ dữ kiện | Tập rỗng đã xác nhận; không nới địa bàn, màu hoặc cỡ một cách âm thầm |
| S13 | U, chưa có địa bàn | Trạng thái cần bổ sung nơi nhận; không khẳng định không giao được và không có số đếm mua được đã xác nhận |
| S14 | H, dịch vụ khả năng giao giả lập lỗi cho mọi đề xuất | Thông báo chưa kiểm tra được; không ghi kết quả lỗi thành “0 sản phẩm” |
| S15 | H, yêu cầu tìm chính xác F-X38 | Không trả hàng ẩn, giá, tồn hoặc lý do “đang ẩn”; kết quả/gợi ý/số đếm không làm lộ SKU |
| S16 | H, bỏ màu và cỡ, giữ giày, giá <=500.000đ, lượng 1 | Hai thẻ P20 rồi P10; P10 có ba SKU hợp lệ, P20 hai; P50 vẫn bị loại do hết tồn |

S16 có năm SKU khớp nhưng hai sản phẩm. Giá đại diện P20 là 420.000đ và P10 là 430.000đ. P30 vượt trần, P40 ngoài vùng H, P50 không đủ tồn và P60 không công bố. Cần ghi đủ các căn cứ này trước khi đánh lỗi số đếm.

### 5.2. Ca biến đổi dữ liệu để bắt lỗi ghép biến thể

S17 khởi tạo từ CAT-01 rồi đổi duy nhất tồn A-X38 từ 1 thành 0. Q0 tại H chỉ còn P20. P10 vẫn có xanh/cỡ 39 và trắng/cỡ 38, nhưng **không có SKU xanh/cỡ 38 còn lượng mua**. Nếu P10 vẫn hiện với nút mua, giá 430.000đ hoặc 460.000đ, đó là lỗi ghép bằng chứng hoặc chọn đại diện ngoài tập khớp.

S18 khởi tạo lại CAT-01, không dùng trạng thái S17. Tại D, Q0 vẫn loại P10 vì A-X38 không phục vụ D, dù A-X39 và A-T38 có giao D. Không được lấy khả năng giao của hai SKU kia cho SKU A-X38.

S19 khởi tạo lại CAT-01 rồi thay duy nhất giá B-X38 thành 500.000đ. Q0 tại H vẫn có P10/P20. Thay tiếp giá đó thành 500.001đ trong **bước tiếp nối** thì chỉ còn P10. Giá thấp của B-X39 không cứu được P20 khi cỡ 38 vẫn là bắt buộc.

Ba ca này kiểm tra ba dạng ghép sai khác nhau: tồn, giao và giá. Chỉ có ca S17 đạt không chứng minh hai loại còn lại đã đúng.

### 5.3. Đầu vào không hợp lệ

S20 dùng H nhưng số lượng bằng 0, âm hoặc không phải số nguyên theo đơn vị bán một đôi. Hệ thống yêu cầu sửa đầu vào, không tự đặt thành 1 rồi hiển thị như đã áp dụng đúng yêu cầu. Mã địa bàn không hợp lệ cũng không được tự thay bằng H để có kết quả đẹp.

Đây là lỗi đầu vào, không phải kết quả nghiệp vụ “không có sản phẩm”. Biên bản phải phân biệt điều kiện từ chối xử lý với kết luận rỗng sau khi đã xử lý đầy đủ.

## 6. Nghiệm thu đổi địa chỉ và chọn biến thể trong hành trình

### 6.1. Giữ đúng thế hệ truy vấn khi đổi nơi nhận

Chạy chuỗi T01 trên dữ liệu cơ sở:

1. Khách gửi Q0 với H, đánh số ngữ cảnh `Q-H-1`.
2. Khi phản hồi còn chờ, khách đổi sang D và gửi `Q-D-2`.
3. Phản hồi Q-D-2 đến trước, giao diện có P40 rồi P20, nhãn D và các ngày nhận tương ứng.
4. Phản hồi Q-H-1 đến muộn.

Kết quả cuối vẫn thuộc D: không chèn lại P10, không đổi giá/ngày nhận theo H và không cho số đếm H đứng cạnh địa chỉ D. Có thể hủy yêu cầu cũ hoặc bỏ qua kết quả cũ; bộ ca chỉ yêu cầu kết quả quan sát nhất quán, không áp đặt cách cài đặt.

Nếu khách đổi liên tục H → D → H thì lần H cuối là một ngữ cảnh mới, không chỉ vì tên địa bàn giống mà cho phản hồi H đầu tiên thắng. Số lượng, thời hạn và phiên bản tồn có thể đã khác.

### 6.2. Bảo toàn lựa chọn khi mở chi tiết

T02 bắt đầu từ S01, khách mở thẻ P10:

- Trang chi tiết chọn A-X38, hoặc chỉ rõ cần xác nhận đúng biến thể đang khớp. Không âm thầm chuyển sang A-T38 vì rẻ hơn.
- Màu, cỡ, giá 480.000đ và địa bàn H thống nhất với bằng chứng của thẻ.
- Nếu dữ liệu vẫn cùng phiên bản, không có lý do báo “không tìm thấy” chỉ vì trang chi tiết quên đầu vào.
- Nếu dữ liệu mới đã đổi, trang chi tiết được cập nhật nhưng phải giải thích đúng; kết quả tìm cũ không buộc cửa hàng giữ lời hứa chưa cam kết.

T03 tiếp nối T02: khách đổi từ A-X38 sang A-X39. Giá được tính lại thành 460.000đ, cỡ thành 39. Việc đổi đó có thể hợp lệ để khám phá nhưng không được tiếp tục gắn nhãn “khớp cỡ 38”. Khi thêm giỏ, dòng phải mang A-X39; không chỉ lưu P10 rồi để khâu sau tự chọn một SKU.

T04 chạy độc lập tại D. Khách mở P20/B-X38, đang thấy nhận 16/01. Nếu khách thêm thời hạn nhận trước 15/01 18:00, hệ thống cho biết lựa chọn này không đáp ứng và không báo đã bảo đảm nhận kịp. Có thể đề xuất D-X38 nếu khách muốn xem, nhưng không tự thay mẫu hoặc thêm vào giỏ hộ khách.

### 6.3. Khi đổi địa chỉ làm hỏng một phần giỏ

T05 tạo một giỏ chưa chấp nhận gồm A-X38 và B-X38, mỗi dòng lượng 1, nơi nhận H. Khách đổi sang D:

- A-X38 không còn phương án giao; giữ dấu vết dòng để khách hiểu vấn đề, không âm thầm đổi thành A-X39.
- B-X38 vẫn giao D, hẹn 16/01 khi không có ràng buộc hạn nhận.
- Nếu khách chọn bỏ A và mua B, hệ thống tính lại tổng cùng mọi điều kiện ưu đãi/phí áp dụng cho giỏ mới. Không tái dùng tổng tiền của giỏ trước khi đổi.
- Không phát sinh đơn, giữ tồn hoặc thu tiền chỉ do thao tác đổi địa chỉ hay xem lại giỏ.

Nếu đơn đã được chấp nhận thì đổi địa chỉ là yêu cầu thay đổi cam kết riêng. Không chạy lại chính sách tìm kiếm rồi tự hủy đơn cũ, mất quyền ưu đãi hoặc ghi khoản hoàn. Phải theo quy trình và quyền đã chốt của giao dịch đó.

## 7. Dùng sơ đồ để kiểm tra điểm nào thật sự tạo cam kết

```mermaid
flowchart TD
    A["Nhận truy vấn, biến thể, lượng và nơi nhận"] --> B{"Đầu vào và ngữ cảnh đủ?"}
    B -->|"Chưa đủ"| C["Yêu cầu bổ sung, chưa kết luận rỗng"]
    B -->|"Đủ"| D["Loại hàng không công bố"]
    D --> E["Đánh giá cùng SKU và phương án thực hiện"]
    E --> F{"Có tập đủ điều kiện?"}
    F -->|"Không"| G["Giữ điều kiện, giải thích và gợi ý có kiểm soát"]
    F -->|"Có"| H["Gom thẻ, chọn đại diện, đếm và sắp xếp"]
    H --> I["Bỏ phản hồi cũ, hiển thị đúng ngữ cảnh hiện tại"]
    I --> J["Khách chọn đúng biến thể và đưa vào giỏ"]
    J --> K["Tính lại giỏ và yêu cầu khách xác nhận"]
    K --> L{"Chấp nhận được lượng và điều kiện mới?"}
    L -->|"Không"| M["Không giữ hay thu mới; nêu phần bị ảnh hưởng"]
    L -->|"Có"| N["Ghi một cam kết, giữ lượng và trả kết quả"]
    N --> O["Theo dõi tiền và thực hiện đơn"]
```

Sơ đồ không yêu cầu giao diện phải hỏi địa chỉ ở cùng một màn hình. Nó yêu cầu kiểm tra đủ dữ kiện trước lời khẳng định có thể mua; đồng thời tách rõ hiển thị phù hợp với **điểm chấp nhận tạo cam kết**.

Trong hợp đồng mẫu, chấp nhận đơn ghi nhận đơn và giữ tồn trong cùng một kết quả nghiệp vụ thành công. Nếu không đủ lượng tại thời điểm đó thì yêu cầu bị từ chối, không trả một đơn đã được chấp nhận rồi để lượng giữ bằng 0 mà không có quy trình riêng. Không mặc định đây là cách mọi doanh nghiệp vận hành; đó là giả định cần giữ ổn định cho bộ ca đang nghiệm thu.

## 8. Kiểm tra chiếc cuối, gửi lại và dữ liệu tìm đã cũ

### 8.1. Hai khách cùng nhìn thấy A-X38

C01 khởi tạo A-X38 còn một, H, hai khách K1/K2 đều chạy S01 trước khi có giữ chỗ. Cả hai cùng thấy P10 là **đúng theo dữ liệu tìm tại thời điểm đó**. Sau đó hai khách cùng xác nhận mua một A-X38 tại điểm chấp nhận.

Hai kết quả có thể xảy ra tùy thứ tự quyết định: K1 thành công/K2 thất bại hoặc ngược lại. Điều phải bất biến:

- Tổng lượng cam kết mới cho A-X38 không vượt 1.
- Yêu cầu thua không có khoản thu thành công hay lượng giữ mới treo cho A-X38.
- Không đổi yêu cầu thua sang A-X39 hoặc A-T38 mà chưa có lựa chọn của khách.
- Kết quả tìm sau cập nhật không tiếp tục khẳng định A-X38 mua được theo tồn mới; không bắt buộc biến mọi ảnh chụp cũ thành lời hứa giữ hàng.

Biên bản C01 phải đối chiếu kết quả của cả hai khách và lượng giữ/khả dụng sau quyết định. Chỉ kiểm “khách 1 đặt được” là thiếu một nửa bằng chứng.

### 8.2. Yêu cầu chấp nhận đơn bị gửi lại

C02 độc lập với C01. K1 xác nhận giỏ chỉ có A-X38 tại H, lượng 1, mã yêu cầu `REQ-101`. Lần đầu thành công tạo đơn `OD-101`, giữ một A-X38. Khách chưa thấy phản hồi nên gửi lại cùng mã và cùng nội dung:

| Sự kiện | Kỳ vọng |
|---|---|
| Nhận lại REQ-101, nội dung không đổi | Trả kết quả gắn đúng OD-101; không tạo đơn hoặc giữ thêm |
| Sau thành công, tìm kiếm không còn A-X38 | Không dùng việc hết tồn mới để phủ nhận kết quả thành công đã có của REQ-101 |
| REQ-101 được gửi với lượng 2 hoặc địa bàn D | Nhận diện xung đột nội dung; không coi là yêu cầu cũ đã được chấp nhận |
| Khách thực sự muốn mua thêm bằng yêu cầu mới | Đánh giá tồn và điều kiện hiện tại; không nhân bản quyền giữ từ đơn trước |

Chống lặp không chỉ là vô hiệu hóa nút bấm. Bằng chứng cần chứng minh một ý định đã thành công không sinh hai cam kết khi phản hồi chậm, kết nối lại hoặc khách tải lại trang.

### 8.3. Giá hoặc phạm vi giao đổi trước chấp nhận

C03 chạy độc lập: S01 trả A-X38 giá 480.000đ. Trước khi chấp nhận đơn, giá đổi thành 520.000đ. Khách vẫn có giới hạn tìm 500.000đ:

- Không thu 520.000đ mà vẫn báo “đúng giá đã tìm”.
- Cập nhật giá, nêu vượt điều kiện đã chọn; khách quyết định sửa điều kiện hoặc bỏ lựa chọn.
- Giỏ hiển thị giá mới không tự chứng minh khách đã xác nhận giao dịch mới. Cần bằng chứng xác nhận phù hợp trước khi tạo nghĩa vụ tiền.

C04 chạy độc lập: phạm vi giao của A-X38 tại H bị chặn trước chấp nhận. Yêu cầu mới không vượt kiểm tra vì ảnh chụp tìm còn cũ. Nếu đã có OD-101 được chấp nhận trước mốc chặn thì cách xử lý nghĩa vụ cũ không được suy ra từ C04; phải xét chính sách cam kết riêng, tránh hủy sai hoặc bỏ khoản tiền đã nhận.

## 9. Sản phẩm mẫu: bộ nghiệm thu từ kết quả tìm đến hoàn một phần

Ca F01 là ca tiền độc lập, khởi tạo lại CAT-01 tại H. Không cộng lượng hoặc tiền từ C01/C02 vào đây. Nó chứng minh lý do cần giữ danh tính dòng và giá đã chấp nhận, không biến bài tìm kiếm thành bài hạch toán tổng quát.

### 9.1. Dữ kiện giao dịch

Khách chọn A-X38 giá 480.000đ từ kết quả Q0. Khách chủ động mua thêm phụ kiện `X-01` giá 320.000đ từ khu vực khác; X-01 **không thuộc danh mục giày và không tham gia số đếm tìm kiếm ở trên**. Cả hai dòng lượng 1, giao được H, còn đủ tồn.

Mã `SAVE80` giảm 80.000đ cho tiền hàng giỏ đạt từ 800.000đ. Khách đủ quyền dùng, không có ưu đãi khác. Cửa hàng phân bổ giảm theo tỷ trọng giá tiền hàng và không thu hồi ưu đãi của dòng giữ lại khi chấp thuận trả một phần. Không có thuế tách riêng, phí giao, điểm thưởng hoặc nhiều nguồn tiền. Trong bộ số này không phát sinh phần lẻ cần làm tròn.

| Dòng | Tiền trước giảm | Phân bổ giảm | Tiền thực trả |
|---|---:|---:|---:|
| A-X38 × 1 | 480.000đ | 80.000 × 480.000 / 800.000 = 48.000đ | 432.000đ |
| X-01 × 1 | 320.000đ | 32.000đ | 288.000đ |
| Tổng | 800.000đ | 80.000đ | 720.000đ |

Giá tìm kiếm của A-X38 vẫn là 480.000đ theo hợp đồng ban đầu. 432.000đ là thực trả sau phân bổ của **giỏ đủ điều kiện đã được xác nhận**, không phải giá tìm dùng cho mọi khách hay cho giỏ chỉ có A-X38.

### 9.2. Chuỗi bằng chứng đầu-cuối

| Bước | Sự kiện | Kết quả cần quan sát |
|---|---|---|
| F01-1 | Q0 tại H | P10 qua A-X38; giá 480.000đ; chưa giữ tồn |
| F01-2 | Chọn A-X38 và chủ động thêm X-01 | Hai dòng đúng SKU, lượng 1; tạm tính 800.000đ |
| F01-3 | Áp SAVE80 và xác nhận tổng | Quyền ưu đãi hợp lệ, tổng 720.000đ; lưu phân bổ 48.000đ/32.000đ |
| F01-4 | Chấp nhận bằng mã REQ-F01 | Một đơn OD-F01, giữ đúng lượng từng SKU; gửi lại cùng mã/nội dung không nhân bản |
| F01-5 | Nhận bằng chứng thanh toán thành công | Một khoản thu 720.000đ; thông báo kết quả lặp không tăng số đã thu |
| F01-6 | Hai dòng giao thành công | Ghi đúng lượng đã giao; tìm kiếm hiện tại không sửa giá đơn cũ |
| F01-7 | Khách trả A-X38, được chấp thuận theo chính sách mẫu | Một nghĩa vụ hoàn tiền hàng 432.000đ; X-01 tiếp tục được giữ với thực trả 288.000đ |
| F01-8 | Gửi yêu cầu hoàn RF-F01, chưa có kết quả chắc chắn | Ghi đang xử lý hoặc cần đối soát; chưa báo đã hoàn và không tạo hoàn thứ hai chỉ vì chờ lâu |
| F01-9 | Bên thanh toán xác nhận RF-F01 thành công, kết quả đến hai lần | Một khoản hoàn thành công 432.000đ; tổng hoàn không tăng lần hai; tiền thu ròng 288.000đ |

Giả sử sau mua A-X38 đang có giá tìm 520.000đ hoặc bị ngừng bán. Hai thay đổi đó không làm quyền hoàn của F01 thành 520.000đ, 480.000đ hay 0. Căn cứ là dòng đã mua, lượng được chấp thuận trả, thực trả phân bổ và hoàn lũy kế, không phải danh sách kết quả hiện tại.

Khoản giữ lại đối chiếu: `720.000 − 432.000 = 288.000đ`. Không vừa hoàn 432.000đ vừa thu lại 32.000đ ưu đãi của X-01, vì chính sách mẫu bảo lưu phần ưu đãi của dòng giữ. Không suy rộng quy tắc này sang doanh nghiệp khác khi chưa chốt chính sách; trong bộ ca này đó là đầu vào bắt buộc.

### 9.3. Nhánh địa chỉ đổi trước khi chấp nhận

F02 độc lập: giỏ A-X38 + X-01 ở H còn chưa chấp nhận, khách đổi sang D. Giả định X-01 giao được D với giá 320.000đ, phí 0; A-X38 không giao được D. Nếu khách bỏ A và chọn chỉ mua X-01:

- Tiền hàng mới là 320.000đ, không còn đạt ngưỡng 800.000đ.
- Không áp SAVE80; tổng cần xác nhận là 320.000đ, không phải 288.000đ của phân bổ đơn cũ.
- Chỉ sau khách xác nhận tổng mới và đơn được chấp nhận mới giữ/thu cho giao dịch mới.

F02 là **tính lại giỏ trước cam kết**. F01 là **hoàn một phần sau mua**. Hai kết quả tiền khác nhau đều đúng vì điểm quyết định khác nhau; không dùng một phép tính chung cho cả hai.

### 9.4. Sản phẩm bàn giao và lý do thiết kế

Bộ CAT-01, Q0, S01–S20, T01–T05, C01–C04 và F01/F02 tạo thành sản phẩm mẫu. Bảng sau là phần hợp đồng chuyển tiếp đi kèm biên bản mục 4, không phải báo cáo đã chạy trên một cửa hàng thật. Mỗi dòng chỉ được đánh đạt sau khi thu đủ bằng chứng; các nhánh độc lập không dùng chung lượng giữ hoặc khoản thu.

| Mã bàn giao | Cho trước | Khi | Thì và bằng chứng tối thiểu |
|---|---|---|---|
| NT-01 | CAT-01, Q0, H, chưa có giữ chỗ | Chạy S01 rồi mở P10 theo T02 | P10/480.000đ trước P20/490.000đ; A-X38 làm chứng và được chuyển đúng sang chi tiết; lượng giữ mới bằng 0 |
| NT-02 | CAT-01 khởi tạo lại, Q-H-1 còn chờ | Khách đổi D; Q-D-2 trả trước Q-H-1 | Kết quả cuối P40/P20, giá 470.000đ/490.000đ, nhãn/ngày giao/số đếm đều thuộc D; bằng chứng lưu thế hệ cả hai phản hồi |
| NT-03 | F01 độc lập, A-X38 và X-01 mỗi dòng một, đủ quyền SAVE80 | Khách xác nhận 720.000đ rồi REQ-F01 được chấp nhận | Một OD-F01, giữ đúng hai dòng, phân bổ giảm 48.000đ/32.000đ; một khoản thu 720.000đ khi có kết quả thành công |
| NT-04 | REQ-F01 đã thành công | Gửi lại đúng mã/nội dung hoặc nhận lại thông báo thanh toán | Gắn đúng OD-F01, không thêm lượng giữ/đơn/thu; đối chiếu mã giao dịch và lượng tác động, không chỉ câu báo thành công |
| NT-05 | F01 đã giao hai dòng, chấp thuận trả A-X38 | RF-F01 đang chờ rồi nhận thành công hai lần | Trước xác nhận chưa ghi đã hoàn; sau xác nhận chỉ hoàn 432.000đ một lần, thu ròng 288.000đ; lưu dòng, lượng trả và tham chiếu hoàn |
| NT-06 | F02 độc lập, chưa chấp nhận, giỏ đổi H sang D | Khách bỏ A và chọn mua riêng X-01 | Tổng mới 320.000đ, không dùng 288.000đ của F01; cần xác nhận tổng mới trước giữ/thu; phản hồi tìm cũ không phục hồi dòng bị bỏ |

Bốn quyết định thiết kế cần được bảo vệ khi sửa sản phẩm:

1. **Lưu lựa chọn làm chứng, không chỉ thẻ.** P10 có thể còn SKU rẻ và còn tồn nhưng không có đúng xanh/38; tập ID khớp giúp bắt lỗi mà tên sản phẩm không thể chỉ ra.
2. **Gắn kết quả với thế hệ ngữ cảnh.** Cùng H ở hai thời điểm vẫn có thể khác lượng, hạn nhận và phiên bản giá; vì thế đối chiếu mã yêu cầu và đầu vào thay vì chỉ so tên địa bàn.
3. **Tách ca khám phá khỏi cam kết.** S01 có thể đúng cho hai khách cùng lúc, nhưng C01 chỉ cho một lượng được chấp nhận; bằng chứng tìm và bằng chứng giữ tồn trả lời hai câu hỏi khác nhau.
4. **Giữ tiền theo giao dịch gốc.** NT-05 bám phân bổ F01 để trả đúng 432.000đ, trong khi NT-06 tính lại giỏ thành 320.000đ; dùng chung một phép tính sẽ làm sai ít nhất một quyền lợi.

**Nhánh ngoại lệ phải bàn giao:** Nếu dịch vụ kiểm tra giao lỗi ở giữa hành trình, không đánh ca là tập rỗng đạt hay tự dùng địa bàn H dự phòng. Giữ đầu vào hiện tại, ghi “chưa kiểm tra được”, không tạo cam kết mới dựa trên lời hứa chưa xác nhận; sau khôi phục chạy lại đúng ngữ cảnh với mã yêu cầu mới và thu bằng chứng. Nếu một đơn đã được chấp nhận trước lỗi, xử lý nghĩa vụ cũ theo giao dịch đó, không chạy nhánh lỗi tìm kiếm để tự hủy. Lỗi này khác C01: ở C01 đã có kết quả tồn có thẩm quyền cho bên thắng/thua; ở đây dữ kiện giao vẫn chưa xác định.

## 10. Viết tiêu chí nghiệm thu để nhóm khác tự tái hiện

Các tiêu chí sau dùng dữ liệu và chính sách đã nêu, không cần người viết đứng cạnh giải thích:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC01 | CAT-01, Q0, H | Thực hiện tìm kiếm | Có đúng P10/P20, đúng thứ tự và A-X38/B-X38 làm chứng; không phát sinh giữ |
| AC02 | CAT-01, Q0, D | Thực hiện tìm kiếm | Có P40/P20; P10 không được cứu bằng phương án giao của A-X39 |
| AC03 | Q0, D, hạn 15/01 18:00 | Đánh giá giao | Chỉ P40; B-X38 có giao nhưng không kịp được phân biệt với ngoài vùng |
| AC04 | Q0, D, hạn 16/01 18:00 | Đánh giá tại biên | B-X38 đạt vì đúng hạn được bao gồm |
| AC05 | Q0, địa bàn U chưa xác định | Chưa đủ ngữ cảnh | Yêu cầu bổ sung, không báo không giao được hay số 0 đã xác nhận |
| AC06 | Đủ đầu vào nhưng dịch vụ giao bị lỗi giả lập | Tìm kiếm | Hiển thị chưa kiểm tra được; không đưa lỗi vào thống kê kết quả rỗng nghiệp vụ |
| AC07 | A-X38 hết lượng, các SKU anh em còn tồn | Chạy Q0 tại H | P10 bị loại; không ghép xanh từ A-X39 và cỡ 38 từ A-T38 |
| AC08 | Q0, H, lượng 2 | Tìm kiếm | Chỉ P20; không giảm lượng thành 1 để giữ P10 trong tập |
| AC09 | Q0, H, trần 480.000đ rồi 479.999đ | Chạy hai ca độc lập | Ca đầu có P10; ca sau rỗng; không lấy giá biến thể sai cỡ hoặc sai màu |
| AC10 | H → D với phản hồi H đến sau | Nhận hai phản hồi | Tập, nhãn, giá và số đếm cuối đều thuộc ngữ cảnh D hiện tại |
| AC11 | Thẻ P10 chứng minh bằng A-X38 | Mở chi tiết và thêm giỏ | Giữ hoặc yêu cầu xác nhận đúng lựa chọn; không tự đổi SKU rẻ hơn |
| AC12 | Khách chọn A-X39 trên chi tiết | Thêm giỏ | Dòng giỏ là A-X39, cỡ 39, giá theo ngữ cảnh mới; không giữ nhãn khớp cỡ 38 |
| AC13 | Hai khách cùng nhìn thấy chiếc cuối A-X38 | Cùng chấp nhận mua lượng 1 | Chỉ một lượng được cam kết; yêu cầu thua không thu hoặc giữ thêm |
| AC14 | REQ-101 đã thành công | Gửi lại cùng mã/cùng nội dung hoặc đổi nội dung | Trường hợp đầu gắn OD-101 không nhân bản; trường hợp sau xung đột không thừa hưởng kết quả cũ |
| AC15 | F01 thu 720.000đ và trả A-X38 được chấp thuận | Hoàn và nhận kết quả lặp | Chỉ hoàn 432.000đ một lần; còn 288.000đ của X-01; giá tìm mới không sửa phép tính |
| AC16 | F02 chưa chấp nhận và bỏ A do đổi địa bàn | Khách chọn chỉ mua X-01 | Tính lại thành 320.000đ, không giữ phân bổ 288.000đ; yêu cầu xác nhận trước cam kết |
| AC17 | SKU F-X38 không công bố | Tìm chính xác hoặc xem gợi ý/số đếm | Không lộ SKU, giá, tồn hoặc trạng thái ẩn qua kênh công khai |
| AC18 | H, bỏ cỡ, vẫn xanh và <=500.000đ | Đếm/gom/sắp xếp | Hai sản phẩm, bốn SKU; P20 giá 420.000đ đứng trước P10 giá 460.000đ |

Nếu kết quả không đúng, biên bản lỗi phải nêu sai ở lớp nào. Ví dụ “S17 vẫn trả P10 qua A-T38” hữu ích hơn “tìm kiếm sai”. Phải ghi rõ mã dữ liệu, ngữ cảnh nơi nhận, lựa chọn biến thể, kỳ vọng và bằng chứng thực tế; không chỉ dán một ảnh không có đầu vào.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục trong buổi thực hành |
|---|---|---|
| Chỉ so danh sách tên sản phẩm | P10 vẫn đúng tên dù đại diện là SKU sai | So tập SKU làm chứng, giá, thuộc tính và nơi nhận trên cùng lựa chọn |
| Dùng tên thành phố thay vùng đã cấu hình | Không tái hiện được ca giao, dễ hứa quá phạm vi | Dùng mã H/D/O và phiên bản bản đồ mẫu |
| Coi chưa nhập địa chỉ là không phục vụ | Khách bị từ chối giả; thống kê rỗng sai | Tách thiếu ngữ cảnh, lỗi dịch vụ và phủ định đã xác nhận |
| Kiểm màu, cỡ, giá, giao ở các dòng khác nhau | Một thẻ không có lựa chọn thật sự mua được | Dùng cùng SKU/phương án thực hiện làm chứng cho toàn bộ phép hội |
| So số SKU với số thẻ sản phẩm | Báo lỗi giả hoặc bỏ lọt gộp/trùng | Ghi rõ hai đơn vị và đếm sau gom theo hợp đồng |
| Chỉ đổi địa chỉ khi mọi phản hồi đã xong | Bỏ lọt phản hồi cũ ghi đè dữ kiện mới | Giả lập thứ tự đến đảo ngược và kiểm đủ nhãn/số đếm/kết quả |
| Dùng ca nối tiếp mà không reset | Tồn hoặc giá do ca trước làm sai kỳ vọng ca sau | Đánh dấu độc lập/tiếp nối, khởi tạo đúng phiên bản trước từng ca |
| Chỉ thử một khách mua chiếc cuối | Không chứng minh được bảo vệ lượng cam kết | Đối chiếu cả hai yêu cầu, lượng giữ và tác động tiền sau quyết định |
| Gọi yêu cầu hoàn là đã hoàn | Thông báo sai và có nguy cơ hoàn trùng | Theo dõi nghĩa vụ, yêu cầu, tham chiếu và bằng chứng kết quả thực tế |
| Dùng tổng giỏ mới để hoàn đơn cũ | Thu hồi ưu đãi hoặc hoàn sai số đã trả | Phân biệt F01 sau cam kết với F02 trước cam kết |

Không xem một ảnh chụp tìm kiếm tại T0 là bằng chứng giá, tồn hoặc giao phải bất biến đến vô hạn. Điều nghiệm thu là **ngữ nghĩa và tác động đúng tại mỗi điểm quyết định**, cùng thông báo rõ khi ngữ cảnh thay đổi.

## Bài thực hành

### Bài 1. Xây dựng kỳ vọng theo địa bàn và số lượng

Khởi tạo CAT-01. Mỗi ý là một ca độc lập. Tất cả tìm giày xanh, cỡ 38, giá không quá 500.000đ, chỉ hiện có thể mua, sắp xếp giá tăng dần.

1. Tại D, lượng 2, không hạn nhận: trả những sản phẩm nào, SKU nào, thứ tự nào?
2. Tại D, lượng 2, hạn nhận 15/01 18:00: tập thay đổi thế nào? Nêu đúng lý do B-X38 không đạt.
3. Tại H, lượng 1, trần giảm xuống 470.000đ: có được giữ P10 vì A-X39 giá 460.000đ không?
4. Chưa có địa bàn U: bằng chứng nào còn thiếu để khẳng định ba ứng viên P10/P20/P40 mua được?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. P40/D-X38 giá 470.000đ rồi P20/B-X38 giá 490.000đ. Cả hai đủ lượng 2, giao D; ngày nhận lần lượt 14/01 và 16/01. P10/A-X38 không phục vụ D và cũng chỉ còn một, nhưng không cần biến lý do loại thành thông báo liệt kê mọi dữ kiện.
2. Chỉ còn P40/D-X38. B-X38 có phương án giao D nhưng ngày 16/01 vượt hạn 15/01; không được diễn giải là hoàn toàn không giao đến D.
3. Không. Không còn sản phẩm đủ điều kiện: A-X38 giá 480.000đ vượt trần, A-X39 sai cỡ, A-T38 sai màu; D-X38 không giao H; E hết tồn; B/C vượt trần; F không công bố.
4. Thiếu nơi nhận đủ để xác định phương án thực hiện và ngày giao. Có thể nhận diện ứng viên theo điều kiện đã biết nhưng chưa có tập mua được xác nhận. Nếu còn yêu cầu hạn nhận thì cũng phải đánh giá lời hứa giao cho nơi nhận đó, không chỉ kiểm vùng có/không.

</details>

### Bài 2. Thiết kế ca bắt lỗi trong hành trình

Nhóm phát triển báo đã sửa ba lỗi: “đổi địa chỉ không làm đổi thẻ”, “mở chi tiết luôn chọn biến thể rẻ nhất”, “cỡ và màu được lọc riêng trên sản phẩm”. Dùng CAT-01 để đề xuất ba ca tối thiểu:

1. Một ca H → D với phản hồi đến ngược thứ tự, ghi kỳ vọng cuối.
2. Một ca mở chi tiết từ Q0/H, ghi SKU phải giữ và SKU rẻ hơn nhưng không được tự chọn.
3. Một ca thay tồn A-X38 bằng 0, ghi cách phát hiện lỗi ghép biến thể còn lại.
4. Với mỗi ca, nêu một loại bằng chứng ngoài tên sản phẩm mà người nghiệm thu phải thu.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Gửi Q-H-1 rồi Q-D-2; cho D trả trước, H trả sau. Kết quả cuối D có P40 rồi P20, giá 470.000đ/490.000đ, ngày 14/01/16/01, không có P10. Nhãn địa bàn, số đếm và các hành động tiếp theo cũng thuộc D.
2. Q0/H chọn P10 qua A-X38 giá 480.000đ. Mở chi tiết phải duy trì hoặc yêu cầu xác nhận đúng A-X38. A-T38 giá 430.000đ không được tự chọn vì trắng; A-X39 giá 460.000đ không được tự chọn vì cỡ 39. Người dùng vẫn được chủ động chuyển nhưng giao diện phải phản ánh thay đổi và dòng giỏ ghi đúng SKU mới.
3. Sau khi đổi duy nhất lượng khả dụng A-X38 thành 0, Q0/H chỉ còn P20. P10 không có SKU xanh/38 đủ lượng; ghép xanh của A-X39 với cỡ 38 của A-T38 là không hợp lệ.
4. Ca đầu cần mã/thế hệ truy vấn và phiên bản địa bàn của phản hồi; ca hai cần mã SKU cùng giá/thuộc tính được chuyển sang chi tiết và giỏ; ca ba cần tập SKU làm chứng và ảnh chụp tồn giả lập. Chỉ ảnh tên P10 không chứng minh được cả ba lỗi đã hết.

</details>

### Bài 3. Phân biệt tìm kiếm, cam kết và hoàn tiền

Dữ kiện độc lập của bài: tại H, A-X38 giá 480.000đ và phụ kiện X-01 giá 320.000đ, mỗi dòng một, còn đủ tồn và giao được. SAVE80 giảm 80.000đ cho tiền hàng từ 800.000đ; khách đủ quyền, giảm phân bổ theo giá trị dòng, không có thuế tách/phí giao/nguồn tiền khác. Khi đã mua rồi trả một phần, ưu đãi phần giữ được bảo lưu. F01 đã xác nhận tổng 720.000đ, lưu giảm A là 48.000đ và X là 32.000đ; một mã/cùng nội dung không tạo giao dịch mới. Với F02 chưa chấp nhận, A không giao D, X vẫn giao D giá 320.000đ và không phí. Các câu sau ghi rõ nhánh tiếp nối hoặc độc lập:

1. Khách chỉ tìm thấy A-X38, chưa xác nhận đơn: lượng giữ mới phải bằng bao nhiêu?
2. Tiếp nối giao dịch F01 đã chấp nhận và thu 720.000đ, khách tải lại trang với cùng mã và nội dung yêu cầu: số đơn, giữ và số đã thu có tăng không?
3. Tiếp nối F01 sau giao, A-X38 được chấp thuận trả. Giá tìm hiện tại là 520.000đ. Tính quyền hoàn A-X38 và tiền hàng còn giữ của X-01; nêu tác động của hai thông báo hoàn thành công trùng nhau.
4. Ca độc lập F02 chưa chấp nhận: đổi sang D, bỏ A-X38 và xác nhận chỉ mua X-01. Tổng mới là bao nhiêu, vì sao khác tiền giữ lại ở ý 3?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Bằng 0. Tìm kiếm chỉ xác nhận phù hợp theo ảnh chụp, không giữ hàng trong hợp đồng mẫu.
2. Không. Trả kết quả gắn đúng đơn cũ; một mã/cùng nội dung không tạo thêm đơn, giữ thêm hoặc thu thêm. Cần đối chiếu tác động nghiệp vụ, không chỉ màn hình tải lại thành công.
3. Hoàn 432.000đ theo thực trả đã phân bổ của A-X38; còn giữ 288.000đ cho X-01. Tổng hoàn thành công chỉ 432.000đ dù kết quả được thông báo hai lần. Giá tìm 520.000đ không sửa quyền hoàn của đơn cũ. Chỉ khi có bằng chứng hoàn thành công mới ghi đã hoàn; trước đó theo dõi đang xử lý hoặc đối soát.
4. 320.000đ. Giỏ mới chỉ còn X-01, không đạt ngưỡng SAVE80 nên không có phân bổ giảm 32.000đ. Ý 3 là đơn đã mua được bảo lưu ưu đãi của phần giữ lại; ý 4 là tính lại một giỏ chưa cam kết, phải cho khách xác nhận tổng mới.

</details>

### Bài 4. Thiết kế nghiệm thu nhiều đề xuất bán và phản hồi đổi lượng

Ca độc lập, không dùng tồn hoặc tiền CAT-01. Thời điểm kiểm tra 20/01/2027 09:00, UTC+07:00. Khách tìm giày xanh/cỡ 38, **đơn giá không quá 500.000đ**, lượng 2, nhận tại vùng R trước hoặc đúng 22/01/2027 18:00. Không có ưu đãi, thuế tách hoặc phí; chỉ xét dữ liệu công khai trong bảng. Một đề xuất phải tự đáp ứng đủ lượng; không cộng tồn nhiều nhà bán, không chia đơn ngầm. Gom một thẻ mỗi sản phẩm; chọn đề xuất đủ điều kiện có đơn giá thấp nhất, rồi sắp thẻ theo giá đó.

| Sản phẩm | Biến thể | Đề xuất/nhà bán | Đơn giá | Tồn khả dụng | Giao tới R |
|---|---|---|---:|---:|---|
| M | M-X38 xanh/38 | M1/S1 | 450.000đ | 1 | 22/01 18:00 |
| M | M-X38 xanh/38 | M2/S2 | 480.000đ | 2 | 22/01 18:00 |
| M | M-X39 xanh/39 | M3/S1 | 410.000đ | 5 | 21/01 18:00 |
| N | N-X38 xanh/38 | N1/S3 | 470.000đ | 3 | Dịch vụ chưa trả kết quả |
| V | V-X38 xanh/38 | V1/S4 | 460.000đ | 2 | 23/01 18:00 |

1. Lập kỳ vọng thẻ được xác nhận, đề xuất làm chứng, đơn giá và tiền hàng cho lượng 2; giải thích vì sao không lấy giá M1 hoặc M3.
2. Ghi trạng thái đúng cho N và V. Có được gọi toàn bộ sản phẩm ngoài M là “không giao R” không?
3. Khách đổi lượng 2 thành 1: truy vấn G2 cho lượng 1 trả trước G1 cho lượng 2. Tính đại diện và giá mới của M; xác định bằng chứng nào ngăn G1 ghi đè G2. Không phát sinh giữ tồn ở cả hai lần tìm.
4. Viết ba Given–When–Then để kiểm: khớp đúng đề xuất tại biên hạn giao; phản hồi lượng cũ; lỗi giao hồi phục thành ngày 21/01 18:00 cho N. Nêu điều kiện khởi tạo để ba ca không làm nhiễu nhau.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Chỉ M có bằng chứng mua được xác nhận: M-X38 qua M2/S2, đơn giá 480.000đ, tiền hàng lượng 2 là 960.000đ. Trần là **đơn giá**, không phải tổng hai đôi. M1 không đủ lượng 2; M3 sai cỡ. Không ghép giá 450.000đ của M1 với tồn của M2 dù cùng biến thể, vì hai đề xuất thuộc nhà bán khác.
2. N chưa xác định khả năng giao, cần thông báo đang/chưa kiểm tra được, không được dùng làm kết quả mua được đã xác nhận hay ghi phủ định giao. V có phương án nhưng đến 23/01, trễ hạn 22/01. “Không giao R” sai cho cả N chưa rõ lẫn V có giao nhưng trễ; chỉ nêu lý do có bằng chứng. M là một thẻ xác nhận, không phải tuyên bố các ứng viên còn lại chắc chắn không có phương án.
3. Với lượng 1, M1 đủ điều kiện và rẻ hơn M2, nên thẻ M dùng M1/S1 giá 450.000đ, tổng tiền hàng một đôi 450.000đ. Lưu G1/G2 cùng lượng, vùng R, hạn giao và phiên bản dữ liệu; G1 đến muộn không được đổi đại diện về M2, giá về 480.000đ hay số lượng về 2. Tên vùng giống nhau không chứng minh hai ngữ cảnh giống nhau.
4. Ba tiêu chí mẫu:
   - **Cho trước** bảng cơ sở và lượng 2, **khi** đánh giá R với hạn đúng 22/01 18:00, **thì** M2 đạt tại dấu bằng, M1 không đủ lượng, M3 sai cỡ; thẻ M giá 480.000đ và không có giữ mới.
   - **Cho trước** G1 lượng 2 còn chờ rồi G2 lượng 1, **khi** G2 trả trước G1, **thì** kết quả cuối lượng 1 dùng M1/450.000đ, nhãn và thao tác mở chi tiết bám G2, cả hai lần tìm không giữ hàng.
   - **Cho trước** nhánh độc lập lượng 2 với N chưa có kết quả giao, **khi** dịch vụ khôi phục và lần đánh giá mới xác nhận N đến 21/01 18:00, **thì** N/N1 giá 470.000đ xuất hiện trước M/M2 giá 480.000đ; không dùng phản hồi lỗi cũ để loại N lại.
   Mỗi ca khởi tạo cùng bảng gốc, không giữ tồn và không thực hiện mua; chỉ ca phản hồi cũ có hai bước tiếp nối. Ca khôi phục riêng có phiên bản dữ liệu giao mới được ghi rõ, không đổi bảng kỳ vọng của ca cơ sở.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một danh sách đúng tên sản phẩm vẫn có thể chưa đủ bằng chứng nghiệm thu màu, cỡ và địa chỉ?
2. “Chưa có nơi nhận”, “ngoài vùng” và “dịch vụ kiểm tra giao lỗi” khác nhau ở điều gì cần chứng minh?
3. Số đếm cỡ 38 bằng 2, cỡ 39 bằng 2 có nhất thiết cho bốn sản phẩm khi chọn cả hai không?
4. Vì sao hai khách cùng thấy chiếc cuối chưa đủ để kết luận kết quả tìm sai?
5. Khi khách đổi H → D → H, vì sao phản hồi H đầu không được mặc nhiên áp cho lần H cuối?
6. Một khoản hoàn đã được yêu cầu và một khoản hoàn đã thành công cần bằng chứng khác nhau thế nào; giá tìm mới có vai trò gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tên là cấp gom thẻ; màu/cỡ/giá/giao có thể bị lấy chéo từ nhiều SKU hoặc đề xuất. Cần tập ID làm chứng và các dữ kiện cùng thỏa trên một lựa chọn bán trong ngữ cảnh đang xét.
2. Trường hợp đầu thiếu dữ kiện đầu vào, cần bổ sung; ngoài vùng có bằng chứng phủ định cho lựa chọn và địa bàn; lỗi dịch vụ là chưa đánh giá được dù đầu vào đủ. Chỉ trường hợp thứ hai có thể hỗ trợ lý do không phục vụ, không biến hai trạng thái còn lại thành rỗng đã xác nhận.
3. Không. Một sản phẩm có thể thuộc cả hai tập; kết quả chọn nhiều cỡ theo OR dùng hợp ID sản phẩm. Trong CAT-01 tại H có bốn SKU xanh nhưng chỉ hai sản phẩm P10/P20.
4. Tìm kiếm không giữ tồn trong hợp đồng mẫu, nên cả hai ảnh chụp có thể đúng trước cam kết. Phải đối chiếu điểm chấp nhận của hai yêu cầu: tổng lượng thành công không vượt một, bên thua không có giữ hay thu mới.
5. Cùng tên địa bàn không đồng nghĩa cùng thế hệ truy vấn. Lượng, hạn giao, giá hoặc tồn có thể đã đổi; chỉ phản hồi gắn đúng ngữ cảnh hiện hành mới được cập nhật thẻ, số đếm và thao tác tiếp theo.
6. Yêu cầu hoàn chứng minh đã tạo nghĩa vụ/lệnh xử lý, chưa chứng minh tiền hoàn thành công. Cần kết quả thực tế gắn tham chiếu, dòng, lượng và hoàn lũy kế để ghi đã hoàn đúng một lần; giá tìm mới không thay thực trả lịch sử đã phân bổ.

</details>

## Checklist nghiệm thu

- [ ] Ghi đủ dữ liệu, phiên bản, mốc thời gian và phân loại ca độc lập/tiếp nối trước khi chạy.
- [ ] Mỗi thẻ có SKU và đề xuất cùng thỏa màu, cỡ, giá, lượng và nơi nhận; có ca cố tình ghép sai để đối chứng.
- [ ] Ma trận H/D/O/U phân biệt thiếu ngữ cảnh, ngoài vùng, lỗi kiểm tra và giao trễ; nhãn công khai không suy diễn quá bằng chứng.
- [ ] Kiểm đúng dấu bằng của trần giá và hạn giao, giữ nguyên lượng yêu cầu thay vì tự sửa để có kết quả.
- [ ] Đếm sản phẩm sau gom; tập SKU, số đếm facet, giá đại diện và thứ tự đối chiếu được với cùng tập điều kiện.
- [ ] Hàng không công bố không rò qua truy vấn chính xác, gợi ý, số đếm, giá hay lý do phục hồi công khai.
- [ ] Đổi địa chỉ hoặc lượng khi phản hồi đang chờ không để ngữ cảnh cũ ghi đè thẻ, nhãn, số đếm và hành động mới.
- [ ] Mở chi tiết và thêm giỏ bảo toàn lựa chọn có căn cứ hoặc yêu cầu xác nhận rõ khi đổi; không tự thay SKU/nhà bán.
- [ ] Tranh chiếc cuối có bằng chứng cả hai yêu cầu, tổng giữ/cam kết và khoản thu; tìm kiếm đơn thuần tạo giữ mới bằng 0.
- [ ] Cùng mã/cùng nội dung trả đúng kết quả cũ, mã cũ/khác nội dung bị nhận diện xung đột, không tạo giữ/thu trùng.
- [ ] Ca F01 đối chiếu phân bổ 48.000đ/32.000đ, hoàn 432.000đ và còn 288.000đ; kết quả hoàn lặp không tăng số đã hoàn.
- [ ] Ca F02 tính lại giỏ 320.000đ trước chấp nhận; biên bản chỉ ghi đạt sau chạy, có bằng chứng tái hiện mà không lưu dữ liệu cá nhân thừa.

## 11. Kết luận và gói bàn giao

Một bộ nghiệm thu tốt không cố làm kết quả tìm kiếm đứng yên. Nó chứng minh mỗi lần đánh giá có đúng ngữ cảnh và mỗi thẻ có lựa chọn bán làm chứng, đồng thời không để kết quả cũ vượt qua điểm chấp nhận mới. Khi địa chỉ hoặc biến thể đổi, nhãn, giá, ngày nhận, số đếm và dòng giỏ phải cùng đổi theo một nghĩa thống nhất.

Gói bàn giao cuối buổi gồm CAT-01 cùng các biến đổi đã dùng; bảng kỳ vọng S01–S20; các chuỗi T01–T05, C01–C04 và F01/F02; tiêu chí AC01–AC18; biên bản thực tế kèm sai lệch. Những mã này là phạm vi ca đã mô tả, không phải tuyên bố mọi ca đã chạy trên một phần mềm thật. Chỉ đánh “đạt” sau khi có bằng chứng chạy tương ứng.

Trước khi bàn giao, tự kiểm tra ba câu: Có SKU thật nào cùng thỏa các điều kiện trên thẻ không? Quyết định tại địa chỉ và phiên bản hiện tại đã được kiểm chứng chưa? Tác động tồn và tiền có bám đúng giao dịch đã xác nhận, kể cả chiếc cuối, yêu cầu gửi lại và hoàn một phần không? Nếu còn câu trả lời dựa vào suy đoán, bộ nghiệm thu vẫn cần thêm dữ liệu hoặc bằng chứng.


## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu khái niệm và đối chiếu khi triển khai trên Shopify. CAT-01, chính sách giao H/D, ngưỡng giá, cách giữ tồn và quyền hoàn trong bài là hợp đồng thực hành riêng; không suy rằng nền tảng mặc định bảo đảm toàn bộ hành vi này.

1. [Shopify Help Center — Adding filters with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-filters) — Tra nguồn bộ lọc, cấp sản phẩm/biến thể, cách kết hợp điều kiện và giới hạn số đếm để thiết kế ca đối chiếu đúng ngữ cảnh.
2. [Shopify Help Center — Variants](https://help.shopify.com/en/manual/products/variants) — Tra tổ hợp lựa chọn như màu/cỡ, danh tính biến thể và tồn riêng; làm căn cứ phân biệt thẻ sản phẩm với lựa chọn được đưa vào giỏ.
3. [Shopify Help Center — Shipping profiles](https://help.shopify.com/en/manual/fulfillment/setup/shipping-profiles) — Tra quan hệ giữa sản phẩm, nơi thực hiện và vùng nhận; không dùng cấu hình vùng như bằng chứng tự động về ngày giao cụ thể của dữ liệu mẫu.
4. [Shopify Help Center — Storefront search](https://help.shopify.com/en/manual/online-store/storefront-search) — Tra phạm vi kết quả tìm, lọc và điều khiển hiển thị hàng không khả dụng; hỗ trợ xác định trường hợp cần kiểm chứng thay vì suy từ số thẻ.
