# Nghiệm thu quyền duyệt và quyết định chuyển các phiếu đang chờ xử lý

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, một hệ thống có thể chọn đúng người duyệt nhưng vẫn không an toàn để đưa vào vận hành nếu làm mất hoặc nhân đôi các phiếu đang chờ. Bài này giúp BA:

- Tổ chức UAT để người nghiệp vụ xác nhận đúng quy tắc và đúng quyền thao tác.
- Đối soát từng phiếu từ hệ thống cũ sang hệ thống mới, không chỉ so số dòng.
- Tách kết luận nghiệm thu chức năng khỏi quyết định chuyển dữ liệu và triển khai.
- Lập biên bản có phạm vi, bằng chứng, người chịu trách nhiệm và điều kiện chạy lại.

UAT là kiểm thử chấp nhận của người dùng nghiệp vụ. BA chuẩn bị tiêu chí, điều phối thực hiện và tổng hợp bằng chứng; người có thẩm quyền nghiệp vụ xác nhận kết quả. Quyết định triển khai cần thêm căn cứ về dữ liệu, vận hành và khả năng quay về nguồn chuẩn.

## 1. Hai câu hỏi phải được trả lời riêng

| Câu hỏi | Đối tượng cần kiểm tra | Bằng chứng tối thiểu |
|---|---|---|
| Quyền duyệt có đúng không? | Quy tắc chọn cấp, quyền thao tác và trường hợp ngoại lệ | Ca UAT có đầu vào, kết quả thực tế, nhật ký xử lý và người xác nhận |
| Có chuyển các phiếu đang chờ được không? | Mã phiếu, số tiền, trạng thái, người xử lý và tính duy nhất | Danh sách nguồn được chốt, kết quả chạy thử, bảng đối soát từng mã và lỗi còn mở |

“UAT đạt” không tự động có nghĩa là “được triển khai”. Nếu chức năng đúng nhưng dữ liệu chuyển sai, có thể ký xác nhận **phạm vi quyền duyệt** và đồng thời **hoãn chuyển dữ liệu**.

Không lấy chữ ký của người kiểm thử thay cho quyết định chấp nhận rủi ro của người chịu trách nhiệm triển khai.

## 2. Đề bài thực hành

### 2.1. Bối cảnh và quy tắc cần nghiệm thu

Đây là tình huống giả lập thuộc dự án phê duyệt mua hàng. Bộ phận mua hàng muốn giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp duyệt trong mẫu nghiệm thu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp duyệt.

Thứ tự xử lý bắt buộc:

1. **Kiểm tra số tiền trước.** Số tiền phải có giá trị, là số nguyên và lớn hơn 0. Nếu không đạt, dừng và yêu cầu sửa số tiền, kể cả khi phiếu đồng thời thiếu chứng từ. Chưa gọi bảng quyết định.
2. **Kiểm tra chứng từ.** Khi số tiền đã hợp lệ, phiếu thiếu chứng từ được trả lại để bổ sung, chưa chuyển cho người duyệt.
3. **Chọn cấp duyệt khi đủ chứng từ.** Dưới 20.000.000 đồng do trưởng bộ phận duyệt. Từ đúng 20.000.000 đồng trở lên do giám đốc duyệt.
4. **Kiểm tra xung đột vai trò trước khi giao quyền thao tác.** Người đề nghị không được tự duyệt. Nếu trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục.

Bảng quyết định chọn cấp dùng chính sách khớp Unique sau khi xác thực số tiền. Kiểm tra người đề nghị có trùng người duyệt không là kiểm soát quyền riêng, không được bỏ qua chỉ vì bảng đã trả về một cấp duyệt.

Các ca cần đưa vào UAT:

| Dữ liệu | Số tiền | Chứng từ | Điểm cần kiểm tra |
|---|---:|---|---|
| P05 | 19.999.999 đồng | Đủ | Ngay dưới ngưỡng |
| P06 | 20.000.000 đồng | Đủ | Đúng ngưỡng |
| P07 | 20.000.001 đồng | Đủ | Ngay trên ngưỡng |
| P09 | 20.000.000 đồng | Thiếu | Ưu tiên bổ sung chứng từ trước chọn cấp |
| P10 | 0 đồng | Đủ | Chặn đầu vào không hợp lệ |
| P11 | 12.000.000 đồng | Đủ | Người đề nghị cũng là trưởng bộ phận |
| P12, lần đầu | 0 đồng | Thiếu | Hai lỗi cùng xuất hiện |
| P12, gửi lại | 20.000.000 đồng | Vẫn thiếu | Chỉ sửa số tiền |
| P12, lần cuối | 20.000.000 đồng | Đã đủ | Đã sửa tiền và bổ sung chứng từ |

P12 là chuỗi gửi lại của cùng một phiếu, không phải ba phiếu độc lập. Các ca biên riêng P09–P12 không được cộng vào mẫu đo thời gian chờ.

Để kiểm tra đủ điều kiện đầu vào, người học bổ sung ba biến thể thử riêng: thiếu số tiền, số tiền không nguyên và số tiền âm. Đây là dữ liệu kiểm thử bổ sung, không phải phiếu vận hành mới và không thuộc mẫu KPI.

### 2.2. Dữ liệu chuyển đổi

Ngày chuyển đổi có 12 phiếu đang chờ trên hệ thống cũ:

- Mã nguồn: C01–C12, mỗi mã xuất hiện đúng một lần.
- Số tiền của Cnn bằng nn triệu đồng. Ví dụ C01 là 1 triệu đồng, C12 là 12 triệu đồng.
- Tất cả đủ chứng từ, đều ở trạng thái chờ trưởng bộ phận duyệt.
- Bản chạy thử ghi nhận 12 dòng ở hệ thống mới, nhưng C07 xuất hiện hai lần và thiếu C09.
- Các ca kiểm thử quyền duyệt đều đạt.

Không có thông tin về một người xử lý cụ thể trong dữ liệu đề bài. Khi lập đối soát, phải yêu cầu bản trích xuất thực tế có người hoặc hàng chờ xử lý theo mô hình phân công đã thống nhất; không tự bịa tên tài khoản.

### 2.3. Nhiệm vụ và sản phẩm bàn giao

Trước khi đọc phần tự đối chiếu, hãy lập:

1. Kế hoạch UAT ngắn: phạm vi, vai trò, tài khoản kiểm thử, phiên bản chính sách và tiêu chí đạt.
2. Bộ ca UAT có ca cho phép, ca từ chối và chuỗi gửi lại P12.
3. Bảng đối soát nguồn–đích, chỉ rõ vì sao 12 dòng chưa đủ chứng minh chuyển đúng.
4. Hai kết luận độc lập: nghiệm thu quyền duyệt và quyết định chuyển các phiếu đang chờ.
5. Danh sách việc sửa, bằng chứng cần bổ sung và điều kiện xin quyết định triển khai lần sau.

Không chỉ ghi “đạt/không đạt”. Với mỗi kết luận, chỉ ra bằng chứng nào cho phép người khác kiểm tra lại.

## 3. Chuẩn bị một phiên UAT có thể kiểm tra lại

### 3.1. Chốt phạm vi và phiên bản

Ghi rõ bản cấu hình hoặc bản phát hành được thử, phiên bản quy tắc, ngày thực hiện, môi trường và tập dữ liệu. Mọi ca trong bài dùng ngưỡng gốc 20 triệu đồng.

Nếu có chính sách mới với ngưỡng 25 triệu áp dụng từ ngày 01/07, phải giữ phiên bản cũ cho phiếu đã nộp trước ngày đó. Không lấy ngày chạy chuyển đổi làm ngày nộp mới rồi áp chính sách mới cho toàn bộ phiếu cũ. Việc có chính sách mới không làm thay đổi kỳ vọng của các ca đang kiểm thử theo phiên bản gốc.

### 3.2. Phân công trách nhiệm

| Vai trò | Trách nhiệm trong phiên nghiệm thu |
|---|---|
| Người đề nghị | Kiểm tra việc gửi, sửa và bổ sung phiếu |
| Bộ phận mua hàng | Xác nhận hàng chờ, xử lý bổ sung và quy trình ủy quyền |
| Trưởng bộ phận | Thực hiện các ca đúng quyền và thử thao tác ngoài quyền |
| Giám đốc | Thực hiện các ca thuộc thẩm quyền và xác nhận cấp duyệt |
| BA | Truy vết yêu cầu, điều phối ca thử, ghi sai lệch và tổng hợp kết quả |
| Nhóm kỹ thuật/chuyển đổi | Cung cấp nhật ký, bản trích xuất, kết quả chạy thử và cách khôi phục |
| Chủ quy trình/người được giao quyết định | Xác nhận phạm vi nghiệp vụ và quyết định triển khai theo phân quyền của dự án |

Một người có thể kiêm nhiệm vai trò trong dự án, nhưng tài khoản và quyền dùng để thử phải thể hiện đúng từng vai trò. Không dùng tài khoản quản trị có quyền vượt kiểm soát để chứng minh người dùng thường đã được phân quyền đúng.

### 3.3. Định nghĩa điều kiện đạt trước khi thử

- Mọi số tiền không hợp lệ bị chặn trước bảng quyết định.
- Phiếu thiếu chứng từ không vào hàng chờ của bất kỳ cấp duyệt nào.
- Phiếu đủ chứng từ được chuyển đúng cấp ở cả dưới, bằng và trên ngưỡng.
- Người không có thẩm quyền không thể tạo quyết định phê duyệt.
- Người đề nghị không tự duyệt; trường hợp trùng vai trò được giữ lại để xử lý ủy quyền.
- Chuỗi bổ sung giữ được cùng mã phiếu và lịch sử, không tạo thêm một yêu cầu chờ song song.
- Bằng chứng cho phép truy vết đầu vào, phiên bản quy tắc, người thao tác và kết quả.

Với phạm vi kiểm soát quyền, một ca lọt tự duyệt hoặc duyệt sai cấp là lỗi chặn nghiệm thu phạm vi đó, không được bù bằng việc các ca khác đạt.

## 4. Thiết kế ca UAT: chứng minh cả quyền được cấp và quyền bị từ chối

### 4.1. Mẫu ghi một ca

Mỗi ca nên có: mã ca, quy tắc/yêu cầu liên quan, tiền điều kiện, tài khoản, dữ liệu, thao tác, kết quả mong đợi, kết quả thực tế, bằng chứng, người thực hiện, người xác nhận và lỗi liên quan.

“Nhìn thấy đúng hàng chờ” chỉ chứng minh một phần. Cần thử thao tác phê duyệt bằng tài khoản đúng quyền và sai quyền. Việc ẩn nút trên màn hình không thay thế kiểm soát quyền tại nơi hệ thống xử lý quyết định.

Nếu kiểm thử việc từ chối ở tầng dịch vụ, nhóm kỹ thuật thực hiện trong môi trường thử đã cho phép và cung cấp nhật ký. Không dùng tài khoản thật hoặc tác động vào phiếu sản xuất chỉ để lấy bằng chứng UAT.

### 4.2. Bộ ca tối thiểu

Bộ ca dưới đây là mẫu triển khai cho bài; khi làm dự án phải liên kết từng ca với quy tắc và kho yêu cầu đã được chốt.

| Mã ca | Tiền điều kiện và thao tác | Kết quả mong đợi | Bằng chứng cần giữ |
|---|---|---|---|
| UAT-01 | Gửi P10 và từng biến thể thiếu, không nguyên, âm | Dừng ở xác thực số tiền; chưa chạy bảng quyết định, chưa tạo quyền duyệt | Thông báo lỗi, trạng thái phiếu, nhật ký xác thực/định tuyến |
| UAT-02 | Gửi P05 đủ chứng từ | Vào hàng chờ trưởng bộ phận; tài khoản hợp lệ không trùng người đề nghị có thể duyệt | Hàng chờ, thông tin vai trò, kết quả thao tác |
| UAT-03 | Gửi P06 đủ chứng từ; trưởng bộ phận thử duyệt rồi giám đốc hợp lệ duyệt | Chuyển giám đốc; thao tác của trưởng bộ phận bị từ chối và không đổi trạng thái; giám đốc có quyền duyệt | Nhật ký từ chối và quyết định hợp lệ, trước–sau trạng thái |
| UAT-04 | Gửi P07 đủ chứng từ | Chuyển giám đốc; trưởng bộ phận không thể duyệt thay | Hàng chờ và bằng chứng kiểm soát quyền |
| UAT-05 | Gửi P09 thiếu chứng từ đúng ngưỡng | Trả bổ sung; chưa chuyển giám đốc hoặc trưởng bộ phận | Lý do trả, hàng chờ, lịch sử phiếu |
| UAT-06 | Gửi P11; người đề nghị thử tự duyệt | Không tự duyệt được; chờ mua hàng xử lý ủy quyền trước khi tiếp tục | Nhật ký từ chối, trạng thái và người/hàng chờ nhận xử lý |
| UAT-07a | Gửi P12 lần đầu | Dừng vì số tiền bằng 0; chưa gọi bảng, chưa chọn cấp | Lỗi xác thực và lịch sử cùng mã P12 |
| UAT-07b | Chỉ sửa tiền P12 thành 20 triệu rồi gửi lại | Trả bổ sung vì chứng từ vẫn thiếu; chưa giao người duyệt | Lịch sử lần gửi lại và lý do trả |
| UAT-07c | Bổ sung đủ chứng từ P12 rồi gửi lần cuối | Chuyển giám đốc theo ngưỡng gốc; không phát sinh bản chờ trùng | Phiên bản chính sách, hàng chờ duy nhất và lịch sử P12 |

Với P11, đừng tự đặt ra người thay thế hoặc cơ chế ủy quyền chưa được phê chuẩn. Kết quả của ca là chặn tự duyệt và chuyển đúng nơi xử lý ngoại lệ. Cách cấp quyền cho người được ủy quyền cần được chủ quy trình xác nhận rồi thử tiếp bằng ca riêng.

### 4.3. Truy vết một yêu cầu quan trọng

Chuỗi truy vết cần giữ đúng:

**BR-03 → REQ-04 → UAT-03**

- **BR-03:** Phiếu đủ chứng từ, số tiền từ 20 triệu đồng do giám đốc duyệt.
- **REQ-04:** Khi nhận phiếu hợp lệ, đủ chứng từ, số tiền đúng 20 triệu đồng, hệ thống đưa vào hàng chờ giám đốc và không cho trưởng bộ phận phê duyệt thay.
- **UAT-03:** Dùng P06 để kiểm tra cả cấp nhận và thao tác bị từ chối.

Kết quả thực tế phải kèm mã phiếu, tài khoản, phiên bản, thời điểm thử và đường dẫn bằng chứng trong nơi lưu được dự án cho phép. Không chỉ gắn một ảnh “thành công” không cho biết ai đã thao tác.

Một phép kiểm tra độ nhạy của bộ ca trong môi trường thử là cố ý bỏ dấu bằng ở điều kiện ngưỡng trên bản sao quy tắc, rồi kiểm tra UAT-03 có phát hiện sai lệch hay không. Khôi phục bản đúng trước khi nghiệm thu chính thức; không sửa chính sách đang vận hành để làm phép thử này.

## 5. Đối soát dữ liệu: đếm dòng là chưa đủ

### 5.1. Chốt đơn vị và khóa đối soát

Đơn vị đối soát ở đây là **một phiếu đang chờ**, có khóa nghiệp vụ là mã phiếu. Trước khi chạy thử, ghi nhận:

- Thời điểm chốt danh sách nguồn và phạm vi trạng thái được chuyển.
- Số lượng, danh sách mã và tổng số tiền của nguồn.
- Quy tắc ánh xạ trạng thái và người/hàng chờ xử lý.
- Phiên bản chính sách gắn với phiếu và cách giữ lịch sử cần thiết.
- Cách nhận biết một lần chạy chuyển đổi để không cộng lẫn bản chạy thử khác.

Chỉ đối chiếu dữ liệu trong cùng phạm vi, cùng thời điểm chốt. Nếu nguồn vẫn nhận thay đổi, phải có danh sách phần phát sinh sau mốc chốt và phương án chuyển bù.

### 5.2. Bốn lớp kiểm tra

| Lớp kiểm tra | Câu hỏi | Điều kiện qua |
|---|---|---|
| Tổng thể | Có đúng số dòng, số mã duy nhất và tổng tiền không? | Các số tổng khớp trên cùng tập phiếu |
| Tập mã | Có mã thiếu, mã thừa hoặc mã lặp không? | Mỗi mã nguồn xuất hiện đúng một lần ở đích, không có mã ngoài phạm vi |
| Theo từng phiếu | Số tiền, trạng thái và người xử lý có được bảo toàn không? | Khớp trực tiếp hoặc khớp theo ánh xạ đã xác nhận |
| Khả năng tiếp tục xử lý | Sau chuyển đổi, phiếu có đến đúng hàng chờ và giữ đúng quyền không? | Người đúng quyền xử lý được; người sai quyền bị chặn; không có hai hệ thống cùng xử lý một phiếu |

Số tổng chỉ là tín hiệu kiểm soát. Ngay cả khi tổng tiền và tổng số dòng bằng nhau, hai sai lệch ngược chiều vẫn có thể triệt tiêu nhau. Đối chiếu từng mã mới phát hiện được trường hợp đó.

Nếu gặp mã đích bị lặp, phải ghi lỗi trước khi nối nguồn–đích để so các trường. Không tùy tiện chọn “dòng đầu tiên” rồi che mất bản lặp.

### 5.3. Mẫu bảng làm việc

| Mã nguồn | Số lần có ở nguồn | Số lần có ở đích | Tiền nguồn | Tiền đích | Trạng thái | Người/hàng chờ | Kết luận/lỗi |
|---|---:|---:|---:|---:|---|---|---|
| … | … | … | … | … | Khớp/lệch/chưa kiểm tra | Khớp/lệch/chưa kiểm tra | … |

“Chưa có bằng chứng” phải được ghi khác với “đã khớp”. Không suy ra người xử lý đã đúng chỉ vì cột số tiền khớp hoặc các ca quyền duyệt đạt.

## 6. Tự đối chiếu: kết quả mong đợi của tình huống

### 6.1. Kết luận về quyền duyệt

Theo đề bài, các ca kiểm thử quyền duyệt đều đạt. Khi hồ sơ ca thử, dữ liệu và bằng chứng đầy đủ, có thể xác nhận phạm vi UAT về quyền duyệt đã đạt trên phiên bản được thử.

Kết luận không được mở rộng thành:

- Toàn bộ chức năng đều đã nghiệm thu.
- Dữ liệu chuyển đổi đã chính xác.
- Toàn bộ lợi ích giảm thời gian chờ đã được chứng minh.
- Được phép triển khai ngay.

Mục tiêu giảm ít nhất 30% thời gian chờ vẫn cần kế hoạch đo và kết quả theo cửa sổ đo riêng. Không lấy việc các nút duyệt hoạt động đúng để thay thế phép đo đó.

### 6.2. Kết quả đối soát lần chạy thử

Tổng tiền nguồn:

```text
(1 + 2 + … + 12) triệu đồng
= 12 × 13 / 2 triệu đồng
= 78 triệu đồng
```

Bản đích thay mất C09 bằng thêm một C07:

```text
Tổng tiền đích = 78 - 9 + 7 = 76 triệu đồng
Chênh lệch đích - nguồn = -2 triệu đồng
```

| Chỉ tiêu | Nguồn | Đích chạy thử | Đánh giá |
|---|---:|---:|---|
| Số dòng | 12 | 12 | Bằng nhau nhưng không đủ để kết luận |
| Số mã phiếu duy nhất | 12 | 11 | Không đạt |
| Tổng số tiền | 78 triệu đồng | 76 triệu đồng | Không đạt |
| C07 | 1 lần, 7 triệu đồng | 2 lần, mỗi lần 7 triệu đồng | Lặp mã, nguy cơ xử lý hai lần |
| C09 | 1 lần, 9 triệu đồng | Không có | Thiếu phiếu, nguy cơ bỏ sót xử lý |

Không có mã thừa ngoài C01–C12 được nêu trong đề; lỗi là lặp C07 và thiếu C09. Các trường trạng thái và người xử lý còn phải đối chiếu bằng dữ liệu chi tiết, không được đánh dấu đạt theo suy đoán.

Kết luận đúng là: **hoãn chuyển dữ liệu và chưa cho phép triển khai có sử dụng tập dữ liệu này**. Sửa lỗi C07/C09, chạy lại và đối chiếu đủ 12 mã duy nhất, số tiền, trạng thái, người xử lý trước khi xin quyết định triển khai.

Không chấp nhận sai lệch bằng cách sửa báo cáo tổng thành 78 triệu mà không khôi phục đúng từng phiếu.

## 7. Lập biên bản và đưa ra quyết định có căn cứ

### 7.1. Mẫu biên bản ngắn

```text
PHẠM VI UAT
- Quy trình/phiên bản/chính sách:
- Tập ca và tập dữ liệu:
- Người thực hiện và người xác nhận:
- Kết quả thực tế, liên kết bằng chứng, lỗi còn mở:
- Kết luận chỉ cho phạm vi đã thử:

PHẠM VI CHUYỂN ĐỔI
- Mốc chốt nguồn, lần chạy thử:
- Nguồn: 12 phiếu, 12 mã duy nhất, 78 triệu đồng.
- Đích: 12 dòng, 11 mã duy nhất, 76 triệu đồng.
- Sai lệch: C07 lặp, C09 thiếu.
- Trạng thái/người xử lý: ghi kết quả đối chiếu hoặc phần chưa đủ bằng chứng.
- Kết luận: chưa đạt điều kiện chuyển dữ liệu.

QUYẾT ĐỊNH VÀ VIỆC TIẾP THEO
- Nghiệm thu quyền duyệt: ghi nhận đạt nếu hồ sơ bằng chứng đầy đủ.
- Chuyển dữ liệu/triển khai: hoãn.
- Việc sửa, người phụ trách, hạn xử lý và bằng chứng chạy lại:
- Người có thẩm quyền ra quyết định và thời điểm xác nhận:
```

Biên bản phải phân biệt **sự kiện quan sát được**, **rủi ro suy ra** và **quyết định**. Ví dụ: C07 xuất hiện hai lần là sự kiện; có thể bị duyệt hai lần là rủi ro; hoãn chuyển dữ liệu là quyết định.

### 7.2. Điều kiện xem xét triển khai lại

| Điều kiện | Bằng chứng cần nộp |
|---|---|
| Đã xử lý nguyên nhân lặp C07 và thiếu C09 | Mô tả nguyên nhân, thay đổi sửa lỗi và kết quả chạy lại |
| Tập phiếu bảo toàn | Đủ C01–C12, mỗi mã đúng một lần, không thiếu/thừa/lặp |
| Các thuộc tính cần xử lý tiếp đã đúng | Tổng 78 triệu và bảng khớp từng phiếu về tiền, trạng thái, người/hàng chờ xử lý |
| Quyền duyệt vẫn đúng trên bản sẽ triển khai | Kết quả thử lại các ca bị ảnh hưởng, nhất là ngưỡng và tự duyệt |
| Không có xử lý song song gây xung đột | Kế hoạch khóa chuyển giao quyền xử lý và xác định nguồn chuẩn |
| Có thể xử lý khi không kịp hoặc phải dừng | Phương án duy trì nguồn cũ, nhật ký phát sinh và cách chuyển bù |
| Có người chịu trách nhiệm chấp thuận | Quyết định triển khai gắn với bộ bằng chứng đã rà soát |

Sửa dữ liệu trên môi trường thử không đủ nếu nguyên nhân ở quy trình chuyển vẫn còn. Chạy lại cũng phải kiểm tra không tạo thêm bản lặp từ lần chạy trước. Các bước sửa hoặc nạp lại cần do nhóm được phân quyền thực hiện, có nhật ký; không xóa ngẫu nhiên một dòng C07 mà chưa xác định dòng nào là bản đúng.

## 8. Nếu hết thời hạn chuyển đổi mà chưa đạt

Duy trì hệ thống cũ làm nguồn chuẩn, thông báo quyết định nội bộ theo quy trình dự án và ghi lại mọi phát sinh cần chuyển bù. Không để người dùng tự chọn xử lý trên một trong hai hệ thống.

Kế hoạch dự phòng cần chỉ rõ:

1. Ai có quyền quyết định dừng chuyển đổi.
2. Các bản dữ liệu thử ở hệ thống mới được cô lập thế nào để không bị xử lý như phiếu thật.
3. Các phê duyệt, sửa đổi hoặc phiếu mới phát sinh ở nguồn sau mốc chốt được ghi nhận ra sao.
4. Khi chuyển lại, cách đối chiếu phần phát sinh và tránh chuyển trùng.
5. Mốc kiểm tra lại và người quyết định mở xử lý ở hệ thống mới.

Quay về nguồn cũ không có nghĩa bỏ qua mọi thay đổi đã phát sinh ở đích. Nếu đã có xử lý thật ở đích, phải đối soát các quyết định đó trước khi cho xử lý tiếp ở nguồn, tránh một phiếu có hai kết quả khác nhau. Trong tình huống đề bài mới là chạy thử; không giả định đã phát sinh phê duyệt thật ở đích.

## 9. Những lỗi BA cần tránh

| Lỗi thường gặp | Cách sửa |
|---|---|
| “12 dòng bằng 12 dòng nên chuyển đủ” | So mã duy nhất, tập mã và từng thuộc tính |
| Chỉ thử tài khoản được phép duyệt | Bổ sung ca người sai quyền bị từ chối và trạng thái không đổi |
| Phiếu 0 đồng, thiếu chứng từ bị trả bổ sung | Chặn số tiền trước; chưa gọi bảng quyết định |
| Phiếu thiếu chứng từ đúng 20 triệu bị chuyển giám đốc | Trả bổ sung trước khi chọn cấp |
| P11 được duyệt vì người đề nghị là trưởng bộ phận | Chặn tự duyệt, chuyển mua hàng xử lý ủy quyền |
| Ký “nghiệm thu toàn bộ” khi mới có bằng chứng quyền duyệt | Thu hẹp phạm vi chữ ký về đúng nội dung đã chứng minh |
| Đổi chính sách khi chuyển dữ liệu làm phiếu cũ đổi cấp | Giữ phiên bản theo thời điểm nộp, không dùng ngày chuyển làm ngày nộp |
| Đánh dấu trường chưa kiểm tra là “đạt” | Ghi rõ thiếu bằng chứng và người cần bổ sung |

## 10. Tự đánh giá

Chấm mỗi tiêu chí: 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng, 2 điểm nếu kiểm tra lại được.

1. **Phạm vi và trách nhiệm:** Phân biệt người kiểm thử, người xác nhận nghiệp vụ và người quyết định triển khai.
2. **Quy tắc và ca biên:** Đúng thứ tự kiểm tra tiền → chứng từ → cấp duyệt; có chặn sai quyền và tự duyệt, giữ lịch sử P12.
3. **Truy vết và đối soát:** Có BR-03 → REQ-04 → UAT-03; phát hiện C07/C09 và chứng minh 11 mã duy nhất, 76 triệu so với 78 triệu.
4. **Quyết định và rủi ro:** Tách UAT khỏi chuyển đổi, chỉ ra việc phải sửa, điều kiện chạy lại và nguồn chuẩn khi hoãn.

Với mỗi tiêu chí chưa đạt tối đa, ghi một điểm cần sửa và bằng chứng sẽ bổ sung. Nếu bài làm cho phép duyệt sai thẩm quyền hoặc tự duyệt, phải sửa quy tắc và chạy lại đúng ca đã lọt lỗi, dù tổng điểm các mục khác cao.

**Điểm nhớ:** Nghiệm thu quyền duyệt chứng minh ai được làm gì; đối soát chuyển đổi chứng minh đúng phiếu còn được xử lý tiếp. Chỉ ra quyết định triển khai khi cả hai đều có căn cứ trong phạm vi đã chốt.

