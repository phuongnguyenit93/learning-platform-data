# Phân biệt trạng thái xử lý hồ sơ với trạng thái bảo hiểm

> Một hồ sơ đã xử lý xong không chứng minh rằng bảo hiểm đã bắt đầu, cũng như một hồ sơ đang chờ bổ sung không tự làm mất phạm vi bảo vệ đã có. Mỗi kết luận phải nói rõ đang mô tả yêu cầu nào, hợp đồng hoặc quyền lợi nào, tại thời điểm nào và dựa trên bằng chứng gì.

## Mục tiêu học tập

- Phân loại được trạng thái của hồ sơ, quyết định, việc thực hiện, bảo hiểm và thanh toán mà không dùng một nhãn thay cho tất cả.
- Phân biệt bên mua bảo hiểm, người được bảo hiểm và người thụ hưởng khi xác định đối tượng chịu tác động và người được nhận thông tin.
- Đọc được các mốc tiếp nhận, quyết định, ghi nhận và hiệu lực để trả lời đúng câu hỏi hiện tại hoặc tại ngày xảy ra sự kiện.
- Đặc tả điều kiện chuyển trạng thái theo loại yêu cầu, bằng chứng, thẩm quyền và phạm vi quyền lợi.
- Xử lý hồ sơ bổ sung, yêu cầu trùng, phản hồi muộn và nhiều hồ sơ cùng sử dụng hạn mức mà không thay sai trạng thái bảo hiểm.
- Thiết kế cách hiển thị và bàn giao giải thích được khác biệt giữa hoàn tất công việc và phát sinh hiệu lực.
- Viết tiêu chí nghiệm thu cho các tổ hợp trạng thái dễ gây hiểu nhầm, kể cả khi cập nhật đồng thời hoặc mất phản hồi.

## 1. Phạm vi: trạng thái là câu trả lời cho một câu hỏi cụ thể

Trong nghiệp vụ bảo hiểm, từ “hồ sơ” có thể chỉ bộ yêu cầu tham gia, bộ đề nghị thay đổi, bộ yêu cầu khôi phục hoặc bộ yêu cầu giải quyết quyền lợi. Những bộ này có thể cùng liên quan đến một hợp đồng nhưng không phải cùng một quá trình. “Hoàn tất” của yêu cầu đổi địa chỉ không có nghĩa như “hoàn tất” của yêu cầu hủy hoặc “hoàn tất” của yêu cầu bồi thường.

Bài học tập trung vào cách phân tích ý nghĩa nghiệp vụ của trạng thái. Đây không phải danh mục trạng thái chuẩn bắt buộc cho mọi doanh nghiệp, không thay người có thẩm quyền quyết định phạm vi bảo hiểm, và không cung cấp chỉ định y khoa. Tên sản phẩm, khách hàng, mã hồ sơ, mốc thời gian, số tiền và quy tắc trong các ví dụ đều là **giả lập để học**.

### 1.1 Ba câu hỏi không thể gộp

1. **Công việc đang ở đâu?** Ví dụ: yêu cầu tăng quyền lợi đang đợi khách hàng xác nhận.
2. **Quan hệ bảo hiểm có hiệu lực thế nào?** Ví dụ: quyền lợi hiện hữu vẫn áp dụng theo phiên bản đã có; phần tăng chưa có hiệu lực.
3. **Một sự kiện cụ thể được xử lý ra sao?** Ví dụ: sự kiện xảy ra trước ngày tăng phải xét theo phiên bản cũ, sau đó mới xét điều kiện và số tiền.

Một nhãn “đang xử lý” chỉ trả lời được câu thứ nhất nếu đã biết đó là hồ sơ gì. Nó không đủ để trả lời hai câu còn lại.

### 1.2 Điểm tựa pháp lý và giới hạn sử dụng nguồn

Điều 17 của Luật Kinh doanh bảo hiểm trong Văn bản hợp nhất 31/VBHN-VPQH liệt kê nội dung hợp đồng, bao gồm các bên, đối tượng, phạm vi, thời hạn và thời điểm hiệu lực. Điều 18 quy định về hình thức, bằng chứng giao kết. Vì vậy, khi đặc tả hệ thống, không lấy nhãn công việc nội bộ thay cho căn cứ của hợp đồng. Đây là cách vận dụng trong phân tích, không phải một bảng mã trạng thái do luật ban hành. [Nguồn chính thức, Điều 17–18](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

AIA công bố riêng các bước lập yêu cầu, thẩm định, phát hành và các hoạt động dịch vụ; phần thẩm định có nhánh cần thêm thông tin. Nguồn này minh họa việc một hành trình có nhiều bước, **không** quy định rằng thứ tự các đề mục trên trang là công thức xác định thời điểm hiệu lực cho mọi sản phẩm. [Quy trình trực tuyến AIA, mục 2–6](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html).

Toàn bộ mô hình dữ liệu, bảng quyết định và phép tính dưới đây là đề xuất thiết kế cho tình huống giả lập. Khi áp dụng thực tế phải đối chiếu đúng hợp đồng, điều khoản, quy trình và thẩm quyền đang áp dụng.

## 2. Tách các lớp trạng thái trước khi vẽ luồng

### 2.1 Từ điển các lớp

| Lớp đang mô tả | Câu hỏi nó trả lời | Ví dụ nhãn có thể dùng | Không được tự suy ra |
|---|---|---|---|
| Hồ sơ yêu cầu | Bộ yêu cầu đang được ai xử lý, thiếu gì? | Nháp, đã nhận, chờ bổ sung, đang đánh giá, đã đóng | Bảo hiểm bắt đầu hoặc chấm dứt |
| Quyết định nghiệp vụ | Người có quyền đã quyết định điều gì, cho phạm vi nào? | Chấp thuận, có điều kiện, tạm hoãn, từ chối | Kết quả đã được thực hiện thành công |
| Thực hiện quyết định | Hành động được duyệt đã được ghi ở hệ thống nguồn chưa? | Chờ thực hiện, đang đối soát, đã ghi nhận, lỗi | Ngày hiệu lực bằng ngày chạy tác vụ |
| Quan hệ hợp đồng | Hợp đồng tồn tại, có hiệu lực trong khoảng nào? | Chưa đến hiệu lực, đang hiệu lực, đã chấm dứt | Mọi quyền lợi của mọi người đều được chi trả |
| Quyền lợi/phần tham gia | Người hoặc đối tượng nào có phạm vi nào tại thời điểm hỏi? | Có hiệu lực, chưa bắt đầu, kết thúc, cần xác minh | Toàn hợp đồng cùng trạng thái |
| Yêu cầu giải quyết quyền lợi | Hồ sơ sự kiện đã đủ căn cứ và được quyết định thế nào? | Chờ chứng từ, đang thẩm định, đã quyết định | Đã thanh toán hoặc hợp đồng mất hiệu lực |
| Tiền và hạn mức | Khoản nào đã giữ, đã trả, đã hoàn, còn khả dụng? | Chờ phân bổ, giữ chỗ, đã thanh toán, đã giải phóng | Có thể trả lại lần nữa khi nhận thêm hồ sơ |
| Chứng từ và giao nhận | Tài liệu nào đã tạo, gửi và được nhận? | Đã tạo, chờ giao, đã xác minh giao nhận | Ngày giao là ngày bắt đầu bảo hiểm |

Các tên nhãn trong bảng chỉ minh họa. Dự án có thể dùng mã khác nhưng phải giữ được các câu hỏi riêng biệt. Không nhất thiết tạo tám cột trên mọi màn hình; cần giữ đủ ngữ nghĩa trong mô hình nghiệp vụ và các đầu ra cần sử dụng.

### 2.2 “Đã đóng” đặc biệt dễ gây sai

Một hồ sơ có thể đóng vì:

- Đã thực hiện đúng quyết định và bàn giao đủ kết quả.
- Khách hàng rút yêu cầu trước khi tạo nghĩa vụ mới, theo căn cứ đã xác minh.
- Yêu cầu là bản gửi trùng, được liên kết vào hồ sơ gốc.
- Việc xử lý chuyển sang hồ sơ khác và đã xác định trách nhiệm tiếp tục.
- Hồ sơ không được chấp thuận, đã hoàn tất bước thông báo tương ứng.

Năm lý do này không có cùng ảnh hưởng. Đóng bản gửi trùng của yêu cầu đổi địa chỉ không hủy hợp đồng. Đóng hồ sơ bồi thường do đang thiếu chứng từ không tự thay đổi thời hạn bảo hiểm. Đóng tác vụ hủy sau khi xác nhận kết quả có thể đi kèm một mốc chấm dứt đã được phê duyệt, nhưng phải đọc mốc và căn cứ đó, không suy từ từ “đóng”.

### 2.3 Đổi tên nhưng không đổi nghĩa chưa đủ

Thay `COMPLETED` bằng `DONE` không sửa được lỗi nếu hai hệ thống vẫn hiểu khác nhau. Một đặc tả trạng thái cần có:

- Đối tượng được gắn trạng thái.
- Điều kiện vào và điều kiện ra.
- Bằng chứng bắt buộc.
- Người hoặc cơ chế có thẩm quyền xác nhận.
- Kết quả nghiệp vụ được phép công bố.
- Những điều **không** được kết luận từ trạng thái đó.

## 3. Đúng chủ thể và đúng phạm vi trước khi đọc trạng thái

### 3.1 Không có một “trạng thái khách hàng” thay cho mọi quan hệ

| Chủ thể hoặc đối tượng | Cần xác định | Ví dụ sai cần tránh |
|---|---|---|
| Bên mua bảo hiểm | Ai giao kết, đề nghị thay đổi và có quyền xác nhận theo trường hợp? | Người nộp tiền hộ được quyền hủy |
| Người được bảo hiểm | Ai là người có sự kiện hoặc phần tham gia được xem xét? | Bên mua đang có hiệu lực nên mọi người thân đều có bảo hiểm |
| Người thụ hưởng | Chỉ định liên quan quyền lợi nào, ở phiên bản nào? | Được chỉ định nhận quyền lợi tử vong nên tự được nhận mọi khoản hoàn phí |
| Tài sản/địa điểm | Đối tượng cụ thể và giai đoạn được đưa vào bảo hiểm | Một kho được thêm vào thì mọi kho đều bắt đầu cùng ngày |
| Hợp đồng | Phạm vi và thời hạn chung, các phiên bản liên quan | Một hồ sơ đổi thông tin đóng là hợp đồng kết thúc |
| Quyền lợi/phần tham gia | Người, quyền lợi, thời hạn riêng và các ràng buộc | Quyền lợi bổ sung đã kết thúc kéo theo mọi quyền lợi còn lại |

Quyền xem thông tin cũng không đi theo trạng thái công việc. Một người nộp bổ sung giấy tờ có thể được xem yêu cầu cần đáp ứng nhưng không mặc nhiên được xem toàn bộ tài liệu sức khỏe hoặc quyết định của người khác.

### 3.2 Một hợp đồng có nhiều câu trả lời đúng cùng lúc

Ví dụ độc lập: hợp đồng nhóm `GP-A` của doanh nghiệp B có thời hạn từ 01/01 đến hết 31/12. Danh sách được duyệt xác định:

- Nhân viên P tham gia từ 01/01.
- Người phụ thuộc Q tham gia từ 01/03.
- Quyền lợi R của P kết thúc từ 01/06, quyền lợi S của P vẫn còn.

Ngày 15/02, câu “GP-A đang hiệu lực” có thể đúng nhưng không đủ để nói Q đã tham gia. Ngày 15/06, hồ sơ thay đổi R có thể đã hoàn tất và R đã kết thúc, trong khi S vẫn còn. Hệ thống cần trả lời ở đúng cấp đã hỏi, không nâng kết luận từ một dòng danh sách lên toàn bộ nhóm.

## 4. Thời gian xử lý khác thời gian có hiệu lực

### 4.1 Các mốc tối thiểu cần phân biệt

| Mốc | Ý nghĩa trong phân tích | Ví dụ sử dụng |
|---|---|---|
| Ngày khách hàng thao tác | Khi khách hàng bấm hoặc gửi tại thiết bị của họ | Điều tra việc gửi chậm, không tự coi là giờ tiếp nhận hợp lệ |
| Thời điểm tiếp nhận | Khi kênh được công nhận ghi nhận yêu cầu | Theo dõi tiến độ theo quy tắc kênh |
| Thời điểm đủ dữ liệu | Khi bộ dữ liệu đạt điều kiện để đánh giá | Tách chờ khách hàng khỏi xử lý nội bộ |
| Thời điểm quyết định | Khi người có quyền chấp thuận hoặc từ chối | Kiểm tra phiên bản căn cứ và thẩm quyền |
| Thời điểm thực hiện | Khi kết quả được ghi thành công ở hệ thống nguồn | Đối soát không dựa vào nút bấm đã gửi |
| Thời điểm hiệu lực | Khi nội dung được áp dụng theo căn cứ có thẩm quyền | Chọn phạm vi tại ngày xảy ra sự kiện |
| Thời điểm hệ thống biết | Khi thông tin trở nên sẵn có cho hệ thống đang trả lời | Giải thích báo cáo cũ chưa có quyết định ghi nhận muộn |
| Thời điểm xảy ra sự kiện | Mốc sự kiện được xác định theo quyền lợi và bằng chứng | Không thay bằng ngày nộp hồ sơ yêu cầu |

Không phải mọi mốc đều có ngay khi tiếp nhận. Khi thiếu mốc hiệu lực có căn cứ, lưu “chưa xác định/đang xác minh” cùng người phụ trách, không lấy một ngày thuận tiện để lấp chỗ trống.

### 4.2 Hai chiều thời gian cho việc truy nguyên

Có hai câu hỏi khác nhau:

- Với thông tin hiện đã xác minh, phạm vi nào áp dụng tại thời điểm T?
- Tại ngày báo cáo B trước đây, hệ thống khi ấy đã biết những gì về T?

Ví dụ: ngày 10/04 nhận được quyết định có thẩm quyền xác nhận một thay đổi áp dụng từ 01/04. Báo cáo lập ngày 05/04 có thể chưa chứa quyết định này. Không ghi đè lịch sử để tạo cảm giác hệ thống đã biết từ 01/04; cũng không tự khẳng định mọi quyết định nhận ngày 10/04 đều được phép áp dụng từ 01/04. Trước tiên phải xác minh căn cứ và tác động, sau đó lưu cả thời điểm áp dụng và thời điểm ghi nhận.

Đây là nhu cầu truy nguyên nghiệp vụ, không bắt buộc một kiến trúc cơ sở dữ liệu cụ thể.

### 4.3 Quy ước biên phải viết rõ

Nếu thiết kế dùng khoảng `[bắt đầu, kết thúc)`, mốc bắt đầu được tính vào khoảng và mốc kết thúc không được tính. Một quyền lợi bắt đầu lúc 00:00 ngày 01/04 sẽ không áp dụng cho sự kiện lúc 23:59 ngày 31/03 trong quy ước giả lập đó.

Nhưng không tự đổi “hết ngày 31/03” thành 00:00 ngày 31/03. Cần chuẩn hóa đúng ý nghĩa nguồn, múi giờ, độ chính xác thời gian và quy tắc áp dụng. Khi hồ sơ chỉ có ngày còn ranh giới đòi giờ, đầu ra phải nêu dữ kiện cần làm rõ; không làm tròn theo hướng thuận lợi cho một kết luận đã chọn.

## 5. Ma trận kết hợp: cho phép trạng thái khác nhau mà không coi là lỗi

| Hồ sơ đang xử lý | Căn cứ bảo hiểm đã xác định | Kết luận hợp lệ | Kết luận không hợp lệ |
|---|---|---|---|
| Yêu cầu tham gia đã đóng ngày 28/12 | Bắt đầu bảo hiểm 01/01, chưa có bảo vệ khác trước đó | Công việc xong, bảo hiểm chưa bắt đầu tại 29/12 | Đã hoàn tất nên được bảo vệ từ 28/12 |
| Đổi địa chỉ chờ bổ sung | Hợp đồng hiện hữu còn hiệu lực, không có quyết định khác | Chờ xác minh địa chỉ mới; giữ căn cứ hiện hữu | Thiếu giấy tờ nên ngừng bảo hiểm |
| Tăng quyền lợi đã chấp thuận, chờ thực hiện | Phần tăng chưa có mốc áp dụng được xác nhận | Giữ riêng quyết định và phần bảo vệ hiện có | Quyết định đã duyệt nên mọi sự kiện dùng mức mới |
| Yêu cầu hủy đã nhận | Chưa có kết luận hiệu lực hủy được xác minh | Đang xử lý yêu cầu; chưa tự kết luận đã kết thúc | Ngày nhận yêu cầu luôn là ngày chấm dứt |
| Hủy đã được thực hiện | Mốc chấm dứt xác định trong tương lai | Công việc xong, hiện vẫn thuộc khoảng bảo hiểm cũ | Đã đóng tác vụ nên chấm dứt ngay |
| Hồ sơ quyền lợi chờ bổ sung | Sự kiện nằm trong khoảng bảo hiểm đã xác định | Tiếp tục thẩm định điều kiện và tài liệu | Chờ bổ sung đồng nghĩa không có bảo hiểm |
| Hợp đồng hiện đã kết thúc | Sự kiện cũ thuộc thời kỳ trước kết thúc | Tra cứu lịch sử để đánh giá sự kiện | Hiện hết hiệu lực nên từ chối mọi hồ sơ cũ |
| Khôi phục đã nộp và đóng khoản tiền yêu cầu | Chưa có kết quả có thẩm quyền về việc khôi phục | Theo dõi yêu cầu và tiền riêng | Nhận tiền tự động lấp mọi khoảng gián đoạn |

AIA mô tả yêu cầu khôi phục là đầu vào còn phải được thẩm định và thông báo. Dùng ví dụ này để phân biệt **đã nộp yêu cầu** với **kết quả khôi phục**, không lấy thời hạn hay điều kiện trên FAQ làm quy tắc chung cho sản phẩm khác. [FAQ AIA, phần điều chỉnh thông tin hợp đồng](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/cau-hoi-thuong-gap.html).

Các hàng của ma trận không phải quyết định cho một hợp đồng thực tế. Nếu căn cứ pháp lý cho việc hủy, chấm dứt hoặc khôi phục còn tranh chấp, phải đưa vào luồng xác minh đúng thẩm quyền, không để nhãn nội bộ tự giải quyết tranh chấp đó.

## 6. Chuyển trạng thái bằng sự kiện và bằng chứng, không bằng mong muốn

### 6.1 Mỗi chuyển trạng thái phải có một hợp đồng nghiệp vụ

Với mỗi loại yêu cầu, BA cần chốt được:

1. Sự kiện nào đề nghị chuyển trạng thái?
2. Ai được phép tạo sự kiện hoặc kết luận?
3. Đối tượng và phiên bản nào bị tác động?
4. Điều kiện nào phải đúng tại lúc thực hiện?
5. Bằng chứng nào xác nhận đã thực hiện thành công?
6. Ảnh hưởng đến thời gian bảo hiểm là gì, nếu có?
7. Nếu không có ảnh hưởng, có cần ghi rõ “không thay đổi bảo hiểm” không?
8. Nếu chưa rõ kết quả, ai chịu trách nhiệm đối soát?

Ví dụ: sự kiện “đã nhận tài liệu bổ sung” chỉ chuyển mục tài liệu sang “đã nhận”. Muốn chuyển sang “đạt yêu cầu” phải có kiểm tra của tác nhân phù hợp. Muốn thay đổi phạm vi bảo hiểm lại cần căn cứ khác theo loại yêu cầu. Không dùng một thông báo upload thành công để thực hiện cả ba bước.

### 6.2 Một bảng chuyển trạng thái mẫu cho yêu cầu thay đổi

| Trạng thái hiện tại | Sự kiện và điều kiện | Trạng thái tiếp theo của yêu cầu | Tác động bảo hiểm được phép |
|---|---|---|---|
| Đã nhận | Xác định thiếu mục bắt buộc, yêu cầu bổ sung đúng người | Chờ bổ sung | Không tự đổi thời gian bảo hiểm |
| Chờ bổ sung | Nhận một phần tài liệu, còn mục chưa đạt | Vẫn chờ bổ sung | Không tự chấp thuận phần thay đổi |
| Chờ bổ sung | Đủ dữ liệu đã kiểm tra đúng phiên bản | Sẵn sàng đánh giá | Chưa có kết luận nhận thay đổi |
| Đang đánh giá | Quyết định được duyệt trong phạm vi quyền | Đã có quyết định | Lưu nội dung và mốc đề xuất/đã chốt đúng loại quyết định |
| Đã có quyết định | Đủ điều kiện thực hiện theo bộ căn cứ hiện hành | Chờ/đang thực hiện | Chưa công bố kết quả ghi thành công |
| Đang thực hiện | Hệ thống nguồn xác nhận đúng yêu cầu, phiên bản, phạm vi | Đã thực hiện | Cập nhật lịch sử hiệu lực đúng kết quả được xác nhận |
| Đang thực hiện | Hết thời gian chờ phản hồi, chưa rõ đã ghi hay chưa | Chờ đối soát kết quả | Không tự tạo lần thực hiện mới hoặc đảo bảo hiểm |
| Đã thực hiện | Bằng chứng lưu đủ, nhiệm vụ tiếp theo có người nhận | Đã đóng với lý do hoàn tất | Giữ kết quả và khoảng hiệu lực, không lấy ngày đóng thay ngày áp dụng |

Bảng này mô tả quy trình giả lập. Một sản phẩm có thể có thứ tự hoặc điều kiện khác. Đặc biệt, có những hệ quả pháp lý không chờ nhân viên đóng tác vụ mới phát sinh; hệ thống phải thể hiện căn cứ được xác minh thay vì trì hoãn quyền của khách hàng chỉ vì hàng đợi nội bộ.

## 7. Luồng phân tích và trả lời trạng thái

```mermaid
flowchart TD
    A["Nhận câu hỏi hoặc sự kiện"] --> B["Xác định loại yêu cầu và chủ thể"]
    B --> C["Chốt hợp đồng quyền lợi và thời điểm cần hỏi"]
    C --> D["Đọc tiến độ hồ sơ từ nguồn phụ trách"]
    D --> E["Đọc căn cứ và lịch sử hiệu lực riêng"]
    E --> F{"Đủ bằng chứng và đúng phiên bản?"}
    F -- "Không" --> G["Giữ kết luận chưa xác minh và giao người xử lý"]
    F -- "Có" --> H["Xác định phạm vi tại thời điểm hỏi"]
    H --> I{"Có sự kiện quyền lợi cần xét?"}
    I -- "Không" --> J["Trả lời riêng tiến độ và bảo hiểm"]
    I -- "Có" --> K["Xét điều kiện sự kiện và sổ hạn mức"]
    K --> L["Trả kết quả có căn cứ và phần còn chờ"]
    J --> M["Lưu dấu vết nguồn và bàn giao"]
    L --> M
    G --> M
```

Sơ đồ có ba cổng quan trọng:

- **Đúng câu hỏi:** tra hiện tại không giống tra ngày sự kiện; yêu cầu “hồ sơ tới đâu” không mặc nhiên là yêu cầu quyết định quyền lợi.
- **Đủ căn cứ:** không có dữ liệu không đồng nghĩa với không có bảo hiểm. Có thể cần đối soát hệ thống nguồn, đọc lại bằng chứng hoặc chuyển chuyên viên.
- **Đúng tầng kết luận:** ngay khi biết quyền lợi có hiệu lực tại ngày sự kiện, vẫn chưa được gọi đó là quyết định chi trả cuối cùng.

## 8. Dữ liệu tối thiểu để không phải đoán từ nhãn

### 8.1 Bản ghi yêu cầu

| Nhóm dữ liệu | Nội dung cần lưu hoặc liên kết | Vì sao cần |
|---|---|---|
| Định danh | Mã yêu cầu, loại yêu cầu, ý định nghiệp vụ, hồ sơ gốc | Phân biệt thay đổi mới với thử gửi lại |
| Liên kết | Hợp đồng, người/phần tham gia, quyền lợi, đối tượng | Không lan tác động sang người hoặc quyền lợi khác |
| Tiến độ | Trạng thái, lý do, người giữ việc, việc tiếp theo | Biết đang chờ ai, không chỉ hiện chữ “pending” |
| Bộ căn cứ | Phiên bản tờ khai, tài liệu, quyết định và quy tắc áp dụng | Phát hiện kết luận cũ trên dữ liệu đã đổi |
| Kết quả | Phạm vi được duyệt, điều kiện, mốc áp dụng đã xác minh | Không dùng nội dung đề nghị thay cho nội dung được duyệt |
| Thực hiện | Mã lệnh, kết quả nguồn, bằng chứng đối soát | Phân biệt gửi thành công và ghi thành công |
| Đóng hồ sơ | Lý do đóng và hồ sơ/người tiếp nhận phần còn lại | Không làm biến mất trách nhiệm khi chuyển việc |

### 8.2 Lịch sử bảo hiểm

Một dòng lịch sử phải cho biết ít nhất:

- Hợp đồng và phần tham gia/quyền lợi bị tác động.
- Phiên bản nội dung, sản phẩm và điều khoản liên quan.
- Khoảng hiệu lực được chuẩn hóa và căn cứ của khoảng đó.
- Quyết định hoặc bằng chứng giao kết/thay đổi liên quan.
- Thời điểm ghi nhận và nguồn xác nhận.
- Bản trước, bản thay thế hoặc bản đính chính nếu có.
- Người duyệt, phạm vi quyền và điểm cần xác minh còn mở.

Một trường `active=true` không thể tự trả lời quyền lợi của ba tháng trước. Nếu cần tóm tắt hiện tại, tóm tắt phải dẫn về lịch sử, có thời điểm cập nhật và nêu phần quyền lợi được bao phủ.

### 8.3 Kết quả tra cứu không chỉ là “có/không”

Ví dụ định dạng đầu ra nghiệp vụ, không phải giao thức kỹ thuật bắt buộc:

| Thành phần | Giá trị minh họa |
|---|---|
| Câu hỏi | Quyền lợi R của Minh tại 20/03/2027 10:00 |
| Tiến độ hồ sơ liên quan | CLM-1201A đang chờ kiểm tra chứng từ bổ sung |
| Phiên bản dùng cho sự kiện | POL-1201/v1, khoảng hiệu lực bao gồm thời điểm hỏi |
| Kết luận về thời gian | Nằm trong thời kỳ bảo hiểm R theo căn cứ hiện có |
| Kết luận chưa được phép | Chưa xác nhận đủ điều kiện thanh toán cuối cùng |
| Phần cần làm tiếp | Kiểm tra chứng từ, phạm vi, khấu trừ và số dư hạn mức |
| Nguồn/độ mới | HISTORY-1201/r6, tài liệu hợp đồng và sổ liên quan |

Nên phân biệt “không thuộc khoảng hiệu lực”, “chưa đủ căn cứ để xác định” và “không đủ điều kiện chi trả vì lý do khác”. Ba kết luận cần cách giải thích và bước xử lý khác nhau.

## 9. Ví dụ hoàn chỉnh: hồ sơ kết thúc, bảo hiểm còn chờ và sự kiện thuộc quá khứ

### 9.1 Bộ quy tắc giả lập của ca POL-1201

Tất cả dữ kiện dưới đây thuộc cùng một ca học tập, đơn vị tiền là **triệu đồng**. Ngày/giờ dùng UTC+07:00; khoảng hiệu lực dùng quy ước bao gồm đầu, không bao gồm cuối.

- **Linh** là bên mua bảo hiểm; **Minh** là người được bảo hiểm.
- **Mai** là người thụ hưởng được chỉ định cho quyền lợi tử vong D. Trong ca này, quyền nhận khoản hoàn trả y tế R của Minh được kiểm tra theo quy tắc riêng; chỉ định của Mai ở D không tự trao quyền nhận R hoặc quyền hủy hợp đồng.
- Hợp đồng `POL-1201` có quyền lợi R. Quyền lợi D được theo dõi riêng, không dùng số tiền của D để tính R.
- Hợp đồng và các điều kiện cần thiết đã được xác nhận hợp lệ ngày 28/12/2026; thời điểm bắt đầu R là 00:00 ngày 01/01/2027. Ca giả định **không có** phạm vi tạm thời trước mốc này.
- Phiên bản v1: trần năm của R là 100, trần mỗi sự kiện 30, khấu trừ 1 cho mỗi sự kiện riêng. Không có đồng chi trả hoặc giới hạn khác trong phần tính minh họa.
- Thay đổi v2 được phê duyệt và ghi nhận đúng thẩm quyền: từ 00:00 ngày 01/04/2027, trần năm tăng lên 150 và trần mỗi sự kiện tăng lên 40; khấu trừ vẫn 1.
- Quy tắc thay đổi quy định rõ: tăng trần **không tạo một sổ năm mới**, phần đã trả và đang giữ của R trong cùng năm vẫn sử dụng sổ năm chung. Sự kiện trước 01/04 không được hưởng trần mỗi sự kiện mới.
- Tại lúc phân bổ A, trước khi giữ hạn mức cho C, số đã trả của năm là 70 và không có khoản đang giữ khác. A vẫn phải thỏa trần v1 và phần trần năm v1 còn lại; các số dưới đây đáp ứng cả giới hạn lịch sử đó và sổ năm chung.
- Chỉ được giữ hạn mức sau khi người có quyền chấp thuận dự kiến phân bổ; nhận thông báo sự kiện hoặc chứng từ bổ sung chưa tự tạo một khoản giữ.
- Yêu cầu gửi lại cùng sự kiện được phân giải trước; không tạo thêm khấu trừ hoặc khoản giữ nếu chỉ là bản gửi trùng.
- Ca có một kết luận chấm dứt R được duyệt, công nhận và ghi nhận đầy đủ ngày 15/04, áp dụng từ 00:00 ngày 01/05. Nó không xóa các thời kỳ trước đó. Đây là dữ kiện giả lập, không khẳng định mọi yêu cầu hủy đều cần chờ duyệt mới có hệ quả pháp lý.

### 9.2 Dòng thời gian đã xác minh

| Mốc | Sự kiện và bằng chứng giả lập | Trạng thái công việc | Ý nghĩa bảo hiểm |
|---|---|---|---|
| 28/12/2026 | APP-1201 đã thực hiện, bằng chứng BIND-1201/1 xác định mốc 01/01 | Hồ sơ tham gia đã hoàn tất | Tại 29/12, R chưa bắt đầu |
| 01/01/2027 00:00 | Bắt đầu theo BIND-1201/1 | Không cần tạo hồ sơ mới chỉ để đến mốc | R áp dụng v1 |
| 20/03 10:00 | Sự kiện A của Minh, chi phí đủ điều kiện trong đề bài là 28 | Chưa có hồ sơ yêu cầu được nhận | Việc chưa nộp không tự xóa thời kỳ bảo hiểm |
| 25/03 | CHG-1201 tăng R đã có quyết định v2, chờ mốc 01/04 | Thay đổi đã ghi, tác vụ đóng 26/03 | Sự kiện 20/03 vẫn đọc v1 |
| 01/04 00:00 | v2 bắt đầu theo END-1201/2 | CHG-1201 đã đóng từ trước | Sự kiện từ mốc này đọc v2 |
| 02/04 09:00 | Sự kiện C độc lập, chi phí đủ điều kiện 45 | Chưa quyết định hồ sơ C | R đang áp dụng v2, chưa biết số được trả |
| 05/04 | Nhận CLM-1201A, thiếu hóa đơn xác minh | Chờ bổ sung | Không đưa R về “chưa hiệu lực” |
| 06/04 | Nhận CLM-1201A-DUP, đã xác minh là gửi lại A | Đóng bản trùng, liên kết A | Không tạo sự kiện hoặc hạn mức mới |
| 09/04 | Nhận và kiểm tra đủ tài liệu A, đúng bản EV-A/2 | Chuyển đánh giá | Vẫn dùng v1 tại 20/03 |
| 10/04 09:00 | Người có quyền xác nhận phân bổ A 27, ghi giữ HOLD-A/1 | A đã có quyết định dự kiến, chưa thanh toán | Giữ 27 đúng một lần |
| 10/04 10:00 | C được kiểm tra độc lập và ghi giữ HOLD-C/1 là 40 | C chưa thanh toán | Sổ năm chung còn 13 |
| 15/04 | Kết luận TERM-1201/1 xác định kết thúc từ 01/05, nguồn đã xác nhận | Hồ sơ chấm dứt đã thực hiện và đóng | Trước 01/05 không tự dừng sớm |
| 01/05 00:00 | Đến mốc kết thúc đã xác định | Hồ sơ chấm dứt đã đóng từ trước | Không còn R cho sự kiện mới sau mốc này theo ca |
| 10/05 | Đối soát PAY-A/1 xác nhận A đã trả 27, chuyển giữ thành đã trả | A hoàn tất thanh toán | Không sửa lại thời kỳ bảo hiểm tháng 3 |

### 9.3 Trả lời các câu hỏi khác nhau

**Ngày 29/12/2026, APP-1201 hoàn tất thì Minh đã được R bảo vệ chưa?**

Chưa theo dữ kiện ca: R bắt đầu 01/01 và không có phạm vi tạm thời. Câu trả lời phải nêu “hồ sơ hoàn tất; quyền lợi bắt đầu 01/01”, không chỉ hiện một biểu tượng xanh “đã xong”.

**Ngày 05/04, A chờ bổ sung thì hợp đồng có bị dừng không?**

Không có dữ kiện nào trong ca tạo hệ quả đó. Tiến độ CLM-1201A thay đổi, không phải lịch sử hiệu lực của POL-1201. Có thể chưa đủ điều kiện quyết định A, nhưng không được đổi toàn bộ bảo hiểm thành “không hiệu lực”.

**Ngày 10/05, R đã kết thúc thì A bị từ chối vì hiện không hiệu lực không?**

Không. Tra cứu thời điểm A ngày 20/03 để chọn v1 và tiếp tục các bước có liên quan. Trong ca, A đã được quyết định và thanh toán đúng căn cứ. Việc R kết thúc từ 01/05 chỉ mô tả khoảng sau mốc đó, không thay quyết định cho sự kiện cũ.

**Tại sao C có thể dùng mức 40 còn A chỉ dùng mức 30?**

Hai sự kiện nằm hai phía mốc v2. Nộp A vào tháng 4 không chuyển ngày sự kiện sang tháng 4. Ngược lại, C không phải dùng v1 chỉ vì hợp đồng ban đầu được tạo từ năm trước.

### 9.4 Kiểm tra số tiền và hạn mức

Phép tính minh họa chỉ áp dụng cho R và các giả định đã cho, không phải công thức chung cho mọi bảo hiểm sức khỏe.

- A: chi phí đủ điều kiện sau khấu trừ là `28 − 1 = 27`. Trần sự kiện v1 là 30; phần trần năm v1 còn trước A là `100 − 70 = 30`. Kết quả phân bổ A là `min(27, 30, 30) = 27`.
- Sau khi giữ A, sổ năm chung ở trần đã tăng là `150 − 70 − 27 = 53`.
- C: sau khấu trừ là `45 − 1 = 44`; trần sự kiện v2 là 40; phần năm còn 53. Phân bổ C là `min(44, 40, 53) = 40`.
- Sau hai khoản giữ, còn `150 − 70 − 27 − 40 = 13`.

| Ảnh chụp sổ R năm 2027 | Đã trả | Đang giữ A | Đang giữ C | Còn khả dụng theo trần 150 |
|---|---:|---:|---:|---:|
| Trước giữ A | 70 | 0 | 0 | 80 |
| Sau giữ A | 70 | 27 | 0 | 53 |
| Sau giữ C | 70 | 27 | 40 | 13 |
| Sau PAY-A/1 xác nhận đã trả 27 và chuyển trạng thái khoản A | 97 | 0 | 40 | 13 |

Không cộng cả 27 đang giữ lẫn 27 đã trả cho cùng A. Đóng CLM-1201A-DUP cũng không giải phóng HOLD-A/1 của hồ sơ gốc. Hai thao tác đóng hồ sơ và thay đổi sổ hạn mức phải theo đúng định danh, thẩm quyền và kết quả nguồn.

Trong sản phẩm khác, cách điều chỉnh trần năm khi tăng giữa kỳ có thể khác hoàn toàn. Nếu chưa có quy tắc rõ về phần tăng và sổ dùng chung thì dừng kết luận số tiền, không tự lấy công thức của ca này.

### 9.5 Bản bàn giao hoàn chỉnh tại 10/05

Bản `HANDOFF-ST1201/01` sau đây là **kết quả giả lập đã điền** theo ca. Các mã chứng cứ thể hiện dữ kiện trong bài, không phải tài liệu thật.

| Thành phần | Giá trị và kết luận đã chốt |
|---|---|
| Mục đích | Trả lời trạng thái R tại 10/05 và căn cứ A/C, bàn giao quản lý hợp đồng và quyền lợi |
| Chủ thể | Bên mua Linh; người được bảo hiểm Minh; Mai chỉ là người thụ hưởng D trong dữ kiện ca |
| Nguồn hợp đồng | BIND-1201/1, END-1201/2, TERM-1201/1; đối chiếu HISTORY-1201/r9 |
| Khoảng R | v1 từ 01/01 đến trước 01/04; v2 từ 01/04 đến trước 01/05; kết thúc từ 01/05 |
| Hồ sơ tham gia/thay đổi | APP-1201 và CHG-1201 đã hoàn tất; không dùng ngày đóng làm ngày bắt đầu R |
| A và bản trùng | A: sự kiện 20/03, căn cứ v1, đã trả 27 theo PAY-A/1; A-DUP đóng vì gửi trùng, không trả thêm |
| C | Sự kiện 02/04, căn cứ v2; quyết định phân bổ 40 và giữ HOLD-C/1 còn hiện hành; chưa có xác nhận thanh toán |
| Sổ năm | LEDGER-R/12: đã trả 97, giữ C 40, còn khả dụng 13 theo cấu hình trần 150 đã nêu |
| Phần bảo hiểm hiện tại | R đã kết thúc; không suy ra A/C không thuộc thời kỳ bảo hiểm, không suy kết quả cho D |
| Tác nhân và quyền | OPS-ST có quyền lập/chuyển bản kết quả; BENEFIT-R duyệt kết luận A/C; POLICY-ST xác nhận khoảng R. Trong ca, quyền của từng tác nhân và quyền tiếp nhận đúng phạm vi của hai bộ phận nhận đều còn phù hợp tại hành động tương ứng |
| Cổng chốt | SNAP-ST1201/r12 khóa POL-1201, Minh/R/năm 2027; BIND-1201/1, END-1201/2, TERM-1201/1, HISTORY-1201/r9; EV-A/2, kết luận A/C đã nêu ở dòng thời gian, HOLD-A/1, HOLD-C/1, PAY-A/1 và LEDGER-R/12. Kiểm tra lại đúng bộ nguồn và quyền tại lúc ghi, không chỉ đối chiếu nhãn trạng thái hoặc tổng số tiền |
| Kết quả ghi/nhận | HANDOFF-ST1201/01 ghi thành công, bộ phận quản lý hợp đồng nhận bằng RCPT-POL/01, bộ phận quyền lợi nhận bằng RCPT-CLM/01 |
| Phần còn mở | Theo dõi thanh toán C và đối soát sổ sau thanh toán; không ghi C “đã trả” từ biên nhận bàn giao |

Bản bàn giao không chỉ có tên trường. Nó chỉ rõ kết luận đã có, việc còn chờ, nguồn nào bảo đảm từng kết luận và người nào tiếp tục xử lý. Trong ca đã hoàn chỉnh, nguồn xác nhận khoản giữ A đã chuyển thành đã trả, khoản giữ C vẫn hiện hành và hai bộ phận nhận đã trả đúng biên nhận cho bản này; vì vậy không lấy ảnh chụp cũ còn giữ A hoặc biên nhận của bản trước để thay thế. Kết luận về R tại 10/05, phiên bản tại A/C, tiến độ từng hồ sơ và việc C chưa trả vẫn được công bố riêng, dù đều được ghi trong một bản bàn giao.

### 9.6 Ba quyết định thiết kế và lý do

1. **Giữ tiến độ hồ sơ riêng với lịch sử R.** Nhờ đó, đóng bản trùng A-DUP hoặc chờ hóa đơn của A không làm R chấm dứt sai. Đánh đổi là màn hình phải giải thích hai loại trạng thái thay vì đưa một nhãn thuận mắt nhưng sai nghĩa.
2. **Chọn phiên bản theo thời điểm sự kiện và đối tượng, không theo ngày nộp.** Nhờ đó A dùng v1, C dùng v2. Cần lưu đủ thời gian và bằng chứng; nếu mốc sự kiện chưa rõ thì phải có trạng thái cần xác minh, không chọn ngẫu nhiên.
3. **Dùng chung sổ năm có liên kết từng sự kiện/giữ/trả.** Tăng trần không đặt số đã sử dụng về 0; trả A chuyển khoản giữ của chính A thành khoản đã trả. Điều này cần kiểm soát đồng thời và đối soát, nhưng ngăn được trả trùng hoặc báo số dư không tồn tại.

### 9.7 Các nhánh ngoại lệ phải có kết quả rõ

- **HISTORY báo R kết thúc nhưng thiếu TERM-1201/1:** không tự chứng minh ngày kết thúc từ nhãn; giao POLICY-ST đối soát, giữ các kết luận sự kiện ở trạng thái cần xác minh nếu phụ thuộc nguồn thiếu.
- **A-DUP có thêm tài liệu thật sự mới:** giữ liên kết A, xác minh tài liệu và tác động; không vì tên “DUP” mà bỏ qua nội dung, cũng không tự tạo lần trả thứ hai.
- **Kết quả PAY-A/1 bị mất phản hồi:** chưa biết đã trả hay chưa thì đối soát theo mã giao dịch; không chuyển giữ thành trả lần nữa hoặc gọi lại như giao dịch mới.
- **LEDGER đổi sau lúc kiểm tra trước khi giữ C:** kiểm tra lại phần khả dụng và căn cứ; không dùng số dư 53 cũ để ghi giữ 40 nếu người khác vừa sử dụng phần chung.
- **Tài liệu bổ sung thay đổi ngày sự kiện A sang một mốc chưa xác minh:** giữ lịch sử bản cũ, mở đánh giá lại có thẩm quyền; không tự dùng v2 để tăng tiền và không tự gắn nhãn gian dối.
- **Quyền lập/chuyển hoặc nguồn hợp đồng thay đổi trước ghi bàn giao:** không công bố bản r12 là kết quả hiện hành đã chốt. Xác minh lại nền, lập bản phù hợp; giữ bằng chứng cũ cho truy nguyên.

## 10. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc sau là đặc tả đề xuất của mô hình học tập, không phải mã trạng thái bắt buộc của pháp luật.

| Mã | Given — dữ kiện | When — hành động | Then — kết quả và bằng chứng |
|---|---|---|---|
| AC01 | APP-1201 hoàn tất ngày 28/12, R bắt đầu 01/01, không có bảo vệ trước đó | Hỏi R ngày 29/12 | Trả “chưa bắt đầu”; hiển thị hồ sơ hoàn tất riêng, dẫn BIND-1201/1 |
| AC02 | CLM-1201A chờ hóa đơn, không có căn cứ đổi hiệu lực R | Nhận trạng thái chờ bổ sung | Chỉ cập nhật mục hồ sơ/tài liệu; không sửa khoảng R |
| AC03 | A xảy ra 20/03, nộp 05/04, v2 từ 01/04 | Chọn phiên bản cho A | Dùng v1 theo đúng đối tượng; lưu mốc sự kiện và lý do chọn |
| AC04 | C xảy ra 02/04, các dữ kiện ca đã đủ | Chọn phiên bản cho C | Dùng v2; vẫn kiểm tra điều kiện và hạn mức trước quyết định tiền |
| AC05 | R kết thúc từ 01/05, A xảy ra 20/03 | Tra A ngày 10/05 | Không từ chối chỉ vì trạng thái hiện tại; tra lịch sử và kết quả A |
| AC06 | A-DUP đã xác minh cùng sự kiện, cùng ý định, có HOLD-A/1 | Đóng bản gửi trùng | Liên kết A; không giữ/trả thêm, không giải phóng giữ của A |
| AC07 | Tiếp nhận bổ sung EV-A/2 đúng hồ sơ nhưng chưa kiểm tra | Tài liệu upload thành công | Ghi đã nhận; không tự đánh dấu nội dung đạt hoặc A được trả |
| AC08 | Sổ sau A/C có đã trả 70, giữ A 27, giữ C 40 | Xác nhận PAY-A/1 đã trả 27 | Đã trả thành 97, giữ A bằng 0, còn 13; không tính A hai lần |
| AC09 | Hồ sơ khôi phục đang đánh giá, tiền đã nhận, chưa có kết quả hiệu lực được xác minh | Hiển thị trạng thái | Tách yêu cầu và tiền; không tự lấp khoảng gián đoạn |
| AC10 | Nguồn cho một quyền lợi thiếu mốc kết thúc có căn cứ | Hỏi hiệu lực tại mốc phụ thuộc dữ kiện đó | Trả chưa đủ căn cứ, chỉ rõ người đối soát; không đổi thành từ chối |
| AC11 | Hai yêu cầu cùng muốn giữ phần hạn mức chung | Cả hai chốt gần nhau | Đánh giá trên số dư hợp lệ tại lúc ghi; tổng giữ không vượt phần được phép, lưu kết quả từng yêu cầu |
| AC12 | SNAP-ST1201/r12 đã kiểm tra nhưng nguồn/quyền đổi trước ghi | Ghi HANDOFF-ST1201/01 | Không dùng kết quả cũ như đã chốt; kiểm tra lại hoặc chờ đối soát, không tạo biên nhận giả |

Ngoài các ca đúng, cần nghiệm thu cả trường hợp nguồn trả lỗi, phản hồi đến hai lần, dữ liệu đến sai thứ tự và kết quả ghi chưa rõ. Một tác vụ “thất bại” ở kênh gọi không chứng minh hệ thống nguồn chưa thực hiện; một thông báo “thành công” ở cổng gửi cũng chưa chứng minh bên nhận đã áp dụng.

## 11. Bổ sung, trùng và đồng thời: bảo toàn ý nghĩa của từng sự kiện

### 11.1 Bổ sung không phải lúc nào cũng tạo yêu cầu mới

Một tài liệu có thể:

- Bổ sung cho điểm thiếu đã nêu.
- Thay thế bản bị mờ hoặc sai thông tin.
- Cung cấp dữ kiện mới làm thay đổi nội dung cần đánh giá.
- Thuộc hồ sơ khác hoặc người khác.
- Là bản đã nhận được gửi lại qua kênh thứ hai.

Cần lưu quan hệ tài liệu–mục yêu cầu–hồ sơ–chủ thể và kết quả kiểm tra. Không biến mọi lần nhận thành hồ sơ mới; cũng không đẩy mọi tệp vào “đã đủ” chỉ vì tổng số tệp đạt kỳ vọng.

### 11.2 Phân biệt ba dạng trùng

**Trùng truyền tin:** cùng một lệnh hoặc phản hồi được gửi lại; cần nhận ra cùng hành động đã có.

**Trùng hồ sơ/ý định:** hai bộ yêu cầu thực chất cùng mong muốn, cần phân giải và chỉ rõ hồ sơ tiếp tục.

**Nhiều quyền hợp lệ:** một người có nhiều hợp đồng hoặc quyền lợi; không được gộp hoặc xóa chỉ vì trùng người. Phải xác định quy tắc phối hợp, đối tượng và hạn mức theo sản phẩm.

Khóa gửi chỉ giải quyết một phần của trùng truyền tin. Hai kênh có hai mã gửi khác nhau vẫn có thể cùng ý định. Ngược lại, cùng một người gửi hai sự kiện độc lập không có nghĩa là một sự kiện bị gửi trùng.

### 11.3 Sự kiện đến muộn không được thắng chỉ vì đến sau

Thông báo “đang thẩm định” của yêu cầu cũ đến sau kết quả “đã thực hiện” không được kéo hồ sơ mới lùi trạng thái. Cần xác định mã yêu cầu, phiên bản, thứ tự nghiệp vụ và nguồn, không dùng thời điểm nhận cuối cùng như quyền ghi đè tuyệt đối.

Với hiệu lực, càng không được lấy “bản cập nhật mới nhất” làm tất cả lịch sử. Bản mới có thể có mốc áp dụng tương lai hoặc chỉ tác động một quyền lợi. Lịch sử cần giữ được phần không bị thay đổi và cách xử lý sửa sai có căn cứ.

## 12. Hiển thị và bàn giao: một câu ngắn nhưng không đánh tráo kết luận

### 12.1 Mẫu câu trả lời có ích

| Tình huống | Cách hiển thị nên dùng | Cách hiển thị cần tránh |
|---|---|---|
| Yêu cầu tăng còn chờ | “Đề nghị tăng đang chờ xác nhận. Quyền lợi hiện tại vẫn theo phiên bản v1.” | “Bảo hiểm đang chờ” |
| Tác vụ xong, hiệu lực tương lai | “Thay đổi đã ghi nhận, áp dụng từ 01/04.” | “Đã có quyền lợi mới” khi mới 25/03 |
| Chờ chứng từ quyền lợi | “Hồ sơ A cần hóa đơn rõ. Thời kỳ bảo hiểm tại ngày sự kiện được tra riêng.” | “Bảo hiểm không hợp lệ” |
| Hiện hợp đồng kết thúc | “R kết thúc từ 01/05. Sự kiện 20/03 được xem xét theo v1.” | “Hết hiệu lực, không tiếp nhận hồ sơ” |
| Nguồn chưa rõ kết quả | “Đang đối soát kết quả ghi nhận, chưa thực hiện lại.” | “Thất bại, vui lòng tạo yêu cầu mới” bất kể nguồn |
| Có quyết định chi trả chưa thanh toán | “Đã có quyết định; đang theo dõi thanh toán.” | “Đã nhận tiền” |

Prudential có mục hỗ trợ riêng cho trường hợp đã có thông báo đồng ý chi trả nhưng chưa được thanh toán. Đây là ví dụ công khai cho việc kết quả xét hồ sơ và việc trả tiền không phải cùng một mốc. Không dùng FAQ này để suy ra quy trình, thời hạn hoặc kết quả cho hợp đồng khác. [FAQ Prudential, quy trình giải quyết quyền lợi](https://www.prudential.com.vn/vi/cham-soc-khach-hang/giai-quyet-quyen-loi-bao-hiem/cau-hoi-lien-quan/).

### 12.2 Một nhãn tổng hợp chỉ nên là cửa vào

Nếu dùng thẻ tổng quan “cần xử lý”, cần cho mở ra thấy đó là yêu cầu nào, ai giữ việc và bảo hiểm tại thời điểm nào. Màu vàng có thể biểu thị hồ sơ thiếu tài liệu, không được khiến người dùng hiểu rằng quyền lợi đã bị ngừng.

Một bản xuất dữ liệu cho đối tác cũng cần nhãn nguồn và thời điểm. Nếu trạng thái lấy từ bản sao chậm, ghi độ mới và đường đối soát. Không báo “không hiệu lực” chỉ vì chưa đồng bộ được; không gửi toàn bộ tài liệu riêng tư để bù cho một thiết kế trạng thái thiếu rõ ràng.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Dùng một cột trạng thái cho cả yêu cầu và hợp đồng | Chờ bổ sung biến thành mất hiệu lực | Tách đối tượng, ý nghĩa và quyền chuyển |
| Coi hồ sơ hoàn tất là bảo hiểm bắt đầu | Hứa bảo vệ trước mốc có căn cứ | Nêu riêng kết quả công việc và mốc hiệu lực |
| Lấy ngày đóng làm ngày chấm dứt | Dừng sớm hoặc kéo dài sai phạm vi | Đọc mốc áp dụng đã xác minh |
| Lấy trạng thái hiện tại xét sự kiện cũ | Từ chối sai hoặc áp dụng mức mới cho quá khứ | Truy vấn lịch sử theo ngày sự kiện |
| Lấy ngày nộp hồ sơ làm ngày sự kiện | Chọn sai phiên bản, thời gian chờ hoặc hạn mức | Giữ hai mốc, xác minh mốc còn thiếu |
| Nhận upload là tài liệu đã đạt | Chuyển bước trước khi kiểm tra | Tách đã nhận, hợp lệ và đã được sử dụng |
| Đóng hồ sơ trùng là xóa hồ sơ gốc | Mất chứng cứ và giải phóng nhầm khoản giữ | Liên kết đúng ý định/sự kiện, giữ dấu vết |
| Bên mua/người được bảo hiểm/người thụ hưởng dùng cùng một vai | Thay đổi hoặc tiết lộ sai thẩm quyền | Gắn quyền với vai trò và phạm vi cụ thể |
| Tăng hạn mức đặt số sử dụng về 0 | Tạo khả dụng không có trong hợp đồng | Viết rõ quy tắc chuyển tiếp và sổ dùng chung |
| Có hiệu lực đồng nghĩa chắc chắn được trả | Bỏ qua điều kiện, khấu trừ, loại trừ và trần | Tách kết luận thời gian khỏi quyết định tiền |
| Đã quyết định đồng nghĩa đã thanh toán | Báo tiền khách hàng chưa nhận | Đọc kết quả nguồn thanh toán riêng |
| Mất phản hồi thì tạo lệnh mới | Phát hành, hủy hoặc trả trùng | Đối soát đúng mã và nội dung trước thử lại |
| Bản đến sau ghi đè mọi trạng thái | Sự kiện cũ kéo lùi hồ sơ hoặc sửa lịch sử | Kiểm tra phiên bản, thứ tự và thời gian áp dụng |
| Không có dữ liệu bị đổi thành “không bảo hiểm” | Kết luận bất lợi không có căn cứ | Giữ trạng thái chưa xác minh, giao người xử lý |
| Trạng thái hợp đồng áp cho mọi quyền lợi | Phần tham gia chưa bắt đầu bị coi đã có | Tra đúng người, quyền lợi và khoảng riêng |

## 14. Bài thực hành

Mỗi bài dưới đây độc lập, không cộng số liệu giữa các bài hoặc với ca POL-1201. Đề bài đã cho các giả định cần thiết; không dùng tên sản phẩm thực để thay quy tắc giả lập.

### Bài 1 — Gắn đúng lớp và viết lại câu trả lời

**Dữ kiện:** Lan là bên mua, Nam là người được bảo hiểm, Hoa chỉ là người thụ hưởng quyền lợi tử vong. Hợp đồng H có R bắt đầu 00:00 ngày 01/02/2027, không có bảo vệ trước đó. APP-H đóng ngày 28/01 vì đã thực hiện đầy đủ. Ngày 10/02, yêu cầu đổi email chờ xác minh; không có căn cứ nào làm R gián đoạn. Ngày 12/02, hồ sơ quyền lợi E có quyết định 6 triệu nhưng nguồn thanh toán chưa trả kết quả.

**Nhiệm vụ:** phân loại và sửa bốn câu sau, mỗi câu tối đa hai dòng nhưng giữ đủ điều kiện:

1. “APP-H xong ngày 28/01 nên Nam đã được R bảo vệ từ 28/01.”
2. “Email chưa được duyệt, bảo hiểm của Nam đang chờ.”
3. “Hoa là người thụ hưởng nên có thể xác nhận thay email của Lan.”
4. “E được duyệt 6 triệu nghĩa là khách hàng đã nhận 6 triệu.”

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. APP-H là tiến độ yêu cầu, R là thời kỳ bảo hiểm. Câu đúng: hồ sơ đã hoàn tất; R bắt đầu từ 01/02, không có phạm vi trước đó theo đề.
2. Đổi email là yêu cầu dịch vụ. Câu đúng: email mới đang chờ xác minh; không có dữ kiện đổi hiệu lực R.
3. Vai trò người thụ hưởng tử vong không tự cấp quyền sửa email bên mua. Cần đúng chủ thể hoặc bằng chứng đại diện hợp lệ của giao dịch đó.
4. Quyết định và thanh toán là hai lớp. Câu đúng: E có quyết định 6 triệu; kết quả thanh toán đang được theo dõi/đối soát, chưa xác nhận đã nhận tiền.

</details>

### Bài 2 — Chọn phiên bản theo ngày sự kiện

**Dữ kiện:** sản phẩm giả lập T có quyền lợi R cho người M. v1 áp dụng từ 00:00 ngày 01/01 đến trước 00:00 ngày 01/04, trần mỗi sự kiện 20. v2 từ 00:00 ngày 01/04 đến trước 00:00 ngày 01/07, trần mỗi sự kiện 35. Một kết luận chấm dứt hợp lệ xác định R kết thúc từ 00:00 ngày 01/07. Tất cả đã được hệ thống nguồn xác nhận; không có phạm vi nào khác. Các giờ dùng UTC+07:00, khoảng bao gồm đầu và không bao gồm cuối.

- A xảy ra 31/03 lúc 23:50, nộp 05/04.
- B xảy ra 01/04 lúc 00:00, nộp 02/04.
- C xảy ra 30/06 lúc 20:00, nộp 05/07.
- D chỉ có dữ kiện “đêm 30/06 rạng 01/07”, chưa xác minh giờ.

**Nhiệm vụ:** lập bảng cho A–D: phiên bản/kết luận về thời kỳ, trần sự kiện cần đọc và việc còn phải làm. Có được lấy trạng thái R tại 05/07 để quyết định cả bốn hồ sơ không?

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Sự kiện | Kết luận về thời kỳ | Trần tham chiếu | Việc còn lại |
|---|---|---:|---|
| A | Nằm trong v1 | 20 | Xét điều kiện và số tiền theo v1, không đổi vì ngày nộp |
| B | Đúng mốc bắt đầu v2 | 35 | Xét điều kiện và số tiền theo v2 |
| C | Trước mốc kết thúc R, thuộc v2 | 35 | Tiếp tục xét dù nộp sau 01/07 |
| D | Chưa đủ căn cứ chọn trước hay sau mốc | Chưa chốt | Xác minh thời điểm/định nghĩa sự kiện, không tự làm tròn |

Không lấy trạng thái hiện tại thay toàn bộ lịch sử. Các trần trên không phải số được trả vì đề chưa cho chi phí, điều kiện hoặc số dư.

</details>

### Bài 3 — Bổ sung, gửi trùng và số dư chung

**Dữ kiện:** quyền lợi R của người Q có trần chung năm 60 triệu; đã trả 25, đang giữ cho hồ sơ X là 15. A và B là hai sự kiện mới độc lập, cả hai nằm trong thời kỳ bảo hiểm. Bộ phận có thẩm quyền đã kết luận số đủ điều kiện trước xét trần chung: A là 8, B là 18. Không có khấu trừ khác trong bài. Quy tắc giả lập cho phép phân bổ một phần theo số dư và thứ tự ghi thành công. A được ghi trước B. A2 được xác minh là gửi lại cùng A qua kênh khác; A2 có ảnh hóa đơn rõ hơn cần liên kết vào A nhưng không đổi số 8 đã kết luận sau kiểm tra. Sổ đang ở revision L4; không có giao dịch khác.

**Nhiệm vụ:** tính số khả dụng ban đầu; phân bổ A/B; mô tả xử lý A2. Khi X được xác nhận trả đủ 15, sổ thay đổi thế nào? Cần tách những trạng thái nào để không báo A/B đã được trả?

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

- Ban đầu: `60 − 25 − 15 = 20`.
- Ghi giữ A 8 trước: còn 12.
- B đủ điều kiện trước trần là 18 nhưng phân bổ theo quy tắc bài chỉ 12; phải giải thích phần bị giới hạn, không ghi giữ 18.
- A2 liên kết A; lưu ảnh tốt hơn và kết quả kiểm tra, không tạo khoản giữ thứ hai, không tạo sự kiện mới.
- Khi X trả 15: đã trả tăng từ 25 lên 40, giữ X từ 15 về 0. Giữ A 8 và B 12 còn nguyên; khả dụng vẫn bằng `60 − 40 − 8 − 12 = 0`.
- Tiến độ hồ sơ, quyết định đủ điều kiện, phân bổ/giữ và thanh toán phải tách. Có khoản giữ không chứng minh đã thanh toán; có thời kỳ bảo hiểm không bảo đảm còn toàn bộ 18 cho B.

</details>

### Bài 4 — Hợp đồng còn hiệu lực nhưng quyền lợi không giống nhau

**Dữ kiện:** bên mua là Công ty V, người được bảo hiểm là nhân viên K. Hợp đồng nhóm G có hai quyền lợi. Quyền lợi tai nạn A của K áp dụng từ 01/01 đến trước 01/08. Quyền lợi y tế B của K bắt đầu 01/02; trong bài, quy tắc giả lập B không chi trả sự kiện trước mốc đó. Không có điều kiện tạm thời. Ngày 20/01 có một sự kiện yêu cầu xét A và một sự kiện độc lập yêu cầu xét B. Cả hai hồ sơ cùng đang chờ bổ sung tài liệu ngày 10/02. Người phụ thuộc L chỉ được thêm vào cả A/B từ 01/03. Chưa có dữ kiện chấm dứt hợp đồng G hoặc phần A của K.

**Nhiệm vụ:** viết bốn kết luận: A của K ngày 20/01; B của K ngày 20/01; A/B của L ngày 10/02; ảnh hưởng của việc hai hồ sơ K đang chờ bổ sung. Mỗi kết luận phải nói điều đã biết và điều chưa biết; không tự tạo quyết định thanh toán.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. A của K nằm trong thời kỳ đã cho tại 20/01; còn phải xét sự kiện, tài liệu và các điều kiện khác để quyết định tiền.
2. B của K chưa bắt đầu tại 20/01 và theo quy tắc đề không chi trả sự kiện trước mốc đó. Không lấy trạng thái G để bỏ qua mốc riêng B.
3. L chưa bắt đầu phần tham gia tại 10/02; hợp đồng nhóm có hiệu lực không đưa L vào sớm hơn 01/03.
4. Chờ bổ sung mô tả tiến độ hai hồ sơ, không tự kết thúc A của K, không đưa B lùi ngày, và không thay đổi ngày tham gia của L.

</details>

### Bài 5 — Thiết kế đầu ra và cổng chốt khi các nguồn thay đổi

**Dữ kiện độc lập:** R của người P thuộc hợp đồng H5 có v1 từ 01/01/2027, trần năm 80 triệu. Quy tắc H5 không reset sổ khi đổi thông tin liên hệ. Đã trả 40, đang giữ cho sự kiện E là 15, sổ L8; không có khoản khác. Yêu cầu đổi địa chỉ ADR5 đã thực hiện, không đổi R. Yêu cầu chấm dứt T5 có kết luận hợp lệ xác định R kết thúc từ 00:00 ngày 01/09, đã ghi theo DEC-T/1. Sự kiện E xảy ra 15/08 và đang chờ xác nhận thanh toán, không thiếu quyết định. Ngày hỏi là 05/09. Hồ sơ E2 được xác minh là gửi lại E, không có nội dung mới, đã được đóng đúng thẩm quyền với lý do gửi trùng. Bộ nguồn ở lần chuẩn bị là SNAP-H5/r8; OPS5 được quyền lập/chuyển, người nhận CLAIM5 đã được xác định nhưng chưa có biên nhận. Không có dữ kiện R khác sau 01/09.

Xét **bốn biến thể độc lập**, không cộng dồn:

- V1: nền và quyền không đổi; ghi bản bàn giao thành công, CLAIM5 xác nhận nhận; chưa có kết quả thanh toán E.
- V2: trước lúc ghi, nguồn sổ xác nhận L9 đã chuyển giữ E 15 thành đã trả 15; không đổi ngày sự kiện, R hoặc DEC-T/1.
- V3: không nhận được phản hồi khi gửi bản bàn giao mã HOFF5/1; chưa biết phía nhận đã lưu hay chưa, còn nguyên nội dung đã gửi.
- V4: trước khi ghi, đầu mối có thẩm quyền POLICY5 xác minh DEC-T/1 không còn là căn cứ được phép dùng để chốt mốc kết thúc 01/09 và yêu cầu rà soát phạm vi từ 01/09; chưa có mốc thay thế. Kết luận v1 tại E ngày 15/08, tiến độ E/E2 và sổ L8 không thay đổi. Đây là sửa căn cứ đã được nguồn xác minh, không chỉ là một lời đề nghị chưa kiểm tra.

**Nhiệm vụ:** thiết kế bản kết quả tối thiểu tám trường, bảng quyết định cho V1–V4 và ít nhất bốn GWT. Bao phủ riêng trạng thái R hiện tại, R tại E, tiến độ E/E2, số dư và kết quả bàn giao. Không tự khôi phục bảo hiểm hoặc tạo lần thanh toán mới.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Bộ trường nên có: hợp đồng/quyền lợi/người; thời điểm hỏi; thời điểm sự kiện; phiên bản tại sự kiện; tiến độ từng hồ sơ; quyết định và khoảng hiệu lực; nguồn thanh toán; sổ hạn mức/revision; căn cứ quyền; trạng thái ghi/gửi/nhận bàn giao; việc còn mở. Nhiều hơn tám trường là hợp lý nếu vẫn rõ và cần thiết.

| Biến thể | Đầu ra đúng | Hành động tiếp theo |
|---|---|---|
| V1 | R hiện kết thúc từ 01/09; E ngày 15/08 thuộc v1; E chưa xác nhận trả; E2 đóng trùng; L8: đã trả 40, giữ E 15, còn 25; bàn giao đã có biên nhận | CLAIM5 theo dõi thanh toán E; không đánh E đã trả từ biên nhận |
| V2 | Không dùng L8 như nền hiện tại; L9: đã trả 55, giữ E 0, còn 25; R hiện tại và phiên bản tại E không đổi | Đối soát bằng chứng trả, cập nhật bản kết quả đúng L9 và chốt lại; không cộng thêm 15 vào cả giữ và trả |
| V3 | Kết quả gửi HOFF5/1 chưa rõ, chưa có bằng chứng nhận; không ghi hoàn tất bàn giao | Đối soát theo cùng mã/nội dung, thử lại theo quy tắc chống trùng nếu cần; không tạo mã mới để né việc đối soát |
| V4 | Không tiếp tục công bố ngày kết thúc 01/09 như đã được xác minh; phạm vi R tại 05/09 cần POLICY5 làm rõ. E vẫn thuộc v1 tại 15/08 theo dữ kiện không bị thay đổi; L8 vẫn đã trả 40, giữ 15, còn 25; E2 vẫn đóng trùng | Giữ lịch sử DEC-T/1 và kết luận trước đây cùng lý do không còn dùng được; chuyển rà soát đúng phạm vi từ 01/09. Không tự khôi phục R, xóa mọi lịch sử, đảo khoản giữ hoặc kết luận từ chối E |

Bốn tiêu chí mẫu:

1. **Given** V1 có DEC-T/1 và E trước 01/09, **When** hỏi tại 05/09, **Then** trả riêng hiện tại đã kết thúc và tại E thuộc v1; không từ chối E chỉ vì hiện tại kết thúc.
2. **Given** đang chuẩn bị trên L8 nhưng nguồn đã xác nhận L9 như V2, **When** chốt kết quả, **Then** dùng sổ đã đối soát với đã trả 55/giữ 0/còn 25, lưu dấu vết L8 cũ và không thực hiện lại khoản trả E.
3. **Given** V3 mất phản hồi HOFF5/1, **When** theo dõi bàn giao, **Then** giữ “chưa rõ kết quả”, xác minh phía nhận theo mã/nội dung; không tự dựng biên nhận hoặc mở khoản giữ/trả khác.
4. **Given** V4 có xác minh POLICY5 về DEC-T/1 và phạm vi cần rà soát từ 01/09, **When** chốt câu trả lời tại 05/09, **Then** nêu phần hiện tại chưa đủ căn cứ thay vì ép thành đang hiệu lực hoặc đã kết thúc; giữ kết luận v1 tại E, sổ L8 và phần việc POLICY5 phải tiếp tục, không tạo giao dịch đảo tiền.

Có thể thêm GWT về E2 không làm tăng tiền, ADR5 không reset sổ và việc đổi quyền OPS5 trước lúc ghi phải chuyển người có quyền. Nhưng không được trình bày những giả định thêm đó như dữ kiện đã xảy ra trong V1–V4.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao “đã hoàn tất” không thể dùng một nghĩa cho mọi loại hồ sơ?
2. Khi hồ sơ tăng quyền lợi chờ xác nhận, cần nói thế nào về quyền lợi hiện hữu?
3. Cần những mốc nào để phân biệt ngày nộp với phiên bản tại ngày sự kiện?
4. Một hợp đồng hiện đã kết thúc có đủ căn cứ để từ chối hồ sơ về sự kiện cũ không?
5. Vì sao upload chứng từ thành công chưa phải là đủ điều kiện chi trả?
6. Đóng hồ sơ trùng có được tự giải phóng khoản giữ của hồ sơ gốc không?
7. Khi chuyển một khoản giữ thành đã trả, vì sao số khả dụng có thể không đổi?
8. Nếu mất phản hồi lúc gửi kết quả, cần phân biệt điều gì trước khi thử lại?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Mỗi hồ sơ có đối tượng, mục tiêu và lý do đóng khác nhau: hoàn tất thay địa chỉ, đóng bản trùng và thực hiện chấm dứt không có cùng hệ quả bảo hiểm.
2. Nêu riêng tiến độ đề nghị và phạm vi hiện hữu theo căn cứ có hiệu lực. Không dùng trạng thái chờ của phần tăng để ngừng phần cũ hoặc công bố mức mới.
3. Ít nhất có thời điểm sự kiện theo quyền lợi, thời điểm nộp/nhận, các khoảng hiệu lực của phiên bản và căn cứ ghi nhận. Có thể cần cả thời điểm hệ thống biết để tái dựng báo cáo.
4. Không. Phải tra đúng người/quyền lợi tại sự kiện, rồi xét điều kiện và bằng chứng khác. Hiện tại kết thúc không xóa tự động lịch sử trước đó.
5. Upload chỉ xác nhận nhận tệp. Tệp còn phải đúng người, hồ sơ, nội dung, phiên bản và được kiểm tra; kết luận chi trả còn phụ thuộc điều kiện và hạn mức.
6. Không. Cần liên kết đúng ý định/sự kiện và quy tắc sổ; khoản giữ của hồ sơ gốc không phải tài sản của bản trùng để tự giải phóng.
7. Vì cùng một nghĩa vụ đang chuyển lớp: giữ giảm đúng số đã trả tăng. Nếu cộng cả hai thì tính trùng, nếu xóa cả hai thì tạo dư giả.
8. Chưa rõ nguồn đã ghi/gửi/nhận hay xác nhận chưa thực hiện. Đối soát cùng mã và nội dung trước, không tạo hành động mới chỉ vì hết thời gian chờ.

</details>

## 16. Checklist nghiệm thu đặc tả trạng thái và hiệu lực

- [ ] Mỗi trạng thái xác định rõ nó thuộc yêu cầu, quyết định, thực hiện, bảo hiểm hay tiền.
- [ ] Mỗi lý do đóng hồ sơ thể hiện phần việc đã kết thúc và trách nhiệm còn lại.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người nộp hộ không bị gộp quyền.
- [ ] Tra cứu có đúng cấp hợp đồng, quyền lợi, người hoặc tài sản.
- [ ] Phân biệt ngày tiếp nhận, đủ dữ liệu, quyết định, thực hiện và hiệu lực.
- [ ] Có căn cứ cho mốc hiệu lực, không lấy ngày chạy tác vụ để lấp chỗ trống.
- [ ] Quy ước biên ngày/giờ, múi giờ và dữ kiện thiếu đã rõ.
- [ ] Lịch sử trả lời được tại ngày sự kiện, không chỉ hiện trạng hôm nay.
- [ ] Bản ghi muộn hoặc sửa sai giữ dấu vết và đúng thẩm quyền.
- [ ] Có trạng thái chưa đủ căn cứ, không ép thành kết luận không bảo hiểm.
- [ ] Bổ sung tài liệu phân biệt nhận, kiểm tra đạt và được sử dụng.
- [ ] Bản gửi trùng không tự tạo sự kiện, khoản giữ hoặc khoản trả mới.
- [ ] Nhiều hợp đồng hợp lệ không bị xóa hoặc gộp chỉ vì cùng người.
- [ ] Chọn phiên bản trước khi xét phạm vi, khấu trừ, giới hạn và số khả dụng.
- [ ] Thay đổi giữa kỳ có quy tắc sổ hạn mức và chuyển tiếp được xác định.
- [ ] Chuyển giữ thành trả không tính tiền hai lần hoặc tạo dư giả.
- [ ] Kiểm tra lại nền, thẩm quyền và số dư tại lúc ghi nếu có thay đổi đồng thời.
- [ ] Mất phản hồi có luồng đối soát; ghi/gửi/nhận/áp dụng được phân biệt.
- [ ] Màn hình và bản bàn giao nói rõ điều đã biết, điều chưa biết và việc tiếp theo.
- [ ] Bộ kiểm thử có cả hợp đồng hiện kết thúc nhưng sự kiện thuộc thời kỳ trước.

## 17. Tài liệu tham khảo và giới hạn sử dụng

Các nguồn được mở và đối chiếu ngày 17/12/2026. Mô hình trạng thái và toàn bộ ca số liệu trong bài là thiết kế học tập, không phải trích quy trình nội bộ của các tổ chức dưới đây.

1. [Văn phòng Quốc hội, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11). Đọc Điều 17–18 về nội dung hợp đồng và bằng chứng giao kết; đối chiếu phạm vi hợp đồng trước khi định nghĩa ý nghĩa pháp lý cho một nhãn hệ thống.
2. [AIA Việt Nam, Mô tả quy trình cung cấp sản phẩm, dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html). Mục 2–6 là ví dụ công khai của một doanh nghiệp về các bước yêu cầu, thẩm định, phát hành và dịch vụ. Không suy thứ tự hiệu lực chung từ cách chia mục.
3. [AIA Việt Nam, Những câu hỏi thường gặp](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/cau-hoi-thuong-gap.html). Phần khôi phục minh họa rằng tiếp nhận yêu cầu còn có bước xem xét; chỉ dùng theo phạm vi giải thích đã nêu, không chuyển điều kiện của FAQ thành điều khoản cho sản phẩm khác.
4. [Prudential Việt Nam, Câu hỏi liên quan về giải quyết quyền lợi bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/giai-quyet-quyen-loi-bao-hiem/cau-hoi-lien-quan/). Mục đã có thông báo đồng ý chi trả nhưng chưa nhận thanh toán giúp phân biệt hai mốc; không thay thế quyết định hoặc chứng cứ giao dịch của một hồ sơ cụ thể.
