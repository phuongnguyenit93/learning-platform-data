# Phát hiện dấu hiệu hỏng, thiếu ruột và mất kiện theo từng công đoạn

> **Trọng tâm bài học:** Thiết kế điểm phát hiện hư hỏng, thiếu hàng và thiếu kiện bằng cách đối chiếu quan sát thực tế với nhật ký quét, bảng kê bàn giao và bằng chứng giao hàng đúng phạm vi. **Nguyên tắc cốt lõi:** Thiếu dữ liệu chưa phải mất kiện; chỉ nâng mức kết luận khi có bằng chứng và thẩm quyền, đồng thời giữ riêng trạng thái hàng, hồ sơ sự cố và nghĩa vụ COD.

## Mục tiêu học tập

- Phân biệt hỏng bao bì, hỏng hàng, thiếu ruột, thiếu kiện tại bàn giao và mất kiện được xác nhận trên cùng một bộ dữ kiện.
- Thiết kế bộ dữ liệu quan sát và điểm kiểm soát phù hợp từng công đoạn, xác định rõ phần đã kiểm và chưa kiểm.
- Đối chiếu tập mã kiện kỳ vọng với thực nhận sau khi xử lý quét trùng, sự kiện đến muộn và mất kết nối.
- Viết quy tắc chuyển trạng thái và tiêu chí nghiệm thu bảo toàn bằng chứng, không suy diễn nơi phát hiện thành bên gây ra.
- Kiểm chứng phạm vi POD và tính chênh lệch COD khi giao một phần mà không làm sai trạng thái các kiện chưa giao.

Một kiện bị rách tại điểm nhận không đồng nghĩa hàng bên trong đã hỏng. Một kiện chưa xuất hiện trên màn hình điểm đến cũng chưa chắc đã mất. Ngược lại, một vận đơn có trạng thái “đã giao” không chứng minh tất cả kiện của đơn hàng đã đến tay người nhận.

Trong nghiệp vụ logistics, phát hiện sự cố là quá trình đối chiếu **hàng hóa thực tế, dấu vết bàn giao và dữ liệu hệ thống** để nhận ra sai lệch đủ sớm, bảo toàn bằng chứng và chuyển đúng người xử lý. Bài này tập trung vào hàng tiêu dùng thông thường, không nguy hiểm, không có yếu tố sinh học; mọi kiểm đếm, mở kiện, xem chứng từ và tra cứu bằng chứng đều phải nằm trong quyền được giao.

Mục tiêu của người phân tích nghiệp vụ không phải tự phán quyết ai làm mất hàng. Mục tiêu là làm rõ: hệ thống phải báo điều gì, tại công đoạn nào, dựa trên dữ kiện nào, báo cho ai, và trong lúc chưa có kết luận thì hàng, trạng thái giao nhận, chứng từ và tiền thu hộ phải được xử lý ra sao.

## 1. Gọi đúng đối tượng trước khi gọi tên sự cố

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong theo dõi sự cố | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán; chứa dòng hàng, số lượng, giá trị và điều kiện giao được chấp nhận | Đánh dấu mất toàn bộ đơn khi mới thiếu một kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao | Lấy số vận đơn làm số kiện khi một vận đơn có nhiều kiện |
| Vận đơn | Hồ sơ vận chuyển gắn với hành trình, dịch vụ và các kiện theo mô hình của doanh nghiệp | Mặc định mọi đơn đều chỉ có một vận đơn hoặc mọi vận đơn đều chỉ có một kiện |
| Lần giao | Một lần thực hiện việc giao tại điểm nhận, có thời điểm, kết quả, bằng chứng và người thực hiện | Dùng bằng chứng của lần giao trước để xác nhận lần giao sau |
| Dòng hàng trong kiện | Mặt hàng, số lượng kỳ vọng và số lượng đã kiểm đếm khi được phép | Coi cân nặng là bản thay thế cho danh sách hàng bên trong |
| Lần bàn giao | Sự chuyển giao giữa hai bên hoặc hai khâu có phạm vi nhận cụ thể | Coi người quét mã là người đương nhiên đã nhận trách nhiệm giữ hàng |

Quan hệ giữa các đối tượng phải được lấy từ mô hình thực tế. Nếu hệ thống cho phép chia đơn thành nhiều vận đơn, gộp kiện vào bao trung chuyển hoặc đóng lại kiện, dữ liệu phải truy ngược được các quan hệ đó.

Ví dụ: đơn `DH-81` có sáu sản phẩm, đóng thành ba kiện `K-81A`, `K-81B`, `K-81C` trên một vận đơn `VD-81`. Người nhận nhận được một kiện ở lần giao `LG-81-1`. Kết quả đúng là giao một trong ba kiện theo điều kiện được phép, không phải “đã giao đủ đơn”, cũng không phải “mất một vận đơn”.

### 1.2. Phân biệt hiện tượng, mức xác minh và trách nhiệm

Ba lớp thông tin cần tách biệt:

1. **Hiện tượng:** rách vỏ, móp góc, đứt niêm phong, thiếu quét nhận, thiếu số lượng khi kiểm đếm.
2. **Mức xác minh:** dấu hiệu cần kiểm tra, sai lệch thực tế đã xác nhận, hoặc kết luận mất/hỏng theo quy trình được phê duyệt.
3. **Trách nhiệm:** bên nào phải giải trình, bên nào chịu trách nhiệm xử lý, và bên nào chịu bồi hoàn sau khi có kết luận phù hợp.

“Điểm B phát hiện” không tự suy ra “điểm B gây ra”. “Điểm A quét xuất cuối cùng” cũng không đủ chứng minh lỗi của điểm A. Thông tin này trước hết dùng để khoanh khoảng cần kiểm tra.

| Nhóm sự cố | Dấu hiệu ban đầu | Điều có thể xác nhận | Điều chưa được tự suy ra |
|---|---|---|---|
| Hư hỏng bao bì | Vỏ rách, móp, băng dán khác thường | Tình trạng bao bì tại thời điểm quan sát, nếu bằng chứng hợp lệ | Hàng bên trong chắc chắn hỏng |
| Hư hỏng hàng | Có dấu hiệu hàng bên trong vỡ, biến dạng hoặc không còn đáp ứng tình trạng đã thỏa thuận | Tình trạng hàng khi kiểm tra theo thẩm quyền và tiêu chí của mặt hàng | Nguyên nhân hoặc số tiền bồi thường chỉ từ một ảnh |
| Thiếu ruột | Có kiện nhưng nghi thiếu hàng bên trong | Số lượng thực đếm thấp hơn số lượng kỳ vọng hợp lệ, sau kiểm tra được phép | Chắc chắn có hành vi lấy cắp, hoặc thiếu tại công đoạn nào |
| Thiếu kiện tại bàn giao | Số kiện thực nhận ít hơn danh sách phải nhận đã chốt | Sai lệch về kiện ở ranh giới bàn giao | Kiện đã mất vĩnh viễn |
| Nghi mất kiện | Không xác định được vị trí sau các bước đối soát ban đầu | Mức độ chưa tìm thấy và phạm vi đã tìm kiếm | Được kết thúc vận chuyển hay tự động thanh toán bồi thường |
| Mất kiện được xác nhận | Đáp ứng điều kiện kết luận theo quy trình nội bộ/hợp đồng áp dụng và có người có thẩm quyền duyệt | Kết luận nghiệp vụ gắn với hồ sơ và thời điểm duyệt | Có thể xóa dấu vết cũ hoặc bỏ qua việc xử lý nếu tìm lại được |

## 2. Thiết kế điểm kiểm soát dọc hành trình

Một điểm kiểm soát hữu ích không chỉ ghi “đã quét”. Nó phải cho phép trả lời năm câu hỏi:

- Đang kiểm tra **kiện nào**, có thuộc danh sách phải xử lý ở đây không?
- Kiện **đang ở đâu**, trong phạm vi kho, tuyến hay lần bàn giao nào?
- **Tình trạng** tại lúc kiểm tra là gì? Có kiểm tra được phần bên trong không?
- Bên giao và bên nhận **xác nhận phạm vi nào**: nhận đủ kiện, nhận bao ngoài, hay đã kiểm đủ hàng?
- Nếu không khớp, **ai được xử lý tiếp** và phần nào cần tạm dừng?

Không cần mở toàn bộ kiện tại mọi điểm. Cần xác định mức kiểm tra phù hợp với dịch vụ, điều kiện đóng gói và quyền được giao. Ví dụ, nhận một bao trung chuyển còn nguyên niêm phong có thể chỉ xác nhận bao, mã niêm phong và tình trạng bao; không được trình bày như đã kiểm đủ từng kiện bên trong.

### 2.1. Bộ dữ liệu tối thiểu cho một lần quan sát

| Nhóm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Nhận diện | Mã kiện, mã vận đơn, mã đơn tham chiếu; mã bao hoặc kiện cha nếu có |
| Ngữ cảnh | Công đoạn, điểm xử lý, vị trí nội bộ được phép ghi nhận, mã bảng kê/lần bàn giao, mã lần giao nếu liên quan |
| Người và quyền | Người quan sát, đơn vị, vai trò; quyền kiểm tra, mở kiện, điều chỉnh và phê duyệt |
| Thời gian | Thời điểm sự việc xảy ra, thời điểm thiết bị ghi, thời điểm máy chủ nhận; nguồn thời gian và dấu hiệu mất kết nối |
| Tình trạng | Bao bì, niêm phong, số kiện thực thấy; số lượng hàng nếu thực sự được kiểm; trường nào không quan sát được |
| Đối chiếu | Phiên bản danh sách kỳ vọng, số lượng khai báo, trọng lượng tham chiếu có nguồn gốc và điều kiện đo |
| Bằng chứng | Ảnh, biên bản, xác nhận nhận/giao, chứng từ được phép truy cập; đường dẫn có kiểm soát quyền |
| Theo dõi | Mã sự kiện gốc, nguồn ghi nhận, lý do sửa/bổ sung, liên kết tới hồ sơ sự cố |

Giá trị “không kiểm tra được” khác với “không có hư hỏng”. Trường số lượng để trống khác với số lượng bằng không. Nếu giao diện tự điền “nguyên vẹn” hoặc “đủ hàng” khi nhân viên chỉ quét mã, dữ liệu sẽ tạo ra một sự xác nhận giả.

### 2.2. So sánh trên cùng đơn vị và cùng phạm vi

Trước khi tính thiếu, phải chốt:

- Danh sách kỳ vọng là phiên bản nào, có hiệu lực trước hay sau khi tách/gộp kiện?
- Đơn vị đếm là sản phẩm, kiện, bao hay vận đơn?
- Phạm vi là một xe/chuyến, một bảng kê, một lần giao hay toàn đơn?
- Kiện bị loại khỏi chuyến hoặc chuyển chuyến đã có xác nhận điều chỉnh hợp lệ chưa?

Với tập mã kiện kỳ vọng `E` và tập mã kiện thực nhận hợp lệ `A` trong cùng một lần bàn giao:

```text
Kiện chưa khớp nhận = E \ A
Kiện nhận ngoài danh sách = A \ E
```

Số bản ghi quét không phải số kiện. Ba bản ghi cùng mã `K-01` chỉ đại diện một kiện tại bước nhận đó, trừ khi chúng thuộc các sự kiện nghiệp vụ khác nhau cần giữ riêng. Cũng không được chỉ so tổng: kỳ vọng `K-01, K-02`, thực nhận `K-01, K-03` vẫn có một kiện thiếu và một kiện thừa dù tổng đều bằng hai.

## 3. Dấu hiệu cần tìm ở từng công đoạn

| Công đoạn | Dấu hiệu đáng chú ý | Bằng chứng/đối chiếu cần có | Phản ứng phát hiện ban đầu |
|---|---|---|---|
| Tiếp nhận từ người gửi | Rách, móp, niêm phong không đúng thỏa thuận; số kiện khác khai báo; hàng hoặc nhãn không khớp | Danh sách tiếp nhận, ảnh tình trạng ban đầu, số kiện thực nhận, cân nếu có, xác nhận ngoại lệ của hai bên | Ghi điều kiện tiếp nhận; làm rõ phần chưa nhận hoặc chưa kiểm; không mặc định “nhận nguyên vẹn” |
| Nhập kho | Kiện không nằm trong bảng kê; bảng kê có nhưng chưa thấy kiện; nhãn khó đọc; dấu hiệu mới so với lúc nhận | Bảng kê phiên bản đã chốt, log nhận, kiểm đếm khu tiếp nhận, xác nhận bên giao và nhận | Tách thiếu kiện khỏi thiếu quét; giữ kiện lệch mã để xác minh, không tự gán sang vận đơn gần giống |
| Lưu kho và xử lý nội bộ | Không tìm được ở vị trí dự kiến; bao bì thay đổi; kiện xuất hiện ở khu khác; điều chuyển không có nhận đối ứng | Lịch sử chuyển vị trí, kiểm kê theo khu, bản ghi xử lý ngoại lệ, dấu vết đóng lại kiện được phép | Tạo yêu cầu tìm kiếm theo phạm vi; ghi lần cuối xác minh có mặt, không đánh dấu mất chỉ vì sai ô chứa |
| Chia kiện, chia chọn, đóng bao | Thiếu mã con, quét nhầm hướng, một mã ở hai bao; nhãn cũ vẫn hoạt động sau đóng lại | Quan hệ kiện cha–con, danh sách đóng bao, mã niêm phong, phiên bản nhãn, phiếu đóng lại kiện | Chặn chốt danh sách sai theo quy tắc; xác minh thừa/thiếu theo tập mã, không chỉ tổng số |
| Xuất kho và giao trung chuyển | Đã lập bảng kê nhưng chưa có nhận thực tế; số kiện hoặc niêm phong không khớp; quét xuất nhưng hàng còn tại kho | Bảng kê xuất, kiểm đếm giao xe/chuyến, xác nhận nhận có ngoại lệ, log khu chờ xuất | Ghi chênh lệch ngay tại ranh giới bàn giao; không dùng “đã lập bảng kê” thay cho “đã bàn giao” |
| Nhận tại điểm trung chuyển/điểm phát | Có xuất đầu đi nhưng thiếu nhận đầu đến; bao rách; cân/tình trạng thay đổi; nhận dư mã | Nhận theo bao hay theo kiện, dữ liệu quét chờ đồng bộ, biên bản mở bao, danh sách nhận thực tế | Phân loại thiếu dữ liệu, thiếu kiện hoặc hư hỏng; khoanh khoảng từ lần xác minh tốt cuối tới lần phát hiện |
| Chuẩn bị giao và giao người nhận | Thiếu kiện trước khi ra tuyến; khách báo thiếu; ký nhận không nêu số kiện; POD không gắn đúng lần giao | Danh sách giao theo kiện, bàn giao cho người giao, kết quả từng lần giao, POD và ghi chú ngoại lệ | Xác nhận từng kiện giao/giữ lại/từ chối theo chính sách; không hoàn tất cả đơn từ một chữ ký không đủ phạm vi |
| Hoàn hàng | Thiếu kiện trong lô hoàn; kiện về không đúng mã; hàng thiếu/hỏng so với lúc nhận hoàn; thiếu đối ứng nhận hoàn | Mã luồng hoàn, liên kết kiện gốc, bảng kê hoàn, bằng chứng lúc nhận hoàn và lúc về kho | Mở sai lệch cho chặng hoàn, không mặc định tình trạng hiện tại đã có từ chặng giao đi |

### 3.1. Tình trạng đầu vào là mốc tham chiếu, không phải thủ tục trang trí

Nếu kiện đã móp khi tiếp nhận nhưng hệ thống không cho ghi ngoại lệ, mọi điểm sau có thể bị gán sai là nơi làm hỏng. Ngược lại, ghi “bao bì cũ” quá chung cũng không giúp phân biệt vết móp cũ với vết rách mới.

Cần chuẩn hóa mức mô tả đủ dùng: vị trí và loại dấu hiệu trên bao bì, tình trạng niêm phong, góc chụp nhận diện được mã kiện, người xác nhận và phần kiểm tra chưa thực hiện. Không cần thu thập thông tin cá nhân không liên quan trong ảnh.

### 3.2. Đóng lại hoặc chia kiện phải giữ quan hệ truy vết

Khi một kiện `K-20` được đóng lại thành `K-20A` và `K-20B`, không được để hệ thống đồng thời đòi nhận cả ba mã như ba kiện đang vận chuyển độc lập. Sự kiện đóng lại phải nêu thời điểm, lý do, thẩm quyền, danh sách nội dung chuyển sang từng kiện mới và trạng thái của mã cũ.

Nếu thiếu một mã con, cần xác minh quan hệ và danh sách có hiệu lực trước khi báo mất. Việc in lại nhãn cũng phải phân biệt với tạo một kiện mới; hai nhãn không được làm tăng số kiện thực tế.

## 4. Từ tín hiệu đến cảnh báo có thể hành động

### 4.1. Nhóm tín hiệu và cách diễn giải

**Tín hiệu vật lý:** bao rách, niêm phong không khớp, hàng biến dạng, số lượng thực đếm thiếu, trọng lượng lệch. Đây là quan sát tại thời điểm kiểm tra, không tự chỉ ra nguyên nhân.

**Tín hiệu hành trình:** có xuất mà thiếu nhận, có lên chuyến nhưng không có trong bàn giao đến, nhiều lần giao không có kết quả hợp lệ. Đây thường là lý do kiểm tra, chưa phải bằng chứng duy nhất về mất kiện.

**Tín hiệu dữ liệu:** cùng mã xuất hiện ở hai nơi bất hợp lý, quét ngoài danh sách, nhãn cũ sau đóng lại, sự kiện đến muộn hoặc thiếu khóa nhận diện. Cần xử lý chất lượng dữ liệu trước khi kết luận hàng thật bị mất.

**Tín hiệu từ người nhận/người gửi:** phản ánh thiếu hàng, nhận nhầm hoặc hư hỏng. Cần tạo hồ sơ tiếp nhận phản ánh ngay, gắn với đơn/kiện/lần giao và thu thập bằng chứng theo quyền. Không bác phản ánh chỉ vì vận đơn đã có POD, cũng không đổi sang kết luận mất chỉ từ phản ánh chưa xác minh.

Các tín hiệu có thể cùng tồn tại. Một kiện vừa rách vừa thiếu quét vẫn cần giữ hai mô tả; đóng cảnh báo đồng bộ không được làm biến mất hồ sơ hư hỏng.

### 4.2. Cân nặng và niêm phong là chỉ báo có điều kiện

Đối với cân nặng, cần biết đang so khối lượng thực cân hay khối lượng quy đổi, có cùng bao bì không, có thay đổi vật liệu đóng gói không, và số đo có nằm trong sai số được chấp nhận của điểm cân không. Chênh lệch vượt ngưỡng tạo yêu cầu kiểm tra; không tự xác nhận số sản phẩm thiếu từ phép chia khối lượng.

Ngưỡng nên được định nghĩa theo nghiệp vụ và khả năng đo, chẳng hạn kết hợp sai lệch tuyệt đối với tỷ lệ sai lệch. Cách kết hợp “vượt một trong hai” hay “vượt cả hai” phải được viết rõ. Bài này không đưa một ngưỡng chung cho mọi loại hàng.

Niêm phong còn nguyên cũng không chứng minh đủ hàng từ người gửi nếu bên nhận chưa từng kiểm bên trong. Niêm phong không khớp có thể do một lần mở kiểm tra và đóng lại hợp lệ chưa được liên kết, nên cần tra hồ sơ trước khi quy kết.

### 4.3. Cảnh báo phải chứa bước xử lý kế tiếp

Một cảnh báo “có thể mất hàng” nhưng không có phạm vi tìm kiếm sẽ đẩy việc suy đoán cho người vận hành. Cảnh báo hữu ích nên có:

- Mã kiện và lần bàn giao bị ảnh hưởng.
- Điều kỳ vọng, điều đã thấy và dữ liệu còn thiếu.
- Mốc xác minh có mặt gần nhất, kèm nguồn chứng cứ.
- Người/nhóm nhận xử lý và hạn phản hồi theo quy trình của doanh nghiệp.
- Hành động trước mắt: kiểm khu nhận, kiểm bảng kê sửa đổi, đồng bộ thiết bị, kiểm đếm được phép hoặc giữ kiện để kiểm tra.
- Điều kiện để đóng cảnh báo, nâng mức hoặc chuyển sang hồ sơ sự cố khác.

Các khoảng thời gian chờ nhận và thời hạn tìm kiếm phải theo tuyến, công đoạn, lịch vận hành và cam kết thực tế. Không dùng một thời gian cố định cho mọi chuyến rồi tự động kết luận mất khi quá hạn.

## 5. Đọc nhật ký quét khi dữ liệu không hoàn hảo

### 5.1. Quét trùng không phải nhận thêm một kiện

Cần phân biệt:

- **Gửi lại cùng sự kiện:** thiết bị mất kết nối rồi gửi lại. Dùng mã sự kiện nguồn hoặc khóa chống lặp được thống nhất để không cộng lần thứ hai.
- **Quét lại có chủ ý:** nhân viên quét xác minh, kiểm kê hoặc sửa nhầm. Vẫn giữ sự kiện nhưng diễn giải theo mục đích nghiệp vụ.
- **Một kiện có nhiều bước hợp lệ:** nhập kho, chuyển vị trí, xuất kho là ba sự kiện khác nhau, không được xóa bớt chỉ vì cùng mã kiện.

Không dùng khóa chống lặp chỉ gồm `mã kiện + loại sự kiện` cho toàn bộ hành trình: cùng kiện có thể hợp lệ nhập cùng kho ở hai chặng khác nhau, nhất là khi hoàn hàng. Khóa phải gắn với nguồn và phạm vi nghiệp vụ tương ứng.

### 5.2. Thứ tự máy chủ nhận không phải thứ tự thực tế

Một thiết bị có thể ghi nhận nhận kiện lúc 09:05 nhưng đến 09:40 mới đồng bộ. Trong thời gian đó, hệ thống đã nhận sự kiện đưa kiện vào vị trí lưu lúc 09:12 từ một thiết bị khác. Nếu chỉ sắp theo thời điểm đến máy chủ, hành trình có vẻ “lưu kho trước, nhận kiện sau”.

Yêu cầu phân tích cần nêu:

1. Lưu riêng thời điểm xảy ra và thời điểm máy chủ nhận.
2. Giữ số thứ tự nguồn hoặc thông tin phiên làm việc khi có để hỗ trợ đối soát.
3. Đánh dấu độ tin cậy của thời gian; đồng hồ thiết bị sai không được tự động thắng mọi bằng chứng khác.
4. Khi sự kiện đến muộn, tính lại sai lệch liên quan trong phạm vi được phép, không xóa lịch sử cảnh báo và thao tác xử lý đã thực hiện.
5. Không cho bản ghi cũ làm lùi trạng thái hợp lệ hiện tại chỉ vì nó đến sau; nếu có mâu thuẫn cần người kiểm tra, không âm thầm chọn một bản ghi làm đúng.

Một sự kiện ghi “nhận kiện” đến muộn có thể giải thích việc thiếu quét. Nó không tự phủ nhận biên bản thiếu hàng đã lập sau đó. Hai sự kiện mô tả hai khía cạnh khác nhau.

### 5.3. Khi mất kết nối, đánh dấu bất định thay vì bịa trạng thái

Điểm xử lý cần biết kiện nào đã được ghi nhận tại thiết bị nhưng chưa đồng bộ, ai đang giữ và các bàn giao nào chưa đủ xác nhận hệ thống. Nếu phải dùng chứng từ dự phòng, cần có mã chứng từ, phạm vi, người xác nhận và cách nhập bù để tránh đếm hai lần.

Không được dùng thao tác “đánh dấu đã nhận tất cả” để làm sạch màn hình trong khi chưa kiểm hàng. Khi khôi phục kết nối, đối soát sự kiện và chứng từ dự phòng trước khi đóng cảnh báo. Hàng có thể hiện diện thực tế nhưng dữ liệu chưa đủ; dữ liệu cũng có thể báo nhận nhưng hàng không có. Hai trường hợp cần hai bước kiểm tra khác nhau.

## 6. Luồng phát hiện và xác minh tại ranh giới bàn giao

Một luồng tham khảo, phải điều chỉnh theo quyền và mô hình vận hành thực tế:

```mermaid
flowchart TD
    A["Phát hiện tín hiệu tại công đoạn"] --> B["Nhận diện kiện và phạm vi bàn giao"]
    B --> C["Ghi tình trạng và bảo toàn bằng chứng"]
    C --> D["Đối chiếu bảng kê có hiệu lực, sự kiện và hàng thực tế"]
    D --> E{"Phân loại mức bằng chứng"}
    E -->|"Thiếu dữ liệu hoặc chờ đồng bộ"| F["Đối soát nguồn và chứng từ dự phòng"]
    F -->|"Bổ sung dữ kiện"| D
    E -->|"Sai lệch vật lý đã xác nhận"| G["Mở hồ sơ đúng loại và giao người xử lý"]
    E -->|"Chưa đủ dữ kiện"| H["Tìm kiếm hoặc kiểm tra trong phạm vi được giao"]
    H --> G
    G --> I["Người có quyền quyết định giữ hoặc cho đi tiếp"]
    I --> J["Cập nhật giao nhận, COD và chặng hoàn liên quan"]
```

Nhánh thiếu dữ liệu quay lại bước đối chiếu khi có thông tin mới; không phải lệnh tự động hạ mức hồ sơ vật lý đã được xác nhận. Luồng kết thúc ở quyết định xử lý có lưu dấu vết, không mặc định kết thúc bằng kết luận mất hoặc bồi thường.

### 6.1. Khi nghi hư hỏng hoặc thiếu ruột

1. Xác minh mã kiện và dấu hiệu, tránh gắn ảnh của kiện bên cạnh.
2. Ghi nhận tình trạng trước khi thay bao bì hoặc chuyển vị trí xử lý.
3. Tách phần đang quan sát được khỏi phần chưa kiểm tra: “rách vỏ, chưa mở kiểm” là mô tả hợp lệ.
4. Nếu cần mở kiện, xác định người có quyền, điều kiện chứng kiến/xác nhận và quy trình ghi số lượng. Không mở chỉ vì hệ thống có nút cho phép.
5. Đối chiếu số lượng thực đếm với bản kê nội dung hợp lệ. Nếu chỉ có “người gửi khai hai sản phẩm” nhưng chưa có bước kiểm trước, phải giữ nguồn gốc của con số kỳ vọng đó.
6. Lập kết quả: hỏng bao bì, hỏng hàng, thiếu hàng, không thấy sai lệch bên trong hoặc chưa kết luận; các kết quả có thể kết hợp.
7. Ghi xử lý tiếp theo được duyệt: giữ chờ, đóng lại, tiếp tục giao có điều kiện, hoàn hoặc chuyển đánh giá khác. Không mặc định mọi kiện rách đều phải hoàn, cũng không tự cho giao kiện đã có lệnh giữ.

Ví dụ: vỏ kiện rách và cân nhẹ hơn số đo lúc tiếp nhận là hai tín hiệu. Chỉ sau kiểm đếm được phép mới có thể ghi “thực có một, kỳ vọng hai”. Kết quả này xác nhận thiếu tại lúc kiểm, nhưng thời điểm bắt đầu thiếu vẫn cần xác minh.

### 6.2. Khi nghi thiếu hoặc mất kiện

1. Chốt danh sách kỳ vọng theo đúng lần bàn giao, trừ các điều chỉnh đã được chấp thuận trước đó.
2. Đối chiếu theo từng mã; tìm cả kiện thừa để phát hiện nhận nhầm, dán nhầm hoặc gộp sai.
3. Kiểm tra quét trùng, dữ liệu chờ đồng bộ, nhãn thay thế và các quan hệ bao–kiện.
4. Kiểm tra hàng thực tại khu liên quan và các điểm ngoại lệ được phân công; ghi phạm vi đã kiểm, thời gian và người xác nhận.
5. Đối chiếu bên giao và bên nhận: bên nào xác nhận thực giao/nhận kiện nào, có nhận kèm ngoại lệ không?
6. Nếu vẫn chưa tìm được, mở hoặc cập nhật hồ sơ nghi mất, xác định người phụ trách và mốc xử lý theo quy trình.
7. Chỉ đổi sang kết luận mất khi đủ điều kiện và thẩm quyền; nếu tìm thấy, ghi nơi tìm thấy, tình trạng và quyết định tiếp tục, không xóa hồ sơ cũ.

“Đã tìm ở kho” quá rộng để nghiệm thu. Cần biết đã kiểm những khu nào có liên quan, bảng kê nào, khoảng thời gian nào, còn nguồn dữ liệu hoặc xác nhận nào chưa có. Không đưa vị trí/ảnh/chứng từ sang người không có quyền chỉ để đẩy nhanh tìm kiếm.

### 6.3. Giữ riêng trạng thái vận chuyển và trạng thái sự cố

Không nên ép mọi thông tin vào một ô trạng thái. Một cách mô hình hóa là tách:

| Trục theo dõi | Ví dụ giá trị và ý nghĩa |
|---|---|
| Vận hành của kiện | Tại kho, đang trung chuyển, đang giao, đã giao, đang hoàn |
| Tình trạng quan sát | Bao bì rách, nghi thiếu ruột, xác nhận thiếu hàng, chưa kiểm bên trong |
| Hồ sơ sự cố | Mới ghi nhận, đang xác minh, chờ thông tin, có kết luận, đã xử lý |
| Quyết định xử lý | Giữ chờ kiểm, được phép tiếp tục, chuyển hoàn theo phê duyệt |
| Đối soát tiền | Chưa đến bước thu, đã thu chờ nộp, đã nộp, có chênh lệch |

Đây là các giá trị minh họa, không phải bộ trạng thái bắt buộc cho mọi doanh nghiệp. Quy tắc quan trọng là hệ thống phải biểu diễn được “kiện đang ở kho, đã xác nhận thiếu một sản phẩm, đang chờ quyết định” mà không biến nó thành “đã mất kiện” hoặc “đã hoàn tất”.

## 7. Liên hệ với giao một phần, POD và tiền thu hộ

### 7.1. POD phải chứng minh đúng phạm vi

Bằng chứng giao hàng, thường gọi là POD, cần liên kết với lần giao và danh sách kiện/số lượng mà nó thực sự xác nhận. Một chữ ký gắn với vận đơn nhiều kiện nhưng không ghi phạm vi có thể không đủ để phân biệt giao đủ với giao một phần.

Khi người nhận phản ánh thiếu, cần xác định:

- Thiếu cả một kiện hay thiếu sản phẩm trong kiện đã nhận?
- Người nhận xác nhận bao nhiêu kiện ở lần giao đó?
- Có ghi nhận rách, móp, từ chối hoặc nhận có ngoại lệ không?
- Kiện còn lại đang ở đâu; có lịch giao khác, lệnh giữ hay chặng hoàn không?
- Nếu có mở kiểm, việc kiểm tra được thực hiện theo điều kiện nào và ai xác nhận?

Không tái sử dụng POD của kiện đã giao cho kiện còn lại. Không yêu cầu một kiện bị giữ ở kho phải được gán kết quả giao thất bại nếu nó chưa hề tham gia lần giao đó.

### 7.2. COD là đối soát nghĩa vụ thu, không phải dấu hiệu thay thế cho hiện diện hàng

Bảng kê thu hộ phải nối được từ số tiền thu theo lần giao tới phạm vi kiện/dòng hàng được phép giao. Chính sách có thể không cho giao một phần hoặc yêu cầu thu theo cách khác với phân bổ từng kiện. BA phải xác minh chính sách thực tế, không tự giả định “giao nửa hàng thì thu nửa tiền”.

Nếu chính sách đã cho phép phân bổ COD theo phần giao, cần tách:

```text
Tiền phải thu của phần đã được phép giao
Tiền thực tế đã thu, kèm phương thức và chứng từ
Tiền người giao đã nộp/đã được ghi nhận vào bảng kê
Khoản còn phải xử lý của phần chưa giao hoặc phần hoàn
```

Thu thừa hoặc thiếu là sai lệch tiền, không chứng minh kiện mất. Ngược lại, thu đúng tiền không chứng minh đủ hàng. Khi có sự cố, không cho người xử lý hiện trường tự sửa COD gốc hoặc hoàn tiền ngoài thẩm quyền để làm khớp bảng kê.

Nếu phải điều chỉnh nghĩa vụ thu, cần giữ giá trị cũ, giá trị mới, căn cứ, người phê duyệt và liên kết với lần giao/sự cố. Đóng hồ sơ hư hỏng không tự động đóng chênh lệch COD và ngược lại.

## 8. Sản phẩm mẫu: thiếu quét khác thiếu ruột

### 8.1. Dữ kiện và quy ước của ví dụ

Đây là tình huống giả định để luyện phân tích, không phải dữ liệu vận hành hay quy định chung.

- Đơn `DH-81`, vận đơn `VD-81`, gồm ba kiện `K-81A`, `K-81B`, `K-81C`.
- Mỗi kiện theo bản kê có hai sản phẩm cùng loại, tổng sáu sản phẩm.
- Mỗi sản phẩm có giá trị thu hộ 150.000 đồng. Tổng COD ban đầu là 900.000 đồng, không có phí khác trong ví dụ.
- Chính sách được giả định đã cho phép giao theo từng kiện nguyên phần và phân bổ COD 300.000 đồng/kiện. Không được tự giao một sản phẩm của kiện thiếu khi chưa có quyết định riêng.
- Ba kiện được kiểm đếm hợp lệ và ghi nhận đủ hai sản phẩm khi đóng tại A. Mỗi kiện có khối lượng cả bao bì 1,20 kg. Số đo sau đây là khối lượng thực cân trên cùng điều kiện bao bì, chưa có đóng lại; việc dùng cân để cảnh báo đã được doanh nghiệp chấp thuận.
- Tại A, lần giao trung chuyển `BG-81` ghi thực giao ba kiện. Tại B, biên bản nhận ghi thực nhận ba kiện, trong đó `K-81B` có ngoại lệ về tình trạng.

### 8.2. Nhật ký cần đọc

| Thời điểm xảy ra | Thời điểm hệ thống nhận | Dữ kiện |
|---|---|---|
| 08:50 | 08:50 | A xác nhận giao ba mã kiện theo `BG-81`; tình trạng bao bì/niêm phong ghi nguyên vẹn tại lần quan sát này |
| 09:45 | 09:45 | B nhận `K-81A`, ngoại quan không có dấu hiệu mới |
| 09:46 | 10:10 | B quét nhận `K-81C` trên thiết bị đang mất kết nối; sự kiện có mã nguồn `EV-C-1` |
| 09:47 | 09:47 | B nhận `K-81B`: vỏ rách, niêm phong không khớp; cân 0,72 kg; chưa mở kiểm |
| 09:48 | 09:48 | Thiết bị gửi lại đúng sự kiện nhận `K-81B` đã gửi, cùng mã sự kiện nguồn |
| 09:50 | 09:50 | Biên bản nhận tại B xác nhận đủ ba mã kiện, nêu ngoại lệ của `K-81B`; người có quyền duyệt giữ kiện này để kiểm |
| 09:55 | 09:55 | Bộ đối chiếu quét báo thiếu sự kiện nhận `K-81C` so với ba mã trên bảng kê |
| 10:05 | 10:05 | Người được phép mở kiểm `K-81B`, có chứng kiến và biên bản: thực có một sản phẩm, bản kê kỳ vọng hai; xác nhận thiếu một sản phẩm tại thời điểm kiểm |
| 10:10 | 10:10 | Máy chủ nhận `EV-C-1`; đối chiếu với biên bản nhận và vị trí được xác nhận của `K-81C` tại B |
| 11:30 | 11:30 | Lần giao `LG-81-1` chỉ giao `K-81A`; POD ghi một kiện này, thu 300.000 đồng và đưa vào bảng kê COD tương ứng |

Sau lần giao, `K-81B` vẫn được giữ tại B chờ quyết định xử lý. `K-81C` ở B, được xác nhận chờ lượt giao tiếp theo, chưa tham gia `LG-81-1`.

### 8.3. Phân tích từng điểm dễ kết luận sai

**Tại 09:48:** số bản ghi nhận của `K-81B` là hai nhưng số kiện nhận vẫn là một. Cộng số dòng quét sẽ làm sai tổng và có thể che kiện thiếu quét khác.

**Tại 09:55:** dữ liệu quét đang thiếu `K-81C`, nhưng biên bản nhận đã nêu đủ ba kiện. Cần mở kiểm tra độ phủ sự kiện/chờ đồng bộ, không ghi “mất `K-81C`”. Nếu hai nguồn có mâu thuẫn chưa giải thích được, phải ghi mâu thuẫn để xác minh, không âm thầm chọn bản có lợi cho việc khớp số.

**Với `K-81B` trước 10:05:** có bằng chứng rách vỏ, niêm phong không khớp và giảm khối lượng 0,48 kg. Chưa được chuyển thành kết luận thiếu một sản phẩm chỉ bằng cân. Cũng chưa có căn cứ gọi sản phẩm còn lại bị hỏng.

**Tại 10:05:** thực đếm một so với kỳ vọng hai xác nhận thiếu một sản phẩm ở thời điểm kiểm. Kiện không mất vì vẫn có mặt tại B. Lần quan sát nguyên vẹn tại A và tình trạng tại B giúp khoanh khoảng điều tra, nhưng chưa đủ quy trách nhiệm cho một cá nhân hay đơn vị.

**Tại 10:10:** khi nhận dữ liệu đến muộn, cảnh báo thiếu sự kiện `K-81C` có thể được đóng với lý do đã đồng bộ và đối chiếu đủ. Hồ sơ hư hỏng/thiếu hàng của `K-81B` vẫn mở. Phải giữ dấu vết rằng cảnh báo đã tồn tại từ 09:55, không viết lại lịch sử như chưa từng có.

**Sau 11:30:** đơn có một trong ba kiện được giao, tương ứng hai trong sáu sản phẩm theo dữ kiện. Không ghi giao đủ đơn và không đánh dấu `K-81C` giao thất bại. COD phải thu cho phần được phép giao là 300.000 đồng, thực thu 300.000 đồng nên không lệch tại lần giao này. Phần 600.000 đồng gắn với hai kiện chưa giao còn phải theo dõi, không tự ghi đã thu hoặc đã miễn thu.

Nếu bảng kê COD của chính lần giao này lại ghi 900.000 đồng thực thu, chênh lệch so với nghĩa vụ thu của phần được giao là 600.000 đồng cần xác minh. Không được sửa số kiện giao thành ba để làm khớp tiền. Bài toán xử lý khoản thu thừa và thông tin với khách phải đi theo thẩm quyền riêng.

### 8.4. Bộ kết quả đầu ra để bàn giao thiết kế và kiểm thử

Với dữ kiện của nhánh chính, bộ kết quả tại cuối 11:30 phải đồng thời biểu diễn đủ các dòng sau. Các mã hồ sơ `HS-81B` và `CB-81C` dưới đây là mã minh họa do hệ thống cấp trong ví dụ.

| Đối tượng/phạm vi | Kết quả phải lưu và hiển thị | Căn cứ và điều kiện cập nhật tiếp |
|---|---|---|
| `BG-81` tại B | Thực nhận ba mã phân biệt; có ngoại lệ tình trạng ở `K-81B`; bản gửi lại không tăng số kiện | Biên bản 09:50 và sự kiện nguồn; phạm vi nhận kiện không bị biến thành kiểm đủ hàng bên trong |
| `K-81A`, `LG-81-1` | Đã giao một kiện, tương ứng hai sản phẩm; POD chỉ xác nhận `K-81A` tại lần giao này | POD 11:30; không lan kết quả sang `K-81B` hoặc `K-81C` |
| `K-81B`, `HS-81B` | Tại B, có lệnh giữ; rách vỏ, niêm phong không khớp; xác nhận thiếu một sản phẩm lúc 10:05; hồ sơ đang chờ quyết định | Liên kết ảnh trước mở, biên bản kiểm được phép, nguồn kỳ vọng hai và thực đếm một; chưa có kết luận nguyên nhân hay bên bồi hoàn |
| `K-81C`, `CB-81C` | Tại B chờ lượt giao; cảnh báo thiếu quét mở 09:55, đóng 10:10 vì đã đồng bộ và đối chiếu đủ | Giữ `EV-C-1`, thời điểm xảy ra 09:46, thời điểm nhận 10:10 và lý do đóng; không tạo lần giao thất bại |
| `DH-81` và `VD-81` | Giao một phần: một trong ba kiện, hai trong sáu sản phẩm; chưa hoàn tất | Tổng hợp từ kết quả từng kiện, không từ một nhãn trạng thái chung hoặc một POD |
| COD của `LG-81-1` | Phải thu 300.000 đồng; thực thu và bảng kê ghi 300.000 đồng; chênh lệch bằng 0; chưa đủ dữ kiện xác nhận đã nộp tiền | Chính sách phân bổ đã giả định và chứng từ của chính lần giao; không suy ra đã nộp chỉ vì đã kê |
| Phần chưa giao | Theo dõi riêng 600.000 đồng gắn với `K-81B` và `K-81C`; chưa thu, chưa miễn thu | Chỉ điều chỉnh theo quyết định hợp lệ; lệnh giữ hàng không tự tạo quyết định xóa nghĩa vụ tiền |

Ba điểm chọn thiết kế cần giữ khi triển khai:

1. **Đối chiếu theo hai lớp:** mã kiện chống việc dùng dòng quét lặp để bù kiện thiếu; số lượng nội dung chỉ được xác nhận ở bước kiểm được phép. Vì vậy hệ thống biểu diễn được “nhận đủ kiện nhưng thiếu một sản phẩm”.
2. **Tách hồ sơ theo vấn đề:** `CB-81C` theo độ phủ dữ liệu, `HS-81B` theo tình trạng vật lý. Đồng bộ thành công chỉ đóng đúng cảnh báo dữ liệu, không che mất thiếu hàng đã xác nhận.
3. **Gắn kết quả với đúng phạm vi:** POD, tiền phải thu, thực thu và tiền đã nộp là các dữ kiện riêng liên kết `LG-81-1`. Nhờ đó một lần giao hợp lệ không làm hoàn tất cả đơn, và kê tiền không bị nhầm thành nộp tiền.

**Nhánh ngoại lệ có thể kiểm thử:** Nếu một bản ghi nhập B xảy ra trước 11:30 của `K-81A` đến máy chủ sau khi đã giao, lưu lịch sử nguồn và đối soát thứ tự, nhưng không tự đưa kiện từ “đã giao” về “tại B”. Nếu bản ghi mâu thuẫn mã kiện hoặc thời gian chưa giải thích được, giao người có quyền xác minh. Nếu thay vào đó bảng kê của `LG-81-1` ghi thực thu 900.000 đồng, tạo sai lệch tiền +600.000 đồng chờ xác minh nguồn kê/thu, giữ nguyên phạm vi POD; đây là nhánh độc lập, không cộng thêm vào nhánh chính đã khớp tiền.

## 9. Chuyển kết quả phân tích thành quy tắc và tiêu chí nghiệm thu

Quy tắc tốt phải nêu đối tượng, đầu vào, điều kiện, kết quả và ngoại lệ. “Hệ thống phát hiện mất hàng” quá rộng để thiết kế và kiểm thử.

### 9.1. Một số quy tắc nghiệp vụ mẫu

| Mã | Quy tắc cần thống nhất với vận hành |
|---|---|
| DL-01 | Đối chiếu thiếu kiện theo mã kiện và phiên bản bảng kê có hiệu lực trong từng lần bàn giao; không lấy số dòng quét hoặc số vận đơn thay thế |
| DL-02 | Một bản gửi lại có cùng mã sự kiện nguồn không tạo thêm lần nhận vật lý, thêm số kiện hoặc thêm hồ sơ sự cố trùng |
| DL-03 | Thiếu sự kiện nhận chỉ tạo loại cảnh báo phù hợp với mức bằng chứng; không tự đổi thành mất kiện được xác nhận |
| DL-04 | Quan sát bao bì và kết quả kiểm bên trong là hai nhóm dữ kiện; chưa kiểm phải thể hiện rõ, không mặc định đủ hàng |
| DL-05 | Sự kiện đến muộn được dùng đối soát lại nhưng không được âm thầm ghi đè kết quả kiểm đếm hoặc làm lùi kết quả giao hợp lệ |
| DL-06 | Chỉ người có quyền mới được cho mở kiểm, bỏ giữ, điều chỉnh nghĩa vụ thu hoặc duyệt kết luận mất; mỗi quyết định có căn cứ và dấu vết |
| DL-07 | Khi giao một phần được phép, kết quả và POD phải chỉ rõ phần giao; phần giữ lại hoặc chờ giao không bị hoàn tất theo vận đơn tổng |
| DL-08 | Kiện được tìm lại phải có sự kiện tìm thấy và quyết định tiếp theo, không xóa hồ sơ mất/nghi mất và không tự giao tiếp nếu còn lệnh giữ |

Đây là mẫu để làm rõ yêu cầu, không phải chính sách thay thế cho hợp đồng và quy trình hiện hành. Các điểm như thời hạn xác minh, người phê duyệt, điều kiện giao một phần, điều chỉnh COD và kết luận mất phải được chủ quy trình xác nhận.

### 9.2. Tình huống nghiệm thu gắn với dữ liệu cụ thể

**Trường hợp A: đủ số nhưng sai mã**

- Cho bảng kê kỳ vọng `K-01`, `K-02`; nhận hợp lệ `K-01`, `K-03`.
- Khi chốt đối chiếu, hệ thống chỉ ra `K-02` chưa khớp và `K-03` ngoài danh sách.
- Không cho hiển thị “đủ” chỉ vì tổng nhận bằng hai.

**Trường hợp B: gửi lại khi mất kết nối**

- Cho một sự kiện nhận mã nguồn `EV-17` đã được xử lý.
- Khi thiết bị gửi lại đúng `EV-17`, tổng kiện nhận không tăng, hồ sơ sự cố không bị tạo trùng; dấu vết tiếp nhận bản gửi lại có thể tra cứu theo thiết kế.
- Nếu là quét kiểm kê mới có mã và mục đích khác, phải lưu đúng là kiểm kê, không bỏ vì cùng mã kiện.

**Trường hợp C: dữ liệu đến muộn**

- Cho cảnh báo thiếu nhận được mở trong khi chứng từ nhận ghi có kiện và một thiết bị chưa đồng bộ.
- Khi sự kiện nhận đến muộn được xác thực, hệ thống đối soát lại, ghi lý do đóng cảnh báo dữ liệu và giữ lịch sử.
- Một hồ sơ rách vỏ của cùng kiện không được đóng theo cảnh báo thiếu quét.

**Trường hợp D: cập nhật sai thứ tự**

- Cho kiện đã giao với POD hợp lệ; sau đó một sự kiện nhập kho cũ mới đến máy chủ.
- Hệ thống lưu sự kiện cũ với thời điểm/nguồn của nó nhưng không tự đổi kiện từ đã giao về tại kho.
- Nếu thời gian hoặc liên kết đối tượng mâu thuẫn chưa giải thích được, tạo nhiệm vụ xác minh thay vì ghi đè âm thầm.

**Trường hợp E: rách vỏ nhưng chưa mở kiểm**

- Cho ảnh bao bì rách và người ghi nhận không có quyền mở kiện.
- Hệ thống cho ghi dấu hiệu, bằng chứng và yêu cầu kiểm tra; thể hiện chưa kiểm bên trong.
- Không tự điền số hàng thực có bằng không và không tự xác nhận mất hàng.

**Trường hợp F: giao một phần có COD**

- Dùng chính dữ kiện `DH-81`, chỉ `K-81A` được phép giao ở `LG-81-1`.
- Khi POD và thu tiền được xác nhận, kết quả là giao một kiện, thực thu 300.000 đồng; hai kiện còn lại giữ đúng trạng thái riêng.
- Nếu nhập thực thu 900.000 đồng, xuất hiện chênh lệch 600.000 đồng cần xử lý; không thay đổi POD, danh sách kiện giao hoặc COD gốc để tự cân bằng.

**Trường hợp G: nghi mất rồi tìm thấy**

- Cho một kiện đang có hồ sơ nghi mất, đã giao người phụ trách tìm kiếm.
- Khi xác nhận tìm thấy tại khu xử lý ngoại lệ, ghi người xác nhận, thời điểm, tình trạng, vị trí và liên kết hồ sơ.
- Trạng thái tìm thấy không tự xóa phản ánh của khách, khoản tiền đang tranh lệch hoặc yêu cầu giữ kiện chưa được giải quyết.

**Trường hợp H: đóng lại kiện có nhãn mới**

- Cho `K-20` đã được đóng lại hợp lệ thành `K-20A`, `K-20B`, quan hệ và thời điểm có hiệu lực đã có trong hệ thống.
- Khi điểm sau nhận hai mã con, đối chiếu phải dùng danh sách hiện hành; không báo thiếu mã cha như một kiện thứ ba đang phải nhận.
- Nếu quét nhãn cũ, chuyển vào kiểm tra nhãn/quan hệ, không tự tạo thêm một kiện vật lý.

## 10. Những câu hỏi BA phải chốt với người vận hành

- Ở mỗi điểm, ai xác nhận đang giữ kiện và xác nhận đến mức bao ngoài, từng kiện hay nội dung bên trong?
- Bảng kê nào là nguồn kỳ vọng chính thức? Khi sửa sau bàn giao, lịch sử và hai bên được biết như thế nào?
- Một bao niêm phong có được nhận thay cho danh sách kiện con không? Khi nào mới xác nhận nội dung bao?
- Những dấu hiệu nào bắt buộc giữ kiện? Ai được mở, đóng lại, bỏ giữ và cho giao tiếp?
- Trong thời gian thiết bị mất kết nối, chứng từ nào có hiệu lực vận hành và cách nhập bù chống đếm trùng là gì?
- Ai có quyền kết luận thiếu hàng, ai có quyền kết luận mất kiện, và điều kiện chuyển giữa các mức xác minh là gì?
- Giao một phần có được phép không, theo kiện hay theo dòng hàng? POD và COD phải chia ra sao?
- Khi khách phản ánh sau khi đã ký nhận, hồ sơ được tiếp nhận và đối chiếu thế nào mà không phủ nhận phản ánh từ đầu?
- Trên chặng hoàn, tình trạng được so với mốc nào và ai nhận trách nhiệm xử lý ngoại lệ?
- Khi tìm lại được kiện hoặc sự kiện đến muộn, những cảnh báo nào được đóng, những nghĩa vụ nào vẫn phải xử lý?

Các câu hỏi này giúp biến khái niệm chung “hư hỏng, thất lạc” thành quy tắc vận hành kiểm chứng được. Điểm cốt lõi là luôn giữ rõ ba ranh giới: **thiếu dữ liệu khác thiếu hàng; thiếu hàng trong kiện khác mất cả kiện; nơi phát hiện khác nơi gây ra và khác bên chịu trách nhiệm sau cùng**.

## Lỗi thường gặp và cách sửa

| Lỗi/biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy bốn dòng nhận làm bằng chứng đã nhận bốn kiện, dù có hai dòng cùng sự kiện | Nhầm bản ghi kỹ thuật với đơn vị vật lý; có thể che mã kiện thực sự thiếu | Giữ dấu vết gửi lại nhưng đếm tập mã kiện theo lần bàn giao. Sai: nhận bốn dòng là đủ. Đúng: ba mã phân biệt, liệt kê mã thứ tư chưa khớp |
| Thấy thiếu quét liền chuyển kiện sang “mất đã xác nhận” | Bỏ qua thiết bị chưa đồng bộ và chứng từ nhận; có thể chặn giao hoặc khởi tạo xử lý sai | Tạo cảnh báo thiếu sự kiện, kiểm trạng thái đồng bộ và hiện diện thực; chỉ nâng mức mất theo điều kiện và quyền duyệt đã thống nhất |
| Cân giảm rồi chia cho khối lượng một sản phẩm để chốt thiếu ruột | Bao bì, điều kiện cân và sai số có thể khác; kết luận số lượng không có chứng cứ kiểm đếm | Lưu số đo và nguồn, tạo yêu cầu kiểm tra; trường thực đếm để “chưa kiểm” tới khi kiểm được phép và lập biên bản |
| Bản ghi nhập kho cũ đến sau POD làm lùi kiện về “tại kho” | Dùng thứ tự máy chủ nhận thay hành trình thực; nhân viên có thể lập lại giao hoặc tìm một kiện đã giao | Tách thời điểm xảy ra/nhận; kiểm nguồn và quy tắc chuyển trạng thái. Lưu sự kiện cũ, không tự ghi đè kết quả giao hợp lệ; mâu thuẫn thì mở xác minh |
| Một POD của vận đơn tự hoàn tất mọi kiện | Không lưu phạm vi xác nhận của lần giao; các kiện giữ tại kho biến thành đã giao trên màn hình | Yêu cầu danh sách mã kiện của từng POD và lần giao; chỉ tổng hợp giao đủ khi mọi phần phải giao đều có kết quả đáp ứng chính sách |
| Sửa tiền phải thu hoặc số kiện giao cho khớp bảng kê tiền | Trộn nghĩa vụ thu, thực thu và đã nộp; xóa dấu vết chênh lệch, gây sai đối soát với khách và người giao | Giữ các giá trị gốc, tính lệch ở đúng lần giao, ghi chứng từ và người xử lý; mọi điều chỉnh phải có căn cứ, thẩm quyền và lịch sử |
| Gán ảnh rách vỏ hoặc nơi phát hiện thành kết luận người gây hỏng | Bằng chứng sai mã/phạm vi hoặc suy luận trách nhiệm vượt quá dữ kiện; hồ sơ khó xác minh lại | Kiểm liên kết ảnh–mã kiện–lần quan sát, lưu người/thời điểm và quyền xem. Ghi “phát hiện tại B”, không ghi “B gây hỏng” khi chưa có kết luận được duyệt |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định cho hàng thông thường. Không cộng dồn mã kiện, tiền hay kết luận giữa các bài. Trả lời theo số bài và số yêu cầu trong bài để đối chiếu với đáp án.

### Bài 1. Đúng tổng nhưng sai mã

**Đầu vào:** Bảng kê `BG-101` phiên bản 1 kỳ vọng ba kiện `P-11`, `P-12`, `P-13`. Bên nhận đã kiểm thực tế và ghi nhận `P-11`, `P-12`, `P-14`; mỗi mã chỉ có một sự kiện nhận. Chưa có sửa bảng kê hay quan hệ đổi nhãn được duyệt; chưa kiểm hàng trong kiện.

1. Tính tập kiện chưa khớp, tập kiện ngoài danh sách và số kiện thực nhận.
2. Viết một dòng kết quả đối chiếu đủ cho người vận hành hành động và một bước xác minh tiếp theo. Nêu liệu được chốt đủ nhận theo bảng kê hay chưa.

### Bài 2. Sự kiện đến muộn không làm lùi kết quả giao

**Đầu vào:** `P-21` được nhận thực tế tại B lúc 08:10, sự kiện nguồn `EV-21` còn trên thiết bị mất kết nối. Biên bản dự phòng `BB-21` xác nhận đúng mã kiện, phạm vi nhận và người nhận. Hệ thống mở cảnh báo thiếu quét nhận lúc 08:30. Lúc 10:00, `P-21` được giao trong `LG-21`, có POD hợp lệ xác nhận đúng kiện. Lúc 10:20, `EV-21` đồng bộ, thời điểm xảy ra 08:10 phù hợp chứng từ; lúc 10:21 thiết bị gửi lại đúng `EV-21`. Không có dấu hiệu hư hỏng hoặc mâu thuẫn khác.

1. Lập kết quả đối soát của hai lần nhận `EV-21`, gồm số sự kiện nghiệp vụ nhận mới, trạng thái vận hành cuối và cách xử lý cảnh báo 08:30.
2. Viết hai tiêu chí Given–When–Then: một cho bản ghi cũ đến muộn và một cho bản gửi lại. Nêu bằng chứng phải giữ để kiểm tra sau này.

### Bài 3. Giao một phần và lệch bảng kê tiền

**Đầu vào:** Đơn `DH-31`, vận đơn `VD-31` có hai kiện `P-31A`, `P-31B`. Chính sách trong bài cho phép giao nguyên từng kiện, COD phân bổ lần lượt 240.000 đồng và 360.000 đồng, không phí khác. Chỉ `P-31A` ra giao ở `LG-31`, POD xác nhận một kiện này. `P-31B` đang bị giữ tại B do bao bì rách, chưa mở kiểm. Chứng từ thu hợp lệ của `LG-31` ghi khách trả 240.000 đồng; bảng kê COD của cùng lần giao lại nhập thực thu 600.000 đồng. Chưa có chứng từ nộp tiền.

1. Lập bảng trạng thái hai kiện, kết quả toàn đơn và phạm vi POD. Nêu điều gì chưa được kết luận về `P-31B`.
2. Tính nghĩa vụ thu của lần giao, lệch số kê so với chứng từ thu và phần nghĩa vụ chưa giao. Phân biệt lệch kê với thu thừa thực tế.
3. Đề xuất cách xử lý có dấu vết mà không sửa POD hay tự miễn nghĩa vụ thu; viết một tiêu chí nghiệm thu ngăn hoàn tất toàn đơn.

### Bài 4. Khi nào mới được nói là mất?

**Đầu vào:** Một lần bàn giao `BG-92` có danh sách đã chốt gồm `K-91`, `K-92`, `K-93`, `K-94`. Bên giao ghi xuất bốn kiện. Bên nhận kiểm đếm và ký nhận ba kiện, có ngoại lệ ghi thiếu `K-94`. Các dữ kiện khác:

- Máy chủ có bốn dòng quét nhận: `K-91`, `K-92`, `K-92`, `K-93`. Hai dòng `K-92` là cùng sự kiện được gửi lại.
- Không có điều chỉnh danh sách được chấp thuận, không có tách/gộp hoặc nhãn thay thế.
- Các thiết bị liên quan đã đồng bộ, không còn sự kiện chờ gửi.
- Bên nhận đã kiểm khu tiếp nhận được phân công và chưa thấy `K-94`. Việc đối chiếu với bên giao và các khu liên quan khác chưa hoàn tất.
- `K-93` có vết móp bao bì mới được ghi tại điểm nhận; chưa được phép mở kiểm.
- Chưa có lần giao người nhận, chưa phát sinh thu hộ.

**Đầu ra yêu cầu:** Lập kết quả xử lý trả lời bốn câu sau và viết thêm hai tiêu chí Given–When–Then cho giới hạn kết luận mất và giới hạn kiểm bên trong.

1. Bên nhận thực nhận bao nhiêu kiện? Mã nào chưa khớp?
2. Có đủ căn cứ kết luận `K-94` đã mất không? Việc tiếp theo là gì?
3. Với `K-93`, có được xác nhận hỏng hàng bên trong không?
4. Những hồ sơ hoặc trạng thái nào cần tách riêng để không che lấp sự cố?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

1. Thực nhận ba kiện; chưa khớp `E \ A = {P-13}`; ngoài danh sách `A \ E = {P-14}`. Tổng bằng ba không chứng minh đúng danh tính các kiện phải nhận.
2. Kết quả: “`BG-101` v1: nhận ba mã, thiếu đối ứng `P-13`, có `P-14` ngoài danh sách, chưa chốt đủ theo bảng kê; chưa kiểm nội dung.” Kiểm mã/nhãn và chứng từ với bên giao, đồng thời giao người xác minh vị trí `P-13` và nguồn của `P-14` trong phạm vi được phép. Không tự đổi tên `P-14` thành `P-13` vì chưa có căn cứ.

### Đáp án Bài 2

1. Lúc 10:20 bổ sung một sự kiện nghiệp vụ nhận; lúc 10:21 thêm không sự kiện nhận mới, vì cùng mã nguồn và cùng nội dung. Kiện vẫn “đã giao” theo POD 10:00. Đóng cảnh báo thiếu quét bằng lý do sự kiện đã đồng bộ và khớp `BB-21`, giữ nguyên lịch sử mở 08:30 và thời điểm đóng 10:20.
2. **Given** `P-21` đã giao với POD hợp lệ, **When** sự kiện nhận xảy ra 08:10 đến máy chủ 10:20 và được đối soát với `BB-21`, **Then** thêm sự kiện vào lịch sử nhận, đóng đúng cảnh báo dữ liệu nhưng không lùi trạng thái giao. **Given** `EV-21` đã được xử lý, **When** bản gửi lại giống hệt đến 10:21, **Then** không tăng số kiện, không tạo sự kiện nhận nghiệp vụ hoặc cảnh báo trùng. Giữ `EV-21`, thời điểm xảy ra/nhận, liên kết `BB-21`, POD/`LG-21`, dấu vết bản gửi lại và căn cứ đóng cảnh báo để có thể tái kiểm chứng.

### Đáp án Bài 3

1. `P-31A`: đã giao trong `LG-31`, POD xác nhận đúng một kiện. `P-31B`: tại B, đang giữ, rách bao bì, chưa kiểm bên trong; chưa xác nhận hỏng hàng, thiếu ruột hoặc mất kiện. `DH-31`/`VD-31` giao một phần, chưa hoàn tất vì còn một kiện chưa giao; POD không bao phủ kiện giữ tại B.
2. Phải thu `LG-31` = 240.000 đồng; chứng từ thực thu = 240.000 đồng; bảng kê cao hơn chứng từ `600.000 − 240.000 = 360.000` đồng. Đây là lệch kê cần xác minh, không đủ căn cứ nói khách thực tế bị thu thừa 360.000 đồng. Phần nghĩa vụ chưa giao là 360.000 đồng của `P-31B`, chưa thu hoặc miễn; trạng thái đã nộp tiền chưa xác định vì không có chứng từ.
3. Gắn sai lệch với `LG-31`, bản kê và chứng từ thu, giao người có quyền đối soát. Nếu xác nhận lỗi nhập kê, sửa theo luồng có lưu số cũ 600.000 đồng, số đúng 240.000 đồng, lý do, căn cứ, người duyệt và thời điểm; giữ nguyên POD, nghĩa vụ gốc và lệnh giữ kiện. **Given** chỉ `P-31A` có POD và `P-31B` đang giữ, **When** chốt `LG-31`, **Then** ghi giao một phần, không hoàn tất `DH-31`/`VD-31`, và không tự đổi `P-31B` thành đã giao hoặc miễn thu. Quy tắc này ngăn lỗi tiền lan sang trạng thái hàng.

### Đáp án Bài 4

1. Thực nhận ba kiện phân biệt; `K-94` chưa khớp. Dòng lặp `K-92` không bù được kiện thiếu.
2. Có căn cứ xác nhận thiếu kiện tại ranh giới nhận, không phải chỉ thiếu quét vì đã kiểm đếm và đồng bộ. Chưa đủ để tự duyệt mất theo quy trình. Cần lưu ngoại lệ bàn giao, mở hoặc cập nhật hồ sơ nghi mất, đối chiếu bên giao, xác minh phạm vi tìm kiếm còn lại và giao người xử lý theo thời hạn được quy định.
3. Chỉ xác nhận được tình trạng móp bao bì tại lần quan sát, chưa xác nhận hỏng hàng bên trong. Cần giữ trạng thái chưa kiểm và xin xử lý theo thẩm quyền nếu phải mở.
4. Tách kết quả đối chiếu nhận kiện, hồ sơ nghi mất `K-94`, dấu hiệu móp của `K-93`, tình trạng vận hành từng kiện và quyết định giữ/cho đi tiếp. Không tạo chênh lệch COD vì dữ kiện chưa có nghĩa vụ thu tại một lần giao hay số tiền thực thu; cũng không dùng nhãn “đã thu đủ” khi chưa giao.

Hai tiêu chí nghiệm thu tổng hợp:

- **Given** `K-94` chưa có nhận thực tế và mới kiểm một khu, **When** chốt kết quả đối chiếu `BG-92`, **Then** ghi thiếu tại nhận, cập nhật hồ sơ nghi mất và công việc xác minh còn lại, không tự chuyển “mất đã xác nhận” khi chưa đủ điều kiện và quyền duyệt.
- **Given** `K-93` móp vỏ, chưa có kiểm bên trong được phép, **When** lưu quan sát, **Then** ghi đúng móp bao bì và “chưa kiểm bên trong”, không điền số thực có bằng không hoặc xác nhận hỏng hàng; yêu cầu kiểm thêm phải chuyển đúng người có quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “nơi phát hiện”, “nơi có mặt được xác minh cuối cùng” và “bên chịu trách nhiệm bồi hoàn” không phải một khái niệm?
2. Khi một bao trung chuyển được nhận còn nguyên niêm phong, có được mặc định mọi kiện con và hàng trong kiện đều đã kiểm đủ không? Vì sao?
3. Tại sao khóa chống lặp chỉ gồm mã kiện và loại sự kiện cho toàn hành trình có thể làm mất dữ liệu hợp lệ ở chặng hoàn?
4. Nếu tìm lại một kiện đang có hồ sơ nghi mất nhưng còn lệnh giữ vì hư hỏng, hệ thống được cập nhật gì và chưa được làm gì?
5. “Không kiểm tra được số lượng” khác số lượng bằng không thế nào khi thiết kế biểu mẫu kiểm nhận?
6. Vì sao đã thu đúng COD không chứng minh đã giao đủ hàng, và đóng hồ sơ hàng không đồng nghĩa đóng đối soát tiền?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Nơi phát hiện xác định lúc và chỗ quan sát dấu hiệu; mốc có mặt cuối giúp khoanh khoảng xác minh; trách nhiệm bồi hoàn phải theo kết luận có căn cứ và thẩm quyền/quy trình áp dụng. Một ảnh tại B hoặc lần quét ở A không tự chứng minh ai gây ra sự cố.
2. Không. Nhận bao có thể chỉ xác nhận mã bao, niêm phong và ngoại quan, không phải đã kiểm từng kiện con hay nội dung. Cần lưu mức kiểm thực tế và quan hệ bao–kiện để không tạo xác nhận đủ hàng giả.
3. Kiện có thể nhập cùng kho lần nữa khi hoàn; cùng mã và loại sự kiện nhưng khác chặng/lần bàn giao là sự kiện mới hợp lệ. Khóa phải phân biệt nguồn và phạm vi nghiệp vụ, chỉ loại bản gửi lại tương ứng, không xóa cả lần nhận hoàn.
4. Được ghi sự kiện tìm thấy, mã kiện, thời điểm, nơi tìm, người xác nhận, tình trạng và liên kết hồ sơ; cập nhật phần chưa tìm thấy bằng căn cứ phù hợp. Chưa được tự xuất giao, bỏ lệnh giữ, xóa lịch sử nghi mất hoặc đóng phản ánh/tiền còn vướng vì các nghĩa vụ đó cần quyết định riêng.
5. “Không kiểm tra được” là thiếu thông tin về nội dung; bằng không là một kết quả kiểm thực tế xác nhận không có hàng trong phạm vi đếm. Biểu mẫu phải có giá trị chưa kiểm và quyền nhập kết quả, tránh tự điền 0 vì sẽ biến thiếu dữ liệu thành xác nhận thiếu toàn bộ.
6. Tiền đúng chỉ chứng minh khớp nghĩa vụ thu trong phạm vi đã đối chiếu, không chứng minh hiện diện hay đủ số lượng hàng. Hồ sơ hàng và bảng kê tiền có bằng chứng, người duyệt, điều kiện đóng riêng; một hồ sơ đã xử lý vẫn có thể còn chênh lệch tiền hoặc thiếu chứng từ nộp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quy tắc chỉ rõ đơn, kiện, vận đơn, lần giao hay lần bàn giao; có đơn vị đếm và phạm vi đối chiếu xác định.
- [ ] Bảng kê kỳ vọng có phiên bản, thời điểm hiệu lực và điều chỉnh được duyệt; thử trường hợp đúng tổng nhưng sai mã vẫn phát hiện đủ thiếu/thừa.
- [ ] Bản gửi lại cùng sự kiện không tăng số kiện; lần kiểm kê mới và lần nhận hoàn hợp lệ không bị loại nhầm.
- [ ] Thời điểm xảy ra và thời điểm máy chủ nhận được lưu riêng; sự kiện cũ đến muộn không tự lùi trạng thái giao hợp lệ.
- [ ] Mất kết nối có chứng từ/nguồn dự phòng và cách nhập bù chống lặp; đóng cảnh báo chỉ sau khi đối soát đủ căn cứ.
- [ ] Ngoại quan, kiểm bên trong và mức kết luận có trường riêng; chưa kiểm không bị biến thành nguyên vẹn, đủ hàng hoặc số lượng 0.
- [ ] Hồ sơ nghi mất ghi rõ phạm vi đã tìm, nguồn còn thiếu, người phụ trách và điều kiện/thẩm quyền nâng mức; không dùng quá hạn đơn lẻ để tự kết luận mất.
- [ ] Mở kiểm, giữ, bỏ giữ, đóng lại kiện và thay nhãn có căn cứ, người có quyền cùng quan hệ truy vết mã cũ–mới.
- [ ] POD gắn đúng lần giao và danh sách kiện thực giao; thử giao một phần không hoàn tất kiện giữ tại kho hoặc phần chưa tham gia giao.
- [ ] COD tách phải thu, chứng từ thực thu, số kê và đã nộp; lệch tiền không tự sửa phạm vi giao hay nghĩa vụ gốc.
- [ ] Tìm thấy kiện hoặc đồng bộ muộn giữ lịch sử, lý do cập nhật; không tự đóng hồ sơ vật lý, lệnh giữ và sai lệch tiền không liên quan.
- [ ] Ảnh/chứng từ liên kết đúng mã kiện và lần quan sát; chỉ người có quyền được truy cập, không thu thập thông tin cá nhân ngoài mục đích xác minh.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế nhận diện và bằng chứng truy vết; không thay thế chính sách mở kiểm, thời hạn kết luận mất, phân bổ COD hoặc thẩm quyền bồi hoàn của doanh nghiệp. Khi áp dụng, chọn phiên bản chuẩn và quy trình thực tế đã được chủ nghiệp vụ xác nhận.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện truy vết, thời điểm, vị trí và liên kết đối tượng để thiết kế nhật ký bàn giao, lưu lịch sử và xử lý dữ liệu đến muộn.
2. [GS1 — Core Business Vocabulary (CBV), tra theo tên trong thư viện tiêu chuẩn GS1](https://www.gs1.org/) — Tra cứu từ vựng bước nghiệp vụ và tình trạng đối tượng; dùng để rà tính nhất quán của mã diễn giải nhận, xuất, kiểm tra và ngoại lệ, không suy diễn mã trạng thái thành kết luận trách nhiệm.
3. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc) — Tra cứu định danh đơn vị logistics để phân biệt kiện/đơn vị gom với đơn hàng hoặc vận đơn khi đối chiếu thừa thiếu và truy vết các lần bàn giao.
