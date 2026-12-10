# Phụ thuộc giữa các mẫu và sự cố có cùng nguyên nhân

Trong kiểm thử độ tin cậy, nhiều quan sát có thể cùng chịu ảnh hưởng của một nguyên nhân chung. Hàng nghìn request đi qua cùng một instance, cùng connection pool và cùng database trong một lần outage không phải là hàng nghìn phép thử độc lập. Nếu database mất kết nối, tất cả request trong khoảng thời gian đó có thể cùng thất bại; nếu database phục hồi, chúng có thể cùng thành công. Xem mỗi request là một mẫu độc lập sẽ làm cỡ mẫu có vẻ lớn hơn thực tế và khoảng tin cậy hẹp một cách giả tạo.

Hiện tượng này là **phụ thuộc giữa các mẫu (dependence)** hoặc **tương quan trong cụm (within-cluster correlation)**. Một nhóm quan sát cùng chịu ảnh hưởng từ một instance, một đợt fault injection, một lần failover, một ngày chạy hoặc một thay đổi hạ tầng được xem là một cụm (cluster). Khi phân tích, cần nhận diện đơn vị độc lập thực sự, giữ cấu trúc cụm trong dữ liệu và chọn phương pháp suy luận phù hợp.

Mục tiêu không phải là loại bỏ mọi quan sát có liên quan. Request-level data vẫn hữu ích để đo SLI trong một cửa sổ. Điều cần tránh là dùng số lượng request làm bằng chứng cho số lần sự cố độc lập khi các request đó cùng chịu một nguyên nhân. Phân tích đúng phải khớp với câu hỏi: tỷ lệ lỗi của request, xác suất một lần failover vượt RTO, hay mức biến thiên giữa các lần diễn tập.

## 1. Độc lập thống kê có ý nghĩa gì?

Hai quan sát độc lập khi biết kết quả của quan sát này không cung cấp thông tin về kết quả của quan sát kia, theo mô hình đang dùng. Trong thực tế kiểm thử, giả định này thường bị vi phạm:

- Các request cùng dùng một connection pool có thể cùng thất bại khi pool cạn.
- Các instance trong cùng một vùng có thể cùng mất kết nối khi một gateway lỗi.
- Nhiều lần chạy trong cùng một đợt có thể dùng chung image, dữ liệu, cache hoặc trạng thái replica.
- Các lần failover trong cùng một ngày có thể chịu chung tải nền và cấu hình hạ tầng.
- Nhiều request retry có thể là các attempt của cùng một giao dịch nghiệp vụ.

Nếu các quan sát có xu hướng giống nhau vì chung nguyên nhân, chúng có tương quan dương. Khi đó, thêm nhiều request trong cùng một cụm cung cấp ít thông tin mới hơn so với thêm một cụm độc lập.

Độc lập luôn gắn với câu hỏi và đơn vị phân tích. Request trong một cửa sổ có thể là đơn vị phù hợp để tính tỷ lệ request lỗi của chính cửa sổ đó. Nhưng nếu muốn suy rộng xác suất một lần diễn tập failover thất bại, đơn vị độc lập gần hơn là lần diễn tập, không phải từng request được gửi trong lần diễn tập đó.

## 2. Nhận diện cụm và nguyên nhân chung

Một cụm là nhóm quan sát chia sẻ điều kiện hoặc nguồn biến thiên. Trong kiểm thử độ tin cậy, cụm có thể được xác định theo:

| Cấu trúc cụm | Các quan sát cùng cụm | Nguyên nhân chung có thể có |
| --- | --- | --- |
| Đợt diễn tập | Request trong cùng một lần fault injection | Fault profile, thời điểm, topology và trạng thái ban đầu |
| Instance | Request do cùng một instance xử lý | Bộ nhớ, thread pool, connection pool và cấu hình cục bộ |
| Vùng triển khai | Instance trong cùng region/zone | Network gateway, storage, DNS hoặc nguồn điện |
| Ngày/ca chạy | Các lần test cùng ngày hoặc ca | Tải nền, phiên bản dependency và điều kiện CI |
| Tenant | Giao dịch của cùng tenant | Dữ liệu, quota, khóa hoặc mẫu lưu lượng riêng |
| Lần khôi phục | Các phép đo trong cùng một lần phục hồi | Một lần failover, rebuild hoặc chuyển primary |
| Host test | Test chạy trên cùng worker/host | CPU, memory, disk, Docker daemon và network dùng chung |

Không phải lúc nào cũng chỉ có một cách phân cụm. Request có thể lồng trong instance, instance nằm trong vùng và nhiều vùng cùng tham gia một lần diễn tập. Đây là cấu trúc nhiều cấp (hierarchical data). Hãy ghi các định danh cần thiết để có thể phân tích ở đúng cấp.

Một nguyên tắc thực tế: hỏi “nếu tạo thêm một quan sát ngay bây giờ, điều gì có thể khiến nó giống các quan sát trước?” Nếu câu trả lời là cùng outage, cùng instance, cùng dataset hoặc cùng hạ tầng, có thể đang có phụ thuộc cần tính đến.

## 3. Ví dụ: hàng nghìn request nhưng chỉ một sự cố

Giả sử một bài test gửi 10.000 request qua một service instance. Trong một lần database outage kéo dài 30 giây, có 600 request thất bại. Tỷ lệ lỗi quan sát là 6%.

Nếu xem 10.000 request là các phép thử Bernoulli độc lập, sai số chuẩn có thể rất nhỏ. Nhưng 600 lỗi tập trung trong cùng một khoảng outage và cùng phụ thuộc database. Kết quả phản ánh một sự kiện chung; nó không tương đương 10.000 lần thử độc lập về khả năng chịu lỗi.

Nếu lặp lại 10 lần diễn tập độc lập với dữ liệu và trạng thái được khôi phục, ta có 10 đơn vị diễn tập. Mỗi diễn tập có thể có 10.000 request, nhưng câu hỏi “một lần outage có làm tỷ lệ lỗi vượt ngưỡng không?” nên được phân tích từ 10 kết quả cấp diễn tập. Request-level data vẫn giúp mô tả mức ảnh hưởng trong từng lần chạy.

Ví dụ này cho thấy hai loại thông tin:

- **Trong cụm:** mức độ ảnh hưởng của outage đến request trong một lần diễn tập.
- **Giữa các cụm:** sự khác nhau giữa các lần outage độc lập.

Không gộp hai câu hỏi thành một tỷ lệ có mẫu số 100.000 rồi coi mọi request đều độc lập.

## 4. Tương quan trong cụm và hệ số ICC

Hệ số tương quan nội cụm (intraclass correlation coefficient, ICC hoặc rho) mô tả mức độ các quan sát trong cùng cụm giống nhau đối với một đại lượng. Với kết quả nhị phân, ICC phản ánh mức biến thiên chung giữa các cụm so với tổng biến thiên.

- ICC gần 0: các quan sát trong cụm ít giống nhau hơn; phụ thuộc do cụm yếu.
- ICC lớn hơn 0: quan sát trong cùng cụm có xu hướng giống nhau; số request bổ sung trong cụm cung cấp ít thông tin độc lập hơn.
- ICC gần 1: kết quả trong một cụm gần như giống nhau; thông tin độc lập chủ yếu đến từ số cụm.

ICC không phải một thuộc tính cố định của hệ thống trong mọi hoàn cảnh. Nó phụ thuộc loại kết quả, cách tạo cụm, tải, topology, fault profile và khoảng thời gian đo. Có thể có ICC thấp cho latency bình thường nhưng ICC cao cho lỗi trong một outage chung.

Không cần ước lượng ICC cho mọi báo cáo. Nhưng khi thiết kế lấy mẫu theo cụm hoặc có nhiều quan sát trên cùng instance/đợt chạy, cần xem xét mức tương quan và kiểm tra độ nhạy của kết luận với các giá trị ICC hợp lý.

## 5. Design effect và cỡ mẫu hiệu dụng

Khi các cụm có kích thước gần bằng nhau, một xấp xỉ thường dùng cho design effect là:

    DEFF = 1 + (m - 1) × rho

Trong đó:

- m là số quan sát trung bình trong mỗi cụm.
- rho là ICC.
- DEFF mô tả mức phương sai tăng do lấy mẫu theo cụm so với lấy mẫu độc lập cùng số quan sát.

Cỡ mẫu hiệu dụng (effective sample size) có thể xấp xỉ:

    n_eff = n / DEFF

Ví dụ, có 1.000 request chia thành 20 cụm, mỗi cụm 50 request. Nếu ICC giả định là 0,1:

    DEFF = 1 + (50 - 1) × 0,1 = 5,9
    n_eff ≈ 1.000 / 5,9 ≈ 169,5

Mặc dù ghi nhận 1.000 request, lượng thông tin tương đương mẫu độc lập theo xấp xỉ này chỉ khoảng 170 quan sát. Đây là minh họa về tác động của tương quan, không phải phép thay thế hoàn chỉnh cho phân tích cụm.

Khi kích thước cụm không đều, design effect còn phụ thuộc độ biến thiên kích thước cụm. Công thức đơn giản ở trên có thể đánh giá thấp mức phụ thuộc nếu một vài cụm rất lớn. Hãy dùng phương pháp phù hợp với thiết kế thực tế hoặc phân tích ở cấp cụm.

## 6. Chọn đơn vị phân tích theo câu hỏi

Trước khi tính tỷ lệ lỗi hoặc CI, hãy viết rõ câu hỏi cần trả lời và đơn vị tương ứng:

| Câu hỏi | Đơn vị phân tích phù hợp | Ví dụ kết quả |
| --- | --- | --- |
| Tỷ lệ request hợp lệ lỗi trong cửa sổ tải này là bao nhiêu? | Request, có xét phụ thuộc theo instance/time window nếu suy luận rộng hơn cửa sổ | Tỷ lệ lỗi request và CI |
| Bao nhiêu lần failover vượt RTO? | Lần diễn tập failover độc lập | Tỷ lệ lần diễn tập vượt RTO |
| Một instance có thường bị pool exhaustion không? | Instance hoặc instance-period | Tỷ lệ instance-period vi phạm |
| Thời gian phục hồi biến thiên thế nào giữa các ngày? | Ngày hoặc đợt diễn tập | Phân phối thời gian phục hồi theo cụm |
| Thay đổi có cải thiện độ tin cậy qua nhiều môi trường không? | Cặp môi trường/đợt chạy tương đương | Chênh lệch giữa các cặp |

Không có một mẫu số đúng cho mọi báo cáo. Đơn vị phân tích phải theo tham số cần ước lượng. Nếu muốn nói về khả năng một lần diễn tập độc lập đáp ứng RTO, hãy đếm lần diễn tập; nếu muốn mô tả tác động đến request trong một lần outage cụ thể, hãy phân tích request nhưng giữ thông tin cụm.

## 7. Thiết kế lấy mẫu để có nhiều đơn vị độc lập hơn

Khi cần suy luận về khả năng lặp lại của một cơ chế phục hồi, tăng số cụm độc lập thường có ích hơn chỉ tăng số request trong cùng cụm.

Các cách thiết kế:

- Chạy nhiều lần diễn tập ở các thời điểm độc lập, với quy trình reset trạng thái rõ ràng.
- Thay đổi có kiểm soát instance, host, zone hoặc topology khi câu hỏi cần suy rộng qua các môi trường.
- Phân tầng theo loại fault, tải, vùng và phiên bản để tránh một nhóm chiếm ưu thế.
- Đặt số lần chạy tối thiểu cho mỗi tầng quan trọng.
- Giữ số request đủ trong mỗi cụm để mô tả tác động nội cụm, nhưng tránh tăng vô hạn.
- Ghi nhận mọi lần chạy không hợp lệ và lý do loại trừ trước khi phân tích.

Ví dụ, 30 lần diễn tập failover trên một cluster trong một buổi có thể chưa đại diện cho biến thiên giữa các vùng hoặc các ngày. Một thiết kế gồm nhiều lần chạy ở nhiều thời điểm và topology có thể cung cấp bằng chứng tốt hơn, dù tổng số request nhỏ hơn.

Tuy nhiên, không nên thay đổi quá nhiều yếu tố cùng lúc. Nếu mỗi cụm dùng image, tải, cấu hình và fault khác nhau, khó xác định nguyên nhân tạo ra khác biệt. Hãy phân tầng hoặc thiết kế thí nghiệm để giữ khả năng so sánh.

## 8. Phân tích dữ liệu theo cụm

Có nhiều cách xử lý phụ thuộc; lựa chọn phụ thuộc loại kết quả, số cụm và mục tiêu:

### Tổng hợp ở cấp cụm

Tính một kết quả cho mỗi cụm, ví dụ tỷ lệ lỗi request trong từng lần diễn tập, thời gian phục hồi của từng lần failover hoặc có/không vi phạm RTO. Sau đó phân tích các kết quả cấp cụm như các đơn vị quan sát.

Ưu điểm là dễ giải thích và giảm nguy cơ đếm request cùng sự cố như mẫu độc lập. Hạn chế là có thể mất thông tin nội cụm và độ chính xác phụ thuộc số cụm.

### Sai số chuẩn robust theo cụm

Với dữ liệu nhiều dòng trong mỗi cụm, có thể dùng cluster-robust standard errors để điều chỉnh sai số chuẩn khi các quan sát trong cùng cụm tương quan. Cần đủ số cụm độc lập; với số cụm ít, ước lượng robust thông thường có thể không ổn định và CI quá lạc quan.

### Mô hình đa cấp hoặc mixed-effects

Mô hình đa cấp có thể biểu diễn biến thiên giữa instance, vùng hoặc lần diễn tập. Ví dụ, logistic mixed-effects có thể mô hình xác suất request lỗi với hiệu ứng ngẫu nhiên theo instance hoặc outage. Mô hình này hữu ích khi muốn tách biến thiên trong cụm và giữa cụm, nhưng cần giả định và dữ liệu đủ để ước lượng.

### Bootstrap theo cụm

Bootstrap theo cụm lấy lại mẫu các cụm độc lập, giữ nguyên các quan sát bên trong mỗi cụm. Cách này bảo toàn cấu trúc phụ thuộc ở cấp cụm. Không nên bootstrap từng request riêng lẻ nếu request trong cùng outage tương quan mạnh.

Không phương pháp nào tự cứu được thiết kế chỉ có một hoặc hai cụm. Nếu số cụm quá ít, cần báo giới hạn và thu thập thêm các lần diễn tập độc lập.

## 9. Ví dụ: tỷ lệ lỗi theo lần failover

Giả sử nhóm thực hiện 12 lần failover độc lập. Trong mỗi lần, hệ thống gửi 2.000 request và tính tỷ lệ request không hoàn tất đúng deadline. Kết quả cấp diễn tập như sau:

| Lần diễn tập | Request lỗi | Tổng request | Tỷ lệ lỗi |
| ---: | ---: | ---: | ---: |
| 1 | 12 | 2.000 | 0,6% |
| 2 | 8 | 2.000 | 0,4% |
| 3 | 35 | 2.000 | 1,75% |
| 4 | 10 | 2.000 | 0,5% |
| 5 | 60 | 2.000 | 3,0% |
| 6 | 15 | 2.000 | 0,75% |
| 7 | 9 | 2.000 | 0,45% |
| 8 | 22 | 2.000 | 1,1% |
| 9 | 11 | 2.000 | 0,55% |
| 10 | 18 | 2.000 | 0,9% |
| 11 | 7 | 2.000 | 0,35% |
| 12 | 28 | 2.000 | 1,4% |

Có thể báo cáo tỷ lệ lỗi gộp theo request để mô tả toàn bộ 24.000 request trong các lần chạy. Nhưng nếu mục tiêu là độ biến thiên giữa các lần failover, cần phân tích 12 tỷ lệ cấp diễn tập và xem xét số cụm nhỏ. Không nên giả định 24.000 request độc lập để xây CI cho xác suất một lần failover vượt ngưỡng.

Một cách báo cáo dễ hiểu là trình bày cả hai:

- Tỷ lệ lỗi gộp theo request, với phương pháp điều chỉnh phụ thuộc phù hợp nếu suy luận vượt ra ngoài tập chạy.
- Phân phối 12 tỷ lệ cấp diễn tập, số lần vượt ngưỡng và CI dựa trên đơn vị diễn tập.

Nếu chỉ có 12 cụm, khoảng tin cậy sẽ còn rộng. Cách khắc phục là tăng số lần diễn tập độc lập hoặc giới hạn kết luận vào các điều kiện đã quan sát, không nhân số request lên để tạo cảm giác cỡ mẫu lớn.

## 10. Sự cố có cùng nguyên nhân và common-cause failure

Trong độ tin cậy, nhiều lỗi có thể bắt nguồn từ một nguyên nhân chung (common-cause failure). Ví dụ:

- Một DNS resolver lỗi khiến nhiều service cùng không phân giải được endpoint.
- Một chứng thư hết hạn làm nhiều client cùng mất kết nối TLS.
- Một gateway hoặc route dùng chung làm nhiều vùng mất kết nối đến database.
- Một thay đổi cấu hình sai được rollout đến mọi instance.
- Một quota của nhà cung cấp bị chạm khiến nhiều request cùng bị từ chối.
- Một lỗi schema khiến nhiều consumer cùng không xử lý được message.

Nếu chỉ đếm từng request lỗi, báo cáo có thể mô tả mức độ ảnh hưởng nhưng không cho biết số nguyên nhân độc lập. Khi đánh giá resilience, cần nhóm sự kiện theo nguyên nhân, thời điểm và failure domain.

Một sự cố có thể tạo hàng triệu lỗi request nhưng chỉ là một common-cause event. Ngược lại, nhiều sự cố nhỏ có thể có số request lỗi thấp nhưng chỉ ra nhiều điểm yếu độc lập. Cả tần suất sự cố và mức độ ảnh hưởng đều quan trọng; không nên thay thế một đại lượng bằng đại lượng kia.

### Phân nhóm sự kiện

Ghi các trường có thể giúp xác định nguyên nhân chung:

- Incident ID hoặc Experiment ID.
- Fault type và fault target.
- Failure domain: process, host, zone, region, network, storage hoặc provider.
- Dependency và phiên bản/config revision.
- Thời điểm bắt đầu, phát hiện, lan rộng và kết thúc.
- Các instance/tenant/endpoint bị ảnh hưởng.
- SLI, request count và dữ liệu bị tác động.

Việc gán cùng một Incident ID cần dựa trên bằng chứng điều tra. Không gộp các lỗi chỉ vì xảy ra gần nhau nếu chưa có căn cứ về nguyên nhân chung; cũng không tách một sự cố lan rộng thành nhiều sự kiện độc lập chỉ vì có nhiều instance bị ảnh hưởng.

## 11. Phân tích thời gian phục hồi khi các lần thử phụ thuộc

Thời gian phục hồi từ nhiều request trong cùng một lần failover không phải nhiều lần quan sát độc lập về recovery time. Một lần failover thường có một mốc phục hồi dịch vụ đầu cuối; các mốc request thành công đầu tiên theo từng client có thể mô tả độ phân tán nội cụm nhưng cùng phụ thuộc vào một sự kiện.

Để ước lượng phân phối recovery time:

- Dùng một recovery time đầu cuối cho mỗi lần diễn tập độc lập nếu mục tiêu là thời gian phục hồi của dịch vụ.
- Nếu đo theo instance hoặc vùng, xác định đó là đại lượng riêng và giữ cấu trúc lồng nhau.
- Giữ các lần chưa phục hồi khi hết deadline dưới dạng quan sát kiểm duyệt.
- Phân tích theo fault type, topology và tải; không gộp các chế độ khác nhau nếu chúng có phân phối khác rõ rệt.
- Khi dùng bootstrap, lấy lại mẫu theo lần diễn tập hoặc cụm độc lập, không theo từng request con.

Nếu nhiều lần diễn tập dùng chung một cluster và không reset đầy đủ, chúng vẫn có thể phụ thuộc do trạng thái cache, replica, dữ liệu hoặc nhiệt độ tài nguyên. Cần ghi trạng thái trước mỗi lần chạy và xem xét thiết kế ghép cặp hoặc phân tích theo ngày/cluster.

## 12. So sánh phiên bản khi có cấu trúc cụm

Khi so sánh bản cũ và bản mới, cần tránh để khác biệt môi trường bị nhầm thành tác động của phiên bản.

Một thiết kế ghép cặp có thể:

1. Chọn các điều kiện thử đại diện: fault profile, tải, dataset và topology.
2. Chạy cả hai phiên bản trong mỗi điều kiện hoặc cụm tương đương.
3. Ghi chênh lệch tỷ lệ lỗi hoặc recovery time trong từng cặp.
4. Phân tích phân phối các chênh lệch cấp cặp.
5. Xây CI cho chênh lệch hoặc tỷ số, giữ cấu trúc cụm nếu có.

Ví dụ, mỗi ngày chạy một cặp diễn tập với cùng fault profile: một lần trên bản cũ và một lần trên bản mới. Ngày là cụm; cặp là đơn vị so sánh. Nếu chạy nhiều request trong từng lần, không biến chúng thành các cặp độc lập.

Nếu các phiên bản chạy trên các vùng khác nhau hoặc dùng dependency khác nhau, cần điều chỉnh hoặc phân tầng. Khi số cụm ít, kết luận về cải thiện phải thận trọng và có thể cần thêm diễn tập.

## 13. Nhiều cấp phụ thuộc và cấu trúc lồng nhau

Một bộ dữ liệu có thể có nhiều cấp:

    Request
      └── Instance
            └── Zone
                  └── Region
                        └── Experiment day

Ví dụ, request nằm trong instance, instance nằm trong zone và các zone tham gia một lần diễn tập. Một lỗi network ở zone có thể tác động đến mọi instance trong zone; một lỗi provider có thể tác động đến nhiều region.

Khi có cấu trúc nhiều cấp:

- Ghi ID cho từng cấp ngay từ lúc thu thập.
- Xác định cấp nào được xem là đơn vị độc lập cho câu hỏi hiện tại.
- Không cộng số lượng request ở mọi cấp thành một cỡ mẫu duy nhất.
- Dùng mô hình đa cấp hoặc sai số chuẩn phù hợp nếu cần tách các nguồn biến thiên.
- Nếu số region ít, không khẳng định suy rộng cho mọi region chỉ từ nhiều request trong một region.

Một mô hình phức tạp không phải lúc nào cũng cần thiết. Có thể bắt đầu bằng bảng tổng hợp theo lần chạy, instance và vùng để thấy cấu trúc; chỉ dùng mô hình đa cấp khi câu hỏi và dữ liệu đủ hỗ trợ.

## 14. Những sai lầm thường gặp

- Coi mọi request trong cùng outage là mẫu độc lập.
- Dùng số request thay cho số lần diễn tập độc lập khi kết luận xác suất failover thất bại.
- Bỏ qua instance, zone, ngày hoặc host test dùng chung.
- Gộp nhiều loại fault và topology khác nhau thành một tỷ lệ không diễn giải được.
- Bootstrap từng request thay vì bootstrap theo cụm.
- Dùng cluster-robust standard errors với quá ít cụm mà không nêu giới hạn.
- Nhân số quan sát lên nhưng không tăng số failure domain độc lập.
- Gộp nhiều lỗi cùng nguyên nhân thành nhiều sự cố độc lập.
- Gộp các sự cố khác nguyên nhân chỉ vì xảy ra gần thời điểm.
- Bỏ các lần phục hồi chưa hoàn tất hoặc các cụm có dữ liệu xấu.
- So sánh phiên bản mà không giữ điều kiện thử tương đương.
- Báo CI rất hẹp mà không kiểm tra tương quan hoặc thiết kế lấy mẫu.

## 15. Checklist thiết kế và phân tích mẫu phụ thuộc

- [ ] Câu hỏi suy luận và đơn vị quan sát được xác định trước.
- [ ] Các cấp cụm như lần diễn tập, instance, zone, ngày và host được ghi nhận.
- [ ] Sự cố có cùng nguyên nhân được liên kết bằng Incident/Experiment ID có căn cứ.
- [ ] Request retry và attempt của cùng giao dịch được phân biệt.
- [ ] Số cụm độc lập được báo cáo riêng với tổng số request.
- [ ] ICC/design effect được xem xét khi có nhiều quan sát trong mỗi cụm.
- [ ] Cỡ mẫu hiệu dụng không bị nhầm với số dòng dữ liệu.
- [ ] Phương pháp tổng hợp, cluster-robust, mixed-effects hoặc bootstrap phù hợp với cấu trúc.
- [ ] Số cụm ít được nêu như giới hạn của CI và suy luận.
- [ ] Các lần chạy được phân tầng theo fault, tải, topology và phiên bản khi cần.
- [ ] So sánh trước/sau giữ cấu trúc cụm và điều kiện tương đương.
- [ ] Thời gian phục hồi dùng đơn vị diễn tập phù hợp và giữ quan sát kiểm duyệt.
- [ ] Báo cáo tách mức ảnh hưởng trong cụm khỏi biến thiên giữa các cụm.

Khi các mẫu cùng chịu một nguyên nhân, số lượng request lớn không đồng nghĩa có nhiều bằng chứng độc lập. Hãy nhận diện cụm, chọn đúng đơn vị phân tích, đo số lần diễn tập độc lập và dùng phương pháp giữ cấu trúc phụ thuộc. Điều đó giúp CI, tỷ lệ lỗi và thời gian phục hồi phản ánh đúng mức bất định, đồng thời tránh kết luận quá tự tin về khả năng chịu lỗi của hệ thống.
