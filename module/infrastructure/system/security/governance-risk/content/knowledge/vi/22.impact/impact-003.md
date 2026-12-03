# Impact đối với availability

Availability (tính sẵn sàng) là khả năng thông tin, hệ thống và dịch vụ được truy cập và sử dụng bởi chủ thể được phép vào thời điểm cần thiết. Khi đánh giá impact đối với availability, tổ chức xem xét hậu quả nếu tài sản hoặc dịch vụ không thể sử dụng, chỉ hoạt động một phần, phản hồi quá chậm hoặc không đáp ứng được nhu cầu nghiệp vụ trong một khoảng thời gian.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá tác động đến tính sẵn sàng giúp tổ chức xác định quy trình nào bị ảnh hưởng, mức gián đoạn có thể chấp nhận, thời gian cần phục hồi, nguồn lực cần ưu tiên và rủi ro còn lại sau các biện pháp bảo vệ. Đánh giá phải bắt đầu từ hoạt động và mục tiêu của tổ chức, sau đó liên kết đến hệ thống, dữ liệu, con người, nhà cung cấp và các phụ thuộc kỹ thuật.

Tính sẵn sàng không chỉ là máy chủ có bật hay không. Một hệ thống có thể vẫn phản hồi nhưng quá chậm để xử lý giao dịch; một ứng dụng có thể hoạt động nhưng không truy cập được cơ sở dữ liệu hoặc dịch vụ định danh; dữ liệu có thể tồn tại nhưng không thể khôi phục về trạng thái sử dụng được. Những trường hợp này đều có thể tạo ra tác động availability.

## 1. Hiểu đúng tác động đối với tính sẵn sàng

Tác động đối với availability là hậu quả đối với tổ chức khi người dùng hợp lệ không thể truy cập hoặc sử dụng tài sản, thông tin hay dịch vụ theo nhu cầu đã xác định.

Tình trạng mất sẵn sàng có thể biểu hiện theo nhiều cách:

- **Mất hoàn toàn:** dịch vụ ngừng hoạt động, không thể truy cập hoặc không thể xử lý yêu cầu.
- **Suy giảm một phần:** chỉ một chức năng, khu vực, nhóm người dùng hoặc một phần dữ liệu không sử dụng được.
- **Hiệu năng không đáp ứng:** hệ thống phản hồi chậm, quá tải hoặc xử lý không kịp nhu cầu nghiệp vụ.
- **Truy cập không ổn định:** dịch vụ liên tục ngắt quãng, gây lỗi hoặc buộc người dùng thực hiện lại giao dịch.
- **Không thể sử dụng an toàn:** hệ thống còn hoạt động nhưng phải cô lập để ngăn sự cố lan rộng, khiến dịch vụ tạm thời không sẵn sàng.
- **Không thể khôi phục đúng thời hạn:** bản sao lưu, hạ tầng dự phòng hoặc quy trình phục hồi không đáp ứng thời gian cần thiết.

Tác động không chỉ được đo bằng thời gian ngừng hệ thống. Một gián đoạn ngắn trong giờ cao điểm có thể nghiêm trọng hơn một gián đoạn dài ngoài giờ; một chức năng phụ trợ ngừng hoạt động có thể ít ảnh hưởng hơn một dịch vụ định danh được nhiều hệ thống phụ thuộc.

Câu hỏi trung tâm là: **Nếu tài sản hoặc dịch vụ không sẵn sàng, hoạt động nào bị ảnh hưởng, trong bao lâu, ở phạm vi nào và hậu quả sẽ tăng lên như thế nào theo thời gian?**

## 2. Phân biệt availability với confidentiality và integrity

Tính sẵn sàng là một thuộc tính trong bộ ba CIA cùng với tính bí mật và tính toàn vẹn.

| Thuộc tính | Câu hỏi bảo vệ | Ví dụ sự cố |
|---|---|---|
| Confidentiality – Tính bí mật | Ai có thể xem thông tin? | Dữ liệu khách hàng bị tiết lộ cho người không được phép |
| Integrity – Tính toàn vẹn | Thông tin có chính xác và không bị sửa đổi trái phép không? | Kết quả giao dịch bị thay đổi |
| Availability – Tính sẵn sàng | Người được phép có thể sử dụng thông tin và dịch vụ khi cần không? | Hệ thống thanh toán ngừng xử lý giao dịch |

Một sự kiện có thể ảnh hưởng đồng thời nhiều thuộc tính. Ransomware có thể mã hóa dữ liệu làm dịch vụ không sẵn sàng; nếu dữ liệu bị sửa đổi hoặc phá hủy, tính toàn vẹn cũng bị ảnh hưởng. Một cuộc tấn công từ chối dịch vụ có thể làm ứng dụng không truy cập được dù dữ liệu vẫn bí mật và nguyên vẹn.

Khi ghi nhận rủi ro, cần tách rõ các hậu quả theo từng thuộc tính để tránh bỏ sót hoặc tính trùng. Bài này tập trung vào hậu quả do mất hoặc suy giảm khả năng sử dụng. Tổ chức vẫn cần ghi nhận riêng các tác động về bí mật và toàn vẹn trong cùng kịch bản nếu chúng thực sự xảy ra.

## 3. Xác định dịch vụ và hoạt động nghiệp vụ phụ thuộc

Không thể đánh giá tác động availability chỉ bằng tên máy chủ hoặc ứng dụng. Trước hết cần xác định tài sản đó hỗ trợ hoạt động nào và hoạt động phụ thuộc vào nó đến mức nào.

Có thể bắt đầu bằng các câu hỏi:

- Dịch vụ được sử dụng để thực hiện quy trình nào?
- Ai sử dụng: nhân viên, khách hàng, đối tác hay cơ quan bên ngoài?
- Những thời điểm nào dịch vụ cần sẵn sàng nhất?
- Có thể tiếp tục làm việc thủ công hoặc dùng phương án thay thế không?
- Các quy trình khác có phụ thuộc vào dịch vụ này không?
- Gián đoạn có tạo ra tồn đọng, giao dịch bị bỏ lỡ hoặc công việc phải làm lại không?
- Khi dịch vụ hoạt động trở lại, có thể xử lý lượng công việc tồn đọng trong thời gian hợp lý không?

Ví dụ, hệ thống quản lý đơn hàng có thể phụ thuộc vào dịch vụ định danh, cơ sở dữ liệu, cổng thanh toán, DNS, mạng và nền tảng đám mây. Nếu chỉ đánh giá ứng dụng quản lý đơn hàng mà bỏ qua các thành phần phụ thuộc, tổ chức có thể đánh giá thấp tác động của sự cố ở một dịch vụ nền tảng.

Nên lập bản đồ quy trình – dịch vụ – tài sản – phụ thuộc. Bản đồ cần chỉ ra cả phụ thuộc kỹ thuật lẫn phụ thuộc nghiệp vụ, bao gồm nhà cung cấp, nhân sự chủ chốt, địa điểm và phương tiện liên lạc.

## 4. Các dạng hậu quả khi dịch vụ không sẵn sàng

Tác động availability có thể xuất hiện ở nhiều khía cạnh. Tổ chức cần xác định những khía cạnh liên quan thay vì chỉ dùng một con số tổn thất trực tiếp.

| Nhóm tác động | Hậu quả có thể xảy ra | Câu hỏi đánh giá |
|---|---|---|
| Hoạt động nghiệp vụ | Dừng xử lý, tồn đọng, giảm năng suất, sai lệch quy trình | Quy trình nào không thể tiếp tục và lượng công việc bị ảnh hưởng là bao nhiêu? |
| Khách hàng và người dùng | Không truy cập dịch vụ, bỏ giao dịch, tăng khiếu nại | Ai bị ảnh hưởng, số lượng và thời gian ảnh hưởng? |
| Tài chính | Mất doanh thu, chi phí khôi phục, làm thêm, thuê dịch vụ thay thế | Khoản tổn thất nào phát sinh và cách ước lượng ra sao? |
| Hợp đồng và dịch vụ | Không đạt SLA, vi phạm cam kết thời gian cung cấp | Cam kết nào bị ảnh hưởng và có điều khoản khắc phục nào? |
| Pháp lý và quản lý | Không thể thực hiện hoạt động hoặc nghĩa vụ đúng thời hạn | Nghĩa vụ nào phụ thuộc vào dịch vụ và có thời hạn bắt buộc không? |
| An toàn con người | Không truy cập được thông tin hoặc dịch vụ thiết yếu | Có thể ảnh hưởng đến sức khỏe, an toàn hoặc ứng cứu không? |
| Danh tiếng | Mất niềm tin, khách hàng rời bỏ, truyền thông tiêu cực | Sự cố có thể được nhìn nhận như thế nào và kéo dài bao lâu? |
| Dữ liệu và phục hồi | Mất thay đổi gần nhất, dữ liệu không nhất quán, phải nhập lại | Dữ liệu nào có thể mất hoặc cần tái tạo? |
| Chiến lược | Mất khả năng cung cấp sản phẩm hoặc đạt mục tiêu quan trọng | Mục tiêu dài hạn nào bị trì hoãn hoặc mất cơ hội? |

Không phải nhóm nào cũng cần quy đổi thành tiền. Một số tác động như an toàn con người, nghĩa vụ pháp lý hoặc mất khả năng thực hiện chức năng thiết yếu có thể cần ngưỡng riêng, ngay cả khi chi phí trực tiếp chưa xác định.

## 5. Đánh giá tác động theo thời gian gián đoạn

Tác động availability thường tăng theo thời gian. Trong giai đoạn đầu, tổ chức có thể sử dụng phương án dự phòng; sau đó tồn đọng tăng, khách hàng bị ảnh hưởng, cam kết bị vi phạm và khả năng phục hồi hoạt động suy giảm.

Có thể lập đường cong tác động theo các mốc thời gian:

- Ngay khi gián đoạn: người dùng không truy cập được, giao dịch mới bị dừng.
- Sau một khoảng ngắn: tồn đọng bắt đầu tăng, nhân viên chuyển sang xử lý thủ công.
- Sau thời gian dài hơn: phương án thay thế hết công suất, khách hàng bị ảnh hưởng rộng hơn.
- Khi vượt ngưỡng chịu đựng: tổ chức có thể vi phạm cam kết, mất dữ liệu hoặc không thể duy trì hoạt động.
- Sau khi khôi phục: cần thời gian đối soát, xử lý tồn đọng và đưa hoạt động trở lại bình thường.

Không nên giả định tác động tăng tuyến tính. Một dịch vụ có thể chịu được 30 phút gián đoạn nhưng hậu quả tăng rất nhanh khi vượt qua giờ chốt giao dịch hoặc thời hạn xử lý. Tổ chức cần xác định các mốc quan trọng theo quy trình thực tế.

Ví dụ, hệ thống đăng ký khám bệnh có thể có tác động thấp trong khung giờ ít người dùng nhưng tác động cao vào đầu buổi sáng khi lượng bệnh nhân đến đông. Đánh giá cần ghi rõ thời điểm, mùa vụ và điều kiện hoạt động.

## 6. Sử dụng BIA để hiểu mức độ quan trọng của dịch vụ

Business Impact Analysis (BIA – phân tích tác động kinh doanh) là hoạt động xác định hậu quả của gián đoạn đối với quy trình, dịch vụ và mục tiêu của tổ chức. BIA giúp làm rõ dịch vụ nào cần phục hồi trước, mức gián đoạn có thể chấp nhận và nguồn lực cần thiết.

BIA thường xem xét:

- Quy trình và dịch vụ quan trọng.
- Chủ sở hữu quy trình và các bên sử dụng.
- Tác động theo thời gian gián đoạn.
- Phụ thuộc vào hệ thống, dữ liệu, nhân sự, địa điểm và nhà cung cấp.
- Mức công suất tối thiểu cần duy trì.
- Thời gian phục hồi mục tiêu và mức mất dữ liệu có thể chấp nhận.
- Phương án thay thế và nguồn lực phục hồi.

BIA và đánh giá rủi ro liên quan chặt chẽ nhưng không giống nhau. BIA tập trung vào hậu quả của việc gián đoạn, còn đánh giá rủi ro xem xét kịch bản, nguyên nhân, khả năng xảy ra và kiểm soát. Kết quả BIA là đầu vào quan trọng để đánh giá impact đối với availability.

## 7. Các mốc thời gian quan trọng: MTPD, RTO và RPO

Ba khái niệm thường được dùng khi xác định yêu cầu phục hồi:

- **MTPD (Maximum Tolerable Period of Disruption):** khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu trước khi hậu quả trở nên không thể chấp nhận đối với hoạt động hoặc mục tiêu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục sản phẩm, dịch vụ hoặc hoạt động sau gián đoạn.
- **RPO (Recovery Point Objective):** điểm phục hồi mục tiêu, thể hiện khoảng thời gian dữ liệu có thể bị mất khi khôi phục.

Ví dụ, một quy trình có MTPD là 12 giờ, tổ chức có thể đặt RTO là 6 giờ để có khoảng đệm cho việc kiểm tra và xử lý tồn đọng. Nếu RPO là 1 giờ, phương án sao lưu và phục hồi cần hỗ trợ giới hạn mất dữ liệu tương ứng.

RTO cần được xác định đủ ngắn để hoạt động được khôi phục trước khi vượt MTPD, có tính đến thời gian kiểm tra, đồng bộ và đưa dịch vụ trở lại trạng thái sử dụng. RPO không phải thời gian khôi phục; nó mô tả mức dữ liệu có thể bị mất theo thời điểm phục hồi.

Các mục tiêu này phải được xác định theo nhu cầu nghiệp vụ và khả năng thực tế. Không nên chọn một RTO hoặc RPO giống nhau cho mọi hệ thống chỉ để thuận tiện quản lý.

## 8. Xác định MBCO và mức hoạt động tối thiểu

MBCO (Minimum Business Continuity Objective – mục tiêu duy trì hoạt động kinh doanh tối thiểu) mô tả mức sản phẩm hoặc dịch vụ tối thiểu mà tổ chức cần duy trì trong thời gian gián đoạn.

Ví dụ, khi hệ thống thanh toán trực tuyến gặp sự cố, doanh nghiệp có thể duy trì một phần giao dịch qua kênh dự phòng với giới hạn giao dịch và phạm vi khách hàng nhất định. MBCO giúp tổ chức xác định mức dịch vụ cần thiết trong giai đoạn khẩn cấp, thay vì giả định phải khôi phục toàn bộ chức năng ngay lập tức.

Khi xác định MBCO, cần làm rõ:

- Chức năng nào phải duy trì trước.
- Nhóm người dùng hoặc khách hàng nào được ưu tiên.
- Công suất tối thiểu cần đáp ứng.
- Dữ liệu nào cần có để vận hành an toàn.
- Nguồn lực, nhân sự và phương án thay thế.
- Điều kiện và thời điểm quay lại hoạt động bình thường.

MBCO cần phù hợp với MTPD, RTO và các cam kết dịch vụ. Nếu mức hoạt động tối thiểu không đáp ứng nhu cầu thiết yếu hoặc tạo ra rủi ro mới, phương án dự phòng cần được thiết kế lại.

## 9. Đánh giá phạm vi ảnh hưởng

Cùng một khoảng thời gian gián đoạn có thể gây hậu quả khác nhau tùy phạm vi. Người đánh giá nên xác định:

- Số lượng người dùng, khách hàng hoặc đơn vị bị ảnh hưởng.
- Khu vực địa lý, chi nhánh hoặc thị trường bị ảnh hưởng.
- Số hệ thống và quy trình phụ thuộc bị gián đoạn.
- Tỷ lệ chức năng còn hoạt động.
- Khả năng chuyển sang kênh hoặc hệ thống thay thế.
- Mức độ ảnh hưởng đến đối tác và nhà cung cấp.
- Khả năng lan truyền từ một thành phần sang toàn bộ dịch vụ.

Có thể phân biệt gián đoạn cục bộ, một phần, diện rộng và toàn tổ chức. Tuy nhiên, phạm vi lớn không phải lúc nào cũng đồng nghĩa tác động cao nhất; một dịch vụ nhỏ nhưng thiết yếu cho an toàn con người hoặc hoạt động bắt buộc vẫn có thể có mức tác động nghiêm trọng.

Hãy xác định phạm vi theo kết quả thực tế mà quy trình cần đạt, không chỉ theo số lượng máy chủ hoặc thiết bị gặp sự cố.

## 10. Xác định nguyên nhân mất availability

Để đánh giá tác động, cần hiểu các sự kiện có thể khiến tài sản không sẵn sàng. Nguyên nhân có thể đến từ cố ý, vô ý, lỗi kỹ thuật hoặc bên ngoài tổ chức.

| Nhóm nguyên nhân | Ví dụ |
|---|---|
| Tấn công có chủ đích | DDoS, ransomware, phá hoại, chiếm quyền quản trị |
| Lỗi con người | Xóa nhầm dữ liệu, cấu hình sai, thao tác thay đổi không đúng |
| Lỗi phần cứng | Hỏng ổ đĩa, máy chủ, thiết bị mạng hoặc nguồn điện |
| Lỗi phần mềm | Lỗi ứng dụng, bản vá gây lỗi, lỗi cơ sở dữ liệu |
| Quá tải | Lượng truy cập vượt năng lực, thiếu tài nguyên hoặc mở rộng không kịp |
| Mạng và kết nối | Mất đường truyền, lỗi DNS, định tuyến hoặc kết nối giữa vùng |
| Nhà cung cấp | Cloud, SaaS, trung tâm dữ liệu hoặc dịch vụ bên ngoài ngừng hoạt động |
| Môi trường vật lý | Cháy, ngập, mất điện, nhiệt độ hoặc sự cố địa điểm |
| Nhân sự và quy trình | Thiếu người có kỹ năng, không có người trực hoặc quy trình phục hồi không rõ |
| Phụ thuộc dùng chung | Dịch vụ định danh, lưu trữ, giám sát hoặc nguồn điện dùng chung gặp lỗi |

Không nên chỉ đánh giá nguyên nhân đã từng xảy ra. Cần xem xét các kịch bản có thể xảy ra trong bối cảnh hiện tại và phụ thuộc của tổ chức.

## 11. Viết kịch bản rủi ro availability

Một kịch bản rõ ràng giúp liên kết nguyên nhân với hậu quả. Có thể sử dụng cấu trúc:

**Nguồn đe dọa hoặc sự kiện → điểm yếu/điều kiện → tài sản hoặc dịch vụ → trạng thái mất sẵn sàng → tác động nghiệp vụ.**

Ví dụ:

> Một lỗi cấu hình trong quá trình cập nhật mạng làm mất kết nối giữa ứng dụng đặt hàng và cơ sở dữ liệu. Do không có đường kết nối dự phòng đã được kiểm thử, khách hàng không thể gửi đơn hàng trong giờ cao điểm. Đơn hàng tồn đọng, doanh thu bị trì hoãn và bộ phận hỗ trợ phải xử lý khiếu nại tăng cao.

Kịch bản này xác định:

- Sự kiện: thay đổi cấu hình mạng gây mất kết nối.
- Điểm yếu: không có đường dự phòng đã được kiểm thử.
- Tài sản: ứng dụng đặt hàng và cơ sở dữ liệu.
- Hậu quả availability: dịch vụ không xử lý được giao dịch.
- Tác động: tồn đọng đơn hàng, doanh thu trì hoãn và tăng chi phí hỗ trợ.

Tránh viết kịch bản chỉ là “hệ thống bị downtime” hoặc “có thể mất dịch vụ”. Cần nêu rõ hoạt động bị ảnh hưởng, thời gian và hệ quả.

## 12. Đánh giá khả năng duy trì phương án thay thế

Phương án thay thế có thể giảm tác động khi hệ thống chính không sẵn sàng, nhưng chỉ khi phương án đó thực sự có thể sử dụng trong điều kiện cần thiết.

Các phương án có thể gồm:

- Xử lý thủ công bằng biểu mẫu hoặc danh sách ngoại tuyến.
- Chuyển sang địa điểm hoặc trung tâm vận hành dự phòng.
- Sử dụng hạ tầng dự phòng hoặc vùng triển khai khác.
- Chuyển sang nhà cung cấp hoặc kênh dịch vụ thay thế.
- Giảm chức năng để duy trì MBCO.
- Ưu tiên nhóm khách hàng hoặc giao dịch thiết yếu.

Cần xác minh:

- Phương án có được tài liệu hóa và người dùng biết cách kích hoạt không?
- Có đủ nhân sự, thiết bị, dữ liệu và quyền truy cập không?
- Công suất có đủ cho khối lượng tối thiểu không?
- Phương án có phụ thuộc vào cùng hệ thống hoặc nhà cung cấp gặp sự cố không?
- Có rủi ro bảo mật hoặc sai sót khi xử lý thủ công không?
- Đã được diễn tập và cập nhật sau diễn tập chưa?

Một kế hoạch dự phòng chỉ tồn tại trên tài liệu không đủ để giảm mức tác động. Nếu phương án thủ công không thể đáp ứng số lượng giao dịch hoặc không có cơ chế đối soát, tác động thực tế có thể vẫn cao.

## 13. Xem xét phụ thuộc và tác động dây chuyền

Dịch vụ thường được xây dựng từ nhiều thành phần. Một thành phần có thể hỗ trợ nhiều dịch vụ khác nhau. Sự cố ở thành phần dùng chung có thể tạo ra tác động lan rộng.

Ví dụ, dịch vụ định danh tập trung có thể phục vụ email, VPN, hệ thống nhân sự và ứng dụng nghiệp vụ. Nếu dịch vụ định danh không sẵn sàng, nhiều hệ thống vẫn hoạt động về mặt kỹ thuật nhưng người dùng không thể đăng nhập.

Khi đánh giá, cần lập sơ đồ phụ thuộc và xác định:

- Thành phần kỹ thuật thiết yếu.
- Dịch vụ bên ngoài và nhà cung cấp.
- Nhân sự hoặc nhóm chuyên môn không thể thay thế ngay.
- Dữ liệu, khóa, chứng thư và thông tin cấu hình cần để phục hồi.
- Đường truyền, nguồn điện, địa điểm và môi trường.
- Điểm lỗi đơn (single point of failure).
- Phụ thuộc chung có thể gây gián đoạn đồng thời.

Cần tránh giả định rằng hai hệ thống dự phòng là độc lập nếu chúng dùng chung nguồn điện, tài khoản quản trị, mạng hoặc nhà cung cấp. Rủi ro tập trung có thể làm mất tác dụng của nhiều phương án dự phòng.

## 14. Đánh giá tác động tài chính của gián đoạn

Tổn thất tài chính có thể gồm chi phí trực tiếp và gián tiếp. Cần chọn cách tính phù hợp với hoạt động và tránh tính trùng.

| Khoản tổn thất | Ví dụ |
|---|---|
| Doanh thu hoặc biên lợi nhuận mất đi | Giao dịch không thể thực hiện trong thời gian gián đoạn |
| Chi phí phục hồi | Nhân sự, chuyên gia, phần cứng, phần mềm và dịch vụ khôi phục |
| Chi phí xử lý thủ công | Làm thêm, nhập liệu lại, đối soát và xử lý tồn đọng |
| Chi phí khách hàng | Hỗ trợ, bồi hoàn, hoàn tiền hoặc chiết khấu |
| Chi phí hợp đồng | Khoản phạt hoặc bồi thường có căn cứ theo điều khoản |
| Chi phí bên thứ ba | Thuê dịch vụ thay thế hoặc hỗ trợ khẩn cấp |
| Chi phí kéo dài | Mất khách hàng, chậm giao hàng hoặc giảm năng suất sau khi khôi phục |

Có thể ước lượng tổn thất theo thời gian gián đoạn:

\[
\text{Tổn thất gián đoạn} \approx
\text{Chi phí hoặc biên lợi nhuận mất đi theo thời gian}
+ \text{Chi phí ứng phó và phục hồi}
\]

Đây là cách mô hình hóa đơn giản. Thực tế có thể có chi phí cố định, chi phí tăng theo thời gian, ngưỡng phát sinh phạt hoặc hậu quả tăng đột biến sau một mốc. Không nên nhân doanh thu bình quân theo giờ với toàn bộ thời gian gián đoạn nếu đơn hàng có thể được xử lý bù sau đó; cần phân biệt doanh thu trì hoãn và doanh thu thực sự mất.

## 15. Đánh giá tác động đến khách hàng, nhân viên và bên liên quan

Availability ảnh hưởng trực tiếp đến khả năng thực hiện cam kết với người dùng. Cần xác định ai bị ảnh hưởng và mức độ thiết yếu của dịch vụ đối với họ.

Các câu hỏi cần xem xét:

- Khách hàng có thể tiếp tục sử dụng dịch vụ bằng kênh khác không?
- Có giao dịch, yêu cầu hoặc hồ sơ nào bị mất hoặc phải nhập lại không?
- Có nhóm khách hàng dễ bị ảnh hưởng hơn do không có phương án thay thế không?
- Nhân viên có thể tiếp tục công việc bằng quy trình dự phòng không?
- Đối tác có bị gián đoạn chuỗi cung ứng hoặc xử lý giao dịch không?
- Dịch vụ có liên quan đến chăm sóc sức khỏe, an toàn hoặc ứng cứu khẩn cấp không?
- Có cam kết thời gian phản hồi hoặc cung cấp dịch vụ cần đáp ứng không?

Một hệ thống đặt lịch có thể không tạo ra tổn thất tài chính lớn khi ngừng trong thời gian ngắn, nhưng nếu người dùng không thể đặt lịch khám hoặc nhận thông tin y tế cần thiết, tác động đến họ có thể nghiêm trọng. Do đó, không nên chỉ dùng chi phí để xếp mức tác động.

## 16. Xây dựng thang mức độ tác động availability

Tổ chức cần xây dựng thang đánh giá thống nhất. Mỗi mức nên có mô tả theo thời gian gián đoạn, phạm vi, khả năng thay thế, hậu quả nghiệp vụ và nghĩa vụ.

Ví dụ minh họa:

| Mức | Mô tả tác động | Dấu hiệu tham khảo |
|---|---|---|
| 1 – Không đáng kể | Gián đoạn rất ngắn, ít người dùng bị ảnh hưởng, có thể tự phục hồi hoặc dùng phương án thay thế dễ dàng | Không tạo tồn đọng đáng kể, không ảnh hưởng mục tiêu chính |
| 2 – Thấp | Một chức năng hoặc nhóm nhỏ bị ảnh hưởng trong thời gian ngắn | Có thể xử lý bù, chi phí và khiếu nại hạn chế |
| 3 – Trung bình | Một quy trình hoặc đơn vị bị gián đoạn đáng kể | Tồn đọng tăng, cần điều phối nguồn lực và thông báo người dùng |
| 4 – Cao | Dịch vụ quan trọng hoặc nhiều đơn vị bị ảnh hưởng trong thời gian vượt ngưỡng vận hành thông thường | Có nguy cơ vi phạm cam kết, mất doanh thu hoặc ảnh hưởng mục tiêu quan trọng |
| 5 – Nghiêm trọng | Dịch vụ thiết yếu hoặc nhiều quy trình trọng yếu không thể hoạt động; hậu quả lớn hoặc kéo dài | Có thể ảnh hưởng an toàn con người, nghĩa vụ trọng yếu hoặc khả năng duy trì hoạt động |

Các mức thời gian cụ thể phải do tổ chức xác định dựa trên BIA, MTPD, RTO, SLA và yêu cầu áp dụng. Không nên lấy ví dụ của một ngành rồi dùng nguyên xi cho mọi hệ thống.

Nếu tổ chức sử dụng ma trận likelihood × impact, cần bảo đảm thang impact availability được mô tả độc lập và nhất quán. Một mức tác động có thể được quyết định bởi hậu quả nghiêm trọng nhất trong các tiêu chí đã định, thay vì lấy trung bình khiến tác động nghiêm trọng bị che khuất.

## 17. Phân biệt thời gian gián đoạn với mức tác động

Thời gian là yếu tố quan trọng nhưng không đủ để xác định impact. Cần xem xét bối cảnh và mức độ thiết yếu.

| Tình huống | Thời gian | Tác động có thể |
|---|---:|---|
| Cổng thông tin nội bộ ngừng ngoài giờ | 2 giờ | Thấp nếu không có quy trình khẩn cấp phụ thuộc |
| Hệ thống thanh toán ngừng trong giờ cao điểm | 30 phút | Cao nếu giao dịch không có kênh thay thế |
| Dịch vụ định danh tập trung ngừng | 45 phút | Cao nếu nhiều hệ thống không thể đăng nhập |
| Kho dữ liệu báo cáo ngừng cuối tuần | 8 giờ | Có thể thấp hoặc trung bình nếu chưa đến hạn báo cáo |
| Hệ thống điều phối cấp cứu không sẵn sàng | 10 phút | Có thể nghiêm trọng do ảnh hưởng an toàn con người |

Các ví dụ chỉ minh họa. Mức tác động cần căn cứ vào hoạt động, người dùng, thời điểm và phương án thay thế của tổ chức.

## 18. Liên kết impact với RTO, RPO và năng lực phục hồi

Kết quả đánh giá impact giúp xác định yêu cầu phục hồi. Nếu tác động tăng nhanh theo thời gian, tổ chức cần RTO ngắn hơn và nguồn lực phục hồi ưu tiên hơn.

Cần kiểm tra tính khả thi của mục tiêu:

- RTO có ngắn hơn MTPD đủ để còn thời gian kiểm tra và khôi phục hoạt động không?
- RPO có phù hợp với mức mất dữ liệu mà quy trình có thể chấp nhận không?
- Có thể phục hồi dữ liệu và dịch vụ trong điều kiện mất hệ thống chính không?
- Nhân sự có đủ kỹ năng và quyền truy cập để thực hiện phục hồi không?
- Nhà cung cấp có cam kết và bằng chứng đáp ứng không?
- Các phụ thuộc có cùng đáp ứng thời gian phục hồi không?
- Có thể duy trì MBCO trong khi khôi phục đầy đủ không?

Không nên đặt RTO cho ứng dụng mà không xem xét thời gian phục hồi cơ sở dữ liệu, mạng, danh tính, khóa mã hóa và dịch vụ phụ thuộc. Thời gian phục hồi đầu cuối bị chi phối bởi thành phần chậm nhất hoặc phụ thuộc chưa sẵn sàng.

## 19. Đánh giá kiểm soát làm giảm tác động availability

Một số kiểm soát chủ yếu giảm khả năng xảy ra; một số khác làm giảm tác động hoặc thời gian gián đoạn. Khi đánh giá impact, cần xác định kiểm soát đang tác động vào phần nào.

| Kiểm soát | Cách có thể giảm tác động availability | Điều cần xác minh |
|---|---|---|
| Dự phòng hạ tầng | Chuyển dịch vụ sang thành phần khác khi lỗi | Tính độc lập, khả năng chuyển đổi và kết quả kiểm thử |
| Sao lưu và khôi phục | Khôi phục dữ liệu sau mất mát hoặc mã hóa | Phạm vi, tính toàn vẹn, thời gian khôi phục và kiểm thử |
| Giám sát và cảnh báo | Phát hiện sớm và rút ngắn thời gian xử lý | Độ bao phủ, người trực và thời gian phản ứng |
| Kế hoạch liên tục kinh doanh | Duy trì hoạt động tối thiểu khi hệ thống chính ngừng | Năng lực, nhân sự, dữ liệu và diễn tập |
| Phân đoạn mạng | Hạn chế sự cố lan rộng sang dịch vụ khác | Ranh giới, quy tắc và thử nghiệm |
| Quản lý thay đổi | Giảm lỗi do thay đổi không kiểm soát | Phê duyệt, kiểm thử, triển khai và quay lui |
| Hợp đồng nhà cung cấp | Tạo cơ chế hỗ trợ và khôi phục | SLA, trách nhiệm, báo cáo và khả năng thực thi |
| Diễn tập sự cố | Cải thiện phối hợp và giảm thời gian phục hồi | Kết quả diễn tập và hành động khắc phục |

Không nên tự động giảm mức impact chỉ vì có kiểm soát. Cần xác minh kiểm soát đã triển khai, hoạt động đúng phạm vi và có khả năng đạt kết quả trong tình huống thực tế. Nếu kiểm soát chỉ giảm khả năng xảy ra mà không làm thay đổi hậu quả khi sự kiện xảy ra, mức impact có thể không đổi dù mức rủi ro tổng thể giảm.

## 20. Đánh giá rủi ro tập trung và sự cố đồng thời

Tính sẵn sàng có thể bị ảnh hưởng bởi sự phụ thuộc dùng chung. Nhiều dịch vụ tưởng như độc lập có thể cùng dựa vào một nhà cung cấp đám mây, vùng địa lý, hệ thống DNS, dịch vụ định danh hoặc đường truyền.

Khi đánh giá, cần xem xét:

- Có bao nhiêu dịch vụ dùng chung một thành phần?
- Thành phần dùng chung có vùng dự phòng thực sự độc lập không?
- Sự cố tại một nhà cung cấp có ảnh hưởng nhiều quy trình cùng lúc không?
- Nguồn điện, mạng và địa điểm dự phòng có tách biệt không?
- Có khả năng xảy ra sự cố diện rộng vượt năng lực phục hồi nội bộ không?
- Các phương án thay thế có cùng phụ thuộc vào một nhà cung cấp không?

Ví dụ, tổ chức triển khai ứng dụng ở hai vùng nhưng cả hai vùng dùng chung dịch vụ định danh và cấu hình mạng trung tâm. Khi dịch vụ định danh gặp sự cố, cả hai vùng có thể không phục vụ được người dùng. Vì vậy, kiến trúc có nhiều vùng không tự động đồng nghĩa với khả năng sẵn sàng đầu cuối cao.

Cần xem xét cả rủi ro tương quan và kịch bản có nhiều sự cố cùng lúc, đặc biệt khi các dịch vụ thiết yếu cùng phụ thuộc một thành phần.

## 21. Ví dụ thực hành: Tác động availability của hệ thống thanh toán

Một doanh nghiệp bán lẻ sử dụng hệ thống thanh toán trực tuyến để xử lý giao dịch tại website và ứng dụng di động. Hệ thống phụ thuộc vào nền tảng đám mây, cơ sở dữ liệu giao dịch, dịch vụ định danh, DNS và cổng thanh toán của đối tác.

**Bước 1 – Xác định hoạt động:** khách hàng cần thanh toán để hoàn tất đơn hàng; bộ phận vận hành cần tra cứu giao dịch và đối soát.

**Bước 2 – Xác định kịch bản:** sự cố mạng tại vùng triển khai làm ứng dụng không kết nối được cơ sở dữ liệu trong giờ cao điểm.

**Bước 3 – Xác định phạm vi:** website và ứng dụng đều bị ảnh hưởng; nhân viên hỗ trợ không thể tra cứu một số giao dịch; kênh tại cửa hàng có thể vẫn hoạt động.

**Bước 4 – Phân tích theo thời gian:** trong thời gian đầu, đơn hàng bị treo; sau đó lượng khách hàng bỏ giao dịch và khiếu nại tăng; nếu gián đoạn vượt thời gian chịu đựng, doanh nghiệp có thể mất doanh thu và vi phạm cam kết dịch vụ.

**Bước 5 – Xem xét phương án thay thế:** chuyển sang vùng dự phòng, xử lý giao dịch theo kênh khác hoặc tạm lưu yêu cầu. Cần xác minh các phương án này không phụ thuộc cùng thành phần lỗi.

**Bước 6 – Xác định mục tiêu:** BIA xác định MTPD, RTO, RPO và MBCO phù hợp với giờ cao điểm và khả năng đối soát.

**Bước 7 – Xếp mức tác động:** sử dụng tiêu chí nội bộ về thời gian, phạm vi, khách hàng, tài chính và cam kết hợp đồng. Nếu có nguy cơ vượt ngưỡng, báo cáo cấp quản trị.

**Bước 8 – Lưu bằng chứng:** hồ sơ BIA, sơ đồ phụ thuộc, báo cáo giám sát, kết quả diễn tập chuyển vùng, kết quả kiểm thử khôi phục và dữ liệu giao dịch bị ảnh hưởng.

Ví dụ cho thấy cùng một sự cố kỹ thuật có thể tạo ra nhiều mức tác động tùy thời điểm, phạm vi và khả năng thay thế.

## 22. Ví dụ thực hành: Tác động availability của hệ thống khám chữa bệnh

Một cơ sở y tế sử dụng hệ thống hồ sơ bệnh án điện tử, đặt lịch, xét nghiệm và kê đơn. Các hệ thống hỗ trợ bác sĩ và nhân viên y tế tiếp cận thông tin phục vụ chăm sóc bệnh nhân.

Nếu hệ thống hồ sơ bệnh án không sẵn sàng, tác động có thể gồm:

- Nhân viên không xem được tiền sử, dị ứng hoặc kết quả xét nghiệm.
- Quy trình tiếp nhận và điều trị chậm lại.
- Phải chuyển sang hồ sơ giấy hoặc quy trình dự phòng.
- Tăng nguy cơ nhầm lẫn khi nhập lại dữ liệu.
- Khó phối hợp giữa các khoa và cơ sở.
- Có thể ảnh hưởng an toàn người bệnh nếu thông tin thiết yếu không truy cập được đúng lúc.

Đánh giá cần xác định nhóm chức năng nào phải phục hồi trước, thông tin nào cần có sẵn ngoại tuyến, quy trình khẩn cấp nào được kích hoạt và ai có quyền quyết định chuyển sang phương án dự phòng. Tác động đến an toàn người bệnh cần được xem xét riêng, không chỉ quy đổi thành chi phí hoặc số giờ ngừng dịch vụ.

Phương án dự phòng cần được diễn tập với nhân viên thực tế. Nếu biểu mẫu giấy không cập nhật hoặc không có quy trình nhập bù và đối soát sau khi hệ thống phục hồi, phương án thay thế có thể tạo thêm rủi ro toàn vẹn dữ liệu.

## 23. Bằng chứng cần thu thập khi đánh giá impact availability

Để kết luận có căn cứ, người đánh giá cần thu thập bằng chứng về hoạt động, phụ thuộc, hậu quả và khả năng phục hồi.

| Nhóm bằng chứng | Ví dụ | Mục đích |
|---|---|---|
| BIA và phân loại dịch vụ | Hồ sơ BIA, danh mục dịch vụ trọng yếu | Xác định hoạt động và mức quan trọng |
| Sơ đồ phụ thuộc | Kiến trúc, luồng dữ liệu, danh sách nhà cung cấp | Nhận diện điểm lỗi và phụ thuộc |
| Dữ liệu vận hành | Nhật ký giám sát, sự cố, thời gian downtime | Xác định tần suất và thời lượng gián đoạn |
| Dữ liệu nghiệp vụ | Số giao dịch, tồn đọng, doanh thu hoặc yêu cầu bị ảnh hưởng | Ước lượng hậu quả thực tế |
| SLA và hợp đồng | Cam kết thời gian sẵn sàng, hỗ trợ và phục hồi | Xác định nghĩa vụ và ngưỡng dịch vụ |
| Kế hoạch liên tục | BCP, DR plan, runbook và phương án thay thế | Xác định cách duy trì và phục hồi |
| Kết quả diễn tập | Biên bản, thời gian thực tế, vấn đề phát hiện | Xác minh khả năng thực hiện |
| Hồ sơ sao lưu | Báo cáo tác vụ, kiểm thử restore, RPO thực tế | Đánh giá khả năng phục hồi dữ liệu |
| Hồ sơ thay đổi | Phê duyệt, kiểm thử, rollback và sự cố sau thay đổi | Xác định rủi ro do thay đổi |
| Báo cáo nhà cung cấp | Sự cố dịch vụ, RCA, SLA report | Đánh giá phụ thuộc bên ngoài |

Bằng chứng cần có nguồn, thời điểm, phạm vi và người chịu trách nhiệm. Một báo cáo uptime tổng hợp có thể không phản ánh trải nghiệm người dùng hoặc chức năng nghiệp vụ. Cần đối chiếu với giao dịch thất bại, ticket hỗ trợ và dữ liệu từ các đơn vị sử dụng.

## 24. Chỉ số theo dõi availability

Chỉ số giúp tổ chức nhận biết xu hướng và xác minh mức sẵn sàng. Cần chọn chỉ số phù hợp với dịch vụ và mục tiêu nghiệp vụ.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Uptime/downtime | Thời gian dịch vụ hoạt động hoặc ngừng | Cần định nghĩa rõ cách tính và phạm vi đo |
| Availability percentage | Tỷ lệ thời gian dịch vụ sẵn sàng trong kỳ | Không phản ánh đầy đủ hiệu năng và chất lượng giao dịch |
| MTTR (Mean Time to Restore/Repair) | Thời gian trung bình để khôi phục hoặc sửa chữa theo định nghĩa tổ chức | Cần phân biệt thời gian phát hiện, xử lý và phục hồi |
| MTTD (Mean Time to Detect) | Thời gian trung bình để phát hiện sự cố | Phát hiện chậm có thể kéo dài tác động |
| Số sự cố và thời lượng | Tần suất và thời gian gián đoạn | Cần phân loại mức độ và nguyên nhân |
| Tỷ lệ giao dịch thành công | Phản ánh khả năng hoàn thành chức năng nghiệp vụ | Có thể phát hiện suy giảm khi hệ thống vẫn “up” |
| RTO/RPO thực tế | Kết quả so với mục tiêu phục hồi | Cần kiểm thử và ghi nhận điều kiện |
| Backlog recovery time | Thời gian xử lý tồn đọng sau khôi phục | Đánh giá thời điểm hoạt động trở lại bình thường |

Tỷ lệ availability thường được tính theo công thức:

\[
\text{Availability (\%)} =
\frac{\text{Thời gian dịch vụ sẵn sàng}}
{\text{Tổng thời gian đo}}
\times 100
\]

Tổ chức cần định nghĩa thời gian bảo trì theo kế hoạch, thời gian loại trừ, vùng đo và cách xử lý gián đoạn một phần. Một dịch vụ có tỷ lệ uptime cao vẫn có thể gây tác động lớn nếu lỗi xảy ra đúng thời điểm quan trọng hoặc các giao dịch không hoàn tất.

Không nên tối ưu chỉ số kỹ thuật mà bỏ qua trải nghiệm và kết quả nghiệp vụ. Chỉ số giao dịch thành công, thời gian phản hồi và tồn đọng có thể phản ánh availability theo góc nhìn người dùng tốt hơn một phép đo máy chủ đơn lẻ.

## 25. Quy trình đánh giá impact đối với availability

Một quy trình thực hành có thể triển khai như sau:

1. Xác định dịch vụ, tài sản và mục tiêu cần đánh giá.
2. Xác định quy trình nghiệp vụ và người dùng phụ thuộc.
3. Lập sơ đồ các thành phần, nhà cung cấp và phụ thuộc.
4. Xây dựng kịch bản mất hoặc suy giảm availability.
5. Xác định phạm vi và thời điểm có thể bị ảnh hưởng.
6. Phân tích hậu quả theo thời gian gián đoạn.
7. Xem xét tài chính, khách hàng, hợp đồng, pháp lý, an toàn và danh tiếng.
8. Xác định MTPD, RTO, RPO và MBCO dựa trên BIA.
9. Đánh giá phương án thay thế và năng lực phục hồi.
10. Áp dụng thang tác động đã được phê duyệt.
11. Kiểm tra bằng chứng, giả định và giới hạn.
12. Ghi kết quả, chủ sở hữu, hành động và thời điểm rà soát.

~~~mermaid
flowchart TD
    A[Xác định dịch vụ và mục tiêu] --> B[Lập bản đồ quy trình và phụ thuộc]
    B --> C[Viết kịch bản mất availability]
    C --> D[Đánh giá phạm vi và thời gian]
    D --> E[Phân tích hậu quả theo các khía cạnh]
    E --> F[Xác định MTPD, RTO, RPO và MBCO]
    F --> G[Đánh giá phương án thay thế và phục hồi]
    G --> H[Áp dụng thang impact]
    H --> I[Kiểm tra bằng chứng và giả định]
    I --> J[Ghi nhận, báo cáo và rà soát]
~~~

Quy trình cần có sự tham gia của chủ sở hữu nghiệp vụ, chủ sở hữu hệ thống, vận hành, an toàn thông tin, quản lý liên tục kinh doanh và nhà cung cấp khi có liên quan. Người đánh giá kỹ thuật không nên tự quyết định mức tác động nghiệp vụ nếu chưa có xác nhận của chủ sở hữu quy trình.

## 26. Những sai lầm thường gặp

- Đánh giá availability chỉ bằng uptime của máy chủ.
- Coi mọi gián đoạn có cùng thời lượng là có cùng mức tác động.
- Không xác định quy trình nghiệp vụ và người dùng phụ thuộc.
- Bỏ qua thời điểm cao điểm, mùa vụ và thời hạn quan trọng.
- Không lập bản đồ dịch vụ nền tảng và nhà cung cấp.
- Giả định hệ thống dự phòng độc lập dù dùng chung thành phần.
- Coi kế hoạch DR là bằng chứng đủ về khả năng phục hồi.
- Đặt RTO/RPO mà không dựa trên BIA và năng lực thực tế.
- Chỉ tính tổn thất doanh thu, bỏ qua an toàn con người, hợp đồng và nghĩa vụ.
- Không đánh giá tồn đọng và thời gian đưa hoạt động trở lại bình thường.
- Giảm impact chỉ vì có kiểm soát trên tài liệu mà chưa thử nghiệm.
- Dùng chỉ số kỹ thuật thay cho kết quả nghiệp vụ.
- Không cập nhật đánh giá sau thay đổi kiến trúc, nhà cung cấp hoặc quy trình.

## 27. Danh sách tự rà soát khi đánh giá impact availability

| Câu hỏi | Bằng chứng hoặc hành động gợi ý |
|---|---|
| Dịch vụ và quy trình nghiệp vụ đã được xác định chưa? | Danh mục dịch vụ và hồ sơ BIA |
| Người dùng và phạm vi ảnh hưởng đã rõ chưa? | Nhóm người dùng, đơn vị, khu vực và khối lượng giao dịch |
| Kịch bản mất availability có cụ thể không? | Sự kiện, điểm yếu, tài sản và hậu quả |
| Đã xem xét suy giảm một phần và hiệu năng chưa? | SLI, tỷ lệ giao dịch thành công và thời gian phản hồi |
| Tác động theo thời gian đã được phân tích chưa? | Đường cong tác động và các mốc nghiệp vụ |
| Phụ thuộc và điểm lỗi đơn đã được nhận diện chưa? | Sơ đồ kiến trúc, nhà cung cấp và dịch vụ dùng chung |
| MTPD, RTO, RPO và MBCO có căn cứ không? | BIA, yêu cầu nghiệp vụ và kết quả thử nghiệm |
| Phương án thay thế có thể sử dụng thực tế không? | Diễn tập, công suất và bằng chứng vận hành |
| Tác động tài chính và phi tài chính đã được xem xét chưa? | Dữ liệu tổn thất, khách hàng, hợp đồng và an toàn |
| Thang impact có được áp dụng nhất quán không? | Tiêu chí và ma trận đã phê duyệt |
| Kiểm soát có được xác minh không? | Kết quả chuyển đổi, khôi phục và giám sát |
| Bằng chứng có đủ và truy xuất được không? | Log, ticket, báo cáo, hồ sơ BIA và người xác nhận |
| Có sự kiện nào cần kích hoạt đánh giá lại không? | Thay đổi, sự cố, diễn tập hoặc thay đổi nghĩa vụ |

## 28. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích availability và phân biệt tác động availability với confidentiality và integrity.
2. Xác định quy trình, dịch vụ, tài sản và người dùng phụ thuộc.
3. Nhận diện các dạng mất hoặc suy giảm tính sẵn sàng.
4. Phân tích hậu quả theo thời gian, phạm vi và các khía cạnh nghiệp vụ.
5. Sử dụng BIA để xác định mức độ quan trọng và yêu cầu phục hồi.
6. Phân biệt MTPD, RTO, RPO và MBCO.
7. Đánh giá phương án thay thế, phụ thuộc và rủi ro tập trung.
8. Xây dựng thang impact availability có tiêu chí rõ ràng.
9. Sử dụng dữ liệu vận hành và bằng chứng để hỗ trợ đánh giá.
10. Liên kết kết quả impact với ưu tiên xử lý rủi ro và kế hoạch liên tục kinh doanh.

Đánh giá impact đối với availability giúp tổ chức hiểu hậu quả thực tế khi thông tin hoặc dịch vụ không thể sử dụng đúng lúc. Khi kết quả được gắn với quy trình nghiệp vụ, thời gian chịu đựng, phụ thuộc và năng lực phục hồi, tổ chức có thể xác định dịch vụ cần ưu tiên, đặt mục tiêu phục hồi phù hợp và phân bổ nguồn lực theo mức tác động đã được xác minh.
