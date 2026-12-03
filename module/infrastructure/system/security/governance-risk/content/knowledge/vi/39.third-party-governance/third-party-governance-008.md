# Chấm dứt quan hệ nhà cung cấp

Quan hệ với nhà cung cấp có thể kết thúc khi hợp đồng hết hạn, dịch vụ được chuyển sang đối tác khác, tổ chức tự vận hành lại, nhu cầu kinh doanh thay đổi hoặc nhà cung cấp không còn đáp ứng yêu cầu. Với dịch vụ công nghệ và an ninh thông tin, thời điểm kết thúc quan hệ thường kéo theo nhiều thay đổi đồng thời: quyền truy cập phải được thu hồi, dữ liệu cần được hoàn trả hoặc xử lý, khóa và thông tin xác thực phải được thay thế, dịch vụ cần được chuyển giao và bằng chứng phải được bảo toàn.

Nếu chỉ dừng thanh toán hoặc chấm dứt hợp đồng mà không kiểm soát các bước kỹ thuật và vận hành, nhà cung cấp cũ có thể vẫn truy cập hệ thống, dữ liệu có thể còn tồn tại ngoài phạm vi cho phép, hoặc tổ chức mất khả năng khôi phục và điều tra sự cố. Vì vậy, chấm dứt quan hệ cần được quản lý như một quy trình rủi ro có kế hoạch, người chịu trách nhiệm, tiêu chí hoàn tất và bằng chứng.

**Chấm dứt quan hệ nhà cung cấp (third-party relationship termination)** là quá trình kết thúc có kiểm soát mối quan hệ với nhà cung cấp hoặc bên thứ ba, bao gồm việc dừng dịch vụ theo thỏa thuận, chuyển giao hoạt động, xử lý dữ liệu và tài sản, thu hồi quyền truy cập, giải quyết nghĩa vụ còn lại và xác nhận các rủi ro sau chấm dứt đã được quản lý. Quy trình có thể áp dụng khi hợp đồng hết hạn, chấm dứt theo thỏa thuận, chấm dứt do vi phạm, thay đổi nhà cung cấp, sáp nhập, mất khả năng cung cấp dịch vụ hoặc kết thúc khẩn cấp.

Trong module SECURITY_GOVERNANCE_RISK, hoạt động này nối quản trị nhà cung cấp với nhận diện tài sản, đánh giá tác động, xử lý rủi ro, theo dõi kiểm soát và lưu bằng chứng. Tổ chức cần bảo đảm việc kết thúc quan hệ không tạo ra khoảng trống bảo mật, gián đoạn vượt mức chịu đựng hoặc mất khả năng chứng minh trách nhiệm.

## 1. Vì sao phải quản lý việc chấm dứt quan hệ?

Trong suốt thời gian cung cấp dịch vụ, nhà cung cấp có thể được cấp quyền truy cập hệ thống, xử lý dữ liệu, giữ bản sao, quản lý khóa, vận hành thiết bị hoặc sử dụng nhân sự và nhà thầu phụ. Những quyền và phụ thuộc này không tự biến mất khi hợp đồng kết thúc.

Các rủi ro thường gặp gồm:

- Tài khoản của nhân viên nhà cung cấp vẫn hoạt động sau ngày kết thúc.
- Khóa API, chứng thư số, token hoặc thông tin xác thực dùng chung chưa được thay thế.
- Dữ liệu khách hàng còn trong hệ thống chính, bản sao lưu, môi trường kiểm thử hoặc thiết bị của nhà cung cấp.
- Tổ chức không nhận được dữ liệu, cấu hình, tài liệu hoặc tài sản cần thiết để tiếp tục vận hành.
- Dịch vụ bị ngắt trước khi phương án thay thế sẵn sàng.
- Nhật ký và hồ sơ cần cho điều tra, kiểm toán hoặc tranh chấp bị xóa hoặc không thể truy cập.
- Nhà thầu phụ vẫn giữ quyền truy cập dù hợp đồng chính đã kết thúc.
- Nhà cung cấp không thực hiện đầy đủ nghĩa vụ chuyển giao, hỗ trợ hoặc xóa dữ liệu.
- Tổ chức mất quyền sử dụng giấy phép, khóa mã hóa, tên miền hoặc tài khoản nền tảng cần thiết.
- Chi phí, trách nhiệm, nghĩa vụ bảo mật và xử lý sự cố sau chấm dứt không được giải quyết.

Quản lý chấm dứt quan hệ giúp tổ chức:

1. Duy trì tính liên tục của dịch vụ và hoạt động trọng yếu.
2. Ngăn truy cập trái phép sau khi quan hệ kết thúc.
3. Thu hồi hoặc chuyển giao dữ liệu, tài sản và quyền kiểm soát.
4. Bảo toàn bằng chứng và đáp ứng nghĩa vụ lưu giữ phù hợp.
5. Xác nhận nhà cung cấp và nhà thầu phụ đã hoàn tất trách nhiệm.
6. Giảm phụ thuộc và rủi ro khi chuyển sang mô hình mới.
7. Đóng các hợp đồng, quyền, ngoại lệ và rủi ro còn tồn tại có căn cứ.

Việc kết thúc cần được lập kế hoạch từ khi lựa chọn và ký hợp đồng. Nếu điều khoản về quyền chuyển dữ liệu, hỗ trợ chuyển đổi, xóa dữ liệu và quyền kiểm tra không được thỏa thuận từ đầu, tổ chức có thể gặp khó khăn khi muốn rời nhà cung cấp.

## 2. Phân biệt các hình thức kết thúc quan hệ

Không phải mọi trường hợp kết thúc đều giống nhau. Lý do và điều kiện chấm dứt ảnh hưởng đến thời gian chuẩn bị, quyền truy cập, mức độ phối hợp và phương án liên tục.

| Hình thức | Đặc điểm | Ví dụ |
|---|---|---|
| Hết hạn hợp đồng | Hợp đồng kết thúc vào ngày đã thỏa thuận, không gia hạn | Hết thời hạn thuê dịch vụ lưu trữ |
| Chấm dứt theo thỏa thuận | Hai bên thống nhất ngày và kế hoạch kết thúc | Chuyển dịch vụ sang nhà cung cấp khác |
| Chấm dứt theo quyền hợp đồng | Một bên thực hiện quyền chấm dứt theo điều khoản đã ký | Vi phạm SLA hoặc nghĩa vụ bảo mật theo điều kiện hợp đồng |
| Chấm dứt do vi phạm nghiêm trọng | Cần giảm thiểu rủi ro và có thể phải dừng quyền truy cập nhanh | Nhà cung cấp sử dụng dữ liệu sai mục đích |
| Chấm dứt khẩn cấp | Có nguy cơ tức thời đối với dữ liệu, hệ thống hoặc hoạt động | Tài khoản nhà cung cấp bị xâm nhập |
| Chuyển đổi hoặc thay thế | Dịch vụ tiếp tục nhưng chuyển sang đối tác hoặc mô hình khác | Chuyển từ dịch vụ quản lý sang đội nội bộ |
| Ngừng dịch vụ hoặc giải thể nhà cung cấp | Nhà cung cấp không còn khả năng cung cấp dịch vụ | Nhà cung cấp mất khả năng thanh toán hoặc ngừng hoạt động |
| Tái cấu trúc quan hệ | Dịch vụ, pháp nhân, hợp đồng hoặc trách nhiệm được chuyển đổi | Sáp nhập, chuyển nhượng hoặc thay đổi đơn vị cung cấp |

Trong chấm dứt có kế hoạch, hai bên có thể phối hợp chuyển giao theo lịch. Trong chấm dứt khẩn cấp, tổ chức có thể cần cô lập quyền truy cập và bảo vệ tài sản ngay, sau đó mới hoàn thiện các bước hợp đồng và bàn giao. Quy trình cần quy định các nhánh xử lý phù hợp, tránh áp dụng lịch chuyển đổi thông thường cho tình huống có dấu hiệu xâm phạm.

## 3. Chấm dứt quan hệ cần được chuẩn bị từ đầu

Chiến lược thoát khỏi nhà cung cấp (exit strategy) nên được xem xét trong giai đoạn thẩm định và ký hợp đồng, đặc biệt với dịch vụ trọng yếu, xử lý dữ liệu nhạy cảm hoặc tạo phụ thuộc lớn.

Các nội dung cần được thỏa thuận hoặc làm rõ:

- Quyền chấm dứt, điều kiện chấm dứt và thời hạn thông báo.
- Quyền nhận lại dữ liệu ở định dạng có thể sử dụng.
- Trách nhiệm hỗ trợ chuyển đổi và mức phí liên quan.
- Thời gian duy trì dịch vụ trong giai đoạn chuyển tiếp.
- Nghĩa vụ bảo mật tiếp tục có hiệu lực sau chấm dứt.
- Cách hoàn trả, xóa hoặc tiêu hủy dữ liệu và bản sao.
- Thời hạn lưu giữ hồ sơ, nhật ký hoặc dữ liệu cần bảo toàn.
- Cơ chế thu hồi tài khoản, khóa, chứng thư và quyền truy cập.
- Quyền kiểm tra hoặc yêu cầu bằng chứng về việc hoàn tất.
- Trách nhiệm với nhà thầu phụ và bên xử lý tiếp theo.
- Quy trình xử lý sự cố đang mở tại thời điểm chấm dứt.
- Quyền sở hữu và chuyển giao cấu hình, tài liệu, mã nguồn hoặc tài sản theo hợp đồng.
- Cơ chế giải quyết tranh chấp và nghĩa vụ còn tồn tại.

Không nên giả định một điều khoản chung như “nhà cung cấp phải hỗ trợ chuyển đổi hợp lý” đã đủ. Cần làm rõ phạm vi hỗ trợ, thời gian, đầu ra, định dạng, trách nhiệm, mức phí và cách xác nhận hoàn thành.

Với nhà cung cấp trọng yếu, tổ chức nên kiểm tra khả năng thoát ngay từ giai đoạn thiết kế: dữ liệu có xuất được không, có thể vận hành song song không, ai nắm khóa và cấu hình, dịch vụ có phụ thuộc giấy phép hoặc công nghệ độc quyền không, và tổ chức có phương án dự phòng hay không.

## 4. Khi nào cần kích hoạt quy trình chấm dứt?

Quy trình cần được kích hoạt khi có quyết định hoặc sự kiện cho thấy quan hệ có thể kết thúc. Một số tín hiệu:

- Hợp đồng sắp hết hạn và tổ chức quyết định không gia hạn.
- Tổ chức lựa chọn nhà cung cấp khác hoặc tự vận hành.
- Dịch vụ không còn đáp ứng nhu cầu kinh doanh.
- Vi phạm hợp đồng, SLA hoặc yêu cầu bảo mật.
- Nhà cung cấp không khắc phục phát hiện nghiêm trọng.
- Thay đổi chiến lược, sáp nhập hoặc tái cấu trúc.
- Nhà cung cấp mất khả năng tài chính hoặc vận hành.
- Sự cố an ninh làm mất niềm tin hoặc tạo nguy cơ tiếp tục sử dụng dịch vụ.
- Cơ quan có thẩm quyền hoặc quyết định quản lý yêu cầu dừng một hoạt động.
- Dữ liệu hoặc hoạt động được chuyển sang phạm vi pháp nhân khác.

Khi nhận tín hiệu, cần phân biệt quyết định chấm dứt đã được phê duyệt với thông tin đang được xem xét. Không nên tự ý thông báo hoặc dừng dịch vụ khi chưa xác định thẩm quyền, trừ khi quy trình ứng phó khẩn cấp cho phép hành động bảo vệ tức thời.

Một hồ sơ khởi tạo nên ghi rõ lý do, người đề xuất, người quyết định, hợp đồng liên quan, dịch vụ và tài sản bị ảnh hưởng, ngày dự kiến, mức độ khẩn cấp và các phụ thuộc cần xử lý.

## 5. Đánh giá tác động trước khi chấm dứt

Trước khi quyết định thời điểm và cách thức kết thúc, tổ chức cần hiểu dịch vụ đang hỗ trợ hoạt động nào và hậu quả nếu dừng hoặc chuyển đổi.

Đánh giá tác động nên xem xét:

| Khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Hoạt động kinh doanh | Quy trình nào phụ thuộc vào dịch vụ? |
| Tính sẵn sàng | Dịch vụ có thể gián đoạn tối đa bao lâu? |
| Dữ liệu | Loại dữ liệu nào được xử lý, lưu trữ hoặc sao chép? |
| Bảo mật | Quyền truy cập và bí mật nào cần thu hồi hoặc thay thế? |
| Tính toàn vẹn | Dữ liệu, cấu hình và giao dịch có thể được chuyển chính xác không? |
| Pháp lý/hợp đồng | Nghĩa vụ nào tiếp tục sau ngày chấm dứt? |
| Nhà thầu phụ | Có bên nào khác tham gia cung cấp hoặc xử lý dữ liệu không? |
| Kỹ thuật | Có phụ thuộc API, khóa, chứng thư, tên miền, giấy phép hoặc định dạng độc quyền không? |
| Nhân sự | Có tri thức hoặc công việc nào chỉ nhà cung cấp đang nắm giữ? |
| Tài chính | Có phí kết thúc, chi phí chuyển đổi hoặc khoản thanh toán còn lại không? |
| Bằng chứng | Hồ sơ nào cần giữ để kiểm toán, điều tra hoặc giải quyết tranh chấp? |

Kết quả đánh giá cần xác định rủi ro trong giai đoạn chuyển tiếp, rủi ro sau khi chấm dứt, biện pháp giảm thiểu và người có thẩm quyền chấp nhận phần rủi ro còn lại.

Với dịch vụ trọng yếu, cần xem xét phân tích tác động kinh doanh (BIA), kế hoạch liên tục hoạt động và kế hoạch khôi phục thảm họa. Không nên dừng dịch vụ chỉ vì hợp đồng đã hết ngày nếu hoạt động thay thế chưa sẵn sàng và việc tiếp tục sử dụng có thể được xử lý hợp lệ trong giai đoạn chuyển tiếp. Ngược lại, không được kéo dài quyền truy cập của nhà cung cấp khi điều kiện bảo mật đã không còn được đáp ứng.

## 6. Lập kế hoạch chấm dứt và chuyển tiếp

Kế hoạch chấm dứt cần chuyển quyết định thành các đầu việc có chủ sở hữu, thời hạn, phụ thuộc và tiêu chí hoàn tất. Với dịch vụ phức tạp, nên có kế hoạch chuyển tiếp riêng.

Một kế hoạch tối thiểu gồm:

1. Mục tiêu và lý do chấm dứt.
2. Phạm vi hợp đồng, dịch vụ, pháp nhân và nhà thầu phụ.
3. Ngày thông báo, ngày chuyển tiếp và ngày kết thúc.
4. Dịch vụ thay thế hoặc phương án vận hành sau chấm dứt.
5. Kế hoạch chuyển dữ liệu, cấu hình và tài liệu.
6. Kế hoạch thu hồi quyền truy cập và bí mật.
7. Kế hoạch hoàn trả, lưu giữ và xóa dữ liệu.
8. Kế hoạch bảo toàn nhật ký và bằng chứng.
9. Kế hoạch xử lý thiết bị, tài sản và giấy phép.
10. Trách nhiệm của hai bên và cơ chế phối hợp.
11. Rủi ro, biện pháp tạm thời và phương án dự phòng.
12. Tiêu chí nghiệm thu và đóng quan hệ.
13. Cơ chế xử lý phát sinh, tranh chấp hoặc chậm tiến độ.

### Lịch tham khảo cho chấm dứt có kế hoạch

| Mốc | Công việc chính | Kết quả cần có |
|---|---|---|
| T-90 đến T-60 | Quyết định hướng đi, rà soát hợp đồng, đánh giá tác động và phụ thuộc | Phạm vi, chiến lược thoát và chủ sở hữu |
| T-60 đến T-30 | Lập kế hoạch chuyển đổi, chuẩn bị môi trường thay thế, kiểm tra khả năng xuất dữ liệu | Kế hoạch được phê duyệt và kiểm thử chuyển đổi |
| T-30 đến T-7 | Chuyển dữ liệu, cấu hình, tài liệu; chạy song song nếu cần | Kết quả đối chiếu và sẵn sàng vận hành |
| T-7 đến T0 | Chuyển dịch vụ, xác nhận hoạt động, thu hẹp quyền truy cập | Nghiệm thu chuyển tiếp và lịch thu hồi |
| T0 | Kết thúc dịch vụ theo quyết định, thu hồi quyền và xác nhận trạng thái | Biên bản kết thúc và bằng chứng truy cập |
| T+1 đến T+30 | Xác minh xóa/hoàn trả, xử lý nghĩa vụ còn lại và đóng hồ sơ | Chứng nhận, biên bản và danh mục vấn đề còn mở |

Các mốc chỉ là ví dụ. Thời gian thực tế phụ thuộc độ phức tạp, nghĩa vụ, thời hạn hợp đồng và mức độ trọng yếu. Với chấm dứt khẩn cấp, cần dùng quy trình rút gọn ưu tiên bảo vệ tài sản và duy trì hoạt động thiết yếu.

## 7. Vai trò và trách nhiệm

Chấm dứt quan hệ nhà cung cấp liên quan nhiều đơn vị. Cần có một người điều phối tổng thể và chủ sở hữu riêng cho từng đầu việc.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu quan hệ nhà cung cấp | Khởi tạo quy trình, điều phối hai bên và theo dõi nghĩa vụ hợp đồng |
| Chủ sở hữu dịch vụ/nghiệp vụ | Xác nhận nhu cầu, phương án thay thế, tiêu chí vận hành và nghiệm thu |
| Chủ sở hữu rủi ro | Đánh giá tác động và rủi ro còn lại, đề xuất xử lý theo thẩm quyền |
| Chủ sở hữu tài sản/dữ liệu | Xác nhận phạm vi dữ liệu, phân loại, quyền sở hữu và yêu cầu hoàn trả/xóa |
| An ninh thông tin | Xác định quyền cần thu hồi, bí mật cần thay thế và kiểm soát bảo mật sau chuyển đổi |
| CNTT/vận hành | Chuyển giao hệ thống, cấu hình, tích hợp, tài khoản và thiết bị |
| Pháp chế | Rà soát quyền chấm dứt, nghĩa vụ còn lại, tranh chấp và điều khoản liên quan |
| Mua sắm/quản lý hợp đồng | Xử lý thông báo, nghiệm thu, phí, tài sản và nghĩa vụ thương mại |
| GRC/tuân thủ | Theo dõi nghĩa vụ, ngoại lệ, bằng chứng và báo cáo |
| Nhân sự | Xử lý nhân sự nhà cung cấp hoặc nhân sự nội bộ chuyển giao theo phạm vi |
| Nhà cung cấp | Thực hiện chuyển giao, hoàn trả/xóa dữ liệu, thu hồi quyền và cung cấp bằng chứng |
| Nhà thầu phụ | Hoàn tất nghĩa vụ liên quan thông qua nhà cung cấp chính hoặc theo thỏa thuận áp dụng |
| Lãnh đạo có thẩm quyền | Phê duyệt chấm dứt, nguồn lực, rủi ro trọng yếu và quyết định ngoại lệ |

### RACI minh họa

| Hoạt động | Vendor owner | Business owner | Security/IT | Legal/Procurement | GRC | Nhà cung cấp |
|---|---|---|---|---|---|---|
| Khởi tạo và điều phối | A/R | C | C | C | I | I |
| Đánh giá tác động | C | A/R | R | C | C | C |
| Rà soát điều khoản | C | I | C | A/R | C | C |
| Chuyển dữ liệu và dịch vụ | C | A | R | C | I | R |
| Thu hồi quyền và bí mật | C | I | A/R | I | C | R |
| Hoàn trả/xóa dữ liệu | A | C | R | C | C | R |
| Xác minh bằng chứng | C | C | R | C | A/R hoặc vai trò bảo đảm được giao | C |
| Đóng hợp đồng và hồ sơ | A/R | C | C | R | C | C |

RACI cần được điều chỉnh theo phân quyền thực tế. Với mỗi đầu việc, cần có một vai trò chịu trách nhiệm giải trình rõ ràng. Việc nhà cung cấp trực tiếp thực hiện thao tác không làm mất trách nhiệm giám sát của tổ chức đối với tài sản và nghĩa vụ của mình.

## 8. Quản lý dữ liệu khi chấm dứt

Dữ liệu thường là tài sản nhạy cảm nhất trong quan hệ với nhà cung cấp. Tổ chức cần biết dữ liệu nào đã được chia sẻ, nơi nào đang lưu, ai có thể truy cập và cách xử lý khi dịch vụ kết thúc.

### 8.1. Lập danh mục dữ liệu

Danh mục cần bao gồm:

- Dữ liệu chính trong dịch vụ.
- Bản sao, bản sao lưu và bản sao lưu trữ.
- Dữ liệu trong môi trường kiểm thử hoặc phát triển.
- Nhật ký, bản ghi truy cập và dữ liệu giám sát.
- Tệp xuất, báo cáo và tài liệu hỗ trợ.
- Dữ liệu được nhà thầu phụ xử lý.
- Thông tin xác thực, khóa hoặc bí mật gắn với dữ liệu.
- Dữ liệu do nhà cung cấp tạo ra nhưng tổ chức cần nhận lại theo hợp đồng.

Cần phân loại theo chủ sở hữu, mức độ nhạy cảm, mục đích, vị trí, thời hạn lưu giữ và căn cứ xử lý. Không nên chỉ dựa vào danh sách cơ sở dữ liệu chính vì dữ liệu có thể tồn tại ở nhiều hệ thống phụ.

### 8.2. Chọn phương án xử lý dữ liệu

Tùy nghĩa vụ và thỏa thuận, dữ liệu có thể được:

- **Hoàn trả:** chuyển cho tổ chức hoặc nhà cung cấp kế tiếp.
- **Xuất và chuyển đổi:** chuyển sang định dạng có thể nhập vào hệ thống mới.
- **Xóa:** loại bỏ dữ liệu khỏi môi trường theo quy trình được thỏa thuận.
- **Tiêu hủy:** xử lý phương tiện hoặc bản lưu theo phương thức phù hợp.
- **Lưu giữ hạn chế:** giữ lại phần dữ liệu có căn cứ và thời hạn phù hợp.
- **Bảo toàn:** tạm giữ dữ liệu liên quan đến điều tra, tranh chấp hoặc nghĩa vụ khác theo quyết định có thẩm quyền.

Một loại dữ liệu có thể cần nhiều cách xử lý. Ví dụ, dữ liệu vận hành có thể được chuyển sang hệ thống mới, một số hồ sơ cần lưu theo nghĩa vụ, còn bản sao tạm không còn căn cứ cần được xóa.

### 8.3. Xác nhận việc hoàn trả và xóa

Cần thống nhất:

- Phạm vi dữ liệu và bản sao được xử lý.
- Định dạng, mã hóa và phương thức truyền.
- Người nhận và cách xác nhận dữ liệu đầy đủ.
- Thời hạn hoàn trả hoặc xóa.
- Cách xử lý bản sao lưu và bản sao không thể xóa ngay theo kiến trúc.
- Cơ chế xóa khi bản sao lưu hết chu kỳ lưu giữ.
- Bằng chứng và chứng nhận hoàn tất.
- Quyền kiểm tra hoặc yêu cầu làm rõ.

Không nên chấp nhận một xác nhận chung chung rằng “mọi dữ liệu đã xóa” nếu hợp đồng hoặc mức rủi ro yêu cầu chi tiết hơn. Bằng chứng nên nêu phạm vi, hệ thống, ngày thực hiện, phương thức, ngoại lệ và người xác nhận.

## 9. Xử lý dữ liệu cần lưu giữ hoặc bảo toàn

Chấm dứt hợp đồng không tự động làm mất hiệu lực mọi nghĩa vụ lưu giữ. Một số hồ sơ có thể cần được bảo toàn theo hợp đồng, quy định, yêu cầu kiểm toán, điều tra hoặc tranh chấp. Cần xác minh căn cứ, phạm vi và thời hạn trước khi quyết định.

Quy trình nên:

1. Xác định loại hồ sơ và chủ sở hữu.
2. Xác minh căn cứ và thời hạn lưu giữ.
3. Tách dữ liệu cần lưu khỏi dữ liệu không còn cần thiết.
4. Hạn chế quyền truy cập và mục đích sử dụng.
5. Xác định ai chịu trách nhiệm sau khi dịch vụ kết thúc.
6. Bảo đảm dữ liệu vẫn có thể truy xuất khi cần.
7. Đặt ngày hoặc điều kiện rà soát lại.
8. Xóa hoặc xử lý khi căn cứ lưu giữ kết thúc.

Nếu có yêu cầu bảo toàn bằng chứng (legal hold hoặc điều tra nội bộ), cần phối hợp với pháp chế, kiểm toán hoặc nhóm ứng phó sự cố có thẩm quyền. Không nên tự ý xóa dữ liệu liên quan đến sự cố hoặc tranh chấp. Ngược lại, không nên giữ toàn bộ dữ liệu vô thời hạn chỉ vì chưa rõ phải xử lý thế nào.

Với bản sao lưu bất biến hoặc bản sao được lưu theo chu kỳ, có thể cần cơ chế hạn chế truy cập, không khôi phục vào môi trường đang hoạt động trừ khi cần thiết và xóa theo chu kỳ đã được xác minh. Cách xử lý phải phù hợp kiến trúc, thỏa thuận và nghĩa vụ áp dụng.

## 10. Thu hồi quyền truy cập, tài khoản và bí mật

Thu hồi quyền là một phần trọng yếu của offboarding. Cần xác định mọi con đường nhà cung cấp có thể tiếp cận tài sản, không chỉ tài khoản người dùng thông thường.

Danh mục cần xem xét:

| Loại quyền hoặc bí mật | Ví dụ | Hành động |
|---|---|---|
| Tài khoản người dùng | Tài khoản nhân viên nhà cung cấp | Vô hiệu hóa hoặc thu hồi theo lịch và điều kiện |
| Tài khoản đặc quyền | Tài khoản quản trị, root hoặc domain admin | Thu hồi, kiểm tra phiên hoạt động và xác minh quyền còn lại |
| Tài khoản dịch vụ | Tài khoản chạy tích hợp hoặc tác vụ tự động | Xác định phụ thuộc, thay chủ sở hữu hoặc vô hiệu hóa |
| API key/token | Khóa truy cập API, token tích hợp | Thu hồi hoặc xoay vòng |
| Chứng thư số | TLS, client certificate, signing certificate | Thu hồi, thay thế hoặc cập nhật trust |
| Khóa mã hóa | Khóa do nhà cung cấp quản lý hoặc có quyền sử dụng | Chuyển quyền kiểm soát hoặc xoay vòng theo kế hoạch |
| VPN và kết nối mạng | VPN, allowlist, peering hoặc kết nối riêng | Gỡ bỏ hoặc giới hạn theo kiến trúc mới |
| Công cụ hỗ trợ từ xa | Remote support, bastion, RMM | Thu hồi phiên, tài khoản, agent và quyền |
| Tài khoản nền tảng | Cloud console, SaaS admin, portal quản trị | Xóa quyền, chuyển quyền sở hữu và kiểm tra audit log |
| Thiết bị xác thực | Token phần cứng, thiết bị MFA | Thu hồi hoặc thu hồi liên kết thiết bị |

Cần phối hợp với chủ sở hữu dịch vụ để tránh vô hiệu hóa tài khoản đang cần cho chuyển giao hoặc vận hành song song. Nếu cần duy trì quyền trong giai đoạn chuyển tiếp, hãy giới hạn phạm vi, thời gian, nguồn truy cập, giám sát và người phê duyệt. Đến thời điểm kết thúc, phải có bước xác minh độc lập rằng quyền đã được thu hồi.

### Xoay vòng bí mật

Nếu nhà cung cấp từng biết hoặc quản lý bí mật dùng chung, việc thu hồi tài khoản của họ có thể chưa đủ. Cần xem xét thay khóa API, mật khẩu dùng chung, khóa mã hóa, chứng thư, mật khẩu thiết bị, token CI/CD và thông tin xác thực tích hợp. Việc xoay vòng phải được kiểm thử để tránh làm gián đoạn hệ thống hoặc khiến tổ chức mất khả năng giải mã dữ liệu cần thiết.

## 11. Chuyển giao dịch vụ và bảo đảm liên tục hoạt động

Khi dịch vụ có vai trò trọng yếu, chấm dứt phải được phối hợp với kế hoạch chuyển đổi. Mục tiêu là bảo đảm tổ chức tiếp tục cung cấp dịch vụ trong giới hạn gián đoạn đã chấp nhận.

Các công việc thường gồm:

- Xác định dịch vụ và quy trình phụ thuộc.
- Chuẩn bị nhà cung cấp mới hoặc năng lực nội bộ.
- Chuyển dữ liệu và xác minh tính đầy đủ, toàn vẹn.
- Chuyển cấu hình, tài liệu, runbook và sơ đồ kiến trúc.
- Chuyển quyền sở hữu tên miền, tài khoản, giấy phép và chứng thư.
- Thiết lập kết nối và giám sát ở môi trường mới.
- Kiểm thử chức năng, bảo mật, hiệu năng và khả năng khôi phục.
- Chạy song song nếu phù hợp.
- Xác định tiêu chí chuyển đổi và quay lui.
- Nghiệm thu bởi chủ sở hữu nghiệp vụ.

### Kiểm soát chuyển đổi

Trước khi chuyển chính thức, cần xác nhận:

1. Dữ liệu đã được chuyển và đối chiếu.
2. Tài khoản và quyền mới được cấp đúng phạm vi.
3. Giám sát và cảnh báo hoạt động.
4. Sao lưu và khôi phục đáp ứng mục tiêu.
5. Tích hợp và luồng dữ liệu đã được kiểm tra.
6. Người vận hành được đào tạo và có tài liệu.
7. Phương án quay lui hoặc dự phòng khả thi.
8. Chủ sở hữu nghiệp vụ chấp nhận kết quả.

Không nên đóng dịch vụ cũ chỉ vì dịch vụ mới đã được cài đặt. Cần xác nhận dịch vụ mới hoạt động ổn định và các nghĩa vụ chuyển giao đã hoàn thành.

## 12. Chuyển giao tri thức, tài liệu và tài sản

Nhà cung cấp có thể nắm giữ tri thức vận hành quan trọng. Nếu không chuyển giao, tổ chức có thể phụ thuộc vào nhân sự cũ ngay cả sau khi hợp đồng kết thúc.

Tài liệu cần xem xét:

- Kiến trúc và sơ đồ luồng dữ liệu.
- Cấu hình, tham số và baseline.
- Runbook, playbook và quy trình xử lý sự cố.
- Danh sách tài khoản, vai trò và tài khoản dịch vụ.
- Danh mục tích hợp, API và phụ thuộc.
- Kế hoạch sao lưu, khôi phục và kiểm thử.
- Lịch bảo trì, bản vá và thay đổi.
- Hồ sơ lỗi, sự cố, vấn đề chưa đóng và ngoại lệ.
- Tài liệu giấy phép, hợp đồng và hỗ trợ.
- Hướng dẫn vận hành, đào tạo và liên hệ khẩn cấp.

Tài sản vật lý hoặc phương tiện lưu trữ có thể gồm máy chủ, thiết bị mạng, thiết bị xác thực, máy tính, thẻ ra vào, thiết bị lưu trữ và bản sao tài liệu. Cần lập danh mục, xác nhận quyền sở hữu, tình trạng, người nhận và bằng chứng hoàn trả hoặc tiêu hủy.

Với tài sản kỹ thuật số, cần xác định ai sở hữu tenant, subscription, repository, pipeline, tài khoản quản trị, tên miền, chứng thư và giấy phép. Không nên để tài khoản nền tảng quan trọng đứng tên email cá nhân của nhân viên nhà cung cấp mà không có cơ chế chuyển quyền hợp lệ.

## 13. Quản lý nhà thầu phụ và chuỗi cung ứng

Nhà cung cấp chính có thể sử dụng nhà thầu phụ để lưu trữ, hỗ trợ, giám sát hoặc xử lý dữ liệu. Chấm dứt hợp đồng chính cần bao quát cả các phụ thuộc này.

Cần xác định:

- Danh sách nhà thầu phụ có tham gia dịch vụ.
- Dữ liệu và hệ thống mỗi bên đã tiếp cận.
- Quyền truy cập trực tiếp hoặc gián tiếp.
- Nghĩa vụ xóa, hoàn trả và bảo mật.
- Tài khoản, khóa và kết nối cần thu hồi.
- Bằng chứng từ nhà thầu phụ và cách nhà cung cấp chính xác nhận.
- Dịch vụ nào cần chuyển tiếp hoặc ngừng riêng.
- Nghĩa vụ còn hiệu lực sau khi nhà cung cấp chính chấm dứt.

Không nên chỉ nhận xác nhận từ nhà cung cấp chính mà không biết họ đã thu hồi quyền và xử lý dữ liệu của nhà thầu phụ như thế nào. Mức độ bằng chứng cần tương xứng với dữ liệu, quyền truy cập và mức độ trọng yếu của bên phụ.

Nếu nhà cung cấp không thể cung cấp danh sách đầy đủ hoặc bằng chứng, cần ghi nhận giới hạn, đánh giá rủi ro và chuyển cấp. Điều khoản hợp đồng nên yêu cầu nhà cung cấp chịu trách nhiệm quản lý nhà thầu phụ và cung cấp thông tin khi kết thúc.

## 14. Xử lý sự cố và chấm dứt khẩn cấp

Khi chấm dứt do sự cố hoặc nghi ngờ xâm phạm, ưu tiên là bảo vệ tài sản, hạn chế truy cập và duy trì khả năng điều tra. Không nên áp dụng máy móc quy trình chuyển giao thông thường nếu việc tiếp tục quyền truy cập tạo nguy cơ.

Các hành động có thể cần xem xét theo quy trình ứng phó:

1. Xác minh sự kiện và người có thẩm quyền quyết định.
2. Cô lập hoặc giới hạn kết nối có nguy cơ.
3. Thu hồi quyền truy cập bị nghi ngờ hoặc không còn cần thiết.
4. Xoay vòng bí mật có nguy cơ bị lộ.
5. Bảo toàn nhật ký, bản ghi và bằng chứng liên quan.
6. Duy trì dịch vụ bằng phương án dự phòng nếu có thể.
7. Phối hợp pháp chế, an ninh thông tin, chủ sở hữu dịch vụ và lãnh đạo.
8. Đánh giá nghĩa vụ thông báo với khách hàng, đối tác hoặc cơ quan có thẩm quyền.
9. Ghi nhận quyết định, thời điểm và hành động.
10. Xác minh trạng thái sau khi cô lập và tiếp tục theo dõi rủi ro.

Nếu cần giữ một tài khoản hoặc kênh hỗ trợ trong thời gian điều tra, quyền phải được phê duyệt riêng, giới hạn thời gian và giám sát chặt. Không nên để nhà cung cấp cũ tiếp tục truy cập chỉ vì chưa hoàn thành thủ tục thanh toán hoặc hợp đồng.

Việc chấm dứt quan hệ không thay thế quy trình ứng phó sự cố. Hai hoạt động cần phối hợp, với người chỉ huy và thẩm quyền được xác định theo kế hoạch nội bộ.

## 15. Nghĩa vụ tiếp tục sau ngày chấm dứt

Một số nghĩa vụ không kết thúc cùng hợp đồng. Cần rà soát điều khoản và nguồn yêu cầu để xác định phần nào còn hiệu lực.

Ví dụ:

- Bảo mật thông tin và không sử dụng dữ liệu ngoài mục đích.
- Hoàn trả, xóa hoặc bảo toàn dữ liệu.
- Hỗ trợ chuyển đổi và khắc phục lỗi tồn đọng.
- Cung cấp hồ sơ, nhật ký hoặc bằng chứng theo yêu cầu hợp lệ.
- Hợp tác điều tra sự cố xảy ra trong thời gian cung cấp dịch vụ.
- Bảo vệ thông tin bí mật và tài sản trí tuệ.
- Giải quyết khiếu nại, tranh chấp, bảo hành hoặc trách nhiệm bồi thường theo thỏa thuận.
- Duy trì hồ sơ tài chính, giao dịch hoặc dịch vụ trong phạm vi cần thiết.
- Hỗ trợ kiểm toán hoặc xác minh theo điều khoản còn hiệu lực.

Cần lập danh sách nghĩa vụ sau chấm dứt, người chịu trách nhiệm, thời hạn và bằng chứng. Nếu nhà cung cấp vẫn phải hỗ trợ một số hoạt động sau ngày kết thúc, quyền truy cập và cách thức cung cấp hỗ trợ phải được quy định riêng, có giới hạn và được theo dõi.

## 16. Xác minh hoàn tất và tiêu chí đóng quan hệ

Không nên đóng hồ sơ chỉ vì đã đến ngày hết hạn hoặc đã gửi thông báo chấm dứt. Cần có tiêu chí rõ cho từng nhóm công việc.

| Nhóm | Tiêu chí xác minh | Bằng chứng |
|---|---|---|
| Hợp đồng | Quyền chấm dứt, thông báo và nghĩa vụ thương mại được xử lý | Thông báo, biên bản và xác nhận hợp đồng |
| Dịch vụ | Dịch vụ đã dừng hoặc chuyển giao theo kế hoạch | Biên bản nghiệm thu, kết quả vận hành |
| Dữ liệu | Dữ liệu đã được hoàn trả, xóa hoặc giữ lại theo căn cứ | Báo cáo xuất, chứng nhận xóa, danh mục lưu giữ |
| Truy cập | Tài khoản, phiên, token, khóa và kết nối đã được xử lý | Báo cáo thu hồi, danh sách đối chiếu và nhật ký |
| Tài sản | Thiết bị, phương tiện và tài khoản thuộc sở hữu tổ chức đã được thu hồi/chuyển giao | Biên bản bàn giao, danh mục tài sản |
| Nhà thầu phụ | Quyền và dữ liệu ở các bên phụ đã được xử lý | Danh sách và xác nhận phù hợp |
| Bằng chứng | Hồ sơ cần lưu đã được bảo toàn và có thể truy xuất | Danh mục hồ sơ, vị trí lưu và quyền truy cập |
| Nghĩa vụ còn lại | Có chủ sở hữu, thời hạn và cơ chế theo dõi | Danh sách nghĩa vụ sau chấm dứt |
| Rủi ro | Rủi ro còn lại được đánh giá và xử lý theo thẩm quyền | Risk register, quyết định và hành động |
| Tài chính | Phí, tài sản, hóa đơn và nghĩa vụ còn lại được đối chiếu | Biên bản đối soát và phê duyệt |

### Điều kiện đóng

Một quan hệ có thể được xem là đóng khi:

- Dịch vụ đã dừng hoặc được chuyển giao và nghiệm thu.
- Dữ liệu đã được xử lý theo quyết định và nghĩa vụ.
- Quyền truy cập, bí mật và kết nối đã được thu hồi hoặc thay thế.
- Tài sản và tài liệu cần thiết đã được bàn giao.
- Bằng chứng và hồ sơ cần lưu đã được bảo toàn.
- Nghĩa vụ sau chấm dứt đã có người chịu trách nhiệm.
- Vấn đề và rủi ro còn lại đã được ghi nhận, chuyển cấp hoặc chấp nhận đúng thẩm quyền.
- Chủ sở hữu phù hợp xác nhận hoàn tất.

Nếu một hạng mục chưa thể hoàn thành, không nên che khuất bằng cách đánh dấu toàn bộ quan hệ đã đóng. Có thể ghi trạng thái “đóng dịch vụ, còn nghĩa vụ hậu chấm dứt” hoặc trạng thái tương đương và tiếp tục theo dõi phần việc còn lại.

## 17. Bằng chứng và hồ sơ chấm dứt

Hồ sơ cần cho phép người khác tái dựng quá trình và xác nhận các bước đã được thực hiện.

Danh mục bằng chứng có thể gồm:

- Quyết định chấm dứt và căn cứ.
- Hợp đồng, phụ lục, thông báo và sửa đổi.
- Đánh giá tác động và kế hoạch thoát.
- Kế hoạch chuyển giao và kết quả nghiệm thu.
- Danh mục dữ liệu, báo cáo xuất và đối chiếu.
- Chứng nhận xóa hoặc biên bản xử lý dữ liệu.
- Danh sách tài khoản, khóa, token, chứng thư và kết quả thu hồi.
- Nhật ký truy cập trước và sau ngày chấm dứt.
- Biên bản bàn giao thiết bị, tài liệu và giấy phép.
- Xác nhận về nhà thầu phụ.
- Danh sách nghĩa vụ còn hiệu lực và người phụ trách.
- Hồ sơ sự cố, phát hiện, ngoại lệ và quyết định liên quan.
- Đánh giá rủi ro còn lại và phê duyệt.
- Biên bản đối soát thương mại.
- Bài học kinh nghiệm và cập nhật hồ sơ nhà cung cấp.

Bằng chứng cần có nguồn, ngày, người tạo hoặc xác nhận, phạm vi và vị trí lưu. Cần bảo vệ hồ sơ phù hợp vì chúng có thể chứa thông tin về kiến trúc, điểm yếu, dữ liệu khách hàng và quyền truy cập.

Không nên lưu mọi dữ liệu nhà cung cấp đã từng tạo ra mà không có mục đích. Hồ sơ cần được phân loại và giữ theo chính sách lưu trữ, nghĩa vụ và yêu cầu bảo toàn đã xác minh.

## 18. Theo dõi rủi ro và chỉ số chấm dứt

Chỉ số giúp quản lý tiến độ và nhận diện điểm nghẽn. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ đầu việc chấm dứt hoàn thành đúng hạn | Đo tiến độ thực hiện kế hoạch |
| Tỷ lệ tài khoản nhà cung cấp được thu hồi đúng hạn | Theo dõi rủi ro truy cập sau chấm dứt |
| Tỷ lệ dữ liệu có trạng thái xử lý được xác nhận | Đo mức độ hoàn tất hoàn trả/xóa/lưu giữ |
| Số bí mật hoặc chứng thư chưa được xoay vòng/thu hồi | Theo dõi quyền truy cập kỹ thuật còn tồn tại |
| Số nhà thầu phụ chưa có xác nhận | Theo dõi khoảng trống trong chuỗi cung ứng |
| Số vấn đề chuyển đổi chưa đóng | Theo dõi mức độ sẵn sàng vận hành |
| Số nghĩa vụ sau chấm dứt chưa có chủ sở hữu | Phát hiện khoảng trống trách nhiệm |
| Số sự cố hoặc sai lệch trong giai đoạn chuyển tiếp | Theo dõi rủi ro phát sinh |
| Tỷ lệ hồ sơ có bằng chứng nghiệm thu đầy đủ | Đo chất lượng hồ sơ |
| Thời gian từ quyết định đến đóng quan hệ | Theo dõi hiệu quả quy trình |

Không nên chỉ dùng tỷ lệ hoàn thành tổng thể. Một tài khoản quản trị chưa thu hồi hoặc một bản dữ liệu nhạy cảm chưa được xử lý có thể quan trọng hơn nhiều đầu việc hành chính đã hoàn thành.

Báo cáo cần nêu riêng các mục có rủi ro cao, đầu việc quá hạn, phụ thuộc chưa được giải quyết và quyết định cần lãnh đạo hỗ trợ.

## 19. Ví dụ thực hành: Chấm dứt dịch vụ quản lý hạ tầng đám mây

Một doanh nghiệp sử dụng nhà cung cấp bên ngoài để quản lý hạ tầng đám mây. Nhà cung cấp có quyền quản trị một số tài khoản, hỗ trợ triển khai, giám sát và sao lưu. Doanh nghiệp quyết định chuyển dịch vụ sang đội vận hành nội bộ và nhà cung cấp mới.

### 19.1. Xác định phạm vi

Các tài sản và phụ thuộc cần xem xét:

- Tenant hoặc tài khoản đám mây.
- Máy chủ, mạng ảo, cơ sở dữ liệu và lưu trữ.
- Tài khoản quản trị và tài khoản dịch vụ.
- API key, token, chứng thư và khóa mã hóa.
- Pipeline triển khai và repository cấu hình.
- Hệ thống giám sát, nhật ký và cảnh báo.
- Bản sao lưu, snapshot và dữ liệu khách hàng.
- Tài liệu kiến trúc, runbook và lịch vận hành.
- Nhà thầu phụ có quyền truy cập hoặc xử lý dữ liệu.

### 19.2. Kế hoạch chuyển đổi

| Giai đoạn | Công việc | Người phụ trách minh họa |
|---|---|---|
| Chuẩn bị | Rà soát hợp đồng, lập danh mục tài sản và phụ thuộc | Vendor owner, Legal, IT |
| Thiết kế | Xây kiến trúc mới, phân quyền và kế hoạch chuyển dữ liệu | Chủ sở hữu dịch vụ, Security |
| Thử nghiệm | Chuyển một phần dữ liệu, kiểm thử chức năng và khôi phục | IT, nhà cung cấp mới |
| Chuyển đổi | Đồng bộ dữ liệu cuối, chuyển lưu lượng và xác nhận dịch vụ | Business owner, IT |
| Offboarding | Thu hồi tài khoản, xoay vòng bí mật và gỡ kết nối cũ | Security, Cloud operations |
| Hậu chấm dứt | Xác minh xóa dữ liệu, nhận tài liệu và đóng nghĩa vụ | Vendor owner, GRC, Legal |

### 19.3. Các điểm kiểm soát trọng yếu

**Quyền quản trị:** tổ chức cần tạo và kiểm tra quyền quản trị của đội mới trước khi thu hồi quyền nhà cung cấp cũ, nếu cần duy trì liên tục. Sau khi chuyển đổi, mọi tài khoản cũ phải được đối chiếu và thu hồi.

**Khóa và bí mật:** xác định bí mật nào nhà cung cấp đã biết hoặc có thể truy cập. Xoay vòng theo kế hoạch, kiểm thử tích hợp và lưu bằng chứng.

**Dữ liệu và bản sao:** đối chiếu dữ liệu đã chuyển, xác định snapshot và bản sao lưu còn tồn tại, yêu cầu xử lý theo căn cứ và lấy xác nhận.

**Nhật ký:** bảo toàn nhật ký cần cho kiểm toán hoặc điều tra trước khi quyền truy cập và dịch vụ cũ bị dừng.

**Khôi phục:** kiểm thử khôi phục ở môi trường mới trước khi phụ thuộc hoàn toàn vào nhà cung cấp mới.

### 19.4. Tình huống phát sinh

Trong quá trình offboarding, tổ chức phát hiện một tài khoản dịch vụ do nhà cung cấp cũ tạo vẫn được pipeline sử dụng. Nếu vô hiệu hóa ngay mà chưa thay thế, việc triển khai có thể thất bại. Nếu để tài khoản tồn tại vô thời hạn, rủi ro truy cập không còn được kiểm soát.

Chủ sở hữu dịch vụ cần xác định phụ thuộc, tạo danh tính dịch vụ mới do tổ chức kiểm soát, chuyển cấu hình, kiểm thử và sau đó vô hiệu hóa tài khoản cũ. Trong thời gian chuyển tiếp, quyền cũ cần được giới hạn, giám sát và có ngày hết hiệu lực. Bằng chứng gồm danh sách tài khoản, thay đổi cấu hình, kết quả kiểm thử và nhật ký vô hiệu hóa.

Ví dụ cho thấy offboarding cần hiểu quan hệ phụ thuộc trước khi thu hồi quyền. Mục tiêu là kết thúc quyền của nhà cung cấp trong khi vẫn duy trì tính liên tục và khả năng truy vết.

## 20. Những sai lầm thường gặp

**Chỉ dựa vào ngày hết hạn hợp đồng.** Cần có kế hoạch chuyển giao, dữ liệu, quyền, tài sản và nghĩa vụ sau chấm dứt.

**Không có chiến lược thoát từ đầu.** Điều khoản chuyển dữ liệu, hỗ trợ và xóa cần được xem xét khi lựa chọn nhà cung cấp.

**Thu hồi quyền quá sớm mà không đánh giá phụ thuộc.** Có thể làm gián đoạn dịch vụ hoặc mất khả năng chuyển giao; cần lập lịch và kiểm soát quyền tạm thời.

**Thu hồi tài khoản người dùng nhưng quên bí mật kỹ thuật.** API key, token, tài khoản dịch vụ và chứng thư có thể vẫn hoạt động.

**Chỉ xử lý dữ liệu trong hệ thống chính.** Bản sao lưu, snapshot, môi trường thử nghiệm, nhật ký và nhà thầu phụ cũng cần được xem xét.

**Yêu cầu xóa toàn bộ mà không kiểm tra nghĩa vụ lưu giữ.** Cần xác minh căn cứ, tách dữ liệu và bảo toàn hồ sơ cần thiết.

**Tin vào xác nhận chung chung.** Bằng chứng cần nêu phạm vi, hệ thống, phương thức, ngày và ngoại lệ.

**Không kiểm thử dịch vụ thay thế.** Cài đặt xong chưa có nghĩa dịch vụ sẵn sàng; cần kiểm thử chức năng, bảo mật và khôi phục.

**Bỏ qua nhà thầu phụ.** Hợp đồng chính kết thúc không chứng minh mọi quyền và dữ liệu ở bên phụ đã được xử lý.

**Đóng hồ sơ khi vẫn còn nghĩa vụ hậu chấm dứt.** Cần chỉ định chủ sở hữu và tiếp tục theo dõi các nghĩa vụ còn hiệu lực.

**Không bảo toàn nhật ký và bằng chứng.** Dừng dịch vụ hoặc xóa dữ liệu trước khi lưu hồ sơ có thể làm mất khả năng điều tra và giải trình.

## 21. Bài tập tình huống

Một tổ chức thuê nhà cung cấp bên ngoài vận hành nền tảng hỗ trợ khách hàng. Nhà cung cấp có quyền truy cập hồ sơ khách hàng, nhật ký ứng dụng, hệ thống ticket và một số tài khoản quản trị. Tổ chức quyết định chuyển dịch vụ sang nhà cung cấp mới sau khi hợp đồng hiện tại kết thúc trong 45 ngày.

Qua rà soát ban đầu, tổ chức phát hiện:

- Chưa có danh sách đầy đủ tài khoản của nhân viên nhà cung cấp.
- Một số API token được dùng chung giữa môi trường cũ và mới.
- Dữ liệu ticket có thể chứa thông tin cá nhân và tệp đính kèm.
- Nhà cung cấp sử dụng một nhà thầu phụ để hỗ trợ ngoài giờ.
- Chưa xác định cách xử lý bản sao lưu sau khi kết thúc.

### Nhiệm vụ

1. Xác định các tài sản, dữ liệu, quyền và phụ thuộc cần đưa vào phạm vi offboarding.
2. Lập kế hoạch 45 ngày với mốc chuyển giao, kiểm thử, thu hồi và xác minh.
3. Phân công vai trò cho vendor owner, business owner, Security/IT, Legal, GRC và nhà cung cấp.
4. Xác định cách xử lý dữ liệu ticket, tệp đính kèm, nhật ký và bản sao lưu.
5. Đề xuất cách thay thế API token dùng chung mà không làm gián đoạn dịch vụ.
6. Xác định bằng chứng cần lấy từ nhà cung cấp chính và nhà thầu phụ.
7. Nêu tiêu chí để xác nhận quan hệ đã kết thúc và các nghĩa vụ còn lại được quản lý.

### Gợi ý phân tích

Trước tiên cần lập danh mục tài khoản người dùng, tài khoản đặc quyền, tài khoản dịch vụ, API token, kết nối, hệ thống và dữ liệu. Cần đối chiếu với hệ thống IAM, nền tảng ticket, nhật ký và thông tin do nhà cung cấp cung cấp. Danh sách nhà thầu phụ phải được xác minh để biết ai đã tiếp cận dữ liệu hoặc hệ thống.

Kế hoạch 45 ngày cần ưu tiên xác định dữ liệu và phụ thuộc ngay từ đầu; chuẩn bị hệ thống mới và kiểm thử chuyển dữ liệu; sau đó chuyển dịch vụ, thay token và thu hồi quyền theo lịch. Nếu cần chạy song song, quyền của nhà cung cấp cũ phải được giới hạn và giám sát trong thời gian có phê duyệt.

Dữ liệu ticket cần được phân loại theo mục đích, nghĩa vụ lưu giữ và yêu cầu hợp đồng. Tổ chức có thể cần chuyển một phần dữ liệu sang nhà cung cấp mới, giữ một phần hồ sơ theo căn cứ đã xác minh và xóa phần không còn cần thiết. Bản sao lưu cần có kế hoạch riêng về thời hạn, quyền truy cập và bằng chứng xử lý.

Bằng chứng gồm danh sách tài khoản và kết quả thu hồi, nhật ký xoay vòng token, báo cáo đối chiếu dữ liệu, chứng nhận xóa hoặc danh mục lưu giữ, xác nhận của nhà thầu phụ, biên bản nghiệm thu dịch vụ mới và hồ sơ nghĩa vụ sau chấm dứt. Quan hệ chỉ nên được đóng khi các tiêu chí đã được xác minh hoặc phần còn lại có chủ sở hữu, thời hạn và quyết định phù hợp.

## 22. Tự kiểm tra kiến thức

**Câu 1.** Vì sao chấm dứt quan hệ nhà cung cấp cần được quản lý như một quy trình rủi ro?

- A. Vì chỉ cần kết thúc thanh toán là mọi quyền truy cập tự động biến mất.
- B. Vì dữ liệu, quyền truy cập, phụ thuộc, tài sản và nghĩa vụ có thể tiếp tục tồn tại sau ngày hợp đồng kết thúc.
- C. Vì nhà cung cấp luôn phải giữ dữ liệu vô thời hạn.
- D. Vì chỉ bộ phận mua sắm chịu trách nhiệm.

Đáp án: **B**. Chấm dứt cần xử lý cả dịch vụ, dữ liệu, quyền, tài sản, bằng chứng và nghĩa vụ còn lại.

**Câu 2.** Tại sao cần lập danh mục tài khoản và bí mật trước khi offboarding?

Đáp án gợi ý: Để xác định toàn bộ con đường truy cập, tránh bỏ sót tài khoản dịch vụ, API token, chứng thư, khóa và kết nối mà nhà cung cấp có thể tiếp tục sử dụng.

**Câu 3.** Có nên xóa mọi dữ liệu ngay khi hợp đồng kết thúc không?

Đáp án: **Không nên quyết định máy móc**. Cần xác minh yêu cầu hoàn trả/xóa, nghĩa vụ lưu giữ, yêu cầu bảo toàn và phạm vi dữ liệu; sau đó tách và xử lý theo căn cứ phù hợp.

**Câu 4.** Khi nào có thể duy trì quyền nhà cung cấp trong giai đoạn chuyển tiếp?

Đáp án gợi ý: Khi có nhu cầu được phê duyệt, phạm vi và thời hạn rõ, quyền tối thiểu, giám sát phù hợp, người chịu trách nhiệm và ngày thu hồi cụ thể. Với nguy cơ xâm phạm, cần ưu tiên cô lập và xử lý theo quy trình khẩn cấp.

**Câu 5.** Vì sao cần xem xét nhà thầu phụ khi chấm dứt hợp đồng chính?

Đáp án gợi ý: Vì nhà thầu phụ có thể vẫn giữ dữ liệu, tài khoản hoặc kết nối. Tổ chức cần xác minh việc xử lý ở toàn bộ chuỗi cung ứng liên quan.

**Câu 6.** Bằng chứng nào hỗ trợ xác nhận dữ liệu đã được xử lý?

Đáp án gợi ý: Danh mục dữ liệu, báo cáo xuất và đối chiếu, chứng nhận xóa, nhật ký xử lý, phạm vi hệ thống, ngày thực hiện, người xác nhận và các ngoại lệ được ghi nhận.

**Câu 7.** Khi nào có thể đóng hồ sơ chấm dứt?

Đáp án gợi ý: Khi dịch vụ đã dừng hoặc chuyển giao và nghiệm thu; dữ liệu, quyền, bí mật, tài sản và bằng chứng đã được xử lý; nghĩa vụ còn lại có chủ sở hữu; rủi ro được đánh giá và quyết định theo thẩm quyền.

---

Chấm dứt quan hệ nhà cung cấp là giai đoạn quan trọng trong quản trị bên thứ ba. Khi tổ chức chuẩn bị chiến lược thoát từ sớm, đánh giá tác động, chuyển giao có kiểm soát, xử lý dữ liệu và quyền truy cập, bảo toàn bằng chứng và theo dõi nghĩa vụ còn lại, tổ chức có thể giảm rủi ro phụ thuộc, duy trì hoạt động và giải trình rõ ràng về trách nhiệm sau khi dịch vụ kết thúc.
