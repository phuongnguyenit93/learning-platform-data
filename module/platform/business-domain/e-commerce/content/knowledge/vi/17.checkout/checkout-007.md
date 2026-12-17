# Xử lý sản phẩm hoặc ưu đãi mất hiệu lực trong bước chốt đơn

> **Trọng tâm bài học:** Xử lý đúng phần hàng hoặc quyền mất hiệu lực trước khi nhận đơn, tính lại bản khách có thể chọn và bảo toàn cam kết đã nhận. **Nguyên tắc cốt lõi:** Hạn một bản tính không tự giữ mã hay hàng; không lấy điều kiện hiện tại, yêu cầu lặp hoặc tiền đến muộn để tự đổi tập mua và quyền hoàn lịch sử.

## Mục tiêu học tập

- Phân loại nguyên nhân mất hiệu lực theo chào bán, cấu hình, lượng, mã, quà và mốc áp dụng để chọn đúng phạm vi điều chỉnh.
- Thiết kế kết quả checkout có lý do, tập lựa chọn, phiên bản và sự đồng ý đủ để phân biệt đề nghị mới với cam kết đơn cũ.
- Tính lại tiền từng đơn vị, quà và phí khi một dòng không còn đặt được; đối chiếu chênh lệch báo giá với quyền hoàn thực sự.
- Kiểm chứng việc nhận một ý định qua tranh nguồn cuối, gửi lại, xung đột nội dung và trạng thái chưa rõ mà không nhân đơn hoặc chỗ giữ.
- Lập tiêu chí nghiệm thu cho hết hạn, thu muộn và trả một phần, tách tiền đã thu/đang hoàn với lượng hàng nhận kiểm tra.

## 1. Mất hiệu lực ở checkout là một thay đổi của đề nghị mua

Khách đã nhìn thấy một chiếc túi trong giỏ, một mã giảm đang áp dụng và một món quà dự kiến. Khi khách đến bước xác nhận, túi có thể vừa ngừng bán, mã đã qua giờ kết thúc hoặc suất quà cuối đã được một giao dịch khác giữ. Việc màn hình còn giữ các giá trị cũ không chứng minh cửa hàng vẫn có thể nhận nguyên đề nghị mua ấy.

Ngược lại, không phải cứ dữ liệu hiện tại thay đổi thì được tính lại mọi đơn đã nhận. Một mã hết hạn sau khi đơn được chấp nhận có thể không ảnh hưởng đến khoản giảm đã chốt. Một sản phẩm ngừng mở bán mới không tự xóa nghĩa vụ giao của đơn cũ. Phân tích phải bắt đầu bằng câu hỏi: **thay đổi này xảy ra trước hay sau ranh giới chấp nhận, và quyền nào thực sự đã được cam kết?**

Bài học tập trung vào việc xử lý các thay đổi ấy tại bước chốt đơn: phát hiện đúng phần mất hiệu lực, tính lại một phương án nhất quán, cho khách lựa chọn và chỉ tạo cam kết từ bản đã được chấp thuận. Thanh toán, vận chuyển và đổi trả được xét ở những điểm làm thay đổi nghĩa vụ hoặc quyền lợi của khách, không thay cho phân tích chuyên sâu các hệ thống đó.

### 1.1. Không đánh đồng bốn kết quả

| Kết quả | Ý nghĩa nghiệp vụ | Không được suy ra |
|---|---|---|
| Không còn đủ điều kiện để đặt mới | Một điều kiện của đề nghị chưa được chấp nhận không còn đúng | Đơn đã chấp nhận trước đó bị hủy |
| Cần khách chọn lại | Có phương án khác về tập hàng, lượng, quyền hoặc tiền | Hệ thống được tự chọn thay khách |
| Chưa biết yêu cầu đặt trước đã thành công hay chưa | Có thể đã có cam kết nhưng phản hồi bị mất | Khách cần gửi một ý định đặt mới |
| Không thể thực hiện một phần cam kết đã nhận | Cần quy trình thay đổi đơn, hủy, xử lý thiếu hoặc hoàn theo chính sách | Được quay lại sửa giỏ rồi coi như chưa từng có đơn |

Một thông báo “giỏ đã cập nhật” chỉ mô tả màn hình. Đầu ra cần phân tích là khách đang được đề nghị mua chính xác những gì, trả bao nhiêu, nhận quyền nào và lựa chọn đó được nhận một lần ở đâu.

## 2. Xác định phần nào mất hiệu lực và vì sao

“Mất hiệu lực” nên có loại nguyên nhân, phạm vi và mốc áp dụng. Một nhãn chung `không khả dụng` thường quá ít thông tin để tính tiền hoặc đề xuất hành động an toàn.

### 2.1. Những lớp điều kiện của hàng mua

| Lớp cần kiểm tra | Ví dụ thay đổi | Phạm vi phải xem lại |
|---|---|---|
| Quyền mở bán | Nhà bán dừng nhận đơn mới của B | Chào bán và nhà bán tương ứng, không phải mọi dòng cùng tên |
| Cấu hình | Không còn làm được bình khắc chữ theo cấu hình đã chọn | Đúng lượng và cấu hình; không tự đổi thành bình thường |
| Khả năng đáp ứng | Giỏ cần hai A nhưng nguồn phục vụ chỉ còn một | Phần lượng thiếu trên nguồn đã chọn |
| Điều kiện giao | Địa chỉ mới không được phục vụ bởi phương án cũ | Nhóm giao liên quan, phí và các điều kiện quyền theo vùng |
| Điều kiện mua | Chỉ bán theo hộp hoặc giới hạn lượng thay đổi trước chấp nhận | Đơn vị mua và lượng hợp lệ, không chỉ con số hiển thị |
| Hiệu lực giá | Giá bảo lưu không còn hoặc chào bán đã đổi | Giá của đúng dòng và các lớp giảm phụ thuộc |

Tồn giảm không nhất thiết là ngừng bán. Ngừng bán mới cũng không nhất thiết là hết hàng vật lý. Nếu gộp hai nguyên nhân này, màn hình có thể hứa “chờ nhập lại” cho một mặt hàng không còn nhận đơn, hoặc tự đổi kho cho một cấu hình chỉ nhà bán cũ được phép thực hiện.

### 2.2. Những lớp điều kiện của ưu đãi

Ưu đãi có thể không còn dùng được vì thời hạn, chủ thể, phạm vi hàng nhận giảm, ngưỡng tiền, hạn mức, lượt theo khách, tính cộng hưởng hoặc nguồn hàng quà. Cần phân biệt:

- **Chương trình không còn nhận lượt mới:** mã hết kỳ hoặc chương trình bị dừng theo quy tắc đã công bố trong ca học tập.
- **Giỏ không còn đạt điều kiện:** bỏ B làm nền tiền thấp hơn ngưỡng; mã có thể vẫn đang hoạt động cho giỏ khác.
- **Khách không còn đủ quyền tại mốc xét:** kỳ hạng kết thúc, quyền khách mới đã được dùng bởi một đơn đủ điều kiện khác.
- **Không còn nguồn thực hiện quyền:** suất quà hữu hạn hoặc lượng quà vật lý không còn; quyền nhận và vật để giao có thể là hai đối tượng khác nhau.
- **Có yêu cầu khác đang giữ quyền:** chưa thể kết luận hết vĩnh viễn, nhưng không được nhận thêm lượt vượt khả dụng.
- **Thông tin chưa đủ chắc chắn:** dịch vụ kiểm tra chưa trả kết quả hoặc đang đối chiếu giữ trước. Đây không phải bằng chứng khách không đủ điều kiện.

Mỗi kết quả cần trả ra lý do phù hợp với quyết định. Không dùng “mã hết hạn” nếu nguyên nhân thực là giỏ mất ngưỡng; không khẳng định “khách đã dùng rồi” khi mới có một lần giữ còn chờ kết quả.

### 2.3. Phạm vi định danh quan trọng hơn tên sản phẩm

Một giỏ có thể chứa B do nhà bán An và B do nhà bán Bình. Chào bán của An ngừng nhận mới không cho phép tự chuyển dòng sang Bình, dù hai dòng cùng SKU và cùng giá. Nhà bán, cấu hình, đơn vị, nguồn quyền, nghĩa vụ dịch vụ và điều kiện trả có thể khác. Phương án thay phải được mô tả như một lựa chọn mới, có bản tiền và sự đồng ý tương ứng.

## 3. Chọn mốc xét và giới hạn của việc bảo lưu

### 3.1. Năm mốc cần đặt trên cùng một dòng thời gian

1. Khách xem hoặc thêm hàng vào giỏ.
2. Hệ thống dựng một bản kết quả checkout.
3. Khách đồng ý bản đó và gửi ý định đặt.
4. Cửa hàng phân xử điều kiện, nguồn lực và chấp nhận hoặc từ chối ý định.
5. Đơn được thu tiền và thực hiện theo phương án đã nhận.

Sự đồng ý của khách và việc cửa hàng chấp nhận không nhất thiết là cùng một sự kiện. Nếu điều kiện thay đổi giữa hai mốc, phải biết bản mà khách đã đồng ý có được bảo lưu đến mốc chấp nhận hay không. Một phép kiểm tra ngay khi mở trang chưa đủ cho việc nhận đơn vài phút sau.

### 3.2. Bảo lưu là một hợp đồng có phạm vi

Không nên viết “giữ giá năm phút” rồi ngầm coi cả tồn, mã, quà và lịch giao đều được giữ năm phút. Cần xác định riêng:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Giá hàng | Bảo lưu đơn giá nào, cho dòng và lượng nào? |
| Mã hoặc hạng | Có giữ điều kiện hay chỉ tính dự kiến? Mốc hết kỳ có ưu tiên hơn hạn bản tính không? |
| Lượt hữu hạn | Đã có chỗ giữ hay chỉ vừa đọc số còn lại? |
| Hàng mua và quà | Được dành từ nguồn nào, bao nhiêu, đến mốc nào? |
| Phí và phương án giao | Giá trị nào được bảo lưu, đầu vào nào làm bản đó không dùng được? |
| Điều kiện mở bán | Ngừng bán mới có vô hiệu hóa đề nghị chưa nhận theo chính sách mẫu không? |

Một bản kết quả còn hạn chỉ có ý nghĩa trong phạm vi đã được định nghĩa. Nếu nó không giữ mã và tồn, bản còn hạn không vượt qua được việc mã hết kỳ hoặc nguồn hàng không còn. Nếu đã có cam kết hợp lệ thì phải đọc cam kết đó, không lấy một kết quả kiểm tra hiện tại để viết lại lịch sử.

### 3.3. Tách ba đồng hồ

- Hạn dùng bản xác nhận: khách còn có thể chấp thuận đúng nội dung ấy hay phải lấy bản khác.
- Hạn giữ nguồn lực: hàng, điểm hoặc lượt đang được dành cho ý định nào.
- Hạn chờ thu của đơn: tới khi nào một kết quả thu được xử lý theo đường thành công thông thường.

Trong ví dụ của bài, các khoảng đều là **bao gồm mốc bắt đầu, không bao gồm mốc kết thúc**. Điều kiện “còn hạn đến 10:05” không có nghĩa yêu cầu tới đúng 10:05 vẫn được nhận như yêu cầu lúc 10:04:59. Bài không đưa ra một quy tắc thời gian chung cho mọi cửa hàng; đây là giả định phải được chốt và kiểm thử trong từng đặc tả.

## 4. Thiết kế quyết định trước khi thiết kế câu thông báo

### 4.1. Hợp đồng kết quả đánh giá

Đối với một bản checkout, cần lưu ít nhất bốn nhóm kết quả:

| Nhóm | Nội dung cần biết | Đầu ra khách có thể hành động |
|---|---|---|
| Tập mua | Dòng nào hợp lệ, lượng nào thiếu, cấu hình nào bị chặn | Giữ nguyên để chờ, giảm lượng, bỏ chọn, đổi lựa chọn hoặc dừng |
| Quyền lợi | Mã/hạng/quà/hỗ trợ nào mất hoặc thay đổi điều kiện | Chọn quyền thay được phép, chấp nhận bỏ quyền hoặc sửa giỏ |
| Tiền | Mỗi dòng đổi bao nhiêu và phí đổi vì sao | Đồng ý bản mới hoặc quay lại chỉnh |
| Cam kết | Đã có đơn, chưa có đơn hay chưa rõ kết quả | Xem đơn cũ, tiếp tục đúng ý định hoặc chờ đối chiếu |

Một đầu ra “không thể chốt” nên chỉ rõ cái gì đang chặn. Một đầu ra “có thể tiếp tục” phải chỉ đúng bản nào được phép tiếp tục. Không phát hành nút xác nhận cho một bản tiền vừa dùng mã cũ vừa dùng lượng mới.

### 4.2. Thứ tự quyết định mẫu

1. Nhận diện ý định. Nếu đây là gửi lại, kiểm tra kết quả đã có hoặc trạng thái đang xử lý trước khi thực hiện lại.
2. Kiểm tra bản mà khách đồng ý và nội dung có khớp ý định không.
3. Xác định tập hàng khách thực sự đề nghị mua, gồm quan hệ bộ/quà và các nhóm giao.
4. Đánh giá điều kiện hàng, nguồn, giá và quyền theo chính sách tại mốc chấp nhận.
5. Nếu khác căn cứ đã được khách chấp thuận, trả bản thay đổi và lựa chọn cần thiết, chưa tạo cam kết thay thế.
6. Nếu phù hợp, phân xử giữ đủ nguồn lực cần thiết và ghi nhận một kết quả chấp nhận nhất quán.
7. Trả kết quả cùng định danh để gửi lại vẫn đọc đúng giao dịch.

Các mục 4–6 mô tả điều kiện nghiệp vụ, không bắt buộc một thiết kế triển khai cụ thể. Điều phải nghiệm thu là không có đơn đã nhận thiếu hàng hoặc quyền bắt buộc do kiểm tra và giữ bị tách rời mà không có bù trừ rõ ràng.

### 4.3. Những thay đổi không được áp dụng ngầm

Tự xóa B, tự giảm lượng từ hai xuống một, tự chọn quà khác, tự đổi người bán hoặc tự chuyển sang phương thức trả tiền khác đều có thể làm sai ý định. Ngay cả khi tổng mới thấp hơn, khách vẫn có thể không muốn mua bộ thiếu thành phần hoặc không muốn trả phí giao cao hơn để mua ít hàng hơn. Hệ thống có thể đề xuất phương án, nhưng cần phân biệt rõ **đề xuất**, **khách đã chọn**, **khách đã đồng ý** và **cửa hàng đã chấp nhận**.

## 5. Ví dụ hoàn chỉnh: B ngừng bán và M100 hết hạn trước khi nhận đơn

### 5.1. Chính sách và dữ kiện cố định

Ca chính là một cửa hàng, đồng Việt Nam, không có thuế hoặc phí khác ngoài những khoản được nêu. Mọi mốc là cùng ngày, cùng múi giờ của cửa hàng. Khách K17 dự định mua:

| Dòng | Lượng | Giá trước giảm | Điều kiện liên quan |
|---|---:|---:|---|
| A | 2 chiếc | 300.000đ/chiếc | Được giảm hạng 10% |
| B | 1 chiếc | 400.000đ/chiếc | Được giảm hạng 10%; cần đúng chào bán B-An |
| C | 1 chiếc | 200.000đ/chiếc | Không nhận giảm hạng |
| G | 1 quà dự kiến | 0đ | Quyền theo ngưỡng; chưa có giữ |

Quy tắc mẫu:

- Hạng Vàng của K17 còn hiệu lực đến trước 10:30, giảm 10% cho A và B. Bài giữ nguyên điều kiện hạng trong ca chính.
- M100 giảm 100.000đ trên A/B sau giảm hạng, nếu tổng A/B sau giảm hạng từ 900.000đ. Mã kết thúc ở 10:00, không nhận lượt mới từ mốc đó. Hạn bản tính không bảo lưu mã.
- G giá 0đ khi tiền hàng sau giảm hạng, trước mã từ 1.000.000đ. Chỉ có quyền dự kiến trước chấp nhận; hàng quà và lượt phải được phân xử khi cam kết.
- Phí giao tiêu chuẩn 30.000đ. Hỗ trợ 20.000đ nếu tiền hàng ròng sau mã từ 800.000đ. Không có phí bổ sung.
- Cửa hàng không nhận một tập mua bị thay đổi nếu khách chưa đồng ý. Đổi lượng hoặc bỏ dòng phải phát hành bản mới.
- Sau khi đơn được chấp nhận, giữ giá và phân bổ theo đơn. Ca trả hàng bảo lưu giá các món giữ và không hoàn phí giao đã thực hiện.

### 5.2. Bản Q0 lúc 09:58

Giảm hạng đưa A từ 600.000đ xuống 540.000đ và B từ 400.000đ xuống 360.000đ. Nền nhận mã là 900.000đ, đủ điều kiện. M100 được chia theo tỷ trọng 540.000:360.000, tức A nhận 60.000đ và B nhận 40.000đ.

| Dòng | Trước giảm | Giảm hạng | M100 | Tiền hàng ròng |
|---|---:|---:|---:|---:|
| A × 2 | 600.000đ | 60.000đ | 60.000đ | 480.000đ, mỗi chiếc 240.000đ |
| B × 1 | 400.000đ | 40.000đ | 40.000đ | 320.000đ |
| C × 1 | 200.000đ | 0đ | 0đ | 200.000đ |
| Tổng | 1.200.000đ | 100.000đ | 100.000đ | 1.000.000đ |

Nền xét G là 1.100.000đ nên có G dự kiến. Phí khách trả là 30.000 − 20.000 = 10.000đ. Tổng Q0 bằng **1.010.000đ**.

Q0 hiển thị hạn bản tính đến trước 10:05 nhưng nói rõ mã, điều kiện mở bán và tồn phải còn hợp lệ ở mốc chấp nhận; chưa giữ hàng hoặc lượt. Trong ca chính, **K17 chưa gửi một ý định đặt được chấp nhận trên Q0**.

### 5.3. Thay đổi được phát hiện lúc 10:02

M100 đã hết kỳ từ 10:00. Chào bán B-An ngừng nhận mới lúc 10:02. A và C vẫn mua được. Không có đơn cũ của ý định này cần đối chiếu.

Không thể chỉ xóa khoản M100 rồi giữ nguyên tập mua có B, vì B không còn nhận mới. Cũng không thể chỉ bỏ B và giữ phân bổ 480.000đ của A: 480.000đ chứa 60.000đ M100, trong khi bản mới không dùng mã đó. Cần tính lại A/C theo các lớp còn hợp lệ.

Khách được xem các lựa chọn: mua A/C với bản mới, quay lại đổi hàng hoặc lượng, giữ ý định để chờ nếu có lựa chọn chờ phù hợp, hoặc dừng. “Chờ” không được trình bày như đã giữ giá/tồn. Ca chính chọn **bỏ B khỏi lần đặt này và tiếp tục A/C**. Nội dung B vẫn có thể được lưu để khách xem lại, nhưng không thuộc tập đặt được chấp nhận.

### 5.4. Bản Q1 sau lựa chọn của khách

| Thành phần | Q0 | Q1 chỉ A/C | Giải thích |
|---|---:|---:|---|
| A × 2 sau giảm hạng | 540.000đ | 540.000đ | Hạng vẫn hợp lệ |
| M100 phân cho A | 60.000đ | 0đ | Mã hết kỳ; nền A/B mới cũng chỉ 540.000đ, dưới ngưỡng |
| A ròng | 480.000đ | 540.000đ | Mỗi A mới là 270.000đ |
| B ròng | 320.000đ | Không mua | Chào bán ngừng nhận mới |
| C ròng | 200.000đ | 200.000đ | Giá không đổi |
| Hàng ròng | 1.000.000đ | 740.000đ | Không dùng giá lịch sử Q0 làm giá Q1 |
| G | 1 quà dự kiến | 0 quà | Nền xét còn 740.000đ, dưới 1.000.000đ |
| Phí khách trả | 10.000đ | 30.000đ | Hàng ròng dưới ngưỡng hỗ trợ 800.000đ |
| Tổng phải trả | 1.010.000đ | **770.000đ** | Bỏ B làm giảm tổng 240.000đ, không phải 320.000đ |

Khoản chênh lệch 240.000đ giữa hai báo giá **không phải tiền hoàn B**. Chưa có khoản thu trong ca này, và sự thay đổi còn gồm mất phần mã của A cùng hỗ trợ phí. Thông báo cần giải thích: B không mua được, A mất một phần giảm do mã, G không còn và phí khách trả tăng. Chỉ thông báo “đã giảm tổng 240.000đ” là thiếu căn cứ cho quyết định.

### 5.5. Từ Q1 tới O17

K17 đồng ý Q1, gồm A:2/C:1, G:0, tổng 770.000đ, lúc 10:03:30. Q1 dùng được đến trước 10:07 trong các điều kiện đã ghi. Lúc 10:04, cửa hàng kiểm tra lại căn cứ và giữ đủ A:2/C:1, chấp nhận I17 thành O17. Hạn chờ thu/giữ ban đầu là trước 10:19.

K17 bị mất phản hồi rồi gửi lại I17 lúc 10:04:20. Cùng nội dung phải nhận lại O17 hoặc trạng thái của chính O17, không tạo O18 và không giữ thêm A/C. Nếu dùng I17 nhưng đổi thành A:1/C:1, phải trả xung đột nội dung, không âm thầm sửa O17.

Thu đủ 770.000đ thành công lúc 10:06 chuyển đơn sang phục vụ giao theo chính sách. Tác vụ hạn chờ thu cũ chạy lúc 10:19 không được giải phóng hàng của đơn đã chuyển phục vụ. Khi xuất A:2/C:1, lượng giữ tương ứng chuyển sang lượng đã xuất, không trừ khả dụng hai lần.

### 5.6. Theo tiếp đến hoàn một phần để chứng minh bản mới đúng

Sau khi nhận hàng, khách được duyệt trả một A theo chính sách mẫu. Phần hàng thực trả của A đó là 270.000đ trong O17, không phải 240.000đ của Q0 và không phải giá trước giảm 300.000đ.

- Tiền đã thu: 770.000đ.
- Quyền hoàn một A: 270.000đ.
- Tiền ròng sau hoàn thành công: **500.000đ**, gồm A còn giữ 270.000đ + C 200.000đ + phí giao 30.000đ.
- M100 không tự sống lại; không có quà G để thu hồi trong O17.
- Hàng A nhận về đi kiểm tra chất lượng. Ghi nhận hoàn tiền không tự làm A bán được trở lại.

Trong lúc khoản hoàn 270.000đ còn chờ, nó đã chiếm phần quyền của đúng đơn vị A được nhận trả. Gửi lại hồ sơ hoặc mở hồ sơ khác nhắm cùng đơn vị không tạo thêm quyền 270.000đ. Hai thông báo hoàn thành công cũng chỉ kết sổ một khoản.

### 5.7. Sản phẩm bàn giao HL-I17: quyết định, sổ và dấu chấp thuận

Bộ HL-I17 dùng chính dữ kiện 5.1–5.6, không thêm một giao dịch mới. Đầu ra là hồ sơ nghiệp vụ có thể dùng để viết giao diện, đối chiếu vận hành và nghiệm thu: **quyết định loại phần không còn hợp lệ**, **nội dung khách đồng ý** và **kết quả đơn được nhận** phải nối được với nhau. Bảng sau hoàn chỉnh hóa hợp đồng chấp nhận, không phải yêu cầu bắt buộc triển khai bằng một định dạng dữ liệu cụ thể.

| Phần hồ sơ | Giá trị của ca HL-I17 | Ràng buộc cần kiểm chứng |
|---|---|---|
| Căn cứ cũ | K17, Q0 lúc 09:58; A:2/B-An:1/C:1; G dự kiến; 1.010.000đ | Chưa có cam kết Q0 của ca chính; hạn 10:05 không bảo lưu mã, mở bán hay tồn |
| Quyết định thay đổi | M100 kết thúc 10:00; B-An ngừng nhận mới 10:02 | Hai loại nguyên nhân riêng; không ghi chung lỗi tồn; không tự chuyển sang B-Bình |
| Phạm vi khách chọn | Bỏ B khỏi lần mua, giữ A:2/C:1; không G; không thay chào bán | B có thể còn lưu ngoài tập mua; chọn phương án không được hiểu là đã nhận đơn |
| Bản thay thế | Q1: A-1/A-2 mỗi chiếc 270.000đ, C-1 200.000đ; phí 30.000đ; 770.000đ | Không còn lớp M100 hoặc hỗ trợ giao; tổng đơn vị + phí khớp tổng |
| Đồng ý | K17 đồng ý Q1 lúc 10:03:30; Q1 dùng trước 10:07 theo điều kiện ghi trên bản | Lưu tập, lượng, cấu hình, quyền và phí; dấu đồng ý Q0 không thay cho Q1 |
| Nhận ý định | I17 cùng nội dung Q1 được chấp nhận 10:04 thành O17; giữ A:2/C:1 | Chỉ ghi đủ tập một lần; không có B hoặc G trong lượng được hứa |
| Thu và thực hiện | Thu 770.000đ thành công 10:06; hạn chờ thu ban đầu 10:19; xuất/giao A:2/C:1 | Sau chuyển phục vụ không giải phóng vì đồng hồ cũ; xuất giảm phần chưa thực hiện tương ứng |
| Trả và hoàn | R17-A1 nhận đúng A-1 hợp lệ; RF17-A1 270.000đ được duyệt và thực hiện | Trong lúc chờ đã chiếm quyền A-1; sau thành công ròng 500.000đ; A nhận kiểm tra chưa tự bán lại |

Sổ dưới theo dõi **S = hoàn thành công**, **P = hoàn đang thực hiện**. S và P chỉ là ký hiệu đọc bảng, không thay tên trạng thái trong hệ thống. Quyền hoàn của đơn vị không phải một số tiền được cấp lại mỗi lần màn hình tải về.

| Mốc | Tập mua và cam kết | Tiền thực thu / S / P | Kết quả đối soát |
|---|---|---|---|
| CS00: 10:02 phát hiện thay đổi | Q0 bị chặn cho đề nghị mới; chưa có O17; B vẫn là ý định cũ nếu còn lưu | 0đ / 0đ / 0đ | Không có hoàn 240.000đ; chưa tự nhận A/C |
| CS01: K17 đồng ý Q1 | Đã đồng ý A:2/C:1, G:0, phí 30.000đ | 0đ / 0đ / 0đ | Chưa phải cam kết đủ nguồn; đọc rõ kết quả chấp nhận tiếp theo |
| CS02: 10:04 nhận I17 | O17 đúng Q1; giữ A:2/C:1, không giữ B/G | 0đ / 0đ / 0đ | Một nghĩa vụ cần thu 770.000đ; gửi lại không tăng lượng hoặc nghĩa vụ |
| CS03: 10:06 thu đủ rồi xuất/giao | Giữ chuyển phục vụ rồi xuất đúng tập; hạn cũ không giải phóng | 770.000đ / 0đ / 0đ | Tiền ròng 770.000đ; không dùng Q0 để sửa đơn |
| CS04: R17-A1 được nhận trả và duyệt | A-1 về kiểm tra; khách còn A-2/C-1; không có G cần thu hồi | 770.000đ / 0đ / 270.000đ | Quyền còn có thể cấp thêm cho A-1 là 0đ; chưa báo khách đã nhận tiền |
| CS05: RF17-A1 thành công, kết quả tới lại | Đóng cùng nghĩa vụ một lần; A-1 còn cần kết quả kiểm tra riêng | 770.000đ / 270.000đ / 0đ | Ròng 500.000đ = A-2 270.000 + C-1 200.000 + phí 30.000 |

**Lý do chọn thiết kế:**

1. **Lưu nguyên nhân theo phạm vi thay vì chỉ lưu tổng:** B-An ngừng nhận và M100 hết kỳ dẫn tới những lựa chọn khác nhau. Tách hai quyết định giúp giải thích vì sao A tăng ròng 60.000đ dù khách đang bỏ B, đồng thời tránh suy ra B-Bình cũng bị chặn.
2. **Nối dấu đồng ý với Q1 rồi mới nối I17/O17:** khách đồng ý bỏ B, mất G và trả phí mới, không chỉ đồng ý con số thấp hơn. Dấu vết này ngăn việc lấy một lần bấm trên Q0 làm chấp thuận cho tập A/C.
3. **Bản tiền theo đơn vị và nghĩa vụ theo đúng ý định:** A-1 có căn cứ 270.000đ độc lập với giá hiện tại và Q0. I17 có kết quả cố định theo nội dung; vì vậy gửi lại không tạo thêm giữ còn hồ sơ khác nhắm A-1 không sinh quyền hoàn mới.
4. **Tách hạn, trạng thái nguồn và sổ tiền:** 10:07 là hạn dùng Q1 để nhận mới, không phải hạn xóa O17 đã nhận; 10:19 là hạn chờ thu ban đầu, không phải lệnh giải phóng vô điều kiện. P chiếm quyền nhưng không làm S tăng, nên đối soát đúng cả khi có thông báo trễ.

### 5.8. Bộ tiêu chí Given–When–Then của HL-I17

Các hàng GWT01–GWT07 bám chuỗi hoặc tiền đề được chỉ rõ; GWT08 là nhánh L thay đường thu/giao thành công, không cộng với hoàn A của CS04–CS05. Có thể dùng chính định danh bảng làm khóa nối bằng chứng kiểm thử.

| Mã | Given — tiền đề | When — sự kiện | Then — kết quả nghiệm thu |
|---|---|---|---|
| GWT01 | Q0 chưa có ý định được nhận; không bảo lưu mã/mở bán/tồn | K17 tiếp tục lúc 10:02 | Chặn B-An và M100 với hai lý do; chưa có đơn hoặc hoàn tiền, chưa tự chọn A/C |
| GWT02 | Khách chọn A:2/C:1; hạng còn hiệu lực | Phát hành và xin đồng ý Q1 | A-1/A-2 270.000đ, C-1 200.000đ, G:0, phí 30.000đ, tổng 770.000đ; dấu Q0 không đủ |
| GWT03 | Đã đồng ý Q1 lúc 10:03:30, điều kiện vẫn khớp, đủ A:2/C:1 | Chấp nhận I17 10:04, sau đó nhận lại cùng nội dung | Một O17 với cùng bản Q1 và lượng giữ một lần; không nhận thêm hoặc giữ B/G |
| GWT04 | I17 đang đối chiếu hoặc đã có O17 | Gửi lại cùng khóa nhưng đổi A:1/C:1 | Xung đột nội dung; không lấy việc chưa thấy phản hồi để nhận tập mới hoặc sửa cam kết cũ |
| GWT05 | Nhánh riêng trước CS02: chỉ giữ được A:1 thay vì A:2 | Phân xử đủ nguồn | Không nhận O17 thiếu một A; đối chiếu phần mới giữ, trả đề xuất 500.000đ và xin đồng ý mới nếu tiếp tục |
| GWT06 | O17 thu đủ 770.000đ lúc 10:06 và chuyển phục vụ | Tới 10:19, rồi xuất đủ | Không giải phóng theo hạn chờ thu cũ; chuyển lượng nghĩa vụ sang xuất mà không đếm hai lần |
| GWT07 | A-1 được nhận trả hợp lệ, RF17-A1 còn chờ | Gửi lại hồ sơ, hồ sơ khác nhắm A-1, rồi hai kết quả cùng khoản thành công | Không cấp thêm quyền; kết sổ S=270.000đ/P=0đ một lần, ròng 500.000đ; hàng vẫn theo luồng kiểm tra |
| GWT08 | Nhánh L: chưa thu, hết giữ hợp lệ 10:19, A đã thuộc khách khác, không tiếp tục | Thực nhận 770.000đ lúc 10:20, thông báo thu tới lại | Ghi một thực thu và một nghĩa vụ hoàn đủ 770.000đ; không giành hàng, không đổi tập mua, không cộng hoàn A |

### 5.9. Ranh giới của kết quả mẫu

Nếu Q1 được gửi tới đúng 10:07 mà I17 chưa từng được nhận, điều kiện khoảng nửa mở yêu cầu lấy bản mới theo chính sách, không coi là 10:06:59. Nếu cùng lúc đó chỉ là đọc lại kết quả I17 đã được nhận 10:04, trả O17; hết hạn bản nguồn không làm đơn biến mất. Tương tự, O0 ở mục 9 là lịch sử đã nhận trước M100 hết kỳ: không được dùng CS00 để thu hồi quyền của O0. Đây là ba tiền đề khác nhau, dù khách có thể nhìn thấy cùng một màn hình checkout.

## 6. Chọn phương án khi hàng, mã và quà có quan hệ phụ thuộc

### 6.1. Bỏ dòng, giảm lượng và thay hàng không tương đương

| Phương án | Cần tính lại | Điều không được làm ngầm |
|---|---|---|
| Bỏ B khỏi lần mua | Nền mã, quà, hỗ trợ phí và phân bổ A/C | Dùng nguyên tiền A từ Q0 |
| Giảm A từ 2 xuống 1 | Lượng, bậc giá nếu có, ngưỡng và tổng mới | Nhận đơn A:1 khi khách chỉ đồng ý A:2 |
| Chọn B khác cấu hình | Giá hàng/dịch vụ, khả dụng nguồn, điều kiện trả | Coi đổi cấu hình chỉ là đổi tên dòng |
| Chuyển B sang nhà bán khác | Chào bán, tập nhận mã, nhóm giao và phí | Chuyển trách nhiệm bán mà không thông báo |
| Chờ B | Quyền chờ, thời hạn, có hay không bảo lưu | Hứa giá, mã hoặc tồn chưa có căn cứ |
| Dừng | Giải phóng phần giữ theo đúng trạng thái | Giải phóng một nguồn còn gắn với kết quả đặt chưa rõ |

Tập được tính phải là tập khách đã chọn. Không giữ B lỗi trong nền xét ngưỡng để A/C được nhận mã, rồi bỏ B trước tạo đơn. Ngược lại, một dòng chỉ bỏ chọn nhưng còn lưu không nên bị xóa khỏi giỏ nếu không có yêu cầu đó.

### 6.2. Bộ sản phẩm

Nếu B là thành phần bắt buộc của bộ K, việc B ngừng bán có thể làm cả cấu hình bộ không hợp lệ. Cần biết bộ có cho phép chọn thành phần thay hay tách mua lẻ không. Không tự giữ giá bộ cho A khi khách chưa chọn phương án tách, cũng không lấy giá lẻ hiện tại để tính lại một bộ đã được chấp nhận trước đó.

Nếu cùng một nguồn B được bán lẻ và dùng trong bộ, lượng khả dụng phải được xét chung theo định mức. Hai dòng giao diện khác nhau không làm xuất hiện thêm một chiếc B vật lý.

### 6.3. Quà hữu hạn

Giả sử một phương án thay B bằng B2 làm giỏ lại đủ ngưỡng G nhưng quà cuối đã bị người khác giữ. Khi G là quyền được hứa như điều kiện của đề nghị mua, cần phân nhánh rõ:

- Không nhận đề nghị có G nếu không giữ được nguồn bắt buộc.
- Có thể đề xuất quà H tương đương theo chính sách, nhưng cần khách chọn và kiểm tra H còn khả dụng.
- Có thể đề xuất không nhận quà hoặc một phương án xử lý khác nếu được chính sách cho phép và khách đồng ý.
- Không tự biến giá tham khảo của G thành khoản khách phải trả hay khoản được hoàn.

Sau khi khách chọn H, bản chấp thuận phải chứa H, không chỉ ghi chung “có quà”. Nếu giữ H chưa rõ kết quả, không đồng thời giữ G để “cho chắc” mà không kiểm soát cùng một suất.

### 6.4. Không nhầm ưu đãi với nguồn trả

Mã giảm và giảm hạng làm thay đổi nghĩa vụ tiền hàng. Số dư mua hàng hoặc phương tiện thanh toán có thể là nguồn trả nghĩa vụ đó. Điểm có thể là quyền đổi giảm hoặc một mô hình khác tùy chính sách. Khi ưu đãi mất hiệu lực làm tổng tăng, không được tự lấy thêm số dư, tăng lượng điểm đổi hoặc đổi sang thẻ khác để bù phần tăng nếu khách chưa đồng ý. Phải giải thích tổng mới và kiểm tra lại nguồn khách chọn theo đúng phạm vi cho phép.

## 7. Tính lại một bản nhất quán và xin chấp thuận đúng nội dung

### 7.1. Chuỗi tính mẫu

```text
Tập dòng và lượng khách chọn
→ Chào bán/cấu hình/đơn vị còn hợp lệ
→ Nguồn và phương án thực hiện có thể dùng
→ Giá và giảm theo dòng hoặc hạng còn hiệu lực
→ Nền xét và tập nhận của từng mã được phép cộng hưởng
→ Tiền ròng phân bổ xuống từng đơn vị
→ Quyền quà và nguồn quà
→ Phí giao, hỗ trợ phí và khoản khách thực trả
→ Tổng, khác biệt với bản cũ, lựa chọn và hạn bản mới
```

Thứ tự cụ thể phải theo chính sách. Nếu ngưỡng quà xét trước mã còn ngưỡng hỗ trợ giao xét sau mã, không dùng một `tổng giỏ` cho cả hai. Nếu một mã chỉ cho A/B, không đưa C vào tập nhận giảm dù C có thể đóng góp ngưỡng theo một chính sách khác.

### 7.2. Phân bổ và làm tròn

Chênh lệch một đồng vẫn phải có quy tắc. Khi chia một khoản giảm xuống nhiều đơn vị, có thể dùng cách lấy phần nguyên rồi giao phần còn lại theo phần lẻ lớn nhất, hòa theo định danh đơn vị ổn định. Điều quan trọng là tổng giảm con khớp khoản giảm, tiền từng đơn vị không âm và cùng bản không thay đổi chỉ vì sắp xếp dòng.

Không sửa khoản giảm của một đơn vị đã chốt mỗi lần khách mở màn hình trả hàng. Khi một ưu đãi mất trước chấp nhận, bản mới có phép phân bổ mới. Khi đã nhận đơn, các khoản hoàn phải quay về phân bổ lịch sử của đúng đơn và đơn vị, trừ khi có quyết định điều chỉnh riêng có căn cứ.

### 7.3. Cùng tổng tiền vẫn có thể cần đồng ý lại

Hai bản đều 770.000đ có thể khác người bán, cấu hình, lịch nhận, quà, phí hoặc tiền ròng của từng món. Nếu khách chỉ đồng ý một tổng, không thể chứng minh họ đã đồng ý bỏ quà để đổi lấy giảm tiền, đổi nhà bán hoặc đổi phần hoàn khi trả một món.

Bản cần so sánh bao gồm tập mua, vai trò dòng, nguồn quyền, phí, thông tin thực hiện và các thành phần khác được chính sách coi là trọng yếu. Một phản hồi cũ không được làm màn hình quay về Q0 sau khi khách đã xem Q1, và dấu đồng ý Q0 không được dùng làm dấu đồng ý Q1.

### 7.4. Nêu rõ chưa thu và đang thu

Trước thu, tổng mới là nghĩa vụ dự kiến hoặc được chấp nhận, không phải khoản hoàn vì khách đã “mất giảm”. Nếu đã có khoản thu thật phát sinh cho một ý định trước, cần đối chiếu nó với đúng trạng thái của ý định đó. Không lấy chênh lệch hai báo giá để tự bù trừ qua một giao dịch khác.

## 8. Đồng thời, yêu cầu gửi lại và kết quả đến muộn

### 8.1. Điều kiện đúng ở lúc đọc có thể sai ở lúc nhận

Hai khách đều đọc được A:2 nhưng chỉ còn đủ A:2 cho một người. Cả hai báo giá đều có thể hợp lệ về giá tại thời điểm lập. Chỉ một giao dịch được giữ đủ nếu không có nguồn khác. Giao dịch thua cần kết quả thiếu hàng rõ, không nhận đơn rồi hy vọng kho sẽ xử lý sau.

Với ca chính, nếu ở mốc 10:04 chỉ giữ được một trong hai A, không nhận O17 nguyên A:2/C:1. Có thể giải phóng phần mới lấy theo quy trình thất bại và trả đề xuất A:1/C:1. Phương án đó có hàng ròng 470.000đ, phí 30.000đ, tổng 500.000đ; cần sự đồng ý mới. Không xem 500.000đ này là O17 sau trả A: cùng tổng nhưng khác lịch sử thu/giao/trả và nghĩa vụ đối soát.

### 8.2. Định danh ý định không phải nút bấm

Một lần khách xác nhận Q1 tạo I17. Gửi lại I17 cùng nội dung là đọc hoặc tiếp tục kết quả của chính ý định ấy. Lần khách chọn phương án A:1/C:1 sau khi bị từ chối có thể là ý định mới, nhưng chỉ sau khi biết I17 đã không tạo cam kết hoặc đã được giải quyết theo quy tắc rõ.

Nếu phản hồi bị mất ngay sau khi nhận đơn, không được dựng một I18 vì trình duyệt thấy “chưa có đơn”. Cần đối chiếu I17. Nếu cùng khóa I17 mang nội dung khác, trả xung đột để khách xem lại, không suy đoán nên sửa hay đặt thêm.

### 8.3. Mã cuối, quà cuối và hàng cuối

Có thể còn hàng nhưng hết lượt mã, còn lượt mã nhưng hết quà, hoặc đủ cả hai lúc đọc nhưng không đủ ở lúc giữ. Đặc tả cần xác định những nguồn nào bắt buộc thành công cùng nhau để nhận đề nghị. Nếu không đạt một nguồn, phần mới giữ còn lại không được trở thành cam kết mồ côi.

Nếu một nguồn chưa rõ kết quả, trạng thái phải thể hiện đang đối chiếu. Không đồng thời gọi giữ mới ở nguồn khác rồi tiếp tục tạo đơn như thể lần đầu chắc chắn thất bại. Cần bằng chứng kết thúc hoặc quy tắc bù trừ cho từng giữ.

### 8.4. Thu đến sau hết giữ

Nhánh này **độc lập** với đường thành công O17 thu lúc 10:06. Giả sử O17 chưa thu; đến 10:19 chỗ giữ hết hạn hợp lệ, không còn kết quả nhận/thu chưa rõ cần chặn giải phóng; A được dành cho giao dịch khác. Sau đó thực nhận 770.000đ lúc 10:20.

Chính sách nhánh là không tự tiếp tục đơn sau hết giữ nếu không còn đủ nguồn. Cần ghi một khoản thực thu 770.000đ và nghĩa vụ hoàn 770.000đ gắn với khoản đó; không giành lại A, không tự đổi mặt hàng và không lấy bản A:1/C:1 để coi là khách đã đồng ý. Thông báo thu lặp không nhân khoản thực thu hoặc nghĩa vụ hoàn. Khi hoàn còn chờ, không ghi tiền đã về khách.

Nếu một cửa hàng cho phép xin lại hàng sau thu muộn, phải mô tả một nhánh riêng có kiểm tra đủ nguồn, căn cứ quyền/giá, sự đồng ý cần thiết và kết quả khi xin lại thất bại. Không thể suy ra nhánh ấy từ chữ “thanh toán thành công”.

## 9. Sau chấp nhận: xử lý thiếu cam kết, không quay lui checkout

### 9.1. Mã hết kỳ sau nhận đơn

Xét một đơn **O0 độc lập**, đã được nhận lúc 09:59 từ Q0, trước mốc M100 kết thúc. Giả định giữ đủ A:2/B:1/C:1/G:1 và M100 đã được sử dụng hợp lệ. Lúc 10:02, mã hết kỳ và B-An dừng nhận mới không làm đơn này tự đổi thành bản Q1.

Phân bổ O0 vẫn là A 480.000đ, B 320.000đ, C 200.000đ, phí 10.000đ, tổng 1.010.000đ. Không tăng A lên 540.000đ chỉ vì đọc danh mục hoặc chương trình hiện tại.

### 9.2. Bên bán không giao được B của O0

Đây là một thay đổi đơn đã nhận. Để có thể tự giải, nhánh mẫu quy định: khi lỗi thuộc bên bán, bảo lưu giá ròng A/C, giữ phí 10.000đ và quyền G đã cam kết; không thu hồi M100 hoặc hỗ trợ giao trên các món khách giữ. Khách đồng ý hủy riêng B. Nếu đã thu đủ 1.010.000đ, quyền hoàn B là 320.000đ, tiền giữ lại **690.000đ** = A 480.000 + C 200.000 + phí 10.000.

Nếu chưa thu thì chỉ điều chỉnh nghĩa vụ cần thu theo hồ sơ hủy, không ghi đã hoàn 320.000đ. Nếu G cũng không thể giao, phải giải quyết nghĩa vụ G riêng; không lấy việc hủy B làm lý do xóa quà đã hứa trái với chính sách nhánh. Không cộng nhánh O0 này vào O17 của ca chính.

### 9.3. Chủ động đổi ý khác với bên bán thiếu

Một cửa hàng có thể có chính sách xét lại ưu đãi khi khách chủ động hủy phần làm mất ngưỡng, nhưng bảo lưu khi bên bán thiếu. Phân tích cần mã nguyên nhân, phiên bản chính sách và căn cứ khách chấp thuận. Không dùng một hàm “bỏ B” cho cả trước chấp nhận, sau chấp nhận do bên bán và sau chấp nhận do khách.

Khi điều chỉnh làm nghĩa vụ còn giữ tăng, không tự trừ thêm nguồn trả hoặc khấu trừ một khoản chưa được nêu. Cần báo phương án và xử lý theo phạm vi đã được cho phép.

### 9.4. COD và thu một phần

COD được chấp nhận không có nghĩa đã thu tiền. Nếu đơn có nghĩa vụ 770.000đ nhưng chưa thu, hủy toàn bộ chỉ đóng hoặc điều chỉnh nghĩa vụ và giải phóng nguồn theo trạng thái, không tạo hoàn tiền 770.000đ. Nếu thực thu 400.000đ mà nghĩa vụ sau điều chỉnh là 500.000đ, khách còn thiếu 100.000đ; không có khoản hoàn chỉ vì tổng ban đầu đã giảm.

Để tính số cần hoàn phải tách thực thu thành công, nghĩa vụ mới, khoản hoàn thành công và khoản đang thực hiện. Khoản đang chờ chiếm phần quyền tương ứng để hai người xử lý không gửi trùng.

## 10. Dữ liệu, trạng thái và luồng quyết định để bàn giao

### 10.1. Hồ sơ tối thiểu có thể giải thích một lần mất hiệu lực

| Đối tượng | Dữ liệu cần giữ | Dùng để trả lời |
|---|---|---|
| Ý định và phiên bản | I17, Q0/Q1, nội dung/tập chọn, trạng thái kết quả | Đây là lần mới, gửi lại hay xung đột nội dung? |
| Dòng và đơn vị | Dòng nguồn, nhà bán, cấu hình, lượng lưu/chọn/được nhận | Phần nào không mua được và phần nào vẫn thuộc giỏ? |
| Quyết định điều kiện | Loại nguyên nhân, phạm vi, mốc kiểm tra, phiên bản quy tắc | Vì sao B bị chặn hoặc mã không dùng được? |
| Bản tiền | Các lớp giảm, nền/tập nhận, phân bổ, phí và tổng | Vì sao Q1 là 770.000đ, không phải 690.000đ? |
| Lựa chọn và đồng ý | Phương án khách chọn, bản đã đồng ý, mốc đồng ý | Khách có chấp nhận bỏ B/G và phí mới không? |
| Nguồn lực | Giữ hàng/quyền, nguồn, lượng, hạn, chuyển phục vụ/giải phóng | Ai đang có cam kết và có nguồn mồ côi không? |
| Cam kết đơn | O17, bản lịch sử, lượng nghĩa vụ và trạng thái từng phần | Dữ liệu hiện tại có được phép sửa giá đơn không? |
| Thu và hoàn | Khoản thực thu, quyền hoàn, lệnh đang chờ/thành công | Tiền đã trả, đang trả hay mới được duyệt? |

Chỉ lưu dữ liệu cần để thực hiện và giải thích quyết định trong phạm vi nghiệp vụ. Không đưa thông tin cá nhân không liên quan vào thông báo lỗi, log vận hành dùng chung hoặc bằng chứng nghiệm thu. Khi tham chiếu chủ thể, có thể dùng định danh ổn định thay cho việc sao chép toàn bộ hồ sơ khách.

### 10.2. Trạng thái nên tách

Bản checkout có thể `cần điều chỉnh`, `chờ khách chọn`, `đã đồng ý`, `đang phân xử`, `đã nhận` hoặc `bị từ chối`. Ý định có thể `chưa rõ kết quả` trong lúc đối chiếu. Chỗ giữ có trạng thái riêng. Một hồ sơ hoàn có thể `được duyệt`, `đang thực hiện`, `thành công` hoặc `thất bại có kết quả xác định`.

Không dùng trạng thái toàn đơn để thay cho mọi trục. Đơn bị đóng không chứng minh đã hoàn tiền; chỗ giữ hết không chứng minh chưa từng thu; sản phẩm hết bán mới không chứng minh đơn cũ đã mất quyền giao.

### 10.3. Sơ đồ quyết định mẫu

```mermaid
flowchart TD
    A["Nhận ý định và bản khách đồng ý"] --> B{"Cùng ý định đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả hoặc trạng thái đã có"]
    B -->|"Cùng khóa, khác nội dung"| D["Trả xung đột; không sửa cam kết"]
    B -->|"Chưa có kết quả"| E{"Đang chưa rõ cần đối chiếu?"}
    E -->|"Có"| F["Đối chiếu chính ý định; chưa đặt mới"]
    E -->|"Không"| G["Kiểm tra hàng, quyền, giá và phương án"]
    G --> H{"Khớp bản được đồng ý?"}
    H -->|"Không"| I["Tính bản mới và nêu lựa chọn"]
    I --> J["Khách chọn và đồng ý đúng phiên bản"]
    J --> G
    H -->|"Có"| K["Phân xử giữ đủ nguồn bắt buộc"]
    K --> L{"Đủ nguồn và có kết quả xác định?"}
    L -->|"Chưa rõ"| F
    L -->|"Không đủ"| I
    L -->|"Đủ"| M["Ghi một cam kết đơn và trả định danh"]
```

Sơ đồ không cho phép nhánh “không đủ” tự bỏ một dòng rồi đi thẳng tới nhận đơn. Các giữ mới trên nhánh thất bại phải được đối chiếu và giải phóng/bù trừ theo quyết định trước khi được coi là đã kết thúc. Nếu ý định đã có cam kết, đọc cam kết thay vì chạy lại vòng kiểm tra hiện tại.

## 11. Ma trận 24 tiêu chí nghiệm thu theo kết quả quan sát được

Các ca CK07-01 đến CK07-18 dùng chính sách O17, nhưng mỗi biến thể được reset về tiền đề đã nêu. CK07-19/20 dùng riêng O0; không cộng tiền hoặc tồn của O0 vào O17. Các ca cuối kiểm tra khả năng đối soát của cùng các quy tắc.

| Mã | Tiền đề và hành động | Kết quả cần quan sát |
|---|---|---|
| CK07-01 | Q0 được lập 09:58, chưa giữ; K17 mở lại lúc 10:02 | B-An bị chặn nhận mới; M100 hết kỳ; chưa có đơn hoặc khoản hoàn phát sinh |
| CK07-02 | Q0 ghi hạn bản tính 10:05 nhưng không bảo lưu mã; yêu cầu mới lúc 10:02 | Không dùng M100 chỉ vì Q0 còn hạn; có lý do đúng theo phạm vi bảo lưu |
| CK07-03 | B-An ngừng bán, B-Bình vẫn bán cùng SKU | Không tự chuyển người bán; chỉ đề xuất lựa chọn có bản tiền mới |
| CK07-04 | Khách chưa chọn bỏ B | Không tự xóa B hoặc nhận A/C; nêu phần chặn và các lựa chọn hợp lệ |
| CK07-05 | Khách chọn bỏ B, tiếp tục A/C | Q1 có A 540.000đ, C 200.000đ, G:0, phí 30.000đ, tổng 770.000đ |
| CK07-06 | So sánh Q0/Q1 cho khách | Giải thích mất B, phần mã của A, G và hỗ trợ phí; không chỉ nêu tổng giảm 240.000đ |
| CK07-07 | K17 đồng ý Q1, đủ A:2/C:1 lúc 10:04 | Một I17 thành một O17; giữ đúng A:2/C:1, không G hoặc B |
| CK07-08 | Gửi lại I17 cùng nội dung sau mất phản hồi | Trả O17/trạng thái O17; không tăng giữ, đơn hoặc nghĩa vụ tiền |
| CK07-09 | Gửi I17 nhưng đổi A:1/C:1 | Trả xung đột nội dung; không sửa O17 hoặc nhận thêm đơn |
| CK07-10 | Tại giữ chỉ còn A:1 dù khách đồng ý A:2 | Không nhận nguyên O17; đề xuất bản 500.000đ nếu chính sách cho phép, cần đồng ý mới |
| CK07-11 | Một nguồn giữ đang chưa rõ kết quả | Có trạng thái đối chiếu; không mặc định thất bại hoặc lặp giữ mới gây vượt nguồn |
| CK07-12 | Phương án thay làm đủ ngưỡng G nhưng quà cuối bị giữ trước | Không nhận quyền G không thực hiện được; chọn thay/bỏ quà theo chính sách và đồng ý mới |
| CK07-13 | Cùng tổng tiền nhưng đổi cấu hình hoặc phân bổ quyền hoàn | Không dùng dấu đồng ý bản cũ; cho thấy thay đổi trọng yếu và gắn đúng phiên bản |
| CK07-14 | O17 thu đủ 770.000đ lúc 10:06; tới hạn cũ 10:19 | Không giải phóng hàng đang phục vụ chỉ vì hạn chờ thu cũ đến |
| CK07-15 | O17 thu/giao đủ, nhận trả một A hợp lệ | Quyền hoàn 270.000đ; đang chờ chiếm quyền; không lấy Q0 240.000đ hoặc giá 300.000đ |
| CK07-16 | Hai thông báo cùng khoản hoàn A thành công | Chỉ hoàn một lần 270.000đ; ròng 500.000đ, khớp A/C/phí giữ lại |
| CK07-17 | Nhánh chưa thu, hết giữ hợp lệ 10:19, A thuộc đơn khác; thu 770.000đ lúc 10:20 | Ghi thực thu và nghĩa vụ hoàn đủ 770.000đ; không tự lấy A hoặc thay tập mua |
| CK07-18 | Thông báo thu muộn CK07-17 tới lặp, khoản hoàn còn chờ | Không nhân thực thu/quyền hoàn; không ghi hoàn thành công khi chưa có kết quả |
| CK07-19 | O0 đã nhận 09:59 đủ Q0 rồi M100 hết kỳ và B dừng bán mới | Giữ bản 1.010.000đ và phân bổ Q0; không chạy Q1 để viết lại đơn |
| CK07-20 | O0 thu đủ; bên bán thiếu B, khách đồng ý hủy theo nhánh bảo lưu | Hoàn B 320.000đ; ròng 690.000đ; A/C, phí 10.000đ và G theo cam kết nhánh được bảo lưu |
| CK07-21 | Đơn COD chưa thu, phát sinh hủy theo chính sách | Chỉ điều chỉnh nghĩa vụ và nguồn tương ứng; không tạo hoàn tiền chưa từng thu |
| CK07-22 | Chỉ thu 400.000đ, nghĩa vụ sau điều chỉnh 500.000đ | Còn phải thu 100.000đ; không hoàn vì tổng trước đó cao hơn |
| CK07-23 | Hoàn A đã thành công, A mới nhận về đang kiểm tra | Tiền ròng đúng nhưng khả dụng hứa bán của A trả chưa tự tăng |
| CK07-24 | Trình bày lại cùng bản theo thứ tự dòng khác hoặc mở tab cũ | Phân bổ từng đơn vị và cam kết không đổi; phản hồi cũ không ghi đè bản đã được khách chọn |

Mỗi ca cần lưu tập mua, bản quyền/tiền, mốc chấp thuận, kết quả ý định, lượng giữ và khoản thu/hoàn liên quan. Chụp một màn hình tổng tiền không đủ chứng minh không có giữ trùng hoặc hoàn trùng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong giao dịch | Cách sửa yêu cầu |
|---|---|---|
| Chỉ kiểm tra khi mở checkout | Điều kiện đổi trước lúc nhận vẫn lọt qua | Chốt mốc xét/bảo lưu và kiểm tra kết quả ở ranh giới chấp nhận |
| Dùng `hết hiệu lực` cho mọi nguyên nhân | Khách không biết sửa lượng, đổi mã hay chờ đối chiếu | Mã hóa loại nguyên nhân, phạm vi và lựa chọn tương ứng |
| Xóa B rồi giữ A ròng 480.000đ từ Q0 | Mang M100 không hợp lệ sang Q1 | Tính lại chuỗi lớp tiền trên đúng tập A/C |
| Chỉ so tổng mới thấp hơn tổng cũ | Khách bị đổi tập mua/quà/phí mà không hiểu | So cả nội dung trọng yếu và xin đồng ý đúng bản |
| Đổi B sang nhà bán khác vì cùng SKU | Thay chủ thể bán, nguồn quyền và điều kiện giao | Tạo đề xuất chào bán mới, giữ dấu vết lựa chọn |
| Thấy còn hạn báo giá là cho dùng mọi mã | Vượt điều kiện chương trình hoặc lượt hữu hạn | Viết phạm vi bảo lưu riêng cho giá, quyền và nguồn |
| Đọc đủ hàng rồi nhận đơn mà không phân xử giữ | Hai người được hứa cùng món cuối | Nghiệm thu kết quả đủ nguồn và không trùng nghĩa vụ |
| Gửi lại bằng một ý định mới | Nhân đơn, giữ và khoản cần thu | Lưu kết quả theo ý định/nội dung và đối chiếu kết quả chưa rõ |
| Thu thành công muộn tự khôi phục hàng | Tước lượng đã thuộc khách khác hoặc bán vượt | Xử lý nhánh thu muộn và nghĩa vụ hoàn có nguồn rõ |
| Mã hết kỳ làm đơn cũ mất giảm | Viết lại cam kết và tiền hoàn của đơn đã nhận | Dùng bản lịch sử và quy trình thay đổi đơn riêng |
| Bỏ hàng trước thu được gọi là hoàn tiền | Báo tiền về khách dù chưa từng thu | Tách nghĩa vụ, thực thu, quyền hoàn và kết quả hoàn |
| Trừ giá tham khảo quà vào hoàn | Thu khoản chưa có căn cứ khi khách mất điều kiện | Chốt chính sách quà, sự đồng ý và giới hạn; không mặc định giá quà là tiền |
| Cùng một khoản đang chờ được thực hiện lại | Hai người cấp trùng hoàn hoặc trả điểm | Đặt phần đang thực hiện vào sổ quyền đã chiếm |
| Hoàn tiền đồng nghĩa hàng bán lại được | Khả dụng tăng khi hàng chưa nhận hoặc chưa đạt | Tách nhận/kiểm tra hàng khỏi trạng thái hoàn tiền |

## Bài thực hành

Bốn bài dưới đây độc lập với ca O17 và với nhau. Mỗi bài dùng đúng chính sách đã nêu; không mượn mức hỗ trợ phí, ngưỡng quà hoặc cách bảo lưu của bài khác.

### Bài 1. Mã hết kỳ cùng lúc một sản phẩm không còn nhận mới

Khách có X × 2, giá 250.000đ mỗi chiếc, và Y × 1, giá 200.000đ. Không có giảm theo hạng. W70 giảm 70.000đ cho toàn bộ hàng nếu tiền hàng trước mã từ 600.000đ; không có giới hạn phân bổ riêng. Phí giao 25.000đ, không có hỗ trợ. W70 kết thúc lúc 14:00, bản kết quả cũ không bảo lưu mã hoặc tồn. Khách chưa có đơn hay khoản thu.

Lúc 14:02, Y ngừng nhận mới. Khách đồng ý bỏ Y, tiếp tục hai X. Hai X vẫn đủ khả dụng và được giữ khi nhận đơn. Chính sách sau nhận bảo lưu tiền X, không hoàn phí giao đã thực hiện.

Yêu cầu:

1. Tính tổng cũ và tổng mới; chỉ ra hai nguyên nhân độc lập khiến W70 không dùng được ở phương án mới.
2. Viết nội dung thay đổi mà khách cần biết trước khi đồng ý, không chỉ nêu chênh lệch tổng.
3. Sau thu/giao đủ, khách trả một X hợp lệ. Tính quyền hoàn và tiền ròng sau hoàn.
4. Nêu kết quả khi khách gửi lại cùng ý định đặt và khi cùng hồ sơ trả được gửi lại lúc khoản hoàn còn chờ.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Hàng cũ 2 × 250.000 + 200.000 = 700.000đ, sau W70 còn 630.000đ, cộng phí 25.000đ thành **655.000đ**. Phương án mới chỉ hai X: hàng 500.000đ, không mã, phí 25.000đ, tổng **525.000đ**. W70 vừa hết kỳ, vừa không đạt ngưỡng vì 500.000 < 600.000. Phải phân biệt hai lý do; việc gia hạn chương trình không tự làm giỏ mới đủ ngưỡng.
2. Khách cần biết Y không được đặt trong lần này, X không còn nhận phần W70, phí 25.000đ vẫn được thu và bản mới gồm X:2 tổng 525.000đ. Không gọi giảm tổng 130.000đ là hoàn Y, vì chưa thu và chưa có đơn cũ.
3. Mỗi X đã trả 250.000đ. Quyền hoàn một X **250.000đ**, tiền ròng **275.000đ** = X giữ 250.000 + phí 25.000. Không tính theo phân bổ của bản có W70.
4. Gửi lại cùng ý định/nội dung trả cùng đơn và lượng giữ một lần. Hồ sơ trả lặp đọc trạng thái khoản 250.000đ đang chờ, không cấp thêm 250.000đ và không báo đã hoàn trước khi có kết quả.

</details>

### Bài 2. Thiếu lượng làm mất mã và quà trước khi nhận đơn

Một đề nghị có P × 3, giá 200.000đ mỗi chiếc, và Q × 1, giá 300.000đ. Không có giảm hạng. W90 giảm 90.000đ trên toàn bộ hàng khi hàng trước mã từ 800.000đ. Quà G giá 0đ nếu hàng trước mã từ 850.000đ. Phí giao 20.000đ, không hỗ trợ. Trước chấp nhận chưa giữ mã, quà hoặc hàng.

Khi nhận yêu cầu, nguồn cũ chỉ còn P:2, Q:1. Cửa hàng không cho nhận thiếu ngầm. Khách được đề xuất P:2/Q:1 hoặc giữ đề nghị gốc nhưng đổi sang nguồn W2 có đủ cả P:3/Q:1, phát sinh phí giao bổ sung 35.000đ và giữ được G nếu khách chọn nhánh đó. Giá hàng và điều kiện W90/G không đổi theo nguồn. Bản mới luôn cần khách đồng ý.

Ca chính: khách chọn P:2/Q:1, được nhận lúc 15:05; hạn chờ thu/giữ trước 15:17; thu đủ lúc 15:08 rồi giao đủ. Chính sách trả bảo lưu giá phần giữ, không hoàn phí đã thực hiện. Nhánh thu muộn là ca thay thế: chưa thu tới 15:17, giữ đã được giải phóng hợp lệ và Q đã thuộc người khác; thực thu tới lúc 15:18; chính sách không tự tiếp tục khi không còn nguồn.

Yêu cầu:

1. Tính tổng đề nghị cũ và phương án P:2/Q:1, gồm trạng thái quà.
2. Tính tổng phương án W2 giữ nguyên P:3/Q:1; nêu vì sao không được tự chọn W2 cho khách.
3. Trong ca chính, tác vụ 15:17 phải làm gì? Sau nhận trả một P, tính quyền hoàn và tiền ròng.
4. Trong nhánh thu muộn, cần ghi khoản thu/hoàn và trạng thái hàng thế nào? Có được cộng tiền hoàn nhánh này với tiền trả P của ca chính không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Đề nghị cũ có hàng 900.000đ, đủ W90 và G; hàng ròng 810.000đ, phí 20.000đ, tổng **830.000đ**. P:2/Q:1 có hàng 700.000đ, không đạt 800.000đ của W90 hoặc 850.000đ của G; tổng **720.000đ**, G:0. Lượng P lưu có thể vẫn là ba, nhưng tập mua mới chỉ hai nếu khách chọn như vậy.
2. W2 giữ hàng 900.000đ, giảm 90.000đ, phí 20.000 + 35.000 = 55.000đ, tổng **865.000đ**, G:1 nếu giữ nguồn thành công. Không tự chọn vì khách phải trả thêm và đổi phương án giao/nguồn. Có đủ hàng ở W2 không chứng minh khách đồng ý phí hoặc thời gian của W2.
3. Thu đủ 15:08 đã chuyển phục vụ; 15:17 không giải phóng hàng theo hạn chờ thu cũ. Mỗi P của ca chính thực trả 200.000đ. Hoàn một P **200.000đ**, tiền ròng **520.000đ** = P 200.000 + Q 300.000 + phí 20.000. Khoản hoàn chờ phải chiếm quyền, không được gửi trùng.
4. Ghi thực thu muộn **720.000đ** một lần và một nghĩa vụ hoàn **720.000đ**, theo dõi đang thực hiện/thành công riêng. Không lấy Q từ người khác, không phục hồi mã hoặc quà. Không cộng với 200.000đ trả P: đây là hai lịch sử độc lập, một nhánh có giao và trả P, một nhánh không tiếp tục sau hết giữ.

</details>

### Bài 3. Ưu đãi đổi phạm vi nhưng tổng checkout không đổi

Khách chọn L × 3, mỗi chiếc 199.999đ, và M × 2, mỗi chiếc 100.001đ. Phí giao 15.000đ, không có quyền khác. V50 giảm 50.000đ nếu tiền hàng trước mã từ 750.000đ.

Bản Q7 tính V50 trên cả L và M: giảm mỗi L 12.500đ, giảm mỗi M 6.250đ. Hàng ròng Q7 là 749.999đ. Chưa có ý định được chấp nhận hoặc nguồn được giữ. Trước mốc chấp nhận, phiên bản chương trình đổi: ngưỡng vẫn xét toàn bộ hàng, nhưng tập nhận giảm chỉ còn L. Bản Q8 phải chia 50.000đ đều theo giá ba L, lấy phần nguyên và cấp đồng dư theo thứ tự ổn định L-1 rồi L-2 rồi L-3. Cả L/M đều còn hàng.

Khách đồng ý Q8, đơn được nhận và thu/giao đủ. Chính sách bảo lưu tiền từng món giữ, không hoàn phí. Khách được nhận trả L-3 trước, sau đó M-1. Khoản hoàn L-3 còn chờ khi hồ sơ M-1 được duyệt; không có khoản hoàn nào khác. Các nguồn thanh toán đủ để hoàn và không có điều chỉnh quà.

Yêu cầu:

1. Kiểm tra ngưỡng và tính tiền ròng từng đơn vị Q7/Q8 cùng tổng checkout.
2. Giải thích vì sao Q7 không được dùng thay Q8 dù tổng giống nhau. Nêu tối thiểu những dữ kiện cần gắn với sự đồng ý.
3. Tính hai quyền hoàn, tổng quyền khi cả hai đang mở, tiền ròng sau lần đầu và sau cả hai lần thành công.
4. Đề xuất bốn tiêu chí nghiệm thu cho gửi lại, hồ sơ trùng đơn vị, đổi thứ tự hiển thị và thông báo hoàn muộn.
5. Nếu ở mốc nhận Q8 chỉ còn hai L, có được giữ tổng cũ bằng cách tự chuyển phần mã sang M không? Nêu cách tiếp tục đúng.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Hàng trước mã = 3 × 199.999 + 2 × 100.001 = **799.999đ**, đủ ngưỡng 750.000đ. Q7: mỗi L ròng 199.999 − 12.500 = **187.499đ**, mỗi M ròng 100.001 − 6.250 = **93.751đ**. Tổng hàng 3 × 187.499 + 2 × 93.751 = 749.999đ, cộng phí thành **764.999đ**. Q8: ba L cùng nền nên 50.000 chia ba có phần nguyên 16.666đ, dư hai đồng; L-1/L-2 giảm 16.667đ, L-3 giảm 16.666đ. Tiền L-1/L-2 là **183.332đ**, L-3 **183.333đ**; hai M không giảm, mỗi M **100.001đ**. Tổng hàng vẫn 549.997 + 200.002 = 749.999đ, checkout **764.999đ**.
2. Quyền hoàn từng đơn vị thay đổi; M không còn nhận mã và L nhận giảm nhiều hơn. Sự đồng ý phải gắn Q8, phiên bản chương trình, tập chọn/lượng, định danh đơn vị/phân bổ, phí và các điều kiện trọng yếu. Một tổng 764.999đ hoặc dấu đồng ý Q7 không đủ chứng minh đã đồng ý Q8.
3. L-3 có quyền **183.333đ**. M-1 có quyền **100.001đ**. Tổng quyền hai hồ sơ **283.334đ**; phần đang xử lý không được cấp lại. Sau hoàn L-3 thành công, ròng **581.666đ**; sau cả hai, ròng **481.665đ** = L-1 183.332 + L-2 183.332 + M-2 100.001 + phí 15.000. Nếu M-1 thành công trước thì ròng trung gian khác nhưng kết sổ cuối vẫn 481.665đ; không giả định hồ sơ đầu đã thành công chỉ vì hồ sơ sau được duyệt.
4. Có thể dùng: (a) gửi lại cùng ý định đặt/nội dung đọc cùng đơn và giữ một lần; (b) hồ sơ khác nhắm L-3 khi hồ sơ trước đang chờ không có thêm quyền 183.333đ; (c) đổi thứ tự dòng không chuyển đồng dư khỏi L-1/L-2 đã chốt; (d) hai thông báo thành công cùng khoản chỉ giảm chờ/tăng hoàn thành công một lần, thông báo cũ không kéo trạng thái thành công về đang xử lý.
5. Không được chuyển giảm sang M vì tập nhận mới chỉ L. Phải trả thiếu lượng và phương án khách có thể chọn, tính lại trên tập mới theo đúng ngưỡng/tập nhận và xin đồng ý đúng bản; không tự nhận thiếu hoặc thay chính sách để giữ tổng.

</details>

### Bài 4. Thiết kế hồ sơ hết hiệu lực và hai khoản hoàn còn mở

Ca độc lập Z-62: khách có K × 2, mỗi chiếc 300.001đ, và L × 1 giá 199.999đ. Không giảm hạng. V80 giảm 80.000đ nếu tổng hàng trước mã từ 750.000đ; tập nhận chỉ K, chia theo giá từng đơn vị, thứ tự ổn định K-1/K-2. G giá 0đ nếu hàng trước mã từ 750.000đ. Phí tiêu chuẩn 25.000đ; hỗ trợ 20.000đ khi tiền hàng ròng sau mã từ 700.000đ. Không khoản tiền khác.

Q9 lập 15:58, dùng trước 16:05 nhưng không bảo lưu mã, mở bán hoặc tồn. V80 kết thúc 16:00; L ngừng nhận mới 16:00:30. Chưa có ý định được nhận, giữ nguồn hoặc thực thu. Lúc 16:01 khách được đề xuất giữ K:2, không L/G, theo Q10; K còn đủ. Khách đồng ý 16:02 và I62 được chấp nhận thành O62 16:03; giữ/chờ thu trước 16:13. Ca chính thu đủ 16:04 rồi giao đủ. Chính sách trả bảo lưu tiền các món giữ và phí đã thực hiện. Nhận trả K-2, duyệt RF62-2; khi RF62-2 còn chờ thì nhận trả K-1 và duyệt RF62-1. Không có nghĩa vụ hoàn khác; nguồn thực thu đủ để hoàn.

Nhánh LATE thay cho ca chính từ sau nhận đơn: chưa thu tới 16:13, giữ đã hết và giải phóng hợp lệ, một K đã thuộc đơn khác; thực nhận đủ tiền O62 lúc 16:14. Chính sách không tự tiếp tục đơn khi thiếu nguồn. Không trộn nhánh này với hai hồ sơ trả của ca chính.

Yêu cầu:

1. Lập bảng Q9/Q10 theo từng đơn vị K, L, mã, quà, phí và tổng; giải thích vì sao chênh lệch tổng không phải khoản hoàn L.
2. Thiết kế bộ dữ liệu chấp thuận tối thiểu và hai kết quả khi gửi Q9 lúc 16:03: ý định mới theo Q9 so với gửi lại I62 đã được nhận theo Q10.
3. Lập sổ quyền/S/P cho hai hồ sơ trả: lúc cả hai chờ, sau RF62-2 thành công, và sau cả hai thành công; đối chiếu tiền ròng còn giữ.
4. Viết bốn GWT kiểm tra không nhân quyền khi hồ sơ lặp/trùng đơn vị, không giải phóng ca chính theo hạn cũ, không chuyển phân bổ theo sắp xếp và không ghi lùi kết quả thành công.
5. Tính thực thu và nghĩa vụ hoàn nhánh LATE; xác định hàng và thông báo khách, nêu vì sao không dùng Q10 hết hạn để phủ nhận khoản thu thực tế hoặc dùng nó tự nhận lại hàng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Q9 có hàng trước mã 2 × 300.001 + 199.999 = **800.001đ**, đủ V80/G. Mỗi K nhận 40.000đ giảm, còn **260.001đ**; L **199.999đ**; hàng ròng **720.001đ**. Hỗ trợ 20.000đ làm phí khách trả **5.000đ**; tổng **725.001đ**, G:1 dự kiến. Q10 chỉ K:2, mỗi K **300.001đ**, hàng **600.002đ**; V80 đã hết kỳ và giỏ mới cũng mất ngưỡng; G:0; dưới ngưỡng hỗ trợ nên phí **25.000đ**, tổng **625.002đ**. Tổng giảm **99.999đ**, không phải 199.999đ của L vì K mất 80.000đ giảm và phí tăng 20.000đ; trước đó chưa thu hay nhận đơn nên không phát sinh hoàn.
2. Bộ dữ liệu cần nối khách, tập K-1/K-2, Q9/Q10 và lý do đổi, phiên bản V80/quy tắc G/phí, tiền từng đơn vị, nguồn/hạn giữ, dấu đồng ý Q10 lúc 16:02, I62/nội dung và O62/kết quả 16:03. Một ý định mới theo Q9 lúc 16:03 không được nhận vì còn hạn bản không bảo lưu mã/mở bán; phải trả phương án hiện tại và xin đồng ý. Cùng I62 đã nhận Q10 thì đọc O62; nếu gắn I62 với Q9 khác nội dung phải trả xung đột, không chạy lại Q9 và không tạo đơn thứ hai.
3. Quyền mỗi K là **300.001đ** theo O62, không phải 260.001đ của Q9. Cả hai chờ: S=0đ, P=**600.002đ**, quyền chưa cấp thêm của hai đơn vị là 0đ; tiền đã hoàn chưa có. Sau RF62-2 thành công: S=300.001đ, P=300.001đ; thực thu trừ S = **325.001đ**, gồm nghĩa vụ phí cuối 25.000đ và khoản 300.001đ còn đang hoàn. Sau cả hai thành công: S=600.002đ/P=0đ, tiền ròng **25.000đ**, đúng phí đã thực hiện. Không nói khoản chờ của hồ sơ thứ hai đã về khách chỉ vì hàng đã nhận trả.
4. Bốn GWT có thể là: (a) RF62-2 đang chờ cho K-2, khi gửi lại R62-2 hoặc nhận hồ sơ khác nhắm K-2, thì không cấp thêm 300.001đ; (b) O62 thu đủ 16:04, khi đồng hồ 16:13 chạy, thì không giải phóng lượng đang phục vụ; (c) O62 đã chốt, khi đổi thứ tự hiển thị K-2/K-1, thì định danh và phần tiền giữ nguyên; (d) RF62-2 đã thành công, khi thông báo thành công tới lại hoặc thông báo đang xử lý cũ tới muộn, thì S vẫn 300.001đ cho nghĩa vụ ấy, không tăng lần nữa hoặc kéo ngược sang chờ. Chỉ giải phóng hàng trả để bán sau kết quả kiểm tra riêng.
5. Ghi một thực thu **625.002đ** và một nghĩa vụ hoàn **625.002đ** theo nguồn giao dịch; đang chờ/thành công theo kết quả thật. Không giành K đã thuộc đơn khác hoặc tự nhận K:1; nói rõ không tiếp tục sau hết giữ và đang xử lý khoản thực nhận theo trạng thái thực. Q10 hết hạn không xóa thực thu, nhưng thực thu cũng không khôi phục điều kiện hàng. Không cộng **600.002đ** quyền trả K của ca chính: nhánh LATE không có giao và nhận trả K như ca chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mã hết kỳ” và “giỏ mất ngưỡng” phải là hai nguyên nhân riêng, dù đều khiến khoản giảm bằng 0đ?
2. Một bản checkout còn hạn có luôn bảo lưu quà và quyền mở bán không? Cần đọc thêm điều gì?
3. Tại sao tổng Q1 thấp hơn Q0 vẫn cần sự đồng ý của khách, kể cả khi chưa có khoản thu?
4. Khi I17 chưa rõ kết quả, vì sao tạo ý định mới hoặc giải phóng mọi giữ có thể làm sai quyền của khách?
5. Đơn đã được nhận trước lúc mã hết hạn khác thế nào với đề nghị chưa được nhận có bản tính còn hạn?
6. Vì sao quyền hoàn 270.000đ đang chờ vừa không phải tiền đã về khách, vừa không phải quyền còn trống để người khác hoàn thêm?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hết kỳ thuộc thời gian của chương trình; mất ngưỡng thuộc tập và nền xét của đề nghị. Gia hạn mã không sửa được giỏ dưới ngưỡng; thêm đủ hàng không tự gia hạn mã. Tách lý do giúp chọn hành động và nghiệm thu đúng, không hướng khách sửa một điều kiện mà bỏ điều kiện còn sai.
2. Không. Cần đọc phạm vi bảo lưu giá/quyền, nguồn nào đã có giữ, mốc xét và điều kiện làm bản không dùng được. Một hạn tính tiền không tạo quyền nhận mới khi chào bán ngừng hoặc bảo đảm món quà cuối vẫn còn.
3. Khách có thể bị mất món cần mua, mất G, tăng phí hoặc đổi cấu hình dù tổng giảm. Đề nghị mới là nội dung khác, nên cần chọn và đồng ý đúng phiên bản trước chấp nhận; chưa thu chỉ cho biết chưa có tiền để hoàn, không cho phép tự đổi ý định.
4. Có thể cửa hàng đã nhận ý định nhưng mất phản hồi. Ý định mới có thể nhân đơn/giữ/thu, còn giải phóng vô điều kiện có thể tước hàng đang gắn cam kết thật. Cần đối chiếu chính ý định và từng nguồn, phân biệt chưa rõ với thất bại xác định.
5. Đơn cũ có bản cam kết lịch sử được bảo vệ theo chính sách đã nhận; điều kiện hiện tại không tự viết lại tiền. Đề nghị chưa nhận vẫn phải thỏa điều kiện tại mốc xét trong phạm vi bảo lưu, nên bản tính còn hạn không đủ để dùng mã đã hết kỳ. O0 và O17 minh họa hai lịch sử độc lập.
6. Quyết định đã dành 270.000đ cho đúng đơn vị và nghĩa vụ RF17-A1, nhưng chưa có xác nhận thực hiện thành công. Vì vậy P chiếm quyền chống lặp, S chưa tăng; khi thành công chỉ chuyển phần ấy từ P sang S một lần và mới đối chiếu tiền ròng 500.000đ.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt nguyên nhân và phạm vi: dừng nhận mới, thiếu lượng, mất mã/ngưỡng, thiếu quà và kết quả kiểm tra chưa rõ có đầu ra riêng.
- [ ] Mỗi bản nêu hạn dùng, điều kiện bảo lưu và những nguồn chưa giữ; ca đúng mốc kết thúc không được coi như trước hạn.
- [ ] Q0/Q1 khớp 1.010.000/770.000đ, A thay 240.000 thành 270.000đ; không gọi chênh lệch 240.000đ là tiền hoàn B.
- [ ] B-An ngừng nhận không tự chuyển sang B-Bình, giảm lượng, thay cấu hình hoặc nhận A/C khi khách chưa chọn.
- [ ] Sự đồng ý gắn tập mua, lượng, cấu hình, quà, từng lớp tiền/phí và đúng phiên bản, kể cả hai bản cùng tổng.
- [ ] Chấp nhận I17 chỉ khi đủ A:2/C:1; giữ thiếu hoặc chưa rõ có kết quả xử lý/bù trừ, không để nguồn mồ côi.
- [ ] Cùng ý định/nội dung đọc cùng O17, khác nội dung trả xung đột; không tạo ý định mới khi kết quả cũ chưa rõ.
- [ ] Thu đủ trước hạn chuyển sang phục vụ; đồng hồ chờ thu cũ không giải phóng cam kết đã chuyển trạng thái.
- [ ] Trả A-1 dùng 270.000đ theo O17; khoản đang chờ chiếm quyền, hai thông báo thành công chỉ cho S=270.000đ/ròng 500.000đ một lần.
- [ ] Nhánh thu muộn không tiếp tục ghi thực thu và hoàn đủ 770.000đ riêng; không lấy hàng khách khác hoặc cộng hoàn A vào nhánh đó.
- [ ] O0 đã nhận trước hết mã vẫn giữ căn cứ lịch sử; nhánh bên bán thiếu B hoàn 320.000đ/ròng 690.000đ theo chính sách riêng.
- [ ] COD chưa thu không tạo hoàn; nhận hàng trả và hoàn tiền không tự làm hàng khả dụng bán lại, bằng chứng không lộ dữ liệu riêng không cần thiết.

## Ghi nhớ

Điểm kết thúc của phân tích không phải là “đã hiện thông báo lỗi”. Đó là một chuỗi có thể đối chiếu: điều kiện nào mất hiệu lực, khách được chọn gì, bản nào đã đồng ý, cam kết nào thực sự được nhận, nguồn nào được giữ và tiền nào được hoàn khi chỉ một phần giao dịch thay đổi.

## Tài liệu tham khảo

Các nguồn dưới dùng để tra cứu mô hình và đối chiếu ranh giới xử lý; các ngưỡng, khoản tiền và chính sách mẫu trong bài không phải mặc định chung của những nền tảng này.

1. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview). Tra cứu dữ liệu dòng giỏ, phạm vi đóng băng giá/quyền và bản giao dịch của đơn để phân biệt điều kiện hiện tại với nội dung đã nhận.
2. [Shopify Storefront API — CartWarning](https://shopify.dev/docs/api/storefront/latest/objects/CartWarning). Tra cứu cảnh báo có loại, thông điệp và đối tượng bị ảnh hưởng; đối chiếu thiết kế phản hồi điều chỉnh thay vì gom mọi kết quả thành lỗi không mua được.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nhận diện yêu cầu gửi lại và kiểm tra nội dung theo khóa; dùng làm căn cứ phân tích chống lặp, không xem cơ chế của nhà cung cấp là toàn bộ vòng đời ý định nghiệp vụ.
