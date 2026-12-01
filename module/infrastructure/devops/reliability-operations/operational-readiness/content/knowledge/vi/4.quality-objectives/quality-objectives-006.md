# Xác định mục tiêu thời gian khôi phục (RTO) và điểm khôi phục (RPO)

Khi một dịch vụ production gặp sự cố nghiêm trọng, hai câu hỏi quan trọng cần được trả lời trước khi chọn giải pháp khôi phục là: doanh nghiệp có thể chấp nhận dịch vụ ngừng hoạt động trong bao lâu, và có thể chấp nhận mất bao nhiêu dữ liệu đã phát sinh? Recovery Time Objective (RTO) và Recovery Point Objective (RPO) diễn đạt hai giới hạn này thành mục tiêu có thể lập kế hoạch, kiểm thử và đưa vào Operational Readiness Review (ORR).

RTO xác định khoảng thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động đã thỏa thuận sau một gián đoạn. RPO xác định điểm dữ liệu gần nhất mà hệ thống phải có khả năng khôi phục; khoảng thời gian dữ liệu có thể bị mất được tính lùi từ thời điểm sự cố. Ví dụ, RTO là 2 giờ và RPO là 15 phút nghĩa là dịch vụ cần trở lại mức hoạt động được chấp nhận trong tối đa 2 giờ, đồng thời lượng dữ liệu có thể mất không vượt quá khoảng 15 phút trước thời điểm gián đoạn.

Hai mục tiêu này xuất phát từ nhu cầu nghiệp vụ, sau đó mới được đối chiếu với kiến trúc, phụ thuộc, chi phí và năng lực kỹ thuật. Một con số được chọn vì nền tảng hiện tại dễ đạt không chứng minh nó đáp ứng nhu cầu doanh nghiệp. Ngược lại, đặt mục tiêu rất thấp mà không có kiến trúc, quy trình và kết quả diễn tập hỗ trợ cũng không tạo ra khả năng phục hồi thực tế.

## 1. Hiểu đúng RTO và RPO

### 1.1. Recovery Time Objective (RTO)

RTO là khoảng thời gian tối đa mà tổ chức đặt mục tiêu để khôi phục một dịch vụ hoặc hoạt động tới mức có thể tiếp tục thực hiện chức năng đã xác định sau khi xảy ra gián đoạn. Cần thống nhất thời điểm bắt đầu và điều kiện kết thúc khi đo RTO.

Thông thường, đồng hồ được tính từ lúc sự cố làm gián đoạn dịch vụ bắt đầu, hoặc từ mốc phát hiện/khai báo sự cố nếu chính sách của tổ chức định nghĩa như vậy. Cách chọn mốc phải được ghi rõ và dùng nhất quán. Nếu tính từ lúc đội kỹ thuật bắt đầu thao tác, thời gian phát hiện, xác nhận và huy động nhân sự có thể bị bỏ qua, khiến con số báo cáo thấp hơn thời gian người dùng thực sự chịu ảnh hưởng.

Điều kiện kết thúc cũng phải cụ thể. Dịch vụ khởi động được chưa chắc đã phục hồi. Ví dụ, API có thể trả HTTP 200 nhưng dữ liệu chưa nhất quán, hàng đợi còn tồn đọng lớn hoặc người dùng vẫn không hoàn thành được giao dịch. Nên định nghĩa thời điểm hoàn tất là khi các luồng nghiệp vụ tối thiểu đã hoạt động ở mức dịch vụ được chấp nhận, dữ liệu được xác minh và các kiểm soát an toàn cần thiết đã được bật.

RTO là mục tiêu lập kế hoạch, không phải lời bảo đảm rằng mọi sự cố đều được xử lý trong đúng khoảng thời gian đó. Thời gian khôi phục thực tế có thể dài hơn và phải được đo qua diễn tập hoặc sự cố thực tế.

### 1.2. Recovery Point Objective (RPO)

RPO là mức mất dữ liệu tối đa có thể chấp nhận, biểu diễn bằng khoảng thời gian từ thời điểm gián đoạn trở ngược về điểm dữ liệu nhất quán gần nhất có thể khôi phục. RPO 15 phút nghĩa là tổ chức chấp nhận khả năng phải khôi phục dữ liệu về một điểm không cũ hơn 15 phút trước sự cố, theo cách đo và phạm vi dữ liệu đã thống nhất.

RPO không trực tiếp nói rằng có thể mất một số lượng bản ghi cố định. Số giao dịch bị mất trong 15 phút phụ thuộc vào lưu lượng và phân bố giao dịch. Với dịch vụ có tải thay đổi mạnh, cùng một RPO có thể tương ứng với số bản ghi mất rất khác nhau.

Điểm khôi phục phải nhất quán về mặt nghiệp vụ. Nếu một giao dịch được ghi vào cơ sở dữ liệu nhưng sự kiện tương ứng đã được gửi sang hàng đợi hoặc hệ thống thanh toán, khôi phục từng thành phần tới các thời điểm khác nhau có thể tạo ra trạng thái không khớp. Vì vậy, cần xác định phạm vi dữ liệu, quan hệ giữa các kho dữ liệu và cách đối soát sau khôi phục.

RPO bằng 0 thường hàm ý không chấp nhận mất giao dịch đã xác nhận trong phạm vi được định nghĩa. Đạt được điều đó có thể đòi hỏi đồng bộ ghi, giao thức nhất quán, sao chép đồng bộ hoặc cơ chế nghiệp vụ bổ sung; không thể suy ra RPO bằng 0 chỉ từ việc bật replication.

### 1.3. So sánh RTO và RPO

| Tiêu chí | RTO | RPO |
|---|---|---|
| Câu hỏi | Dịch vụ có thể ngừng bao lâu? | Có thể mất dữ liệu trong khoảng thời gian nào? |
| Đại lượng | Thời gian để phục hồi hoạt động | Khoảng thời gian dữ liệu có thể bị mất |
| Mốc xem xét | Từ mốc gián đoạn đã thống nhất đến khi đạt mức hoạt động mục tiêu | Từ thời điểm gián đoạn lùi về điểm dữ liệu nhất quán có thể khôi phục |
| Phụ thuộc kỹ thuật | Phát hiện, huy động, chuyển vùng, phục hồi hạ tầng, ứng dụng và xác minh | Tần suất backup, độ trễ replication, tính nhất quán, lưu giữ và khả năng restore |
| Bằng chứng | Kết quả diễn tập đo thời gian khôi phục đầu cuối | Kết quả restore/replication xác minh điểm dữ liệu và lượng dữ liệu mất |

RTO và RPO thường được xác định cùng nhau nhưng giải quyết hai rủi ro khác nhau. Một hệ thống có thể khôi phục rất nhanh từ bản sao lưu cũ, đạt RTO thấp nhưng RPO cao. Một hệ thống khác có thể giữ dữ liệu gần như tức thời nhưng cần nhiều giờ để dựng lại hạ tầng, đạt RPO thấp nhưng RTO cao.

### 1.4. Phân biệt với các mục tiêu liên quan

- **MTD hoặc MTPD (Maximum Tolerable Downtime/Maximum Tolerable Period of Disruption):** khoảng thời gian gián đoạn tối đa mà hoạt động nghiệp vụ có thể chịu trước khi hậu quả trở nên không thể chấp nhận. Thuật ngữ và cách tính cụ thể tùy khung quản trị liên tục kinh doanh.
- **MAO (Maximum Acceptable Outage):** thời lượng gián đoạn tối đa có thể chấp nhận cho một hoạt động hoặc dịch vụ, thường được dùng trong phân tích tác động nghiệp vụ.
- **MBCO (Minimum Business Continuity Objective):** mức hoạt động tối thiểu cần duy trì hoặc khôi phục trong giai đoạn gián đoạn.
- **SLA:** cam kết dịch vụ được thỏa thuận với khách hàng hoặc bên liên quan; có thể chứa chỉ tiêu về tính sẵn sàng hoặc thời gian hỗ trợ.
- **SLO:** mục tiêu chất lượng dịch vụ trong một cửa sổ đo, chẳng hạn tỷ lệ yêu cầu thành công trong 30 ngày.

RTO không đồng nghĩa với SLO về availability. SLO có thể đo tỷ lệ thời gian hoặc yêu cầu thành công trên cả tháng, trong khi RTO tập trung vào thời gian khôi phục sau một sự kiện gián đoạn. Một dịch vụ đạt SLO theo tháng vẫn có thể vi phạm RTO trong một sự cố lớn.

## 2. Bắt đầu từ tác động nghiệp vụ

### 2.1. Xác định dịch vụ và hoạt động quan trọng

Trước khi đặt mục tiêu, cần xác định chính xác hoạt động nào đang được bảo vệ. Một hệ thống có thể cung cấp nhiều chức năng với mức độ quan trọng khác nhau. Ví dụ, dịch vụ thương mại điện tử có thể cần khôi phục chức năng đặt hàng và thanh toán trước, trong khi báo cáo phân tích có thể tạm dừng lâu hơn.

Phân rã dịch vụ thành các luồng nghiệp vụ quan trọng và xác định:

- Người dùng, khách hàng hoặc bộ phận phụ thuộc vào luồng.
- Hậu quả nếu luồng không hoạt động, hoạt động chậm hoặc trả dữ liệu sai.
- Thời điểm trong ngày, tuần hoặc mùa vụ mà gián đoạn gây tác động lớn.
- Nghĩa vụ hợp đồng, quy định, thời hạn xử lý hoặc cam kết với đối tác.
- Có phương án thủ công hoặc dịch vụ thay thế tạm thời hay không.
- Mức hoạt động tối thiểu cần duy trì trong thời gian khôi phục.

Không nên chỉ đánh giá tên ứng dụng ở cấp tổng thể. Hai chức năng cùng chạy trên một nền tảng có thể cần RTO/RPO khác nhau nếu tác động nghiệp vụ khác nhau.

### 2.2. Thực hiện Business Impact Analysis (BIA)

BIA giúp xác định hậu quả của gián đoạn theo thời gian. Có thể đánh giá tác động theo các khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Tài chính | Doanh thu, chi phí hoặc tổn thất tăng theo thời gian như thế nào? |
| Khách hàng | Bao nhiêu người dùng bị ảnh hưởng và trải nghiệm nào bị gián đoạn? |
| Vận hành | Bộ phận nào không thể làm việc, tồn đọng tăng ra sao và có thể xử lý thủ công không? |
| Pháp lý và hợp đồng | Có thời hạn, nghĩa vụ thông báo hoặc yêu cầu lưu giữ dữ liệu nào bị ảnh hưởng? |
| Uy tín | Tác động đến niềm tin, thương hiệu và đối tác thay đổi như thế nào? |
| An toàn và dữ liệu | Gián đoạn hoặc phục hồi sai có thể gây mất mát, sai lệch hay tiết lộ dữ liệu nào? |

Đánh giá theo nhiều mốc thời gian, chẳng hạn 15 phút, 1 giờ, 4 giờ, 1 ngày và 3 ngày, thay vì chỉ hỏi “dịch vụ quan trọng đến mức nào?”. Một đường cong tác động có thể cho thấy gián đoạn 20 phút còn xử lý được, nhưng sau 2 giờ tồn đọng giao dịch vượt khả năng xử lý thủ công và bắt đầu vi phạm nghĩa vụ hợp đồng.

BIA nên có sự tham gia của chủ nghiệp vụ, service owner, vận hành, dữ liệu, bảo mật và các nhóm phụ thuộc. Kỹ thuật có thể giải thích khả năng phục hồi, nhưng mức tổn thất có thể chấp nhận phải được chủ nghiệp vụ hoặc người có thẩm quyền xác nhận.

### 2.3. Xác định mức hoạt động tối thiểu

Một dịch vụ có thể được xem là phục hồi ở nhiều mức khác nhau. Trong giai đoạn đầu, tổ chức có thể chỉ cần một tập chức năng tối thiểu để tiếp tục hoạt động an toàn; các tính năng phụ trợ được khôi phục sau.

Ví dụ, một hệ thống xử lý đơn hàng có thể cần ưu tiên:

1. Tiếp nhận và lưu an toàn yêu cầu đặt hàng.
2. Ngăn tạo đơn trùng và bảo toàn trạng thái thanh toán.
3. Hiển thị trạng thái giao dịch chính xác cho người dùng.
4. Xử lý thông báo, báo cáo và tác vụ phân tích sau khi luồng cốt lõi ổn định.

MBCO giúp định nghĩa điều kiện kết thúc RTO: không nhất thiết mọi chức năng đã trở lại, nhưng các luồng tối thiểu đã đạt tiêu chí đã thống nhất. Nếu không định nghĩa mức này, các nhóm có thể báo “đã khôi phục” ở những thời điểm khác nhau.

### 2.4. Chọn mục tiêu theo rủi ro và phân tầng dịch vụ

Có thể xây dựng các tier phục hồi để quản lý danh mục dịch vụ, nhưng phải gắn từng tier với tiêu chí cụ thể và được tổ chức phê duyệt. Ví dụ minh họa:

| Tier tham khảo | Tác động nghiệp vụ | RTO minh họa | RPO minh họa |
|---|---|---:|---:|
| Tier 0 – thiết yếu | Gián đoạn gây hậu quả nghiêm trọng, gần như không có phương án thay thế | 15 phút | 0–1 phút |
| Tier 1 – rất cao | Luồng nghiệp vụ chính bị gián đoạn, tác động tăng nhanh | 1 giờ | 5 phút |
| Tier 2 – quan trọng | Có thể dùng quy trình thay thế trong thời gian ngắn | 4 giờ | 1 giờ |
| Tier 3 – hỗ trợ | Có thể trì hoãn, tác động tích lũy chậm | 24 giờ | 24 giờ |

Các giá trị trên chỉ để minh họa cách phân tầng, không phải tiêu chuẩn chung. Không gán tier chỉ dựa trên tên hệ thống hoặc chi phí hạ tầng. Cần xác nhận mục tiêu với chủ nghiệp vụ và kiểm tra tính khả thi với đội kỹ thuật.

## 3. Xác định RTO có thể kiểm chứng

### 3.1. Chia nhỏ thời gian phục hồi đầu cuối

Thời gian phục hồi thường gồm nhiều giai đoạn:

1. Phát hiện sự cố và xác định có ảnh hưởng đến dịch vụ.
2. Xác nhận mức độ, kích hoạt quy trình và huy động người có quyền xử lý.
3. Chọn phương án khôi phục, chuẩn bị môi trường hoặc chuyển sang vùng dự phòng.
4. Khôi phục dữ liệu, hạ tầng, ứng dụng và cấu hình phụ thuộc.
5. Xác minh tính nhất quán dữ liệu, luồng nghiệp vụ và kiểm soát bảo mật.
6. Mở lại lưu lượng theo từng bước, xử lý tồn đọng và xác nhận mức hoạt động tối thiểu.

Khi lập kế hoạch, cần cộng cả thời gian phát hiện, điều phối và xác minh. Không chỉ đo thời gian chạy lệnh restore hoặc thời gian một máy chủ khởi động.

Có thể biểu diễn ngân sách thời gian như sau:

```text
Thời gian phục hồi đầu cuối
  = phát hiện và xác nhận
  + huy động và ra quyết định
  + khôi phục nền tảng và dữ liệu
  + xác minh và mở lại dịch vụ
  + khôi phục mức hoạt động tối thiểu
```

Các giai đoạn có thể chồng lấp, nhưng nếu chúng được thực hiện tuần tự thì tổng thời gian phải nằm trong RTO. Cần có biên an toàn cho sự cố phức tạp, sai lệch giữa môi trường diễn tập và production, cũng như sự chậm trễ do bên thứ ba.

### 3.2. Định nghĩa rõ điều kiện đạt RTO

Một mục tiêu có thể kiểm tra cần quy định:

- Mốc bắt đầu đồng hồ: thời điểm gián đoạn, phát hiện hoặc khai báo theo chính sách.
- Phạm vi: một dịch vụ, một luồng nghiệp vụ, một vùng hay toàn hệ thống.
- Điều kiện kết thúc: MBCO hoặc mức dịch vụ tối thiểu đã thống nhất.
- Chất lượng dữ liệu: dữ liệu đã được xác minh và không tạo ra sai lệch không thể chấp nhận.
- Phạm vi người dùng: lưu lượng nội bộ, một nhóm khách hàng hay toàn bộ người dùng.
- Điều kiện an toàn: kiểm soát bảo mật, quyền truy cập và tính toàn vẹn đã được xác nhận.

Ví dụ, “RTO 2 giờ” chưa đủ rõ. Một định nghĩa tốt hơn là: “Trong vòng 2 giờ kể từ khi sự cố làm gián đoạn luồng tạo đơn được xác nhận, dịch vụ phải tiếp nhận được đơn mới, lưu trạng thái giao dịch nhất quán, có khả năng tra cứu trạng thái và đáp ứng tải tối thiểu đã thống nhất; các báo cáo không thiết yếu có thể phục hồi sau.”

### 3.3. Xem xét phụ thuộc và thứ tự khôi phục

RTO của một dịch vụ không thể thấp hơn khả năng khôi phục của phụ thuộc bắt buộc nếu không có phương án thay thế. Hãy lập bản đồ phụ thuộc để xác định thứ tự khôi phục và các thành phần dùng chung.

Ví dụ, API có thể được triển khai trong 10 phút nhưng vẫn không phục vụ được nếu hệ thống định danh cần 90 phút để khôi phục, cơ sở dữ liệu cần 2 giờ và DNS cần thêm thời gian cập nhật. Các thành phần như KMS, secrets manager, registry, hệ thống CI/CD, mạng, DNS và dịch vụ xác thực cũng có thể là phụ thuộc trong tình huống thảm họa.

Khi các nhóm đặt mục tiêu riêng, cần kiểm tra chúng có ghép thành một chuỗi khả thi không. Không thể cộng cơ học mọi RTO của các phụ thuộc nếu chúng khôi phục song song; cũng không thể lấy mục tiêu thấp nhất của một thành phần làm RTO của toàn dịch vụ. Phải dựa vào thứ tự, quan hệ phụ thuộc và thời gian thực tế trong kịch bản đầu cuối.

### 3.4. Xác định chiến lược khôi phục phù hợp

Chiến lược phổ biến có mức chi phí và thời gian phục hồi khác nhau:

| Chiến lược | Mô tả | Đặc điểm thường gặp |
|---|---|---|
| Backup and restore | Dựng môi trường và phục hồi dữ liệu từ bản sao lưu | Chi phí thường thấp hơn, RTO phụ thuộc thời gian cấp hạ tầng và restore |
| Pilot light | Duy trì sẵn một phần nền tảng cốt lõi, mở rộng khi có sự cố | Giảm thời gian chuẩn bị một số thành phần nhưng vẫn cần scale và xác minh |
| Warm standby | Duy trì môi trường dự phòng có năng lực hạn chế và dữ liệu được đồng bộ | Có thể chuyển sang phục vụ nhanh hơn, cần kiểm soát độ trễ và quy trình failover |
| Hot standby / active-passive | Môi trường dự phòng gần như sẵn sàng, chuyển vai trò khi cần | RTO có thể thấp, chi phí và độ phức tạp vận hành cao hơn |
| Active-active | Nhiều vùng cùng phục vụ lưu lượng | Có thể duy trì dịch vụ khi mất một vùng, nhưng xử lý nhất quán dữ liệu và chuyển lưu lượng phức tạp |

Tên gọi và đặc tính cụ thể thay đổi theo nền tảng. Không có chiến lược nào tự động bảo đảm một RTO nhất định. Cần thử failover, xác minh quyền truy cập, capacity, định tuyến, đồng bộ dữ liệu và khả năng vận hành tại vùng dự phòng.

### 3.5. Phân biệt phục hồi kỹ thuật và phục hồi nghiệp vụ

Một cluster khỏe mạnh chưa chắc luồng nghiệp vụ đã hoạt động. Sau khi hạ tầng phục hồi, cần kiểm tra các giao dịch đại diện, tính đúng đắn của dữ liệu, tích hợp bên ngoài, hàng đợi, quyền truy cập và khả năng hỗ trợ người dùng.

Nếu hệ thống cần thời gian xử lý backlog, cần quy định backlog có được tính trong RTO hay không. Thông thường, RTO nên kết thúc ở mức dịch vụ tối thiểu đã xác định; thời gian xử lý toàn bộ tồn đọng có thể có mục tiêu riêng. Tuy nhiên, nếu backlog làm luồng nghiệp vụ không thể sử dụng hoặc gây mất dữ liệu, không thể coi dịch vụ đã phục hồi chỉ vì endpoint đã mở.

## 4. Xác định RPO có thể đạt được

### 4.1. Xác định dữ liệu nào cần bảo vệ

Liệt kê các loại dữ liệu và nguồn dữ liệu chuẩn của dịch vụ:

- Dữ liệu giao dịch chính trong cơ sở dữ liệu.
- Sự kiện đang chờ xử lý trong message broker hoặc event stream.
- Tệp, hình ảnh và đối tượng trong object storage.
- Chỉ mục tìm kiếm, cache hoặc dữ liệu dẫn xuất có thể tái tạo.
- Cấu hình, metadata, khóa mã hóa và thông tin cần để giải mã hoặc khôi phục.
- Dữ liệu được lưu ở hệ thống bên ngoài hoặc do nhà cung cấp quản lý.

Không phải mọi loại dữ liệu đều cần cùng RPO. Cache có thể được tái tạo từ nguồn chuẩn, trong khi ledger giao dịch hoặc trạng thái thanh toán có thể cần RPO gần bằng 0. Tuy nhiên, dữ liệu dẫn xuất cũng có thể quan trọng nếu tái tạo mất nhiều thời gian hoặc nguồn gốc không còn đầy đủ.

### 4.2. Xác định điểm nhất quán có thể phục hồi

Backup và replication chỉ hữu ích nếu tạo ra điểm dữ liệu có thể khôi phục và nhất quán. Cần làm rõ:

- Bản sao lưu chứa dữ liệu tới thời điểm nào và có hoàn tất thành công không?
- Replication là đồng bộ hay bất đồng bộ; độ trễ được đo và cảnh báo ra sao?
- Các giao dịch đang mở hoặc đang truyền giữa nhiều hệ thống được xử lý như thế nào?
- Có transaction log, write-ahead log hoặc cơ chế point-in-time recovery không?
- Có thể khôi phục cơ sở dữ liệu, object storage và event stream về một trạng thái tương thích không?
- Bản sao lưu có bị ảnh hưởng nếu tài khoản production bị xâm nhập, dữ liệu bị mã hóa hoặc xóa nhầm không?

Ví dụ, cơ sở dữ liệu đã ghi đơn hàng nhưng sự kiện phát sang hàng đợi chưa được xác nhận. Nếu chỉ khôi phục cơ sở dữ liệu mà bỏ qua trạng thái hàng đợi, hệ thống có thể gửi sự kiện hai lần hoặc không gửi sự kiện nào. Thiết kế cần có idempotency, transactional outbox/inbox, đối soát hoặc cơ chế tương đương để phục hồi nhất quán.

### 4.3. Hiểu giới hạn của backup và replication

Tần suất backup 1 giờ không tự động chứng minh RPO 1 giờ. Cần tính đến thời điểm snapshot, thời gian hoàn tất, tính nhất quán, bản sao lưu bị lỗi, khả năng truy xuất và thời gian kiểm tra. Nếu snapshot mất 20 phút để hoàn tất và chỉ có thể khôi phục từ snapshot hoàn tất gần nhất, điểm phục hồi thực tế có thể cũ hơn chu kỳ khởi chạy.

Replication bất đồng bộ có thể có độ trễ thay đổi. Khi vùng chính bị mất đột ngột, các giao dịch gần nhất chưa kịp sao chép có thể mất. Cần đo replication lag dưới tải bình thường và khi có sự cố, đặt ngưỡng cảnh báo, và kiểm tra điểm dữ liệu có thể dùng khi failover.

Replication cũng có thể sao chép thao tác xóa nhầm, dữ liệu hỏng hoặc mã hóa độc hại sang bản dự phòng. Vì vậy, replication không thay thế backup có lịch sử lưu giữ, quyền truy cập tách biệt và khả năng khôi phục về thời điểm trước khi lỗi xảy ra.

### 4.4. Tính RPO theo điểm phục hồi thực tế

Với một kịch bản cụ thể, có thể tính khoảng mất dữ liệu như sau:

```text
Khoảng mất dữ liệu = thời điểm gián đoạn - thời điểm dữ liệu nhất quán gần nhất có thể phục hồi
```

Ví dụ, sự cố xảy ra lúc 14:30. Bản sao nhất quán gần nhất có thể khôi phục tới 14:20. Khoảng mất dữ liệu tiềm năng là 10 phút. Nếu mục tiêu RPO là 15 phút, kết quả này đạt mục tiêu cho kịch bản đó. Nếu bản sao gần nhất chỉ tới 14:05, khoảng mất là 25 phút và mục tiêu không đạt.

Khi đánh giá, phải dùng thời điểm dữ liệu thực sự có thể khôi phục, không dùng thời điểm job backup bắt đầu hoặc thời điểm dashboard ghi nhận “job started”. Cũng cần kiểm tra các giao dịch đã được xác nhận với người dùng có nằm trong điểm phục hồi hay không.

## 5. Quy trình thiết lập RTO và RPO

### Bước 1: Chốt phạm vi dịch vụ và kịch bản gián đoạn

Xác định dịch vụ, luồng nghiệp vụ, dữ liệu và môi trường được bảo vệ. Chọn các kịch bản có khả năng và tác động đáng kể, chẳng hạn lỗi vùng triển khai, hỏng cơ sở dữ liệu, xóa dữ liệu nhầm, lỗi phần mềm làm sai dữ liệu, mất tài khoản quản trị hoặc nhà cung cấp ngừng hoạt động.

Không nên đặt một cặp RTO/RPO chung mà không nói kịch bản áp dụng. Phục hồi từ lỗi một máy chủ có thể khác đáng kể so với phục hồi sau khi mất toàn vùng hoặc bị xâm nhập làm hỏng dữ liệu.

### Bước 2: Thực hiện BIA và xác định MBCO

Đánh giá tác động theo thời gian, xác định mức hoạt động tối thiểu và thời điểm hậu quả trở nên không thể chấp nhận. Chủ nghiệp vụ xác nhận giới hạn gián đoạn và mất dữ liệu có thể chấp nhận, đồng thời nêu rõ các nghĩa vụ hợp đồng hoặc quy định.

### Bước 3: Đề xuất mục tiêu

Đề xuất RTO và RPO cho từng luồng hoặc nhóm dữ liệu quan trọng. Ghi rõ đơn vị, phạm vi, mốc bắt đầu, điều kiện kết thúc, kịch bản áp dụng và người phê duyệt. Nếu các chức năng có yêu cầu khác nhau, lập mục tiêu riêng thay vì lấy một con số trung bình.

### Bước 4: Phân tích phụ thuộc và khả năng kỹ thuật

Lập sơ đồ phục hồi đầu cuối. Đánh giá thời gian cấp hạ tầng, truy cập bản sao, restore, failover, xác minh và mở lại lưu lượng. Đánh giá replication lag, lịch backup, retention, tính nhất quán và khả năng khôi phục các hệ thống phụ thuộc.

### Bước 5: So sánh mục tiêu nghiệp vụ với năng lực hiện tại

Nếu năng lực hiện tại không đạt mục tiêu, xác định khoảng cách. Các lựa chọn có thể gồm thay đổi kiến trúc, tăng tần suất backup, triển khai standby, cải thiện automation, giảm bước phê duyệt thủ công, thay đổi quy trình hoặc điều chỉnh mục tiêu sau khi chủ nghiệp vụ chấp nhận rủi ro.

Không tự ý nới RTO/RPO chỉ để phù hợp với giải pháp hiện có. Nếu mục tiêu không khả thi, phải đưa ra quyết định có thẩm quyền cùng tác động và chi phí của từng lựa chọn.

### Bước 6: Phê duyệt, tài liệu hóa và kiểm thử

Ghi mục tiêu vào service profile, BIA, kế hoạch liên tục kinh doanh hoặc hồ sơ DR theo quy định tổ chức. Liên kết mục tiêu tới kiến trúc, runbook, backup policy, dashboard và kết quả diễn tập. Sau đó kiểm thử để xác nhận khả năng đạt mục tiêu.

### Bước 7: Rà soát lại khi điều kiện thay đổi

Đánh giá lại khi thay đổi lưu lượng, dữ liệu, kiến trúc, phụ thuộc, nhà cung cấp, quy định, mức độ quan trọng hoặc mô hình hỗ trợ. Một mục tiêu từng khả thi có thể không còn đúng khi khối lượng dữ liệu tăng hoặc thời gian restore kéo dài.

## 6. Ví dụ thực tế: dịch vụ đặt hàng

Giả sử Order API nhận yêu cầu đặt hàng, lưu đơn vào cơ sở dữ liệu và phát sự kiện sang hàng đợi để thanh toán và kho vận xử lý.

### 6.1. Xác định nhu cầu nghiệp vụ

Chủ nghiệp vụ xác nhận rằng trong giờ cao điểm, nếu không thể nhận đơn trong hơn 1 giờ, doanh thu và trải nghiệm khách hàng bị ảnh hưởng nghiêm trọng. Tổ chức có thể dùng trang trạng thái và quy trình hỗ trợ thủ công trong thời gian ngắn, nhưng không thể duy trì quá lâu. Giao dịch đơn hàng đã xác nhận cần được bảo toàn; mất đơn hoặc thanh toán không đối soát được có thể gây tác động lớn.

Từ BIA, nhóm đề xuất mục tiêu minh họa:

| Phạm vi | RTO | RPO | Lý do |
|---|---:|---:|---|
| Tiếp nhận và tra cứu đơn hàng cốt lõi | 1 giờ | 5 phút | Cần sớm tiếp tục nhận đơn và bảo toàn giao dịch |
| Báo cáo phân tích | 24 giờ | 24 giờ | Có thể tái tạo từ dữ liệu giao dịch chuẩn |
| Cache hiển thị | 2 giờ | Không áp dụng như dữ liệu chuẩn | Có thể làm mới từ cơ sở dữ liệu sau khi dịch vụ phục hồi |

Các giá trị chỉ minh họa cách phân rã yêu cầu. Chủ nghiệp vụ phải phê duyệt và nhóm kỹ thuật phải chứng minh năng lực tương ứng.

### 6.2. Đánh giá năng lực hiện tại

Hệ thống hiện backup cơ sở dữ liệu mỗi giờ, sử dụng replication bất đồng bộ và lưu sự kiện trong hàng đợi. Nhóm đo thời gian restore cơ sở dữ liệu là 75 phút, chưa tính thời gian phát hiện, dựng lại ứng dụng, kiểm tra dữ liệu và mở lưu lượng. Replication lag có lúc tăng lên 8 phút trong cao điểm.

Với mục tiêu RTO 1 giờ, phương án backup and restore hiện tại chưa có biên thời gian đủ an toàn vì riêng thao tác restore đã mất 75 phút. Nhóm cần xem xét warm standby, cải thiện tốc độ restore, tự động hóa cấu hình hoặc điều chỉnh mục tiêu sau khi đánh giá tác động nghiệp vụ. Với RPO 5 phút, replication lag 8 phút cho thấy mục tiêu chưa được chứng minh; cần giảm và giám sát lag, hoặc bổ sung cơ chế bảo vệ giao dịch.

### 6.3. Kiểm tra nhất quán và luồng sự kiện

Khi khôi phục cơ sở dữ liệu về một thời điểm, nhóm cần biết sự kiện nào đã được phát, sự kiện nào đã được consumer xử lý và thanh toán nào đã được xác nhận. Transactional outbox cùng idempotency key có thể hỗ trợ phát lại sự kiện an toàn, nhưng phải kiểm thử tình huống gửi lặp, xử lý một phần và đối soát với nhà cung cấp thanh toán.

### 6.4. Kết quả ORR

ORR xem xét mục tiêu đã được chủ nghiệp vụ phê duyệt, kết quả đo restore, replication lag, runbook, quyền truy cập vùng dự phòng và diễn tập đầu cuối. Nếu thời gian phục hồi thực tế vượt RTO hoặc điểm dữ liệu phục hồi cũ hơn RPO, phát hiện phải được ghi là chưa đạt. Quyết định phát hành cần dựa trên mức rủi ro còn lại, biện pháp giảm thiểu và người có thẩm quyền chấp nhận.

## 7. Chiến lược kỹ thuật hỗ trợ RTO/RPO

### 7.1. Backup và point-in-time recovery

Backup định kỳ tạo bản sao có thể khôi phục; point-in-time recovery (PITR) sử dụng bản sao nền cùng log thay đổi để phục hồi tới một thời điểm cụ thể trong giới hạn lưu giữ. Cần xác minh tính toàn vẹn, quyền truy cập, mã hóa, thời gian lưu và khả năng truy xuất bản sao trong tình huống mất môi trường chính.

Chính sách backup cần chỉ rõ dữ liệu nào được sao lưu, tần suất, retention, vị trí, mã hóa, người có quyền, kiểm tra tự động và lịch restore test. Bản sao lưu quan trọng nên được bảo vệ khỏi cùng miền lỗi hoặc cùng tài khoản quản trị với production, tùy mô hình đe dọa.

### 7.2. Replication và failover

Replication có thể giảm mất dữ liệu và thời gian chuyển đổi, nhưng cần hiểu chế độ đồng bộ, bất đồng bộ, độ trễ, hành vi khi mất kết nối và cơ chế chọn nguồn dữ liệu đúng. Failover tự động có thể tăng tốc phục hồi nhưng cũng tạo rủi ro split-brain, chuyển vùng sai hoặc mất dữ liệu nếu điều kiện chuyển đổi không được kiểm soát.

Runbook cần nêu rõ điều kiện kích hoạt failover, người có quyền quyết định, cách xác minh replica đủ mới, cách chuyển traffic, xử lý vùng cũ khi quay lại và cách ngăn hai phía cùng ghi dữ liệu không nhất quán.

### 7.3. Infrastructure as Code và automation

Infrastructure as Code giúp dựng lại mạng, compute, quyền, cấu hình và dịch vụ phụ trợ theo cách lặp lại được. Automation có thể giảm thời gian thao tác thủ công, nhưng phải quản lý state, secrets, version và quyền thực thi. Pipeline phục hồi cần có đường truy cập độc lập khi hệ thống CI/CD chính gặp sự cố.

Không nên giả định rằng có IaC thì phục hồi đã tự động. Cần kiểm tra artifact, registry, module, state backend, DNS, KMS, chứng thư và tài khoản khẩn cấp vẫn truy cập được trong kịch bản thảm họa.

### 7.4. Thiết kế dữ liệu và tính idempotent

Các thao tác khôi phục và phát lại dữ liệu có thể thực hiện nhiều lần. API và consumer nên hỗ trợ idempotency hoặc cơ chế chống xử lý trùng, có khóa giao dịch và khả năng đối soát. Khi phục hồi từ điểm cũ hơn, cần biết cách tái tạo sự kiện, bỏ qua bản ghi trùng và xử lý giao dịch không hoàn tất.

### 7.5. Phụ thuộc bên ngoài

Nếu dịch vụ phụ thuộc vào nhà cung cấp thanh toán, định danh, DNS, email hoặc nền tảng dữ liệu, RTO/RPO của dịch vụ có thể bị giới hạn bởi năng lực của bên ngoài. Hồ sơ cần ghi SLA/support path, quy trình mở ticket khẩn cấp, phương án suy giảm chức năng và cách đối soát sau khi nhà cung cấp phục hồi.

## 8. Kiểm thử và thu thập bằng chứng

### 8.1. Các loại kiểm thử

- **Backup verification:** xác nhận job hoàn tất, bản sao truy cập được, checksum hoặc kiểm tra tính toàn vẹn phù hợp.
- **Restore test:** khôi phục dữ liệu vào môi trường cô lập, kiểm tra tính nhất quán và đo thời gian.
- **PITR test:** phục hồi tới thời điểm cụ thể, xác minh điểm dữ liệu và lượng thay đổi bị mất.
- **Failover exercise:** chuyển sang vùng hoặc cụm dự phòng, đo thời gian và xác minh dữ liệu.
- **Disaster recovery exercise:** diễn tập nhiều thành phần từ kích hoạt, huy động, khôi phục đến xác nhận nghiệp vụ.
- **Tabletop exercise:** mô phỏng quyết định và phối hợp để tìm khoảng trống về vai trò, quyền hạn và thông tin.
- **Game day hoặc fault injection:** tạo lỗi có kiểm soát để quan sát khả năng phát hiện và phản ứng; cần giới hạn phạm vi và có điều kiện dừng an toàn.

Kiểm thử nên bao phủ các kịch bản phù hợp với rủi ro, không chỉ tình huống dễ thực hiện. Một lần restore thành công trong môi trường nhỏ không đủ chứng minh RTO production nếu dung lượng, mạng, quota hoặc số lượng giao dịch khác biệt đáng kể.

### 8.2. Đo thời gian khôi phục đầu cuối

Ghi lại timestamp cho các mốc: sự cố bắt đầu, phát hiện, khai báo, người phản ứng đầu tiên tham gia, quyết định phương án, bắt đầu khôi phục, dữ liệu sẵn sàng, kiểm tra nghiệp vụ hoàn tất và mở lại lưu lượng. Từ đó xác định phần thời gian lớn nhất và điểm có thể cải thiện.

Không chỉ ghi một con số tổng. Nếu mục tiêu RTO là 2 giờ và diễn tập mất 1 giờ 55 phút, biên an toàn rất nhỏ. Một lần đạt sát ngưỡng chưa chứng minh có thể lặp lại ổn định trong điều kiện tải cao hoặc thiếu nhân sự.

### 8.3. Xác minh RPO

Trong restore test, xác định timestamp của dữ liệu mới nhất có thể phục hồi nhất quán. So sánh với thời điểm giả lập sự cố để tính khoảng mất dữ liệu. Kiểm tra giao dịch đã được xác nhận, sự kiện chưa tiêu thụ, bản ghi đang xử lý và các hệ thống bên ngoài.

Nếu dùng replication, theo dõi lag theo thời gian và trong điều kiện tải cao, mất kết nối hoặc chuyển vùng. RPO cần được kiểm tra trong tình huống xấu hợp lý, không chỉ lấy giá trị trung bình của một ngày hoạt động bình thường.

### 8.4. Hồ sơ bằng chứng cần lưu

| Bằng chứng | Thông tin cần ghi |
|---|---|
| Mục tiêu đã phê duyệt | RTO/RPO, phạm vi, kịch bản, người phê duyệt và ngày hiệu lực |
| BIA | Tác động theo thời gian, MBCO, giới hạn gián đoạn và phương án thủ công |
| Kiến trúc phục hồi | Vùng, replica, backup, luồng dữ liệu, phụ thuộc và thứ tự khôi phục |
| Backup policy | Tần suất, retention, vị trí, mã hóa, quyền truy cập và kết quả job |
| Restore test | Phiên bản, dung lượng, môi trường, timestamp, thời gian và kiểm tra dữ liệu |
| Replication metrics | Chế độ sao chép, lag, ngưỡng cảnh báo và kết quả khi failover |
| Runbook | Điều kiện kích hoạt, vai trò, bước thao tác, xác minh và quay lại trạng thái bình thường |
| DR exercise | Kịch bản, người tham gia, timeline, RTO/RPO thực tế, phát hiện và hành động |

Bằng chứng cần gắn với đúng dịch vụ, môi trường, phiên bản và thời điểm. Ghi rõ giới hạn của bài kiểm thử, chẳng hạn dữ liệu thử nhỏ hơn production hoặc một phụ thuộc bên ngoài chưa được mô phỏng.

## 9. Theo dõi RTO/RPO trong vận hành

RTO/RPO không chỉ là giá trị trong tài liệu DR. Cần có tín hiệu để phát hiện khi năng lực phục hồi đang suy giảm trước khi sự cố xảy ra.

Các chỉ số có thể theo dõi gồm:

- Tuổi của bản backup gần nhất đã xác minh, không chỉ lần job bắt đầu.
- Tỷ lệ backup thành công, thời gian hoàn tất và dung lượng tăng trưởng.
- Replication lag hiện tại, giá trị cực đại và thời gian vượt ngưỡng.
- Thời gian restore gần nhất và xu hướng theo kích thước dữ liệu.
- Trạng thái truy cập bản sao lưu, khóa mã hóa, tài khoản và hạ tầng dự phòng.
- Thời gian huy động on-call, thời gian chuyển cấp và thời gian hoàn thành diễn tập.
- Số lượng phát hiện DR còn mở và tuổi của các hành động khắc phục.

Mỗi cảnh báo cần có ngưỡng, owner và hành động. Ví dụ, replication lag tiến gần RPO cần tạo cảnh báo đủ sớm để đội vận hành điều tra; backup chưa được xác minh trong khoảng thời gian cho phép cần tạo ticket hoặc cảnh báo theo mức độ quan trọng.

Không nên đặt cảnh báo chỉ dựa trên một giá trị trung bình. Một hệ thống có replication lag trung bình 2 phút nhưng thường xuyên tăng lên 20 phút vẫn có thể vi phạm RPO 5 phút trong những khoảng quan trọng.

## 10. Quản trị mục tiêu và ngoại lệ

### 10.1. Ai phê duyệt?

Chủ nghiệp vụ hoặc người chịu trách nhiệm về hoạt động xác nhận mức mất dữ liệu và thời gian gián đoạn có thể chấp nhận. Service owner và đội kỹ thuật đề xuất phương án, chứng minh khả năng đạt mục tiêu và nêu chi phí. Risk owner hoặc cơ quan quản trị phù hợp phê duyệt ngoại lệ theo chính sách tổ chức.

Không nên để một kỹ sư tự quyết định doanh nghiệp có thể mất 30 phút giao dịch hay ngừng dịch vụ 8 giờ. Đây là quyết định về rủi ro và tác động nghiệp vụ, cần người có thẩm quyền chấp nhận.

### 10.2. Khi năng lực hiện tại không đạt mục tiêu

Ghi rõ khoảng cách giữa mục tiêu và kết quả, nguyên nhân, tác động, phương án giảm thiểu, chi phí, owner và thời hạn. Có thể chọn đầu tư kỹ thuật, thay đổi quy trình nghiệp vụ, tạo phương án thủ công hoặc điều chỉnh mục tiêu sau khi đánh giá và phê duyệt rủi ro.

Nếu chấp nhận tạm thời, phải ghi phạm vi, thời hạn hiệu lực, người phê duyệt và sự kiện kích hoạt xem xét lại. Không dùng trạng thái “đạt” cho một mục tiêu chưa được kiểm chứng.

### 10.3. Khi nào cần đánh giá lại?

Đánh giá lại RTO/RPO khi:

- Dung lượng hoặc tốc độ tăng trưởng dữ liệu thay đổi đáng kể.
- Lưu lượng, số người dùng hoặc mức quan trọng nghiệp vụ tăng.
- Thay đổi cơ sở dữ liệu, broker, mô hình replication hoặc nền tảng lưu trữ.
- Chuyển vùng, đổi nhà cung cấp hoặc thay đổi topology triển khai.
- Kết quả restore/DR exercise vượt mục tiêu hoặc xuất hiện lỗi mới.
- Thay đổi nghĩa vụ hợp đồng, quy định hoặc kỳ vọng khách hàng.
- Xảy ra sự cố làm lộ khoảng trống trong quy trình phục hồi.

## 11. Checklist đánh giá RTO/RPO trong ORR

### Nhu cầu nghiệp vụ

- [ ] Đã xác định dịch vụ, luồng nghiệp vụ và dữ liệu nằm trong phạm vi.
- [ ] Có BIA với tác động theo thời gian và người nghiệp vụ xác nhận.
- [ ] Đã xác định mức hoạt động tối thiểu cần khôi phục.
- [ ] RTO/RPO có phạm vi, đơn vị, mốc bắt đầu và điều kiện kết thúc rõ ràng.
- [ ] Mục tiêu phản ánh nghĩa vụ hợp đồng, quy định và mức độ quan trọng.

### Kiến trúc và năng lực

- [ ] Đã nhận diện phụ thuộc bắt buộc và thứ tự khôi phục.
- [ ] Chiến lược backup, restore, replication hoặc failover phù hợp mục tiêu.
- [ ] Có kiểm soát tính nhất quán giữa database, queue, object storage và hệ thống ngoài.
- [ ] Bản sao lưu được bảo vệ khỏi miền lỗi và quyền quản trị production khi cần.
- [ ] Có đủ quota, năng lực vùng dự phòng, khóa, chứng thư và quyền truy cập khẩn cấp.

### Bằng chứng và vận hành

- [ ] Có kết quả restore test và/hoặc DR exercise gần nhất.
- [ ] Đã đo RTO đầu cuối gồm phát hiện, huy động, phục hồi và xác minh.
- [ ] Đã tính RPO từ điểm dữ liệu nhất quán thực sự có thể khôi phục.
- [ ] Runbook có owner, điều kiện kích hoạt, bước xác minh và đường chuyển cấp.
- [ ] Có cảnh báo cho backup age, replication lag và các rủi ro phục hồi quan trọng.
- [ ] Phát hiện chưa đạt có owner, hạn xử lý và người chấp nhận rủi ro.
- [ ] Mục tiêu được ghi trong service profile và có lịch rà soát lại.

## 12. Mẫu ghi nhận mục tiêu và kết quả

Mẫu dưới đây minh họa cách lưu mục tiêu, phạm vi và bằng chứng. Tên trường có thể được ánh xạ vào service catalog hoặc hệ thống quản lý liên tục kinh doanh của tổ chức.

```yaml
recovery_objectives:
  service: order-api
  scope: order-create-and-query
  scenario: primary-region-loss
  business_owner: commerce-operations
  approved_by: business-risk-owner
  approved_at: 2026-11-15
  rto:
    target: 1h
    clock_start: service-disruption
    completion_condition: minimum-business-service-restored-and-validated
  rpo:
    target: 5m
    recovery_point_definition: latest-consistent-committed-order-state
  recovery_strategy: warm-standby-with-database-replication
  evidence:
    restore_test: <link>
    dr_exercise: <link>
    replication_metrics: <link>
  latest_exercise:
    date: <date>
    measured_rto: <duration>
    measured_rpo: <duration>
    result: <met|not-met|inconclusive>
  open_actions:
    - owner: <team-or-role>
      due_date: <date>
      description: <recovery-gap>
```

Các giá trị ngày và mục tiêu trong ví dụ chỉ minh họa cấu trúc. Khi áp dụng, phải thay bằng giá trị được chủ nghiệp vụ phê duyệt và liên kết tới bằng chứng thật. Không lưu bí mật hoặc thông tin xác thực trong hồ sơ.

## 13. Những sai lầm thường gặp

**Đặt RTO/RPO theo khả năng sẵn có của hạ tầng.** Mục tiêu cần bắt đầu từ tác động nghiệp vụ. Nếu giải pháp hiện tại không đạt, ghi nhận khoảng cách và trình bày lựa chọn đầu tư hoặc chấp nhận rủi ro.

**Chỉ tính thời gian restore.** RTO đầu cuối còn gồm phát hiện, huy động, quyết định, khôi phục phụ thuộc, xác minh và mở lại lưu lượng. Đo một lệnh restore không đại diện cho toàn bộ quá trình.

**Cho rằng backup mỗi giờ đồng nghĩa RPO một giờ.** Cần tính thời điểm snapshot hoàn tất, tính nhất quán, khả năng truy cập và kết quả restore. Bản sao lỗi hoặc không thể giải mã không phải điểm khôi phục hợp lệ.

**Coi replication là backup.** Replication có thể truyền cả dữ liệu hỏng hoặc thao tác xóa. Cần bản sao lưu có lịch sử và khả năng phục hồi độc lập.

**Chỉ khôi phục cơ sở dữ liệu.** Dịch vụ có thể còn hàng đợi, object storage, cache, giao dịch bên ngoài hoặc dữ liệu dẫn xuất. Phải kiểm tra tính nhất quán đầu cuối và đối soát.

**Không định nghĩa điều kiện kết thúc RTO.** Máy chủ lên nhưng nghiệp vụ chưa chạy được không phải phục hồi hoàn tất. Cần định nghĩa MBCO và kiểm tra luồng đại diện.

**Không thử phục hồi ở quy mô gần thực tế.** Thử nghiệm nhỏ có thể đánh giá thấp thời gian truyền dữ liệu, quota và thời gian dựng môi trường. Ghi rõ giới hạn và thử với quy mô phù hợp.

**Chỉ báo cáo lần diễn tập đạt.** Một lần thành công không chứng minh khả năng lặp lại. Theo dõi xu hướng, biên an toàn, phát hiện và hành động sau diễn tập.

**Đặt mục tiêu nhưng không có người phê duyệt.** RTO/RPO thể hiện mức rủi ro nghiệp vụ được chấp nhận. Cần người có thẩm quyền xác nhận và chịu trách nhiệm cho ngoại lệ.

## 14. Duy trì khả năng đạt mục tiêu

RTO và RPO có giá trị khi chúng được phản ánh trong kiến trúc, ngân sách, runbook, lịch trực và hoạt động kiểm thử. Service owner cần bảo đảm mục tiêu được cập nhật khi dịch vụ hoặc nhu cầu nghiệp vụ thay đổi. Đội kỹ thuật cần đo thời gian phục hồi, độ trễ sao chép và tuổi của bản backup đã xác minh. Chủ nghiệp vụ cần xem xét liệu mức gián đoạn và mất dữ liệu vẫn còn chấp nhận được.

Trong Operational Readiness Review, người đánh giá cần lần theo chuỗi từ nhu cầu nghiệp vụ tới mục tiêu được phê duyệt, từ mục tiêu tới thiết kế phục hồi, rồi từ thiết kế tới kết quả diễn tập. Nếu một mắt xích thiếu bằng chứng, trạng thái phải thể hiện rõ khoảng trống và người chịu trách nhiệm xử lý.

Một dịch vụ chỉ có cơ sở để tuyên bố sẵn sàng khi tổ chức hiểu được dữ liệu nào có thể mất, dịch vụ cần bao lâu để phục hồi, phụ thuộc nào có thể làm chậm quá trình và kết quả kiểm thử đã chứng minh điều gì. RTO/RPO khi đó trở thành tiêu chí vận hành có thể quản lý và cải thiện, thay vì những con số chỉ xuất hiện trong tài liệu.
