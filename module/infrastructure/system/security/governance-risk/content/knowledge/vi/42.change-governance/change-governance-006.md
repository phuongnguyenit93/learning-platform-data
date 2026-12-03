# Segregation trong change

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích segregation of duties (phân tách nhiệm vụ) và vai trò của nguyên tắc này trong quản trị thay đổi hệ thống.
- Nhận diện các xung đột nhiệm vụ giữa đề xuất, phê duyệt, phát triển, kiểm thử, triển khai và xác nhận thay đổi.
- Phân công vai trò theo mức độ rủi ro và bảo đảm quyết định được xem xét độc lập.
- Thiết kế ma trận phân tách nhiệm vụ và kiểm soát xung đột quyền hạn.
- Áp dụng biện pháp bù trừ khi quy mô nhóm hoặc yêu cầu khẩn cấp không cho phép tách biệt hoàn toàn.
- Xác định bằng chứng chứng minh việc phân tách được thiết kế và vận hành hiệu quả.

## 1. Segregation trong change là gì?

Trong quản trị thay đổi (change governance), **segregation of duties (SoD), hay phân tách nhiệm vụ, là nguyên tắc chia các hoạt động và quyền hạn quan trọng của một thay đổi cho những vai trò phù hợp để một cá nhân không thể tự mình khởi tạo, phê duyệt, thực hiện và che giấu một thay đổi có rủi ro đáng kể**. Mục tiêu là giảm khả năng sai sót, lạm dụng quyền, thay đổi trái phép và xung đột lợi ích.

Một thay đổi hệ thống có thể đi qua nhiều bước: đề xuất, đánh giá tác động, phê duyệt, phát triển hoặc cấu hình, kiểm thử, triển khai, xác nhận sau triển khai và đóng yêu cầu. Mỗi bước có mục đích và loại quyền hạn khác nhau. Nếu một người vừa tạo thay đổi, vừa tự phê duyệt, tự kiểm thử và tự triển khai lên môi trường sản xuất mà không có kiểm tra độc lập, rủi ro tăng lên vì không có điểm kiểm soát hữu hiệu giữa các bước.

Ví dụ, kỹ sư phát triển một thay đổi cho hệ thống thanh toán. Kỹ sư có thể chuẩn bị mã nguồn và giải thích mục tiêu kỹ thuật, nhưng một người có trách nhiệm phù hợp cần rà soát thay đổi, người khác hoặc nhóm độc lập cần kiểm tra kết quả, và việc triển khai cần được thực hiện qua quy trình được kiểm soát. Cách phân công cụ thể phụ thuộc mức rủi ro, quy mô nhóm và kiến trúc triển khai.

SoD không có nghĩa mọi bước đều phải do một cá nhân khác nhau thực hiện trong mọi trường hợp. Tổ chức cần xác định những nhiệm vụ không nên kết hợp, đánh giá mức rủi ro nếu phải kết hợp và thiết lập biện pháp bù trừ đủ mạnh khi không thể phân tách hoàn toàn.

## 2. Vì sao cần phân tách nhiệm vụ trong thay đổi?

Thay đổi hệ thống có thể tác động đến tính bảo mật, toàn vẹn, sẵn sàng, khả năng phục hồi và nghĩa vụ của tổ chức. Phân tách nhiệm vụ giúp kiểm soát các rủi ro sau:

- **Thay đổi không được phép:** một cá nhân tự đưa thay đổi vào sản xuất mà không có người có thẩm quyền xem xét.
- **Sai sót không được phát hiện:** người thực hiện tự kiểm tra công việc của mình nên lỗi thiết kế, cấu hình hoặc kiểm thử có thể bị bỏ qua.
- **Lạm dụng quyền đặc quyền:** người có quyền phát triển hoặc vận hành sử dụng quyền đó để thay đổi dữ liệu, cấu hình hoặc cơ chế kiểm soát vì lợi ích riêng.
- **Che giấu hành động:** cùng một người tạo thay đổi, sửa hồ sơ phê duyệt và xóa dấu vết kiểm tra.
- **Xung đột lợi ích:** người chịu áp lực về tiến độ hoặc doanh thu tự quyết định chấp nhận rủi ro do chính thay đổi của mình tạo ra.
- **Thay đổi vượt phạm vi:** người triển khai mở rộng nội dung hoặc môi trường so với yêu cầu đã được phê duyệt.
- **Khó truy trách nhiệm:** không xác định được ai yêu cầu, ai phê duyệt, ai thực hiện và ai xác nhận kết quả.

Phân tách nhiệm vụ tạo ra kiểm tra chéo và dấu vết trách nhiệm. Nó bổ sung cho kiểm soát kỹ thuật như quản lý phiên bản, kiểm soát truy cập, pipeline triển khai và ghi nhật ký; không thay thế các kiểm soát đó.

## 3. Phân biệt SoD, maker-checker và dual control

Các khái niệm này có liên quan nhưng không hoàn toàn giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ trong change |
|---|---|---|
| Segregation of duties (SoD) | Phân chia các nhiệm vụ không tương thích giữa những vai trò hoặc cá nhân khác nhau. | Người phát triển không tự phê duyệt và tự triển khai thay đổi rủi ro cao. |
| Maker-checker | Một người tạo hoặc chuẩn bị giao dịch/thay đổi; người khác kiểm tra và xác nhận trước khi hoàn tất. | Kỹ sư tạo yêu cầu thay đổi; người rà soát độc lập xác nhận nội dung và bằng chứng kiểm thử. |
| Dual control | Hai người cùng tham gia hoặc cùng phê duyệt một hành động nhạy cảm, thường để ngăn một cá nhân đơn lẻ thực hiện hành động đó. | Hai người được ủy quyền cùng xác nhận một thao tác cấu hình đặc biệt trên hệ thống trọng yếu. |
| Peer review | Đồng nghiệp rà soát nội dung công việc để tìm lỗi và đánh giá chất lượng. | Một kỹ sư khác rà soát mã nguồn trước khi hợp nhất. |
| Independent approval | Người có thẩm quyền phê duyệt không phải người trực tiếp thực hiện hoặc hưởng lợi trực tiếp từ thay đổi. | Chủ sở hữu dịch vụ phê duyệt thay đổi sau khi xem xét đánh giá rủi ro. |

Peer review có thể là một phần của SoD nhưng không tự động thay thế phê duyệt thay đổi. Maker-checker thường kiểm soát một bước cụ thể. Dual control có thể yêu cầu hai người cùng tham gia một hành động. SoD là nguyên tắc tổng thể để thiết kế và giám sát sự phân chia nhiệm vụ.

## 4. Những nhiệm vụ cần xem xét phân tách

Không phải mọi thay đổi đều có cùng mức rủi ro. Tuy vậy, tổ chức nên xem xét các nhóm nhiệm vụ sau khi thiết kế quy trình.

### Đề xuất và phê duyệt

Người đề xuất mô tả nhu cầu, phạm vi, lý do và kết quả mong muốn. Người phê duyệt đánh giá sự phù hợp, tác động, mức rủi ro, nguồn lực và điều kiện triển khai. Với thay đổi có rủi ro đáng kể, người đề xuất không nên tự phê duyệt thay đổi của mình.

### Phát triển/cấu hình và rà soát

Người phát triển hoặc cấu hình thực hiện nội dung kỹ thuật. Người rà soát kiểm tra thay đổi có đúng yêu cầu, tuân theo chuẩn và không tạo ra rủi ro không cần thiết. Rà soát nên có bằng chứng như nhận xét mã nguồn, kết quả kiểm tra cấu hình hoặc phê duyệt kỹ thuật.

### Kiểm thử và triển khai

Người kiểm thử đánh giá kết quả theo tiêu chí đã xác định. Người triển khai đưa phiên bản được phê duyệt vào môi trường mục tiêu. Với thay đổi trọng yếu, người thực hiện kiểm thử độc lập với người phát triển và người triển khai giúp giảm nguy cơ thông đồng hoặc bỏ sót lỗi.

### Quản trị quyền triển khai và sử dụng quyền đặc quyền

Người có quyền quản trị pipeline, máy chủ hoặc môi trường sản xuất có thể tạo tác động lớn. Cần giới hạn ai có quyền sửa pipeline, phê duyệt bản phát hành, sử dụng tài khoản đặc quyền và thay đổi nhật ký. Không nên để một cá nhân có thể vừa thay mã nguồn, vừa sửa kiểm soát pipeline và xóa bằng chứng triển khai.

### Xác nhận sau triển khai và đóng thay đổi

Người xác nhận cần kiểm tra kết quả thực tế, tình trạng dịch vụ, tiêu chí nghiệm thu và các vấn đề phát sinh. Người đóng yêu cầu cần bảo đảm hồ sơ đầy đủ, ngoại lệ được xử lý và việc hoàn tất có bằng chứng. Với thay đổi rủi ro cao, người thực hiện không nên là người duy nhất xác nhận thành công.

## 5. Mô hình vai trò trong quy trình change

Tùy quy mô, một cá nhân có thể đảm nhiệm nhiều vai trò tương thích. Điều quan trọng là xác định rõ trách nhiệm và các tổ hợp quyền không được phép.

| Vai trò | Trách nhiệm chính | Ranh giới cần lưu ý |
|---|---|---|
| Người yêu cầu (requester) | Nêu nhu cầu, mục tiêu, phạm vi và lợi ích của thay đổi. | Không tự phê duyệt thay đổi có rủi ro đáng kể do mình đề xuất. |
| Chủ sở hữu dịch vụ/hệ thống | Đánh giá tác động nghiệp vụ, mức chấp nhận gián đoạn và kết quả cần đạt. | Phải có thẩm quyền phù hợp và xem xét ý kiến kỹ thuật/an toàn thông tin. |
| Change manager | Điều phối quy trình, kiểm tra hồ sơ, lịch triển khai và trạng thái phê duyệt. | Không thay thế chủ sở hữu rủi ro hoặc người có thẩm quyền kỹ thuật. |
| Người phê duyệt (approver/CAB) | Xem xét rủi ro, điều kiện, kế hoạch và quyết định cho phép. | Không tự phê duyệt hành động của mình khi quy định yêu cầu độc lập. |
| Người phát triển/cấu hình | Tạo hoặc chỉnh sửa mã nguồn, cấu hình và thành phần thay đổi. | Không tự kiểm soát toàn bộ chuỗi phê duyệt và triển khai. |
| Người kiểm thử (tester) | Thực hiện kiểm thử theo tiêu chí, ghi nhận kết quả và lỗi. | Cần đủ độc lập với người tạo thay đổi ở mức rủi ro phù hợp. |
| Người triển khai (deployer/release operator) | Triển khai phiên bản đã được phê duyệt theo kế hoạch. | Chỉ triển khai đúng phiên bản và phạm vi được phép. |
| An toàn thông tin/quản trị rủi ro | Đánh giá rủi ro bảo mật, kiểm soát và ngoại lệ. | Vai trò tư vấn/giám sát cần được phân biệt với trách nhiệm sở hữu dịch vụ. |
| Người xác nhận sau triển khai | Kiểm tra dịch vụ và kết quả sau thay đổi. | Không chỉ dựa vào tuyên bố của người triển khai. |

Với một thay đổi nhỏ, requester có thể đồng thời là chủ sở hữu kỹ thuật hoặc người thực hiện. Với thay đổi ảnh hưởng đến dữ liệu nhạy cảm, hệ thống trọng yếu hoặc quyền đặc quyền, cần tăng mức độc lập ở các điểm phê duyệt, kiểm thử và triển khai.

## 6. Ma trận phân tách nhiệm vụ

Ma trận SoD (SoD matrix) giúp nhận diện các nhiệm vụ không nên kết hợp trong cùng một cá nhân hoặc tài khoản. Ma trận cần phản ánh quy trình thực tế và mức rủi ro, không chỉ là danh sách chức danh.

Ví dụ ma trận tham khảo:

| Nhiệm vụ A | Nhiệm vụ B | Rủi ro nếu cùng một người | Kiểm soát đề xuất |
|---|---|---|---|
| Đề xuất thay đổi | Phê duyệt thay đổi | Tự hợp thức hóa nhu cầu và rủi ro do mình tạo ra. | Phê duyệt độc lập theo cấp thẩm quyền. |
| Phát triển mã nguồn | Phê duyệt hợp nhất vào nhánh phát hành | Đưa mã chưa được rà soát vào phiên bản chính. | Peer review bắt buộc và bảo vệ nhánh. |
| Phát triển | Kiểm thử độc lập | Lỗi hoặc tiêu chí kiểm thử không phù hợp có thể bị bỏ qua. | Người kiểm thử khác thực hiện hoặc xác nhận kết quả. |
| Phát triển | Triển khai sản xuất | Người tạo thay đổi có thể tự đưa mã chưa được phép vào môi trường thật. | Pipeline được kiểm soát, phê duyệt phát hành và quyền triển khai riêng. |
| Phê duyệt | Triển khai | Người phê duyệt có thể tự thực hiện thay đổi ngoài điều kiện đã duyệt. | Người triển khai kiểm tra trạng thái phê duyệt và phạm vi. |
| Triển khai | Xác nhận sau triển khai | Người triển khai tự xác nhận kết quả và bỏ qua vấn đề. | Chủ sở hữu dịch vụ hoặc người xác nhận độc lập kiểm tra. |
| Quản trị pipeline | Rà soát nhật ký pipeline | Có thể sửa quy trình và làm giảm khả năng truy vết. | Nhật ký bất biến/ngoài phạm vi quản trị pipeline và giám sát độc lập. |
| Thực hiện thay đổi | Đóng hồ sơ thay đổi rủi ro cao | Hồ sơ có thể bị đóng khi chưa hoàn thành kiểm tra. | Kiểm tra bằng chứng và xác nhận bởi vai trò độc lập. |

Ma trận cần ghi rõ các tổ hợp bị cấm, tổ hợp được phép có điều kiện và tổ hợp cần biện pháp bù trừ. Không nên áp dụng máy móc cùng một quy tắc cho mọi loại thay đổi; cần xét quyền thực tế, khả năng tác động và mức rủi ro.

### Ma trận trách nhiệm RACI

RACI có thể bổ sung cho ma trận SoD bằng cách chỉ ra ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai được thông báo (Informed). Mỗi hoạt động nên có một vai trò Accountable rõ ràng. Tuy nhiên, RACI không tự chứng minh SoD hiệu quả; tổ chức vẫn cần kiểm tra xem cùng một cá nhân có đang nắm các quyền xung đột hay không.

Ví dụ rút gọn:

| Hoạt động | Requester | Chủ dịch vụ | Phát triển | Kiểm thử | Change approver | Triển khai |
|---|---|---|---|---|---|---|
| Tạo yêu cầu | R | A | I | I | I | I |
| Đánh giá tác động | C | A | C | C | I | C |
| Phát triển | I | C | R/A | I | I | I |
| Kiểm thử | I | C | C | R/A | I | I |
| Phê duyệt | I | C | I | C | R/A | I |
| Triển khai | I | C | C | I | I | R/A* |
| Xác nhận kết quả | I | A | C | R | I | C |

`*` Người triển khai chịu trách nhiệm thực hiện theo phê duyệt; chủ sở hữu dịch vụ vẫn chịu trách nhiệm cuối cùng về kết quả nghiệp vụ trong phạm vi được giao. Ma trận thực tế cần điều chỉnh theo cơ cấu và quy chế tổ chức.

## 7. Thiết kế SoD theo mức độ rủi ro

Phân tách nhiệm vụ cần tương xứng với khả năng và hậu quả của thay đổi. Nếu áp dụng quá cứng cho thay đổi nhỏ, quy trình có thể chậm và tạo động lực đi vòng. Nếu quá lỏng cho thay đổi trọng yếu, tổ chức không có kiểm tra độc lập cần thiết.

Các yếu tố cần xem xét:

- Mức độ quan trọng của hệ thống và dịch vụ.
- Loại dữ liệu và quyền truy cập bị ảnh hưởng.
- Phạm vi người dùng, giao dịch và đơn vị có thể bị tác động.
- Mức đặc quyền của thay đổi và khả năng sửa cơ chế kiểm soát.
- Khả năng gây gián đoạn, mất dữ liệu hoặc vi phạm nghĩa vụ.
- Khả năng quay lui và mức độ khó phục hồi.
- Lịch sử lỗi, sự cố và phát hiện kiểm toán.
- Mức phụ thuộc vào nhà cung cấp hoặc thành phần dùng chung.

Ví dụ mức phân tách:

| Loại thay đổi | Mức phân tách tham khảo |
|---|---|
| Thay đổi tiêu chuẩn, rủi ro thấp, đã được định nghĩa trước | Có thể dùng quy trình phê duyệt trước, kiểm tra tự động và giám sát định kỳ; vẫn cần ghi nhận người yêu cầu và dấu vết thực hiện. |
| Thay đổi thông thường có tác động vừa phải | Người đề xuất và phê duyệt cần được phân biệt; kiểm thử và triển khai theo vai trò được giao; lưu bằng chứng. |
| Thay đổi hệ thống trọng yếu hoặc dữ liệu nhạy cảm | Phê duyệt độc lập, kiểm thử phù hợp, quyền triển khai riêng, xác nhận sau triển khai và giám sát tăng cường. |
| Thay đổi ảnh hưởng đến bảo mật, quyền đặc quyền hoặc kiểm soát cốt lõi | Rà soát an toàn thông tin, phê duyệt theo cấp thẩm quyền, kiểm tra độc lập và kiểm soát chặt quyền sửa/triển khai. |

Đây là hướng dẫn thiết kế, không phải phân loại bắt buộc. Tổ chức cần dùng tiêu chí change risk đã phê duyệt để xác định mức phân tách cụ thể.

## 8. Phân tách quyền trong công cụ và pipeline triển khai

Quy trình có thể phân vai trên giấy nhưng vẫn thất bại nếu công cụ cho phép một người vượt qua các bước. SoD cần được thực thi cả trong hệ thống quản lý mã nguồn, công cụ quản lý thay đổi, CI/CD, quản lý danh tính và môi trường sản xuất.

Các kiểm soát kỹ thuật thường gặp:

- Bảo vệ nhánh mã nguồn, yêu cầu rà soát trước khi hợp nhất và chặn người tạo yêu cầu tự phê duyệt khi cần.
- Tách quyền quản trị repository, pipeline, kho bí mật và môi trường sản xuất.
- Dùng tài khoản cá nhân có định danh rõ; tránh tài khoản dùng chung làm mất khả năng quy trách nhiệm.
- Giới hạn quyền triển khai theo vai trò, môi trường và thời gian cần thiết.
- Yêu cầu phê duyệt phát hành từ người có thẩm quyền trước khi pipeline triển khai.
- Lưu nhật ký phê duyệt, thay đổi cấu hình, phiên triển khai và kết quả kiểm thử ở nơi người triển khai không thể tự ý sửa hoặc xóa.
- Dùng thông tin xác thực dịch vụ có phạm vi hẹp, quản lý vòng đời và giám sát việc sử dụng.
- Tách môi trường phát triển, kiểm thử và sản xuất; kiểm soát việc sao chép dữ liệu giữa các môi trường.
- Tự động đối chiếu mã phiên bản được kiểm thử với phiên bản được triển khai.
- Cảnh báo khi có triển khai ngoài quy trình hoặc thay đổi quyền đặc quyền bất thường.

Ví dụ, pipeline chỉ cho phép triển khai phiên bản đã được phê duyệt và có kết quả kiểm thử đạt. Người phát triển không có quyền trực tiếp ghi vào môi trường sản xuất. Người quản trị pipeline không thể tự sửa hoặc xóa nhật ký phát hành. Các cơ chế này giảm khả năng một cá nhân đơn lẻ thay đổi mã, bỏ qua kiểm tra và xóa dấu vết.

Tự động hóa không loại bỏ nhu cầu SoD. Cần kiểm soát ai có thể sửa quy tắc tự động, thay đổi điều kiện phê duyệt, cấp quyền cho service account và thay thế artifact sau khi kiểm thử.

## 9. Phân tách nhiệm vụ trong các loại change

Quy trình thay đổi thường có các nhóm tiêu chuẩn, thông thường và khẩn cấp. Mức độ phân tách có thể khác nhau nhưng nguyên tắc trách nhiệm và truy vết vẫn cần được duy trì.

### Standard change

Standard change là thay đổi lặp lại, rủi ro thấp, có quy trình và tiêu chí được xác định trước, được phê duyệt trước theo mô hình quản trị của tổ chức. Vì đã có kiểm soát chuẩn, không nhất thiết phải xin phê duyệt từng lần như thay đổi thông thường. Tuy nhiên, cần:

- Có chủ sở hữu và điều kiện sử dụng quy trình chuẩn.
- Giới hạn phạm vi, môi trường và điều kiện triển khai.
- Có kiểm tra tự động hoặc thủ công phù hợp.
- Ghi nhận từng lần thực hiện, người thực hiện và kết quả.
- Rà soát định kỳ để bảo đảm loại thay đổi vẫn có rủi ro thấp.

Nếu thay đổi vượt điều kiện đã phê duyệt, phải chuyển sang quy trình phù hợp hơn thay vì tiếp tục dùng nhãn standard.

### Normal change

Normal change cần đánh giá và phê duyệt theo mức rủi ro. Phân tách nên được xác định trong kế hoạch: người yêu cầu, người đánh giá, người phê duyệt, người thực hiện, người kiểm thử và người triển khai. Một số vai trò có thể kiêm nhiệm nếu rủi ro cho phép và có kiểm soát bù trừ được phê duyệt.

### Emergency change

Emergency change cần xử lý nhanh để khôi phục dịch vụ hoặc giảm nguy cơ đang hiện hữu. Tốc độ không có nghĩa là bỏ toàn bộ kiểm soát. Tổ chức nên quy định:

- Ai có quyền tuyên bố và phê duyệt thay đổi khẩn cấp.
- Điều kiện nào được xem là khẩn cấp và bằng chứng cần ghi.
- Cách tham vấn tối thiểu với chủ sở hữu dịch vụ/an toàn thông tin khi khả thi.
- Ai thực hiện và ai xác nhận kết quả.
- Cách ghi nhận lý do, phạm vi, lệnh thực hiện và thời điểm.
- Rà soát hồi cứu trong thời hạn đã quy định.
- Cách xử lý nếu thay đổi khẩn cấp không đạt hoặc gây tác động phụ.

Trong tình huống nhân sự trực ít, một người có thể phải thực hiện thao tác kỹ thuật khẩn cấp. Khi đó, tổ chức cần có biện pháp bù trừ như phê duyệt từ xa của người có thẩm quyền, ghi hình/ghi nhật ký phiên, giám sát trực tiếp, kiểm tra độc lập ngay sau triển khai và rà soát hồ sơ khẩn cấp. Cần xác định rõ ai được phép thực hiện và điều kiện kết thúc ngoại lệ.

## 10. Biện pháp bù trừ khi không thể phân tách hoàn toàn

Tổ chức nhỏ hoặc nhóm vận hành theo ca có thể không đủ nhân sự để bố trí một người riêng cho mỗi nhiệm vụ. Một số thay đổi khẩn cấp cũng cần hành động nhanh. Khi không thể tách biệt hoàn toàn, cần đánh giá xung đột, ghi nhận lý do và thiết lập biện pháp bù trừ phù hợp.

Các biện pháp có thể gồm:

- **Phê duyệt trước bởi người độc lập:** người có thẩm quyền xem xét phạm vi và điều kiện trước khi triển khai, kể cả qua kênh khẩn cấp được kiểm soát.
- **Rà soát sau triển khai:** người không thực hiện kiểm tra nhật ký, cấu hình, phiên bản và kết quả trong thời hạn ngắn.
- **Giám sát phiên đặc quyền:** ghi nhận hoạt động, người dùng, thời gian, lệnh hoặc thay đổi được thực hiện.
- **Quyền tạm thời:** cấp quyền just-in-time, giới hạn thời gian và tự động thu hồi sau khi hoàn thành.
- **Dual control:** yêu cầu hai người cùng xác nhận hành động có tác động cao.
- **Kiểm thử độc lập:** người khác xác minh kết quả hoặc chạy bộ kiểm thử được kiểm soát.
- **Nhật ký ngoài quyền kiểm soát của người thực hiện:** lưu ở hệ thống tập trung, bảo vệ khỏi sửa/xóa trái phép.
- **Thông báo tự động:** gửi thông tin thay đổi đến chủ sở hữu dịch vụ, an toàn thông tin và người giám sát.
- **Giới hạn phạm vi:** giảm quyền, giới hạn thời gian, đối tượng và môi trường của thay đổi.

Biện pháp bù trừ phải xử lý đúng xung đột. Ví dụ, nếu cùng một người phát triển và triển khai, chỉ yêu cầu họ điền thêm biểu mẫu không tạo ra kiểm tra độc lập. Rà soát sau triển khai bởi người khác, nhật ký không thể sửa và giới hạn quyền có thể tạo ra mức kiểm soát tốt hơn.

Không nên coi biện pháp bù trừ là tự động tương đương với phân tách đầy đủ. Cần đánh giá hiệu lực, mức rủi ro còn lại, thời hạn áp dụng và người có thẩm quyền chấp nhận.

## 11. Quản lý xung đột nhiệm vụ và ngoại lệ SoD

Xung đột SoD có thể phát sinh khi một cá nhân được gán các quyền không tương thích, được thay thế tạm thời hoặc được cấp quyền khẩn cấp. Tổ chức cần quản lý xung đột theo vòng đời.

Quy trình tham khảo:

1. Xác định tổ hợp nhiệm vụ/quyền xung đột trong ma trận SoD.
2. Đối chiếu vai trò thực tế và quyền trên công cụ, không chỉ dựa vào chức danh.
3. Đánh giá mức rủi ro theo hệ thống, dữ liệu và khả năng lạm dụng.
4. Loại bỏ quyền xung đột nếu có thể.
5. Nếu cần giữ ngoại lệ, ghi lý do, phạm vi, biện pháp bù trừ và thời hạn.
6. Trình đúng người có thẩm quyền phê duyệt.
7. Theo dõi việc sử dụng quyền và rà soát định kỳ.
8. Thu hồi ngoại lệ khi hết nhu cầu hoặc hết hạn.

Hồ sơ ngoại lệ nên có mã, người được cấp quyền, quyền xung đột, hệ thống, lý do, người phê duyệt, thời hạn, biện pháp bù trừ, bằng chứng giám sát và ngày rà soát. Không nên để quyền xung đột tồn tại vô thời hạn chỉ vì người dùng đã quen với quyền đó.

Nếu phát hiện một cá nhân có quyền tạo, phê duyệt và triển khai thay đổi nhưng chưa có ngoại lệ được phê duyệt, cần đánh giá xem quyền đã được sử dụng hay chưa, kiểm tra các thay đổi liên quan và xử lý theo quy trình sự cố/kiểm soát phù hợp. Chỉ thu hồi quyền mà không rà soát hoạt động trước đó có thể bỏ sót hành động đã xảy ra.

## 12. Bằng chứng chứng minh SoD được thực hiện

Để chứng minh phân tách nhiệm vụ có hiệu lực, tổ chức cần bằng chứng về cả thiết kế và vận hành.

| Loại bằng chứng | Nội dung có thể chứng minh |
|---|---|
| Chính sách/quy trình change | Yêu cầu phân tách, nhiệm vụ không tương thích và quy tắc phê duyệt. |
| Ma trận SoD/RACI | Vai trò, trách nhiệm và các tổ hợp quyền bị cấm hoặc cần kiểm soát. |
| Ma trận quyền công cụ | Ai có quyền tạo yêu cầu, phê duyệt, hợp nhất mã, sửa pipeline và triển khai. |
| Hồ sơ thay đổi mẫu | Người yêu cầu, người phê duyệt, người thực hiện, người kiểm thử và người xác nhận. |
| Lịch sử mã nguồn | Người tạo thay đổi, người rà soát, nhận xét, phê duyệt và phiên bản hợp nhất. |
| Nhật ký CI/CD | Kết quả kiểm thử, điều kiện phê duyệt, artifact và người triển khai. |
| Nhật ký đặc quyền | Phiên truy cập, quyền tạm thời, lệnh/thao tác và hoạt động quản trị. |
| Hồ sơ emergency change | Lý do khẩn cấp, phê duyệt, người thực hiện, rà soát hồi cứu và hành động còn mở. |
| Danh sách ngoại lệ SoD | Xung đột, lý do, phê duyệt, thời hạn và biện pháp bù trừ. |
| Kết quả rà soát quyền | Bằng chứng kiểm tra quyền thực tế, phát hiện và thu hồi quyền không phù hợp. |

Một chính sách có câu “người tạo không được tự phê duyệt” chỉ chứng minh yêu cầu đã được thiết kế. Để chứng minh vận hành, cần chọn mẫu thay đổi và kiểm tra danh tính người tạo, người phê duyệt, kết quả kiểm thử, người triển khai và hồ sơ xác nhận. Cần kiểm tra cả tài khoản dịch vụ và tài khoản dùng chung vì chúng có thể làm mờ trách nhiệm cá nhân.

## 13. Giám sát và phát hiện vi phạm SoD

SoD cần được kiểm tra định kỳ và theo sự kiện. Các hoạt động giám sát có thể gồm:

- Rà soát danh sách người dùng có quyền phê duyệt và triển khai.
- Đối chiếu danh tính trên công cụ quản lý mã nguồn, pipeline, ticket và hệ thống sản xuất.
- Phát hiện một người vừa tạo vừa phê duyệt cùng một thay đổi khi quy tắc yêu cầu độc lập.
- Phát hiện triển khai sản xuất không có mã thay đổi hoặc không có phê duyệt hợp lệ.
- Kiểm tra quyền quản trị có thể sửa pipeline, tắt kiểm thử hoặc xóa nhật ký.
- Theo dõi quyền tạm thời và ngoại lệ quá hạn.
- Lấy mẫu emergency change để xác minh rà soát hồi cứu.
- Phân tích thay đổi ngoài giờ, thay đổi lặp lại hoặc thay đổi có người thực hiện bất thường.

Chỉ số tham khảo:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ thay đổi có phê duyệt độc lập | Đo mức tuân thủ quy tắc phê duyệt. |
| Tỷ lệ thay đổi có bằng chứng kiểm thử | Đo mức độ hoàn tất kiểm tra trước triển khai. |
| Số xung đột SoD chưa xử lý | Cho biết số quyền/tổ hợp nhiệm vụ cần đánh giá. |
| Tỷ lệ ngoại lệ SoD quá hạn | Đo khả năng kiểm soát quyền xung đột tạm thời. |
| Tỷ lệ emergency change được rà soát đúng hạn | Đo hiệu lực kiểm tra hồi cứu. |
| Số triển khai không liên kết yêu cầu hợp lệ | Cảnh báo thay đổi ngoài quy trình. |
| Tỷ lệ quyền triển khai được rà soát định kỳ | Đo việc duy trì quyền theo vai trò. |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng chuyển cấp. Không nên chỉ báo cáo tỷ lệ tuân thủ tổng thể nếu một số vi phạm liên quan đến hệ thống trọng yếu hoặc quyền đặc quyền cần xử lý ngay.

## 14. Ví dụ tổng hợp: thay đổi hệ thống thanh toán

Một doanh nghiệp chuẩn bị phát hành thay đổi cho dịch vụ thanh toán trực tuyến. Thay đổi cập nhật quy tắc xử lý giao dịch và cấu hình kết nối đến nhà cung cấp thanh toán. Nếu lỗi, giao dịch có thể bị từ chối, xử lý trùng hoặc ghi nhận sai trạng thái.

### Phân công nhiệm vụ

| Bước | Vai trò minh họa | Hoạt động và bằng chứng |
|---|---|---|
| Đề xuất | Chủ sản phẩm thanh toán | Tạo yêu cầu, mô tả mục tiêu, phạm vi và thời điểm cần phát hành. |
| Đánh giá tác động | Chủ dịch vụ, vận hành, an toàn thông tin | Đánh giá ảnh hưởng giao dịch, dữ liệu, kết nối, giám sát và quay lui. |
| Phát triển | Kỹ sư ứng dụng | Thực hiện thay đổi trên nhánh riêng, liên kết commit với mã yêu cầu. |
| Rà soát | Kỹ sư khác | Kiểm tra mã, cấu hình, xử lý lỗi và yêu cầu bảo mật. |
| Kiểm thử | QA/kiểm thử độc lập | Kiểm thử chức năng, hồi quy, lỗi giao dịch và tình huống thất bại. |
| Phê duyệt | Chủ sở hữu dịch vụ/change approver | Xem xét bằng chứng, rủi ro, kế hoạch triển khai và điều kiện quay lui. |
| Triển khai | Release operator | Triển khai đúng artifact đã kiểm thử qua pipeline được kiểm soát. |
| Xác nhận | Vận hành và chủ dịch vụ | Theo dõi chỉ số giao dịch, lỗi, đối soát và trạng thái dịch vụ. |
| Đóng | Change manager | Kiểm tra hồ sơ, kết quả, vấn đề mở và bằng chứng xác nhận. |

### Xung đột được ngăn chặn

Kỹ sư phát triển không thể tự phê duyệt pull request của mình. Tài khoản triển khai không có quyền sửa mã nguồn. Người phê duyệt không có quyền tự thay đổi kết quả kiểm thử. Nhật ký pipeline được gửi đến hệ thống giám sát mà release operator không thể xóa. Chủ sở hữu dịch vụ xác nhận kết quả dựa trên chỉ số và đối soát giao dịch.

### Nếu cần thay đổi khẩn cấp

Giả sử phát hiện lỗi đang làm sai trạng thái giao dịch và cần sửa ngay. Tổ chức kích hoạt quy trình emergency change: người có thẩm quyền khẩn cấp phê duyệt phạm vi tối thiểu; kỹ sư trực thực hiện; phiên thao tác được ghi nhật ký; một người khác theo dõi hoặc xác nhận khi khả thi; kiểm tra hồi cứu được hoàn tất trong thời hạn quy định. Nếu không thể có người thứ hai tại thời điểm triển khai, phải có biện pháp bù trừ được định trước và rà soát độc lập ngay sau đó.

Sau khi dịch vụ ổn định, nhóm kiểm tra giao dịch bị ảnh hưởng, đối soát dữ liệu, rà soát thay đổi và xác định hành động phòng ngừa. Việc đánh dấu emergency không làm mất yêu cầu ghi nhận hoặc kiểm chứng.

## 15. Lỗi thường gặp khi áp dụng segregation trong change

- **Phân tách trên giấy nhưng quyền công cụ vẫn xung đột:** ma trận vai trò không khớp với quyền thực tế trên repository, pipeline và môi trường sản xuất.
- **Người tạo tự phê duyệt:** quy trình cho phép người đề xuất hoặc phát triển tự xác nhận thay đổi có rủi ro cao.
- **Peer review hình thức:** người rà soát chỉ bấm phê duyệt mà không xem nội dung, tiêu chí hoặc bằng chứng.
- **Dùng tài khoản chung:** không thể xác định ai đã thực hiện hoặc phê duyệt thao tác.
- **Một người kiểm soát cả pipeline và nhật ký:** có thể thay đổi quy tắc và làm mất dấu vết.
- **Bỏ qua kiểm thử vì áp lực thời gian:** thay đổi được triển khai mà không có bằng chứng phù hợp.
- **Lạm dụng emergency change:** thay đổi thông thường được gắn nhãn khẩn cấp để tránh phê duyệt.
- **Biện pháp bù trừ không độc lập:** người thực hiện tự rà soát lại công việc của mình hoặc chỉ bổ sung biểu mẫu.
- **Ngoại lệ không có thời hạn:** quyền xung đột tiếp tục tồn tại sau khi nhu cầu đã kết thúc.
- **Không rà soát sau triển khai:** không phát hiện thay đổi vượt phạm vi hoặc tác động ngoài dự kiến.
- **Chỉ kiểm tra chức danh:** bỏ qua quyền thực tế, quyền kế thừa, tài khoản dịch vụ và quyền truy cập khẩn cấp.
- **Không xem xét thay đổi nhỏ:** nhiều thay đổi nhỏ có thể cộng dồn thành tác động đáng kể hoặc tạo đường vòng kiểm soát.

## 16. Bài tập áp dụng

Một nhóm công nghệ có năm thành viên vận hành ứng dụng quản lý hồ sơ khách hàng. Nhóm sử dụng hệ thống quản lý mã nguồn và pipeline CI/CD. Hiện tại, ba kỹ sư có quyền tạo và hợp nhất mã; hai người có quyền triển khai sản xuất; một quản trị viên có thể sửa pipeline và xem nhật ký. Trong một số đợt trực, kỹ sư phát triển được cấp quyền triển khai tạm thời. Quy trình yêu cầu phê duyệt thay đổi nhưng chưa quy định rõ người phê duyệt có thể là người tạo hay không. Nhật ký pipeline được lưu trong cùng hệ thống do quản trị viên pipeline quản lý.

**Yêu cầu:**

1. Xác định các tổ hợp nhiệm vụ và quyền có thể xung đột.
2. Đề xuất ma trận SoD cho đề xuất, phát triển, rà soát, kiểm thử, phê duyệt, triển khai và xác nhận.
3. Chỉ ra quyền nào cần tách trong công cụ mã nguồn, pipeline và môi trường sản xuất.
4. Đề xuất cách xử lý quyền triển khai tạm thời của kỹ sư phát triển.
5. Thiết kế biện pháp bảo vệ nhật ký để người quản trị pipeline không thể tự ý sửa hoặc xóa bằng chứng.
6. Xây quy trình emergency change có phê duyệt, ghi nhận và rà soát hồi cứu.
7. Xác định bằng chứng và chỉ số cần kiểm tra để xác nhận SoD hoạt động hiệu quả.

**Gợi ý phân tích:**

- Người tạo thay đổi không nên tự phê duyệt thay đổi của mình khi quy trình yêu cầu độc lập; cần xác định người phê duyệt theo thẩm quyền.
- Người có quyền sửa pipeline không nên là người duy nhất kiểm soát nhật ký của chính pipeline đó.
- Quyền triển khai tạm thời cần được cấp theo thời gian, giới hạn môi trường, ghi nhận lý do, phê duyệt và tự động thu hồi.
- Có thể lưu nhật ký ở hệ thống tập trung hoặc kho chỉ ghi, có quyền quản trị tách biệt và cảnh báo khi cấu hình logging thay đổi.
- Nếu nhóm ít người, có thể dùng phê duyệt từ chủ dịch vụ, rà soát độc lập sau triển khai, giám sát phiên và lấy mẫu kiểm tra để bù trừ.
- Kiểm tra mẫu thay đổi thực tế để đối chiếu danh tính trên ticket, repository, pipeline, môi trường sản xuất và hồ sơ phê duyệt.

## Ghi nhớ

- Segregation trong change là phân chia nhiệm vụ và quyền hạn quan trọng để giảm khả năng sai sót, lạm dụng và thay đổi trái phép.
- Cần xem xét phân tách giữa đề xuất, phê duyệt, phát triển, kiểm thử, triển khai, xác nhận và đóng thay đổi.
- Ma trận SoD xác định các tổ hợp nhiệm vụ không tương thích; RACI bổ sung trách nhiệm nhưng không thay thế kiểm tra xung đột quyền thực tế.
- SoD phải được thực thi trong cả quy trình và công cụ như repository, CI/CD, IAM và môi trường sản xuất.
- Standard, normal và emergency change có thể có mức phân tách khác nhau; thay đổi khẩn cấp vẫn cần phê duyệt phù hợp, ghi nhận và rà soát hồi cứu.
- Khi không thể phân tách hoàn toàn, cần biện pháp bù trừ độc lập, có bằng chứng, thời hạn và người phê duyệt.
- Bằng chứng gồm ma trận vai trò, quyền công cụ, hồ sơ thay đổi, lịch sử mã nguồn, nhật ký triển khai và hồ sơ ngoại lệ.
- Giám sát định kỳ giúp phát hiện quyền xung đột, triển khai ngoài quy trình và ngoại lệ quá hạn.

Phân tách nhiệm vụ giúp quản trị thay đổi có kiểm tra chéo và trách nhiệm rõ ràng. Khi được thiết kế theo mức rủi ro, thực thi trong công cụ và xác minh bằng bằng chứng vận hành, nguyên tắc này giảm nguy cơ thay đổi sai hoặc trái phép và hỗ trợ tổ chức duy trì tính an toàn, ổn định của hệ thống.
